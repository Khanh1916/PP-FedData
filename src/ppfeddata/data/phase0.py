"""Phase 0 of SPEC_DEVIATIONS C.6: an encoding of the 25 attributes that uses no statistic of the data, and the measurement
representation that every arm of the selection experiment is scored in (C.5 (f), C.7).

Everything here comes from a specification or a derivation, never from the rows:

- attribute set (C.6 (f)): the 33 columns of the authors' CSV files minus (i) fields that place a packet in the capture file or the
  tool's session and the free-text summary, (ii) the host address, (iii) one of the two copies of a TShark field exported twice;
  `attribute_rule` applies the rule to the TShark fields of `tools/extract_normal_pcap.py` and `check_attribute_rule` stops if it
  does not give the 25 columns of configs/feature_decisions.yaml;
- numeric ranges (C.6 (a)): field widths of pcapng (timestamps of 64 bits counted in ticks of 10^-6 s, `if_tsresol` 6 in all 362
  captures), IPv4/TCP (RFC 791, RFC 9293, RFC 7323) and MQTT 3.1.1 / 5.0; every numeric column is an integer (whole octets, whole
  ticks, whole seconds), so the time columns are converted to ticks;
- scale (C.6 (b)): log(1 + x), and for the signed time columns the log-modulus transformation sign(x) log(1 + |x|), which is the
  case lambda = 0 of the modulus family of John and Draper (1980); the fine bins are equal on that scale over the
  public range, then cut at integers, and a bin that holds no integer is dropped (integrality is public), so a column has at most
  B_fine fine bins;
- categories (C.6 (c)): the full enumerations of the union of MQTT 3.1.1 and 5.0, OTHER for a value outside the specification
  (a malformed packet) and NONE where the field is absent; the protocol column holds TCP and MQTT only (scope);
- is_na flags (C.6 (d)): a numeric or binary field gets a flag when the protocols do not put it in every TCP packet (`PRESENCE`).

The measurement representation `M` (66 columns) is what the classifier of every arm is trained and scored on: the 13 numeric values in
their units (0 where absent), the 7 binary fields (0 where absent), the 12 flags and one-hot codes over the full enumerations. It has
no statistic of the data either, so the pooled arm and the phase-0 arm are measured on the same real rows in the same way.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import pandas as pd

TICKS_PER_S = 10 ** 6                      # pcapng if_tsresol = 6 in every capture (C.6 (a))
U64 = float(2 ** 64 - 1)

# column: (low, high, scale, unit, source)
NUMERIC: dict[str, tuple[float, float, str, str, str]] = {
    "time_delta_from_previous_displayed_frame": (-U64, U64, "slog", "tick", "pcapng Sec. 4.2-4.3: difference of 64-bit timestamps"),
    "frame_length_on_wire_2": (0.0, float(2 ** 32 - 1), "log", "byte", "pcapng Sec. 4.3: Original Packet Length, 32 bits"),
    "irtt": (-U64, U64, "slog", "tick", "pcapng Sec. 4.2-4.3: difference of 64-bit timestamps"),
    "time_since_first_frame_in_this_tcp_stream": (-U64, U64, "slog", "tick", "pcapng Sec. 4.2-4.3: difference of 64-bit timestamps"),
    "tcp_segment_len": (0.0, 65495.0, "log", "byte", "RFC 791 Sec. 3.1 (Total Length 16 bits, header >= 20) and RFC 9293 Sec. 3.1"),
    "calculated_window_size": (0.0, float(65535 * 2 ** 14), "log", "byte", "RFC 9293 Sec. 3.1 (16 bits) and RFC 7323 Sec. 2.3 (shift <= 14)"),
    "keep_alive": (0.0, 65535.0, "log", "s", "MQTT 3.1.1 and 5.0 Sec. 3.1.2.10: Two Byte Integer"),
    "user_name_length": (0.0, 65535.0, "log", "byte", "MQTT 3.1.1 Sec. 1.5.3, 5.0 Sec. 1.5.4: two-byte length"),
    "password_length": (0.0, 65535.0, "log", "byte", "MQTT 3.1.1 Sec. 3.1.3.5, 5.0 Sec. 1.5.6: two-byte length"),
    "will_message_length": (0.0, 65535.0, "log", "byte", "MQTT 3.1.1 Sec. 3.1.3.3, 5.0 Sec. 1.5.6: two-byte length"),
    "will_topic_length": (0.0, 65535.0, "log", "byte", "MQTT 3.1.1 Sec. 3.1.3.2 and 1.5.3: two-byte length"),
    "topic_length": (0.0, 65535.0, "log", "byte", "MQTT 3.1.1 Sec. 1.5.3; 5.0 Sec. 3.3.2.3.4 allows length 0 with a topic alias"),
    "msg_len": (0.0, 268435455.0, "log", "byte", "MQTT 3.1.1 Sec. 2.2.3, 5.0 Sec. 1.5.5: Remaining Length"),
}
TIME_COLS = tuple(c for c, v in NUMERIC.items() if v[3] == "tick")
BINARY = ("syn", "reset", "acknowledgment", "retain", "clean_session_flag_2", "will_retain", "will_flag")
# enumerations (C.6 (c)); MQTT fields also get OTHER (outside the specification) and NONE (absent)
CATEGORIES: dict[str, list[str]] = {
    "message_type": [str(i) for i in range(1, 16)],        # MQTT 3.1.1 Sec. 2.2.1 (1-14), 5.0 Sec. 2.1.2 Table 2-1 (15 AUTH)
    "qos_level_1": ["0", "1", "2"],                        # 3.1.1 Sec. 3.3.1.2: value 3 forbidden
    "qos_level_2": ["0", "1", "2"],                        # Will QoS, 3.1.1 and 5.0 Sec. 3.1.2.6: value 3 forbidden
    "requested_qos": ["0", "1", "2"],                      # 3.1.1 Sec. 3.8.3, 5.0 Sec. 3.8.3.1
    "protocol": ["TCP", "MQTT"],                           # scope (C.6 (h)); rows are filtered to these two
}
OPEN_CATEGORIES = ("message_type", "qos_level_1", "qos_level_2", "requested_qos")      # get OTHER and NONE
# where a field exists (C.6 (d)): None = in every TCP packet of the scope (no flag), else the condition (flag)
PRESENCE: dict[str, str | None] = {
    "time_delta_from_previous_displayed_frame": None, "frame_length_on_wire_2": None, "time_since_first_frame_in_this_tcp_stream": None,
    "tcp_segment_len": None, "calculated_window_size": None, "syn": None, "reset": None, "acknowledgment": None,
    "irtt": "the capture holds the SYN of the connection (tcp.analysis.initial_rtt, packet-tcp.c)",
    "keep_alive": "CONNECT", "clean_session_flag_2": "CONNECT", "will_flag": "CONNECT", "will_retain": "CONNECT",
    "user_name_length": "CONNECT with the User Name Flag (3.1.1 Sec. 3.1.2.8)",
    "password_length": "CONNECT with the Password Flag (3.1.1 Sec. 3.1.2.9)",
    "will_message_length": "CONNECT with the Will Flag (3.1.1 Sec. 3.1.2.5)", "will_topic_length": "CONNECT with the Will Flag (3.1.1 Sec. 3.1.2.5)",
    "retain": "PUBLISH (fixed-header flag)", "topic_length": "packets that carry a topic (PUBLISH, SUBSCRIBE)",
    "msg_len": "every MQTT packet (absent in a TCP packet without MQTT)",
}
# the 25 kept columns in the order of the authors' CSV files (checked by `check_attribute_rule`); NUMERIC, BINARY, CATEGORIES and FLAGGED
# follow it, so the attribute order of phase 0 is the order of the study's encoding (the first attribute is the root of a tree)
CSV_ORDER = ("message_type", "qos_level_1", "qos_level_2", "requested_qos", "protocol", "time_delta_from_previous_displayed_frame",
             "frame_length_on_wire_2", "irtt", "time_since_first_frame_in_this_tcp_stream", "tcp_segment_len", "calculated_window_size", "syn",
             "reset", "acknowledgment", "keep_alive", "user_name_length", "password_length", "retain", "clean_session_flag_2", "will_retain",
             "will_flag", "will_message_length", "will_topic_length", "topic_length", "msg_len")
FLAGGED = tuple(c for c in CSV_ORDER if c in PRESENCE and PRESENCE[c] is not None)

# attribute rule (C.6 (f)): fields removed by (i) and (ii); (iii) is found by repetition of a field
POSITION_FIELDS = {"frame.number": "frame number in the file", "frame.time_epoch": "absolute time of capture",
                   "frame.time_relative": "time from the first packet of the file", "tcp.stream": "index the tool gives each TCP conversation",
                   "_ws.col.info": "free text built from the other fields"}
HOST_FIELDS = {"_ws.col.Source": "address of the sending host"}


# --------------------------------------------------------------------------------------------------
# Attribute rule
# --------------------------------------------------------------------------------------------------
def attribute_rule(fields: Sequence[tuple[str, str]]) -> dict[str, Any]:
    """Apply the rule to the authors' (column title, TShark field) list. A field exported twice keeps one column; the two copies hold
    the same field, and the kept one is the later title, as in the harmonised data."""
    last = {f: i for i, (_, f) in enumerate(fields)}
    kept, removed = [], {}
    for i, (title, f) in enumerate(fields):
        if f in POSITION_FIELDS:
            removed[title] = "(i) " + POSITION_FIELDS[f]
        elif f in HOST_FIELDS:
            removed[title] = "(ii) " + HOST_FIELDS[f]
        elif last[f] != i:
            removed[title] = f"(iii) earlier of the two columns of the TShark field {f} (the later title is kept)"
        else:
            kept.append(title)
    return {"kept": kept, "removed": removed, "n_columns": len(fields)}


def default_fields() -> list[tuple[str, str]]:
    from ppfeddata.data.extraction_check import load_extractor

    return list(load_extractor(Path(__file__).resolve().parents[3] / "tools" / "extract_normal_pcap.py").FIELDS)


def check_attribute_rule(decisions: dict[str, Any], fields: Sequence[tuple[str, str]] | None = None) -> dict[str, Any]:
    """The rule must give exactly the columns that the decisions file keeps as numeric, binary or categorical (the current 25), and the
    types must follow the specification (13 numeric, 7 binary, 5 categorical). Raises ValueError otherwise."""
    from ppfeddata.data.harmonize import COLUMN_RENAME

    res = attribute_rule(fields or default_fields())
    kept = [COLUMN_RENAME[t] for t in res["kept"]]
    if tuple(kept) != CSV_ORDER:
        raise ValueError(f"the attribute rule keeps the columns in the order {kept}, not CSV_ORDER")
    for name, group in (("NUMERIC", list(NUMERIC)), ("BINARY", list(BINARY)), ("CATEGORIES", list(CATEGORIES))):
        if group != [c for c in CSV_ORDER if c in group]:
            raise ValueError(f"{name} is not in the order of the CSV columns")
    current = [c for c, d in decisions.items() if isinstance(d, dict) and d.get("action") in ("numeric", "binary", "categorical")]
    if sorted(kept) != sorted(current):
        raise ValueError(f"the attribute rule gives {sorted(set(kept) ^ set(current))} differently from the current columns")
    spec = {**{c: "numeric" for c in NUMERIC}, **{c: "binary" for c in BINARY}, **{c: "categorical" for c in CATEGORIES}}
    if sorted(spec) != sorted(kept):
        raise ValueError("the phase-0 specification does not cover exactly the kept columns")
    bad = {c: (spec[c], decisions[c]["action"]) for c in kept if spec[c] != decisions[c]["action"]}
    if bad:
        raise ValueError(f"types differ from the decisions file: {bad}")
    return {**res, "kept_columns": kept, "n_kept": len(kept), "n_flags": len(FLAGGED), "n_attributes": len(kept) + len(FLAGGED)}


# --------------------------------------------------------------------------------------------------
# Raw values
# --------------------------------------------------------------------------------------------------
def scale_fn(scale: str):
    if scale == "log":
        return np.log1p, np.expm1
    return (lambda x: np.sign(x) * np.log1p(np.abs(x))), (lambda t: np.sign(t) * np.expm1(np.abs(t)))


@dataclass
class Parsed:
    """Raw values of a split in units (ticks for the time columns): numeric[col] (0 where absent), present[col] (bool),
    binary[col] (0/1, 0 where absent), category[col] (index into the M enumeration of the column)."""
    numeric: dict[str, np.ndarray]
    present: dict[str, np.ndarray]
    binary: dict[str, np.ndarray]
    category: dict[str, np.ndarray]
    n: int
    report: dict[str, Any]


def m_categories(col: str) -> list[str]:
    return CATEGORIES[col] + (["OTHER", "NONE"] if col in OPEN_CATEGORIES else [])


def parse(df: pd.DataFrame) -> Parsed:
    """Raw interim rows (the strings of the CSV files) -> integers in units. Multi-value cells use the first occurrence (C.6 (f))."""
    from ppfeddata.data.preprocess import parse_binary, parse_categorical, parse_numeric

    num, pres, binv, cat, rep = {}, {}, {}, {}, {"clipped": {}, "tick_rounding_max": 0.0, "other": {}}
    for c, (lo, hi, _, unit, _) in NUMERIC.items():
        v = parse_numeric(df[c]).to_numpy(dtype=np.float64)
        p = np.isfinite(v)
        v = np.where(p, v, 0.0)
        if unit == "tick":
            t = v * TICKS_PER_S
            r = np.rint(t)
            rep["tick_rounding_max"] = max(rep["tick_rounding_max"], float(np.max(np.abs(t - r))) if len(t) else 0.0)
            v = r
        else:
            v = np.rint(v)
        n_out = int(((v < lo) | (v > hi)).sum())
        if n_out:
            rep["clipped"][c] = n_out
        num[c], pres[c] = np.clip(v, lo, hi), p
    for c in BINARY:
        b = parse_binary(df[c]).to_numpy(dtype=np.float64)
        pres[c] = np.isfinite(b)
        binv[c] = np.where(pres[c], b, 0.0)
    for c in CATEGORIES:
        tok = parse_categorical(df[c], c)
        cats = m_categories(c)
        idx = {t: i for i, t in enumerate(cats)}
        if c in OPEN_CATEGORIES:
            out = np.array([idx["NONE"] if (t is None or (isinstance(t, float) and math.isnan(t))) else idx.get(str(t), idx["OTHER"])
                            for t in tok], dtype=np.int64)
            rep["other"][c] = int((out == idx["OTHER"]).sum())
        else:
            vals = tok.astype(str).to_numpy()
            if not np.isin(vals, cats).all():
                raise ValueError(f"{c}: values outside the scope {sorted(set(vals) - set(cats))}")
            out = np.array([idx[t] for t in vals], dtype=np.int64)
        cat[c] = out
    return Parsed(num, pres, binv, cat, len(df), rep)


# --------------------------------------------------------------------------------------------------
# Measurement representation M
# --------------------------------------------------------------------------------------------------
def m_columns() -> list[str]:
    cols = list(NUMERIC) + list(BINARY) + [f"{c}_is_na" for c in FLAGGED]
    for c in CATEGORIES:
        cols += [f"{c}={v}" for v in m_categories(c)]
    return cols


def measurement(p: Parsed) -> np.ndarray:
    """[n, 66] float32: numeric values (0 where absent), binary (0 where absent), flags, one-hot categories."""
    cols = []
    for c in NUMERIC:
        cols.append(np.where(p.present[c], p.numeric[c], 0.0))
    for c in BINARY:
        cols.append(p.binary[c])
    for c in FLAGGED:
        cols.append((~p.present[c]).astype(np.float64))
    for c in CATEGORIES:
        oh = np.zeros((p.n, len(m_categories(c))))
        oh[np.arange(p.n), p.category[c]] = 1.0
        cols += list(oh.T)
    return np.stack(cols, 1).astype(np.float32)


def m_from_parts(numeric: dict[str, np.ndarray], flags: dict[str, np.ndarray], binary: dict[str, np.ndarray], category: dict[str, np.ndarray],
                 n: int) -> np.ndarray:
    """M rows from generated parts; a flagged field that is absent takes 0 (numeric) or 0 (binary), as real rows do."""
    p = Parsed({c: numeric[c] for c in NUMERIC}, {c: (flags[c] < 0.5) if c in flags else np.ones(n, bool) for c in list(NUMERIC) + list(BINARY)},
               {c: np.where(flags[c] >= 0.5, 0.0, binary[c]) if c in flags else binary[c] for c in BINARY}, category, n, {})
    return measurement(p)


# --------------------------------------------------------------------------------------------------
# Phase-0 encoding for FedDP-Marginal
# --------------------------------------------------------------------------------------------------
def fine_edges(col: str, b_fine: int) -> np.ndarray:
    """Integer edges [e_0, ..., e_n] of the fine bins of a numeric column: equal on the column's scale over its public range, cut at
    integers (bin j = the integers in [e_j, e_{j+1})), bins without an integer dropped; e_n = high + 1."""
    lo, hi, scale, _, _ = NUMERIC[col]
    g, ginv = scale_fn(scale)
    t = np.linspace(float(g(np.array(lo))), float(g(np.array(hi))), int(b_fine) + 1)
    e = np.ceil(ginv(t[1:-1]) - 1e-9)
    e = np.concatenate([[lo], np.clip(e, lo, hi), [hi + 1.0]])
    return np.unique(e)


@dataclass
class P0Encoding:
    """The 37 attributes of phase 0 as `marginal.Attr`: 13 numeric with at most `b_fine` fine bins, the 7 binary fields and the 12 is_na
    flags (2 values each) and 5 categoricals, in the order of the study's encoding (numeric, binary, flags, categorical, each in CSV order)."""
    b_fine: int

    def __post_init__(self):
        from ppfeddata.models.marginal import Attr

        self.edges = {c: fine_edges(c, self.b_fine) for c in NUMERIC}
        self.attrs, j = [], 0
        for c in NUMERIC:
            self.attrs.append(Attr(c, "numeric", j, 1, len(self.edges[c]) - 1)); j += 1
        for c in BINARY:
            self.attrs.append(Attr(c, "flag", j, 1, 2)); j += 1
        for c in FLAGGED:
            self.attrs.append(Attr(f"{c}_is_na", "flag", j, 1, 2)); j += 1
        for c in CATEGORIES:
            self.attrs.append(Attr(c, "categorical", j, 1, len(m_categories(c)))); j += 1
        self.name = "P0"

    def codes(self, p: Parsed) -> np.ndarray:
        F = np.zeros((p.n, len(self.attrs)), dtype=np.int64)
        for a in self.attrs:
            if a.kind == "numeric":
                e = self.edges[a.name]
                F[:, a.start] = np.clip(np.searchsorted(e, p.numeric[a.name], side="right") - 1, 0, len(e) - 2)
            elif a.name.endswith("_is_na"):
                F[:, a.start] = (~p.present[a.name[:-6]]).astype(np.int64)
            elif a.kind == "flag":
                F[:, a.start] = p.binary[a.name].astype(np.int64)
            else:
                F[:, a.start] = p.category[a.name]
        return F

    def decode(self, F: np.ndarray, rng: np.random.Generator) -> np.ndarray:
        """Generated codes -> M rows: a fine bin becomes a uniform draw over its integers (C.4 (h))."""
        n = len(F)
        num, flags, binv, cat = {}, {}, {}, {}
        for a in self.attrs:
            v = F[:, a.start]
            if a.kind == "numeric":
                e = self.edges[a.name]
                left, width = e[v], e[v + 1] - e[v]
                num[a.name] = left + np.floor(rng.random(n) * width)
            elif a.name.endswith("_is_na"):
                flags[a.name[:-6]] = v.astype(np.float64)
            elif a.kind == "flag":
                binv[a.name] = v.astype(np.float64)
            else:
                cat[a.name] = v.astype(np.int64)
        return m_from_parts(num, flags, binv, cat, n)


