"""Noise against signal in the two generator routes (SPEC_DEVIATIONS C.15).

The report says that, at the same epsilon, FedDP-Marginal keeps more of the rare classes than the federated CVAE with DP-SGD. This
command puts numbers on the mechanism behind that statement, from what the runs recorded; it trains nothing, writes no ledger row and
changes no score.

DP-SGD (CVAE routes). One step of gateway k adds Gaussian noise of standard deviation sigma_k C to every coordinate of the sum of the
clipped per-example gradients of a batch (each of norm at most C). Two ratios follow, both lower bounds of the noise-to-signal ratio
because the signal is taken at its largest:
- along the gradient of one class c: the class adds at most m_ck C, with m_ck = B n_ck / n_k the expected number of its records in a
  batch of gateway k, so the ratio is at least sigma_k / m_ck;
- over the whole update: the noise has expected norm about sigma_k C sqrt(d) (d model parameters) and the summed gradients at most B C,
  so the ratio is at least sigma_k sqrt(d) / B.
Every step of every round pays privacy loss, so the accountant raises sigma with the number of steps. The command recomputes, with the
calibration of the runs (Opacus RDP, `fl.dp_utils.calibrate_sigma`), the sigma that the same epsilon would need with fewer rounds, for the
fixed route M1 (no statistics release).

FedDP-Marginal. The three releases add noise once to count tables; the noise of a release has standard deviation sigma_r per cell
(`models.marginal.noise_scales`, summed over the gateways). The summed table equals the pooled table (the counts add up exactly), so the
signal is measured on the pooled training split: for each class, the share of its records that sit in a cell whose true count is below
sigma_r (the count is smaller than one noise standard deviation), and the record-weighted median of sigma_r / count. The class-conditional
tables are measured: Release 1 (one-way, 64 fine bins for numeric attributes) and Release 3 (the root and the tree edges, coarse bins).
Approximations, stated in the report: the coarse bins and the tree are taken from the tables without noise (in the runs they come from the
noisy Releases 1 and 2).

Writes results/noise_signal.json and results/reports/noise_signal.md.
"""
from __future__ import annotations

import json
import logging
import math
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import pandas as pd

from ppfeddata.md_layout import save_report

logger = logging.getLogger("ppfeddata.noise_signal")

# CVAE routes: the fixed route M1 at the three budgets, and the routes that the report compares at each budget (chosen on validation).
CVAE_CONFIGS = ("M1-eps1", "M1-eps5", "M1-eps10", "M1o-t33-eps1", "M3o-t28-eps5", "M1o-t3-eps10")
MG_CONFIGS = ("MGs-eps1", "MGr-eps5", "MGs-eps10")          # the framework's main configurations
ROUNDS_GRID = (1, 3, 10, 30)                                 # rounds for the recomputed sigma of M1 (30 = the runs)


# --------------------------------------------------------------------------------------------------
# Formulas (unit-tested)
# --------------------------------------------------------------------------------------------------
def expected_in_batch(batch: int, n_class: float, n_client: float) -> float:
    """Expected records of a class in one Poisson batch of a gateway: B n_ck / n_k."""
    return float(batch) * float(n_class) / float(n_client) if n_client > 0 else 0.0


def class_ratio(sigma: float, batch: int, n_class: float, n_client: float) -> float:
    """Lower bound of the noise-to-signal ratio along one class: sigma / (B n_ck / n_k); infinite when the gateway has no such record."""
    m = expected_in_batch(batch, n_class, n_client)
    return float(sigma) / m if m > 0 else math.inf


def update_ratio(sigma: float, d: int, batch: int) -> float:
    """Lower bound of the noise-to-signal ratio of a whole update: sigma sqrt(d) / B."""
    return float(sigma) * math.sqrt(int(d)) / float(batch)


def drowned(counts: np.ndarray, sigma: float) -> tuple[float, float]:
    """For the cells of one class (true counts), the share of its records in cells with count < sigma, and the number of records."""
    c = np.asarray(counts, dtype=np.float64).ravel()
    n = float(c.sum())
    if n <= 0:
        return math.nan, 0.0
    return float(c[c < sigma].sum() / n), n


