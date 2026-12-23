"""Selection experiment `mg-select` (SPEC_DEVIATIONS C.2-C.10): the pieces that decide every number, tested without raw data: the noise
split over the gateways, the accounting checks, the one-standard-error rule, the coordinate search with its range check and refinement,
the rule of H7, the maximin split, the delta method, the federated scoring and its noise calibration, and the counts of the plan."""
import math
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from ppfeddata import mg_select as ms
from ppfeddata.models import marginal as mg

DELTA = 1e-5


# ---- small helpers -------------------------------------------------------------------------------
def test_powers_of_two():
    assert [ms.pow2ceil(x) for x in (0.3, 1, 2, 3, 64, 65)] == [2, 2, 2, 4, 64, 128]
    assert ms.pow2_range(4, 64) == [4, 8, 16, 32, 64] and ms.pow2_range(2, 3) == [2]


def test_configuration_normal_form():
    g = ms.Gen("PO", 64, 16, (1, 1, 1), "order2", fuse=True, root="mi")
    assert g.norm().split == pytest.approx(ms.EQUAL) and not g.norm().fuse and g.norm().root == "first"
    assert g.key == ms.Gen("PO", 64, 16, ms.EQUAL, "order2").key
    r = ms.Gen("P0", 512, 32, (0.2, 0.2, 0.6), rule=True)
    assert r.key == ms.Gen("P0", 8, 4, ms.EQUAL, rule=True).key and r.label().startswith("P0-eps1-rule")
    assert ms.Gen(fuse=True, nodp=True).norm().fuse is False
    assert ms.Gen(struct="class_maps", fuse=False, root="first").options() == 1 and ms.Gen(fuse=True, root="mi").options() == 2


# ---- noise split over the gateways (C.3 (e)) -----------------------------------------------------
@pytest.mark.parametrize("K", [1, 5, 10, 20])
def test_secure_sum_does_not_depend_on_the_number_of_gateways(K):
    rng = np.random.default_rng(K)
    n, k = 6000, 4
    F = rng.integers(0, 50, (n, 3))
    y = rng.integers(0, k, n)
    attrs = [mg.Attr(f"a{j}", "numeric", j, 1, 50) for j in range(3)]
    parts = np.array_split(rng.permutation(n), K)
    pooled = mg.client_tables("fine", F, y, attrs, k)
    clients = [mg.client_tables("fine", F[p], y[p], attrs, k) for p in parts]
    exact = mg._noisy_sum(clients, 0.0, 1.0 / K, rng, ms.MECH)
    assert all(np.array_equal(a, b) for a, b in zip(exact, pooled))           # the exact sum is the pooled table for any partition
    mu = 40.0
    big = [[np.zeros((200, 200))] for _ in range(K)]
    noise = mg._noisy_sum(big, mu, 1.0 / K, np.random.default_rng(100 + K), ms.MECH)[0]
    assert np.all(noise == np.rint(noise))                                     # integers (exact under SecAgg)
    assert noise.var() == pytest.approx(mu, rel=0.05) and abs(noise.mean()) < 0.2


# ---- accounting checks (C.4 (g), C.3 (b), (d)) ---------------------------------------------------
@pytest.mark.parametrize("eps", [0.25, 1.0, 10.0])
def test_rdp_order_grid_matches_every_integer_order(eps):
    for split in (ms.EQUAL, (0.3, 0.1, 0.6)):
        r = ms.rdp_order_check(mg.noise_scales(eps, DELTA, 37, split, ms.MECH), DELTA)
        assert r["difference"] >= -1e-12 and r["difference"] <= 1e-3 * eps
        assert r["eps_grid"] == pytest.approx(eps, rel=1e-4)


def test_delta_curve_runs_from_1e5_to_one_over_n_squared():
    rows = ms.delta_curve(mg.noise_scales(1.0, DELTA, 37, ms.EQUAL, ms.MECH), 88500)
    ds = [r["delta"] for r in rows]
    assert ds[0] == 1e-5 and ds[-1] == pytest.approx(1 / 88500 ** 2) and ds == sorted(ds, reverse=True)
    eps = [r["eps"] for r in rows]
    assert eps[0] == pytest.approx(1.0, rel=1e-4) and all(b > a for a, b in zip(eps, eps[1:]))


def test_trecon_table():
    rows = ms.trecon_table(5)
    assert [r["T_recon"] for r in rows if r["t_honest"] == 5] == [1, 2, 3, 4, 5]
    assert [r["T_recon"] for r in rows if r["t_honest"] == 2] == [4, 5]
    assert all(r["max_colluding"] == r["T_recon"] - 1 and r["max_dropouts"] == 5 - r["T_recon"] for r in rows)


def test_constants_moved_by_a_factor_of_100():
    assert set(ms.SAMPLER_CONSTANTS) <= set(ms.CONSTANTS) and all(hasattr(mg, c) for c in ms.CONSTANTS)
    assert ms._moved("FINE_PSEUDO", 1e-3) == pytest.approx([0.1, 1e-5])
    assert ms._moved("IPF_ITERS", 50) == [5000, 5]


def test_sampler_constants_leave_the_releases_unchanged():
    from tests.test_models import make_schema, synthetic_data

    s = {**make_schema(), "label_map": {"A": 0, "B": 1, "C": 2}}
    X, y = synthetic_data(900)
    parts = [np.arange(0, 300), np.arange(300, 600), np.arange(600, 900)]
    ref = mg.fit(X, y, parts, s, eps=1.0, delta=DELTA, mechanism=ms.MECH, seed=3)
    for name in ms.SAMPLER_CONSTANTS:
        old = getattr(mg, name)
        for v in ms._moved(name, old):
            setattr(mg, name, v)
            try:
                m = mg.fit(X, y, parts, s, eps=1.0, delta=DELTA, mechanism=ms.MECH, seed=3)
            finally:
                setattr(mg, name, old)
            assert m.edges == ref.edges and m.info["eps"] == ref.info["eps"]
            assert all(np.array_equal(a, b) for a, b in zip(m.fine + [m.root_table] + m.edge_tables, ref.fine + [ref.root_table] + ref.edge_tables))


# ---- scores and the one-standard-error rule (C.2 (d)) --------------------------------------------
def _score(mean, se=0.0, cells=100, alpha=1.0, struct="tree", **kw):
    return ms.Score(ms.Gen(alpha=alpha, struct=struct, **kw), mean, se, 0.0, [], cells, 0.0)


def test_one_standard_error_rule_and_its_tie_order():
    a, b, c = _score(0.50, 0.02, 100), _score(0.49, 0.01, 50), _score(0.47, 0.01, 10)
    assert ms.choose([a, b, c]) is b                                           # c is outside one SE of the best
    d, e = _score(0.50, 0.02, 50, alpha=10.0), _score(0.49, 0.02, 50, alpha=1.0)
    assert ms.choose([d, e]) is d                                              # same cells: larger pseudo-count
    f, g = _score(0.49, 0.02, 50, struct="order2"), _score(0.48, 0.02, 50)
    assert ms.choose([_score(0.50, 0.02, 99), f, g]) is g                      # then fewer options
    h, i = _score(0.495, 0.02, 50), _score(0.50, 0.02, 50)
    assert ms.choose([h, i]) is i                                              # then the larger mean


