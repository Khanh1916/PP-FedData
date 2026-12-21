"""The interactive page (`explorer`, docs/index.html): the committed page is the template with the committed JSON, both languages say the same things, the
numbers are those of the committed results, and nothing but aggregates is published. No run artifacts needed."""
import json
import re
from pathlib import Path
from xml.etree import ElementTree

import numpy as np
import pandas as pd
import pytest
import yaml

from ppfeddata import explorer as ex
from ppfeddata import explorer_svg as svg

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
    assert not re.search(r"<(script|img|iframe|link|source|video)\b[^>]*\b(src|href)=(?!\"data:)", body)
    assert not re.search(r"\b(fetch|XMLHttpRequest|WebSocket|EventSource|sendBeacon|importScripts)\b|@import|url\(", body)
    assert set(re.findall(r"https?://[^\s\"'<)]+", body)) == {"https://github.com/Khanh1916/PP-FedData", "http://www.w3.org/2000/svg"}      # the second is the name of the SVG format in the icon of the tab, not a request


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


# --- the update after `aggregate`
STUDY = {"label_mode": "6class", "compute": {"runs_csv": str(RES / "runs.csv")}}


def _study_in(tmp_path, monkeypatch, inputs="old"):
    """A copy of the study's result folder in which building the page is replaced by a counter."""
    (tmp_path / "results").mkdir()
    (tmp_path / "results" / ex.JSON_NAME).write_text(json.dumps({**D, "inputs": inputs}), encoding="utf-8")
    built = []
    monkeypatch.setattr(ex, "ROOT", tmp_path)
    monkeypatch.setattr(ex, "newest", lambda cfg: ({}, {}))
    monkeypatch.setattr(ex, "fingerprint", lambda cfg, picked, facts: "new")
    monkeypatch.setattr(ex, "build", lambda cfg: built.append(1) or {**D, "inputs": "new", "n_test": 7})
    return {"label_mode": "6class", "compute": {"runs_csv": str(tmp_path / "results" / "runs.csv")}}, tmp_path / "p.html", built


def test_new_runs_rebuild_the_page_once(tmp_path, monkeypatch):
    cfg, page, built = _study_in(tmp_path, monkeypatch)
    assert ex.refresh(cfg, page=page) == "built" and '"n_test":7' in page.read_text(encoding="utf-8")
    assert ex.refresh(cfg, page=page) == "unchanged" and built == [1]


def test_a_failed_update_keeps_the_old_page_and_does_not_stop_aggregate(tmp_path, monkeypatch):
    cfg, page, _ = _study_in(tmp_path, monkeypatch)
    page.write_text("old page", encoding="utf-8")
    before = (tmp_path / "results" / ex.JSON_NAME).read_bytes()
    monkeypatch.setattr(ex, "build", lambda cfg: (_ for _ in ()).throw(FileNotFoundError("no run folder")))
    assert ex.refresh(cfg, page=page) == "failed"
    assert page.read_text(encoding="utf-8") == "old page" and (tmp_path / "results" / ex.JSON_NAME).read_bytes() == before


def test_only_the_recorded_study_updates_the_page(tmp_path):
    assert ex.is_study(STUDY)
    assert not ex.is_study({**STUDY, "label_mode": "11class"})
    assert not ex.is_study({**STUDY, "compute": {"runs_csv": str(tmp_path / "runs.csv")}})
    assert ex.refresh({**STUDY, "compute": {"runs_csv": str(tmp_path / "runs.csv")}}) == "skipped"


def test_the_fingerprint_follows_the_scores_and_the_run_files(tmp_path, monkeypatch):
    f = tmp_path / "synthetic.npz"
    f.write_bytes(b"run 1")
    monkeypatch.setattr(ex, "sources", lambda cfg, picked: [f])
    cfg, facts = {"seeds": [0], "fl": {"dirichlet_alpha": 0.5}}, {"b0": 0.4, "pooled": {}}
    a = ex.fingerprint(cfg, {"mg": {"5": {"tstr_f1": 0.4}}}, facts)
    assert a == ex.fingerprint(cfg, {"mg": {"5": {"tstr_f1": 0.4}}}, facts) and len(D["inputs"]) == len(a) == 64
    assert a != ex.fingerprint(cfg, {"mg": {"5": {"tstr_f1": 0.5}}}, facts)
    f.write_bytes(b"run 2")
    assert a != ex.fingerprint(cfg, {"mg": {"5": {"tstr_f1": 0.4}}}, facts)


@pytest.mark.parametrize("extra, calls", [([], 1), (["--out-dir", "x"], 0), (["--no-interpret"], 0)])
def test_aggregate_updates_the_page_of_the_real_results_only(monkeypatch, extra, calls):
    from ppfeddata import aggregate, cli

    seen = []
    monkeypatch.setattr(aggregate, "aggregate", lambda c, out_dir=None, with_interpretation=True, n_boot=None: {"interpretation": "i.json" if with_interpretation else None})
    monkeypatch.setattr(ex, "refresh", lambda c: seen.append(c) or "unchanged")
    cli.main(["aggregate", *extra])
    assert len(seen) == calls


@pytest.mark.parametrize("word", ["border-radius", "box-shadow", "drop-shadow", "shadowBlur", "gradient(", "Gradient(", "roundRect", " rx="])
def test_the_look_is_flat(word):
    """Asked by the user: square corners, no shadow, no gradient (SPEC_DEVIATIONS C.19)."""
    assert word not in (Path(ex.__file__).parent / "explorer_page.html").read_text(encoding="utf-8")