def weighted_median(values: np.ndarray, weights: np.ndarray) -> float:
    v, w = np.asarray(values, dtype=np.float64), np.asarray(weights, dtype=np.float64)
    keep = w > 0
    if not keep.any():
        return math.nan
    v, w = v[keep], w[keep]
    o = np.argsort(v)
    cw = np.cumsum(w[o])
    return float(v[o][np.searchsorted(cw, 0.5 * cw[-1])])


def noise_sd(scale: float, mechanism: str) -> float:
    """Standard deviation per cell from `noise_scales`: Gaussian gives the std, Skellam the variance."""
    return float(math.sqrt(scale)) if mechanism == "skellam" else float(scale)


# --------------------------------------------------------------------------------------------------
# DP-SGD side
# --------------------------------------------------------------------------------------------------
def _n_params(schema: dict[str, Any], n_classes: int, hp: dict[str, Any]) -> int:
    from ppfeddata.fl.core import make_model
    from ppfeddata.models.cvae import build_layout

    model = make_model(build_layout(schema), n_classes, hp)
    return int(sum(p.numel() for p in model.parameters()))


def cvae_config(cfg: dict[str, Any], name: str, seeds: Sequence[int], schema: dict[str, Any], classes: list[str]) -> dict[str, Any] | None:
    from ppfeddata.fl.dp_utils import planned_steps, sample_rate

    art = Path(cfg["compute"]["artifacts_dir"])
    per_seed, gateways = [], []
    for s in seeds:
        p = art / f"{name}_{s}" / "spec.json"
        if not p.exists():
            logger.warning("%s: no spec.json, skipped", p)
            continue
        spec = json.loads(p.read_text(encoding="utf-8"))
        hp, dp = spec["hp"], spec["dp"]
        B, C = int(hp["batch_size"]), float(dp["max_grad_norm"])
        meta = json.loads(Path(spec["partition_path"]).read_text(encoding="utf-8"))
        pclasses, table = list(meta["classes"]), np.asarray(meta["table"], dtype=np.float64)
        d = _n_params(schema, len(classes), hp)
        for k, sigma in enumerate(dp["sigmas"]):
            n_k = float(table[k].sum())
            row = {"seed": int(s), "gateway": k, "n": int(n_k), "sigma": float(sigma), "q": sample_rate(int(n_k), B),
                   "steps": planned_steps(int(n_k), B, int(spec["rounds"]), int(spec["local_epochs"])),
                   "update_ratio": update_ratio(sigma, d, B)}
            for c in classes:
                n_ck = float(table[k][pclasses.index(c)])
                row[f"in_batch_{c}"] = expected_in_batch(B, n_ck, n_k)
                row[f"class_ratio_{c}"] = class_ratio(sigma, B, n_ck, n_k)
            gateways.append(row)
        per_seed.append({"seed": int(s), "batch": B, "clip": C, "d": d, "rounds": int(spec["rounds"]), "local_epochs": int(spec["local_epochs"]),
                         "target_eps": float(dp["target_eps"]), "stat_release": dp.get("sigma_stat") is not None,
                         "class_weight_power": float(hp.get("cw_power", 0.0) or 0.0)})
    if not per_seed:
        return None
    g = pd.DataFrame(gateways)
    out = {**{k: per_seed[0][k] for k in ("batch", "clip", "d", "rounds", "local_epochs", "target_eps", "stat_release", "class_weight_power")},
           "seeds": [r["seed"] for r in per_seed], "sigma_min": float(g["sigma"].min()), "sigma_max": float(g["sigma"].max()),
           "steps_min": int(g["steps"].min()), "steps_max": int(g["steps"].max()),
           "update_ratio_min": float(g["update_ratio"].min()), "update_ratio_max": float(g["update_ratio"].max()), "classes": {}}
    for c in classes:
        r = g[f"class_ratio_{c}"]
        fin = r[np.isfinite(r)]
        out["classes"][c] = {"in_batch_median": float(g[f"in_batch_{c}"].median()),
                             "ratio_median": float(fin.median()) if len(fin) else math.inf,
                             "ratio_min": float(fin.min()) if len(fin) else math.inf, "ratio_max": float(fin.max()) if len(fin) else math.inf,
                             "gateways_without": int((~np.isfinite(r)).sum()), "gateway_rows": int(len(r)),
                             "share_ratio_above_1": float((r > 1).mean())}
    out["gateways"] = gateways
    return out


