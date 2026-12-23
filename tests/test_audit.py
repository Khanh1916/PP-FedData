"""SPEC_DEVIATIONS C.29: the exact epsilon of FedDP-Marginal and the acceptance rows D11-D13. Most tests plant an error and ask the check to find it:
a check that only ever passes shows nothing."""
import json
import math
import pickle
import shutil
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import yaml
from scipy.special import ive
from scipy.stats import norm

from ppfeddata import acceptance as ac
from ppfeddata import audit
from ppfeddata import interpret as it
from ppfeddata import interpret_report as ir
from ppfeddata.eval import dp_check as dc
from ppfeddata.models import marginal as mg
from tests.test_models import make_schema, synthetic_data

ROOT = Path(__file__).resolve().parents[1]
DELTA, SPLIT = 1e-5, (0.3, 0.1, 0.6)


# --------------------------------------------------------------------------------------------------
# Exact epsilon
# --------------------------------------------------------------------------------------------------
def test_exact_skellam_epsilon_is_an_upper_bound_of_the_true_one():
    """One table: delta(eps) can be summed over the probabilities directly, without Renyi divergences."""
    k = np.arange(-400, 401)
    for mu, shift in ((4.0, 1), (30.0, 1), (200.0, 5)):
        pmf = ive(np.abs(k), mu)
        moved = ive(np.abs(k - shift), mu)
        eps = dc.epsilon_skellam_exact([(1, mu)], DELTA, shift)
        true_delta = lambda e: float(np.maximum(moved - math.exp(e) * pmf, 0).sum())                      # noqa: E731,B023
        assert true_delta(eps) <= DELTA < true_delta(0.7 * eps)                                            # holds, and is not far above the smallest epsilon


def test_exact_gaussian_epsilon_solves_the_trade_off():
    m = math.sqrt(37 / 20.0 ** 2 + 666 / 90.0 ** 2)
    e = dc.epsilon_gaussian_exact([(37, 20.0), (666, 90.0)], DELTA)
    assert norm.cdf(m / 2 - e / m) - math.exp(e) * norm.cdf(-m / 2 - e / m) == pytest.approx(DELTA, rel=1e-6)
    assert dc.epsilon_gaussian_exact([(37, 20.0)], DELTA, shift=2) == pytest.approx(dc.epsilon_gaussian_exact([(37, 10.0)], DELTA), rel=1e-9)


@pytest.mark.parametrize("mechanism", ["skellam", "gaussian"])
@pytest.mark.parametrize("eps,rows", [(1.0, 1), (5.0, 1), (5.0, 4)])
def test_a_correct_release_is_never_above_its_reported_epsilon(mechanism, eps, rows):
    sc = mg.noise_scales(eps, DELTA, 37, SPLIT, mechanism, rows)
    r = dc.recompute_marginal(mechanism, sc, 37, DELTA, eps, rows, 1 / 5, mg.eps_honest_curve(sc, 37, DELTA, 5, mechanism, rows))
    assert not r["above"] and 0.6 * eps < r["eps_exact"] <= eps * (1 + dc.ABOVE_TOL) and r["honest_checked"] == 5


@pytest.mark.parametrize("mechanism", ["skellam", "gaussian"])
def test_planted_accounting_errors_are_found(mechanism, monkeypatch):
    sc = mg.noise_scales(5.0, DELTA, 37, SPLIT, mechanism)
    half = {s: v / (2 if mechanism == "skellam" else math.sqrt(2)) for s, v in sc.items()}
    assert dc.recompute_marginal(mechanism, half, 37, DELTA, 5.0)["above"]                                 # half of the variance
    assert dc.recompute_marginal(mechanism, sc, 37, DELTA, 5.0, unit_rows=2)["above"]                      # a unit of two rows accounted as one
    curve = mg.eps_honest_curve(sc, 37, DELTA, 5, mechanism)
    assert dc.recompute_marginal(mechanism, sc, 37, DELTA, 5.0, 1, 1 / 5, {**curve, 1: curve[2]})["above"]  # epsilon of two honest clients reported for one
    monkeypatch.setattr(mg, "stage_sizes", lambda A: {"fine": A, "pairs": A, "edges": A})                  # the code under check forgets most pair tables
    assert dc.recompute_marginal(mechanism, mg.noise_scales(5.0, DELTA, 37, SPLIT, mechanism), 37, DELTA, 5.0)["above"]


