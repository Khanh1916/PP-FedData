"""The live terminal demo (demo/live_demo.py): both languages say the same things, the language menu, the progress reader, and that its runs stay apart
from the study. No training here."""
import importlib.util
import json
import string
from pathlib import Path

import pandas as pd
import pytest

from ppfeddata.utils import load_config

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("live_demo", ROOT / "demo" / "live_demo.py")
ld = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ld)


def _fields(text):
    return sorted((name, spec) for _, name, spec, _ in string.Formatter().parse(text) if name)


def test_both_languages_have_the_same_messages_and_fields():
    en, vi = ld.TEXT["en"], ld.TEXT["vi"]
    assert set(en) == set(vi)
    for k in en:
        assert _fields(en[k]) == _fields(vi[k]), k


@pytest.mark.parametrize("answers, lang", [(["1"], "en"), ([""], "en"), (["2"], "vi"), (["x", "VI"], "vi")])
def test_language_menu(answers, lang):
    it = iter(answers)
    assert ld.choose_language(lambda _: next(it)) == lang


def test_reader_skips_a_line_still_being_written(tmp_path):
    p = tmp_path / "rounds.jsonl"
    assert ld.read_rows(p) == []
    p.write_text(json.dumps({"round": 1}) + "\n" + '{"round": 2, "tr', encoding="utf-8")
    assert ld.read_rows(p) == [{"round": 1}]


def test_watch_returns_the_value_and_raises_the_error():
    ticks = []
    assert ld.watch(lambda: 7, ticks.append, every=0.01) == 7 and ticks
    with pytest.raises(RuntimeError, match="boom"):
        ld.watch(lambda: (_ for _ in ()).throw(RuntimeError("boom")), ticks.append, every=0.01)


def test_outputs_stay_apart_from_the_study():
    cfg = load_config(ROOT / "configs" / "default.yaml")
    before = dict(cfg["compute"])
    c = ld.demo_cfg(cfg)["compute"]
    assert c["artifacts_dir"] == "artifacts/_live_demo" and c["runs_csv"].startswith("artifacts/_live_demo/")
    assert cfg["compute"] == before


@pytest.mark.parametrize("lang", ["en", "vi"])
def test_recorded_scores_come_from_the_summary(lang, capsys):
    s = ld.Screen(lang, 1, False)
    ld.show_recorded(s, None, "M3d-t18-eps5")
    assert s("no_summary") in capsys.readouterr().out
    ld.show_recorded(s, pd.DataFrame([{"config": "B0-rf", "n_seeds": 3, "macro_f1_mean": 0.1234, "macro_f1_std": 0.0056}]), "M3d-t18-eps5")
    out = capsys.readouterr().out
    assert "0.123 ± 0.006" in out and s("real") in out and s("syn_mg") not in out


def test_wait_replaces_the_enter_key(monkeypatch, capsys):
    slept = []
    monkeypatch.setattr(ld.time, "sleep", slept.append)
    s = ld.Screen("en", 2, pause=True, wait=10)
    s.step("data")
    s.step("recorded")
    assert slept == [10]                                     # nothing before the first step, no input() in between


def test_retry_runs_again_after_a_dead_worker_and_gives_up():
    failed, left = [], [RuntimeError("worker died")]

    def work():
        if left:
            raise left.pop()
        return 5

    assert ld.retry(work, lambda: failed.append(1)) == 5 and failed == [1]
    with pytest.raises(RuntimeError):
        ld.retry(lambda: (_ for _ in ()).throw(RuntimeError("again")), lambda: None, attempts=2)
