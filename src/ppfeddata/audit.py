"""SPEC_DEVIATIONS C.29: three checks of `accept` that look at what the runs left on disk, and the origin of a number (`ppfeddata trace`).

- gates (D11): which checks of the phase reports failed, and where is that examined?
- noise (D12): did every client of FedDP-Marginal add the noise its epsilon needs? The vector each client sent is on disk; the true counts are
  counted again here, and what is left is the noise.
- choices (D13): does the rule of a search, applied to its recorded validation scores, give the choice it recorded, and did the runs use it?

They find a slip between two pieces of code. They were written by the same hands as the study, so they do not replace a reader from outside.
"""
from __future__ import annotations

import json
import math
import pickle
import re
from pathlib import Path
from typing import Any, Callable, Iterable

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
STAGES = ("fine", "pairs", "edges")
Z_LIMIT = 5.0                       # standard errors; about 2,000 noise statistics are looked at, a sound study passes 5 with probability about 1e-3

# The phase reports with a "## Gate ... checks" list, and each check known to fail: (row of SPEC_DEVIATIONS that examines it, what it means).
GATE_REPORTS = ("g3_baseline.md", "b2_cvae.md", "b3_fl.md", "b3_fl_11class.md", "m1_dp.md", "m1_dp_tuned.md", "m2_m3_secagg.md")
GATE_NOTES = {
    ("b2_cvae.md", "C2ST AUC < 0.95"): ("7.6", "a classifier tells synthetic rows from real ones almost perfectly; stated as a limitation"),
    ("b3_fl.md", "single_client_within_5pct"): ("C.17", "the last round of one run is compared with the best epoch of the other; under one rule for both the difference is below 5 %"),
    ("b3_fl.md", "noniid_not_better"): ("8.6", "non-IID ends better than IID, the opposite of the expectation; an IID control with more local steps ends better than both"),
    ("m1_dp.md", "val_loss_monotone_in_eps"): ("C.29", "the mean validation loss is higher at epsilon 10 than at 5; one of the three seeds causes it, the other two fall"),
    ("m2_m3_secagg.md", "m2_f1_within_seed_std_of_b3"): ("C.29", "TAug-MLP is above B3 by more than the seed std, in all three seeds; secure aggregation gives no reason for a gain and the noise-only controls cover one seed: cause open"),
    ("m2_m3_secagg.md", "m3_f1_within_seed_std_of_m1"): ("C.29", "one comparison of the variant outside epsilon differs by 0.0004, with a seed std of 0.0002"),
}


# --------------------------------------------------------------------------------------------------
# Checks of the phase reports
# --------------------------------------------------------------------------------------------------
def gate_checks(reports: Path) -> dict[str, Any]:
    """Every line of the "Gate ... checks" lists of the phase reports; for a failed one, the log row that examines it (None: none does)."""
    n, failed, missing = 0, [], []
    for name in GATE_REPORTS:
        p = reports / name
        m = re.search(r"^## Gate [^\n]*checks[^\n]*\n(.*?)(?=^## |\Z)", p.read_text(encoding="utf-8"), flags=re.S | re.M) if p.exists() else None
        lines = re.findall(r"^- (.+?): (.*\b(?:OK|FAIL)\b.*)$", m[1], flags=re.M) if m else []
        n += len(lines)
        missing += [] if lines else [name]
        for check, result in lines:
            if re.search(r"\bFAIL\b", result):
                row, note = GATE_NOTES.get((name, check), (None, "not examined in the log"))
                failed.append({"report": name, "check": check, "row": row, "note": note})
    return {"n_checks": n, "failed": failed, "missing_reports": missing}