# --------------------------------------------------------------------------------------------------
# A FedDP-Marginal run on disk
# --------------------------------------------------------------------------------------------------
@pytest.fixture()
def world(tmp_path):
    """Three clients and one run with the files a Flower run leaves; `write(name, spoil)` writes a run whose client vectors went through `spoil`."""
    schema = {**make_schema(), "label_map": {"A": 0, "B": 1, "C": 2}}
    X, y = synthetic_data(3000)
    data, art = tmp_path / "work" / "processed" / "6class", tmp_path / "art"
    data.mkdir(parents=True)
    np.savez(data / "train.npz", X=X, y=y)
    (data / "feature_schema.json").write_text(json.dumps(schema), encoding="utf-8")
    parts = np.array_split(np.random.default_rng(1).permutation(len(y)), 3)
    (tmp_path / "part.json").write_text(json.dumps({"parts": [p.tolist() for p in parts], "alpha": 0.5}), encoding="utf-8")
    attrs, split = mg.attributes(schema), [0.3, 0.1, 0.6]
    F = mg.discretise_fine(X, attrs, 5.0)

    def write(name, spoil=lambda v, i, stage: v, eps=5.0):
        d = art / name
        d.mkdir(parents=True)
        sc, rng, maps, edges, out = mg.noise_scales(eps, DELTA, len(attrs), split, "skellam"), np.random.default_rng(7), None, None, {}
        for st in mg.STAGES:
            tabs = [mg.client_tables(st, F[p], y[p], attrs, 3, maps, edges) for p in parts]
            shapes = [t.shape for t in tabs[0]]
            vec = [np.concatenate([t.ravel() for t in tb]) for tb in tabs]
            vec = [spoil(v + mg.client_noise(v.shape, sc[st], 1 / 3, rng, "skellam"), i, st) for i, v in enumerate(vec)]
            for i, v in enumerate(vec):
                np.save(d / f"client{i}_{st}.npy", v)
            cuts = np.cumsum([int(np.prod(s)) for s in shapes])[:-1]
            out[st] = [t.reshape(s) for t, s in zip(np.split(sum(vec), cuts), shapes)]
            if st == "fine":
                maps = mg.coarse_maps(out[st], attrs, 8)
            elif st == "pairs":
                edges = mg.max_spanning_tree(mg.mi_matrix(out[st], len(attrs)))
        m = mg.assemble(attrs, 3, 5.0, out["fine"], maps, edges, out["edges"], sc, eps, DELTA, 1 / 3, "skellam", 8, split, 3, 0)
        with open(d / "mg_model.pkl", "wb") as fh:
            pickle.dump(m, fh)
        (d / "spec.json").write_text(json.dumps({"data_dir": str(data), "partition_path": str(tmp_path / "part.json"), "num_clients": 3, "seed": 0, "eps": eps, "bins": 8, "split": split}), encoding="utf-8")
        return d
    cfg = {"label_mode": "6class", "seeds": [0], "compute": {"artifacts_dir": str(art)}, "paths": {"work_dir": str(tmp_path / "work")}, "fl": {"min_client_size": 10}}
    return SimpleNamespace(cfg=cfg, write=write, tmp=tmp_path, F=F, y=y, parts=parts, attrs=attrs)


def test_own_counts_equal_the_counts_of_the_generator(world):
    n_fine, p = [a.n_fine for a in world.attrs], world.parts[0]
    maps = [np.minimum(np.arange(n), 5) for n in n_fine]
    edges = [(0, 1), (1, 2), (1, 3)]
    for st in mg.STAGES:
        want = np.concatenate([t.ravel() for t in mg.client_tables(st, world.F[p], world.y[p], world.attrs, 3, maps, edges)])
        assert np.array_equal(audit.count_tables(st, world.F[p], world.y[p], n_fine, 3, maps, edges), want)


def _item(world):
    return ac.check_noise(audit.check_noise(world.cfg, n_jobs=1))


def test_noise_of_a_sound_run_passes_and_no_run_is_not_a_pass(world):
    assert _item(world).status == "FAIL"                                                                  # nothing on this machine to measure
    world.write("MGs-eps5_0")
    r = _item(world)
    assert r.status == "PASS" and "1 runs" in r.evidence and "MGd, MGl, MGb" in r.evidence


@pytest.mark.parametrize("planted", ["a client without noise", "half of the noise", "gaussian noise", "counts sent twice", "a shifted mean"])
def test_planted_noise_errors_are_found(world, planted):
    rng = np.random.default_rng(3)
    n_fine = [a.n_fine for a in world.attrs]

    def spoil(v, i, st):
        if i != 1 or st != "fine":
            return v
        true = audit.count_tables("fine", world.F[world.parts[1]], world.y[world.parts[1]], n_fine, 3)
        noise = v - true
        return {"a client without noise": true, "half of the noise": true + np.rint(noise / math.sqrt(2)), "gaussian noise": true + rng.normal(0, noise.std(), len(v)),
                "counts sent twice": v + true, "a shifted mean": v + round(noise.std())}[planted]
    world.write("MGs-eps5_0")
    world.write("MGs-eps5_1", spoil)
    r = _item(world)
    assert r.status == "FAIL" and "MGs-eps5_1" in r.evidence and "MGs-eps5_0" not in r.evidence


