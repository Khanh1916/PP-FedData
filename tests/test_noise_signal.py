"""noise-signal (SPEC_DEVIATIONS C.15): the ratios, the cells below the noise, the tables without noise and the report."""
import math

import numpy as np

from ppfeddata import noise_signal as ns
from ppfeddata.models.marginal import Attr, noise_scales


def test_ratios():
    assert ns.expected_in_batch(256, 10, 1000) == 2.56
    assert math.isclose(ns.class_ratio(2.56, 256, 10, 1000), 1.0)
    assert ns.class_ratio(1.0, 256, 0, 1000) == math.inf
    assert math.isclose(ns.update_ratio(2.0, 10_000, 200), 1.0)


def test_drowned_and_median():
    share, n = ns.drowned(np.array([1, 2, 10, 0]), 5.0)
    assert n == 13 and math.isclose(share, 3 / 13)
    assert math.isnan(ns.drowned(np.zeros(3), 1.0)[0])
    assert ns.weighted_median(np.array([1.0, 2.0, 3.0]), np.array([1.0, 1.0, 10.0])) == 3.0
    assert math.isnan(ns.weighted_median(np.array([1.0, 2.0]), np.array([0.0, 0.0])))


def test_noise_sd_matches_the_scales():
    sk = noise_scales(1.0, 1e-5, 4, (0.3, 0.1, 0.6), "skellam")
    ga = noise_scales(1.0, 1e-5, 4, (0.3, 0.1, 0.6), "gaussian")
    assert all(math.isclose(ns.noise_sd(sk[s], "skellam") ** 2, sk[s]) for s in sk)
    assert all(ns.noise_sd(ga[s], "gaussian") == ga[s] for s in ga)


def test_class_tables_count_every_record_once_per_table():
    rng = np.random.default_rng(0)
    attrs = [Attr("a", "numeric", 0, 1, 8), Attr("b", "numeric", 1, 1, 8), Attr("c", "flag", 2, 1, 2)]
    n, k = 300, 3
    F = np.stack([rng.integers(0, 8, n), rng.integers(0, 8, n), rng.integers(0, 2, n)], 1)
    y = rng.integers(0, k, n)
    t = ns.class_tables(F, y, attrs, k, bins=4)
    assert len(t["fine"]) == 3 and len(t["edges"]) == 3          # root + A - 1 edges
    for tab in t["fine"] + t["edges"]:
        assert tab.shape[-1] == k
        assert np.allclose(tab.reshape(-1, k).sum(0), np.bincount(y, minlength=k))
    st = ns.release_stats(t["edges"], 1e9, ["x", "y", "z"])
    assert all(v["share_below_noise"] == 1.0 for v in st.values())
    st0 = ns.release_stats(t["edges"], 0.0, ["x", "y", "z"])
    assert all(v["share_below_noise"] == 0.0 for v in st0.values())


def test_report(tmp_path):
    classes = ["A", "B"]
    cls = {c: {"in_batch_median": 1.0, "ratio_median": 2.0, "ratio_min": 1.0, "ratio_max": 3.0, "gateways_without": 0, "gateway_rows": 5,
               "share_ratio_above_1": 1.0} for c in classes}
    rel = {c: {"share_below_noise": 0.1, "median_noise_to_count": 0.2} for c in classes}
    out = {"classes": classes, "train_class_counts": {"A": 10, "B": 5},
           "cvae": {"M1-eps1": {"target_eps": 1.0, "batch": 256, "clip": 1.0, "d": 100, "sigma_min": 1.0, "sigma_max": 2.0, "steps_min": 1,
                                "steps_max": 2, "update_ratio_min": 0.1, "update_ratio_max": 0.2, "classes": cls}},
           "cvae_sigma_by_rounds": {"config": "M1-eps5", "seed": 0, "target_eps": 5.0, "sizes": [10, 20], "local_epochs": 2,
                                    "recorded_sigmas": [1.0, 1.1], "recorded_rounds": 30, "sigma_by_rounds": {1: [0.5, 0.6], 30: [1.0, 1.1]}},
           "marginal": {"MGs-eps1": {"target_eps": 1.0, "mechanism": "skellam", "bins": 16, "split": [0.3, 0.1, 0.6],
                                     "tables": {"fine": 3, "pairs": 3, "edges": 3}, "noise_sd": {"fine": 1.0, "pairs": 2.0, "edges": 3.0},
                                     "release1": rel, "release3": rel}},
           "approximations": ["x"]}
    p = tmp_path / "r.md"
    ns.write_report(p, out)
    text = p.read_text(encoding="utf-8")
    assert "SPEC_DEVIATIONS C.15" in text and "| M1-eps1 | 1 | 256 |" in text and "recorded (30)" in text and "### MGs-eps1" in text
