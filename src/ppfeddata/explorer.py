"""Interactive page of the study (`explorer`): an animation of FedDP-Marginal and charts that follow epsilon and the class, in one HTML file without a
server, a library or a network request (SPEC_DEVIATIONS C.19).

`build` reads the recorded runs and keeps aggregates only (counts, shares, scores), never a data row; `render` puts them into the page:

- `flow`: seed 0, the first release (`fine`) of the framework's run at every epsilon, for one attribute (`FLOW_ATTR`): the true counts of every gateway
  (from the partition), the noise each gateway drew (its recorded vector minus its counts) and the tree the server built from the second release;
- `dist`: per class and attribute, the share of real training packets and of synthetic packets (seeds pooled) in the same bins, in raw units;
- `scores`, `conf`: the scorecard rows and the confusion matrices of the saved test predictions. `build` recomputes macro-F1 from the predictions and stops
  if it differs from the scorecard, so the page cannot show another number than the report;
- `gateways`: packets per gateway and class for every recorded non-IID level.

The masks of secure aggregation are not recorded by a run (the server never sees them), so the page draws its own pairwise masks modulo 2^32 and says so.

Output: `results/explorer.json` and `docs/index.html`. With `render_only` the page is rebuilt from the JSON, which needs no run artifacts.
"""
from __future__ import annotations

import json
import logging
import os
import pickle
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger("ppfeddata.explorer")

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = Path(__file__).with_name("explorer_page.html")
PAGE = ROOT / "docs" / "index.html"
JSON_NAME = "explorer.json"

EPS = (0.5, 1.0, 2.0, 5.0, 10.0, 20.0, None)          # None = no DP
FLOW_ATTR = "message_type"
ALPHAS = (0.1, 0.5, 10.0)
N_BINS = 10                                            # log-spaced bins of a numeric attribute
FEW_VALUES = 12                                        # up to this many distinct values, every value is its own bin
SHARE = 10_000                                         # shares are stored as integers out of this
F1_TOL = 1e-6


def eps_key(eps: float | None) -> str:
    return "none" if eps is None else f"{eps:g}"


# --------------------------------------------------------------------------------------------------
# Bins in raw units
# --------------------------------------------------------------------------------------------------
def make_bins(values: pd.Series) -> dict[str, Any]:
    """Bins of one attribute from the real training packets. Categories, flags and numeric columns with few values: one bin per value. Other numeric
    columns: a bin for 0 (if it occurs) and `N_BINS` bins of equal width in log10 between the 0.5 % and 99.5 % quantiles; the first and the last are open.
    Every attribute gets a last bin for packets that do not have the field."""
    v = values.dropna()
    if not pd.api.types.is_numeric_dtype(v) or v.nunique() <= FEW_VALUES:
        vals = sorted(v.unique().tolist(), key=lambda x: (0, float(x), "") if _is_number(x) else (1, 0.0, str(x)))
        return {"kind": "values", "values": vals}
    x = v.to_numpy(dtype=float)
    pos = x[x > 0]
    lo, hi = np.quantile(pos, [0.005, 0.995])
    edges = np.logspace(np.log10(lo), np.log10(hi), N_BINS + 1)
    if pd.api.types.is_integer_dtype(v):
        edges = np.unique(np.round(edges))
    return {"kind": "log", "zero": bool((x <= 0).any()), "edges": [float(f"{e:.4g}") for e in edges]}


def _is_number(x: Any) -> bool:
    try:
        float(x)
        return True
    except (TypeError, ValueError):
        return False


def shares(values: pd.Series, bins: dict[str, Any]) -> list[int]:
    """Share of the rows in every bin (out of `SHARE`), the last one for rows without the field. A value outside the bins of the real packets (a category
    the training split does not hold) goes to an extra bin before it, `other`."""
    n = len(values)
    if n == 0:
        raise ValueError("no rows")
    v = values.dropna()
    if bins["kind"] == "values":
        idx = {x: i for i, x in enumerate(bins["values"])}
        c = np.zeros(len(idx) + 1)
        for x, m in v.value_counts().items():
            c[idx.get(x, len(idx))] += m
    else:
        x = v.to_numpy(dtype=float)
        inner = np.asarray(bins["edges"][1:-1])
        c = np.bincount(np.searchsorted(inner, x[x > 0] if bins["zero"] else x, side="right"), minlength=len(inner) + 1).astype(float)
        c = np.concatenate([[float((x <= 0).sum())] if bins["zero"] else [], c, [0.0]])
    c = np.append(c, n - len(v))
    return [int(round(s)) for s in c / n * SHARE]