def test_the_classes_carry_their_full_names():
    """The page explains each class with the name the dataset gives it."""
    names = yaml.safe_load((ex.ROOT / "configs/label_map.yaml").read_text(encoding="utf-8"))["scenarios"]
    for lang in ("en", "vi"):
        said = dict(TEXT[lang]["cdesc"])
        assert said.pop("NORMAL") and said == {code: name for name, code in names.items()}
        assert set(TEXT[lang]["cdesc"]) == set(D["classes"])


def test_a_click_chooses_the_cell_whose_sum_is_shown():
    page = (Path(ex.__file__).parent / "explorer_page.html").read_text(encoding="utf-8")
    assert 'cv.addEventListener("click"' in page and "S.pick" in page and 'tabindex="0"' in page
    assert "function pairs(" in page and "@keyframes meet" in page                       # the masks are drawn as pairs that cancel
    assert "Click" in TEXT["en"]["eq_pick"] and "Nhấn" in TEXT["vi"]["eq_pick"]


# --- the animated picture of the READMEs
@pytest.mark.parametrize("lang", ["en", "vi"])
def test_the_committed_picture_is_drawn_from_the_committed_json(lang):
    pic = (ROOT / "docs" / svg.NAME[lang]).read_text(encoding="utf-8")
    assert pic == svg.render(D, lang), "run `python -m ppfeddata.cli explorer --render-only`"
    assert f"(docs/{svg.NAME[lang]})" in (ROOT / ("README.md" if lang == "en" else "README.vi.md")).read_text(encoding="utf-8")


def test_the_page_and_the_pictures_are_written_together(tmp_path):
    ex.run({"compute": {"runs_csv": str(RES / "runs.csv")}}, render_only=True, page=tmp_path / "p.html")
    assert {f.name for f in tmp_path.iterdir()} == {"p.html", *svg.NAME.values(), *svg.PIPELINE.values()}


def test_the_masks_of_the_picture_cancel_and_the_noisy_total_is_left():
    v, f, c = svg.cell(D), D["flow"], D["classes"].index(svg.CLASS)
    assert f["values"][svg.CELL] == "3" and "PUBLISH" in svg.TEXT["en"]["example"]          # MQTT control packet type 3 = PUBLISH
    assert v["count"] == [g[c][svg.CELL] for g in f["true"]] and len(v["sent"]) == len(D["gateways"]["0.5"])
    assert v["total"] == sum(v["count"]) + sum(v["noise"])
    assert all(0 <= s < svg.M32 and s != (a + b) % svg.M32 for s, a, b in zip(v["sent"], v["count"], v["noise"]))


def test_a_negative_total_keeps_its_sign():
    data = json.loads(json.dumps(D))
    c = data["classes"].index(svg.CLASS)
    for g in data["flow"]["true"]:
        g[c][svg.CELL] = 0
    for g in data["flow"]["eps"][svg.EPS]["noise"]:
        g[c][svg.CELL] = -300
    assert svg.cell(data)["total"] == -1500 and "−1,500" in svg.render(data, "en") and "−1.500" in svg.render(data, "vi")


@pytest.mark.parametrize("lang", ["en", "vi"])
def test_the_picture_needs_no_script_and_no_network_and_is_flat(lang):
    """GitHub shows a picture of the repository as an image: no script, no file from elsewhere. The look is that of the page."""
    s = svg.render(D, lang)
    root = ElementTree.fromstring(s)
    assert not re.search(r"<(script|image|use|foreignObject|a)\b|href=|@import|url\((?!#h\))", s)
    assert set(re.findall(r"https?://[^\s\"'<)]+", s)) == {"http://www.w3.org/2000/svg"}
    assert not re.search(r"\brx=|Gradient|<filter|shadow", s)
    assert "prefers-reduced-motion:reduce" in s and root.find("{http://www.w3.org/2000/svg}title") is not None
    assert set(svg.TEXT[lang]) == set(svg.TEXT["en"]) and len(svg.TEXT[lang]["steps"]) == 4


@pytest.mark.parametrize("lang", ["en", "vi"])
def test_the_five_steps_picture(lang):
    """Up to date, shown under "How it works" with as many steps as the text there, flat, and its columns follow the packets each gateway holds."""
    s, md = svg.pipeline(D, lang), (ROOT / ("README.md" if lang == "en" else "README.vi.md")).read_text(encoding="utf-8")
    assert (ROOT / "docs" / svg.PIPELINE[lang]).read_text(encoding="utf-8") == s, "run `python -m ppfeddata.cli explorer --render-only`"
    part = md.split(f"(docs/{svg.PIPELINE[lang]})")[1].split("\n## ")[0]
    assert len(re.findall(r"^\d\. \*\*", part, re.M)) == len(svg.STEPS[lang]["steps"]) == 5 and set(svg.STEPS[lang]) == set(svg.STEPS["en"])
    ElementTree.fromstring(s)
    assert not re.search(r"<(script|image|use|foreignObject|a)\b|href=|@import|url\(|\brx=|Gradient|<filter|shadow", s)
    held = [[sum(c) for c in g] for g in D["flow"]["true"]]
    bars = [float(h) for h in re.findall(rf'width="22" height="([\d.]+)" fill="{svg.MG}"', s)]
    share = [n / sum(g[j] for g in held) for g in held for j, n in enumerate(g) if n]
    assert len(bars) == len(share) and all(abs(b - max(1.5, 32 * v / max(share))) < .01 for b, v in zip(bars, share))
