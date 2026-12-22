"""Why the B3 one-client check fails in round R (SPEC_DEVIATIONS C.17).

The gate of 8.5 compares the validation loss of FedAvg with one client holding every row (`B3-k1`, 30 rounds x 1 local epoch) with
the centralised B2 (30 epochs) and asks for a relative difference below 5 %. In round R it is 7.62 % (`artifacts/b3_sanity_6class.json`).
The two runs start from the same weights (`fl.core.init_state` and `models.train.train_cvae` both seed torch with the run seed before
building the model), take the same number of optimiser steps and see the same beta schedule; they differ in three ways:

- the value compared: B2 restores its best weights (lowest validation loss after the beta warm-up), B3-k1 gives its last round;
- the optimiser: FedAvg builds a fresh Adam in every round (`fl.core.local_train`), B2 keeps one Adam for the whole run;
- the random streams: the shuffle and the reparameterisation draws of a round come from `fl.core.client_seed`, those of B2 from one
  generator seeded once.

This command retrains the three arms below without Flower, 30 epochs each with the hyper-parameters of B2, on seeds 0, 1 and 2, and
records the validation loss (the B2 measure: final beta, fixed evaluation seed) after every epoch:

- `fl`       : `fl.core.local_train` round after round, as B3-k1 (with one client FedAvg returns that client's weights);
- `fl_adam`  : the same per-round seeds, but one Adam over the 30 rounds (isolates the optimiser reset);
- `b2`       : `models.train.train_cvae` without early stopping, so that its last and its best epoch are both visible.

The arms run with 2 torch threads, as the Flower clients of the runs (`fl.run`, `torch_threads`). Two reproductions tie the arms to the
recorded runs: `fl` seed 0 against the round-30 loss of B3-k1, and `b2` seed 0 run again with the default thread count against the
recorded B2. The arms train only and write no ledger row and no model. Each finished arm is stored at once, so an interrupted run
continues where it stopped. Writes results/b3_k1_check.json and results/reports/b3_k1_check.md (suffix `_11class` in that mode).
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import torch

from ppfeddata.eval.baselines import _table, load_data
from ppfeddata.eval.runs import artifacts_dir, run_id
from ppfeddata.fl import core
from ppfeddata.fl.b3 import mode_suffix
from ppfeddata.md_layout import save_report
from ppfeddata.models.cvae import beta_at, build_layout, numpy_to_tensor
from ppfeddata.models.train import eval_loss, fit_epoch, seed_torch, train_cvae

logger = logging.getLogger("ppfeddata.fl.k1_check")

ARMS = ("fl", "fl_adam", "b2")
FL_THREADS = 2
GATE = 0.05
TAIL = 10


# --------------------------------------------------------------------------------------------------
# Pure helpers (unit-tested)
# --------------------------------------------------------------------------------------------------
def rel(a: float, b: float) -> float:
    """Relative difference of a against b."""
    return float(a) / float(b) - 1.0


def curve_stats(curve: Sequence[float], warm: int, tail: int = TAIL) -> dict[str, float]:
    """`curve[e]` is the validation loss after epoch e (0-based). best = lowest loss from the end of the beta warm-up on, as B2
    restores it; tail = the last `tail` epochs."""
    c = np.asarray(curve, dtype=float)
    t = c[-tail:]
    j = int(np.argmin(c[warm:])) + warm
    return {"last": float(c[-1]), "best": float(c[j]), "best_epoch": j, "tail_mean": float(t.mean()), "tail_sd": float(t.std()),
            "tail_min": float(t.min()), "tail_max": float(t.max()),
            "largest_step": float(np.max(np.abs(np.diff(c[warm:]) / c[warm:-1]))) if len(c) > warm + 1 else float("nan")}


def summarise(d: dict[str, Any]) -> dict[str, Any]:
    """Every number of the report, from the curves and the recorded values."""
    warm, seeds = int(d["warmup_epochs"]), [int(s) for s in d["seeds"]]
    st = {a: {s: curve_stats(d["arms"][f"{a}/{s}"], warm) for s in seeds if f"{a}/{s}" in d["arms"]} for a in ARMS}
    full = all(len(st[a]) == len(seeds) for a in ARMS)
    out: dict[str, Any] = {"stats": st, "complete": full}
    rec = d["recorded"]
    b2h = curve_stats(rec["b2_curve"], warm)
    out["recorded"] = {"rel_diff": rel(rec["fl_val_loss"], rec["b2_val_loss"]), "b2_best_epoch": b2h["best_epoch"],
                       "b2_vs_own_tail": rel(rec["b2_val_loss"], b2h["tail_mean"]), "b2_tail_mean": b2h["tail_mean"],
                       "b2_largest_step": b2h["largest_step"]}
    if 0 in st["fl"]:
        out["recorded"]["fl_tail_mean"] = st["fl"][0]["tail_mean"]
        out["recorded"]["tail_vs_tail"] = rel(st["fl"][0]["tail_mean"], b2h["tail_mean"])
        out["recorded"]["best_vs_best"] = rel(st["fl"][0]["best"], rec["b2_val_loss"])
    repro = {}
    if "fl/0" in d["arms"]:
        repro["fl_seed0_last"] = d["arms"]["fl/0"][-1]
        repro["fl_matches_b3_k1"] = bool(abs(d["arms"]["fl/0"][-1] - rec["fl_val_loss"]) < 1e-4)
    if "b2_default_threads/0" in d["arms"]:
        bd = curve_stats(d["arms"]["b2_default_threads/0"], warm)
        repro["b2_default_threads_best"] = bd["best"]
        repro["b2_matches_recorded"] = bool(abs(bd["best"] - rec["b2_val_loss"]) < 1e-4)
    if 0 in st["b2"]:
        repro["b2_fl_threads_best"] = st["b2"][0]["best"]
    out["reproduction"] = repro
    if full:
        def mean(a: str, k: str) -> float:
            return float(np.mean([st[a][s][k] for s in seeds]))
        out["same_rule"] = {k: {"fl": mean("fl", k), "fl_adam": mean("fl_adam", k), "b2": mean("b2", k),
                                "fl_vs_b2": rel(mean("fl", k), mean("b2", k)), "fl_vs_fl_adam": rel(mean("fl", k), mean("fl_adam", k)),
                                "fl_adam_vs_b2": rel(mean("fl_adam", k), mean("b2", k))} for k in ("tail_mean", "best", "last")}
        out["adam_reset_per_seed"] = {s: rel(st["fl"][s]["tail_mean"], st["fl_adam"][s]["tail_mean"]) for s in seeds}
    return out


# --------------------------------------------------------------------------------------------------
# The arms
# --------------------------------------------------------------------------------------------------
def _arm_fl(ctx: dict[str, Any], seed: int) -> list[float]:
    hp, layout, nc = ctx["hp"], ctx["layout"], ctx["nc"]
    state = core.init_state(layout, nc, hp, seed)
    curve = []
    for r in range(1, ctx["epochs"] + 1):
        state = core.local_train(state, ctx["X"], ctx["y"], layout, nc, hp, 1, r, seed, 0)["state"]
        curve.append(float(core.val_loss(state, ctx["Xv"], ctx["yv"], layout, nc, hp)["loss"]))
    return curve


def _arm_fl_adam(ctx: dict[str, Any], seed: int) -> list[float]:
    hp, layout, nc = ctx["hp"], ctx["layout"], ctx["nc"]
    model = core.make_model(layout, nc, hp)
    model.load_state_dict(core.init_state(layout, nc, hp, seed))
    opt = torch.optim.Adam(model.parameters(), lr=float(hp["lr"]))
    Xt, yt = numpy_to_tensor(ctx["X"]), torch.as_tensor(ctx["y"], dtype=torch.long)
    Xvt, yvt = numpy_to_tensor(ctx["Xv"]), torch.as_tensor(ctx["yv"], dtype=torch.long)
    bs, beta, warm = int(hp["batch_size"]), float(hp["beta"]), int(hp["beta_warmup_epochs"])
    curve = []
    for r in range(1, ctx["epochs"] + 1):
        s = core.client_seed(seed, r, 0)
        seed_torch(s)
        model.train()
        fit_epoch(model, opt, Xt, yt, bs, beta_at(r - 1, beta, warm), np.random.default_rng(s))
        curve.append(float(eval_loss(model, Xvt, yvt, beta)["loss"]))
    return curve


def _arm_b2(ctx: dict[str, Any], seed: int) -> list[float]:
    _, hist = train_cvae(ctx["X"], ctx["y"], ctx["Xv"], ctx["yv"], ctx["nc"], ctx["layout"], ctx["hp"], seed,
                         epochs=ctx["epochs"], patience=None)
    return [float(h["val_loss"]) for h in hist]


ARM_FNS = {"fl": _arm_fl, "fl_adam": _arm_fl_adam, "b2": _arm_b2}


def _recorded(cfg: dict[str, Any], seed: int = 0) -> dict[str, Any]:
    mode, adir = cfg["label_mode"], artifacts_dir(cfg)
    san = json.loads((adir / f"b3_sanity_{mode}.json").read_text(encoding="utf-8"))["single_client"]
    ck = torch.load(adir / run_id("B2", seed, mode) / "model.pt", weights_only=False)
    rounds = core.read_round_log(adir / run_id("B3-k1", seed, mode))
    return {"fl_val_loss": float(san["fl_val_loss"]), "b2_val_loss": float(san["b2_val_loss"]),
            "b2_curve": [float(h["val_loss"]) for h in ck["history"]], "b2_epochs_run": len(ck["history"]),
            "k1_rounds": {int(r["round"]): float(r["val_loss"]) for r in rounds if r.get("val_loss") is not None}, "hp": ck["hp"]}


def paths(cfg: dict[str, Any]) -> tuple[Path, Path]:
    sfx = mode_suffix(cfg)
    return Path(f"./results/b3_k1_check{sfx}.json"), Path(f"./results/reports/b3_k1_check{sfx}.md")


def report_only(cfg: dict[str, Any]) -> Path:
    """Rewrite the report from the stored curves, without training."""
    jpath, rpath = paths(cfg)
    if not jpath.exists():
        raise FileNotFoundError(f"{jpath} not found: run `b3-k1-check` first")
    return write_report(json.loads(jpath.read_text(encoding="utf-8")), rpath)


def run(cfg: dict[str, Any], seeds: Sequence[int] = (0, 1, 2), force: bool = False) -> dict[str, Any]:
    jpath, rpath = paths(cfg)
    rec = _recorded(cfg)
    hp = rec.pop("hp")
    d: dict[str, Any] = {}
    if jpath.exists() and not force:
        d = json.loads(jpath.read_text(encoding="utf-8"))
        if d.get("hp") != hp or [int(s) for s in d.get("seeds", [])] != list(seeds):
            d = {}
    default_threads = torch.get_num_threads()
    d.update({"label_mode": cfg["label_mode"], "seeds": list(seeds), "epochs": int(hp["epochs"]),
              "warmup_epochs": int(hp["beta_warmup_epochs"]), "hp": hp, "fl_threads": FL_THREADS,
              "default_threads": d.get("default_threads", default_threads), "recorded": rec})
    d.setdefault("arms", {})
    d.setdefault("seconds", {})
    data, schema = load_data(cfg)
    ctx = {"hp": hp, "layout": build_layout(schema), "nc": len(schema["label_map"]), "epochs": int(hp["epochs"]),
           "X": data["train"]["X"], "y": data["train"]["y"], "Xv": data["val"]["X"], "yv": data["val"]["y"]}
    todo = [(a, s, FL_THREADS) for a in ARMS for s in seeds] + [("b2_default_threads", 0, int(d["default_threads"]))]
    for arm, seed, threads in todo:
        key = f"{arm}/{seed}"
        if key in d["arms"]:
            continue
        torch.set_num_threads(threads)
        t0 = time.perf_counter()
        d["arms"][key] = ARM_FNS["b2" if arm == "b2_default_threads" else arm](ctx, seed)
        d["seconds"][key] = time.perf_counter() - t0
        jpath.parent.mkdir(parents=True, exist_ok=True)
        jpath.write_text(json.dumps(d, indent=1), encoding="utf-8")
        logger.info("%s (%d threads): last %.4f, %.0f s", key, threads, d["arms"][key][-1], d["seconds"][key])
    torch.set_num_threads(default_threads)
    d["summary"] = summarise(d)
    jpath.write_text(json.dumps(d, indent=1), encoding="utf-8")
    write_report(d, rpath)
    return d


# --------------------------------------------------------------------------------------------------
# Report
# --------------------------------------------------------------------------------------------------
def _pct(x: float) -> str:
    return f"{x * 100:+.1f} %"


def write_report(d: dict[str, Any], out: str | Path | None = None) -> Path:
    out = Path(out) if out is not None else Path("./results/reports/b3_k1_check.md" if d["label_mode"] == "6class"
                                                 else f"./results/reports/b3_k1_check_{d['label_mode']}.md")
    sm = summarise(d)
    rec, r, rp = d["recorded"], sm["recorded"], sm["reproduction"]
    warm, seeds = int(d["warmup_epochs"]), [int(s) for s in d["seeds"]]
    L = [f"# B3 one-client check: why the gate fails ({d['label_mode']})", "",
         "Auto-generated by `ppfeddata b3-k1-check` (SPEC_DEVIATIONS C.17). The gate of 8.5 compares the validation loss of FedAvg with one "
         "client holding every row (B3-k1, 30 rounds x 1 local epoch) with the centralised B2 and asks for a relative difference below "
         f"{GATE * 100:.0f} %. The two runs start from the same weights and take the same number of steps with the same beta schedule. "
         "This report retrains, without Flower and with the hyper-parameters of B2, three arms on seeds "
         f"{', '.join(map(str, seeds))}, {d['epochs']} epochs each, and records the validation loss after every epoch: `fl` (fresh Adam in every "
         "round, as B3-k1), `fl_adam` (the same per-round seeds, one Adam for the whole run) and `b2` (B2 without early stopping). The arms "
         f"run with {d['fl_threads']} torch threads, as the Flower clients. Nothing here enters the ledger; the gate result is not changed.", "",
         "## The recorded check (seed 0)", "",
         f"- B3-k1, last round: {rec['fl_val_loss']:.4f}. B2, its restored best epoch (epoch {r['b2_best_epoch']}, 0-based, of "
         f"{rec['b2_epochs_run']}): {rec['b2_val_loss']:.4f}. Relative difference {_pct(r['rel_diff'])} (gate {GATE * 100:.0f} %).",
         f"- By construction the B2 value is the lowest point of its curve after the warm-up: {_pct(r['b2_vs_own_tail'])} against the "
         f"mean of its own last {TAIL} epochs "
         f"({r['b2_tail_mean']:.4f}). The largest change between two consecutive epochs after the warm-up is {r['b2_largest_step'] * 100:.1f} %.",
         ]
    if "tail_vs_tail" in r:
        L.append(f"- Compared under the same rule on seed 0: mean of the last {TAIL} epochs {_pct(r['tail_vs_tail'])} "
                 f"({r['fl_tail_mean']:.4f} against {r['b2_tail_mean']:.4f}); best epoch against best epoch {_pct(r['best_vs_best'])}.")
    L += ["", "## Reproduction of the recorded runs", ""]
    if "fl_matches_b3_k1" in rp:
        L.append(f"- `fl` seed 0 ends at {rp['fl_seed0_last']:.4f}, the recorded B3-k1 round 30 at {rec['fl_val_loss']:.4f}: "
                 + ("reproduced, so the arm is the recorded run without Flower." if rp["fl_matches_b3_k1"] else "NOT reproduced."))
    if "b2_matches_recorded" in rp:
        L.append(f"- `b2` seed 0 with the default thread count of this machine ({d['default_threads']}): best {rp['b2_default_threads_best']:.4f}, "
                 f"recorded B2 {rec['b2_val_loss']:.4f}: {'reproduced' if rp['b2_matches_recorded'] else 'NOT reproduced'}. "
                 + (f"With {d['fl_threads']} threads the same code and seed give {rp['b2_fl_threads_best']:.4f}: the thread count alone "
                    "moves the value compared." if "b2_fl_threads_best" in rp else ""))
    L += ["", "## Every arm and seed", "",
          f"Best = lowest validation loss from epoch {warm} on (the epoch B2 restores); tail = the last {TAIL} epochs.", ""]
    rows = []
    for a in ARMS:
        for s in seeds:
            x = sm["stats"][a].get(s) or sm["stats"][a].get(str(s))
            if x:
                rows.append({"arm": a, "seed": s, "last": f"{x['last']:.4f}", "best (epoch)": f"{x['best']:.4f} ({x['best_epoch']})",
                             "tail mean": f"{x['tail_mean']:.4f}", "tail sd": f"{x['tail_sd']:.4f}",
                             "tail min-max": f"{x['tail_min']:.4f}-{x['tail_max']:.4f}"})
    L += [_table(rows), ""]
    if sm.get("same_rule"):
        names = {"tail_mean": f"mean of the last {TAIL} epochs", "best": "best epoch", "last": "last epoch"}
        L += ["## The same rule on both sides (mean over the seeds)", "",
              _table([{"rule": names[k], "fl": f"{v['fl']:.4f}", "fl_adam": f"{v['fl_adam']:.4f}", "b2": f"{v['b2']:.4f}",
                       "fl vs b2": _pct(v["fl_vs_b2"]), "fl vs fl_adam (Adam reset)": _pct(v["fl_vs_fl_adam"]),
                       "fl_adam vs b2": _pct(v["fl_adam_vs_b2"])} for k, v in sm["same_rule"].items()]), "",
              "Adam reset per seed (tail mean of `fl` against `fl_adam`): "
              + ", ".join(f"seed {s} {_pct(v)}" for s, v in sm["adam_reset_per_seed"].items()) + ".", ""]
        t = sm["same_rule"]
        same = [t[k]["fl_vs_b2"] for k in ("tail_mean", "best", "last")]
        below = all(abs(v) < GATE for v in same)
        L += ["## Reading", "",
              f"- Under one rule on both sides, over the seeds, the difference is {_pct(same[0])} (tail mean), {_pct(same[1])} (best epoch) "
              f"and {_pct(same[2])} (last epoch): {'all below' if below else 'not all below'} the gate of {GATE * 100:.0f} %. The check as "
              "recorded compares the last round of one run with the restored best epoch of the other, on one seed.",
              f"- The optimiser reset alone (same per-round seeds, fresh Adam against one Adam) moves the tail mean by "
              f"{_pct(t['tail_mean']['fl_vs_fl_adam'])} over the seeds; with one Adam the arm is {_pct(t['tail_mean']['fl_adam_vs_b2'])} from B2.",
              "- The tail sd and the largest step between two epochs above give the movement of a curve from one epoch to the next; a single "
              "pair of values is compared with a gate of the same order. In the first study the same check gave a difference of the opposite "
              "sign (SPEC_DEVIATIONS 8.5).", ""]
    out.parent.mkdir(parents=True, exist_ok=True)
    save_report(out, "\n".join(L))
    return out