# --------------------------------------------------------------------------------------------------
# What the page shows, from the recorded runs
# --------------------------------------------------------------------------------------------------
def pick_configs(cfg: dict[str, Any], card: dict[str, Any]) -> dict[str, dict[str, dict[str, Any]]]:
    """Scorecard row of each generator at each epsilon: the framework (`framework_name`) and the CVAE route the README compares it with (the best one with
    DP at epsilon 1, 5 and 10, B3 without DP). An epsilon at which the CVAE was not run has no entry."""
    from ppfeddata.interpret_report import _pivot_facts
    from ppfeddata.tune_marginal import framework_name

    rows = {r["label"]: r for r in card["rows"]}
    pv = _pivot_facts(cfg)
    out: dict[str, dict[str, dict[str, Any]]] = {"mg": {}, "cvae": {}}
    for e in EPS:
        k = eps_key(e)
        out["mg"][k] = pv["mg_nodp"] if e is None else rows[framework_name(e)]
        if e is None:
            out["cvae"][k] = pv["b3"]
        elif e in pv["eps"]:
            if pv["eps"][e]["mg"]["label"] != out["mg"][k]["label"]:
                raise RuntimeError(f"epsilon {k}: the README compares {pv['eps'][e]['mg']['label']}, the page would show {out['mg'][k]['label']}")
            out["cvae"][k] = pv["eps"][e]["cvae"]
    return out


def run_name(row: dict[str, Any]) -> str:
    """`MGr-eps5-TSTR-mlp` -> `MGr-eps5`, the prefix of the run folders of the generator."""
    return str(row["tstr_config"]).rsplit("-TSTR-", 1)[0]


def confusion(cfg: dict[str, Any], config: str, y: np.ndarray, k: int, expect_f1: float | None) -> list[list[int]]:
    """Confusion matrix (rows = true class) of the saved test predictions, seeds added up. The mean macro-F1 over the seeds must be `expect_f1`."""
    from ppfeddata.eval.compare import MACRO_F1
    from ppfeddata.eval.runs import load_predictions, run_id

    conf = np.stack([np.bincount(y * k + load_predictions(cfg, run_id(config, s, cfg["label_mode"]))["y_pred"].astype(np.int64), minlength=k * k).reshape(k, k)
                     for s in cfg["seeds"]])
    f1 = float(MACRO_F1(conf).mean())
    if expect_f1 is not None and abs(f1 - expect_f1) > F1_TOL:
        raise RuntimeError(f"{config}: macro-F1 {f1:.6f} from the saved predictions, {expect_f1:.6f} in the scorecard; run `scorecard` again")
    return conf.sum(0).tolist()


def flow(cfg: dict[str, Any], names: dict[str, str], schema: dict[str, Any], X: np.ndarray, y: np.ndarray, seed: int) -> dict[str, Any]:
    """The first release for `FLOW_ATTR`, gateway by gateway, and the tree of the second one."""
    from ppfeddata.eval.runs import artifacts_dir, run_id
    from ppfeddata.fl.dp_stats import load_parts
    from ppfeddata.models import marginal as mg
    from ppfeddata.partition import partition_path

    attrs, k = mg.attributes(schema), len(schema["label_map"])
    F = mg.discretise_fine(X, attrs, float(schema["settings"]["clip_sigma"]))
    j = [a.name for a in attrs].index(FLOW_ATTR)
    a, start = attrs[j], sum(k * t.n_fine for t in attrs[:j])
    parts = load_parts(partition_path(cfg, float(cfg["fl"]["dirichlet_alpha"]), seed))
    true = np.stack([np.bincount(y[p] * a.n_fine + F[p, j], minlength=k * a.n_fine).reshape(k, a.n_fine) for p in parts])
    out: dict[str, Any] = {"attr": a.name, "values": [str(c) for c in schema["params"][a.name]["categories"]], "true": true.tolist(), "eps": {}}
    for key, name in names.items():
        d = artifacts_dir(cfg) / run_id(name, seed, cfg["label_mode"])
        vec = np.stack([np.load(d / f"client{c}_fine.npy")[start:start + k * a.n_fine].reshape(k, a.n_fine) for c in range(len(parts))])
        noise = np.rint(vec).astype(np.int64) - true
        with open(d / "mg_model.pkl", "rb") as fh:
            model = pickle.load(fh)
        if not np.array_equal(model.fine[j], (true + noise).sum(0)):
            raise RuntimeError(f"{name}: the released table is not the sum of the gateways' vectors")
        rounds = [json.loads(s) for s in (d / "mg_rounds.jsonl").read_text(encoding="utf-8").splitlines() if s.strip()]
        out["eps"][key] = {"noise": noise.tolist(), "sd": round(float(model.info["scales"]["fine"]) ** 0.5, 2), "root": int(model.info.get("root", 0)),
                           "tree": [[int(p), int(c)] for p, c in model.edges], "rounds": [{"stage": r["stage"], "values": r["n_values"]} for r in rounds]}
    out["attrs"] = [t.name for t in attrs]
    return out