def sigma_by_rounds(cfg: dict[str, Any], name: str = "M1-eps5", seed: int = 0, rounds_grid: Sequence[int] = ROUNDS_GRID) -> dict[str, Any] | None:
    """sigma that the target epsilon of `name` needs for each number of rounds, per gateway (seed `seed`), with the calibration of the runs."""
    from ppfeddata.fl.dp_utils import calibrate_sigma

    p = Path(cfg["compute"]["artifacts_dir"]) / f"{name}_{seed}" / "spec.json"
    if not p.exists():
        return None
    spec = json.loads(p.read_text(encoding="utf-8"))
    dp, hp = spec["dp"], spec["hp"]
    sizes = [int(n) for n in spec["partition_sizes"]]
    grid = {int(r): [calibrate_sigma(float(dp["target_eps"]), float(dp["delta"]), n, int(hp["batch_size"]), int(r), int(spec["local_epochs"]))
                     for n in sizes] for r in rounds_grid}
    return {"config": name, "seed": seed, "target_eps": float(dp["target_eps"]), "sizes": sizes, "local_epochs": int(spec["local_epochs"]),
            "recorded_sigmas": [float(x) for x in dp["sigmas"]], "recorded_rounds": int(spec["rounds"]), "sigma_by_rounds": grid}


# --------------------------------------------------------------------------------------------------
# FedDP-Marginal side
# --------------------------------------------------------------------------------------------------
def _bincount(idx: Sequence[np.ndarray], shape: tuple[int, ...]) -> np.ndarray:
    flat = np.ravel_multi_index(tuple(np.asarray(i, dtype=np.int64) for i in idx), shape)
    return np.bincount(flat, minlength=int(np.prod(shape))).reshape(shape).astype(np.float64)


def class_tables(F: np.ndarray, y: np.ndarray, attrs, k: int, bins: int) -> dict[str, list[np.ndarray]]:
    """Class-conditional count tables without noise: Release 1 (one-way, fine) and Release 3 (root + tree edges, coarse), class on the last axis."""
    from ppfeddata.models.marginal import coarse_maps, max_spanning_tree, mutual_information, pair_list

    A = len(attrs)
    fine = [_bincount((y, F[:, j]), (k, a.n_fine)) for j, a in enumerate(attrs)]
    maps = coarse_maps(fine, attrs, bins)
    nc = [int(m.max()) + 1 for m in maps]
    Cc = np.stack([maps[j][F[:, j]] for j in range(A)], 1)
    W = np.zeros((A, A))
    for i, j in pair_list(A):
        W[i, j] = W[j, i] = mutual_information(_bincount((Cc[:, i], Cc[:, j]), (nc[i], nc[j])))
    edges = max_spanning_tree(W)
    rel3 = [_bincount((Cc[:, 0], y), (nc[0], k))] + [_bincount((Cc[:, a], Cc[:, b], y), (nc[a], nc[b], k)) for a, b in edges]
    return {"fine": [t.T for t in fine], "edges": rel3, "coarse_sizes": nc}


def release_stats(tables: list[np.ndarray], sigma: float, classes: list[str]) -> dict[str, Any]:
    """Per class, over the tables of one release: mean share of the class's records in cells below one noise std, and the record-weighted
    median of sigma / count."""
    out = {}
    for ci, c in enumerate(classes):
        shares, vals, wts = [], [], []
        for t in tables:
            cells = t[..., ci].ravel()
            s, n = drowned(cells, sigma)
            if n > 0:
                shares.append(s)
                nz = cells > 0
                vals.append(sigma / cells[nz])
                wts.append(cells[nz])
        out[c] = {"share_below_noise": float(np.mean(shares)) if shares else math.nan,
                  "median_noise_to_count": weighted_median(np.concatenate(vals), np.concatenate(wts)) if vals else math.nan}
    return out


