"""The interactive page (`explorer`, docs/index.html): the committed page is the template with the committed JSON, both languages say the same things, the
numbers are those of the committed results, and nothing but aggregates is published. No run artifacts needed."""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ppfeddata import explorer as ex

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
D = json.loads((RES / ex.JSON_NAME).read_text(encoding="utf-8"))
PAGE = ex.PAGE.read_text(encoding="utf-8")
TEXT = json.loads(re.search(r'<script type="application/json" id="strings">(.*?)</script>', ex.TEMPLATE.read_text(encoding="utf-8"), re.S).group(1))
K = len(D["classes"])


def _macro_f1(m):
    m = np.asarray(m, dtype=float)
    tp = np.diag(m)
    return float(np.mean(2 * tp / np.maximum(m.sum(0) + m.sum(1), 1)))


# --- the page
def test_the_committed_page_is_the_template_with_the_committed_json():
    assert ex.render(D) == PAGE, "run `python -m ppfeddata.cli explorer --render-only`"


def test_render_only_writes_the_page_from_the_json(tmp_path):
    out = ex.run({"compute": {"runs_csv": str(RES / "runs.csv")}}, render_only=True, page=tmp_path / "p.html")
    assert out.read_text(encoding="utf-8") == PAGE


def test_a_closing_tag_in_the_data_cannot_end_the_script_block():
    block = re.search(r'id="data">(.*?)</script>', ex.render({"x": "</script><b>"}), re.S).group(1)
    assert json.loads(block) == {"x": "</script><b>"}


def test_the_page_loads_nothing_from_the_network():
    body = PAGE.split('id="data">')[0] + PAGE.split("</script>", 1)[1]
    assert not re.search(r"<(script|img|iframe|link|source|video)\b[^>]*\b(src|href)=", body)
    assert not re.search(r"\b(fetch|XMLHttpRequest|WebSocket|EventSource|sendBeacon|importScripts)\b|@import|url\(", body)
    assert set(re.findall(r"https?://[^\s\"'<)]+", body)) == {"https://github.com/Khanh1916/PP-FedData"}


# --- the texts
def _fields(s):
    return sorted(set(re.findall(r"\{(\w+)\}", s)))


def test_both_languages_have_the_same_texts_and_fields():
    en, vi = TEXT["en"], TEXT["vi"]
    assert set(en) == set(vi)
    for k, v in en.items():
        if isinstance(v, dict):
            assert set(v) == set(vi[k]), k
        elif isinstance(v, list):
            assert [_fields(s) for s in v] == [_fields(s) for s in vi[k]], k
        else:
            assert _fields(v) == _fields(vi[k]), k


def test_every_text_the_page_asks_for_exists_and_every_attribute_has_a_name():
    code = ex.TEMPLATE.read_text(encoding="utf-8")
    used = set(re.findall(r'data-t="(\w+)"', code)) | set(re.findall(r'\bL\("(\w+)"[,)]', code)) | {f"s{i}_{p}" for i in range(8) for p in "hp"} | {f"al{i}" for i in range(len(D["gateways"]))}
    assert used <= set(TEXT["en"]), used - set(TEXT["en"])
    assert set(D["bins"]) == set(TEXT["en"]["attr"])
    assert {re.sub(r"_is_na$", "", a) for a in D["flow"]["attrs"]} <= set(TEXT["en"]["attr"])


# --- the numbers
def test_the_scores_are_those_of_the_scorecard():
    rows = {r["label"]: r for r in json.loads((RES / "scorecard.json").read_text(encoding="utf-8"))["rows"]}
    assert set(D["scores"]["mg"]) == set(D["eps"]) and set(D["scores"]["cvae"]) == {"1", "5", "10", "none"}
    for g, by in D["scores"].items():
        for e, s in by.items():
            r = rows[s["config"]]
            assert s["f1"] == pytest.approx(r["tstr_f1"], abs=6e-5) and s["sd"] == pytest.approx(r["tstr_f1_std"], abs=6e-5), (g, e)
            assert s["c2st"] == pytest.approx(r["c2st"], abs=6e-5) and s["rounds"] == r["rounds"], (g, e)


def test_the_framework_is_shown_with_its_configuration_at_each_epsilon():
    from ppfeddata.tune_marginal import framework_name
    for e in ex.EPS[:-1]:
        assert D["scores"]["mg"][ex.eps_key(e)]["config"] == framework_name(e)


