"""Selection experiment of SPEC_DEVIATIONS C.2-C.10 (`mg-select`): how every number of FedDP-Marginal is chosen, and whether the data used
before the federated releases breaks the federated setting.

Arms (C.5 (f)): encoding {PO: the study's encoding, fitted on the pooled train split; P0: phase 0, no statistic of the data,
`data/phase0.py`} x selection {central: coordinate search on the pooled validation split; fed: the same search on confusion matrices that
the gateways release with Skellam noise; rule: the rule of C.4 H7, computed from Release 1 alone, no search}. Every arm is decoded to the
measurement representation M of phase 0 (66 columns, no statistic of the data) and scored by the same random forest on the same real rows.

The procedure is the one written in the deviation log before the run (C.2 (d), C.3 (a), C.4 (a)-(f), C.5 (a), (e), C.7, C.8):

- one evaluation = one generator configuration run with the 18 seeds 0-17 (partition, noise, sampling and forest seed); its score is the
  mean val macro-F1 and its standard error combines the seeds (ddof 1) and a stratified bootstrap of the validation rows with the same
  resamples for every configuration;
- the one-standard-error rule picks inside the set of configurations whose mean is within one standard error of the best, by fewer
  released cells, then fewer synthetic rows, then larger pseudo-count, then fewer options (`choose`);
- coordinate search in the order of `PARAMS` from the configuration of the rule, cycles until nothing changes (at most `CYCLES`); the
  bin grids are powers of 2 up to the bounds of C.4 (a), extended while the best or the chosen value lies at an end and refined at the
  midpoints of the neighbouring intervals while the best mean changes by more than one standard error; the synthetic rows per class
  are the last coordinate (C.8), on a geometric grid anchored on the rule's value, with the same range check and refinement;
- after the selection at a point, the forest is tuned again on each arm's choice, and an arm whose settings change repeats its
  selection once with them (C.5 (a)); each arm then keeps its own forest;
- the grid of epsilon doubles from 1 and halves from 1 until the stop rules of C.3 (a) (judged on validation by R1), plus 5 and 10,
  plus geometric midpoints where two neighbours differ by R1;
- the test split is used once, by the configuration each arm chose.

Nothing here writes to the ledger. Cache and state live in `<work_dir>/mg_select/` (git-ignored); results go to `results/mg_select.json`.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import time
from dataclasses import asdict, dataclass, field, replace
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

import numpy as np

from ppfeddata.data import phase0 as p0
from ppfeddata.md_layout import save_report
from ppfeddata.models import marginal as mg

logger = logging.getLogger("ppfeddata.mg_select")

# --------------------------------------------------------------------------------------------------
# Protocol constants (each one is justified in SPEC_DEVIATIONS C.2-C.10)
# --------------------------------------------------------------------------------------------------
SEEDS = tuple(range(18))                                       # C.2 (e): power 0.807 for one seed std
STRUCTS = ("tree", "order2", "class_trees", "class_maps")      # C.4 (d)
EQUAL = (1 / 3, 1 / 3, 1 / 3)                                  # C.4 (b): coarsest simplex lattice with an interior point
O31_SPLITS = ((0.3, 0.1, 0.6), (0.5, 0.1, 0.4), (0.15, 0.05, 0.8))   # C.4 (b): the O3.1 splits, kept to compare with the earlier choice
PARAMS = ("b_coarse", "b_fine", "split", "struct", "fuse", "root", "alpha", "n_syn")   # C.7, C.8: order of the coordinate search
RF_PARAMS = ("n_trees", "max_features", "min_leaf")            # C.7, C.8: order of the forest search
CYCLES = 3                                                     # C.7: cap on the cycles of a coordinate search (reported when reached)
GUARD = 8                                                      # C.7: cap on extensions and halvings (reported when reached)
B_START = 1000                                                 # C.2 (f): first number of bootstrap resamples, then doubled
N_SYN_DOUBLINGS = 20                                           # C.7, C.8: cap of 2**20 synthetic rows per class (reported when reached)
TREE_DOUBLINGS = 14                                            # C.7: cap on the doubling of trees (reported when reached)
MEMORY_WAIT_S = 1800                                           # C.8 (d): how long a task that fits in the budget waits for free memory
MEMORY_POLL_S = 30                                             # C.8 (d): how often the free memory is read while waiting
FOREST_VERSION = 2                                             # C.9: chunked forests, out-of-bag score over the rows with a vote; in the
                                                               # cache names, so no result of version 1 (the forest fitted at once) is read
MECH = "skellam"


def pow2ceil(x: float) -> int:
    """Smallest power of 2 at or above x, at least 2 (C.4 (a))."""
    if not np.isfinite(x):
        return 1 << 30
    return max(2, 1 << int(math.ceil(math.log2(max(float(x), 1.0)))))


def pow2_range(lo: int, hi: int) -> list[int]:
    out, v = [], 2
    while v <= hi:
        if v >= lo:
            out.append(v)
        v *= 2
    return out


def _h(obj: Any) -> str:
    return hashlib.sha1(json.dumps(obj, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:16]


def _int_seed(*parts: Any) -> int:
    return int(hashlib.sha1("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:8], 16)


# --------------------------------------------------------------------------------------------------
# Configurations
# --------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Gen:
    """One generator configuration. `rule` = the sequential rule of C.4 H7 (B_fine, B_coarse and the split computed per seed from its
    own Release 1; the three fields are then unused). `nodp` = the same configuration released without noise (the upper reference of
    C.3 (a)); `sub` = training rows subsampled by 4**sub (C.3 (f)); `view` = "study" or "block" (H5). `n_syn` = synthetic rows per class
    (C.8); 0 = the rule of C.8 (b), computed per seed from its own Release 1 (`rule_rows`); the rule arm always uses 0."""
    enc: str = "PO"
    b_fine: int = 64
    b_coarse: int = 16
    split: tuple[float, float, float] = (0.3, 0.1, 0.6)
    struct: str = "tree"
    fuse: bool = False
    root: str = "first"
    alpha: float = 1.0
    eps: float = 1.0
    rule: bool = False
    nodp: bool = False
    sub: int = 0
    view: str = "study"
    n_syn: int = 5000

    def norm(self) -> "Gen":
        s = np.asarray(self.split, dtype=float)
        s = tuple(float(round(v, 10)) for v in s / s.sum()) if s.sum() > 0 else (0.0, 0.0, 0.0)
        g = replace(self, split=s, alpha=float(f"{self.alpha:.10g}"), eps=float(f"{self.eps:.10g}"), b_fine=int(self.b_fine),
                    b_coarse=int(self.b_coarse), n_syn=int(self.n_syn))
        if g.rule:
            g = replace(g, b_fine=0, b_coarse=0, split=(0.0, 0.0, 0.0), n_syn=0)
        if g.struct != "tree" or g.nodp:
            g = replace(g, fuse=False, root="first")        # fusion and root exist for the tree; without noise they change nothing
        return g

    @property
    def key(self) -> str:
        return _h(asdict(self.norm()))

    def options(self) -> int:
        return int(self.struct != "tree") + int(self.fuse) + int(self.root == "mi")

    def label(self) -> str:
        g = self.norm()
        if g.rule:
            core = "rule"
        else:
            core = f"Bf{g.b_fine}-Bc{g.b_coarse}-w({g.split[0]:.3f},{g.split[1]:.3f},{g.split[2]:.3f})"
        opt = f"{g.struct}{'-fuse' if g.fuse else ''}{'-mi' if g.root == 'mi' else ''}-a{g.alpha:g}-n{g.n_syn if g.n_syn else 'rule'}"
        tag = ("-nodp" if g.nodp else "") + (f"-sub{g.sub}" if g.sub else "") + (f"-{g.view}" if g.view != "study" else "")
        return f"{g.enc}-eps{g.eps:g}-{core}-{opt}{tag}"


@dataclass(frozen=True)
class RF:
    """Forest settings (C.5 (a)); the study's are 100 trees, max_features sqrt, leaves of 1 row. The synthetic rows per class belong to the
    configuration (`Gen.n_syn`, C.8)."""
    n_trees: int = 100
    max_features: Any = "sqrt"
    min_leaf: int = 1

    @property
    def key(self) -> str:
        return _h(asdict(self))


# --------------------------------------------------------------------------------------------------
# Data: pooled rows of the three splits, the two encodings, the views
# --------------------------------------------------------------------------------------------------
NUMERIC_N = len(p0.NUMERIC)
A_ATTR = len(p0.NUMERIC) + len(p0.BINARY) + len(p0.FLAGGED) + len(p0.CATEGORIES)   # 37 attributes, from the rule of C.6 (f)


def _po_parts(X: np.ndarray, schema: dict[str, Any]) -> tuple[np.ndarray, np.ndarray]:
    """Numeric standardised values [n, 13] and codes of the 24 other attributes [n, 24] of the study's encoding."""
    attrs = mg.attributes(schema)
    num = np.stack([X[:, a.start] for a in attrs if a.kind == "numeric"], 1).astype(np.float64)
    cat = []
    for a in attrs:
        if a.kind == "flag":
            cat.append((X[:, a.start] >= 0.5).astype(np.int16))
        elif a.kind == "categorical":
            cat.append(X[:, a.start:a.start + a.width].argmax(1).astype(np.int16))
    return num, np.stack(cat, 1)


def _p0_parts(p: p0.Parsed) -> tuple[np.ndarray, np.ndarray]:
    num = np.stack([p.numeric[c] for c in p0.NUMERIC], 1).astype(np.float64)
    cat = [p.binary[c].astype(np.int16) for c in p0.BINARY] + [(~p.present[c]).astype(np.int16) for c in p0.FLAGGED]
    cat += [p.category[c].astype(np.int16) for c in p0.CATEGORIES]
    return num, np.stack(cat, 1)


def _concat_parsed(ps: Sequence[p0.Parsed]) -> p0.Parsed:
    cat = lambda d: {k: np.concatenate([getattr(p, d)[k] for p in ps]) for k in getattr(ps[0], d)}   # noqa: E731
    return p0.Parsed(cat("numeric"), cat("present"), cat("binary"), cat("category"), sum(p.n for p in ps), {})


