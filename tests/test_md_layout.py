"""Layout of the Markdown reports (md_layout.py): short paragraphs, one statement per bullet, table values on one line, no text lost."""
import json
import re
from pathlib import Path

import pytest

from ppfeddata import md_layout as ml
from ppfeddata.recommend import _excluded

ROOT = Path(__file__).resolve().parents[1]
S = "This sentence is long enough to stand alone, with a value of 0.415 (e.g. eps 5) and a file `a. B.md` in it."


def test_report_tables_do_not_break_inside_a_value_and_keep_names_and_code_as_they_are():
    from ppfeddata.eval.baselines import _table
    from ppfeddata.md_layout import keep_values_whole, turned
    md = "\n".join(["a 0.1 ± 0.2 b", "", "| run | macro-F1 | time / round |", "|---|---|---|", "| M1-eps5 | 0.415 ± 0.003 | +0.01 [-0.02, +0.03] no effect † |", "| `x 1 ± 2` | 3 MB | eps 5 |", "",
                    "```", "| 1 ± 2 |", "```"])
    out = keep_values_whole(md)
    L = out.split("\n")
    assert out.replace("\u00a0", " ").replace("\u2060", "") == md and L[0] == "a 0.1 ± 0.2 b" and L[-2] == "| 1 ± 2 |"           # only the kind of space changes, and only in tables
    assert L[2] == "| run | macro-\u2060F1 | time /\u00a0round |" and keep_values_whole(out) == out
    assert L[4] == "| M1-eps5 | 0.415\u00a0±\u00a00.003 | +0.01 [-0.02,\u00a0+0.03] no\u00a0effect\u00a0† |"                     # the name can be copied into `run --only`
    assert L[5] == "| `x 1 ± 2` | 3\u00a0MB | eps\u00a05 |"
    rows = [{"a": 1, "x": 2, "y": 3}, {"a": 4, "x": 5, "y": 6}]
    assert _table(turned(rows)).split("\n")[0::2] == ["| a | 1 | 4 |", "| x | 2 | 5 |"] and turned(turned(rows)) == [{"a": "1", "x": 2, "y": 3}, {"a": "4", "x": 5, "y": 6}]
    assert turned(rows, "b")[0] == {"b": "x", "1": 2, "4": 5} and keep_values_whole("| ε ≤ 5 |") == "| ε ≤\u00a05 |"
    same = [{"a": 1, "x": 2}, {"a": 1, "x": 3}]
    assert turned(same) is same and turned([]) == []                                                                       # turning would lose a row


def test_a_long_labelled_paragraph_becomes_a_label_and_one_bullet_per_sentence():
    out = ml.split_long("**Reading.** " + " ".join([S] * 5)).split("\n")
    assert out == ["**Reading.**", "", *["- " + S] * 5]                                     # no cut at "e.g." or inside the code
    assert ml.split_long("**Reading.** " + S) == "**Reading.** " + S                         # a short one stays as it is


def test_prose_lists_lettered_parts_and_items_are_split_where_they_have_parts():
    prose = ml.split_long(" ".join([S] * 6)).split("\n\n")
    assert len(prose) > 1 and all(ml.visible(p) <= ml.LIMIT for p in prose)
    enum = "Limits: " + "; ".join([S[:-1]] * 5) + "."
    assert ml.split_long(enum).split("\n")[:3] == ["Limits:", "", "- " + S[:-1] + ";"]
    assert ml.split_long("- " + enum).split("\n")[:2] == ["- Limits:", "  - " + S[:-1] + ";"]
    letters = "**Change.** (a) " + S + " " + S + " (b) " + S + " " + S + " (c) " + S
    assert [x[:5] for x in ml.split_long(letters).split("\n") if x.startswith("- ")] == ["- (a)", "- (b)", "- (c)"]
    assert "<br>" in ml.split_long(f"| {letters} |", cells=True) and ml.split_long(f"| {letters} |") == f"| {letters} |"
    code = "```\n" + " ".join([S] * 9) + "\n```"
    assert ml.split_long(code) == code


REPORTS = sorted((ROOT / "results" / "reports").glob("*.md"))


@pytest.mark.parametrize("path", REPORTS, ids=lambda p: p.stem)
def test_the_committed_reports_have_the_layout(path):
    t = path.read_text(encoding="utf-8")
    assert ml.layout(t) == t                                                                # what `save_report` writes; a second pass changes nothing


def test_only_the_layout_changes():
    t = "\n\n".join(["> **Note:** " + " ".join([S] * 5), "1. " + " ".join([S] * 5), "**A b.** " + "; ".join([S] * 5)])
    out = ml.split_long(t)
    assert out != t and ml.same_text(out, t) and not ml.same_text(out, t.replace("0.415", "0.416")) and ml.split_long(out) == out
    assert all(re.match(r"> |>$", x) for x in out.split("\n\n1. ")[0].split("\n"))


def test_excluded_configurations_are_grouped_by_reason_with_their_values():
    rows = [("A", ["epsilon 12.4 > 10"]), ("B", ["no DP"]), ("C", ["epsilon 14.2 > 10"]), ("D", ["the server sees the client updates in the clear", "3.4 MB/round > 1"]), ("E", ["MIA AUC 0.560 >= 0.55"])]
    assert _excluded([{"label": k, "rejected_because": v} for k, v in rows]) == [
        "- **epsilon > 10:** A (12.4), C (14.2)", "- **no DP:** B", "- **the server sees the client updates in the clear; MB/round > 1:** D (3.4)", "- **MIA AUC >= 0.55:** E (0.560)"]


def test_the_committed_recommendations_name_every_excluded_configuration():
    p = ROOT / "results" / "recommend.json"
    if not p.exists():
        pytest.skip("results/recommend.json is not here")
    md = (ROOT / "results" / "reports" / "recommend.md").read_text(encoding="utf-8")
    for r in json.loads(p.read_text(encoding="utf-8")):
        sec = md.split(f"## {r['requirement']['name']}\n")[1].split("\n## ")[0]
        listed = sec.split("Excluded:")[1] if r["rejected"] else ""
        assert all(re.search(rf"(?<![\w-]){re.escape(k)}(?![\w-])", listed) for k in r["rejected"]), r["requirement"]["name"]