def test_f5_reads_recorded_noise_and_calibrates_the_simulated_variants(world):
    world.write("MGs-eps5_0")
    sc = mg.noise_scales(5.0, DELTA, len(world.attrs), SPLIT, "gaussian")
    one = mg.eps_at(sc, len(world.attrs), DELTA, "gaussian", 1 / 3)["eps"]
    df = pd.DataFrame([{"method": "MG", "prefix": "MGs-eps5", "seed": 0, "dp_mechanism": "skellam", "dp_mode": "distributed", "dp_eps_one_honest": np.nan},
                       {"method": "MG", "prefix": "MGd-eps5", "seed": 0, "dp_mechanism": "gaussian", "dp_mode": "distributed", "dp_eps_one_honest": one},
                       {"method": "MG", "prefix": "MGd-eps9", "seed": 0, "dp_mechanism": "unknown", "dp_mode": "distributed", "dp_eps_one_honest": np.nan}])
    df = df.assign(dp_eps_max=5.0, dp_target_eps=5.0, dp_delta=DELTA, num_clients=3, mg_split=str(list(SPLIT)), fl_run=None)
    ctx = SimpleNamespace(cfg={**world.cfg, "thresholds": {"eps_recompute_rtol": 0.1}}, df=df)
    rows, missing = it._marginal_epsilon(ctx)
    assert [(r["run"], r["source"], r["above"]) for r in rows] == [("MGs-eps5_0", "recorded", False), ("MGd-eps5_0", "calibrated", False)] and missing == ["MGd-eps9_0"]
    f = it.flag_epsilon(ctx)
    assert not f["triggered"] and f["evidence"]["marginal"]["n_runs"] == 2 and "exact against reported" in "\n".join(ir._f5_marginal("F5", f["evidence"]["marginal"]))
    p = Path(world.cfg["compute"]["artifacts_dir"]) / "MGs-eps5_0" / "mg_model.pkl"
    m = pickle.loads(p.read_bytes())
    m.info["scales"] = {s: v / 2 for s, v in m.info["scales"].items()}                                     # the run used half of the variance its epsilon needs
    p.write_bytes(pickle.dumps(m))
    assert [r["above"] for r in it._marginal_epsilon(ctx)[0]] == [True, False]
    assert it.flag_epsilon(ctx)["triggered"]
    assert [r["above"] for r in it._marginal_epsilon(SimpleNamespace(cfg=ctx.cfg, df=df.assign(dp_eps_max=3.0)))[0]] == [True, True]      # a ledger that reports less than was spent


# --------------------------------------------------------------------------------------------------
# Choices, gates, splits, origin of a number
# --------------------------------------------------------------------------------------------------
def test_recorded_choices_follow_from_their_scores_and_a_changed_one_is_found(tmp_path):
    rows = audit.replay_choices(ROOT / "configs")
    assert len(rows) >= 26 and ac.check_choices(rows, []).status == "PASS"
    assert ac.check_choices([], []).status == "FAIL" and ac.check_choices(rows, ["MGs-eps1_0"]).status == "FAIL"
    for f in (ROOT / "configs").glob("best_*.yaml"):
        shutil.copy(f, tmp_path / f.name)

    def planted(name, change):
        d = yaml.safe_load((ROOT / "configs" / name).read_text(encoding="utf-8"))
        change(d)
        (tmp_path / name).write_text(yaml.safe_dump(d), encoding="utf-8")
        bad = [r["search"] for r in audit.replay_choices(tmp_path) if not r["same"]]
        shutil.copy(ROOT / "configs" / name, tmp_path / name)
        return bad
    assert planted("best_marginal.yaml", lambda d: d["searches"]["eps1"]["best"].update(bins=32)) == ["bins and split, eps1"]
    assert planted("best_marginal_refine.yaml", lambda d: d["searches"]["eps5"].update(chosen=None)) == ["post-processing, eps5"]
    assert planted("best_marginal_bn.yaml", lambda d: d["searches"]["eps1"].update(chosen_options={"fine": 128})) == ["network options, eps1"]
    assert planted("best_group_dp.yaml", lambda d: d["searches"]["eps5"]["stream"].update(chosen_m=9)) == ["rows per stream, eps5"]
    assert planted("best_marginal_nodp.yaml", lambda d: d["nodp"].update(chosen_bins=99)) == ["bins without DP"]
    assert planted("best_cvae_dp.yaml", lambda d: d.update(selected={"trial": -1})) == ["CVAE for DP, candidates in real FL"]