def test_r1_needs_the_interval_and_the_seed_std():
    rng = np.random.default_rng(0)
    fa, fb = 0.6 + 0.01 * rng.standard_normal(18), 0.5 + 0.01 * rng.standard_normal(18)
    ba = fa[:, None] + 0.005 * rng.standard_normal((18, 500))
    bb = fb[:, None] + 0.005 * rng.standard_normal((18, 500))
    assert ms.r1(fa, fb, ba, bb)["effect"] == "better" and ms.r1(fb, fa, bb, ba)["effect"] == "worse"
    assert ms.r1(fa, fa + 1e-4, ba, ba + 1e-4)["effect"] == "none"             # interval excludes 0 but |delta| < seed std


def test_stratified_bootstrap_keeps_class_sizes():
    y = np.repeat([0, 1, 2], [50, 30, 20])
    bt = ms.Boot(y, 3, 64, "t")
    for c, nc in enumerate((50, 30, 20)):
        assert np.all(bt.Wt[y == c].sum(0) == nc)
    assert np.array_equal(bt.Wt, ms.Boot(y, 3, 64, "t").Wt)                    # rebuilt at will from its label
    pred = y.copy()
    assert np.allclose(bt.conf(pred).sum((1, 2)), 100) and np.allclose(bt.f1(pred[None]), 1.0)


def test_central_score_combines_seeds_and_bootstrap():
    rng = np.random.default_rng(1)
    S, n, k = 6, 300, 3
    Y = np.tile(rng.integers(0, k, n), (S, 1))
    P = np.where(rng.random((S, n)) < 0.8, Y, rng.integers(0, k, (S, n)))
    bt = ms.Boot(Y[0], k, 200, "c")
    FB = bt.f1(P)
    s = ms.central_score(ms.Gen(), Y, P, 10.0, FB, k)
    f = ms.point_f1(Y, P, k)
    assert s.mean == pytest.approx(f.mean()) and s.sd == pytest.approx(f.std(ddof=1))
    assert s.se == pytest.approx(math.sqrt(f.var(ddof=1) / S + FB.mean(0).std(ddof=1) ** 2))


# ---- delta method and federated scoring (C.5 (e)) ------------------------------------------------
def test_f1_gradient_matches_finite_differences():
    rng = np.random.default_rng(2)
    C = rng.integers(10, 100, (5, 5)).astype(float)
    g = ms.f1_gradient(C)
    h = 1e-4
    num = np.zeros_like(C)
    for i in range(5):
        for j in range(5):
            Cp, Cm = C.copy(), C.copy()
            Cp[i, j] += h
            Cm[i, j] -= h
            num[i, j] = (ms.macro_f1(Cp) - ms.macro_f1(Cm)) / (2 * h)
    assert np.allclose(g, num, atol=1e-7)