def gateways(cfg: dict[str, Any], y: np.ndarray, k: int, seed: int) -> dict[str, list[list[int]]]:
    from ppfeddata.fl.dp_stats import load_parts
    from ppfeddata.partition import partition_path

    out = {}
    for al in ALPHAS:
        p = Path(partition_path(cfg, al, seed))
        if p.exists():
            out[f"{al:g}"] = [np.bincount(y[idx], minlength=k).tolist() for idx in load_parts(p)]
    return out


def _per_class(df: pd.DataFrame, bins: dict[str, Any], classes: list[str]) -> dict[str, list[list[int]]]:
    return {c: [shares(df.loc[df["label"] == lab, c], b) for lab in classes] for c, b in bins.items()}


def _synthetic_shares(files: list[Path], pre: Any, classes: list[str], bins: dict[str, Any]) -> dict[str, list[list[int]]]:
    """The seeds of one generator pooled, in raw units (one job of `build`)."""
    from ppfeddata.demo_lib import readable_table

    z = [np.load(f) for f in files]
    return _per_class(readable_table(np.concatenate([d["X"] for d in z]), np.concatenate([d["y"] for d in z]), pre, classes), bins, classes)


def build(cfg: dict[str, Any]) -> dict[str, Any]:
    from joblib import Parallel, delayed

    from ppfeddata import scorecard as sc
    from ppfeddata.demo_lib import load_assets, readable_table
    from ppfeddata.eval.runs import artifacts_dir, run_id
    from ppfeddata.readme_gen import results_facts

    res = Path(cfg["compute"]["runs_csv"]).parent
    card = sc._from_json(json.loads((res / "scorecard.json").read_text(encoding="utf-8")))
    facts = results_facts(json.loads((res / "interpretation.json").read_text(encoding="utf-8")), cfg)
    assets = load_assets(cfg)
    classes, seeds, seed = assets.classes, [int(s) for s in cfg["seeds"]], int(cfg["seeds"][0])
    tr, te, k = assets.data["train"], assets.data["test"], len(assets.classes)
    y, y_test = tr["y"].astype(np.int64), te["y"].astype(np.int64)
    picked = pick_configs(cfg, card)

    scores, conf = {}, {"real": confusion(cfg, "B0-rf", y_test, k, facts["b0"])}
    for g, by in picked.items():
        scores[g] = {e: {"config": r["label"], "classifier": r["tstr_classifier"], "f1": round(r["tstr_f1"], 4), "sd": round(r["tstr_f1_std"], 4),
                         "c2st": round(r["c2st"], 4), "rounds": int(r["rounds"]), "mb": round(r["bytes_per_round"] * r["rounds"] / 1e6, 3)} for e, r in by.items()}
        conf[g] = {e: confusion(cfg, r["tstr_config"], y_test, k, r["tstr_f1"]) for e, r in by.items()}

    real = readable_table(tr["X"], y, assets.pre, classes)
    cols = [c for c in real.columns if c != "label"]
    bins = {c: make_bins(real[c]) for c in cols}
    dist: dict[str, Any] = {"real": _per_class(real, bins, classes), "mg": {}, "cvae": {}}
    jobs = [(g, e, [artifacts_dir(cfg) / run_id(run_name(r), s, cfg["label_mode"]) / "synthetic.npz" for s in seeds]) for g, by in picked.items() for e, r in by.items()]
    done = Parallel(n_jobs=min(4, os.cpu_count() or 1))(delayed(_synthetic_shares)(files, assets.pre, classes, bins) for _, _, files in jobs)
    for (g, e, _), d in zip(jobs, done):
        dist[g][e] = d

    return {"classes": classes, "eps": [eps_key(e) for e in EPS], "seeds": seeds, "n_train": int(len(y)), "n_test": int(len(y_test)),
            "alpha": f"{float(cfg['fl']['dirichlet_alpha']):g}", "b0": round(facts["b0"], 4),
            "pooled": {lab: round(v, 4) for lab, v in facts["pooled"].items()}, "scores": scores, "conf": conf, "bins": bins, "dist": dist,
            "gateways": gateways(cfg, y, k, seed), "flow": flow(cfg, {e: run_name(r) for e, r in picked["mg"].items()}, assets.schema, tr["X"], y, seed)}


# --------------------------------------------------------------------------------------------------
# Page
# --------------------------------------------------------------------------------------------------
def render(data: dict[str, Any]) -> str:
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    page = TEMPLATE.read_text(encoding="utf-8")
    if page.count("__DATA__") != 1:
        raise RuntimeError("the template must hold __DATA__ exactly once")
    return page.replace("__DATA__", text)


def run(cfg: dict[str, Any], render_only: bool = False, page: str | Path | None = None) -> Path:
    js = Path(cfg["compute"]["runs_csv"]).parent / JSON_NAME
    if render_only:
        data = json.loads(js.read_text(encoding="utf-8"))
    else:
        data = build(cfg)
        js.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    out = Path(page) if page else PAGE
    out.write_text(render(data), encoding="utf-8", newline="\n")
    return out