def test_a_run_with_other_settings_than_the_chosen_ones_is_found(world):
    conf = world.tmp / "conf"
    conf.mkdir()
    s = {"searches": {"eps5": {"epsilon": 5.0, "best": {"bins": 8, "split": [0.3, 0.1, 0.6]}, "grid": []}}}
    (conf / "best_marginal.yaml").write_text(yaml.safe_dump(s), encoding="utf-8")
    world.write("MGs-eps5_0")
    assert audit.runs_with_other_settings(world.cfg, conf) == []
    s["searches"]["eps5"]["best"]["bins"] = 16
    (conf / "best_marginal.yaml").write_text(yaml.safe_dump(s), encoding="utf-8")
    assert audit.runs_with_other_settings(world.cfg, conf) == ["MGs-eps5_0"]


def test_gate_checks_name_every_failure_and_an_unexamined_one_fails(tmp_path):
    real = audit.gate_checks(ROOT / "results" / "reports")
    assert not real["missing_reports"] and all(f["row"] for f in real["failed"]) and ac.check_gates(real).status == ("PARTIAL" if real["failed"] else "PASS")
    log = (ROOT / "docs" / "SPEC_DEVIATIONS.md").read_text(encoding="utf-8")
    assert all(f"\n| {row} |" in log for row, _ in audit.GATE_NOTES.values())                              # every row the notes cite exists
    assert set(audit.GATE_NOTES) == {(f["report"], f["check"]) for f in real["failed"]}                    # and no note is left for a check that passes now
    for n in audit.GATE_REPORTS:
        (tmp_path / n).write_text("# r\n\n## Gate Phase 9 checks\n\n- one: OK\n- two: seed 0 OK, seed 1 OK\n\n## Next\n\n- three: FAIL\n", encoding="utf-8")
    g = audit.gate_checks(tmp_path)
    assert g["n_checks"] == 2 * len(audit.GATE_REPORTS) and not g["failed"] and ac.check_gates(g).status == "PASS"
    (tmp_path / "m1_dp.md").write_text("## Gate Phase 9 checks\n\n- one: OK\n- two: seed 0 OK, seed 1 FAIL\n", encoding="utf-8")
    r = ac.check_gates(audit.gate_checks(tmp_path))
    assert r.status == "FAIL" and "m1_dp.md: two" in r.evidence
    (tmp_path / "m1_dp.md").unlink()
    assert ac.check_gates(audit.gate_checks(tmp_path)).status == "FAIL"                                    # a missing report is not a pass


def test_failed_checks_are_listed_under_the_table():
    failed = [{"report": "b3_fl.md", "check": "x", "row": "8.6", "note": "why"}]
    md = ac.render([ac.Item("D11", "c", "PARTIAL", "e")], {"label_mode": "6class", "seeds": [0]}, failed)
    assert "`b3_fl.md`, x: why (SPEC_DEVIATIONS 8.6)." in md and "Failed checks" not in ac.render([], {"label_mode": "6class", "seeds": [0]})


def test_a_stream_in_two_splits_is_read_from_the_rows():
    ids = {s: np.array([s]) for s in ("train", "val", "test")}
    man = {"streams_in_multiple_splits": {}}
    assert ac.check_group_split(man, ids, True, [], {"train": np.array(["a", "b"]), "val": np.array(["c"]), "test": np.array(["d"])}).status == "PASS"
    r = ac.check_group_split(man, ids, True, [], {"train": np.array(["a", "b"]), "val": np.array(["c"]), "test": np.array(["b"])})
    assert r.status == "FAIL" and "more than one split: 1" in r.evidence                                   # although the manifest records none


def test_trace_finds_the_place_and_the_command_of_a_number(tmp_path):
    res = tmp_path / "results"
    (tmp_path / "configs").mkdir()
    res.mkdir()
    (res / "README.md").write_text("| file | command | content |\n|---|---|---|\n| `a.json` | `cmd-a` | x |\n", encoding="utf-8")
    (res / "a.json").write_text(json.dumps({"rows": [{"label": "MGs-eps5", "f1": 0.42476, "ok": True}, {"label": "B3", "f1": 0.4244}]}), encoding="utf-8")
    pd.DataFrame({"config": ["MGs-eps5-TSTR-rf"], "macro_f1_mean": [0.0763]}).to_csv(res / "summary.csv", index=False)
    (tmp_path / "configs" / "best_x.yaml").write_text("best: {f1: 0.425}\n", encoding="utf-8")
    h = audit.trace("0.425", root=tmp_path)
    assert [(x["file"], x["where"], x["command"]) for x in h] == [("results/a.json", "rows[MGs-eps5].f1", "cmd-a"), ("configs/best_x.yaml", "best.f1", "the search named in configs/README.md")]
    assert [x["file"] for x in audit.trace("7.6%", root=tmp_path)] == ["results/summary.csv"]
    assert len(audit.trace("0.425", ["mgs-EPS5"], root=tmp_path)) == 1 and audit.trace("0.425", ["B3"], root=tmp_path) == [] and audit.trace("0.9", root=tmp_path) == []
