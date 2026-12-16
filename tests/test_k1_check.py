"""b3-k1-check (SPEC_DEVIATIONS C.17): curve statistics, same-rule comparisons, reproduction flags and the report, on stored curves
(no training)."""
import math

from ppfeddata.fl import k1_check as k


def test_curve_stats():
    c = [9.0, 8.0, 3.0, 2.0, 2.2, 1.9, 2.1, 2.0]
    s = k.curve_stats(c, warm=3, tail=4)
    assert s["last"] == 2.0 and s["best"] == 1.9 and s["best_epoch"] == 5
    assert math.isclose(s["tail_mean"], (2.2 + 1.9 + 2.1 + 2.0) / 4)
    assert s["tail_min"] == 1.9 and s["tail_max"] == 2.2
    # the epoch before the warm-up ends is not a candidate for the best (B2 restores from the warm-up on)
    assert k.curve_stats([1.0, 5.0, 4.0], warm=1, tail=2)["best"] == 4.0
    assert math.isclose(k.curve_stats([1.0, 2.0, 1.0], warm=0, tail=3)["largest_step"], 1.0)


def _fake(fl_shift: float, seeds=(0, 1)) -> dict:
    base = [3.0] * 10 + [1.0 + 0.01 * (i % 3) for i in range(20)]
    arms = {}
    for s in seeds:
        arms[f"b2/{s}"] = list(base)
        arms[f"fl_adam/{s}"] = [v * 1.01 for v in base]
        arms[f"fl/{s}"] = [v * (1 + fl_shift) for v in base]
    arms["b2_default_threads/0"] = list(base)
    rec = {"fl_val_loss": arms["fl/0"][-1], "b2_val_loss": min(base[10:]), "b2_curve": list(base), "b2_epochs_run": 30,
           "k1_rounds": {30: arms["fl/0"][-1]}}
    return {"label_mode": "6class", "seeds": list(seeds), "epochs": 30, "warmup_epochs": 10, "hp": {}, "fl_threads": 2,
            "default_threads": 10, "recorded": rec, "arms": arms}


def test_summarise_and_reproduction():
    sm = k.summarise(_fake(0.02))
    assert sm["complete"]
    assert sm["reproduction"]["fl_matches_b3_k1"] and sm["reproduction"]["b2_matches_recorded"]
    for rule in ("tail_mean", "best", "last"):
        assert math.isclose(sm["same_rule"][rule]["fl_vs_b2"], 0.02, rel_tol=1e-9)
        assert math.isclose(sm["same_rule"][rule]["fl_adam_vs_b2"], 0.01, rel_tol=1e-9)
    assert all(math.isclose(v, 1.02 / 1.01 - 1) for v in sm["adam_reset_per_seed"].values())
    # incomplete arms: no same-rule table
    d = _fake(0.02)
    del d["arms"]["fl_adam/1"]
    assert not k.summarise(d)["complete"] and "same_rule" not in k.summarise(d)


def test_report_states_the_gate_from_the_numbers(tmp_path):
    p = k.write_report(_fake(0.02), tmp_path / "r.md")
    t = p.read_text(encoding="utf-8")
    assert "all below the gate of 5 %" in t and "reproduced, so the arm is the recorded run" in t
    t = k.write_report(_fake(0.08), tmp_path / "r2.md").read_text(encoding="utf-8")
    assert "not all below the gate of 5 %" in t