# --------------------------------------------------------------------------------------------------
# Noise that was really sent
# --------------------------------------------------------------------------------------------------
def count_tables(stage: str, F: np.ndarray, y: np.ndarray, n_fine: list[int], k: int, maps: list[np.ndarray] | None = None,
                 edges: Iterable[tuple[int, int]] | None = None) -> np.ndarray:
    """The true counts of one client in the order of its vector, counted without the code of `marginal.py`: every record goes into exactly one
    cell of every table, so one record more or less changes each table by 1 (the sensitivity epsilon is computed with)."""
    A = F.shape[1]
    if stage == "fine":
        return np.concatenate([np.bincount(y * n_fine[j] + F[:, j], minlength=k * n_fine[j]) for j in range(A)])
    nc = [int(np.max(m)) + 1 for m in maps]
    C = [np.asarray(maps[j])[F[:, j]] for j in range(A)]
    if stage == "pairs":
        return np.concatenate([np.bincount(C[i] * nc[j] + C[j], minlength=nc[i] * nc[j]) for i in range(A) for j in range(i + 1, A)])
    return np.concatenate([np.bincount(C[0] * k + y, minlength=nc[0] * k)]
                          + [np.bincount((C[a] * nc[b] + C[b]) * k + y, minlength=nc[a] * nc[b] * k) for a, b in edges])


def noise_statistics(residuals: list[np.ndarray], mu: float) -> dict[str, float | None]:
    """The noise of the clients of one release (one array each) against Skellam noise of variance `mu` per cell and client: the variance ratio,
    and the largest distance in standard errors of the variance (all clients and each one) and of the mean. Values that are not whole numbers
    are not Skellam noise. Excess kurtosis of Skellam noise: 1 / mu."""
    n = sum(r.size for r in residuals)
    if not all(np.array_equal(r, np.rint(r)) for r in residuals) or (mu == 0 and any(np.any(r) for r in residuals)):
        return {"ratio": None, "z": float("inf"), "n": n}
    if mu == 0:
        return {"ratio": None, "z": 0.0, "n": n}
    z = lambda ratio, m: (ratio - 1) / math.sqrt((2 + 1 / mu) / m)                                        # noqa: E731
    ratio = sum(float(np.sum(r ** 2)) for r in residuals) / n / mu
    zs = [z(ratio, n), sum(float(r.sum()) for r in residuals) / math.sqrt(mu * n)] + [z(float(np.mean(r ** 2)) / mu, r.size) for r in residuals]
    return {"ratio": ratio, "z": float(max(map(abs, zs))), "n": n}


_DATA: dict[str, tuple] = {}


def _train(data_dir: str) -> tuple:
    from ppfeddata.models import marginal as mg

    if data_dir not in _DATA:
        d = Path(data_dir)
        schema = json.loads((d / "feature_schema.json").read_text(encoding="utf-8"))
        z, attrs = np.load(d / "train.npz"), mg.attributes(schema)
        _DATA[data_dir] = (mg.discretise_fine(z["X"], attrs, float(schema["settings"]["clip_sigma"])), z["y"].astype(np.int64), [a.n_fine for a in attrs], len(schema["label_map"]))
    return _DATA[data_dir]


def noise_run(rdir: Path, min_size: int) -> dict[str, Any]:
    """The noise of one FedDP-Marginal run through Flower, per release."""
    from ppfeddata.partition import dirichlet_partition, load_partition

    sp = json.loads((rdir / "spec.json").read_text(encoding="utf-8"))
    with open(rdir / "mg_model.pkl", "rb") as fh:
        m = pickle.load(fh)
    F, y, n_fine, k = _train(sp["data_dir"])
    parts, meta = load_partition(Path(sp["partition_path"]))
    if len(parts) != int(sp["num_clients"]):          # `robustness` wrote its 10 and 20 clients under the name of the main partition, which was drawn again later
        parts = dirichlet_partition(y, int(sp["num_clients"]), float(meta["alpha"]), int(sp["seed"]), min_size, k)[0]
    share, stages = float(m.info["noise_share"]), {}
    for st in STAGES:
        res = [np.load(rdir / f"client{i}_{st}.npy") - count_tables(st, F[idx], y[idx], n_fine, k, m.maps, m.edges) for i, idx in enumerate(parts)]
        stages[st] = noise_statistics(res, float(m.info["scales"][st]) * share)
    return {"run": rdir.name, "stages": stages}