def mg_config(cfg: dict[str, Any], name: str, ledger: pd.DataFrame, F: np.ndarray, y: np.ndarray, attrs, classes: list[str], cache: dict) -> dict[str, Any] | None:
    from ppfeddata.models.marginal import noise_scales, stage_sizes

    rows = ledger[ledger["config"].astype(str).str.startswith(name + "-TSTR")]
    if rows.empty:
        logger.warning("%s: no ledger row, skipped", name)
        return None
    r = rows.iloc[0]
    eps, bins, mech = float(r["dp_target_eps"]), int(r["mg_bins"]), str(r["dp_mechanism"])
    split = [float(x) for x in json.loads(str(r["mg_split"]))]
    delta = float(cfg["dp"]["delta"])
    A = len(attrs)
    scales = noise_scales(eps, delta, A, split, mech)
    sd = {s: noise_sd(v, mech) for s, v in scales.items()}
    if bins not in cache:
        cache[bins] = class_tables(F, y, attrs, len(classes), bins)
    tabs = cache[bins]
    return {"target_eps": eps, "mechanism": mech, "bins": bins, "split": split, "tables": stage_sizes(A), "noise_sd": sd,
            "release1": release_stats(tabs["fine"], sd["fine"], classes), "release3": release_stats(tabs["edges"], sd["edges"], classes)}