def test_the_confusion_matrices_hold_every_test_packet_once_per_seed_and_give_the_scores():
    n = D["n_test"] * len(D["seeds"])
    for m, f1, sd in [(D["conf"]["real"], D["b0"], 0.0)] + [(D["conf"][g][e], s["f1"], s["sd"]) for g, by in D["scores"].items() for e, s in by.items()]:
        assert np.asarray(m).shape == (K, K) and np.sum(m) == n
        # One matrix over the seeds against the mean of the seeds: they differ when the seeds do. `build` compares seed by seed, to 1e-6.
        assert _macro_f1(m) == pytest.approx(f1, abs=2 * sd + 1e-3)


def test_the_shares_of_every_histogram_add_up():
    for h in [D["dist"]["real"]] + [d for g in ("mg", "cvae") for d in D["dist"][g].values()]:
        assert set(h) == set(D["bins"])
        for a, by_class in h.items():
            b = D["bins"][a]
            n = (len(b["values"]) if b["kind"] == "values" else len(b["edges"]) - 1 + b["zero"]) + 2
            assert len(by_class) == K
            for s in by_class:
                assert len(s) == n and min(s) >= 0 and abs(sum(s) - ex.SHARE) <= n / 2 + 1, a


def test_the_gateway_tables_hold_the_training_split():
    assert D["alpha"] in D["gateways"]
    totals = {tuple(np.sum(t, axis=0)) for t in D["gateways"].values()}
    assert len(totals) == 1 and sum(totals.pop()) == D["n_train"]


def test_the_animated_counts_are_the_packets_of_the_gateways_and_the_noise_has_the_stated_spread():
    f = D["flow"]
    true = np.asarray(f["true"])                                     # gateway, class, value
    assert np.array_equal(true.sum(2), np.asarray(D["gateways"][D["alpha"]]))
    assert set(f["eps"]) == set(D["eps"])
    sds = []
    for k in D["eps"]:
        noise = np.asarray(f["eps"][k]["noise"])
        assert noise.shape == true.shape
        if k == "none":
            assert not noise.any() and f["eps"][k]["sd"] == 0
            continue
        sds.append(f["eps"][k]["sd"])
        assert noise.sum(0).std() == pytest.approx(f["eps"][k]["sd"], rel=0.35)        # 66 cells
        assert len(f["eps"][k]["tree"]) == len(f["attrs"]) - 1
    assert sds == sorted(sds, reverse=True)


def test_only_aggregates_are_published():
    """No list is as long as a data table and no key names a row, a path or a capture."""
    longest, keys = 0, set()

    def walk(o):
        nonlocal longest
        if isinstance(o, dict):
            keys.update(o)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            longest = max(longest, len(o))
            for v in o:
                walk(v)
        elif isinstance(o, str):
            assert "\\" not in o and ":/" not in o, o
    walk(D)
    assert longest < 60 and (RES / ex.JSON_NAME).stat().st_size < 200_000
    assert not keys & {"X", "rows", "row", "group", "stream", "capture", "path", "ip", "topic"}


# --- bins and shares
def test_bins_of_a_column_with_few_values_are_its_values():
    s = pd.Series([1, 1, 0, None, 3])
    b = ex.make_bins(s)
    assert b == {"kind": "values", "values": [0.0, 1.0, 3.0]}
    assert ex.shares(s, b) == [2000, 4000, 2000, 0, 2000]
    assert ex.shares(pd.Series([7, 7, 1, None]), b) == [0, 2500, 0, 5000, 2500]            # 7 is not a real value: `other`


def test_bins_of_a_numeric_column_are_open_at_both_ends():
    s = pd.Series(np.concatenate([[0.0] * 100, np.geomspace(1e-6, 100, 900)]))
    b = ex.make_bins(s)
    assert b["kind"] == "log" and b["zero"] and len(b["edges"]) == ex.N_BINS + 1
    v = ex.shares(s, b)
    assert len(v) == 1 + ex.N_BINS + 2 and v[0] == 1000 and v[-2:] == [0, 0] and abs(sum(v) - ex.SHARE) <= 5
    far = ex.shares(pd.Series([1e-12, 1e9, None, 0.0]), b)
    assert far[0] == far[1] == far[ex.N_BINS] == far[-1] == 2500


def test_shares_of_nothing_are_refused():
    with pytest.raises(ValueError):
        ex.shares(pd.Series([], dtype=float), {"kind": "values", "values": [0]})


def test_the_command_is_registered():
    from ppfeddata.cli import build_parser
    assert build_parser().parse_args(["explorer", "--render-only"]).render_only