def check_noise(cfg: dict[str, Any], n_jobs: int = 4) -> dict[str, Any]:
    from joblib import Parallel, delayed

    dirs = [p.parent for p in sorted(Path(cfg["compute"]["artifacts_dir"]).glob("MG*_*/mg_model.pkl")) if (p.parent / "spec.json").exists() and (p.parent / "client0_fine.npy").exists()]
    runs = Parallel(n_jobs=n_jobs)(delayed(noise_run)(d, int(cfg["fl"]["min_client_size"])) for d in dirs)
    return {"runs": runs, "bad": [r["run"] for r in runs if any(not s["z"] <= Z_LIMIT for s in r["stages"].values())]}


# --------------------------------------------------------------------------------------------------
# Choices
# --------------------------------------------------------------------------------------------------
def _best(rows: list[dict[str, Any]], key: str = "macro_f1_mean") -> dict[str, Any]:
    return max(rows, key=lambda r: float(r[key]))


def _beats_reference(rows: list[dict[str, Any]], is_ref: Callable[[dict[str, Any]], bool]) -> dict[str, Any] | None:
    """The rule of the option searches: the best row, kept only when it beats the reference by more than the larger seed std of the two."""
    ref, b = next(r for r in rows if is_ref(r)), _best(rows)
    return b if b["macro_f1_mean"] > ref["macro_f1_mean"] + max(b["macro_f1_std"], ref["macro_f1_std"]) else None


def _yaml(p: Path) -> dict[str, Any]:
    return (yaml.safe_load(p.read_text(encoding="utf-8")) or {}) if p.exists() else {}


def replay_choices(conf: Path) -> list[dict[str, Any]]:
    """Every recorded search under `conf`: the choice its rule gives from its recorded validation scores next to the choice it recorded."""
    out = []

    def add(search: str, recorded: Any, replayed: Any) -> None:
        out.append({"search": search, "recorded": recorded, "replayed": replayed, "same": recorded == replayed})
    searches = lambda name: (_yaml(conf / name).get("searches") or {}).items()                             # noqa: E731
    for e, s in searches("best_marginal.yaml"):
        b = _best(s["grid"], "macro_f1")
        add(f"bins and split, {e}", s["best"], {"bins": b["bins"], "split": b["split"]})
    for e, s in searches("best_marginal_refine.yaml"):
        b = _beats_reference(s["rows"], lambda r: r["alpha"] == 1 and not r["fuse"] and r["root"] == 0)
        add(f"post-processing, {e}", s["chosen"], b and {k: b[k] for k in ("alpha", "fuse", "root")})
    for e, s in searches("best_marginal_bn.yaml"):
        b = _beats_reference(s["rows"], lambda r: r["name"].startswith("tree"))
        add(f"network options, {e}", s["chosen_options"], b and b["options"])
    for e, units in searches("best_group_dp.yaml"):
        for u, s in units.items():
            if isinstance(s, dict) and s.get("rows"):
                add(f"rows per {u}, {e}", s["chosen_m"], _best(s["rows"])["m"])
    s = _yaml(conf / "best_marginal_nodp.yaml").get("nodp")
    if s:
        add("bins without DP", s["chosen_bins"], _best(s["rows"])["bins"])
    v = _yaml(conf / "best_cvae_dp.yaml")
    if v.get("verification"):
        runs = v["verification"]["runs"]
        top = max(r["val_f1"] for r in runs)
        add("CVAE for DP, candidates in real FL", v["selected"]["trial"], min((r for r in runs if r["val_f1"] >= top - 0.01), key=lambda r: r["val_elbo"])["trial"])
    return out