# --------------------------------------------------------------------------------------------------
# The pooled encoding of the study, decoded into M
# --------------------------------------------------------------------------------------------------
@dataclass
class POEncoding:
    """The study's encoding (Preprocessor fitted on the pooled train split): fine bins equal on the standardised value over
    [-clip, clip]; decoded to raw units, a fine bin becomes a uniform draw over the integers of its raw interval, clipped to the train
    raw minimum and maximum as `postprocess` does; a dead category (no train row) is replaced by a uniform draw over the live ones,
    as `postprocess` does."""
    schema: dict[str, Any]
    b_fine: int

    def __post_init__(self):
        from ppfeddata.models.generate import dead_category_mask
        from ppfeddata.models.marginal import attributes

        self.attrs = attributes(self.schema, self.b_fine)
        self.clip = float(self.schema["settings"]["clip_sigma"])
        self.dead = dead_category_mask(self.schema)
        self.name = "PO"

    def codes(self, X: np.ndarray) -> np.ndarray:
        from ppfeddata.models.marginal import discretise_fine

        return discretise_fine(X, self.attrs, self.clip)

    def _raw_interval(self, col: str, n_fine: int) -> tuple[np.ndarray, np.ndarray]:
        from ppfeddata.models.generate import decode_numeric

        p = self.schema["params"][col]
        z = -self.clip + np.arange(n_fine + 1) * (2 * self.clip / n_fine)
        r = decode_numeric(z, p)
        unit = TICKS_PER_S if col in TIME_COLS else 1
        return r[:-1] * unit, r[1:] * unit

    def decode(self, F: np.ndarray, rng: np.random.Generator) -> np.ndarray:
        n = len(F)
        num, flags, binv, cat = {}, {}, {}, {}
        for j, a in enumerate(self.attrs):
            v = F[:, j]
            if a.kind == "numeric":
                p = self.schema["params"][a.name]
                lo_r, hi_r = self._raw_interval(a.name, a.n_fine)
                lo_i, hi_i = np.ceil(lo_r - 1e-9), np.ceil(hi_r - 1e-9) - 1
                empty = hi_i < lo_i
                mid = np.rint((lo_r + hi_r) / 2)
                x = np.where(empty[v], mid[v], lo_i[v] + np.floor(rng.random(n) * (hi_i[v] - lo_i[v] + 1)))
                unit = TICKS_PER_S if a.name in TIME_COLS else 1
                num[a.name] = np.clip(x, np.rint(p["raw_min"] * unit), np.rint(p["raw_max"] * unit))
            elif a.kind == "flag":
                b = next(b for b in self.schema["blocks"] if b["start"] == a.start)
                if b["type"] == "na_flag":
                    flags[b["column"]] = v.astype(np.float64)
                else:
                    binv[a.name] = v.astype(np.float64)
            else:
                b = next(b for b in self.schema["blocks"] if b["start"] == a.start)
                live = np.flatnonzero(~self.dead[a.start:a.start + a.width])
                vv = np.where(np.isin(v, live), v, live[rng.integers(0, len(live), n)])
                names = np.array(b["categories"], dtype=object)[vv]
                idx = {t: i for i, t in enumerate(m_categories(a.name))}
                cat[a.name] = np.array([idx[t] if t in idx else idx.get("OTHER", 0) for t in names], dtype=np.int64)
        for c in FLAGGED:                       # a flagged field of the study's encoding without a flag (never the case here) is present
            flags.setdefault(c, np.zeros(n))
        for c in BINARY:
            binv.setdefault(c, np.zeros(n))
        return m_from_parts(num, flags, binv, cat, n)