class Data:
    """Writes the arrays the workers read (memory-mapped) to `<work_dir>/mg_select/arrays/` and holds the views."""

    def __init__(self, cfg: dict[str, Any], seeds: Sequence[int] = SEEDS):
        import pandas as pd

        from ppfeddata.data.preprocess import load_decisions, processed_dir
        from ppfeddata.data.split_sample import interim_dir
        from ppfeddata.eval.baselines import check_fit_on_train

        # C.6 (f): the attribute rule must give the 25 columns of the decisions file, in CSV order, or nothing runs
        dec_path = Path(cfg.get("harmonize", {}).get("decisions_path", "./configs/feature_decisions.yaml"))
        self.attribute_rule = p0.check_attribute_rule(load_decisions(dec_path))
        self.cfg, self.seeds = cfg, tuple(int(s) for s in seeds)
        self.dir = Path(cfg["paths"]["work_dir"]) / "mg_select"
        self.arr = self.dir / "arrays"
        self.arr.mkdir(parents=True, exist_ok=True)
        pdir = processed_dir(cfg)
        self.schema_path = pdir / "feature_schema.json"
        self.schema = json.loads(self.schema_path.read_text(encoding="utf-8"))
        npz = {s: np.load(pdir / f"{s}.npz", allow_pickle=True) for s in ("train", "val", "test")}
        check_fit_on_train(self.schema, {s: {"y": npz[s]["y"]} for s in npz})
        self.k = len(self.schema["label_map"])
        self.n = {s: len(npz[s]["y"]) for s in npz}
        self.off = {"train": 0, "val": self.n["train"], "test": self.n["train"] + self.n["val"]}
        meta_path = self.arr / "meta.json"
        sig = {"n": self.n, "schema": _h(self.schema), "phase0": _h([list(p0.NUMERIC.items()), p0.BINARY, p0.FLAGGED, p0.CATEGORIES]),
               "npz": {s: os.path.getmtime(pdir / f"{s}.npz") for s in npz}}
        cols = ["group_id", "class11", "epoch_time", "stream_id"]
        self.frames = {s: pd.read_parquet(interim_dir(cfg) / f"{s}.parquet") for s in npz}
        for s in npz:
            if not (self.frames[s]["group_id"].astype(str).to_numpy() == npz[s]["group_id"]).all():
                raise ValueError(f"{s}: the rows of the interim parquet file and of the processed npz file differ")
        self.info = {s: self.frames[s][cols].copy() for s in npz}
        # the TCP stream of every row, in the order of the pooled arrays (train, val, test): the bootstrap over whole streams (C.10 (e))
        self.stream_pool = (np.concatenate([np.asarray(npz[s]["stream_id"]).astype(str) for s in ("train", "val", "test")])
                            if all("stream_id" in npz[s].files for s in npz) else None)
        if not meta_path.exists() or json.loads(meta_path.read_text(encoding="utf-8")).get("sig") != sig:
            parsed = _concat_parsed([p0.parse(self.frames[s]) for s in ("train", "val", "test")])
            X = np.concatenate([npz[s]["X"] for s in ("train", "val", "test")]).astype(np.float64)
            po_num, po_cat = _po_parts(X, self.schema)
            p0_num, p0_cat = _p0_parts(parsed)
            arrays = {"po_num": po_num, "po_cat": po_cat, "p0_num": p0_num, "p0_cat": p0_cat, "M": p0.measurement(parsed),
                      "y": np.concatenate([npz[s]["y"] for s in ("train", "val", "test")]).astype(np.int8)}
            for name, a in arrays.items():
                np.save(self.arr / f"{name}.npy", a)
            meta_path.write_text(json.dumps({"sig": sig, "parse_report": parsed.report if parsed.report else {}}, default=str), encoding="utf-8")
        self.y = np.load(self.arr / "y.npy").astype(np.int64)
        self._views: dict[str, dict[int, dict[str, np.ndarray]]] = {}

    # ---- views: train / val / test row indices into the pooled arrays, and the Dirichlet partition of the training rows, per seed
    def view(self, name: str) -> dict[int, dict[str, Any]]:
        if name in self._views:
            return self._views[name]
        path = self.arr / f"view_{name}.npz"
        fl = self.cfg["fl"]
        sig = _h([name, list(self.seeds), fl, self.n])
        if path.exists() and str(np.load(path)["sig"]) == sig:
            z = np.load(path)
            out = {s: {"train": z[f"{s}_train"], "val": z[f"{s}_val"], "test": z[f"{s}_test"],
                       "parts": [z[f"{s}_part{j}"] for j in range(int(fl["num_clients"]))],
                       "val_parts": [z[f"{s}_vpart{j}"] for j in range(int(fl["num_clients"]))]} for s in self.seeds}
        else:
            out = {s: self._make_view(name, s) for s in self.seeds}
            flat = {"sig": np.array(sig)}
            for s, v in out.items():
                flat.update({f"{s}_train": v["train"], f"{s}_val": v["val"], f"{s}_test": v["test"]})
                flat.update({f"{s}_part{j}": p for j, p in enumerate(v["parts"])})
                flat.update({f"{s}_vpart{j}": p for j, p in enumerate(v["val_parts"])})
            np.savez(path, **flat)
        self._views[name] = out
        return out

    def _make_view(self, name: str, seed: int) -> dict[str, Any]:
        from ppfeddata.partition import dirichlet_partition

        fl = self.cfg["fl"]
        K, a, ms = int(fl["num_clients"]), float(fl["dirichlet_alpha"]), int(fl["min_client_size"])
        if name == "study":
            tr = np.arange(self.n["train"])
            va = self.off["val"] + np.arange(self.n["val"])
            te = self.off["test"] + np.arange(self.n["test"])
        elif name == "block":
            tr, va = self._block_rows(seed)
            te = self.off["test"] + np.arange(self.n["test"])
        else:
            raise ValueError(name)
        parts, _ = dirichlet_partition(self.y[tr], K, a, seed, ms, self.k)
        # the validation rows over the gateways by the same procedure (C.5 (e)); a gateway's minimum is the training minimum scaled to the
        # validation size (the sums do not depend on the partition, C.3 (e))
        vparts, _ = dirichlet_partition(self.y[va], K, a, seed, max(1, ms * len(va) // len(tr)), self.k)
        return {"train": tr, "val": va, "test": te, "parts": [tr[p] for p in parts], "val_parts": [va[p] for p in vparts]}

    def _block_rows(self, seed: int) -> tuple[np.ndarray, np.ndarray]:
        """H5: the training and validation rows of the group-split sub-classes (NORMAL, BCF_DoS, BCF_DDoS) drawn again by block of the
        same capture with the procedure of `split-check` (R.12); the other sub-classes keep their rows."""
        from ppfeddata.split_check import block_candidates, block_draw

        res = Path(self.cfg["compute"]["runs_csv"]).parent
        manifest = json.loads((res / "manifests" / f"split_manifest_{self.cfg['label_mode']}.json").read_text(encoding="utf-8"))
        subs = [s for s, v in manifest["subclasses"].items() if v["split_kind"] == "group"]
        quota = manifest["quota_actual"]
        pool_sub = np.concatenate([self.info[s]["class11"].astype(str).to_numpy() for s in ("train", "val", "test")])
        pool_grp = np.concatenate([self.info[s]["group_id"].astype(str).to_numpy() for s in ("train", "val", "test")])
        pool_str = np.concatenate([self.info[s]["stream_id"].astype(str).to_numpy() for s in ("train", "val", "test")])
        pool_time = np.concatenate([pd_num(self.info[s]["epoch_time"]) for s in ("train", "val", "test")])
        tr0, va0 = np.arange(self.n["train"]), self.off["val"] + np.arange(self.n["val"])
        tr = [tr0[~np.isin(pool_sub[tr0], subs)]]
        va = [va0[~np.isin(pool_sub[va0], subs)]]
        rng = np.random.default_rng([seed, 5])
        test_rows = np.zeros(len(pool_sub), bool)
        test_rows[self.off["test"]:] = True
        for i, s in enumerate(subs):
            rows = np.flatnonzero((pool_sub == s) & ~test_rows)
            n_va = int(quota[s]["val"])
            cand = block_candidates(pool_grp[rows], pool_time[rows], pool_str[rows], n_va, np.random.default_rng([seed, i]))
            n_tr = min(int(quota[s]["train"]), len(cand[0]))
            a, b = block_draw(cand, n_tr, n_va, rng)
            tr.append(rows[a])
            va.append(rows[b])
            if set(pool_str[rows[a]]) & set(pool_str[rows[b]]):
                raise AssertionError(f"block/{s}: a TCP stream is in both splits")
        return np.sort(np.concatenate(tr)), np.sort(np.concatenate(va))

    def task_base(self) -> dict[str, Any]:
        return {"arr": str(self.arr.resolve()), "schema": str(self.schema_path.resolve()), "k": self.k,
                "delta": float(self.cfg["dp"]["delta"]), "K": int(self.cfg["fl"]["num_clients"])}


def pd_num(s) -> np.ndarray:
    import pandas as pd

    return pd.to_numeric(s, errors="coerce").fillna(0.0).to_numpy(float)


# --------------------------------------------------------------------------------------------------
# Worker: one configuration, one seed
# --------------------------------------------------------------------------------------------------
@lru_cache(maxsize=4)
def _arrays(path: str) -> dict[str, np.ndarray]:
    return {n: np.load(Path(path) / f"{n}.npy", mmap_mode="r") for n in ("po_num", "po_cat", "p0_num", "p0_cat", "M", "y")}


@lru_cache(maxsize=4)
def _views(path: str, name: str) -> dict[str, np.ndarray]:
    return dict(np.load(Path(path) / f"view_{name}.npz"))


@lru_cache(maxsize=2)
def _schema(path: str) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


@lru_cache(maxsize=64)
def encoding(enc: str, b_fine: int, schema_path: str, draw: str = "int"):
    """Attributes, numeric coding and decoder of an encoding at `b_fine` fine bins. `draw` = "int" (uniform over the integers of the bin,
    C.4 (h)) or "log" (uniform on the scale of the bins, the earlier draw, run as a check)."""
    if enc == "P0":
        e = p0.P0Encoding(int(b_fine))
        edges = [e.edges[c] for c in p0.NUMERIC]

        def num_codes(x: np.ndarray) -> np.ndarray:
            return np.stack([np.clip(np.searchsorted(ed, x[:, j], side="right") - 1, 0, len(ed) - 2) for j, ed in enumerate(edges)], 1)
    elif enc == "PO":
        e = p0.POEncoding(_schema(schema_path), int(b_fine))
        clip, B = e.clip, int(b_fine)

        def num_codes(x: np.ndarray) -> np.ndarray:
            return np.clip(np.floor((x + clip) / (2 * clip) * B), 0, B - 1).astype(np.int64)
    else:
        raise ValueError(enc)
    e.draw = draw
    return e, num_codes


def _decode(e, F: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    if getattr(e, "draw", "int") == "int":
        return e.decode(F, rng)
    return _decode_log(e, F, rng)


def _decode_log(e, F: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """The check of C.4 (h): a fine bin becomes a uniform draw on the scale of its bins, rounded to an integer."""
    n = len(F)
    Fi = F.copy()
    base = e.decode(F, np.random.default_rng(0))                 # non-numeric columns and the clipping of the encoding
    if [a.name for a in e.attrs[:NUMERIC_N]] != list(p0.NUMERIC):
        raise ValueError("the numeric attributes must come first, in the order of the M columns")
    for j, a in enumerate(e.attrs):
        if a.kind != "numeric":
            continue
        if e.name == "P0":
            g, ginv = p0.scale_fn(p0.NUMERIC[a.name][2])
            ed = e.edges[a.name]
            left, right = ed[Fi[:, j]], ed[Fi[:, j] + 1]
            t0, t1 = g(left), g(right)
            base[:, j] = np.clip(np.floor(ginv(t0 + rng.random(n) * (t1 - t0))), left, right - 1)
        else:
            from ppfeddata.models.generate import decode_numeric

            p = e.schema["params"][a.name]
            z = -e.clip + (Fi[:, j] + rng.random(n)) * (2 * e.clip / a.n_fine)
            unit = p0.TICKS_PER_S if a.name in p0.TIME_COLS else 1
            x = np.rint(decode_numeric(z, p) * unit)
            base[:, j] = np.clip(x, np.rint(p["raw_min"] * unit), np.rint(p["raw_max"] * unit))
    return base


def _train_rows(view: dict[str, np.ndarray], seed: int, sub: int, y: np.ndarray, K: int) -> list[np.ndarray]:
    parts = [view[f"{seed}_part{j}"] for j in range(K)]
    if not sub:
        return parts
    tr = view[f"{seed}_train"]
    keep = []
    rng = np.random.default_rng([seed, 4 ** sub, 31])
    for c in np.unique(y[tr]):
        rows = tr[y[tr] == c]
        keep.append(rng.choice(rows, size=max(1, len(rows) // 4 ** sub), replace=False))
    keep = np.sort(np.concatenate(keep))
    return [np.intersect1d(p, keep) for p in parts]


def rule_rows(n_hat: Sequence[float], k: int) -> int:
    """C.8 (b): synthetic rows per class of the rule arm and of the start of the searches. The class totals read from Release 1 (a negative
    noisy total counts as 0) are summed and divided by the number of classes, so the balanced synthetic set (C.5 (c)) has as many rows as
    the real training rows of all gateways, the rows the real-data baseline trains on. Post-processing of Release 1: no epsilon."""
    return max(1, int(round(float(np.clip(np.asarray(n_hat, dtype=float), 0.0, None).sum()) / int(k))))


def rule_scales(n_hat: np.ndarray, mu1: float, eps: float, delta: float, A: int) -> dict[str, Any]:
    """The rule of C.4 H7 after Release 1 (noise mu1, the share 1/3 of the equal split): the split of the rest of the budget between
    Releases 2 and 3 that equalises their signal-to-noise ratio (omega_2 / omega_3 = (m_2 / m_3) (n_min / N)^2, which does not depend on
    B_coarse), scaled so that the composed epsilon equals the target, and B_coarse at its bound sqrt(n_max / sigma_3)."""
    sizes = mg.stage_sizes(A)
    m1, m2, m3 = sizes["fine"], sizes["pairs"], sizes["edges"]
    N, nmin, nmax = float(n_hat.sum()), float(max(n_hat.min(), 1.0)), float(max(n_hat.max(), 1.0))
    r = (m2 / m3) * (nmin / N) ** 2
    s2, s3 = r / (1 + r), 1 / (1 + r)
    mus = lambda t: (m2 / (2 * t * s2), m3 / (2 * t * s3))          # noqa: E731
    eps_of = lambda t: mg.skellam_eps([(m1, mu1), (m2, mus(t)[0]), (m3, mus(t)[1])], delta)   # noqa: E731
    if mg.skellam_eps([(m1, mu1)], delta) >= eps:
        raise ValueError("Release 1 alone uses the whole budget")
    lo, hi = mg.BISECT_LO, 1.0
    while eps_of(hi) <= eps:
        lo, hi = hi, hi * 2
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if eps_of(mid) <= eps else (lo, mid)
        if hi - lo < mg.BISECT_TOL * hi:
            break
    mu2, mu3 = mus(lo)
    w = np.array([m1 / mu1, m2 / mu2, m3 / mu3])
    return {"scales": {"fine": float(mu1), "pairs": float(mu2), "edges": float(mu3)}, "split": tuple(float(v) for v in w / w.sum()),
            "b_coarse_bound": pow2ceil(math.sqrt(nmax / math.sqrt(mu3))), "eps": float(eps_of(lo))}


def _fit(t: dict[str, Any], gen: Gen, seed: int, arrs, view) -> tuple[Any, dict[str, Any], Any]:
    """Fit of one seed; returns (model, info, encoding)."""
    from ppfeddata.models import marginal_bn as bn

    k, delta, K = t["k"], t["delta"], t["K"]
    y = np.asarray(arrs["y"], dtype=np.int64)
    parts = _train_rows(view, seed, gen.sub, y, K)
    num_all = arrs["po_num" if gen.enc == "PO" else "p0_num"]
    cat_all = arrs["po_cat" if gen.enc == "PO" else "p0_cat"]
    yc = [y[p] for p in parts]
    info: dict[str, Any] = {}
    eps = None if (gen.nodp and not gen.rule) else gen.eps
    if gen.rule:
        # Release 1 in two parts at the noise of the equal split: the 24 tables of flags and categories, then the 13 numeric tables at
        # B_fine = the bound n_max / sigma_1 read from the first part (C.4 (a), H7)
        e0, _ = encoding(gen.enc, 2, t["schema"])
        A = len(e0.attrs)
        mu1 = mg.noise_scales(gen.eps, delta, A, EQUAL, MECH)["fine"]
        rng = np.random.default_rng([seed, 4241, 77])
        nn_attrs = e0.attrs[NUMERIC_N:]
        Cc = [np.asarray(cat_all[p], dtype=np.int64) for p in parts]
        noise = 0.0 if gen.nodp else mu1
        r1a_noisy = mg._noisy_sum([mg.client_tables("fine", C, yy, nn_attrs, k) for C, yy in zip(Cc, yc)], mu1, 1.0 / K, rng, MECH)
        n_hat = mg.class_totals(r1a_noisy, nn_attrs)
        b_fine = pow2ceil(float(n_hat.max()) / math.sqrt(mu1))
        e, num_codes = encoding(gen.enc, b_fine, t["schema"])
        Fc = [np.hstack([num_codes(np.asarray(num_all[p])), C]) for p, C in zip(parts, Cc)]
        r1b = mg._noisy_sum([mg.client_tables("fine", F[:, :NUMERIC_N], yy, e.attrs[:NUMERIC_N], k) for F, yy in zip(Fc, yc)], noise, 1.0 / K, rng, MECH)
        r1a = r1a_noisy if not gen.nodp else [sum(tt) for tt in zip(*[mg.client_tables("fine", C, yy, nn_attrs, k) for C, yy in zip(Cc, yc)])]
        rs = rule_scales(n_hat, mu1, gen.eps, delta, A)
        b_coarse = min(rs["b_coarse_bound"], b_fine)
        sc = {s: 0.0 for s in mg.STAGES} if gen.nodp else rs["scales"]
        model = mg.fit_codes(Fc, yc, e.attrs, k, None if gen.nodp else gen.eps, delta, bins=b_coarse, split=rs["split"], seed=seed,
                             mechanism=MECH, clip=getattr(e, "clip", 0.0), scales=sc, fine_tables=list(r1b) + list(r1a))
        model.info["root"] = 0
        info.update(rule={"b_fine": int(b_fine), "b_coarse": int(b_coarse), "split": list(rs["split"]), "scales": rs["scales"],
                          "eps_composed": rs["eps"]}, n_hat=n_hat.tolist())
        model = mg.refine(model, alpha=gen.alpha, fuse=False, root=0)
        return model, info, e
    e, num_codes = encoding(gen.enc, gen.b_fine, t["schema"])
    Fc = [np.hstack([num_codes(np.asarray(num_all[p])), np.asarray(cat_all[p], dtype=np.int64)]) for p in parts]
    clip = getattr(e, "clip", 0.0)
    if gen.struct == "tree":
        model = mg.fit_codes(Fc, yc, e.attrs, k, eps, delta, bins=gen.b_coarse, split=gen.split, seed=seed, mechanism=MECH, clip=clip)
        info["n_hat"] = mg.class_totals(model.fine, e.attrs).tolist()
        model = mg.refine(model, alpha=gen.alpha, fuse=gen.fuse and eps is not None, root="mi" if (gen.root == "mi" and eps is not None) else 0)
    else:
        bf = gen.b_fine

        def class_bins(n_c: np.ndarray, sc: dict[str, float]) -> list[int]:
            s3 = math.sqrt(sc["edges"]) if sc["edges"] > 0 else 0.0
            return [min(bf, pow2ceil(math.sqrt(max(float(n), 1.0) / s3)) if s3 > 0 else bf) for n in n_c]

        kw = {"order2": {"degree": 2}, "class_trees": {"class_trees": True}, "class_maps": {"class_maps": True}}[gen.struct]
        model = bn.fit_codes(Fc, yc, e.attrs, k, eps, delta, bins=gen.b_coarse, split=gen.split, seed=seed, mechanism=MECH,
                             fine=gen.b_fine, clip=clip, class_bins=class_bins, **kw)
        info["n_hat"] = mg.class_totals(model.fine, e.attrs).tolist()
    return model, info, e


def chunked_forest(X: np.ndarray, y: np.ndarray, params: dict[str, Any], seed: int, n_trees: int, chunk: int, jobs: int,
                   evals: dict[str, np.ndarray] | None = None, oob_trees: Sequence[int] | None = None) -> dict[str, Any]:
    """C.9: the random forest of scikit-learn (bootstrap, `random_state` = seed) fitted `chunk` trees at a time by warm start; after each
    chunk every new tree adds its class probabilities to the sums of the rows in `evals` and of its out-of-bag rows, then is dropped, so
    at most `chunk` fitted trees are held. Tree i draws the same seed as in the forest fitted at once (the warm start skips the seeds of
    the trees already made) and the sums run over the trees in the same order as scikit-learn with one job, so the predicted labels, the
    probabilities and the out-of-bag decision of scikit-learn come out bit for bit (checked against the forest fitted at once by
    `tests/test_mg_select.py` and against the cache of version 1, C.9). `jobs` threads fit the trees of a chunk and predict them; their
    results are added in tree order.
    Returns "pred" (labels of each item of `evals`) and, for every count in `oob_trees`, "oob" (macro-F1 over the rows with at least
    one out-of-bag vote), "unvoted" (rows without a vote) and "oob_class0" (scikit-learn's own rule, which gives those rows zero
    probabilities, hence class 0: what version 1 scored)."""
    import warnings

    from joblib import Parallel, delayed
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.ensemble._forest import _generate_unsampled_indices

    from ppfeddata.eval.compare import per_class_f1

    X32 = np.ascontiguousarray(X, dtype=np.float32)               # the copy scikit-learn's fit and predict make, made once
    E32 = {w: np.ascontiguousarray(v, dtype=np.float32) for w, v in (evals or {}).items()}
    counts = sorted({int(v) for v in (oob_trees or [])})
    n_trees, chunk, n = int(n_trees), max(1, int(chunk)), len(y)
    if counts and counts[-1] > n_trees:
        raise ValueError("an out-of-bag count above the trees of the forest")
    clf = RandomForestClassifier(n_estimators=1, random_state=seed, n_jobs=jobs, warm_start=True, oob_score=False, bootstrap=True, **params)
    stops = sorted(set(counts) | set(range(chunk, n_trees, chunk)) | {n_trees})
    par = Parallel(n_jobs=jobs, prefer="threads", return_as="generator")
    sums: dict[str, np.ndarray] = {}
    oob_sum = votes = None
    out: dict[str, Any] = {"pred": {}, "oob": {}, "unvoted": {}, "oob_class0": {}}
    done = 0
    for stop in stops:
        clf.set_params(n_estimators=stop)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            clf.fit(X32, y)
        c = len(clf.classes_)
        if oob_sum is None:
            sums = {w: np.zeros((len(v), c)) for w, v in E32.items()}
            oob_sum, votes = np.zeros((n, c)), np.zeros(n, dtype=np.int64)
            y_idx = np.searchsorted(clf.classes_, y)              # the labels as the forest's class indices
        new = [clf.estimators_[i] for i in range(done, stop)]
        for w, V in E32.items():
            for p in par(delayed(e.predict_proba)(V, check_input=False) for e in new):
                sums[w] += p
        if counts:
            idx = [_generate_unsampled_indices(e.random_state, n, clf._n_samples_bootstrap, clf._sample_weight) for e in new]
            for i_, p in zip(idx, par(delayed(e.predict_proba)(X32[i_], check_input=False) for e, i_ in zip(new, idx))):
                oob_sum[i_] += p
                votes[i_] += 1
        for i in range(done, stop):
            clf.estimators_[i] = None                             # the warm start needs only the number of trees made
        del new
        done = stop
        if stop in counts:
            d = oob_sum / np.maximum(votes, 1)[:, None]           # scikit-learn divides the rows without a vote by 1
            for key, ok in (("oob", votes > 0), ("oob_class0", np.ones(n, dtype=bool))):
                conf = np.bincount(y_idx[ok] * c + d[ok].argmax(1), minlength=c * c).reshape(c, c)
                out[key][stop] = float(per_class_f1(conf).mean())
            out["unvoted"][stop] = int((votes == 0).sum())
    for w, s in sums.items():
        out["pred"][w] = clf.classes_.take((s / n_trees).argmax(1))   # scikit-learn averages, then takes the first largest
    return out


def seed_task(t: dict[str, Any]) -> dict[str, Any]:
    """One configuration and one seed: fit, sample `gen.n_syn` rows per class (or the rule of C.8 (b) from this seed's Release 1), decode to
    M, train the forest (`chunked_forest`, `t["rf_chunk"]` trees at a time, C.9), predict the requested rows.
    `t["what"]` lists any of "val", "test", "perm_val", "perm_test" (perm = the same forest settings on the same synthetic rows with
    permuted labels, the chance level of C.3 (a)), "oob" (out-of-bag macro-F1 on the synthetic rows with at least one out-of-bag vote
    for every number of trees in `t["oob_trees"]`, C.5 (a), C.9). `t["const"]` moves numerical constants of `marginal.py` for this task only (C.4 (g))."""
    old_const = {n: getattr(mg, n) for n in t.get("const", {})}
    try:
        for n, v in t.get("const", {}).items():
            setattr(mg, n, v)
        return _seed_task(t)
    finally:
        for n, v in old_const.items():
            setattr(mg, n, v)


def _seed_task(t: dict[str, Any]) -> dict[str, Any]:
    from ppfeddata.models import marginal_bn as bn

    t0 = time.perf_counter()
    gen, rf, seed = Gen(**{**t["gen"], "split": tuple(t["gen"]["split"])}), RF(**t["rf"]), int(t["seed"])
    arrs = _arrays(t["arr"])
    view = _views(t["arr"], gen.view)
    model, info, e = _fit(t, gen, seed, arrs, view)
    t_fit = time.perf_counter() - t0
    e = encoding(e.name, int(e.b_fine), t["schema"], t.get("draw", "int"))[0]
    n_pc = int(gen.n_syn) if gen.n_syn else rule_rows(info["n_hat"], t["k"])
    counts = [n_pc] * t["k"]
    if isinstance(model, mg.MarginalModel):
        F, ys, rng = mg.sample_codes(model, counts, seed)
    else:
        F, ys, rng = bn.sample_codes(model, counts, seed, alpha=gen.alpha)
    Ms = _decode(e, F, rng)
    out: dict[str, Any] = {"seed": seed, "cells": int(model.info["n_cells"]), "eps": model.info.get("eps"), "n_syn": n_pc,
                           "eps_one_honest": model.info.get("eps_one_honest"), "scales": model.info.get("scales"), **info}
    M = arrs["M"]
    mf = rf.max_features if not isinstance(rf.max_features, (int, np.integer)) else int(min(rf.max_features, Ms.shape[1]))
    nj = int(t.get("rf_jobs", 1))
    params = {"max_features": mf, "min_samples_leaf": rf.min_leaf}
    what = t["what"]
    if any(w in what for w in ("val", "test")):
        chunk = int(t.get("rf_chunk") or rf.n_trees)
        ev = {w: M[view[f"{seed}_{w}"]] for w in ("val", "test") if w in what}
        res = chunked_forest(Ms, ys, params, seed, rf.n_trees, chunk, nj, evals=ev)
        out.update({w: res["pred"][w].astype(np.int8) for w in ev})
    if any(w.startswith("perm") for w in what):
        chunk = int(t.get("rf_chunk") or rf.n_trees)
        yp = np.random.default_rng([seed, 99]).permutation(ys)
        ev = {w: M[view[f"{seed}_{w}"]] for w in ("val", "test") if f"perm_{w}" in what}
        res = chunked_forest(Ms, yp, params, seed, rf.n_trees, chunk, nj, evals=ev)
        out.update({f"perm_{w}": res["pred"][w].astype(np.int8) for w in ev})
    if "oob" in what:
        trees = sorted(int(v) for v in t["oob_trees"])
        chunk = int(t.get("rf_chunk") or trees[-1])
        res = chunked_forest(Ms, ys, params, seed, trees[-1], chunk, nj, oob_trees=trees)
        out.update({"oob": res["oob"], "oob_unvoted": res["unvoted"], "oob_class0": res["oob_class0"]})
    out["rf_chunk"] = int(t.get("rf_chunk") or 0)
    out["seconds"] = {"fit": t_fit, "total": time.perf_counter() - t0}
    return out


# --------------------------------------------------------------------------------------------------
# Scores
# --------------------------------------------------------------------------------------------------
@dataclass
class Score:
    gen: Gen
    mean: float
    se: float
    sd: float
    per_seed: list[float]
    cells: float
    se_boot: float
    arm: str = "central"
    extra: dict[str, Any] = field(default_factory=dict)

    def row(self) -> dict[str, Any]:
        return {"label": self.gen.label(), "key": self.gen.key, "arm": self.arm, "mean": self.mean, "se": self.se, "sd": self.sd,
                "se_boot": self.se_boot, "cells": self.cells, "options": self.gen.options(), "gen": asdict(self.gen.norm()), **self.extra}


def macro_f1(conf: np.ndarray) -> np.ndarray:
    from ppfeddata.eval.compare import per_class_f1

    return per_class_f1(conf).mean(-1)


BOOT_BYTES = 1 << 31      # resamples kept in memory up to 2 GiB (uint8); beyond, each block is drawn again from its saved generator state


class Boot:
    """Stratified bootstrap of one set of rows (each class keeps its size), the same resamples for every configuration (C.2 (d)). The
    resamples are multiplicities [units, B], drawn class by class from a generator labelled by the rows and B, so they can be rebuilt at
    will. They are drawn in blocks of B_START resamples, which gives the same numbers as one draw of all B per class, and kept as uint8;
    when they would take more than BOOT_BYTES, only the generator state at the start of each block is kept and the block is drawn again
    where it is used. The confusion matrices are summed block by block. Every sum is a whole number below 2**24, exact in float32, so
    neither the blocks nor the order of the sums changes a value: only the memory is bounded (C.11)."""

    def __init__(self, y: np.ndarray, k: int, B: int, label: Any):
        self.y, self.k, self.B = np.asarray(y, dtype=np.int64), int(k), int(B)
        self._setup(np.arange(len(self.y)), self.y, ("boot", label, B))

    def _setup(self, unit: np.ndarray, unit_cls: np.ndarray, tag: tuple) -> None:
        """unit[i] = the unit that row i is drawn with (the row itself, or its stream); unit_cls[u] = the class of unit u."""
        from scipy import sparse

        self._sparse = sparse
        self.unit, self.n_units = np.asarray(unit, dtype=np.int64), int(len(unit_cls))
        self._members = [np.flatnonzero(np.asarray(unit_cls) == c) for c in range(self.k)]
        self.keep = self.n_units * self.B <= BOOT_BYTES
        rng = np.random.default_rng(_int_seed(*tag))
        W = np.zeros((self.n_units, self.B), dtype=np.uint8) if self.keep else None
        self._blocks: list[tuple[int, int, int, Any]] = []          # (class, first resample, resamples, generator state if not kept)
        for c, m in enumerate(self._members):
            for s0 in range(0, self.B, B_START) if len(m) else ():
                nb = min(B_START, self.B - s0)
                state = None if self.keep else rng.bit_generator.state
                w = self._draw(rng, len(m), nb)
                if self.keep:
                    W[m, s0:s0 + nb] = w
                self._blocks.append((c, s0, nb, state))
        self.W = W

    @staticmethod
    def _draw(rng: np.random.Generator, n: int, nb: int) -> np.ndarray:
        w = rng.multinomial(n, np.full(n, 1.0 / n), size=nb).T
        if w.max(initial=0) > np.iinfo(np.uint8).max:
            raise OverflowError("a unit was drawn more than 255 times in one resample")
        return w.astype(np.uint8)

    def _redrawn(self):
        """(class, first resample, multiplicities [units of the class, resamples]) of every block, drawn again from its saved state."""
        for c, s0, nb, state in self._blocks:
            rng = np.random.default_rng()
            rng.bit_generator.state = state
            yield c, s0, self._draw(rng, len(self._members[c]), nb)

    @property
    def Wt(self) -> np.ndarray:
        """Multiplicity of every row in every resample [n, B], built in full (for small cases and the tests)."""
        if self.keep:
            return self.W[self.unit]
        W = np.zeros((self.n_units, self.B), dtype=np.uint8)
        for c, s0, w in self._redrawn():
            W[self._members[c], s0:s0 + w.shape[1]] = w
        return W[self.unit]

    def _oh(self, pred: np.ndarray):
        idx = self.y * self.k + np.asarray(pred, dtype=np.int64)
        return self._sparse.csr_matrix((np.ones(len(idx), dtype=np.float32), (idx, self.unit)), shape=(self.k * self.k, self.n_units))

    def _confs(self, preds: np.ndarray) -> list[np.ndarray]:
        """[B, k, k] confusion matrices of each prediction vector under every resample."""
        P = np.atleast_2d(preds)
        out = [np.zeros((self.B, self.k * self.k), dtype=np.float32) for _ in P]
        if self.keep:
            for i, p in enumerate(P):
                oh = self._oh(p)
                for s0 in range(0, self.B, B_START):
                    w = self.W[:, s0:s0 + B_START].astype(np.float32)
                    out[i][s0:s0 + w.shape[1]] = np.asarray(oh @ w).T
        else:
            ohs = [self._oh(p).tocsc() for p in P]
            parts = [[oh[:, m] for m in self._members] for oh in ohs]
            for c, s0, w in self._redrawn():
                w = w.astype(np.float32)
                for i in range(len(P)):
                    out[i][s0:s0 + w.shape[1]] += np.asarray(parts[i][c] @ w).T
        return [o.reshape(self.B, self.k, self.k) for o in out]

    def conf(self, pred: np.ndarray) -> np.ndarray:
        """[B, k, k] confusion matrices of one prediction vector under every resample."""
        return self._confs(np.asarray(pred)[None])[0]

    def f1(self, preds: np.ndarray) -> np.ndarray:
        """[S, B] macro-F1 of each row of predictions in each resample."""
        return np.stack([macro_f1(c) for c in self._confs(preds)])


class StreamBoot(Boot):
    """The bootstrap over whole TCP streams with which the study repeats every verdict (C.10 (e)): streams are drawn with replacement
    inside their class (a stream holds rows of one class), each row weighs as often as its stream is drawn, and the resamples, drawn
    from a generator labelled by the rows and B, are the same for every configuration. The multiplicities are kept per stream; the rows
    of a stream are summed into its confusion counts before they are weighed."""

    def __init__(self, y: np.ndarray, streams: np.ndarray, k: int, B: int, label: Any):
        self.y, self.k, self.B = np.asarray(y, dtype=np.int64), int(k), int(B)
        uniq, codes = np.unique(np.asarray(streams).astype(str), return_inverse=True)
        cls = np.full(len(uniq), -1, dtype=np.int64)
        cls[codes] = self.y
        if not np.array_equal(cls[codes], self.y):
            raise ValueError("a stream holds rows of several classes")
        self._setup(codes, cls, ("boot-streams", label, B))
        self.n_streams = len(uniq)


def point_f1(Y: np.ndarray, preds: np.ndarray, k: int) -> np.ndarray:
    """Macro-F1 of each seed; Y [S, n] holds each seed's true labels (the same rows for every seed except in the block view)."""
    return np.array([macro_f1(np.bincount(np.asarray(y, dtype=np.int64) * k + np.asarray(p, dtype=np.int64), minlength=k * k).reshape(k, k))
                     for y, p in zip(Y, preds)])


def central_score(gen: Gen, Y: np.ndarray, preds: np.ndarray, cells: float, FB: np.ndarray, k: int) -> Score:
    """Mean val macro-F1 over the seeds; SE^2 = (seed std, ddof 1)^2 / S + (bootstrap std of the seed mean)^2 (C.2 (d))."""
    f = point_f1(Y, preds, k)
    fb = FB.mean(0)
    se_boot = float(fb.std(ddof=1))
    sd = float(f.std(ddof=1))
    return Score(gen, float(f.mean()), float(math.sqrt(sd ** 2 / len(f) + se_boot ** 2)), sd, f.tolist(), float(cells), se_boot, "central")


def f1_gradient(conf: np.ndarray) -> np.ndarray:
    """Gradient of the macro-F1 with respect to the cells of a confusion matrix (rows = true class), for the delta method."""
    C = np.maximum(np.asarray(conf, dtype=float), 0.0)
    k = len(C)
    tp, R, P = np.diag(C), C.sum(1), C.sum(0)
    den = R + P
    g = np.zeros_like(C)
    for c in range(k):
        if den[c] <= 0:
            continue
        d_rp = -2 * tp[c] / den[c] ** 2               # d F1_c / d (R_c + P_c)
        g[c, :] += d_rp                               # row c enters R_c
        g[:, c] += d_rp                               # column c enters P_c (cell (c, c) gets both)
        g[c, c] += 2 / den[c]
    return g / k


def fed_score(gen: Gen, Y: np.ndarray, preds: np.ndarray, cells: float, k: int, K: int, mu: float, B: int) -> Score:
    """Federated scoring (C.5 (e)): every gateway sends the confusion matrix of its validation rows plus Skellam noise of variance mu / K
    per cell; the server sums them (secure aggregation), clips at 0, and computes the macro-F1. The sum of the gateways' matrices is the
    matrix of the pooled rows whatever the partition (confusion matrices are additive), and the sum of K Skellam(mu / K) is Skellam(mu),
    so the pooled matrix plus the summed noise is what the server receives. The standard error combines the seed variance with the known
    noise variance removed (delta method at the released matrix) and a parametric bootstrap of each released matrix (multinomial within
    each true class, class sizes public), so it uses only released matrices."""
    S = len(preds)
    f, vnoise, g2, mats, ncs = [], [], [], [], []
    for s, p in enumerate(preds):
        y = np.asarray(Y[s], dtype=np.int64)
        ncs.append(np.bincount(y, minlength=k))
        exact = np.bincount(y * k + np.asarray(p, dtype=np.int64), minlength=k * k).reshape(k, k).astype(float)
        rng = np.random.default_rng(_int_seed("fed", gen.key, s, mu))
        lam = mu / K / 2.0
        noise = sum((rng.poisson(lam, (k, k)) - rng.poisson(lam, (k, k))).astype(float) for _ in range(K))
        C = np.maximum(exact + noise, 0.0)
        mats.append(C)
        f.append(float(macro_f1(C)))
        g2.append(float((f1_gradient(C) ** 2).sum()))
        vnoise.append(mu * g2[-1])
    f = np.array(f)
    rng = np.random.default_rng(_int_seed("fedboot", gen.key, mu, B))
    fb = np.zeros((S, B))
    for s, C in enumerate(mats):
        cb = np.zeros((B, k, k))
        for c in range(k):
            pc = C[c] / C[c].sum() if C[c].sum() > 0 else np.full(k, 1.0 / k)
            cb[:, c, :] = rng.multinomial(int(ncs[s][c]), pc, size=B)
        fb[s] = macro_f1(cb)
    se_boot = float(fb.mean(0).std(ddof=1))
    var_seed = max(float(f.var(ddof=1)) - float(np.mean(vnoise)), 0.0)
    se = math.sqrt(var_seed / S + se_boot ** 2)
    return Score(gen, float(f.mean()), float(se), float(math.sqrt(var_seed)), f.tolist(), float(cells), se_boot, "fed",
                 {"mu_sel": float(mu), "noise_sd_mean": float(math.sqrt(np.mean(vnoise) / S)), "grad2_released": float(np.mean(g2))})


def choose(scores: Sequence[Score]) -> Score:
    """The one-standard-error rule (C.2 (d)): among the configurations whose mean is within one standard error of the best mean, the one
    with fewer released cells, then fewer synthetic rows (C.8 (c)), then the larger pseudo-count, then fewer options; a remaining tie goes
    to the larger mean."""
    best = max(scores, key=lambda s: s.mean)
    tie = [s for s in scores if s.mean >= best.mean - best.se]
    return min(tie, key=lambda s: (int(round(s.cells)), int(s.gen.n_syn), -s.gen.alpha, s.gen.options(), -s.mean))


def r1(fa: np.ndarray, fb: np.ndarray, ba: np.ndarray, bb: np.ndarray, alpha: float = 0.05) -> dict[str, Any]:
    """R1 of spec v1.3 on per-seed scores fa, fb [S] and their bootstrap matrices ba, bb [S, B] under the same resamples: the percentile
    interval of the seed-averaged difference excludes 0 AND |difference| exceeds the larger seed std (ddof 0)."""
    d = (ba - bb).mean(0)
    lo, hi = np.percentile(d, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    delta = float((fa - fb).mean())
    sigma = float(max(fa.std(), fb.std()))
    eff = "better" if (lo > 0 and delta > sigma) else "worse" if (hi < 0 and -delta > sigma) else "none"
    return {"delta": delta, "lo": float(lo), "hi": float(hi), "sigma": sigma, "effect": eff}


def paired_power(d: float, S: int, alpha: float = 0.05) -> float:
    """Power of a two-sided paired t-test at level `alpha` with S pairs for a standardised effect d = mean / std of the paired
    differences (C.2 (e)): 1 - F(t_crit) + F(-t_crit) under the noncentral t with S - 1 degrees of freedom and noncentrality d sqrt(S)."""
    from scipy import stats

    df, nc = S - 1, abs(float(d)) * math.sqrt(S)
    tc = stats.t.ppf(1 - alpha / 2, df)
    lower = float(stats.nct.cdf(-tc, df, nc))         # falls with nc from alpha / 2; scipy returns nan where it is below 1e-70
    return float(stats.nct.sf(tc, df, nc) + (lower if math.isfinite(lower) else 0.0))


def seeds_for_power(d: float, target: float, alpha: float = 0.05) -> int:
    """Smallest number of seeds whose paired t-test reaches `target` power for the standardised effect d (C.2 (e))."""
    S = 2
    while paired_power(d, S, alpha) < target:
        S += 1
    return S


def r1_full(fa: np.ndarray, fb: np.ndarray, ba: np.ndarray, bb: np.ndarray) -> dict[str, Any]:
    """R1 at the study's 5 % level, the same decision at 1 % and 10 %, and the power the paired t-test reaches for the measured effect
    (C.2 (e))."""
    out = r1(fa, fb, ba, bb)
    diff = np.asarray(fa) - np.asarray(fb)
    sd = float(diff.std(ddof=1)) if len(diff) > 1 else 0.0
    d = float(diff.mean() / sd) if sd > 0 else float("inf")
    out["levels"] = {f"{a:g}": r1(fa, fb, ba, bb, a)["effect"] for a in (0.01, 0.10)}
    out["d_measured"] = d
    out["power_measured"] = paired_power(d, len(diff)) if np.isfinite(d) else 1.0
    return out


# --------------------------------------------------------------------------------------------------
# Runner: evaluations with a disk cache
# --------------------------------------------------------------------------------------------------
def _end_idle_workers() -> None:
    """End the seed processes joblib keeps for reuse after a parallel call: each still holds the data and what its last task left, memory
    the next task may need (C.8 (d)). The next parallel call starts new ones; no result depends on which process runs a seed."""
    from joblib.externals.loky import reusable_executor

    ex = getattr(reusable_executor, "_executor", None)
    if ex is not None:
        ex.shutdown(wait=True, kill_workers=True)


class Runner:
    def __init__(self, cfg: dict[str, Any], seeds: Sequence[int] = SEEDS, workers: int | None = None, rf_jobs: int | None = None,
                 dry: bool = False, memory_budget: int | None = None):
        self.cfg, self.seeds = cfg, tuple(int(s) for s in seeds)
        self.data = Data(cfg, self.seeds)
        self.cache = self.data.dir / "cache"
        self.cache.mkdir(parents=True, exist_ok=True)
        cpu = os.cpu_count() or 2
        self.workers = int(workers or max(1, min(len(self.seeds), cpu // 4)))
        self.rf_jobs = int(rf_jobs or max(1, cpu // self.workers))
        self.dry = dry
        self.k, self.K = self.data.k, int(cfg["fl"]["num_clients"])
        self.n_eval_rows = int(self.data.n["val"] + self.data.n["test"])    # the most real rows one seed task predicts (C.9 memory)
        self.delta = float(cfg["dp"]["delta"])
        self.n_eval = 0          # configurations run (not read from the cache)
        self.n_seed_runs = 0
        self.seconds = 0.0
        self.B: dict[str, int] = {}
        self._boot: dict[tuple, Boot] = {}
        self.releases_fed: list[tuple[int, float]] = []
        self.fits: dict[str, dict[str, Any]] = {}       # distinct fits made, for the composition over the search (C.5 (e))
        import psutil

        self._base_bytes = int(psutil.Process().memory_info().rss)   # measured: what a process holds with the data loaded (C.8 (d))
        # C.8 (d): the memory for the part of a seed task that depends on the configuration. The limit that can change a result (the
        # rows' upper limit; since C.9 the trees have none) and the forest's chunk of trees follow this number, which the stage driver
        # records in the state the first time
        # (`memory_budget_bytes`) and passes again on every later stage and resume; the memory free at the moment only sets how many
        # seeds run in parallel, which does not change a result
        self.memory_budget = int(memory_budget) if memory_budget else max(0, int(psutil.virtual_memory().available) - self._base_bytes)

    # ---- memory (C.8 (d)): the number of seed processes follows the memory a task needs; the results do not depend on it
    def task_bytes(self, rows_per_class: int, rf: RF, n_trees: int | None = None) -> int:
        """Upper bound of the memory of one seed task: the process with the data loaded (measured) and `var_bytes`."""
        return int(self._base_bytes + self.var_bytes(rows_per_class, rf, n_trees))

    def var_bytes(self, rows_per_class: int, rf: RF, n_trees: int | None = None) -> int:
        """Upper bound of the part of a seed task that depends on the configuration, for a forest of `n_trees` (default: the forest's)
        fitted `chunk_trees` trees at a time (C.9)."""
        return self._bytes(rows_per_class, rf, self.chunk_trees(rows_per_class, rf, n_trees))

    def _bytes(self, rows_per_class: int, rf: RF, held: int) -> int:
        """Upper bound of the part of a seed task that depends on the configuration when `held` fitted trees are held at once: per
        synthetic row the codes (int64), the decoded row (float64) and its float32 copy, the label, the per-tree buffers of the forest
        jobs, the out-of-bag sums (k float64) and vote count (int64); per real row predicted its float32 copy and k probability sums;
        for each prediction in flight (at most 2 per forest job and the one being added, joblib's pre-dispatch) k float64 per row and
        the float32 copy of the out-of-bag rows; and the trees held and those being grown (a growing tree may hold up to twice its
        nodes while its arrays double), each with at most 2L - 1 nodes, L bounded by the expected distinct rows of a bootstrap sample
        and by n / min_leaf; a node takes the node record of scikit-learn and k class values (float64)."""
        from sklearn.tree._tree import NODE_DTYPE

        n = int(rows_per_class) * self.k
        d = len(p0.m_columns())
        distinct = n * (1.0 - (1.0 - 1.0 / n) ** n) if n > 0 else 0.0
        leaves = min(distinct, n / max(int(rf.min_leaf), 1))
        n_eval = int(getattr(self, "n_eval_rows", 0))
        per_row = 8 * A_ATTR + 12 * d + 8 + 20 * self.rf_jobs + 8 * self.k + 8
        flight = (2 * self.rf_jobs + 1) * ((n + n_eval) * 8 * self.k + n * 4 * d)
        trees = int(held) + self.rf_jobs
        return int(n * per_row + n_eval * (4 * d + 8 * self.k) + flight + trees * 2 * leaves * (NODE_DTYPE.itemsize + 8 * self.k))

    def chunk_trees(self, rows_per_class: int, rf: RF, n_trees: int | None = None) -> int:
        """C.9: trees fitted per call of `chunked_forest`. The results do not depend on it, so memory alone sets it: the whole forest
        when `workers` seed tasks fit together in the recorded budget with it (each process holds the data, `_base_bytes`; the budget is
        what was free beside one such process), else the largest power of 2 below with which they fit; when not even one tree lets them,
        the same with one task in the budget; 1 when nothing fits."""
        trees = max(1, int(n_trees or rf.n_trees))
        share = (self.memory_budget + self._base_bytes) // max(1, self.workers) - self._base_bytes
        for limit in (share, self.memory_budget):
            c = trees
            while c > 1 and self._bytes(rows_per_class, rf, c) > limit:
                c = _pow2_floor(c - 1)
            if self._bytes(rows_per_class, rf, c) <= limit:
                return c
        return 1

    def fits_budget(self, rows_per_class: int, rf: RF, n_trees: int | None = None) -> bool:
        """The seed task fits in the recorded memory budget (C.8 (d)); deterministic for a given budget. With the chunked forest (C.9) it
        fits when it fits with one tree at a time, whatever the number of trees (`n_trees` is ignored)."""
        return self._bytes(rows_per_class, rf, 1) <= self.memory_budget

    def jobs_for(self, rows_per_class: int, rf: RF, n_trees: int | None = None) -> int:
        """Seed processes that fit in the memory free now, at most `workers` (the number does not change a result). A separate seed
        process loads the data (`task_bytes`); when memory is short the idle processes the last parallel call left are ended first, and
        a single task runs in this process, which holds the data already, so it needs only `var_bytes`; 0 when not even that fits."""
        import psutil

        need = max(self.task_bytes(rows_per_class, rf, n_trees), 1)
        jobs = min(self.workers, int(psutil.virtual_memory().available) // need)
        if jobs < self.workers:
            _end_idle_workers()
            free = int(psutil.virtual_memory().available)
            jobs = min(self.workers, free // need)
            if jobs < 1 and self.var_bytes(rows_per_class, rf, n_trees) <= free:
                jobs = 1
        return int(jobs)

    def jobs_wait(self, rows_per_class: int, rf: RF, n_trees: int | None, label: str) -> int:
        """`jobs_for`, waiting up to `MEMORY_WAIT_S` for memory taken by other programs to come back before a task that fits in the budget
        is given up (the stage then stops and resumes from the cache and the state)."""
        jobs = self.jobs_for(rows_per_class, rf, n_trees)
        waited = 0
        while jobs < 1 and waited < MEMORY_WAIT_S:
            if waited == 0:
                logger.warning("memory: one seed task of %s does not fit in the memory free now; waiting up to %d s", label, MEMORY_WAIT_S)
            time.sleep(MEMORY_POLL_S)
            waited += MEMORY_POLL_S
            jobs = self.jobs_for(rows_per_class, rf, n_trees)
        return jobs

    def max_rows(self, rf: RF, n_trees: int | None = None) -> int:
        """Largest number of synthetic rows per class (at most 2**N_SYN_DOUBLINGS) whose seed task fits in the recorded memory budget
        (with one tree at a time, C.9)."""
        lo, hi = 0, 1 << N_SYN_DOUBLINGS
        if self.fits_budget(hi, rf, n_trees):
            return hi
        while hi - lo > 1:
            mid = (lo + hi) // 2
            lo, hi = (mid, hi) if self.fits_budget(mid, rf, n_trees) else (lo, mid)
        return lo

    def rows_of(self, gen: Gen) -> int:
        """Synthetic rows per class of a configuration, for the memory only: the rule's rows are known after Release 1, so the real
        training rows of all gateways divided by the classes stand in for them."""
        return int(gen.n_syn) if gen.n_syn else -(-self.data.n["train"] // self.k)

    def _parallel(self, base: dict[str, Any], jobs: int, label: str) -> list[dict[str, Any]]:
        if jobs < 1:
            raise MemoryError(f"one seed task of {label} did not fit in the memory free within {MEMORY_WAIT_S} s (it fits in the recorded "
                              "budget): close other programs and run the same command again; the cache and the state keep what is done")
        if jobs < self.workers:
            logger.info("memory: %d of %d seed processes for %s", jobs, self.workers, label)
        if jobs > 1:
            from joblib import Parallel, delayed

            return Parallel(n_jobs=jobs, backend="loky")(delayed(seed_task)({**base, "seed": s}) for s in self.seeds)
        return [seed_task({**base, "seed": s}) for s in self.seeds]

    # ---- cache
    def _path(self, gen: Gen, rf: RF, what: str, draw: str = "int") -> Path:
        return self.cache / f"{gen.key}-{rf.key}-f{FOREST_VERSION}{'' if draw == 'int' else '-' + _h(draw)}-{what}.npy"

    def _meta_path(self, gen: Gen, rf: RF, draw: str = "int") -> Path:
        return self.cache / f"{gen.key}-{rf.key}-f{FOREST_VERSION}{'' if draw == 'int' else '-' + _h(draw)}-meta.json"

    def have(self, gen: Gen, rf: RF, what: Iterable[str], draw: str = "int") -> bool:
        return all(self._path(gen, rf, w, draw).exists() for w in what) and self._meta_path(gen, rf, draw).exists()

    def run(self, gen: Gen, rf: RF, what: Sequence[str] = ("val",), draw: str = "int", const: dict[str, Any] | None = None) -> dict[str, Any]:
        """Predictions [S, n] for every item of `what` and the per-seed meta; runs the seeds that are not cached. `draw` "log" = the
        earlier within-bin draw (check of C.4 (h)); `const` = moved numerical constants (check of C.4 (g)), a separate cache entry."""
        gen = gen.norm()
        what = tuple(what)
        if const:
            draw = f"{draw}|{json.dumps(const, sort_keys=True)}"
        if self.have(gen, rf, what, draw):
            meta = json.loads(self._meta_path(gen, rf, draw).read_text(encoding="utf-8"))
            if [m["seed"] for m in meta["seeds"]] == list(self.seeds):
                return {"meta": meta, **{w: np.load(self._path(gen, rf, w, draw)) for w in what}}
        if self.dry:
            raise RuntimeError("dry run: no evaluation")
        self.data.view(gen.view)
        base = {**self.data.task_base(), "gen": asdict(gen), "rf": asdict(rf), "what": list(what), "rf_jobs": self.rf_jobs,
                "rf_chunk": self.chunk_trees(self.rows_of(gen), rf), "draw": draw.split("|")[0], "const": dict(const or {})}
        t0 = time.perf_counter()
        res = self._parallel(base, self.jobs_wait(self.rows_of(gen), rf, None, gen.label()), gen.label())
        dt = time.perf_counter() - t0
        self.n_eval += 1
        self.n_seed_runs += len(self.seeds)
        self.seconds += dt
        out = {w: np.stack([r[w] for r in res]) for w in what}
        meta = {"label": gen.label(), "gen": asdict(gen), "rf": asdict(rf), "draw": draw, "wall_seconds": dt,
                "seeds": [{k2: v for k2, v in r.items() if k2 not in ("val", "test", "perm_val", "perm_test")} for r in res]}
        old = json.loads(self._meta_path(gen, rf, draw).read_text(encoding="utf-8")) if self._meta_path(gen, rf, draw).exists() else None
        if old is None or [m["seed"] for m in old["seeds"]] != list(self.seeds):
            self._meta_path(gen, rf, draw).write_text(json.dumps(meta, default=float), encoding="utf-8")
        for w in what:
            np.save(self._path(gen, rf, w, draw), out[w])
        logger.info("ran %s (%s): %.1fs for %d seeds", gen.label(), ",".join(what), dt, len(self.seeds))
        return {"meta": json.loads(self._meta_path(gen, rf, draw).read_text(encoding="utf-8")), **out}

    # ---- rows of a view, and their bootstrap with B doubled until the standard error is stable in its reported digits (C.2 (f))
    def rows(self, view: str, split: str, seed: int) -> np.ndarray:
        return self.data.view(view)[seed][split]

    def Y(self, view: str, split: str) -> np.ndarray:
        return np.stack([self.data.y[self.rows(view, split, s)] for s in self.seeds])

    def FB(self, view: str, split: str, B: int, preds: np.ndarray) -> np.ndarray:
        """[S, B] bootstrap macro-F1 of each seed. In the study view every seed has the same rows, so one set of resamples serves every seed
        and every configuration; in the block view (H5) each seed has its own rows and its own resamples, shared by every configuration."""
        if view == "study":
            key = (view, split, B)
            if key not in self._boot:
                self._boot = {kk: v for kk, v in self._boot.items() if kk[:2] != (view, split)}
                self.__dict__.get("_sboot", {}).clear()                # one set of resamples in memory at a time
                self._boot[key] = Boot(self.data.y[self.rows(view, split, self.seeds[0])], self.k, B, (view, split))
            return self._boot[key].f1(preds)
        return np.stack([Boot(self.data.y[self.rows(view, split, s)], self.k, B, (view, split, s)).f1(preds[i:i + 1])[0]
                         for i, s in enumerate(self.seeds)])

    def settle_B(self, view: str, split: str, preds: np.ndarray) -> int:
        """Doubles B from B_START until the standard error of the mean macro-F1 and the 2.5 % / 97.5 % ends of its bootstrap distribution,
        rounded to the decimal of the first significant digit of the standard error, no longer change."""
        tag = f"{view}/{split}"
        if tag in self.B:
            return self.B[tag]
        B, prev = B_START, None
        while True:
            fb = self.FB(view, split, B, preds).mean(0)
            se = float(fb.std(ddof=1))
            dec = max(0, -int(math.floor(math.log10(se)))) if se > 0 else 6
            cur = tuple(round(float(v), dec) for v in (se, *np.percentile(fb, [2.5, 97.5])))
            if prev is not None and cur == prev:
                break
            prev, B = cur, B * 2
            if B > B_START * 2 ** GUARD:
                logger.warning("bootstrap resamples reached the guard at %s", tag)
                break
        self.B[tag] = B // 2 if prev is not None and B > B_START else B
        return self.B[tag]

    def score(self, gen: Gen, rf: RF, arm: str = "central", mu: float | None = None) -> Score:
        gen = gen.norm()
        r = self.run(gen, rf, ("val",))
        Y = self.Y(gen.view, "val")
        cells = float(np.mean([m["cells"] for m in r["meta"]["seeds"]]))
        self._note_fits(gen, r["meta"])
        B = self.settle_B(gen.view, "val", r["val"])
        if arm == "central":
            return central_score(gen, Y, r["val"], cells, self.FB(gen.view, "val", B, r["val"]), self.k)
        return fed_score(gen, Y, r["val"], cells, self.k, self.K, float(mu), B)

    def _note_fits(self, gen: Gen, meta: dict[str, Any]) -> None:
        fk = _h([gen.enc, gen.b_fine, gen.b_coarse, gen.split, gen.struct, gen.eps, gen.rule, gen.nodp, gen.sub, gen.view])
        if fk not in self.fits and not gen.nodp:
            self.fits[fk] = {"scales": [m.get("scales") for m in meta["seeds"]], "label": gen.label()}


# --------------------------------------------------------------------------------------------------
# Bounds and candidates (C.4 (a), (b))
# --------------------------------------------------------------------------------------------------
def sigmas(eps: float, delta: float, split: Sequence[float], A: int = A_ATTR) -> dict[str, float]:
    return {k2: math.sqrt(v) for k2, v in mg.noise_scales(eps, delta, A, split, MECH).items()}


def bounds(eps: float, delta: float, split: Sequence[float], n_hat: Sequence[float]) -> dict[str, int]:
    s = sigmas(eps, delta, split)
    nmax = float(max(n_hat))
    return {"b_coarse": pow2ceil(math.sqrt(nmax / s["edges"])), "b_fine": pow2ceil(nmax / s["fine"])}


def maximin_split(b_fine: int, b_coarse: int, n_hat: Sequence[float], A: int = A_ATTR) -> tuple[float, float, float]:
    """omega_r proportional to m_r / c_r^2 with c = (n_min / B_fine, N / B_coarse^2, n_min / B_coarse^2) (C.4 (b))."""
    sizes = mg.stage_sizes(A)
    n = np.asarray(n_hat, dtype=float)
    N, nmin = float(n.sum()), float(max(n.min(), 1.0))
    c = np.array([nmin / b_fine, N / b_coarse ** 2, nmin / b_coarse ** 2])
    w = np.array([sizes["fine"], sizes["pairs"], sizes["edges"]]) / c ** 2
    return tuple(float(v) for v in w / w.sum())


def simplex_neighbours(w: Sequence[float], h: float) -> list[tuple[float, float, float]]:
    out = []
    for i in range(3):
        for j in range(3):
            if i != j:
                v = list(w)
                v[i] += h
                v[j] -= h
                if min(v) > 1e-12:
                    out.append(tuple(float(round(x, 10)) for x in v))
    return out


# --------------------------------------------------------------------------------------------------
# Coordinate search (C.2 (d), C.4, C.7)
# --------------------------------------------------------------------------------------------------
class Search:
    """One search of one arm ("central" or "fed") at one epsilon, from `start`. `n_hat` = noisy class sizes read from Release 1 (mean over
    the seeds of the start configuration), for the bounds. `params` restricts the coordinates (the hypotheses of C.4 (i))."""

    def __init__(self, runner: Runner, rf: RF, start: Gen, n_hat: Sequence[float], arm: str = "central", mu: float | None = None,
                 params: Sequence[str] = PARAMS):
        self.r, self.rf, self.start, self.n_hat, self.arm, self.mu = runner, rf, start.norm(), list(n_hat), arm, mu
        self.params = tuple(params)
        self.scores: dict[str, Score] = {}
        self.log: list[dict[str, Any]] = []
        self.guard_hits: list[str] = []

    def sc(self, g: Gen) -> Score:
        g = g.norm()
        if g.key not in self.scores:
            self.scores[g.key] = self.r.score(g, self.rf, self.arm, self.mu)
        return self.scores[g.key]

    def _int_coord(self, name: str, cur: Gen, grid: Sequence[int], lo_hard: int, hi_hard: int,
                   half: Callable[[int], int | None] | None = None, limit: str | None = None,
                   double: Callable[[int], int] | None = None) -> Gen:
        """An integer coordinate: range check (extended by `double` at the top and by `half` at the bottom while the best or the chosen value
        lies at an end), then refinement at the midpoints around the chosen value. `limit` names the upper limit for the report."""
        half = half or (lambda v: v // 2 if v % 2 == 0 else None)
        double = double or (lambda v: 2 * v)
        vals = sorted(set(int(v) for v in grid) | {int(getattr(cur, name))})
        vals = [v for v in vals if lo_hard <= v <= hi_hard]
        get = lambda v: self.sc(replace(cur, **{name: v}))                          # noqa: E731
        for v in vals:
            get(v)
        ext = 0
        while True:
            ss = [get(v) for v in vals]
            best, ch = max(ss, key=lambda s: s.mean), choose(ss)
            ends = {getattr(best.gen, name), getattr(ch.gen, name)}
            grow = False
            if max(vals) in ends and double(max(vals)) <= hi_hard:
                vals.append(double(max(vals)))
                grow = True
            h = half(min(vals))
            if min(vals) in ends and h is not None and lo_hard <= h < min(vals):
                vals.insert(0, h)
                grow = True
            if not grow:
                if limit and max(vals) in ends and double(max(vals)) > hi_hard:
                    self.guard_hits.append(f"{name} at its upper limit {hi_hard} ({limit}) at {cur.label()}")
                break
            ext += 1
            if ext >= GUARD:
                self.guard_hits.append(f"{name} extension at {cur.label()}")
                break
            vals = sorted(set(vals))
        ch = choose([get(v) for v in vals])
        prev_best = max(get(v).mean for v in vals)
        for _ in range(GUARD):
            c = int(getattr(ch.gen, name))
            left = [v for v in vals if v < c]
            right = [v for v in vals if v > c]
            cand = []
            if left:
                m = int(round((left[-1] + c) / 2))
                if left[-1] < m < c:
                    cand.append(m)
            if right:
                m = int(round((c + right[0]) / 2))
                if c < m < right[0]:
                    cand.append(m)
            cand = [v for v in cand if v not in vals and lo_hard <= v <= hi_hard]
            if not cand:
                break
            for v in cand:
                get(v)
            vals = sorted(set(vals) | set(cand))
            ss = [get(v) for v in vals]
            best = max(ss, key=lambda s: s.mean)
            gain = best.mean - prev_best
            ch = choose(ss)
            if gain <= best.se:
                break
            prev_best = best.mean
        else:
            self.guard_hits.append(f"{name} refinement at {cur.label()}")
        self.log.append({"param": name, "values": vals, "chosen": int(getattr(ch.gen, name)),
                         "best": int(getattr(max([get(v) for v in vals], key=lambda s: s.mean).gen, name))})
        return ch.gen

    def _rows_coord(self, cur: Gen) -> Gen:
        """C.8 (c): synthetic rows per class on the geometric grid anchored on the current value (the rule's value at the start), halved
        upwards when odd, up to 2**N_SYN_DOUBLINGS rows or the largest number whose seed task fits in memory, whichever is smaller."""
        c, cap = int(cur.n_syn), 1 << N_SYN_DOUBLINGS
        mr = getattr(self.r, "max_rows", None)
        hi = min(cap, int(mr(self.rf))) if mr else cap
        half = lambda v: (v + 1) // 2 if v > 1 else None                              # noqa: E731
        # doubling a value that came from halving an odd value upwards returns the value it was halved from (7,375 -> 3,688 -> 7,375, not
        # 7,376), so a later cycle does not run a configuration one row away from one already run
        seen = {int(v) for l_ in self.log if l_["param"] == "n_syn" for v in l_["values"]}

        def double(v: int) -> int:
            ups = [u for u in seen if u > v and half(u) == v]
            return min(ups) if ups else 2 * v

        grid = [v for v in {half(c) or c, c, double(c)} if v <= hi]
        return self._int_coord("n_syn", cur, grid, 1, hi, half=half, limit="memory budget" if hi < cap else "2^20 rows", double=double)

    def _split_coord(self, cur: Gen) -> Gen:
        cands = [maximin_split(cur.b_fine, cur.b_coarse, self.n_hat), EQUAL, *O31_SPLITS, cur.split]
        pts = []
        for w in cands:
            w = tuple(float(round(v, 10)) for v in np.asarray(w) / np.sum(w))
            if w not in pts:
                pts.append(w)
        get = lambda w: self.sc(replace(cur, split=w))                               # noqa: E731
        ss = [get(w) for w in pts]
        ch = choose(ss)
        prev_best = max(s.mean for s in ss)
        h = 1 / 6
        for _ in range(GUARD):
            new = [w for w in simplex_neighbours(ch.gen.split, h) if w not in pts]
            pts += new
            ss = [get(w) for w in pts]
            best = max(ss, key=lambda s: s.mean)
            gain = best.mean - prev_best
            ch = choose(ss)
            if gain <= best.se:
                break
            prev_best, h = best.mean, h / 2
        else:
            self.guard_hits.append(f"split refinement at {cur.label()}")
        mm = get(pts[0])
        self.log.append({"param": "split", "values": pts, "chosen": list(ch.gen.split), "maximin": list(pts[0]),
                         "maximin_within_1se": bool(mm.mean >= max(s.mean for s in ss) - max(ss, key=lambda s: s.mean).se),
                         "best": list(max(ss, key=lambda s: s.mean).gen.split)})
        return ch.gen

    def _set_coord(self, name: str, cur: Gen, values: Sequence[Any]) -> Gen:
        ss = [self.sc(replace(cur, **{name: v})) for v in values]
        ch = choose(ss)
        self.log.append({"param": name, "values": list(values), "chosen": getattr(ch.gen, name),
                         "best": getattr(max(ss, key=lambda s: s.mean).gen, name)})
        return ch.gen

    def _alpha_coord(self, cur: Gen) -> Gen:
        vals = sorted({0.1, 1.0, 10.0, float(cur.alpha)})
        get = lambda a: self.sc(replace(cur, alpha=float(f"{a:.10g}")))               # noqa: E731
        ext = 0
        while True:
            ss = [get(a) for a in vals]
            best, ch = max(ss, key=lambda s: s.mean), choose(ss)
            ends = {best.gen.alpha, ch.gen.alpha}
            grow = False
            if max(vals) in ends:
                vals.append(float(f"{max(vals) * 10:.10g}"))
                grow = True
            if min(vals) in ends:
                vals.insert(0, float(f"{min(vals) / 10:.10g}"))
                grow = True
            if not grow:
                break
            ext += 1
            vals = sorted(set(vals))
            if ext >= GUARD:
                self.guard_hits.append(f"alpha extension at {cur.label()}")
                break
        ch = choose([get(a) for a in vals])
        prev_best = max(get(a).mean for a in vals)
        h = 0.5
        for _ in range(GUARD):
            c = ch.gen.alpha
            cand = [float(f"{c * 10 ** -h:.10g}"), float(f"{c * 10 ** h:.10g}")]
            cand = [a for a in cand if a not in vals]
            vals = sorted(set(vals) | set(cand))
            ss = [get(a) for a in vals]
            best = max(ss, key=lambda s: s.mean)
            gain = best.mean - prev_best
            ch = choose(ss)
            if gain <= best.se:
                break
            prev_best, h = best.mean, h / 2
        else:
            self.guard_hits.append(f"alpha refinement at {cur.label()}")
        self.log.append({"param": "alpha", "values": vals, "chosen": ch.gen.alpha, "best": max([get(a) for a in vals], key=lambda s: s.mean).gen.alpha})
        return ch.gen

    def step(self, name: str, cur: Gen) -> Gen:
        b = bounds(cur.eps, self.r.delta, cur.split, self.n_hat)
        if name == "b_coarse":
            return self._int_coord("b_coarse", cur, pow2_range(2, min(b["b_coarse"], cur.b_fine)), 2, cur.b_fine)
        if name == "b_fine":
            grid = sorted(set(pow2_range(cur.b_coarse, b["b_fine"])) | {cur.b_coarse})
            return self._int_coord("b_fine", cur, grid, cur.b_coarse, 1 << 24)
        if name == "split":
            return self._split_coord(cur)
        if name == "struct":
            return self._set_coord("struct", cur, STRUCTS)
        if name == "fuse":
            return self._set_coord("fuse", cur, (False, True)) if cur.struct == "tree" else cur
        if name == "root":
            return self._set_coord("root", cur, ("first", "mi")) if cur.struct == "tree" else cur
        if name == "alpha":
            return self._alpha_coord(cur)
        if name == "n_syn":
            return self._rows_coord(cur)
        raise ValueError(name)

    def run(self) -> dict[str, Any]:
        cur = self.start
        self.sc(cur)
        cycles, capped = 0, False
        for cyc in range(CYCLES):
            before = cur.key
            for p in self.params:
                cur = self.step(p, cur).norm()
            cycles = cyc + 1
            if cur.key == before:
                break
        else:
            capped = True
        allsc = list(self.scores.values())
        best = max(allsc, key=lambda s: s.mean)
        return {"arm": self.arm, "start": self.start, "chosen": cur, "chosen_score": self.scores[cur.key], "pick_best": best.gen,
                "pick_best_score": best, "cycles": cycles, "cycle_cap_reached": capped, "n_configs": len(self.scores),
                "guard_hits": self.guard_hits, "log": self.log, "scores": [s.row() for s in allsc]}


# --------------------------------------------------------------------------------------------------
# Federated selection noise and accounting (C.5 (e), C.7)
# --------------------------------------------------------------------------------------------------
def calibrate_mu(runner: Runner, rf: RF, start: Gen) -> dict[str, Any]:
    """The noise of the federated selection: the largest Skellam variance whose standard deviation on the mean macro-F1 stays below the
    standard error of the selection (C.5 (e)). The standard error is measured on the released matrices of the start configuration, so
    the calibration is iterative: it starts from the bound SD <= 0.5 of any score in [0, 1] (Popoviciu) with the largest gradient a
    confusion matrix with the public class sizes can have, and moves to mu = S SE^2 / |grad|^2 until the noise of the last release
    satisfies the condition with less than a factor 2 to spare (the step of the geometric grids of C.4): the next mu is the estimate
    mu = S SE^2 / |grad|^2 made at the current release, down when the condition fails, up when it holds with a factor 2 or more to spare.
    Once a noise that held lies below one that failed (a bracket), the next mu is the geometric midpoint of the bracket, until its ends
    are less than a factor 2 apart (C.8 (i)): the standard error falls as the noise grows, so the estimate alone can jump across the
    bracket at every release. Every release of the calibration is counted in the epsilon of the validation rows."""
    Y = runner.Y(start.view, "val")
    k, K, S = runner.k, runner.K, len(runner.seeds)
    n_c = np.bincount(Y[0], minlength=k).astype(float)                # public class sizes of the validation split (quota)
    gmax2 = sum(((2 / n_c[i] + 2 / n_c[j]) / k) ** 2 for i in range(k) for j in range(k))
    mu = S * 0.25 / gmax2
    steps = []
    r = runner.run(start, rf, ("val",))
    for _ in range(GUARD):
        s = fed_score(start.norm(), Y, r["val"], 0.0, k, K, mu, runner.settle_B(start.view, "val", r["val"]))
        g2 = s.extra["grad2_released"]                               # gradient at the released matrices, never at the exact ones
        mu_next = S * s.se ** 2 / g2 if g2 > 0 else mu
        steps.append({"mu": mu, "se": s.se, "noise_sd_mean": s.extra["noise_sd_mean"], "mu_next": mu_next, "holds": bool(mu <= mu_next)})
        runner.releases_fed.append((S, mu))
        if mu <= mu_next < 2 * mu:
            return {"mu_sel": float(mu), "steps": steps, "calibrated": True}
        if mu_next <= 0:
            # standard error 0 (every seed and resample gives the same score, e.g. a constant classifier): no positive noise meets the
            # condition, so the search keeps the largest noise that held, or the first (Popoviciu) noise, and is reported as not calibrated
            break
        held = [st_["mu"] for st_ in steps if st_["holds"]]
        lo = max(held) if held else None
        above = [st_["mu"] for st_ in steps if not st_["holds"] and (lo is None or st_["mu"] > lo)]
        hi = min(above) if above and lo is not None else None
        if hi is None:
            mu = mu_next                                               # no bracket yet: the estimate
        elif hi < 2 * lo:
            return {"mu_sel": float(lo), "steps": steps, "calibrated": True}   # the largest noise that holds lies in [lo, hi), within a factor 2
        else:
            mu = math.sqrt(lo * hi)                                    # C.8 (i): halve the bracket on the log scale
    ok = [st_["mu"] for st_ in steps if st_["holds"] and st_["mu"] > 0]
    mu = max(ok) if ok else steps[0]["mu"]
    logger.warning("noise calibration did not settle (guard or standard error 0); mu = %g", mu)
    return {"mu_sel": float(mu), "steps": steps, "calibrated": False}


def eps_val(releases: Sequence[tuple[int, float]], delta: float) -> float | None:
    """Composition over every released confusion matrix (one validation row adds 1 to one cell of each: m matrices = m tables)."""
    rel = [(m, mu) for m, mu in releases if m > 0 and mu > 0]
    return mg.skellam_eps(rel, delta) if rel else None


def eps_train_search(fits: Sequence[dict[str, Any]], delta: float, A: int = A_ATTR, per_seed: bool = False) -> float | None:
    """Composition (Mironov Prop. 1) over every distinct fit of a search: each fit is three releases of the training rows. With
    `per_seed`, one fit per configuration (a deployment runs one seed)."""
    sizes = mg.stage_sizes(A)
    rel = []
    for f in fits:
        scs = [s for s in f["scales"] if s]
        for sc in (scs[:1] if per_seed else scs):
            rel += [(sizes[st], float(sc[st])) for st in mg.STAGES if sc[st] > 0]
    return mg.skellam_eps(rel, delta) if rel else None


# --------------------------------------------------------------------------------------------------
# Experiment driver
# --------------------------------------------------------------------------------------------------
def current_gens(cfg: dict[str, Any]) -> dict[float, Gen]:
    """The study's configurations MGs-eps1, MGr-eps5, MGs-eps10 (configs/best_marginal*.yaml), in the PO encoding, with the study's
    `tune.syn_per_class` synthetic rows per class."""
    import yaml

    from ppfeddata.tune_marginal import BEST_PATH, REFINE_PATH

    best = yaml.safe_load(BEST_PATH.read_text(encoding="utf-8"))["searches"]
    ref = yaml.safe_load(REFINE_PATH.read_text(encoding="utf-8"))["searches"] if REFINE_PATH.exists() else {}
    out = {}
    for e in (1.0, 5.0, 10.0):
        b = best[f"eps{e:g}"]["best"]
        rr = (ref.get(f"eps{e:g}") or {}).get("chosen")
        g = Gen("PO", mg.FINE, int(b["bins"]), tuple(b["split"]), "tree", eps=e, n_syn=int(cfg["tune"]["syn_per_class"]))
        if rr:
            g = replace(g, alpha=float(rr["alpha"]), fuse=bool(rr["fuse"]), root="mi" if rr["root"] == "mi" else "first")
        out[e] = g.norm()
    return out


def current_refs(cfg: dict[str, Any]) -> dict[float, dict[str, Gen]]:
    """C.8 (g): at 1, 5 and 10 the current configuration as the study ran it ("current", the study's rows) and the same configuration with
    the rows of the rule of C.8 (b), computed per seed from its own Release 1 ("current-rulerows"); both use the same forest, so their
    difference is the effect of the rows alone."""
    return {e: {"current": g, "current-rulerows": replace(g, n_syn=0).norm()} for e, g in current_gens(cfg).items()}


def rule_start(runner: Runner, rf: RF, enc: str, eps: float, view: str = "study", sub: int = 0) -> tuple[Gen, list[float], dict[str, Any]]:
    """The rule arm's configuration (evaluated per seed) and the start of the searches: the rule computed from the mean over the seeds
    of the class sizes read from each seed's Release 1, the synthetic rows per class included (C.8 (b))."""
    g = Gen(enc, eps=eps, rule=True, view=view, sub=sub).norm()
    r = runner.run(g, rf, ("val",))
    n_hat = np.mean([m["n_hat"] for m in r["meta"]["seeds"]], 0)
    A = A_ATTR
    mu1 = mg.noise_scales(eps, runner.delta, A, EQUAL, MECH)["fine"]
    b_fine = pow2ceil(float(n_hat.max()) / math.sqrt(mu1))
    rs = rule_scales(n_hat, mu1, eps, runner.delta, A)
    start = Gen(enc, b_fine, min(rs["b_coarse_bound"], b_fine), rs["split"], "tree", False, "first", 1.0, eps, view=view, sub=sub,
                n_syn=rule_rows(n_hat, runner.k)).norm()
    return start, n_hat.tolist(), {"rule_per_seed": [m["rule"] for m in r["meta"]["seeds"]]}


def state_path(cfg: dict[str, Any]) -> Path:
    return Path(cfg["paths"]["work_dir"]) / "mg_select" / "state.json"


def load_state(cfg: dict[str, Any]) -> dict[str, Any]:
    p = state_path(cfg)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _exact(x: Any) -> Any:
    """`x` as strict JSON holds it (no NaN or infinity), every float in full: `to_jsonable` of the reports rounds to 8 decimals, and a
    setting read back rounded is another configuration (C.12)."""
    if isinstance(x, dict):
        return {str(k): _exact(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_exact(v) for v in x]
    if isinstance(x, (np.floating, float)):
        return float(x) if math.isfinite(x) else None
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.bool_):
        return bool(x)
    return x


def save_state(cfg: dict[str, Any], st: dict[str, Any]) -> None:
    """The state with its settings in full, so that a later stage or a resume reads the configurations that were run (C.12 (c)). The point
    epsilon 1 was saved with 8 decimals and tested so: its values are written back as they were read."""
    state_path(cfg).write_text(json.dumps(_exact(st), indent=1, default=str), encoding="utf-8")


def _gen_of(d: dict[str, Any]) -> Gen:
    return Gen(**{**d, "split": tuple(d["split"])}).norm()


def rf_eps_of(st: dict[str, Any], eps: float) -> str | None:
    """Epsilon of the stage-`rf` settings the searches use at `eps`: the nearest on the log scale, the larger on a tie; None before
    that stage."""
    rfs = st.get("rf", {}).get("settings")
    if not rfs:
        return None
    keys = sorted(float(e) for e in rfs)
    return f"{min(keys, key=lambda e: (abs(math.log(e) - math.log(eps)), -e)):g}"


def rf_from_state(st: dict[str, Any], eps: float) -> RF:
    key = rf_eps_of(st, eps)
    return RF() if key is None else RF(**st["rf"]["settings"][key])


def select_at(runner: Runner, rf: RF, enc: str, eps: float) -> dict[str, Any]:
    """The three selections of one encoding at one epsilon."""
    start, n_hat, rinfo = rule_start(runner, rf, enc, eps)
    central = Search(runner, rf, start, n_hat, "central").run()
    cal = calibrate_mu(runner, rf, start)
    fed = Search(runner, rf, start, n_hat, "fed", cal["mu_sel"]).run()
    # every calibration release (a repeated mu is the same noise draw, released once), then every configuration of the federated search
    # except the start, whose matrices at mu_sel are a calibration release
    S = len(runner.seeds)
    rel = _fed_releases(cal, fed, S)
    rule = Gen(enc, eps=eps, rule=True).norm()
    rs = runner.score(rule, rf)
    out = {"enc": enc, "eps": eps, "n_hat": n_hat, "start": asdict(start), "rule": asdict(rule), "rule_score": rs.row(), **rinfo,
           "mu": cal, "fed_releases": rel, "eps_val_fed": eps_val(rel, runner.delta), "rf_arm": {a: asdict(rf) for a in ARMS}}
    out["central"], out["fed"] = _search_row(central), _search_row(fed)
    return out


ARMS = ("central", "fed", "rule")


def _fed_releases(cal: dict[str, Any], fed: dict[str, Any], S: int) -> list[tuple[int, float]]:
    """Every calibration release (a repeated mu is the same noise draw, released once), then every configuration of the federated search
    except the start, whose matrices at mu_sel are a calibration release."""
    return [(S, mu_) for mu_ in sorted({st_["mu"] for st_ in cal["steps"]})] + [(S * (fed["n_configs"] - 1), cal["mu_sel"])]


def _search_row(res: dict[str, Any]) -> dict[str, Any]:
    return {k2: (asdict(v) if isinstance(v, Gen) else v.row() if isinstance(v, Score) else v) for k2, v in res.items() if k2 != "start"}


def retune_at(runner: Runner, rf: RF, sel: dict[str, Any]) -> dict[str, Any]:
    """C.5 (a): the forest settings are tuned again on the configuration each arm chose; an arm whose settings change repeats its selection
    once with them (the searches from the same start; the federated noise calibrated again, every release of both rounds counted; the
    rule arm scored again). The first round is kept as `<arm>_first`."""
    if "rf_retune" in sel:
        return sel
    enc, S = sel["enc"], len(runner.seeds)
    arms = arms_at(sel)
    new: dict[str, RF] = {}
    sel["rf_retune"] = {}
    for arm in ARMS:
        g = arms[f"{enc}-{arm}"]
        t = tune_rf(runner, g, rf, rows=g.n_syn or _gen_of(sel["start"]).n_syn)
        new[arm] = t["chosen"]
        sel["rf_retune"][arm] = {"chosen": asdict(t["chosen"]), "changed": t["chosen"] != rf, "caps": t["caps"], "n_configs": t["n_configs"],
                                 "log": t["log"]}
    start, n_hat = _gen_of(sel["start"]), sel["n_hat"]
    if new["central"] != rf:
        sel["central_first"] = sel["central"]
        sel["central"] = _search_row(Search(runner, new["central"], start, n_hat, "central").run())
    if new["fed"] != rf:
        sel["fed_first"], sel["mu_first"] = sel["fed"], sel["mu"]
        cal = calibrate_mu(runner, new["fed"], start)
        fed = Search(runner, new["fed"], start, n_hat, "fed", cal["mu_sel"]).run()
        sel["fed"], sel["mu"] = _search_row(fed), cal
        sel["fed_releases"] = [tuple(r_) for r_ in sel["fed_releases"]] + _fed_releases(cal, fed, S)
        sel["eps_val_fed"] = eps_val(sel["fed_releases"], runner.delta)
    if new["rule"] != rf:
        sel["rule_score_first"] = sel["rule_score"]
        sel["rule_score"] = runner.score(_gen_of(sel["rule"]), new["rule"]).row()
    sel["rf_arm"] = {a: asdict(new[a]) for a in ARMS}
    return sel


def arm_rfs(sel: dict[str, Any], default: RF) -> dict[str, RF]:
    """Forest settings of each arm (after the retune of C.5 (a)); the pick-the-best choice of a search uses its arm's settings."""
    e, ra = sel["enc"], sel.get("rf_arm", {})
    out = {f"{e}-{a}": RF(**ra[a]) if a in ra else default for a in ARMS}
    out[f"{e}-central-pickbest"], out[f"{e}-fed-pickbest"] = out[f"{e}-central"], out[f"{e}-fed"]
    return out


def arms_at(sel: dict[str, Any]) -> dict[str, Gen]:
    e = sel["enc"]
    return {f"{e}-central": _gen_of(sel["central"]["chosen"]), f"{e}-fed": _gen_of(sel["fed"]["chosen"]), f"{e}-rule": _gen_of(sel["rule"])}


def val_matrix(runner: Runner, g: Gen, rf: RF, what: str = "val", draw: str = "int", const: dict[str, Any] | None = None,
               B: int | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Per-seed macro-F1 [S] and bootstrap macro-F1 [S, B] of a configuration on its view's validation (or test) rows."""
    r = runner.run(g, rf, (what,), draw, const)
    split = "val" if what.endswith("val") else "test"
    B = B or runner.settle_B(g.view, split, r[what])
    return point_f1(runner.Y(g.view, split), r[what], runner.k), runner.FB(g.view, split, B, r[what])


def _digits(x: float) -> int:
    """Decimals of the first significant digit of x (the reported digits follow the standard error, C.2 (f))."""
    return max(0, -int(math.floor(math.log10(x)))) if x > 0 else 6


def _with_streams(runner: Runner, res: dict[str, Any], a: Gen, b: Gen, rf_a: RF, rf_b: RF, what_a: str, what_b: str, draw_b: str,
                  const_b: dict[str, Any] | None) -> dict[str, Any]:
    """The verdict of a test comparison again with the bootstrap over whole TCP streams, at the B the row bootstrap settled (C.10 (e))."""
    split = "test"
    if getattr(runner.data, "stream_pool", None) is None or a.view != "study":
        res["streams"] = None
        return res
    rows = runner.rows(a.view, split, runner.seeds[0])
    key = (a.view, split, res["B"])
    cache = runner.__dict__.setdefault("_sboot", {})
    if key not in cache:
        cache.clear()
        runner._boot = {kk: v for kk, v in runner._boot.items() if kk[:2] != (a.view, split)}   # one set of resamples in memory at a time
        cache[key] = StreamBoot(runner.data.y[rows], runner.data.stream_pool[rows], runner.k, res["B"], key)
    sb = cache[key]
    pa = runner.run(a, rf_a, (what_a,))[what_a]
    pb = runner.run(b, rf_b, (what_b,), draw_b, const_b)[what_b]
    Y = runner.Y(a.view, split)
    s = r1(point_f1(Y, pa, runner.k), point_f1(Y, pb, runner.k), sb.f1(pa), sb.f1(pb))
    res["streams"] = {"lo": s["lo"], "hi": s["hi"], "effect": s["effect"], "n_streams": sb.n_streams}
    return res


def compare(runner: Runner, a: Gen, b: Gen, rf_a: RF, rf_b: RF, what_a: str = "val", what_b: str | None = None, draw_b: str = "int",
            const_b: dict[str, Any] | None = None, streams: bool = False) -> dict[str, Any]:
    """R1 between two configurations of the same view, on the same rows and resamples, paired by seed (b may use the checks' draw or
    moved constants). C.2 (f): the resamples are doubled until the ends of the interval of this comparison, at the decimal of the first
    significant digit of its standard error, no longer change. `streams` (test comparisons): the verdict is repeated with the bootstrap
    over whole TCP streams at the same B (C.10 (e))."""
    if a.view != b.view:
        raise ValueError("R1 compares runs on the same rows")
    B, prev, res = None, None, None
    for _ in range(GUARD + 1):
        fa, ba = val_matrix(runner, a, rf_a, what_a, B=B)
        fb, bb = val_matrix(runner, b, rf_b, what_b or what_a, draw_b, const_b, B=B)
        res = r1_full(fa, fb, ba, bb)
        B = ba.shape[1]
        dec = _digits((res["hi"] - res["lo"]) / 3.92)
        cur = (round(res["lo"], dec), round(res["hi"], dec))
        if prev is not None and cur == prev:
            res.update(B=B, B_stable=True)
            return _with_streams(runner, res, a, b, rf_a, rf_b, what_a, what_b or what_a, draw_b, const_b) if streams else res
        prev, B = cur, B * 2
    res.update(B=B // 2, B_stable=False)
    logger.warning("bootstrap resamples of a comparison reached the guard (%s vs %s)", a.label(), b.label())
    return _with_streams(runner, res, a, b, rf_a, rf_b, what_a, what_b or what_a, draw_b, const_b) if streams else res


def stops_at(runner: Runner, rfs: dict[str, RF], arms: dict[str, Gen]) -> dict[str, dict[str, Any]]:
    """C.3 (a), on validation: upper = not distinguishable by R1 from the same configuration without noise; lower = not distinguishable
    from the same forest trained on the same synthetic rows with permuted labels."""
    out = {}
    for name, g in arms.items():
        rf = rfs[name]
        up = compare(runner, g, replace(g, nodp=True), rf, rf)
        lo = compare(runner, g, g, rf, rf, "val", "perm_val")
        out[name] = {"upper_stop": up["effect"] == "none", "lower_stop": lo["effect"] == "none", "vs_nodp": up, "vs_perm": lo}
    return out


def run_pilot(cfg: dict[str, Any], runner: Runner, encs: Sequence[str] = ("PO", "P0")) -> dict[str, Any]:
    """The first point of the grid (epsilon 1) for every arm, with its stop references: it measures the real number of configurations a
    search takes, from which the cost of the remaining points is projected before they are approved."""
    return run_select(cfg, runner, encs, only=(1.0,))


def run_select(cfg: dict[str, Any], runner: Runner, encs: Sequence[str] = ("PO", "P0"), only: Sequence[float] | None = None) -> dict[str, Any]:
    """The epsilon grid of C.3 (a) with the three selections of each encoding at each point; the stops and midpoints are judged on
    validation over every arm (an epsilon is added while any arm has not reached its stop). `only`: these points and nothing else."""
    st = load_state(cfg)
    sel = st.setdefault("select", {})
    done: dict[float, dict[str, Any]] = {}
    max_points = None

    def at(eps: float) -> dict[str, Any]:
        eps = float(f"{eps:.10g}")
        if eps in done:
            return done[eps]
        rf = rf_from_state(st, eps)
        res = {}
        for enc in encs:
            key = f"{enc}@{eps:g}"
            if key not in sel:
                sel[key] = select_at(runner, rf, enc, eps)
                save_state(cfg, st)
            if "rf_retune" not in sel[key]:
                retune_at(runner, rf, sel[key])
                save_state(cfg, st)
            res[enc] = sel[key]
        arms, rfs = {}, {}
        for enc in encs:
            arms.update(arms_at(res[enc]))
            rfs.update(arm_rfs(res[enc], rf))
        # a point judged before keeps its record: epsilon 1 is stored with 8 decimals (C.12), so its references would be trained again
        rec = st.setdefault("stops", {}).get(f"{eps:g}", {})
        if set(arms) <= set(rec):
            stops = {n: rec[n] for n in arms}
        else:
            stops = st["stops"][f"{eps:g}"] = stops_at(runner, rfs, arms)
            save_state(cfg, st)
        done[eps] = {"sel": res, "arms": arms, "stops": stops, "rf": rf, "rfs": rfs}
        return done[eps]

    budget = [0]

    def room() -> bool:
        budget[0] += 1
        return max_points is None or budget[0] <= max_points

    if f"{encs[0]}@1" in sel:
        # C.7 (f): the resamples are settled on the first configuration scored, the start at epsilon 1; a later process settles them there too
        rf1 = rf_from_state(st, 1.0)
        runner.score(rule_start(runner, rf1, encs[0], 1.0)[0], rf1)
    if only is not None:
        for e in only:
            at(e)
        return st
    e = 1.0
    at(e)
    while room() and not all(v["upper_stop"] for v in done[e]["stops"].values()):
        e *= 2
        at(e)
    e = 1.0
    while room() and not all(v["lower_stop"] for v in done[e]["stops"].values()):
        e /= 2
        at(e)
    for e in (5.0, 10.0):
        if room():
            at(e)
    # geometric midpoints where neighbours differ by R1 in any arm, until a midpoint lies within one SE of the interpolation
    settled: set[tuple[float, float]] = set()
    for _ in range(GUARD):
        pts = sorted(done)
        added = False
        for a, b in zip(pts, pts[1:]):
            if (a, b) in settled or not room():
                continue
            differ = any(compare(runner, done[a]["arms"][n], done[b]["arms"][n], done[a]["rfs"][n], done[b]["rfs"][n])["effect"] != "none"
                         for n in done[a]["arms"])
            if not differ:
                settled.add((a, b))
                continue
            m = math.sqrt(a * b)
            at(m)
            ok = True
            for n in done[a]["arms"]:
                fa, fb, fm = (val_matrix(runner, done[x]["arms"][n], done[x]["rfs"][n])[0].mean() for x in (a, b, m))
                interp = fa + (fb - fa) * (math.log(m) - math.log(a)) / (math.log(b) - math.log(a))
                sm = runner.score(done[m]["arms"][n], done[m]["rfs"][n])
                ok &= abs(fm - interp) <= sm.se
            if ok:
                settled.update({(a, m), (m, b)})
            added = True
        if not added:
            break
    st["grid"] = sorted(done)
    save_state(cfg, st)
    return st


def run_rf(cfg: dict[str, Any], runner: Runner) -> dict[str, Any]:
    """C.5 (a): forest settings by the out-of-bag macro-F1 on the synthetic rows of the current configurations (with their own synthetic
    rows per class), coordinate search (`RF_PARAMS`) with the one-standard-error rule (SE = seed std / sqrt(S)); no real row, no epsilon."""
    st = load_state(cfg)
    out = st.setdefault("rf", {"settings": {}, "log": {}})
    for k in ("caps", "n_configs"):
        out.setdefault(k, {})
    for eps, g in current_gens(cfg).items():
        e = f"{eps:g}"
        if e in out["settings"] and e in out["caps"]:
            continue
        res = tune_rf(runner, g)          # a search finished before the caps were kept is read again from the cache (no training)
        out["settings"][e] = asdict(res["chosen"])
        out["log"][e] = res["log"]
        out["caps"][e] = res["caps"]
        out["n_configs"][e] = res["n_configs"]
        save_state(cfg, st)
    return st


def _oob(runner: Runner, g: Gen, rf: RF, trees: Sequence[int]) -> dict[int, np.ndarray]:
    """OOB macro-F1 per seed for each number of trees (one chunked forest per seed, C.9), cached like the predictions; the file keeps,
    per count, the rows without an out-of-bag vote and scikit-learn's own score (`oob_class0`) beside it."""
    p = runner.cache / f"{g.key}-{_h([asdict(rf), sorted(trees), FOREST_VERSION])}-oob.json"
    if p.exists():
        d = json.loads(p.read_text(encoding="utf-8"))
        return {int(t): np.array(v) for t, v in d["oob"].items()}
    if runner.dry:
        raise RuntimeError("dry run: no evaluation")
    rows = runner.rows_of(g)
    base = {**runner.data.task_base(), "gen": asdict(g.norm()), "rf": asdict(rf), "what": ["oob"], "oob_trees": list(trees), "rf_jobs": runner.rf_jobs,
            "rf_chunk": runner.chunk_trees(rows, rf, max(trees))}
    runner.data.view(g.view)
    t0 = time.perf_counter()
    res = runner._parallel(base, runner.jobs_wait(rows, rf, max(trees), g.label()), g.label())
    dt = time.perf_counter() - t0
    runner.seconds += dt
    runner.n_eval += 1
    runner.n_seed_runs += len(runner.seeds)
    out = {int(t): np.array([r["oob"][t] for r in res]) for t in trees}
    p.write_text(json.dumps({"oob": {str(t): v.tolist() for t, v in out.items()},
                             "unvoted": {str(t): [int(r["oob_unvoted"][t]) for r in res] for t in trees},
                             "oob_class0": {str(t): [float(r["oob_class0"][t]) for r in res] for t in trees},
                             "rf_chunk": int(base["rf_chunk"]), "wall_seconds": dt}), encoding="utf-8")
    return out


def _pow2_floor(v: int) -> int:
    """Largest power of 2 at or below v (at least 1)."""
    return 1 << max(0, int(math.floor(math.log2(max(int(v), 1)))))


def _pow2_near(v: int) -> int:
    """Power of 2 nearest v on the log scale (a tie goes up), at least 1: where a forest search enters the grid of C.5 (a), (b)."""
    return 1 << max(0, int(math.floor(math.log2(max(int(v), 1)) + 0.5)))


def tune_rf(runner: Runner, g: Gen, start: RF = RF(), rows: int | None = None) -> dict[str, Any]:
    """C.5 (a) as corrected in C.7 (k) and C.8: coordinate search over `RF_PARAMS` by the out-of-bag macro-F1 on the synthetic rows of `g`
    (SE = seed std / sqrt(S): the out-of-bag rows are each seed's own synthetic rows, so there is no shared row to bootstrap); the rows per
    class are those of `g` (C.8), `rows` stands in for the rule's per-seed rows in the leaf limit. The grids are those of C.5: powers of 2.
    Trees: every power of 2 from 1 up to twice the current value, from one warm-started forest per seed, extended upwards while the top
    count is chosen or gains more than one SE over the count below it (C.8 (h)); leaf size: the current value's nearest power of 2 and
    its two neighbours, extended by the range check of C.4 (a) while the best or the chosen value lies at an end. Limits: 2^14 trees
    (C.9: no memory limit, the forest is fitted in chunks), a leaf of at most half the rows (a larger leaf leaves a tree with no split); max_features
    takes every power of 2 from 1 to d and d. The one-standard-error rule picks over every value visited, with the ties of C.5 (fewer
    trees, fewer split variables, larger leaves). Every cap reached is reported in `caps`."""
    S = len(runner.seeds)
    memo: dict[str, tuple[float, float]] = {}
    base_fn = getattr(runner, "oob_fn", None) or (lambda g_, rf_, trees_: _oob(runner, g_, rf_, trees_))
    calls: set[str] = set()                                   # one call = one run of the seeds (a warm start gives every tree count)

    def oob_fn(g_: Gen, rf_: RF, trees_: Sequence[int]) -> dict[int, np.ndarray]:
        calls.add(_h([asdict(rf_), sorted(trees_)]))
        return base_fn(g_, rf_, trees_)

    caps: list[str] = []

    def score(rf: RF) -> tuple[float, float]:
        if rf.key not in memo:
            v = oob_fn(g, rf, [rf.n_trees])[rf.n_trees]
            memo[rf.key] = (float(v.mean()), float(v.std(ddof=1) / math.sqrt(S)))
        return memo[rf.key]

    def pick(cands: Sequence[RF], order: Callable[[RF], Any]) -> RF:
        sc = {c.key: score(c) for c in cands}
        best = max(cands, key=lambda c: sc[c.key][0])
        tie = [c for c in cands if sc[c.key][0] >= sc[best.key][0] - sc[best.key][1]]
        return min(tie, key=order)

    def trees_scores(cur: RF, trees: Sequence[int]) -> None:
        oob = oob_fn(g, replace(cur, n_trees=max(trees)), sorted(trees))
        for t_ in trees:
            memo[replace(cur, n_trees=t_).key] = (float(oob[t_].mean()), float(oob[t_].std(ddof=1) / math.sqrt(S)))

    def ranged(name: str, cur: RF, hi: int, order: Callable[[RF], Any], cyc: int, hi_note: str = "") -> tuple[RF, list[int]]:
        c = min(_pow2_near(getattr(cur, name)), hi)
        if name == "n_trees":
            vals = [1] + pow2_range(2, min(hi, 2 * c))                 # one warm-started forest gives every count from 1 (C.5 (a))
        else:
            vals = sorted({max(1, c // 2), c, min(hi, c * 2)})
        for ext in range(GUARD + 1):
            if name == "n_trees":
                trees_scores(cur, vals)
            cs = [replace(cur, **{name: v}) for v in vals]
            ch, best = pick(cs, order), max(cs, key=lambda x: score(x)[0])
            ends = {getattr(ch, name), getattr(best, name)}
            up, down = max(vals) in ends, min(vals) in ends and min(vals) > 1
            if name == "n_trees" and up and getattr(ch, name) != max(vals):
                # C.8 (h): the forests of one seed are nested (warm start), so the best count sits at the top by construction and "best at
                # an end" would never stop; the top is extended only while it gains more than one SE over the count below it
                top, below = score(replace(cur, n_trees=max(vals))), score(replace(cur, n_trees=sorted(vals)[-2]))
                up = top[0] - below[0] > top[1]
            if up and max(vals) * 2 > hi:
                caps.append(f"{name} at its limit {hi}{hi_note} at cycle {cyc}")
                up = False
            if not (up or down):
                break
            if ext == GUARD:
                caps.append(f"{name} range check at cycle {cyc}")
                break
            vals = sorted(set(vals) | ({max(vals) * 2} if up else set()) | ({min(vals) // 2} if down else set()))
        return pick([replace(cur, **{name: v}) for v in vals], order), vals

    log: list[dict[str, Any]] = []
    cur, converged = start, False
    d, k = len(p0.m_columns()), int(getattr(runner, "k"))
    n_rows = int(rows or g.n_syn)
    if n_rows < 1:
        raise ValueError("the forest search needs the synthetic rows per class")
    for cyc in range(1, CYCLES + 1):
        before = cur
        # C.9: the forest is fitted in chunks of trees, so its memory no longer grows with the trees and only 2**TREE_DOUBLINGS limits them
        cur, vals = ranged("n_trees", cur, 1 << TREE_DOUBLINGS, lambda c: c.n_trees, cyc)
        log.append({"param": "n_trees", "values": vals, "chosen": cur.n_trees})
        mfs = sorted(set(pow2_range(1, d)) | {1, d})
        cur = pick([replace(cur, max_features=x) for x in mfs], lambda c: c.max_features)
        log.append({"param": "max_features", "values": mfs, "chosen": cur.max_features})
        leaf_hi = _pow2_floor(max(1, n_rows * k // 2))                # a leaf above half the rows leaves the tree with no split
        cur, vals = ranged("min_leaf", cur, leaf_hi, lambda c: -c.min_leaf, cyc)
        log.append({"param": "min_leaf", "values": vals, "chosen": cur.min_leaf})
        if cur == before:
            converged = True
            break
    if not converged:
        caps.append("cycles")
    return {"chosen": cur, "log": log, "caps": caps, "n_configs": len(calls), "scores": {k2: v for k2, v in memo.items()}}


def run_hyp_n(cfg: dict[str, Any], runner: Runner, encs: Sequence[str] = ("PO", "P0"), eps_list: Sequence[float] = (1.0, 5.0, 10.0)) -> dict[str, Any]:
    """H4 and H6 (C.3 (f), C.4 (i)): training rows subsampled by factors of 4 until the result is not distinguishable from chance; at each
    level the B's are searched (H4) and the split is searched (H6), the other settings fixed at the central arm's choice at that epsilon."""
    st = load_state(cfg)
    out = st.setdefault("hyp_n", {})
    for enc in encs:
        for eps in eps_list:
            key = f"{enc}@{eps:g}"
            sel = st["select"][f"{enc}@{eps:g}"]
            base = _gen_of(sel["central"]["chosen"])
            rf = arm_rfs(sel, rf_from_state(st, eps))[f"{enc}-central"]
            rows = out.setdefault(key, [])
            sub = 1
            while sub <= GUARD:
                done_row = next((r for r in rows if r["sub"] == sub), None)
                if done_row is not None:
                    if done_row["chance"]:
                        break
                    sub += 1
                    continue
                _, n_hat, _ = rule_start(runner, rf, enc, eps, sub=sub)
                g0 = replace(base, sub=sub)
                h4 = Search(runner, rf, g0, n_hat, "central", params=("b_coarse", "b_fine")).run()
                h6 = Search(runner, rf, replace(g0, b_coarse=h4["chosen"].b_coarse, b_fine=h4["chosen"].b_fine), n_hat, "central", params=("split",)).run()
                ch = h4["chosen"]
                chance = compare(runner, ch, ch, rf, rf, "val", "perm_val")["effect"] == "none"
                rows.append({"sub": sub, "factor": 4 ** sub, "n_hat": n_hat, "h4_chosen": [ch.b_coarse, ch.b_fine], "h4_log": h4["log"],
                             "h6_chosen": list(h6["chosen"].split), "h6_log": h6["log"], "chance": chance})
                save_state(cfg, st)
                if chance:
                    break
                sub += 1
    return st


def run_hyp_block(cfg: dict[str, Any], runner: Runner, encs: Sequence[str] = ("PO", "P0")) -> dict[str, Any]:
    """H5: validation rows of NORMAL and BCF drawn by block of the same capture; only B_coarse searched at every epsilon of the grid, the
    other settings at the central arm's choice."""
    st = load_state(cfg)
    out = st.setdefault("hyp_block", {})
    for enc in encs:
        for eps in st["grid"]:
            key = f"{enc}@{eps:g}"
            if key in out:
                continue
            base = _gen_of(st["select"][key]["central"]["chosen"])
            rf = arm_rfs(st["select"][key], rf_from_state(st, eps))[f"{enc}-central"]
            _, n_hat, _ = rule_start(runner, rf, enc, eps, view="block")
            h5 = Search(runner, rf, replace(base, view="block"), n_hat, "central", params=("b_coarse",)).run()
            out[key] = {"chosen": h5["chosen"].b_coarse, "log": h5["log"], "study_choice": base.b_coarse}
            save_state(cfg, st)
    return st


def points_run(st: dict[str, Any], encs: Sequence[str] = ("PO", "P0")) -> list[float]:
    """The grid of C.3 (a) when `select` has built it; otherwise (C.10: scope cut to epsilon 1) the points whose selection, forest retune
    and stop references have run for every encoding, in increasing order."""
    if st.get("grid"):
        return sorted(float(e) for e in st["grid"])
    sel = st.get("select", {})
    return sorted(float(e) for e in st.get("stops", {})
                  if all("rf_retune" in sel.get(f"{enc}@{float(e):g}", {}) for enc in encs))


def run_test(cfg: dict[str, Any], runner: Runner) -> dict[str, Any]:
    """C.5 (g): the configuration each arm chose is run once on test with the 18 seeds (plus the pick-the-best choice of the searches,
    the current configurations at 1, 5, 10 with the study's rows and with the rule's rows (C.8 (g), on validation and test), the
    noise-free reference at the largest epsilon and the chance level at the smallest). C.10: without the grid of `select`, the points
    that have run (`points_run`); one point is then both the largest and the smallest."""
    st = load_state(cfg)
    out = st.setdefault("test", {})
    grid = points_run(st)
    if not grid:
        raise RuntimeError("test: no point of the grid has run its selection, forest retune and stop references (run pilot or select)")
    if not st.get("grid"):
        logger.info("test on the points run %s: the grid of C.3 (a) was not built (scope cut, SPEC_DEVIATIONS C.10)", grid)
    for eps in grid:
        rf = rf_from_state(st, eps)
        for key, sel in st["select"].items():
            if not key.endswith(f"@{eps:g}"):
                continue
            arms = arms_at(sel)
            arms[f"{sel['enc']}-central-pickbest"] = _gen_of(sel["central"]["pick_best"])
            arms[f"{sel['enc']}-fed-pickbest"] = _gen_of(sel["fed"]["pick_best"])
            rfs = arm_rfs(sel, rf)
            for name, g in arms.items():
                tk = f"{name}@{eps:g}"
                if tk not in out:
                    runner.run(g, rfs[name], ("test",))
                    out[tk] = {"gen": asdict(g), "rf": asdict(rfs[name])}
        if eps in (1.0, 5.0, 10.0):
            for tag, g in current_refs(cfg)[eps].items():
                runner.run(g, rf, ("val", "test"))
                out[f"{tag}@{eps:g}"] = {"gen": asdict(g), "rf": asdict(rf)}
    top, low = max(grid), min(grid)
    for name, d in list(out.items()):
        if "-nodp@" in name or name.startswith("current-rulerows@"):
            continue
        g, rf = _gen_of(d["gen"]), RF(**d["rf"])
        if name.endswith(f"@{top:g}") and "pickbest" not in name:
            runner.run(replace(g, nodp=True), rf, ("test",))
            out[name.replace("@", "-nodp@")] = {"gen": asdict(replace(g, nodp=True).norm()), "rf": d["rf"]}
        if name.endswith(f"@{low:g}") and "pickbest" not in name:
            runner.run(g, rf, ("perm_test",))
    save_state(cfg, st)
    return st


# --------------------------------------------------------------------------------------------------
# Checks of C.4 (g), (h)
# --------------------------------------------------------------------------------------------------
CONSTANTS = ("MI_PSEUDO", "FINE_PSEUDO", "CDF_PSEUDO", "IPF_PSEUDO", "IPF_FLOOR", "IPF_ITERS", "FUSED_ALPHA", "BISECT_LO", "BISECT_TOL")


def check_constants(runner: Runner, g: Gen, seeds: Sequence[int] = (0,)) -> list[dict[str, Any]]:
    """Each numerical constant of `marginal.py` moved by a factor of 100 up and down (the iteration count: x100 and /10, at least 1):
    the released tables, the tree and epsilon must be identical; the sampled rows may change only through the constants of the
    sampler, which `run_checks` measures as a val macro-F1 difference against its standard error."""
    out = []
    runner.data.view(g.view)
    t = runner.data.task_base()
    arrs = _arrays(t["arr"])
    view = _views(t["arr"], g.view)
    ref = {s: _fit(t, g.norm(), s, arrs, view) for s in seeds}
    for name in CONSTANTS:
        old = getattr(mg, name)
        for f in ((100, 0.01) if name != "IPF_ITERS" else (100, 0.1)):
            new = type(old)(max(1, round(old * f))) if name == "IPF_ITERS" else old * f
            setattr(mg, name, new)
            encoding.cache_clear()
            try:
                same_tables, same_tree, same_eps = True, True, True
                for s in seeds:
                    m0 = ref[s][0]
                    m1 = _fit(t, g.norm(), s, arrs, view)[0]
                    if isinstance(m0, mg.MarginalModel):
                        same_tree &= m0.edges == m1.edges
                        same_tables &= all(np.array_equal(a, b) for a, b in zip(m0.fine + [m0.root_table] + m0.edge_tables,
                                                                                 m1.fine + [m1.root_table] + m1.edge_tables))
                    same_eps &= f"{m0.info.get('eps')}" == f"{m1.info.get('eps')}"
                out.append({"constant": name, "value": old, "moved_to": new, "tree_identical": bool(same_tree),
                            "tables_identical": bool(same_tables), "eps_identical": bool(same_eps)})
            finally:
                setattr(mg, name, old)
                encoding.cache_clear()
    return out


def rdp_order_check(scales: dict[str, float], delta: float, A: int = A_ATTR) -> dict[str, float]:
    """C.4 (g): epsilon on the grid of orders of `marginal.SK_ALPHAS` against every integer order from 2 to 2,048."""
    sizes = mg.stage_sizes(A)
    rel = [(sizes[s], float(scales[s])) for s in mg.STAGES]
    full = list(range(2, 2049))
    e_grid = mg.skellam_eps(rel, delta)
    e_full = mg.rdp_to_eps([sum(mg.skellam_rdp(a, m, mu) for m, mu in rel) for a in full], full, delta)
    return {"eps_grid": e_grid, "eps_all_orders": e_full, "difference": e_grid - e_full}


def delta_curve(scales: dict[str, float], N: int, A: int = A_ATTR) -> list[dict[str, float]]:
    """C.3 (b): for the same noise, epsilon as a function of delta from 1e-5 down to 1/N^2 (N = training rows)."""
    sizes = mg.stage_sizes(A)
    rel = [(sizes[s], float(scales[s])) for s in mg.STAGES]
    ds = sorted({1e-5, 1e-6, 1e-7, 1e-8, 1e-9, 1e-10, 1.0 / N ** 2}, reverse=True)
    return [{"delta": d, "eps": mg.skellam_eps(rel, d)} for d in ds if 1.0 / N ** 2 <= d <= 1e-5]


def trecon_table(K: int, t_values: Sequence[int] = (5, 3, 2), num_shares: int | None = None) -> list[dict[str, int]]:
    """C.3 (d): for noise calibrated for t honest gateways, the admissible T_recon from K - t + 1 to num_shares, with the collusion it
    resists (T_recon - 1 corrupted neighbours) and the dropouts it tolerates (num_shares - T_recon)."""
    ns = K if num_shares is None else int(num_shares)
    rows = []
    for t_ in t_values:
        for T in range(K - t_ + 1, ns + 1):
            rows.append({"t_honest": t_, "T_recon": T, "max_colluding": T - 1, "max_dropouts": ns - T})
    return rows


SAMPLER_CONSTANTS = ("FINE_PSEUDO", "IPF_PSEUDO", "IPF_FLOOR", "IPF_ITERS", "FUSED_ALPHA")


def _moved(name: str, old: Any) -> list[Any]:
    if name == "IPF_ITERS":
        return [int(old * 100), max(1, int(old // 10))]
    return [old * 100, old / 100]


def run_checks(cfg: dict[str, Any], runner: Runner, encs: Sequence[str] = ("PO", "P0")) -> dict[str, Any]:
    """C.4 (g): every numerical constant moved by a factor of 100 both ways (fits: tables, tree and epsilon identical; sampler: R1 on
    validation against the unmoved run); C.4 (h): the earlier within-bin draw against the integer draw for every arm at 1, 5 and 10;
    the rule arm at alpha 0.1 and 10 against alpha 1 at every point of the grid (alpha = 1 is the start of the grid of C.4 (f))."""
    st = load_state(cfg)
    chk = st.setdefault("checks", {})
    for enc in encs:
        keys = sorted((k2 for k2 in st.get("select", {}) if k2.startswith(enc + "@")), key=lambda k2: abs(float(k2.split("@")[1]) - 5.0))
        if not keys:
            continue
        sel = st["select"][keys[0]]
        g, eps = _gen_of(sel["central"]["chosen"]), float(sel["eps"])
        rf = arm_rfs(sel, rf_from_state(st, eps))[f"{enc}-central"]
        if f"constants_fit_{enc}" not in chk:
            chk[f"constants_fit_{enc}"] = {"config": g.label(), "rows": check_constants(runner, g, runner.seeds)}
            save_state(cfg, st)
        rows = chk.setdefault(f"constants_sampler_{enc}", {"config": g.label(), "rows": []})["rows"]
        for name in SAMPLER_CONSTANTS:
            for v in _moved(name, getattr(mg, name)):
                if any(r_["constant"] == name and r_["moved_to"] == v for r_ in rows):
                    continue
                rows.append({"constant": name, "moved_to": v, **compare(runner, g, g, rf, rf, const_b={name: v})})
                save_state(cfg, st)
    for key, sel in st.get("select", {}).items():
        eps = float(sel["eps"])
        rfs = arm_rfs(sel, rf_from_state(st, eps))
        if eps in (1.0, 5.0, 10.0):
            for name, g in arms_at(sel).items():
                ck = f"logdraw:{name}@{eps:g}"
                if ck not in chk:
                    chk[ck] = compare(runner, g, g, rfs[name], rfs[name], draw_b="log")
                    save_state(cfg, st)
        rule, rf_rule = _gen_of(sel["rule"]), rfs[f"{sel['enc']}-rule"]
        for a in (0.1, 10.0):
            ck = f"rule_alpha{a:g}:{key}"
            if ck not in chk:
                chk[ck] = compare(runner, replace(rule, alpha=a), rule, rf_rule, rf_rule)
                save_state(cfg, st)
    return st


# --------------------------------------------------------------------------------------------------
# Report
# --------------------------------------------------------------------------------------------------
def _search_fits(runner: Runner, rf: RF, rows: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Distinct fits of a search (post-processing variants share one fit) with their noise scales per seed, read from the cache."""
    seen, out = set(), []
    for r_ in rows:
        g = _gen_of(r_["gen"])
        fk = _h([g.enc, g.b_fine, g.b_coarse, g.split, g.struct, g.eps, g.rule, g.nodp, g.sub, g.view])
        if fk in seen or g.nodp:
            continue
        seen.add(fk)
        mp = runner._meta_path(g, rf)
        if mp.exists():
            out.append({"scales": [m.get("scales") for m in json.loads(mp.read_text(encoding="utf-8"))["seeds"]]})
    return out


def _search_summary(sel: dict[str, Any]) -> dict[str, Any]:
    """The path of each search (its log and every configuration it scored, with mean and standard error), its noise calibration and
    releases, and the rule each seed computed from its own Release 1, so that the tables and the figure of the selection read
    `results/mg_select.json` only."""
    keep = ("label", "mean", "se", "sd", "se_boot", "cells", "options", "gen")
    out: dict[str, Any] = {"start": _gen_of(sel["start"]).label(), "n_hat": sel.get("n_hat"), "rule_per_seed": sel.get("rule_per_seed"),
                           "rule_score": sel.get("rule_score"), "rule_score_first": sel.get("rule_score_first"), "mu": sel.get("mu"),
                           "mu_first": sel.get("mu_first"), "fed_releases": sel.get("fed_releases"), "rf_arm": sel.get("rf_arm")}
    for arm in ("central", "fed"):
        for tag in (arm, f"{arm}_first"):
            s_ = sel.get(tag)
            if not s_:
                continue
            out[tag] = {"chosen": s_["chosen_score"]["label"], "pick_best": s_["pick_best_score"]["label"], "cycles": s_.get("cycles"),
                        "cycle_cap_reached": s_.get("cycle_cap_reached"), "n_configs": s_.get("n_configs"), "guard_hits": s_.get("guard_hits"),
                        "log": s_.get("log"), "scores": [{k: r_.get(k) for k in keep} for r_ in s_.get("scores", [])]}
    return out


FIG_COLORS = {"central": "#257de0", "fed": "#f47230"}     # categorical slots 1 and 2 of the reference palette (colour-blind separation checked)
FIG_MARKERS = {"central": "o", "fed": "s"}
FIG_ARMS = {"central": "central selection", "fed": "federated selection"}
FIG_ENCS = {"PO": "pooled encoding", "P0": "phase-0 encoding"}


def _sweep(arm: dict[str, Any], param: str) -> tuple[list[tuple[float, float, float]], float | None]:
    """The last sweep of `param` in a search, as the search compared it: the configurations that differ only in `param` (the other
    settings as they were at that step), from the group that holds most of the values of the last log entry of `param` (the latest
    group on a tie; without a log entry, the group with the most values). Returns (value, mean, standard error) by value, and the value
    chosen at that step."""
    sc = arm.get("scores") or []
    logs = [l_ for l_ in (arm.get("log") or []) if l_["param"] == param]
    want = {float(v) for v in logs[-1]["values"]} if logs else set()

    def rest(g: dict[str, Any]) -> tuple:
        return tuple(sorted((k, tuple(round(float(x), 6) for x in v) if isinstance(v, list) else v) for k, v in g.items() if k != param))

    groups: dict[tuple, dict[float, tuple[float, float]]] = {}
    last: dict[tuple, int] = {}
    for i, r_ in enumerate(sc):
        k = rest(r_["gen"])
        groups.setdefault(k, {})[float(r_["gen"][param])] = (float(r_["mean"]), float(r_["se"]))
        last[k] = i
    if not groups:
        return [], None
    best = max(groups, key=lambda k: (len(want & set(groups[k])), len(groups[k]) if not want else 0, last[k]))
    pts = sorted((v, m, s) for v, (m, s) in groups[best].items())
    return pts, (float(logs[-1]["chosen"]) if logs else None)


def _fig_search(out: dict[str, Any], fig_dir: Path) -> list[Path]:
    """Validation macro-F1 in the last sweep of the fine and of the coarse bins of each search (mean and one standard error over the
    seeds and the resamples; the federated selection plots its noisy estimates), with the one-standard-error threshold of the sweep and
    the value chosen at that step ringed; the 64 fine and 16 coarse bins of the current configuration are marked on the pooled encoding, where
    they were set. Reads `out` only; nothing is drawn without searches."""
    s_all = out.get("searches") or {}
    if not s_all:
        return []
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator

    keys = sorted(s_all, key=lambda k: (k.split("@")[0] != "PO", float(k.split("@")[1])))
    params = (("b_fine", "fine bins $B_{\\mathrm{fine}}$", 64), ("b_coarse", "coarse bins $B_{\\mathrm{coarse}}$", 16))
    fig, axes = plt.subplots(len(keys), 2, figsize=(7.2, 2.7 * len(keys)), sharey=True, squeeze=False)
    ink, ink2 = "#333333", "#7a7a7a"
    for i, k in enumerate(keys):
        enc, e_txt = k.split("@")
        for j, (param, xlabel, current) in enumerate(params):
            ax = axes[i][j]
            xs: list[float] = []
            for arm in ("central", "fed"):
                a = s_all[k].get(arm)
                pts, cv = _sweep(a, param) if a else ([], None)
                if not pts:
                    continue
                x, m, s = (list(t) for t in zip(*pts))
                xs += x
                ax.errorbar(x, m, yerr=s, color=FIG_COLORS[arm], marker=FIG_MARKERS[arm], ms=4, lw=1.5, elinewidth=0.8, capsize=2,
                            label=FIG_ARMS[arm])
                b = int(np.argmax(m))
                ax.axhline(m[b] - s[b], color=FIG_COLORS[arm], lw=0.8, ls="--")
                if cv in x:
                    c = x.index(cv)
                    ax.plot([cv], [m[c]], ls="none", marker="o", ms=10, mfc="none", mec=ink, mew=1.0)
            if enc == "PO":
                ax.axvline(current, color=ink2, lw=0.8, ls=":")
                ax.text(current, 0.02, f" current {current}", transform=ax.get_xaxis_transform(), fontsize=7, color=ink2, ha="left", va="bottom")
            ax.set_xscale("log", base=2)
            if xs:
                ticks = [2 ** t for t in range(int(np.floor(np.log2(min(xs)))), int(np.ceil(np.log2(max(xs)))) + 1)]
                ax.xaxis.set_major_locator(FixedLocator(ticks))
                ax.xaxis.set_minor_locator(NullLocator())
                ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
            ax.tick_params(labelsize=7, color=ink2)
            ax.set_xlabel(xlabel, fontsize=8, color=ink)
            ax.set_title(f"{FIG_ENCS.get(enc, enc)}, $\\varepsilon$ = {e_txt}", fontsize=8, color=ink)
            ax.grid(axis="y", color="#e5e5e5", lw=0.6)
            for side in ("top", "right"):
                ax.spines[side].set_visible(False)
        axes[i][0].set_ylabel("validation macro-F1", fontsize=8, color=ink)
    extra = [Line2D([], [], ls="none", marker="o", ms=8, mfc="none", mec=ink, label="value chosen in that sweep"),
             Line2D([], [], color=ink2, lw=0.8, ls="--", label="best mean minus one SE")]
    h, lab = axes[0][0].get_legend_handles_labels()
    fig.legend(h + extra, lab + [e.get_label() for e in extra], loc="lower center", ncol=4, fontsize=7, frameon=False)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig_dir.mkdir(parents=True, exist_ok=True)
    paths = [fig_dir / "mg_select_bins.png", fig_dir / "mg_select_bins.pdf"]
    fig.savefig(paths[0], dpi=130)
    fig.savefig(paths[1])
    plt.close(fig)
    return paths


def _fmt_v(v: Any) -> str:
    if isinstance(v, (list, tuple)):
        return "(" + ", ".join(f"{float(x):.3f}" for x in v) + ")"
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)


def _nondecreasing(pairs: Sequence[tuple[float, float]]) -> bool:
    v = [b for _, b in sorted(pairs)]
    return all(x <= y for x, y in zip(v, v[1:]))


def report(cfg: dict[str, Any], runner: Runner) -> dict[str, Any]:
    """results/mg_select.json, results/reports/mg_select.md and results/figures/mg_select_bins.png (and .pdf) from the state of the
    stages that have run (nothing is trained here except a cached evaluation that is missing)."""
    from ppfeddata.interpret import to_jsonable

    st = load_state(cfg)
    delta, K = runner.delta, runner.K
    S = len(runner.seeds)
    d_target = 1 / math.sqrt(2)                       # C.2 (e): one seed std, for equal stds and uncorrelated seeds
    out: dict[str, Any] = {"seeds": list(runner.seeds), "grid": st.get("grid"), "points_run": points_run(st), "stops": st.get("stops", {}),
                           "rf": st.get("rf"), "timing": st.get("timing"), "points": {},
                           "memory_budget_bytes": st.get("memory_budget_bytes"),
                           "comparisons": {}, "hypotheses": {}, "accounting": {}, "checks": st.get("checks", {}), "rf_retune": {}, "searches": {},
                           "power": {"effect": d_target, "seeds": S, "power": paired_power(d_target, S),
                                     "seeds_for_0.8": seeds_for_power(d_target, 0.8), "seeds_for_0.9": seeds_for_power(d_target, 0.9)},
                           "trecon": trecon_table(K, num_shares=int(cfg["secagg"]["num_shares"]))}
    for key, sel in sorted(st.get("select", {}).items(), key=lambda kv: (kv[1]["enc"], kv[1]["eps"])):
        enc, eps = sel["enc"], float(sel["eps"])
        rfs = arm_rfs(sel, rf_from_state(st, eps))
        out["rf_retune"][key] = {a: {k3: v3 for k3, v3 in r_.items() if k3 != "log"} for a, r_ in sel.get("rf_retune", {}).items()}
        out["searches"][key] = _search_summary(sel)
        pt = out["points"].setdefault(f"{eps:g}", {})
        arms = arms_at(sel)
        for name, g in arms.items():
            rf = rfs[name]
            s = runner.score(g, rf)
            row = {"label": g.label(), "val_mean": s.mean, "val_se": s.se, "cells": s.cells}
            if runner.have(g.norm(), rf, ("test",)):
                f, _ = val_matrix(runner, g, rf, "test")
                row.update(test_mean=float(f.mean()), test_std=float(f.std()))
            meta = json.loads(runner._meta_path(g.norm(), rf).read_text(encoding="utf-8"))["seeds"]
            row["n_syn_per_seed"] = [m_.get("n_syn") for m_ in meta]
            sc = meta[0].get("scales")
            if sc and any(sc.values()):
                row["eps_release"] = meta[0].get("eps")
                row["delta_curve"] = delta_curve(sc, runner.data.n["train"])
                row["honest_curve"] = mg.eps_honest_curve(sc, A_ATTR, delta, K, MECH)
                row["rdp_orders"] = rdp_order_check(sc, delta)
            pt[name] = row
        acc = out["accounting"].setdefault(f"{enc}@{eps:g}", {})
        acc["eps_val_fed"] = sel.get("eps_val_fed")
        acc["mu_sel"] = sel["mu"]["mu_sel"]
        for arm in ("central", "fed"):
            fits = _search_fits(runner, rfs[f"{enc}-{arm}"], sel[arm]["scores"] + sel.get(f"{arm}_first", {}).get("scores", []))
            acc[f"eps_train_{arm}_search_all_seeds"] = eps_train_search(fits, delta)
            acc[f"eps_train_{arm}_search_one_seed"] = eps_train_search(fits, delta, per_seed=True)
            acc[f"n_configs_{arm}"] = sel[arm]["n_configs"]
        # H3, H7 on validation
        sp = [l_ for l_ in sel["central"]["log"] if l_["param"] == "split"]
        out["hypotheses"].setdefault("H3", {})[f"{enc}@{eps:g}"] = sp[-1]["maximin_within_1se"] if sp else None
        ch = sel["central"]["chosen_score"]
        out["hypotheses"].setdefault("H7", {})[f"{enc}@{eps:g}"] = {"rule_mean": sel["rule_score"]["mean"], "chosen_mean": ch["mean"],
                                                                    "chosen_se": ch["se"], "within_1se": bool(sel["rule_score"]["mean"] >= ch["mean"] - ch["se"])}
    # the current configuration with the study's rows and with the rule's rows (C.8 (g)), where they have run
    refs = current_refs(cfg)
    for e, pair in refs.items():
        pt = out["points"].get(f"{e:g}")
        if pt is None:
            continue
        rf = rf_from_state(st, e)
        for tag, g in pair.items():
            if not runner.have(g.norm(), rf, ("val",)):
                continue
            s = runner.score(g, rf)
            row = {"label": g.label(), "val_mean": s.mean, "val_se": s.se, "cells": s.cells,
                   "n_syn_per_seed": [m_.get("n_syn") for m_ in json.loads(runner._meta_path(g.norm(), rf).read_text(encoding="utf-8"))["seeds"]]}
            if runner.have(g.norm(), rf, ("test",)):
                f, _ = val_matrix(runner, g, rf, "test")
                row.update(test_mean=float(f.mean()), test_std=float(f.std()))
            pt[tag] = row
    # comparisons on test (R1), where the test runs exist
    for e_key, pt in out["points"].items():
        eps = float(e_key)
        rf = rf_from_state(st, eps)
        sel = {k2.split("@")[0]: v for k2, v in st["select"].items() if k2.split("@")[1] == e_key}   # by key: a midpoint has more digits than its key
        gens, rfs = {}, {"current": rf, "current-rulerows": rf}
        for enc, s_ in sel.items():
            gens.update(arms_at(s_))
            gens[f"{enc}-central-pickbest"] = _gen_of(s_["central"]["pick_best"])
            gens[f"{enc}-fed-pickbest"] = _gen_of(s_["fed"]["pick_best"])
            rfs.update(arm_rfs(s_, rf))
        if eps in refs:
            gens.update(refs[eps])
        pairs = [("P0-central", "PO-central"), ("P0-fed", "PO-fed"), ("P0-rule", "PO-rule"), ("PO-fed", "PO-central"), ("P0-fed", "P0-central"),
                 ("PO-rule", "PO-central"), ("P0-rule", "P0-central"), ("PO-central-pickbest", "PO-central"), ("P0-central-pickbest", "P0-central"),
                 ("PO-fed-pickbest", "PO-fed"), ("P0-fed-pickbest", "P0-fed")]
        arm_names = ("PO-central", "P0-central", "PO-fed", "P0-fed", "PO-rule", "P0-rule")
        if "current" in gens:
            # C.8 (g): the rows alone (rule's rows against the study's), then each arm against both references
            pairs += [("current-rulerows", "current")] + [(a, "current") for a in arm_names] + [(a, "current-rulerows") for a in arm_names]
        for a, b in pairs:
            if a in gens and b in gens and runner.have(gens[a], rfs[a], ("test",)) and runner.have(gens[b], rfs[b], ("test",)):
                out["comparisons"][f"{a} vs {b} @{e_key}"] = compare(runner, gens[a], gens[b], rfs[a], rfs[b], "test", streams=True)
    # the stop references on test, wherever `test` ran them (the largest and the smallest point then, C.5 (g)): each configuration against its noise-free
    # release and against the same forest trained on permuted labels (chance level)
    pr = out["points_run"]
    for tk, d in st.get("test", {}).items():
        if not pr or "-nodp@" in tk or "pickbest" in tk or tk.startswith("current-rulerows@"):
            continue
        name, e_key = tk.split("@")
        g, rf_ = _gen_of(d["gen"]), RF(**d["rf"])
        if runner.have(replace(g, nodp=True).norm(), rf_, ("test",)) and runner.have(g.norm(), rf_, ("test",)):
            out["comparisons"][f"{name} vs {name}-nodp @{e_key}"] = compare(runner, g, replace(g, nodp=True), rf_, rf_, "test", streams=True)
        if runner.have(g.norm(), rf_, ("test", "perm_test")):
            out["comparisons"][f"{name} vs {name}-perm @{e_key}"] = compare(runner, g, g, rf_, rf_, "test", "perm_test", streams=True)
    # H1, H2: the chosen bins against epsilon (a trend needs two points at least; C.10)
    for enc in ("PO", "P0"):
        for arm in ("central", "fed"):
            pts = [(float(v["eps"]), _gen_of(v[arm]["chosen"])) for v in st.get("select", {}).values() if v["enc"] == enc]
            if len(pts) == 1:
                for h, b in (("H1", pts[0][1].b_coarse), ("H2", pts[0][1].b_fine)):
                    out["hypotheses"].setdefault(h, {})[f"{enc}-{arm}"] = {"pairs": [(pts[0][0], b)], "nondecreasing": None,
                                                                          "note": "one point: not judged (SPEC_DEVIATIONS C.10)"}
            elif pts:
                out["hypotheses"].setdefault("H1", {})[f"{enc}-{arm}"] = {"pairs": [(e, g.b_coarse) for e, g in sorted(pts)],
                                                                         "nondecreasing": _nondecreasing([(e, g.b_coarse) for e, g in pts])}
                out["hypotheses"].setdefault("H2", {})[f"{enc}-{arm}"] = {"pairs": [(e, g.b_fine) for e, g in sorted(pts)],
                                                                         "nondecreasing": _nondecreasing([(e, g.b_fine) for e, g in pts])}
    for key, rows in st.get("hyp_n", {}).items():
        base = _gen_of(st["select"][key]["central"]["chosen"])
        seq = [(0, base.b_coarse, base.b_fine)] + [(r_["sub"], *r_["h4_chosen"]) for r_ in rows]
        steps = [(math.log2(b[1] / a[1]), math.log2(b[2] / a[2])) for a, b in zip(seq, seq[1:])]
        out["hypotheses"].setdefault("H4", {})[key] = {"sequence": seq, "log2_steps": steps, "predicted_step": (-1, -2),
                                                       "always_down": all(x < 0 and y < 0 for x, y in steps)}
        h6 = []
        for r_ in rows:
            last = [l_ for l_ in r_["h6_log"] if l_["param"] == "split"]
            h6.append({"sub": r_["sub"], "chosen": r_["h6_chosen"], "full_n_split": list(base.split), "maximin_within_1se": last[-1].get("maximin_within_1se") if last else None})
        out["hypotheses"].setdefault("H6", {})[key] = h6
    if st.get("hyp_block"):
        for enc in ("PO", "P0"):
            pairs_ = [(float(k2.split("@")[1]), v["chosen"]) for k2, v in st["hyp_block"].items() if k2.startswith(enc + "@")]
            if pairs_:
                out["hypotheses"].setdefault("H5", {})[enc] = {"pairs": sorted(pairs_), "nondecreasing": _nondecreasing(pairs_)}
    out = to_jsonable(out)
    res = Path(cfg["compute"]["runs_csv"]).parent
    (res / "mg_select.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    md = report_md(out)
    save_report(res / "reports" / "mg_select.md", md)
    figs = _fig_search(out, res / "figures")
    out["paths"] = [str(res / "mg_select.json"), str(res / "reports" / "mg_select.md")] + [str(f_) for f_ in figs]
    return out


def report_md(out: dict[str, Any]) -> str:
    pr = out.get("points_run") or []
    later = ", ".join(f"{e:g}" for e in pr if e != 1.0)
    scope = (f"Grid of epsilon: {out.get('grid')}." if out.get("grid") else
             f"Points run: {', '.join(f'{e:g}' for e in pr) or 'none'}. The grid of C.3 (a) was not built: the scope was cut to epsilon 1 "
             f"(SPEC_DEVIATIONS C.10){f' and epsilon {later} was added later' if later else ''}, so the other points of the grid, "
             f"{'' if len(pr) > 1 else 'H1, H2, '}H4 to H6 and the checks of C.4 (g), (h) did not run, and nothing below is claimed for another epsilon.")
    L = ["# Selection experiment: how the numbers of FedDP-Marginal are chosen (SPEC_DEVIATIONS C.2-C.10)", "",
         f"Seeds: {len(out['seeds'])}. {scope} Every number below comes from `results/mg_select.json`.",
         (f"Memory budget of the rows' and the trees' upper limits (recorded at the first stage, C.8 (d)): "
          f"{out['memory_budget_bytes'] / 2 ** 30:.2f} GB; a choice at a limit is listed with its cause and read as \"at least\"."
          if out.get("memory_budget_bytes") else "Memory budget: not recorded."), "",
         "## Chosen configuration of each arm, and the current configuration with the study's rows and with the rule's rows (C.8 (g))", "",
         "| epsilon | arm | configuration | val macro-F1 (SE) | test macro-F1 (seed std) | released cells | synthetic rows per class (seed range) |",
         "|---|---|---|---|---|---|---|"]
    for e_key, pt in sorted(out["points"].items(), key=lambda kv: float(kv[0])):
        for name, r_ in sorted(pt.items()):
            test = f"{r_['test_mean']:.4f} ({r_['test_std']:.4f})" if "test_mean" in r_ else "not run"
            ns = [v for v in r_.get("n_syn_per_seed", []) if v]
            rows_txt = (f"{min(ns)}" if min(ns) == max(ns) else f"{min(ns)}-{max(ns)}") if ns else "n/a"
            L.append(f"| {e_key} | {name} | `{r_['label']}` | {r_['val_mean']:.4f} ({r_['val_se']:.4f}) | {test} | {r_['cells']:.0f} | {rows_txt} |")
    L += ["", "## Comparisons on test (R1 of spec v1.3)", "",
          "| comparison | difference | 95 % interval (rows) | seed std | effect | effect at 1 % / 10 % | power for the measured effect | resamples | "
          "95 % interval and effect, bootstrap over whole streams |", "|---|---|---|---|---|---|---|---|---|"]
    for k2, c in out["comparisons"].items():
        lv, sc = c.get("levels", {}), c.get("streams")
        stxt = f"[{sc['lo']:+.4f}, {sc['hi']:+.4f}], {sc['effect']}{' †' if sc['effect'] != c['effect'] else ''}" if sc else "n/a"
        L.append(f"| {k2} | {c['delta']:+.4f} | [{c['lo']:+.4f}, {c['hi']:+.4f}] | {c['sigma']:.4f} | {c['effect']} | {lv.get('0.01', 'n/a')} / "
                 f"{lv.get('0.1', 'n/a')} | {c.get('power_measured', float('nan')):.3f} | {c.get('B', 'n/a')}{'' if c.get('B_stable', True) else ' (guard)'} | "
                 f"{stxt} |")
    if any((c.get("streams") or {}).get("effect", c["effect"]) != c["effect"] for c in out["comparisons"].values()):
        L += ["", "† the verdict changes with the bootstrap over whole TCP streams (packets of one stream are correlated, so the interval over "
                  "rows is too narrow)."]
    if out.get("stops"):
        L += ["", "## Stop references on validation (C.3 (a)): each arm against its noise-free release and against permuted labels", "",
              "| epsilon | arm | minus noise-free: difference [95 % interval], effect | minus permuted labels: difference [95 % interval], effect | "
              "upper stop | lower stop |", "|---|---|---|---|---|---|"]
        for e_key, arms in sorted(out["stops"].items(), key=lambda kv: float(kv[0])):
            for name, s_ in sorted(arms.items()):
                u, p_ = s_["vs_nodp"], s_["vs_perm"]
                L.append(f"| {e_key} | {name} | {u['delta']:+.4f} [{u['lo']:+.4f}, {u['hi']:+.4f}], {u['effect']} | "
                         f"{p_['delta']:+.4f} [{p_['lo']:+.4f}, {p_['hi']:+.4f}], {p_['effect']} | {s_['upper_stop']} | {s_['lower_stop']} |")
    if out.get("searches"):
        L += ["", "## Search paths (C.4): last sweep of every coordinate, the value chosen by the one-standard-error rule and the best mean", "",
              "| encoding @ epsilon | arm | parameter | values tried in the last sweep | chosen | best mean (pick-the-best) |",
              "|---|---|---|---|---|---|"]
        notes = []
        for k2, s_ in out["searches"].items():
            for arm in ("central", "fed", "central_first", "fed_first"):
                a = s_.get(arm)
                if not a:
                    continue
                last: dict[str, Any] = {}
                for l_ in a.get("log") or []:
                    last[l_["param"]] = l_
                for p_, l_ in last.items():
                    L.append(f"| {k2} | {arm} | {p_} | {', '.join(_fmt_v(v) for v in l_['values'])} | {_fmt_v(l_.get('chosen'))} | "
                             f"{_fmt_v(l_.get('best'))} |")
                notes.append(f"- {k2} {arm}: start `{s_['start']}`; {a['n_configs']} configurations, {a['cycles']} cycles"
                             f"{' (cap reached: read as at least)' if a.get('cycle_cap_reached') else ''}; chosen `{a['chosen']}`, "
                             f"pick-the-best `{a['pick_best']}`.")
            rps = [r_ for r_ in (s_.get("rule_per_seed") or []) if isinstance(r_, dict)]
            if rps:
                w2 = [r_["split"][1] for r_ in rps]
                notes.append(f"- {k2} rule of Release 1, per seed: B_fine {sorted({r_['b_fine'] for r_ in rps})}, B_coarse "
                             f"{sorted({r_['b_coarse'] for r_ in rps})}, share of Release 2 {min(w2):.4f} to {max(w2):.4f}.")
        L += [""] + notes + ["", "Figure `results/figures/mg_select_bins.png` (and `.pdf`): validation macro-F1 in the last sweep of the fine and the "
                                 "coarse bins of each search (other settings as at that step), with one standard error, the threshold of the rule and the "
                                 "value chosen at that step."]
    pw = out.get("power", {})
    if pw:
        L += ["", f"Seeds: {pw['seeds']}; power of the paired t-test for an effect of one seed std (standardised {pw['effect']:.4f}): "
                  f"{pw['power']:.3f}; seeds for power 0.8: {pw['seeds_for_0.8']}, for 0.9: {pw['seeds_for_0.9']} (C.2 (e))."]
    rfst = out.get("rf") or {}
    if rfst.get("settings"):
        L += ["", "## Forest settings of the searches, on the current configurations (C.5 (a), stage `rf`)", "",
              "| epsilon | settings | values tried, last cycle | forest runs | caps reached |", "|---|---|---|---|---|"]
        for e_key, s_ in rfst["settings"].items():
            last = {}
            for l_ in rfst.get("log", {}).get(e_key, []):
                last[l_["param"]] = l_["values"]
            tried = "; ".join(f"{p_} {min(v_)}-{max(v_)}" for p_, v_ in last.items())
            caps = rfst.get("caps", {}).get(e_key)
            L.append(f"| {e_key} | `{json.dumps(s_)}` | {tried} | {rfst.get('n_configs', {}).get(e_key, 'n/a')} | "
                     f"{'n/a' if caps is None else (', '.join(caps) or 'none')} |")
    if out.get("rf_retune"):
        L += ["", "## Forest settings tuned again on each arm's choice (C.5 (a))", "", "| encoding @ epsilon | arm | settings | changed (selection repeated) | caps reached |",
              "|---|---|---|---|---|"]
        for k2, arms in out["rf_retune"].items():
            for a, r_ in arms.items():
                L.append(f"| {k2} | {a} | `{json.dumps(r_.get('chosen'))}` | {r_.get('changed')} | {', '.join(r_.get('caps', [])) or 'none'} |")
    L += ["", "## Privacy of the selection", "", "| encoding @ epsilon | mu of the federated selection | epsilon of the validation rows (federated) | "
          "epsilon of the training rows over the central search, all seeds / one seed | over the federated search, all seeds / one seed |", "|---|---|---|---|---|"]
    fmt = lambda v: "n/a" if v is None else f"{v:.3g}"                                  # noqa: E731
    for k2, a in out["accounting"].items():
        L.append(f"| {k2} | {fmt(a.get('mu_sel'))} | {fmt(a.get('eps_val_fed'))} | {fmt(a.get('eps_train_central_search_all_seeds'))} / "
                 f"{fmt(a.get('eps_train_central_search_one_seed'))} | {fmt(a.get('eps_train_fed_search_all_seeds'))} / {fmt(a.get('eps_train_fed_search_one_seed'))} |")
    L += ["", "## Hypotheses of C.4 (i)", ""]
    for h, v in out["hypotheses"].items():
        L.append(f"- **{h}**: `{json.dumps(v, default=str)[:900]}`")
    L += ["", "## T_recon (C.3 (d))", "", "| t honest | T_recon | colluding gateways resisted | dropouts tolerated |", "|---|---|---|---|"]
    L += [f"| {r_['t_honest']} | {r_['T_recon']} | {r_['max_colluding']} | {r_['max_dropouts']} |" for r_ in out["trecon"]]
    L += ["", "## Checks (C.4 (g), (h))", ""]
    for k2, v in out.get("checks", {}).items():
        L.append(f"- {k2}: `{json.dumps(v, default=str)[:600]}`")
    return "\n".join(L) + "\n"


# --------------------------------------------------------------------------------------------------
# Plan: counts of the design before anything runs
# --------------------------------------------------------------------------------------------------
class _MockRunner:
    """Stands in for `Runner` when counting: every configuration is scored by its distance to a reference configuration (unique best,
    differences far above the standard error), so a search follows the path on which the reference is already optimal."""

    def __init__(self, ref: Gen, delta: float):
        self.ref, self.delta, self.seen = ref.norm(), delta, set()

    def score(self, g: Gen, rf: RF, arm: str = "central", mu: float | None = None) -> Score:
        g = g.norm()
        self.seen.add(g.key)
        r = self.ref
        d = (abs(math.log2(g.b_fine / r.b_fine)) + abs(math.log2(g.b_coarse / r.b_coarse)) + float(np.abs(np.subtract(g.split, r.split)).sum())
             + (g.struct != r.struct) + (g.fuse != r.fuse) + (g.root != r.root) + abs(math.log10(g.alpha / r.alpha))
             + abs(math.log2(g.n_syn / r.n_syn)))
        sz = mg.stage_sizes(A_ATTR)
        cells = sz["fine"] * g.b_fine + (sz["pairs"] + sz["edges"]) * g.b_coarse ** 2
        return Score(g, 1.0 - d, 1e-9, 0.0, [], float(cells), 0.0, arm)


def search_path_count(eps: float, delta: float, n_hat: Sequence[float], start: Gen, ref: Gen | None = None,
                      params: Sequence[str] = PARAMS) -> int:
    """Configurations of one search when `ref` (default: the start) is the unique best: the path with the fewest moves."""
    m = _MockRunner(ref or start, delta)
    m.n_hat = list(n_hat)
    S = Search(m, RF(), start, n_hat, "central", params=params)              # type: ignore[arg-type]
    S.run()
    return len(m.seen)


def search_cap(eps: float, delta: float, n_hat: Sequence[float], start: Gen) -> int:
    """Upper bound of one search: `CYCLES` cycles, every extension and every halving up to `GUARD` (the rows of C.8 extend at both ends)."""
    b = bounds(eps, delta, start.split, n_hat)
    nc = len(pow2_range(2, b["b_coarse"])) + 1
    nf = len(pow2_range(2, b["b_fine"])) + 1
    per = (nc + 3 * GUARD) + (nf + 3 * GUARD) + (5 + 6 * GUARD) + len(STRUCTS) + 2 + 2 + (4 + 4 * GUARD) + (3 + 4 * GUARD)
    return CYCLES * per


class _MockOOB:
    """Stands in for the forest runs when counting: the out-of-bag score has a unique best at `ref` (by default the powers of 2 nearest the
    study's settings and 8 split variables), so a forest search follows its shortest path; its class count only sets the leaf limit."""

    def __init__(self, S: int, ref: RF | None = None):
        self.seeds, self.k = tuple(range(S)), 6
        r = ref or RF()
        self.ref = RF(_pow2_near(r.n_trees), r.max_features if isinstance(r.max_features, int) else 8, _pow2_near(r.min_leaf))

    def oob_fn(self, g: Gen, rf: RF, trees: Sequence[int]) -> dict[int, np.ndarray]:
        r = self.ref
        mf = rf.max_features if isinstance(rf.max_features, int) else -1
        d = abs(math.log2(rf.min_leaf / r.min_leaf)) + (mf != r.max_features)
        return {int(t): np.full(len(self.seeds), 0.5 - 0.01 * (d + abs(math.log2(int(t) / r.n_trees)))) for t in trees}


def rf_path_count(start: RF = RF()) -> int:
    """Runs of one forest search on its shortest path (C.5 (a), C.7 (k), C.8): the best lies at the start's own grid points."""
    return tune_rf(_MockOOB(len(SEEDS), start), Gen(), start)["n_configs"]          # type: ignore[arg-type]


def rf_cap() -> int:
    """Upper bound of one forest search: `CYCLES` cycles; trees take one run and one more per extension, max_features its whole grid, leaf
    size starts with 3 values and each of up to `GUARD` extensions adds at most 2 (one at each end)."""
    d = len(p0.m_columns())
    n_mf = len(set(pow2_range(1, d)) | {1, d})
    return CYCLES * ((1 + GUARD) + n_mf + (3 + 2 * GUARD))


def plan(cfg: dict[str, Any], runner: Runner | None = None, timing: dict[str, Any] | None = None) -> dict[str, Any]:
    """Counts of the design before anything runs. One configuration = one fit, sampling, forest and prediction for each of the 18 seeds
    (a forest run of C.5 counts as one configuration). The bounds of C.4 (a) need the class sizes, which the runs read from Release 1; for
    the count only, the public quota is used.

    Per epsilon and encoding, at the least: the central search on its shortest path (the federated search re-uses its runs), the rule arm,
    the four stop references (no noise and permuted labels of the central and rule arms), and the forest retune of C.5 (a) on the two
    distinct choices with no change, started from settings that are already on the grids. At the most: both searches at their cap, repeated once at their cap after a retune that changes the
    forest, the rule arm scored twice, six stop references and three forest searches at their cap."""
    delta = float(cfg["dp"]["delta"])
    n_pub = [float(v[0]) for v in cfg["quota"].values()]
    rfm, rfc = rf_path_count(), rf_cap()
    rfg = rf_path_count(RF(n_trees=128, max_features=8, min_leaf=1))   # retune: the start is already a point of the grids
    rows = []
    for eps in (0.25, 0.5, 1.0, 2.0, 4.0, 5.0, 8.0, 10.0, 16.0, 32.0, 64.0):
        mu1 = mg.noise_scales(eps, delta, A_ATTR, EQUAL, MECH)["fine"]
        b_fine = pow2ceil(max(n_pub) / math.sqrt(mu1))
        rs = rule_scales(np.asarray(n_pub), mu1, eps, delta, A_ATTR)
        start = Gen("PO", b_fine, min(rs["b_coarse_bound"], b_fine), rs["split"], eps=eps, n_syn=rule_rows(n_pub, len(n_pub))).norm()
        path = search_path_count(eps, delta, n_pub, start)
        cap = search_cap(eps, delta, n_pub, start)
        h4 = search_path_count(eps, delta, n_pub, start, params=("b_coarse", "b_fine"))
        h6 = search_path_count(eps, delta, n_pub, start, params=("split",))
        h5 = search_path_count(eps, delta, n_pub, start, params=("b_coarse",))
        per_min = 2 * (path + 1 + 4 + 2 * rfg)
        per_max = 2 * (4 * cap + 2 + 6 + 3 * rfc)
        rows.append({"eps": eps, "start": start.label(), "bounds": bounds(eps, delta, start.split, n_pub), "search_path": path, "search_cap": cap,
                     "per_eps_min": per_min, "per_eps_max": per_max, "hyp_n_per_level_min": 2 * (1 + h4 + h6 + 1),
                     "hyp_block_min": 2 * (1 + h5)})
    out = {"seeds": len(SEEDS), "per_eps": rows,
           "rf_search": {"path": rfm, "path_on_grid": rfg, "cap": rfc},
           "rf_stage": {"min": 3 * rfm, "max": 3 * rfc, "note": "one forest search per current configuration (MGs-eps1, MGr-eps5, MGs-eps10)"},
           "grid_min": "1, 5, 10 and one of 2 or 0.5 (four points)",
           "grid_note": "doubling from 1 stops at the first epsilon where no arm can be told from its noise-free release, halving at the first where "
                        "no arm can be told from chance (R1 on validation); epsilon 1 can meet both stops only if the noise-free release were at "
                        "chance, so at least one of 2 and 0.5 runs; then 5, 10 and the midpoints. The real grid is known only after the runs.",
           "hyp_n_note": "H4 and H6 at epsilon 1, 5 and 10, per level of subsampling (until chance): both encodings, the rule at that level, the two "
                         "restricted searches on their shortest path, the chance reference",
           "hyp_block_note": "H5 at every point of the grid: both encodings, the rule in the block view, the B_coarse search on its shortest path",
           "test_per_point_max": 2 * (3 + 2) + 2,
           "test_note": "per point: the three arms and the two pick-the-best choices of each encoding; at 1, 5 and 10 the current configuration "
                        "with the study's rows and with the rule's rows (C.8 (g), also on validation); at the largest epsilon one noise-free "
                        "run and at the smallest one chance run per arm",
           "timing": timing or {}}
    if timing and timing.get("seconds_per_config"):
        # the time of a configuration depends on the forest; each epsilon takes the time measured with the forest its searches use
        # (`rf_eps_of`), none when that forest does not fit in the memory budget at the rows the searches start from
        sec0 = float(timing["seconds_per_config"])
        out["seconds_per_config"] = sec0
        by = timing.get("seconds_by_rf_eps") or {}
        out["seconds_by_rf_eps"] = by
        rfst = {"rf": {"settings": timing.get("rf_settings") or {}}}
        for r_ in rows:
            key = rf_eps_of(rfst, r_["eps"])
            sec = by.get(key, sec0) if key is not None else sec0
            r_["rf_eps"], r_["seconds_per_config"] = key, sec
            if sec is not None:
                r_["hours_min"] = r_["per_eps_min"] * sec / 3600
                r_["hours_max"] = r_["per_eps_max"] * sec / 3600
    return out


def plan_text(out: dict[str, Any]) -> str:
    sec = out.get("seconds_per_config")
    L = [f"mg-select plan: {out['seeds']} seeds per configuration", "",
         f"{'eps':>6} {'B_coarse/B_fine bounds':>24} {'search path':>12} {'search cap':>11} {'per eps min':>12} {'per eps cap':>12}"
         + ("  hours min / cap" if sec else "") + f" {'H4+H6 per level':>16} {'H5':>4}"]
    for r_ in out["per_eps"]:
        b = r_["bounds"]
        L.append(f"{r_['eps']:>6g} {str(b['b_coarse']) + ' / ' + str(b['b_fine']):>24} {r_['search_path']:>12} {r_['search_cap']:>11} "
                 f"{r_['per_eps_min']:>12} {r_['per_eps_max']:>12}"
                 + (f"  {r_['hours_min']:>5.1f} / {r_['hours_max']:<6.1f}" if "hours_min" in r_ else ("  forest > budget" if sec else ""))
                 + f" {r_['hyp_n_per_level_min']:>16} {r_['hyp_block_min']:>4}")
    rs = out["rf_search"]
    L += ["", f"grid at the least: {out['grid_min']}", out["grid_note"],
          f"one forest search: {rs['path']} runs at the least from the study's settings, {rs['path_on_grid']} from settings on the grids "
          f"(the retune), {rs['cap']} at the most",
          f"forest stage: {out['rf_stage']['min']} to {out['rf_stage']['max']} runs ({out['rf_stage']['note']})",
          f"H4 + H6: {out['hyp_n_note']}", f"H5: {out['hyp_block_note']}",
          f"test per point: at most {out['test_per_point_max']} configurations ({out['test_note']})"]
    if sec:
        L.append(f"measured: {sec:.1f} s per configuration (18 seeds)")
        by = out.get("seconds_by_rf_eps") or {}
        if any(k != "None" for k in by):
            L.append("measured with the forest each epsilon's searches use (stage `rf`, by its epsilon): " + ", ".join(
                f"{k}: {'does not fit in the memory budget at the starting rows' if v is None else f'{v:.1f} s'}" for k, v in sorted(by.items(), key=lambda kv: float(kv[0]) if kv[0] != "None" else 0.0)))
    else:
        L.append("no timing yet: run `mg-select --stage measure`")
    return "\n".join(L)


def measure(cfg: dict[str, Any], runner: Runner) -> dict[str, Any]:
    """Times of single configurations (18 seeds, val predictions) at the corners of the grids, with the synthetic rows per class the
    searches start from (the rule of C.8 (b) on the public quota, the rule arm per seed); cheap, cached like every evaluation. Each corner
    uses the forest the searches use at its epsilon (stage `rf`; the study's before that stage), and the times are kept per forest; a
    corner whose seed task does not fit in the memory budget is not run and is listed as such."""
    st = load_state(cfg)
    n_pub = [float(v[0]) for v in cfg["quota"].values()]
    ns = rule_rows(n_pub, len(n_pub))
    gens = [Gen("PO", 64, 16, (0.3, 0.1, 0.6), eps=1.0), Gen("P0", 64, 16, (0.3, 0.1, 0.6), eps=1.0), Gen("PO", 4096, 64, (0.3, 0.1, 0.6), eps=5.0),
            Gen("P0", 4096, 64, (0.3, 0.1, 0.6), eps=5.0), Gen("PO", 64, 16, (0.3, 0.1, 0.6), "class_maps", eps=1.0),
            Gen("PO", 64, 16, (0.3, 0.1, 0.6), "order2", eps=1.0), Gen("PO", 4096, 64, (0.3, 0.1, 0.6), eps=10.0),
            Gen("P0", 4096, 64, (0.3, 0.1, 0.6), eps=10.0)]
    gens = [replace(g, n_syn=ns) for g in gens] + [Gen("PO", eps=1.0, rule=True), Gen("P0", eps=1.0, rule=True)]
    rows = []
    for g in gens:
        rf, key = rf_from_state(st, g.eps), rf_eps_of(st, g.eps)
        row = {"label": g.label(), "eps": g.eps, "rf_eps": key, "rf": asdict(rf)}
        if not runner.fits_budget(runner.rows_of(g), rf):
            rows.append({**row, "fits_budget": False, "var_bytes": runner.var_bytes(runner.rows_of(g), rf)})
            continue
        r = runner.run(g, rf, ("val",))
        s = runner.score(g, rf)
        rows.append({**row, "fits_budget": True, "wall_seconds": float(r["meta"]["wall_seconds"]),
                     "seed_seconds": [m["seconds"]["total"] for m in r["meta"]["seeds"]], "val_mean": s.mean, "se": s.se, "cells": s.cells})
    by: dict[str, list[float]] = {}
    for r_ in rows:
        by.setdefault(str(r_["rf_eps"]), []).extend([r_["wall_seconds"]] if "wall_seconds" in r_ else [])
    timed = [r_["wall_seconds"] for r_ in rows if "wall_seconds" in r_]
    return {"rows": rows, "seconds_per_config": float(np.median(timed)) if timed else None,
            "seconds_by_rf_eps": {k: (float(np.median(v)) if v else None) for k, v in by.items()},
            "rf_settings": st.get("rf", {}).get("settings"), "memory_budget_bytes": runner.memory_budget, "workers": runner.workers,
            "rf_jobs": runner.rf_jobs, "n_syn": ns}
