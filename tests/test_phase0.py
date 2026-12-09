"""Selection experiment, phase 0 (SPEC_DEVIATIONS C.6): the attribute rule, the public ranges, the integer fine bins, the measurement
representation M and the encoding round trip. No raw data needed."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ppfeddata.data import phase0 as p0
from ppfeddata.data.preprocess import load_decisions

ROOT = Path(__file__).resolve().parents[1]


def test_attribute_rule_gives_the_25_columns_in_csv_order():
    res = p0.check_attribute_rule(load_decisions(ROOT / "configs" / "feature_decisions.yaml"))
    assert res["n_columns"] == 33 and res["n_kept"] == 25 and res["n_flags"] == 12 and res["n_attributes"] == 37
    assert tuple(res["kept_columns"]) == p0.CSV_ORDER
    reasons = sorted(v.split(")")[0] + ")" for v in res["removed"].values())
    assert reasons == ["(i)"] * 5 + ["(ii)"] + ["(iii)"] * 2
    # (iii): of a TShark field exported twice, the earlier column goes and the later title stays (as in the harmonised data)
    assert "frame_length_on_wire_2" in res["kept_columns"] and "clean_session_flag_2" in res["kept_columns"]
    assert {"Frame length on the wire", "Clean Session Flag"} <= set(res["removed"])


def test_attribute_rule_keeps_the_later_copy_and_drops_position_and_host_fields():
    fields = [("No.", "frame.number"), ("Source", "_ws.col.Source"), ("len a", "frame.len"), ("x", "tcp.flags.syn"), ("len b", "frame.len"),
              ("Info", "_ws.col.info")]
    res = p0.attribute_rule(fields)
    assert res["kept"] == ["x", "len b"]
    assert res["removed"]["No."].startswith("(i)") and res["removed"]["Source"].startswith("(ii)")
    assert res["removed"]["len a"].startswith("(iii)") and res["removed"]["Info"].startswith("(i)")


def test_check_attribute_rule_stops_on_a_different_column_set():
    dec = load_decisions(ROOT / "configs" / "feature_decisions.yaml")
    dec = {k: v for k, v in dec.items() if k != "keep_alive"}
    with pytest.raises(ValueError):
        p0.check_attribute_rule(dec)


def test_groups_follow_the_csv_order_and_the_counts_of_the_spec():
    assert len(p0.NUMERIC) == 13 and len(p0.BINARY) == 7 and len(p0.CATEGORIES) == 5 and len(p0.FLAGGED) == 12
    for group in (list(p0.NUMERIC), list(p0.BINARY), list(p0.CATEGORIES), list(p0.FLAGGED)):
        assert group == [c for c in p0.CSV_ORDER if c in group]
    assert set(p0.NUMERIC) | set(p0.BINARY) | set(p0.CATEGORIES) == set(p0.CSV_ORDER)
    assert set(p0.PRESENCE) == set(p0.NUMERIC) | set(p0.BINARY)


def test_public_ranges_come_from_field_widths():
    for c, (lo, hi, scale, unit, src) in p0.NUMERIC.items():
        assert lo < hi and src and scale in ("log", "slog") and unit in ("tick", "byte", "s")
        assert (scale == "slog") == (unit == "tick") == (lo < 0)
    assert p0.NUMERIC["frame_length_on_wire_2"][1] == 2 ** 32 - 1
    assert p0.NUMERIC["tcp_segment_len"][1] == 65535 - 20 - 20                  # 16-bit total length minus the minimal IPv4 and TCP headers
    assert p0.NUMERIC["calculated_window_size"][1] == 65535 * 2 ** 14           # window shift at most 14
    assert p0.NUMERIC["msg_len"][1] == 268435455                               # four-byte Remaining Length
    for c in ("keep_alive", "user_name_length", "password_length", "will_message_length", "will_topic_length", "topic_length"):
        assert p0.NUMERIC[c][1] == 65535                                       # two-byte integers
    assert p0.TIME_COLS == ("time_delta_from_previous_displayed_frame", "irtt", "time_since_first_frame_in_this_tcp_stream")


@pytest.mark.parametrize("b_fine", [2, 16, 64, 1024, 1 << 20])
def test_fine_edges_are_integer_cuts_and_drop_empty_bins(b_fine):
    for c, (lo, hi, *_rest) in p0.NUMERIC.items():
        e = p0.fine_edges(c, b_fine)
        assert np.all(e == np.floor(e)) and np.all(np.diff(e) >= 1)            # every bin holds at least one integer
        assert e[0] == lo and len(e) - 1 <= b_fine
        if hi < 2 ** 52:                                                       # exact in float64
            assert e[-1] == hi + 1 and len(e) - 1 <= hi - lo + 1
    small = p0.fine_edges("keep_alive", 1 << 20)
    assert len(small) - 1 == 65536                                             # more bins than integers: one integer per bin


def test_m_columns_and_categories():
    cols = p0.m_columns()
    assert len(cols) == 66 and len(set(cols)) == 66
    assert p0.m_categories("qos_level_1") == ["0", "1", "2", "OTHER", "NONE"]
    assert p0.m_categories("protocol") == ["TCP", "MQTT"]
    assert len(p0.m_categories("message_type")) == 17


def _random_parsed(n: int, seed: int) -> p0.Parsed:
    rng = np.random.default_rng(seed)
    num, pres, binv, cat = {}, {}, {}, {}
    for c, (lo, hi, *_rest) in p0.NUMERIC.items():
        top = min(hi, 10 ** 7)
        v = rng.integers(0 if lo >= 0 else -1000, int(top), n).astype(np.float64)
        p = np.ones(n, bool) if p0.PRESENCE[c] is None else rng.random(n) < 0.6
        num[c], pres[c] = np.where(p, v, 0.0), p
    for c in p0.BINARY:
        p = np.ones(n, bool) if p0.PRESENCE[c] is None else rng.random(n) < 0.6
        pres[c], binv[c] = p, np.where(p, rng.integers(0, 2, n), 0).astype(np.float64)
    for c in p0.CATEGORIES:
        cat[c] = rng.integers(0, len(p0.m_categories(c)), n)
    return p0.Parsed(num, pres, binv, cat, n, {})


def _parsed_from_m(M: np.ndarray) -> p0.Parsed:
    cols = p0.m_columns()
    n = len(M)
    col = {c: M[:, i].astype(np.float64) for i, c in enumerate(cols)}
    flags = {c: col[f"{c}_is_na"] for c in p0.FLAGGED}
    pres = {c: (flags[c] < 0.5) if c in flags else np.ones(n, bool) for c in list(p0.NUMERIC) + list(p0.BINARY)}
    cat = {c: np.stack([col[f"{c}={v}"] for v in p0.m_categories(c)], 1).argmax(1) for c in p0.CATEGORIES}
    return p0.Parsed({c: col[c] for c in p0.NUMERIC}, pres, {c: col[c] for c in p0.BINARY}, cat, n, {})


@pytest.mark.parametrize("b_fine", [8, 256])
def test_codes_decode_round_trip_through_m(b_fine):
    enc = p0.P0Encoding(b_fine)
    assert len(enc.attrs) == 37 and [a.start for a in enc.attrs] == list(range(37))
    names = [a.name for a in enc.attrs]
    assert names == list(p0.NUMERIC) + list(p0.BINARY) + [f"{c}_is_na" for c in p0.FLAGGED] + list(p0.CATEGORIES)
    p = _random_parsed(2000, b_fine)
    F = enc.codes(p)
    M = enc.decode(F, np.random.default_rng(0))
    assert M.shape == (2000, 66)
    assert np.array_equal(enc.codes(_parsed_from_m(M)), F)                     # a decoded value falls in the bin it came from
    assert np.array_equal(p0.measurement(_parsed_from_m(M))[:, 13:], M[:, 13:])


def test_absent_fields_read_zero_in_m():
    p = _random_parsed(500, 3)
    M = p0.measurement(p)
    cols = p0.m_columns()
    for c in p0.FLAGGED:
        absent = M[:, cols.index(f"{c}_is_na")] == 1
        assert np.all(M[absent, cols.index(c)] == 0)


def test_parse_converts_units_and_maps_out_of_spec_values_to_other():
    n = 3
    df = pd.DataFrame({c: ["1"] * n for c in p0.CSV_ORDER})
    df["time_delta_from_previous_displayed_frame"] = ["0.000123", "1.5", "0"]
    df["irtt"] = ["", "0.25", ""]
    df["syn"] = ["Set", "Not set", "Set"]
    df["will_flag"] = ["", "Set", ""]
    df["message_type"] = ["Connect Command", "Publish Message", ""]
    df["qos_level_1"] = ["Reserved", "At most once delivery (Fire and Forget)", ""]
    df["qos_level_2"] = df["requested_qos"] = ["", "", ""]
    df["protocol"] = ["MQTT", "TCP", "MQTT"]
    p = p0.parse(df)
    assert list(p.numeric["time_delta_from_previous_displayed_frame"]) == [123.0, 1_500_000.0, 0.0]      # ticks of 1e-6 s
    assert list(p.present["irtt"]) == [False, True, False] and p.numeric["irtt"][1] == 250_000
    assert list(p.binary["syn"]) == [1.0, 0.0, 1.0] and list(p.present["will_flag"]) == [False, True, False]
    mt = p0.m_categories("message_type")
    assert [mt[i] for i in p.category["message_type"]] == ["1", "3", "NONE"]
    q = p0.m_categories("qos_level_1")
    assert [q[i] for i in p.category["qos_level_1"]] == ["OTHER", "0", "NONE"]              # QoS 3 is forbidden by the specification
    assert p.report["other"]["qos_level_1"] == 1


def test_parse_refuses_a_protocol_outside_the_scope():
    df = pd.DataFrame({c: ["1"] for c in p0.CSV_ORDER})
    df["protocol"] = ["UDP"]
    with pytest.raises(ValueError):
        p0.parse(df)