def _fed_inputs(S=6, n=3000, k=3, acc=0.8, seed=4):
    rng = np.random.default_rng(seed)
    Y = np.tile(np.repeat(np.arange(k), n // k), (S, 1))
    P = np.where(rng.random((S, n)) < acc, Y, rng.integers(0, k, (S, n)))
    return Y, P


def test_federated_score_without_noise_is_the_pooled_score():
    Y, P = _fed_inputs()
    s = ms.fed_score(ms.Gen(), Y, P, 0.0, 3, 5, 1e-12, 50)
    assert s.per_seed == pytest.approx(list(ms.point_f1(Y, P, 3)))
    assert s.extra["mu_sel"] == 1e-12 and s.arm == "fed"


def test_federated_score_noise_grows_with_mu():
    Y, P = _fed_inputs()
    lo = ms.fed_score(ms.Gen(), Y, P, 0.0, 3, 5, 10.0, 50)
    hi = ms.fed_score(ms.Gen(), Y, P, 0.0, 3, 5, 1e5, 50)
    assert hi.extra["noise_sd_mean"] > lo.extra["noise_sd_mean"] > 0


class _FedRunner:
    def __init__(self):
        self.Yv, self.P = _fed_inputs()
        self.k, self.K, self.seeds, self.releases_fed = 3, 5, tuple(range(6)), []

    def Y(self, view, split):
        return self.Yv

    def run(self, g, rf, what):
        return {"val": self.P}

    def settle_B(self, view, split, preds):
        return 100


def test_noise_calibration_ends_on_a_noise_that_holds_and_counts_every_release():
    r = _FedRunner()
    out = ms.calibrate_mu(r, ms.RF(), ms.Gen())
    steps = out["steps"]
    assert len(r.releases_fed) == len(steps) and [m for _, m in r.releases_fed] == [st["mu"] for st in steps]
    chosen = [st for st in steps if st["mu"] == out["mu_sel"]]
    assert chosen and chosen[-1]["holds"]
    assert ms.eps_val(r.releases_fed, DELTA) == pytest.approx(mg.skellam_eps(r.releases_fed, DELTA))


def test_noise_calibration_never_selects_zero_noise(monkeypatch):
    r = _FedRunner()
    r.P = np.zeros_like(r.P)                                                   # a constant classifier: the standard error shrinks with mu
    out = ms.calibrate_mu(r, ms.RF(), ms.Gen())
    held = [st["mu"] for st in out["steps"] if st["holds"]]
    assert out["mu_sel"] > 0 and len(r.releases_fed) == len(out["steps"])
    if not out["calibrated"]:
        assert out["mu_sel"] == (max(held) if held else out["steps"][0]["mu"])
    real = ms.fed_score

    def zero_se(*a, **kw):
        s = real(*a, **kw)
        return replace(s, se=0.0)

    monkeypatch.setattr(ms, "fed_score", zero_se)                             # standard error exactly 0: no positive noise can hold
    r = _FedRunner()
    out = ms.calibrate_mu(r, ms.RF(), ms.Gen())
    assert not out["calibrated"] and len(out["steps"]) == 1 and out["mu_sel"] == out["steps"][0]["mu"] > 0


def test_noise_calibration_brackets_when_the_estimate_jumps_across(monkeypatch):
    first = ms.calibrate_mu(_FedRunner(), ms.RF(), ms.Gen())["steps"][0]["mu"]   # the Popoviciu start
    S, g2 = len(_FedRunner().seeds), 1e-6
    mu_star = first / 1000.0
    c = math.sqrt(g2 * mu_star ** 3 / S)                                       # SE = c / mu, so mu_next = S SE^2 / g2 = mu_star^3 / mu^2
    real = ms.fed_score

    def falling_se(gen, Y, P, a, k, K, mu, B):
        s = real(gen, Y, P, a, k, K, mu, B)
        return replace(s, se=c / mu, extra={**s.extra, "grad2_released": g2})

    monkeypatch.setattr(ms, "fed_score", falling_se)                          # the estimate alone would jump further at every release
    r = _FedRunner()
    out = ms.calibrate_mu(r, ms.RF(), ms.Gen())
    assert out["calibrated"] and len(out["steps"]) <= ms.GUARD and len(r.releases_fed) == len(out["steps"])
    assert out["mu_sel"] <= mu_star * (1 + 1e-9) < 2 * out["mu_sel"]           # the largest noise that holds, within a factor 2
    assert any(st["mu"] == out["mu_sel"] and st["holds"] for st in out["steps"])


def test_training_epsilon_composes_over_distinct_fits():
    sc = mg.noise_scales(1.0, DELTA, 37, ms.EQUAL, ms.MECH)
    one = ms.eps_train_search([{"scales": [sc]}], DELTA)
    assert one == pytest.approx(1.0, rel=1e-4)
    two = ms.eps_train_search([{"scales": [sc, sc]}, {"scales": [sc]}], DELTA)
    per_seed = ms.eps_train_search([{"scales": [sc, sc]}, {"scales": [sc]}], DELTA, per_seed=True)
    assert two > per_seed > one
    assert ms.eps_train_search([{"scales": [None]}], DELTA) is None


# ---- bounds, the maximin split and the rule of H7 (C.4 (a), (b)) ---------------------------------
def test_maximin_split_equalises_the_signal_to_noise_ratios():
    n_hat = [9000.0, 120.0, 4000.0, 800.0]
    for bf, bc in ((64, 16), (2048, 64)):
        w = ms.maximin_split(bf, bc, n_hat)
        assert sum(w) == pytest.approx(1.0)
        mu = mg.noise_scales(1.0, DELTA, 37, w, ms.MECH)
        N, nmin = sum(n_hat), min(n_hat)
        snr = [nmin / bf / math.sqrt(mu["fine"]), N / bc ** 2 / math.sqrt(mu["pairs"]), nmin / bc ** 2 / math.sqrt(mu["edges"])]
        assert max(snr) / min(snr) == pytest.approx(1.0, rel=1e-6)


def test_bounds_follow_the_noise():
    n_hat = [9000.0, 120.0]
    b1, b10 = ms.bounds(1.0, DELTA, ms.EQUAL, n_hat), ms.bounds(10.0, DELTA, ms.EQUAL, n_hat)
    s = ms.sigmas(1.0, DELTA, ms.EQUAL)
    assert b1["b_fine"] == ms.pow2ceil(9000 / s["fine"]) and b1["b_coarse"] == ms.pow2ceil(math.sqrt(9000 / s["edges"]))
    assert b10["b_fine"] >= b1["b_fine"] and b10["b_coarse"] >= b1["b_coarse"]


@pytest.mark.parametrize("eps", [0.5, 1.0, 5.0])
def test_rule_scales_compose_to_the_target(eps):
    n_hat = np.array([9000.0, 120.0, 4000.0, 800.0])
    mu1 = mg.noise_scales(eps, DELTA, 37, ms.EQUAL, ms.MECH)["fine"]
    rs = ms.rule_scales(n_hat, mu1, eps, DELTA, 37)
    assert rs["eps"] == pytest.approx(eps, rel=1e-5) and rs["eps"] <= eps
    sizes = mg.stage_sizes(37)
    sc = rs["scales"]
    assert mg.skellam_eps([(sizes[s], sc[s]) for s in mg.STAGES], DELTA) == pytest.approx(rs["eps"])
    w = rs["split"]
    assert sum(w) == pytest.approx(1.0)
    assert w[1] / w[2] == pytest.approx((sizes["pairs"] / sizes["edges"]) * (120.0 / n_hat.sum()) ** 2, rel=1e-9)
    assert rs["b_coarse_bound"] == ms.pow2ceil(math.sqrt(9000.0 / math.sqrt(sc["edges"])))


def test_rule_scales_refuses_a_first_release_that_spends_everything():
    with pytest.raises(ValueError):
        ms.rule_scales(np.array([100.0, 100.0]), 1.0, 1.0, DELTA, 37)


def test_simplex_neighbours():
    nb = ms.simplex_neighbours(ms.EQUAL, 1 / 6)
    assert len(nb) == 6 and all(sum(v) == pytest.approx(1.0) and min(v) > 0 for v in nb)
    assert len(ms.simplex_neighbours((0.1, 0.1, 0.8), 0.1)) == 2


def test_subsampling_keeps_a_quarter_per_class_inside_the_partition():
    rng = np.random.default_rng(5)
    y = rng.integers(0, 3, 4000)
    tr = np.arange(4000)
    parts = np.array_split(rng.permutation(tr), 5)
    view = {"0_train": tr, **{f"0_part{j}": np.sort(p) for j, p in enumerate(parts)}}
    full = ms._train_rows(view, 0, 0, y, 5)
    sub = ms._train_rows(view, 0, 1, y, 5)
    assert all(np.array_equal(a, b) for a, b in zip(full, [view[f"0_part{j}"] for j in range(5)]))
    kept = np.concatenate(sub)
    for c in range(3):
        assert (y[kept] == c).sum() == (y == c).sum() // 4
    assert all(np.isin(s, p).all() for s, p in zip(sub, full))


# ---- coordinate search: range check, refinement, guard (C.4, C.7) --------------------------------
N_HAT = [5000.0] * 11


def _start(eps=1.0):
    b = ms.bounds(eps, DELTA, ms.EQUAL, N_HAT)
    return ms.Gen("PO", b["b_fine"], b["b_coarse"], ms.EQUAL, eps=eps).norm(), b


def _search(runner, start):
    runner.n_hat = N_HAT
    return ms.Search(runner, ms.RF(), start, N_HAT).run()


def test_search_stays_on_an_optimal_start():
    start, _ = _start()
    out = _search(ms._MockRunner(start, DELTA), start)
    assert out["chosen"].key == start.key and out["cycles"] == 1 and not out["guard_hits"]
    assert out["n_configs"] == ms.search_path_count(1.0, DELTA, N_HAT, start)


def test_search_extends_past_the_bound_and_refines_between_powers_of_two():
    start, b = _start()
    ref = replace(start, b_coarse=b["b_coarse"] * 4, b_fine=96, struct="order2", alpha=10 ** 0.5)
    assert b["b_coarse"] * 4 <= 96 < b["b_fine"]
    out = _search(ms._MockRunner(ref, DELTA), start)
    ch = out["chosen"]
    assert ch.b_coarse == b["b_coarse"] * 4 and ch.b_fine == 96 and ch.struct == "order2" and ch.alpha == pytest.approx(10 ** 0.5)
    assert out["cycles"] == 2 and not out["cycle_cap_reached"] and not out["guard_hits"]


class _FlatRunner:
    """Every configuration has the same mean and a large standard error: the rule must pick the fewest cells, and the pseudo-count grid
    must grow until the guard."""

    def __init__(self, delta):
        self.delta = delta

    def score(self, g, rf, arm="central", mu=None):
        g = g.norm()
        cells = 37 * g.b_fine + 703 * g.b_coarse ** 2
        return ms.Score(g, 0.5, 0.1, 0.0, [], float(cells), 0.0, arm)


def test_flat_scores_pick_the_smallest_release_and_report_the_guard():
    start, _ = _start()
    out = _search(_FlatRunner(DELTA), start)
    ch = out["chosen"]
    assert ch.b_coarse == 2 and ch.b_fine == 2 and ch.struct == "tree" and not ch.fuse and ch.root == "first"
    assert any(h.startswith("alpha extension") for h in out["guard_hits"])


def test_search_cap_counts_every_extension_and_halving():
    start, b = _start()
    nc, nf = len(ms.pow2_range(2, b["b_coarse"])) + 1, len(ms.pow2_range(2, b["b_fine"])) + 1
    G = ms.GUARD
    per = (nc + 3 * G) + (nf + 3 * G) + (5 + 6 * G) + len(ms.STRUCTS) + 2 + 2 + (4 + 4 * G) + (3 + 4 * G)
    assert ms.search_cap(1.0, DELTA, N_HAT, start) == ms.CYCLES * per


def test_plan_counts_follow_the_search_counts():
    from ppfeddata.utils import load_config

    cfg = load_config()
    out = ms.plan(cfg, timing={"seconds_per_config": 10.0})
    rfm, rfc = out["rf_search"]["path"], out["rf_search"]["cap"]
    assert out["seeds"] == 18 and rfm == ms.rf_path_count() and rfc == ms.rf_cap()
    assert out["rf_search"]["path_on_grid"] <= rfm
    assert out["rf_stage"]["min"] == 3 * rfm and out["test_per_point_max"] == 12
    for r in out["per_eps"]:
        assert r["per_eps_min"] == 2 * (r["search_path"] + 5 + 2 * out["rf_search"]["path_on_grid"])
        assert r["per_eps_max"] == 2 * (4 * r["search_cap"] + 8 + 3 * rfc)
        assert r["hours_min"] == pytest.approx(r["per_eps_min"] * 10 / 3600)
    b = [r["bounds"]["b_fine"] for r in out["per_eps"]]
    assert b == sorted(b)
    assert "measured: 10.0 s" in ms.plan_text(out)


# ---- the forest search, power, resamples per comparison (C.5 (a), C.2 (e), (f)) ------------------
def test_forest_search_shortest_path_and_caps():
    out = ms.tune_rf(ms._MockOOB(18), ms.Gen(), ms.RF())
    ch = out["chosen"]
    assert (ch.n_trees, ch.max_features, ch.min_leaf) == (128, 8, 1) and not out["caps"]
    assert out["n_configs"] == ms.rf_path_count()
    mfs = [l["values"] for l in out["log"] if l["param"] == "max_features"][0]
    assert mfs == [1, 2, 4, 8, 16, 32, 64, 66]                                 # powers of 2 up to d = 66 columns of M, and d


class _GrowingOOB(ms._MockOOB):
    """The score keeps rising with the trees and the leaves: every cap is reached and reported."""

    def oob_fn(self, g, rf, trees):
        return {int(t): np.full(len(self.seeds), math.log2(t) + math.log2(rf.min_leaf)) for t in trees}


def test_forest_search_reports_every_cap():
    out = ms.tune_rf(_GrowingOOB(18), ms.Gen(), ms.RF())
    assert all(any(c.startswith(n) for c in out["caps"]) for n in ("n_trees at its limit", "min_leaf range check"))
    assert out["chosen"].n_trees == 2 ** ms.TREE_DOUBLINGS
    assert out["n_configs"] <= ms.rf_cap()


def test_power_matches_the_numbers_of_c2():
    d = 1 / math.sqrt(2)
    assert [round(ms.paired_power(d, S), 3) for S in (18, 17, 10, 3)] == [0.807, 0.781, 0.514, 0.117]
    assert ms.seeds_for_power(d, 0.8) == 18 and ms.seeds_for_power(d, 0.9) == 24


def test_r1_full_adds_levels_and_power():
    rng = np.random.default_rng(6)
    fa, fb = 0.6 + 0.01 * rng.standard_normal(18), 0.5 + 0.01 * rng.standard_normal(18)
    ba = fa[:, None] + 0.005 * rng.standard_normal((18, 400))
    bb = fb[:, None] + 0.005 * rng.standard_normal((18, 400))
    r = ms.r1_full(fa, fb, ba, bb)
    assert r["effect"] == "better" and r["levels"] == {"0.01": "better", "0.1": "better"} and r["power_measured"] > 0.99


class _CmpRunner:
    """Predictions of two configurations on fixed rows, for `compare` without training."""

    def __init__(self):
        rng = np.random.default_rng(7)
        self.k, self.seeds = 3, tuple(range(6))
        self.y = np.repeat([0, 1, 2], 200)
        self.P = {lab: np.where(rng.random((6, 600)) < acc, self.y, rng.integers(0, 3, (6, 600))) for lab, acc in (("a", 0.9), ("b", 0.6))}
        self.calls = []

    def run(self, g, rf, what, draw="int", const=None):
        return {what[0]: self.P["a" if g.alpha == 1.0 else "b"]}

    def settle_B(self, view, split, preds):
        return 250

    def Y(self, view, split):
        return np.tile(self.y, (6, 1))

    def FB(self, view, split, B, preds):
        self.calls.append(B)
        return ms.Boot(self.y, 3, B, ("t", split)).f1(preds)


def test_compare_doubles_the_resamples_until_the_interval_is_stable():
    r = _CmpRunner()
    res = ms.compare(r, ms.Gen(alpha=1.0), ms.Gen(alpha=10.0), ms.RF(), ms.RF())
    assert res["B_stable"] and res["B"] >= 500 and res["B"] in r.calls and res["effect"] == "better"
    assert sorted(set(r.calls))[:2] == [250, 500]


def test_each_arm_keeps_its_forest():
    sel = {"enc": "P0", "rf_arm": {"central": {"n_trees": 8, "max_features": 2, "min_leaf": 1},
                                   "fed": {"n_trees": 16, "max_features": 2, "min_leaf": 1}}}
    rfs = ms.arm_rfs(sel, ms.RF())
    assert rfs["P0-central"].n_trees == 8 and rfs["P0-fed"].n_trees == 16 and rfs["P0-rule"] == ms.RF()
    assert rfs["P0-central-pickbest"] == rfs["P0-central"] and rfs["P0-fed-pickbest"] == rfs["P0-fed"]


# ---- synthetic rows per class on validation, the rule's rows, memory (C.8) -----------------------
def test_rule_rows_match_the_real_training_rows_per_class():
    assert ms.rule_rows([60000, 20000, 3000, 3000, 1500, 1000], 6) == 14750      # 88,500 training rows of the quota, 6 classes
    assert ms.rule_rows([10.0, -5.0, 3.0], 3) == 4 and ms.rule_rows([-1.0, -2.0], 2) == 1


def test_rows_belong_to_the_configuration():
    g = ms.Gen()
    assert g.key != replace(g, n_syn=g.n_syn * 2).key and g.label().endswith(f"-n{g.n_syn}")
    r = ms.Gen(rule=True, n_syn=123).norm()
    assert r.n_syn == 0 and r.label().endswith("-nrule")


def test_choose_prefers_fewer_rows_within_one_standard_error():
    a, b = ms.Gen(n_syn=8000), ms.Gen(n_syn=16000)
    sa = ms.Score(a, 0.500, 0.01, 0.0, [], 100.0, 0.0)
    sb = ms.Score(b, 0.505, 0.01, 0.0, [], 100.0, 0.0)
    assert ms.choose([sa, sb]).gen.n_syn == 8000
    sb.mean = 0.6
    assert ms.choose([sa, sb]).gen.n_syn == 16000


def test_rows_coordinate_extends_and_refines_from_a_value_that_is_not_a_power_of_two():
    start, _ = _start()
    start = replace(start, n_syn=14750).norm()
    ref = replace(start, n_syn=3 * 14750)
    out = _search(ms._MockRunner(ref, DELTA), start)
    assert out["chosen"].n_syn == 3 * 14750 and not out["guard_hits"]
    vals = [l["values"] for l in out["log"] if l["param"] == "n_syn"][0]
    assert {7375, 14750, 29500, 59000} <= set(vals) and 44250 in vals                # anchored grid, extension, then the midpoint


def test_rows_doubling_returns_to_values_already_run():
    start, _ = _start()
    start = replace(start, n_syn=14750).norm()
    out = _search(ms._MockRunner(replace(start, n_syn=3688), DELTA), start)
    runs = [set(l["values"]) for l in out["log"] if l["param"] == "n_syn"]
    assert out["chosen"].n_syn == 3688 and len(runs) > 1 and {3688, 7375} <= runs[0]
    assert not any(v in r for r in runs for v in (7376, 14752))                  # 3,688 doubles back to 7,375, not to 7,376


class _SmallMemory(ms._MockRunner):
    def max_rows(self, rf):
        return 20000


def test_rows_coordinate_reports_the_memory_limit():
    start, _ = _start()
    start = replace(start, n_syn=14750).norm()
    out = _search(_SmallMemory(replace(start, n_syn=10 ** 6), DELTA), start)
    assert out["chosen"].n_syn <= 20000
    assert any(h.startswith("n_syn at its upper limit 20000 (memory budget)") for h in out["guard_hits"])


class _Mem:
    k, rf_jobs, workers, _base_bytes, n_eval_rows, memory_budget = 6, 4, 4, 300 * 2 ** 20, 30000, 8 * 2 ** 30
    _bytes, chunk_trees, var_bytes = ms.Runner._bytes, ms.Runner.chunk_trees, ms.Runner.var_bytes


def test_memory_bound_of_a_seed_task():
    tb = lambda rows, rf, nt=None: ms.Runner.task_bytes(_Mem(), rows, rf, nt)        # noqa: E731
    rf = ms.RF(n_trees=32, min_leaf=1)
    assert tb(2000, rf) > tb(1000, rf) > _Mem._base_bytes
    assert tb(1000, rf, 64) > tb(1000, rf) > tb(1000, ms.RF(n_trees=32, min_leaf=8))
    # the out-of-bag run that ran out of memory (2^17 rows per class, 32 trees, 3 processes) needs more than the 9.5 GB that were free
    assert 3 * tb(2 ** 17, rf) > 9.5 * 2 ** 30


def test_largest_rows_that_fit():
    class R:
        def fits_budget(self, rows, rf, nt=None):
            return rows <= 12345

    assert ms.Runner.max_rows(R(), ms.RF()) == 12345


def test_limits_follow_the_recorded_budget_not_the_free_memory():
    class R(_Mem):
        memory_budget = 0
        fits_budget = ms.Runner.fits_budget

    r = R()
    rf = ms.RF(n_trees=32, min_leaf=1)
    r.memory_budget = ms.Runner.var_bytes(r, 5000, rf)                           # a budget recorded once
    first = ms.Runner.max_rows(r, rf)
    assert ms.Runner.fits_budget(r, first, rf) and not ms.Runner.fits_budget(r, first + 1, rf)
    assert ms.Runner.max_rows(r, rf) == first                                  # the same limit on every call and resume
    assert ms.Runner.task_bytes(r, 5000, rf) == _Mem._base_bytes + r.memory_budget


class _SettlingOOB(ms._MockOOB):
    """Nested forests: the out-of-bag score rises with the trees and settles (0.7 - 0.5 / T), seed spread 0.01 (SE 0.01 / sqrt(18) x ...)."""

    def oob_fn(self, g, rf, trees):
        spread = np.linspace(-1.0, 1.0, len(self.seeds)) * 0.02
        return {int(t): 0.7 - 0.5 / int(t) + spread for t in trees}


def test_trees_stop_when_the_top_gains_no_more_than_one_standard_error():
    out = ms.tune_rf(_SettlingOOB(18), ms.Gen(), ms.RF())
    se = float(np.std(np.linspace(-1.0, 1.0, 18) * 0.02, ddof=1) / math.sqrt(18))
    top = max(v for l in out["log"] if l["param"] == "n_trees" for v in l["values"])
    assert 0.5 / top <= se < 0.5 / (top // 2)                                  # the first doubling whose gain is within one SE
    assert not any(c.startswith("n_trees") for c in out["caps"])


class _MemoryOOB(_GrowingOOB):
    """A runner that would allow at most 64 trees at once: since C.9 the forest search does not ask it."""

    def fits_budget(self, rows, rf, n_trees=None):
        return (n_trees or rf.n_trees) <= 64

    def rows_of(self, g):
        return g.n_syn


def test_trees_are_not_limited_by_memory():
    out = ms.tune_rf(_MemoryOOB(18), ms.Gen(), ms.RF())
    assert out["chosen"].n_trees == 2 ** ms.TREE_DOUBLINGS and not any("memory" in c for c in out["caps"])
    assert any(c.startswith(f"n_trees at its limit {2 ** ms.TREE_DOUBLINGS} at cycle") for c in out["caps"])


def _toy(n=900, k=6, seed=0):
    rng = np.random.default_rng(seed)
    y = np.repeat(np.arange(k), n // k)
    X = rng.normal(size=(len(y), 12)) + y[:, None] * rng.normal(scale=0.4, size=12)
    return X, y, rng.normal(size=(300, 12)) + rng.integers(0, k, 300)[:, None] * 0.3


def test_chunked_forest_equals_the_forest_fitted_at_once():
    import warnings

    from sklearn.ensemble import RandomForestClassifier

    from ppfeddata.eval.compare import per_class_f1

    X, y, V = _toy()
    params = {"max_features": 4, "min_samples_leaf": 2}
    full = RandomForestClassifier(n_estimators=40, random_state=3, n_jobs=1, **params).fit(X, y)
    ref = RandomForestClassifier(n_estimators=1, random_state=3, n_jobs=1, warm_start=True, oob_score=True, **params)
    ref_oob = {}
    for t in (1, 2, 8, 40):
        ref.set_params(n_estimators=t)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            ref.fit(X, y)
        conf = np.bincount(y * 6 + ref.oob_decision_function_.argmax(1), minlength=36).reshape(6, 6)
        ref_oob[t] = float(per_class_f1(conf).mean())
    for chunk, jobs in ((40, 1), (7, 1), (16, 2), (1, 2)):
        a = ms.chunked_forest(X, y, params, 3, 40, chunk, jobs, evals={"v": V})
        assert np.array_equal(a["pred"]["v"], full.predict(V))
        b = ms.chunked_forest(X, y, params, 3, 40, chunk, jobs, oob_trees=[1, 2, 8, 40])
        assert b["oob_class0"] == ref_oob                              # scikit-learn's own out-of-bag score, bit for bit


def test_out_of_bag_score_leaves_out_rows_without_a_vote():
    from ppfeddata.eval.compare import per_class_f1

    X, y, _ = _toy()
    r = ms.chunked_forest(X, y, {"max_features": 4, "min_samples_leaf": 1}, 5, 64, 16, 1, oob_trees=[1, 64])
    assert r["unvoted"][1] > 0.3 * len(y) and r["unvoted"][64] == 0
    assert r["oob"][64] == r["oob_class0"][64] and r["oob"][1] != r["oob_class0"][1]
    # one tree: the score over the rows the tree left out of its bootstrap sample, computed by hand
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.ensemble._forest import _generate_unsampled_indices

    f = RandomForestClassifier(n_estimators=1, random_state=5, max_features=4, min_samples_leaf=1).fit(X, y)
    e = f.estimators_[0]
    idx = _generate_unsampled_indices(e.random_state, len(y), f._n_samples_bootstrap, f._sample_weight)
    pred = e.predict(X[idx].astype(np.float32))
    assert len(idx) == len(y) - r["unvoted"][1]
    assert r["oob"][1] == float(per_class_f1(np.bincount(y[idx] * 6 + pred.astype(int), minlength=36).reshape(6, 6)).mean())


def test_chunk_of_trees_follows_the_recorded_budget():
    r, rf = _Mem(), ms.RF(n_trees=1024, min_leaf=2)
    share = (r.memory_budget + r._base_bytes) // r.workers - r._base_bytes
    c = ms.Runner.chunk_trees(r, 14750, rf)
    assert c < 1024 and c & (c - 1) == 0                                       # a power of 2 below the forest
    assert ms.Runner._bytes(r, 14750, rf, c) <= share < ms.Runner._bytes(r, 14750, rf, 2 * c)
    assert ms.Runner.chunk_trees(r, 100, rf) == 1024                           # the whole forest when it fits
    assert ms.Runner.var_bytes(r, 14750, rf) == ms.Runner._bytes(r, 14750, rf, c)
    r.memory_budget = ms.Runner._bytes(r, 14750, rf, 3)                        # not even one tree per process: one task in the budget
    assert ms.Runner.chunk_trees(r, 14750, rf) == 2
    r.memory_budget = 0
    assert ms.Runner.chunk_trees(r, 14750, rf) == 1


def test_cache_names_carry_the_forest_version():
    import inspect

    assert "f{FOREST_VERSION}" in inspect.getsource(ms.Runner._path) and "f{FOREST_VERSION}" in inspect.getsource(ms.Runner._meta_path)
    assert "FOREST_VERSION]" in inspect.getsource(ms._oob)


def test_current_configuration_with_the_rule_rows():
    from ppfeddata.utils import load_config

    refs = ms.current_refs(load_config())
    assert sorted(refs) == [1.0, 5.0, 10.0]
    for e, pair in refs.items():
        a, b = pair["current"], pair["current-rulerows"]
        assert a.n_syn == 5000 and b.n_syn == 0 and replace(b, n_syn=a.n_syn) == a and b.label().endswith("-nrule")


def test_runner_attributes_do_not_shadow_its_methods():
    import ast
    import inspect
    import textwrap

    init = ast.parse(textwrap.dedent(inspect.getsource(ms.Runner.__init__)))
    names = {t.attr for n in ast.walk(init) for t in getattr(n, "targets", [getattr(n, "target", None)])
             if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == "self"}
    assert names and not {n for n in names if callable(getattr(ms.Runner, n, None))}


class _Free:
    """The memory free now, as psutil reports it; ending the idle seed processes gives back `idle` bytes."""

    def __init__(self, free, idle=0):
        self.available, self.idle, self.ended = int(free), int(idle), 0

    def end(self):
        self.ended += 1
        self.available, self.idle = self.available + self.idle, 0


def _jobs(monkeypatch, free):
    import psutil

    monkeypatch.setattr(psutil, "virtual_memory", lambda: free)
    monkeypatch.setattr(ms, "_end_idle_workers", free.end)

    class R(_Mem):
        task_bytes, jobs_for = ms.Runner.task_bytes, ms.Runner.jobs_for

    r = R()
    rf = ms.RF(n_trees=256, min_leaf=2)
    return r, rf, ms.Runner.task_bytes(r, 5000, rf), ms.Runner.var_bytes(r, 5000, rf)


def test_seed_processes_follow_the_free_memory(monkeypatch):
    jobs = lambda r, rf: ms.Runner.jobs_for(r, 5000, rf)                       # noqa: E731
    free = _Free(0)
    r, rf, task, var = _jobs(monkeypatch, free)
    free.available = 5 * task
    assert jobs(r, rf) == 4 and free.ended == 0                                # all workers fit: the idle ones are kept
    free.available, free.idle = task // 2, 2 * task
    assert jobs(r, rf) == 2 and free.ended == 1                                # idle processes ended before counting
    free.available = var + 1
    assert var + 1 < task and jobs(r, rf) == 1                                 # one task in this process, which holds the data
    free.available = var - 1
    assert jobs(r, rf) == 0


def test_a_task_that_fits_the_budget_waits_for_free_memory(monkeypatch):
    free = _Free(0)
    r, rf, task, var = _jobs(monkeypatch, free)
    slept = []

    def sleep(s):
        slept.append(s)
        if len(slept) == 3:
            free.available = task                                              # another program gave its memory back
    monkeypatch.setattr(ms.time, "sleep", sleep)
    assert ms.Runner.jobs_wait(r, 5000, rf, None, "x") == 1 and slept == [ms.MEMORY_POLL_S] * 3
    free.available, slept[:] = 0, [None] * 3                                   # never given back: gives up after the wait
    assert ms.Runner.jobs_wait(r, 5000, rf, None, "x") == 0
    assert len(slept) - 3 == ms.MEMORY_WAIT_S // ms.MEMORY_POLL_S


def test_rf_stage_keeps_its_caps_and_the_report_shows_them(tmp_path, monkeypatch):
    cfg = {"paths": {"work_dir": str(tmp_path)}}
    monkeypatch.setattr(ms, "current_gens", lambda c: {1.0: ms.Gen(), 5.0: ms.Gen(alpha=0.1)})
    ms.state_path(cfg).parent.mkdir(parents=True)
    ms.save_state(cfg, {"rf": {"settings": {"1": ms.asdict(ms.RF())}, "log": {"1": []}}})   # finished before the caps were kept
    st = ms.run_rf(cfg, _MemoryOOB(18))
    rfst = ms.load_state(cfg)["rf"]
    assert sorted(rfst["caps"]) == sorted(rfst["settings"]) == ["1", "5"] and rfst["n_configs"]["5"] >= 1
    top = 2 ** ms.TREE_DOUBLINGS
    assert any(c.startswith(f"n_trees at its limit {top} at cycle") for c in rfst["caps"]["1"]) and st["rf"] == rfst
    md = ms.report_md({"seeds": list(range(18)), "points": {}, "comparisons": {}, "accounting": {}, "hypotheses": {}, "trecon": [],
                       "rf": rfst})
    assert "stage `rf`" in md and f"n_trees 1-{top}" in md and f"n_trees at its limit {top}" in md


def test_plan_hours_follow_the_forest_of_each_epsilon():
    from ppfeddata.utils import load_config

    rfs = {"1": ms.asdict(ms.RF(n_trees=256)), "5": ms.asdict(ms.RF(n_trees=512)), "10": ms.asdict(ms.RF(n_trees=1024))}
    out = ms.plan(load_config(), timing={"seconds_per_config": 50.0, "seconds_by_rf_eps": {"1": 40.0, "5": 80.0, "10": None},
                                         "rf_settings": rfs})
    per = {r["eps"]: r for r in out["per_eps"]}
    assert per[1.0]["rf_eps"] == "1" and per[1.0]["hours_min"] == pytest.approx(per[1.0]["per_eps_min"] * 40 / 3600)
    assert per[4.0]["rf_eps"] == "5" and per[4.0]["seconds_per_config"] == 80.0               # log scale: 4 is nearer to 5 than to 1
    assert per[0.25]["rf_eps"] == "1" and per[64.0]["rf_eps"] == "10" and "hours_min" not in per[64.0]
    txt = ms.plan_text(out)
    assert "forest > budget" in txt and "1: 40.0 s, 5: 80.0 s, 10: does not fit" in txt
    assert ms.rf_eps_of({"rf": {"settings": rfs}}, math.sqrt(5.0)) == "5"                    # a tie goes to the larger epsilon
    assert ms.rf_from_state({}, 1.0) == ms.RF() and ms.rf_eps_of({}, 1.0) is None




# ---- scope cut to epsilon 1 (C.10) ---------------------------------------------------------------
def test_points_run_without_the_grid():
    sel = {"PO@1": {"rf_retune": {}}, "P0@1": {"rf_retune": {}}, "PO@2": {"rf_retune": {}}}
    st = {"select": sel, "stops": {"1": {}, "2": {}}}
    assert ms.points_run(st) == [1.0]                                          # epsilon 2 lacks the phase-0 encoding
    assert ms.points_run({**st, "grid": [0.5, 1.0, 2.0]}) == [0.5, 1.0, 2.0]   # the grid of `select` wins when it exists
    assert ms.points_run({"select": {"PO@1": {}, "P0@1": {}}, "stops": {"1": {}}}) == []   # no forest retune yet


def test_test_stage_refuses_without_a_point(tmp_path):
    cfg = {"paths": {"work_dir": str(tmp_path)}}
    ms.state_path(cfg).parent.mkdir(parents=True)
    ms.save_state(cfg, {"select": {}})
    with pytest.raises(RuntimeError, match="no point"):
        ms.run_test(cfg, None)


def _state_file(tmp_path, st):
    cfg = {"paths": {"work_dir": str(tmp_path)}}
    ms.state_path(cfg).parent.mkdir(parents=True, exist_ok=True)
    ms.save_state(cfg, st)
    return cfg, ms.state_path(cfg)


def test_the_state_keeps_every_setting_in_full(tmp_path):
    g = ms.Gen("PO", 64, 16, (0.3335366816, 0.2664633184, 0.4), alpha=10 ** -2.5, eps=math.sqrt(5.0)).norm()
    n_hat = [np.float64(1000 / 3), 59999.123456789012]
    cfg, p = _state_file(tmp_path, {"select": {"PO@2.23607": {"chosen": ms.asdict(g), "n_hat": n_hat, "se": float("nan"), "n": np.int64(3),
                                                              "cap": np.bool_(True), "mu": ({"mu_sel": 1 / 3},)}}})
    s = ms.load_state(cfg)["select"]["PO@2.23607"]
    assert ms._gen_of(s["chosen"]) == g and ms._gen_of(s["chosen"]).key == g.key   # the version tested is the version chosen (C.12 (c))
    assert s["n_hat"] == n_hat and s["mu"] == [{"mu_sel": 1 / 3}] and s["se"] is None and s["n"] == 3 and s["cap"] is True
    from ppfeddata.interpret import to_jsonable

    p.write_text(ms.json.dumps(to_jsonable(s), indent=1), encoding="utf-8")       # a point saved with 8 decimals, as epsilon 1 was
    before = p.read_bytes()
    assert ms._gen_of(ms.load_state(cfg)["chosen"]).key != g.key                  # rounded, it is another configuration
    ms.save_state(cfg, ms.load_state(cfg))
    assert p.read_bytes() == before                                               # and it is written back as it was read


def test_select_keeps_the_record_of_a_point_already_judged(tmp_path, monkeypatch):
    def point(enc):
        g = ms.asdict(ms.Gen(enc))
        return {"enc": enc, "eps": 1.0, "rf_retune": {}, "central": {"chosen": g}, "fed": {"chosen": g}, "rule": ms.asdict(ms.Gen(enc, rule=True))}

    arms = [f"{e}-{a}" for e in ("PO", "P0") for a in ms.ARMS]
    st = {"select": {"PO@1": point("PO"), "P0@1": point("P0")}, "stops": {"1": {n: {"upper_stop": False, "lower_stop": False} for n in arms}}}
    cfg, p = _state_file(tmp_path, st)
    judged, scored, start = [], [], ms.Gen("PO", 2048, 64)
    monkeypatch.setattr(ms, "stops_at", lambda r, rfs, a: judged.append(sorted(a)) or {n: {"upper_stop": True, "lower_stop": True} for n in a})
    monkeypatch.setattr(ms, "rule_start", lambda r, rf, enc, eps: (start, [], {}))
    runner = SimpleNamespace(score=lambda g, rf: scored.append(g))
    before = p.read_bytes()
    ms.run_select(cfg, runner, only=(1.0,))
    assert judged == [] and p.read_bytes() == before                              # nothing trained or rewritten at epsilon 1
    assert scored == [start]                                                      # the resamples settled where the first process did (C.7 (f))
    del st["stops"]["1"]["P0-fed"]
    ms.save_state(cfg, st)
    ms.run_select(cfg, runner, only=(1.0,))
    assert judged == [sorted(arms)] and ms.load_state(cfg)["stops"]["1"]["P0-fed"]["upper_stop"] is True   # a record without every arm is made again


def test_report_states_the_scope_and_the_stop_references():
    c = {"delta": -0.1, "lo": -0.12, "hi": -0.08, "effect": "worse"}
    out = {"seeds": list(range(18)), "grid": None, "points_run": [1.0], "points": {}, "comparisons": {}, "accounting": {}, "trecon": [],
           "hypotheses": {"H1": {"PO-central": {"pairs": [(1.0, 4)], "nondecreasing": None, "note": "one point: not judged (SPEC_DEVIATIONS C.10)"}}},
           "stops": {"1": {"PO-central": {"vs_nodp": c, "vs_perm": c, "upper_stop": False, "lower_stop": False}}}}
    md = ms.report_md(out)
    assert "Points run: 1. The grid of C.3 (a) was not built" in md and "SPEC_DEVIATIONS C.2-C.10" in md and "not judged" in md
    assert "| 1 | PO-central | -0.1000 [-0.1200, -0.0800], worse | -0.1000 [-0.1200, -0.0800], worse | False | False |" in md
    assert "Grid of epsilon" in ms.report_md({**out, "grid": [1.0, 2.0]})
    assert "the scope was cut to epsilon 1 (SPEC_DEVIATIONS C.10), so the other points of the grid, H1, H2, H4 to H6" in md
    two = ms.report_md({**out, "points_run": [1.0, 5.0]})
    assert "Points run: 1, 5." in two and "and epsilon 5 was added later, so the other points of the grid, H4 to H6" in two


def test_stream_bootstrap_draws_whole_streams_inside_their_class():
    y = np.array([0, 0, 0, 1, 1, 2])
    s = np.array(["a", "a", "b", "c", "d", "e"])
    W = ms.StreamBoot(y, s, 3, 50, "t").Wt.astype(int)
    assert (W[0] == W[1]).all()                                                # the rows of one stream weigh the same
    assert (W[0] + W[2] == 2).all() and (W[3] + W[4] == 2).all() and (W[5] == 1).all()   # each class draws as many streams as it has
    assert (W == ms.StreamBoot(y, s, 3, 50, "t").Wt).all() and not (W[0] == W[0][0]).all()   # same resamples every time, not constant
    with pytest.raises(ValueError, match="several classes"):
        ms.StreamBoot(np.array([0, 1]), np.array(["a", "a"]), 2, 5, "t")


def test_report_marks_a_verdict_that_changes_with_the_stream_bootstrap():
    c = {"delta": 0.02, "lo": 0.01, "hi": 0.03, "sigma": 0.005, "effect": "better", "levels": {}, "power_measured": 0.9, "B": 2000,
         "streams": {"lo": -0.01, "hi": 0.05, "effect": "none", "n_streams": 7}}
    out = {"seeds": list(range(18)), "grid": None, "points_run": [1.0], "points": {}, "comparisons": {"A vs B @1": c}, "accounting": {},
           "hypotheses": {}, "trecon": []}
    md = ms.report_md(out)
    assert "| [-0.0100, +0.0500], none † |" in md and "† the verdict changes" in md


def _swept(b_fine, b_coarse, mean, se, n=1000):
    g = {"enc": "PO", "b_fine": b_fine, "b_coarse": b_coarse, "split": [0.3, 0.1, 0.6], "struct": "tree", "fuse": True, "root": "first",
         "alpha": 1.0, "eps": 1.0, "rule": False, "nodp": False, "sub": 0, "view": "study", "n_syn": n}
    return {"label": f"PO-eps1-Bf{b_fine}-Bc{b_coarse}-n{n}", "mean": mean, "se": se, "cells": 1.0, "gen": g}


def test_report_lists_the_search_paths_and_draws_the_bins(tmp_path):
    sc = [_swept(64, 16, 0.30, 0.01, n=500)] + [_swept(b, 4, 0.30 + 0.01 * i, 0.005) for i, b in enumerate((8, 16, 32, 64))] + \
         [_swept(16, b, 0.31 - 0.01 * i, 0.005) for i, b in enumerate((2, 4, 8))]
    arm = {"chosen": "PO-eps1-Bf16-Bc4-n1000", "pick_best": "PO-eps1-Bf64-Bc4-n1000", "cycles": 3, "cycle_cap_reached": True, "n_configs": 8,
           "log": [{"param": "b_fine", "values": [8, 16, 32, 64], "chosen": 16, "best": 64},
                   {"param": "split", "values": [[0.3, 0.1, 0.6]], "chosen": [0.3, 0.1, 0.6], "best": [0.3, 0.1, 0.6]}], "scores": sc}
    pts, cv = ms._sweep(arm, "b_fine")
    assert [p[0] for p in pts] == [8, 16, 32, 64] and cv == 16                 # the sweep with the most values, not the lone start
    assert [p[0] for p in ms._sweep(arm, "b_coarse")[0]] == [2, 4, 8]
    rule = [{"b_fine": 2048, "b_coarse": 64, "split": [0.33, 0.0015, 0.66]}, {"b_fine": 2048, "b_coarse": 32, "split": [0.33, 0.002, 0.66]}]
    out = {"seeds": list(range(18)), "grid": None, "points_run": [1.0], "points": {}, "comparisons": {}, "accounting": {}, "hypotheses": {},
           "trecon": [], "searches": {"PO@1": {"start": "PO-eps1-start", "rule_per_seed": rule, "central": arm}}}
    md = ms.report_md(out)
    assert "| PO@1 | central | b_fine | 8, 16, 32, 64 | 16 | 64 |" in md and "| PO@1 | central | split | (0.300, 0.100, 0.600) |" in md
    assert "8 configurations, 3 cycles (cap reached: read as at least)" in md and "B_fine [2048], B_coarse [32, 64]" in md
    paths = ms._fig_search(out, tmp_path)
    assert [p.name for p in paths] == ["mg_select_bins.png", "mg_select_bins.pdf"] and all(p.stat().st_size > 1000 for p in paths)
    assert ms._fig_search({**out, "searches": {}}, tmp_path / "none") == [] and not (tmp_path / "none").exists()

def test_bootstrap_in_blocks_gives_the_numbers_of_one_draw_kept_or_drawn_again(monkeypatch):
    rng = np.random.default_rng(3)
    y = np.sort(rng.integers(0, 3, 400))
    s = np.array([f"{c}-{i}" for c, i in zip(y, rng.integers(0, 40, 400))])
    preds = np.where(rng.random((4, 400)) < 0.6, y, rng.integers(0, 3, (4, 400)))
    B = ms.B_START + 300                                                        # blocks of B_START and a last, shorter one
    one = np.zeros((400, B), dtype=np.int64)                                    # one draw of all B per class, the earlier code
    g = np.random.default_rng(ms._int_seed("boot", "t", B))
    for c in range(3):
        ix = np.flatnonzero(y == c)
        one[ix] = g.multinomial(len(ix), np.full(len(ix), 1.0 / len(ix)), size=B).T
    kept = ms.Boot(y, 3, B, "t")
    kept_s = ms.StreamBoot(y, s, 3, B, "t")
    monkeypatch.setattr(ms, "BOOT_BYTES", 0)
    redrawn, redrawn_s = ms.Boot(y, 3, B, "t"), ms.StreamBoot(y, s, 3, B, "t")
    assert kept.keep and not redrawn.keep and redrawn.W is None                 # beyond BOOT_BYTES only the generator states are kept
    assert np.array_equal(kept.Wt, one) and np.array_equal(redrawn.Wt, one)
    assert np.array_equal(kept.f1(preds), redrawn.f1(preds)) and np.array_equal(kept_s.f1(preds), redrawn_s.f1(preds))
    W = kept_s.Wt.astype(np.float32)                                            # streams: rows summed per stream, then weighed
    for p in preds[:2]:
        oh = np.zeros((9, 400), dtype=np.float32)
        oh[y * 3 + p, np.arange(400)] = 1
        assert np.array_equal(kept_s.conf(p), (oh @ W).T.reshape(B, 3, 3)) and np.array_equal(redrawn_s.conf(p), kept_s.conf(p))