# --------------------------------------------------------------------------------------------------
# Run and report
# --------------------------------------------------------------------------------------------------
def run(cfg: dict[str, Any]) -> dict[str, Any]:
    from ppfeddata.data.preprocess import processed_dir
    from ppfeddata.interpret import to_jsonable
    from ppfeddata.models.marginal import attributes, discretise_fine
    from ppfeddata.utils import git_commit

    d = processed_dir(cfg)
    schema = json.loads((d / "feature_schema.json").read_text(encoding="utf-8"))
    classes = [c for c, _ in sorted(schema["label_map"].items(), key=lambda kv: kv[1])]
    seeds = [int(s) for s in cfg["seeds"]]
    ledger = pd.read_csv(Path(cfg["compute"]["runs_csv"]), low_memory=False)
    tr = np.load(d / "train.npz", allow_pickle=True)
    X, y = tr["X"], tr["y"].astype(np.int64)
    attrs = attributes(schema)
    F = discretise_fine(X, attrs, float(schema["settings"]["clip_sigma"]))
    class_counts = {c: int((y == i).sum()) for i, c in enumerate(classes)}
    cache: dict = {}
    out = {"classes": classes, "train_class_counts": class_counts, "seeds": seeds, "git_commit": git_commit(),
           "cvae": {n: v for n in CVAE_CONFIGS if (v := cvae_config(cfg, n, seeds, schema, classes)) is not None},
           "cvae_sigma_by_rounds": sigma_by_rounds(cfg),
           "marginal": {n: v for n in MG_CONFIGS if (v := mg_config(cfg, n, ledger, F, y, attrs, classes, cache)) is not None},
           "approximations": ["coarse bins and tree from the tables without noise (the runs use the noisy Releases 1 and 2)",
                              "DP-SGD ratios are lower bounds: the signal is taken at its largest (every clipped gradient of norm C, all aligned)",
                              "class weighting of M3o-t28 (cw_power) is not modelled"]}
    out = to_jsonable(out)
    res = Path(cfg["compute"]["runs_csv"]).parent
    (res / "noise_signal.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    write_report(res / "reports" / "noise_signal.md", out)
    return out


def _f(x: Any, nd: int = 2) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    if isinstance(x, float) and math.isinf(x):
        return "inf"
    return f"{x:.{nd}f}"


def write_report(path: Path, out: dict[str, Any]) -> None:
    classes = out["classes"]
    L = ["# Noise against signal in the two generator routes", "",
         "Auto-generated by `python -m ppfeddata.cli noise-signal` (SPEC_DEVIATIONS C.15). Nothing is trained; every number comes from the "
         "run specifications, the partitions, the ledger and the pooled training split. Ratios above 1 mean that the noise standard deviation is "
         "larger than the signal it is compared with.", "",
         f"Training rows per class: " + ", ".join(f"{c} {out['train_class_counts'][c]:,}" for c in classes) + ".", "",
         "## DP-SGD (federated CVAE): one step of one gateway", "",
         "Lower bounds of the noise-to-signal ratio. Class: sigma_k / (B n_ck / n_k), the median over gateways and seeds that hold the class. "
         "Update: sigma_k sqrt(d) / B.", "",
         "| Configuration | eps | B | C | d | sigma (min-max) | steps per gateway | update ratio | " + " | ".join(classes) + " |",
         "|---|---|---|---|---|---|---|---|" + "---|" * len(classes)]
    for n, v in out["cvae"].items():
        L.append(f"| {n} | {v['target_eps']:g} | {v['batch']} | {v['clip']:.3g} | {v['d']:,} | {v['sigma_min']:.2f}-{v['sigma_max']:.2f} | "
                 f"{v['steps_min']:,}-{v['steps_max']:,} | {v['update_ratio_min']:.1f}-{v['update_ratio_max']:.1f} | "
                 + " | ".join(_f(v["classes"][c]["ratio_median"]) for c in classes) + " |")
    L += ["", "Expected records of each class in one batch (median over gateways and seeds):", "",
          "| Configuration | " + " | ".join(classes) + " |", "|---|" + "---|" * len(classes)]
    for n, v in out["cvae"].items():
        L.append(f"| {n} | " + " | ".join(_f(v["classes"][c]["in_batch_median"], 1) for c in classes) + " |")
    sb = out.get("cvae_sigma_by_rounds")
    if sb:
        L += ["", f"## Sigma that {sb['config']} needs for its epsilon ({sb['target_eps']:g}) with fewer rounds (seed {sb['seed']}, "
              f"{sb['local_epochs']} local epochs, calibration of the runs)", "",
              "| Rounds | " + " | ".join(f"gateway {i} (n {n:,})" for i, n in enumerate(sb["sizes"])) + " |", "|---|" + "---|" * len(sb["sizes"])]
        for r, sig in sb["sigma_by_rounds"].items():
            L.append(f"| {r} | " + " | ".join(f"{s:.2f}" for s in sig) + " |")
        L.append(f"| recorded ({sb['recorded_rounds']}) | " + " | ".join(f"{s:.2f}" for s in sb["recorded_sigmas"]) + " |")
    L += ["", "## FedDP-Marginal: noise per released cell against the true counts", "",
          "Share of a class's records that sit in a cell whose true count is below one noise standard deviation (mean over the tables of the "
          "release), and the record-weighted median of noise std / count.", ""]
    for n, v in out["marginal"].items():
        sd = v["noise_sd"]
        L += [f"### {n}: eps {v['target_eps']:g}, {v['mechanism']}, {v['bins']} coarse bins, split {v['split']}", "",
              f"Noise std per cell: Release 1 {sd['fine']:.1f}, Release 2 {sd['pairs']:.1f}, Release 3 {sd['edges']:.1f} "
              f"({v['tables']['fine']}, {v['tables']['pairs']} and {v['tables']['edges']} tables).", "",
              "| Release | " + " | ".join(classes) + " |", "|---|" + "---|" * len(classes)]
        for key, lab in (("release1", "1: share below noise"), ("release3", "3: share below noise")):
            L.append(f"| {lab} | " + " | ".join(_f(v[key][c]["share_below_noise"]) for c in classes) + " |")
        for key, lab in (("release1", "1: median noise/count"), ("release3", "3: median noise/count")):
            L.append(f"| {lab} | " + " | ".join(_f(v[key][c]["median_noise_to_count"]) for c in classes) + " |")
        L.append("")
    L += ["## Approximations", ""] + [f"- {a}" for a in out["approximations"]] + [""]
    path.parent.mkdir(parents=True, exist_ok=True)
    save_report(path, "\n".join(L))