def runs_with_other_settings(cfg: dict[str, Any], conf: Path) -> list[str]:
    """Main FedDP-Marginal runs whose spec does not hold the bins and the split chosen for their epsilon."""
    from ppfeddata.eval.runs import run_id

    art, bad = Path(cfg["compute"]["artifacts_dir"]), []
    for s in (_yaml(conf / "best_marginal.yaml").get("searches") or {}).values():
        for name in ("MGs", "MGr"):
            for seed in cfg["seeds"]:
                p = art / run_id(f"{name}-eps{float(s['epsilon']):g}", int(seed), cfg["label_mode"]) / "spec.json"
                sp = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
                if sp and (sp["bins"], list(sp["split"])) != (s["best"]["bins"], list(s["best"]["split"])):
                    bad.append(p.parent.name)
    return bad


# --------------------------------------------------------------------------------------------------
# Origin of a number
# --------------------------------------------------------------------------------------------------
def producers(results_readme: str) -> dict[str, str]:
    """File name -> command, read from the tables of results/README.md."""
    out = {"summary.csv": "aggregate", "runs.csv": "the command of the run (column run_id)"}
    for line in results_readme.splitlines():
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line)[1:-1]]
        if len(cells) == 3 and cells[0].startswith("`"):
            out.update({Path(f).name: cells[1].replace("`", "") for f in re.findall(r"`([^`]+)`", cells[0])})
    return out


def _leaves(o: Any, path: str = "") -> Iterable[tuple[str, float]]:
    if isinstance(o, dict):
        for k, v in o.items():
            yield from _leaves(v, f"{path}.{k}" if path else str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o):
            tag = next((v[k] for k in ("label", "config", "run", "name", "id") if isinstance(v, dict) and isinstance(v.get(k), str)), str(i))
            yield from _leaves(v, f"{path}[{tag}]")
    elif isinstance(o, (int, float)) and not isinstance(o, bool) and math.isfinite(o):
        yield path, float(o)


def trace(text: str, words: Iterable[str] = (), root: Path = ROOT) -> list[dict[str, Any]]:
    """Every stored value that rounds to `text` as written (0.425: three decimals; a trailing % divides by 100), in the JSON results, the
    summary, the ledger and the search files. Each of `words` must occur in the file name or the place (upper and lower case alike)."""
    s = text.strip().rstrip("% ").replace("\u2212", "-").replace(",", "")
    want, half, scale = float(s), 0.5 * 10 ** -(len(s.split(".")[1]) if "." in s else 0) * (1 + 1e-9), 100.0 if text.strip().endswith("%") else 1.0
    results, low, hits = root / "results", [w.lower() for w in words], []
    readme = results / "README.md"
    who = producers(readme.read_text(encoding="utf-8") if readme.exists() else "")

    def take(file: str, where: str, v: float, cmd: str) -> None:
        if abs(v * scale - want) <= half and all(w in f"{file} {where}".lower() for w in low):
            hits.append({"file": file, "where": where, "value": v, "command": cmd})
    for p in sorted(results.glob("*.json")):
        for where, v in _leaves(json.loads(p.read_text(encoding="utf-8"))):
            take(f"results/{p.name}", where, v, who.get(p.name, "not listed in results/README.md"))
    for name, key in (("summary.csv", "config"), ("runs.csv", "run_id")):
        if (results / name).exists():
            df = pd.read_csv(results / name, low_memory=False)
            num = df.select_dtypes("number")
            for i, j in zip(*np.nonzero(np.abs(num.to_numpy(float) * scale - want) <= half)):
                take(f"results/{name}", f"{df[key].iloc[i]}.{num.columns[j]}", float(num.iat[i, j]), who[name])
    for p in sorted((root / "configs").glob("best_*.yaml")):
        for where, v in _leaves(_yaml(p)):
            take(f"configs/{p.name}", where, v, "the search named in configs/README.md")
    return hits
