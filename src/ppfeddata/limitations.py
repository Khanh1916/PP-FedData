"""Limitations of the study (spec Phase 13, Definition of Done): one list, written once, used by the final report (section 10), the README and the demo.

Every number that can be recomputed from a file of the repository is read from it (split manifest, feature schema, config, interpretation.json). A number that exists only
in a documented measurement of an earlier phase is cited by its SPEC_DEVIATIONS row instead of being re-typed as a fresh result. When a source file is missing the item stays
in the list and loses its number.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd


# The Definition of Done of the spec lists the limitations that must be stated: item -> a phrase the generated item must contain (checked by `acceptance.py` and the tests)
SPEC_LIST = {"packet-level data": "packet-level", "epsilon per record, correlated packets": "group privacy", "labels not protected by DP": "label",
             "time features / independent packets": "independently", "non-private tuning": "tuned on real", "single machine, no network latency": "latency",
             "normalisation with central statistics": "centrally", "test split from few groups": "capture groups", "thresholds are heuristics": "heuristics", "one dataset": "one dataset",
             "classes hard to tell apart per packet": "separability", "8 of 11 sub-classes have one capture file": "single capture file", "protocol filter": "RIPv2",
             "first element of multi-valued cells": "first element", "time_delta tail clipped at 5 sigma": "clipped at 5 sigma", "very sparse columns": "very sparse",
             "DoS / DDoS merged in 6-class mode": "merged", "Normal extracted without the authors' display filter": "display filter"}


def manifest_dir(cfg: dict[str, Any]) -> Path:
    return Path((cfg.get("paths") or {}).get("shared_manifest_dir", "./results/manifests"))


def manifest_path(cfg: dict[str, Any]) -> Path:
    return manifest_dir(cfg) / f"split_manifest_{cfg['label_mode']}.json"


def schema_paths(cfg: dict[str, Any]) -> list[Path]:
    """Where the feature schema may be: the processed data (not committed) or the committed copy next to the split manifest."""
    return [Path((cfg.get("paths") or {}).get("work_dir", "./data")) / "processed" / cfg["label_mode"] / "feature_schema.json",
            manifest_dir(cfg) / f"feature_schema_{cfg['label_mode']}.json"]


def _read(p: Path) -> dict[str, Any] | None:
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def load_privacy_units(cfg: dict[str, Any]) -> dict[str, Any]:
    """Results of the follow-up round P1 (group-level DP, honest-client threshold), or {} before it ran."""
    runs = (cfg.get("compute") or {}).get("runs_csv")
    return (_read(Path(runs).parent / "privacy_units.json") or {}) if runs else {}


def _group_dp_text(pu: dict[str, Any]) -> tuple[str, str]:
    """Sentences on the unit-level epsilon and on the threshold t of FedDP-Marginal, from results/privacy_units.json."""
    by = {(r.get("unit"), round(float(r["eps"]))): r for r in pu.get("units") or [] if r.get("eps") is not None}
    eps = sorted({e for _, e in by})
    st = [f"{by[('stream', e)]['tstr_f1']:.3f} vs {by[('packet', e)]['tstr_f1']:.3f} at epsilon {e:g}" for e in eps if ("stream", e) in by and ("packet", e) in by]
    loss = [by[("packet", e)]["tstr_f1"] - by[("stream", e)]["tstr_f1"] for e in eps if ("stream", e) in by and ("packet", e) in by]
    cap = [by[("capture", e)] for e in eps if ("capture", e) in by]
    unit = ""
    if st and cap:
        unit = (" FedDP-Marginal now offers epsilon for a whole unit (follow-up round P1: each unit held by one client, at most m of its rows used): a TCP stream costs "
                f"{min(loss):.2f}-{max(loss):.2f} TSTR macro-F1 ({'; '.join(st)}), a whole capture does not fit the data (TSTR macro-F1 {min(r['tstr_f1'] for r in cap):.2f}-"
                f"{max(r['tstr_f1'] for r in cap):.2f}, {int(cap[0].get('rows_kept') or 0):,} rows kept), so captures stay protected only through the group bound.")
    tb = {(int(r["t"]), round(float(r["eps"]))): r for r in pu.get("thresholds") or [] if r.get("eps") is not None}
    k = max((t for t, _ in tb), default=0)
    parts = []
    for t in sorted({t for t, _ in tb if t < k}, reverse=True):
        d = [tb[(t, e)]["tstr_f1"] - tb[(k, e)]["tstr_f1"] for e in eps if (t, e) in tb and (k, e) in tb]
        if d:
            parts.append(f"t = {t} changed TSTR macro-F1 by {min(d):+.3f} to {max(d):+.3f}")
    thr = ""
    if parts:
        thr = (" With a threshold t (every client adds 1/t of the noise, follow-up round P1) the epsilon holds with any t honest clients and is smaller when all are "
               f"honest; on this data {', '.join(parts)} across epsilon {', '.join(f'{e:g}' for e in sorted({e for _, e in tb}))}.")
    return unit, thr


def load_robustness(cfg: dict[str, Any]) -> dict[str, Any]:
    """Results of `robustness` (other federations, 11 classes), or {} before it ran."""
    runs = (cfg.get("compute") or {}).get("runs_csv")
    return (_read(Path(runs).parent / "robustness.json") or {}) if runs else {}


def _a3_text(rb: dict[str, Any]) -> str:
    """What extension A3 (the 11-class mode) showed, from results/robustness.json; '' before it ran."""
    e11 = {r["config"]: r["tstr_f1"] for r in rb.get("eleven_classes") or [] if r.get("tstr_f1") is not None}
    b6 = {r["config"]: r["tstr_f1"] for r in rb.get("six_classes_reference") or [] if r.get("tstr_f1") is not None}
    mg = [v for k, v in e11.items() if k.startswith("MG")]
    if "B0-rf" not in e11 or not mg:
        return ""
    parts = [f"the real-data-only RF reaches test macro-F1 {e11['B0-rf']:.3f}" + (f" ({b6['B0-rf']:.3f} in 6 classes)" if "B0-rf" in b6 else ""),
             f"TSTR with FedDP-Marginal {min(mg):.3f}-{max(mg):.3f} (epsilon 1-10)"]
    if "B3" in e11:
        parts.append(f"with the CVAE without DP (B3) {e11['B3']:.3f}")
    return (" Besides the leakage check C5, the 11-class data are used only by extension A3 (section 9.10b): " + ", ".join(parts) + ", so telling DoS from DDoS packet by packet is harder "
            "still; the CVAE with DP, SecAgg+ and the follow-up rounds were not run in 11 classes.")


def load_provenance(cfg: dict[str, Any]) -> dict[str, Any]:
    """Results of `check-extraction` (provenance of the raw data), or {} before it ran."""
    runs = (cfg.get("compute") or {}).get("runs_csv")
    return (_read(Path(runs).parent / "data_provenance.json") or {}) if runs else {}


def provenance_text(pv: dict[str, Any]) -> str:
    """The Normal / attack export item, with the numbers of results/data_provenance.json when it is there."""
    base = ("The attack rows are the CSV exports of the dataset's authors; the release has no CSV of the Normal traffic, so the group extracted it from the Normal PCAP "
            "with TShark, keeping every packet. The authors exported with a display filter (only the packets sent to the broker) and with two-pass dissection, so "
            "the Normal rows also hold the packets sent by the broker, their time gap is measured to the previous packet of either direction and iRTT is empty on "
            "their SYN packets.")
    npk, rc, im = pv.get("normal_pcap") or {}, pv.get("recipe") or [], pv.get("impact") or {}
    na = pv.get("normal_authors") or []
    if na and rc:                                             # round R: the Normal PCAP extracted again with the authors' settings
        return round_r_text(pv)
    if not (npk.get("packets") and rc and im.get("shift")):
        return base + " Re-extracting the Normal PCAP with the authors' settings and re-running the study is left for later."
    pk = [r for r in npk["packets"] if r.get("present")]
    flt: dict[str, int] = {}
    for r in rc:
        if r.get("filter"):
            flt[r["filter"]] = flt.get(r["filter"], 0) + 1
    main = max(flt, key=flt.get) if flt else None
    other = ", ".join(f"`{f}` in {n}" for f, n in flt.items() if f != main)
    share = (im.get("broker_share") or {}).get("train", {}).get("NORMAL")
    att = [v["irtt_missing"] for c, v in (im.get("irtt_on_syn_rows") or {}).items() if c != "NORMAL" and v.get("syn_rows")]
    nrm = ((im.get("irtt_on_syn_rows") or {}).get("NORMAL") or {}).get("irtt_missing")
    ratio = [r["median_ratio"] for r in im.get("normal_time_delta") or []]
    s = im["shift"]
    text = ("The attack rows are the CSV exports of the dataset's authors; the release has no CSV of the Normal traffic, so the group extracted it from the Normal PCAP "
            f"with TShark, keeping every packet (one row per packet in {sum(r['equal'] for r in pk)} of {len(pk)} captures). The authors exported with a display filter "
            f"(`{main}`, only the packets sent to the broker, in {flt.get(main, 0)} of {len(rc)} attack captures" + (f"; {other}" if other else "") + ") and with "
            f"two-pass dissection, which the provenance check reproduces exactly (identical frame numbers in {sum(flt.values())} of {len(rc)} captures).")
    if share is not None:
        text += f" Hence {pct(share)} of the Normal train rows are packets sent by the broker, which the attack classes contain only in SYN"
        text += (f", the time gap of a Normal row is measured to the previous packet of either direction (with the authors' filter its median would be "
                 f"{min(ratio):.2f}-{max(ratio):.2f} times as long)" if ratio else "")
        text += (f" and iRTT is empty on every Normal SYN packet ({pct(nrm)}, against {pct(min(att))}-{pct(max(att))} in the attack classes)." if att and nrm is not None else ".")
    text += (f" Scoring the saved predictions of {im['runs_scored']} runs again on the client-sent test rows only changes macro-F1 by {s['mean']:+.3f} on average "
             f"({s['min']:+.3f} to {s['max']:+.3f}) and keeps the order of the configurations (Spearman {im['spearman']:.3f}; the pairs that swap are less than "
             f"{im['largest_gap_flipped']:.3f} apart)")
    rf = im.get("rf_retrain") or []
    if rf:
        d = [r["train_client_test_client"] - r["train_all_test_client"] for r in rf]
        text += f"; an RF trained without the broker-sent rows changes its score on those rows by {min(d):+.3f} to {max(d):+.3f}"
    return text + ". Re-extracting the Normal PCAP with the authors' settings and re-running the study is left for later."


def round_r_text(pv: dict[str, Any]) -> str:
    """The provenance item after round R: the Normal rows come from the authors' export settings; what remains is the one capture the authors
    exported with both directions, and the first extraction (every packet) of the first study."""
    rc, na, im = pv.get("recipe") or [], pv.get("normal_authors") or [], pv.get("impact") or {}
    flt: dict[str, list[str]] = {}
    for r in rc:
        if r.get("filter"):
            flt.setdefault(r["filter"], []).append(r["capture"])
    main = max(flt, key=lambda f: len(flt[f])) if flt else None
    others = [(f, caps) for f, caps in flt.items() if f != main]
    rows = sum(r["rows_new"] for r in na)
    ok = sum(r["rows_new"] == r["rows_recorded"] and r["frames_missing_in_old"] == 0 for r in na)
    dg = [r["delta_is_gap_to_previous_kept"] for r in na if r["rows_new"]]
    share = (im.get("broker_share") or {}).get("train", {}).get("NORMAL")
    syn = (im.get("broker_share") or {}).get("train", {}).get("SYN")
    text = ("The attack rows are the CSV exports of the dataset's authors; the release has no CSV of the Normal traffic, so the group extracted it from the Normal "
            f"PCAP with the authors' export settings: two-pass dissection and the display filter `{main}` (only the packets sent to the broker), the settings that "
            f"reproduce the authors' rows exactly in {len(flt.get(main, []))} of {len(rc)} attack captures. ")
    for f, caps in others:
        text += (f"The authors exported {', '.join(caps)} with `{f}` (both directions); it is used as published, so the SYN class also holds packets sent by the broker"
                 + (f" ({pct(syn)} of its train rows)" if syn is not None else "") + ". ")
    text += (f"The Normal extraction ({rows:,} rows) is checked in {ok} of {len(na)} captures (one row per kept frame, none missing from a full extraction of the "
             f"same PCAP) and its time gap is the gap to the previous kept packet in {pct(min(dg)) if dg else 'n/a'} of the rows. The first study used a one-pass "
             "extraction of every packet" + (f" ({pct(share)} of its Normal train rows were packets sent by the broker)" if share is not None else "")
             + "; round R re-ran the study on the new extraction, and the first results stay in the git history.")
    return text


def load_manifest(cfg: dict[str, Any]) -> dict[str, Any] | None:
    return _read(manifest_path(cfg))


def load_schema(cfg: dict[str, Any]) -> dict[str, Any] | None:
    for p in schema_paths(cfg):
        if p.exists():
            return _read(p)
    return None


def pct(x: float, nd: int = 1) -> str:
    return f"{100 * x:.{nd}f} %"


def block_split_shares(manifest: dict[str, Any] | None) -> dict[str, Any] | None:
    """Sub-classes split by consecutive blocks (one capture file) and the share of their eligible rows lost by dropping the streams that straddle blocks."""
    if not manifest or "subclasses" not in manifest:
        return None
    subs = manifest["subclasses"]
    block = {k: v for k, v in subs.items() if v.get("split_kind") == "block"}
    share = {k: v["cross_block"]["rows_removed"] / v["cross_block"]["eligible_before"] for k, v in block.items()
             if v.get("cross_block") and v["cross_block"].get("eligible_before")}
    return {"n_block": len(block), "n_sub": len(subs), "share": share,
            "min": min(share.values()) if share else None, "max": max(share.values()) if share else None}


def time_delta_clip(schema: dict[str, Any] | None, col: str = "time_delta_from_previous_displayed_frame") -> dict[str, Any] | None:
    """Rows of the train split clipped at the sigma bound for the time-gap column (Phase 4 audit)."""
    if not schema or "audit" not in schema or "fit" not in schema:
        return None
    n = schema["audit"].get("train", {}).get("clipped_sigma", {}).get(col, 0)
    rows = int(schema["fit"].get("n_rows", 0))
    return {"column": col, "rows": int(n), "n_rows": rows, "share": n / rows if rows else None, "sigma": schema.get("settings", {}).get("clip_sigma"),
            "scale": schema.get("settings", {}).get("numeric_scale", {}).get(col)}


def ran_a4(summ: pd.DataFrame | None) -> bool:
    """A4 (sensitivity to the choice of test groups) leaves configurations named `A4...` in the ledger."""
    return bool(summ is not None and len(summ) and summ["config"].astype(str).str.startswith("A4").any())


def a4_text(interp: dict[str, Any] | None, summ: pd.DataFrame | None) -> str:
    """What is known about the dependence on the choice of test groups: from the sensitivity worlds of `ppfeddata sensitivity`, else from the ledger, else nothing."""
    worlds = [w for w in ((interp or {}).get("sensitivity") or {}).get("worlds", []) if w["tag"] == "main" or w["tag"].startswith("A4")]
    if len(worlds) > 1:
        from ppfeddata.sensitivity import verdicts
        v = verdicts({"worlds": worlds})
        same = sum(x["same_everywhere"] for x in v)
        shared = [w["test_groups_shared_with_main"] for w in worlds[1:] if w.get("test_groups_shared_with_main") is not None]
        return (f"Sensitivity A4 was run with {len(worlds) - 1} other choices of the validation and test groups (test groups shared with the main study: {', '.join(map(str, shared))}): "
                f"{same} of {len(v)} comparisons keep the same verdict in every world (section 8c). The groups still come from few captures, and the sensitivity covers only these choices.")
    if ran_a4(summ):
        return "Sensitivity A4 (other split seeds) was run: see the ledger."
    return "Sensitivity A4 (other choices of test groups) was not run, so how far the conclusions depend on these groups is untested."


MG_SEARCH = Path("./configs/best_marginal.yaml")   # the search file of FedDP-Marginal, written by `tune_marginal` (BEST_PATH)


def tuning_text(cfg: dict[str, Any], path: Path = MG_SEARCH) -> str:
    """The limitation on non-private tuning: the CVAE and FedDP-Marginal, and the epsilons where the two best FedDP-Marginal candidates on val differ by less than
    the weight of one validation packet in the macro-F1 (1 / (classes x val rows per class)), so that one packet can decide the published choice."""
    head = "The hyper-parameters of the CVAE (and of the DP variant) were tuned on real, non-private validation data"
    if not path.exists():
        return head + "; tuning is not covered by epsilon."
    import yaml
    searches = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("searches") or {}
    s0 = next(iter(searches.values()), {})
    mg = (f", and so were those of FedDP-Marginal (coarse bins and the split of epsilon: {len(s0.get('grid') or [])} candidates per epsilon chosen by the "
          f"{len(s0.get('seeds') or [])}-seed mean val macro-F1, then the post-processing options)") if s0 else ""
    q = cfg.get(f"quota_{cfg.get('label_mode')}") or cfg.get("quota") or {}
    w = 1 / (len(q) * min(v[1] for v in q.values())) if q else None
    ties = []
    for s in searches.values():
        f1 = sorted((g["macro_f1"] for g in s.get("grid") or []), reverse=True)
        if w and len(f1) > 1 and f1[0] - f1[1] < w:
            ties.append((float(s["epsilon"]), f1[0] - f1[1]))
    ties.sort()
    tie = ""
    if ties:
        n_val = min(v[1] for v in q.values())
        tie = (f" At epsilon {' and '.join(f'{e:g}' for e, _ in ties)} the two best FedDP-Marginal candidates differ by {' and '.join(f'{d:.6f}' for _, d in ties)} on val, "
               f"less than the weight of one validation packet in the macro-F1 (1 / ({len(q)} classes x {n_val:,} packets) = {w:.5f}): whether one packet is in the "
               "validation set can decide the published choice.")
    return head + mg + "; tuning is not covered by epsilon." + tie


def limitations(cfg: dict[str, Any], interp: dict[str, Any] | None = None, summ: pd.DataFrame | None = None) -> list[dict[str, str]]:
    """The list, in the order of the spec's Definition of Done; each item is {id, topic, text, source}."""
    man, sch = load_manifest(cfg), load_schema(cfg)
    th = cfg.get("thresholds", {})
    meta = (interp or {}).get("meta", {})
    why = (interp or {}).get("why", {})
    out: list[dict[str, str]] = []

    def add(topic: str, text: str, source: str) -> None:
        out.append({"id": f"L{len(out) + 1:02d}", "topic": topic, "text": text, "source": source})

    unit = ((interp or {}).get("guide") or {}).get("privacy_unit") or {}
    uc = unit.get("classes") or {}
    rare = [c for c in ((interp or {}).get("meta", {}).get("rare_classes") or []) if c in uc]
    sizes = ""
    if uc and rare:
        gm = [uc[c]["rows_per_group_max"] for c in rare]
        sm = [v["rows_per_stream_mean"] for v in uc.values()]
        sizes = (f" In the train split a stream gives {min(sm):.1f}-{max(sm):.1f} rows on average, but one capture group gives up to {min(gm)}-{max(gm)} rows of a rare class, "
                 "so the correlated unit of this data is the capture, not the stream (section 9.10).")
    grp, honest_t = _group_dp_text(load_privacy_units(cfg))
    add("Packet-level data, record-level epsilon",
        "The data are packet-level and epsilon is per record (one packet). Packets of one TCP stream and of one capture are correlated, so what DP protects about a whole attack session "
        "or capture is much weaker than epsilon suggests (group privacy)." + sizes + grp,
        "spec Definition of Done; sections 9.8, 9.10" + ("; results/reports/privacy_units.md" if grp else ""))
    add("Labels are not protected",
        "As in the spec, the claim of epsilon is scoped to the features of a record: the class label is treated as known side information. Epsilon is not claimed to hide labels, class "
        "counts or which classes a client holds.", "spec Definition of Done")
    add("Time features and independent packets",
        "The time features (gap to the previous frame, time since the first frame of the stream, round-trip time) depend on how the capture was exported, and both generators (FedDP-Marginal "
        "and the CVAE) generate every packet independently: a generated packet has no stream context, so the temporal structure of a session is not reproduced.",
        "spec Definition of Done; leakage_report.md (ablation without the time columns)")
    add("Non-private tuning", tuning_text(cfg), "SPEC_DEVIATIONS 7.3, 9.5, 9.14, R.5, R.10; configs/best_marginal.yaml")
    add("Single-machine simulation",
        "Federated training is simulated on one machine (Flower simulation, the clients are Ray actors sharing the same CPU): no network latency is measured, so the times per round "
        "are compute time on this machine, neither the sum of the clients' times nor what a deployment would see. The gateways are not configured after real devices: each has one CPU slot and no memory limit (C.34 compares"
        " the memory their work needs with real gateways). Ray on Windows was unstable (SPEC_DEVIATIONS 9.8).",
        "compute_budget.md; SPEC_DEVIATIONS 8.10, 9.8, C.34")
    fit_rows = f" ({int(sch['fit']['n_rows']):,} rows)" if sch and sch.get("fit", {}).get("n_rows") else ""
    add("Normalisation uses central statistics",
        f"Standardisation, the log1p choices, the category lists and the mask of unused categories were computed centrally on the pooled train split{fit_rows}, as if every client had shared its "
        "data once. A real federation would have to compute them securely or fix them beforehand. They are not covered by epsilon, and neither are the per-class scales of the "
        "residual-noise variant (the rows without the `-plain` suffix).", "spec Definition of Done; SPEC_DEVIATIONS 7.1, 8.8")
    groups = f"{meta['n_groups']} capture groups and {meta['n_streams']:,} TCP streams" if meta.get("n_groups") and meta.get("n_streams") else "few capture groups"
    a4 = a4_text(interp, summ)
    add("Test split from few capture groups",
        f"The real test split comes from {groups}. {a4}", "leakage_report.md; SPEC_DEVIATIONS 3.3-3.5")
    thr = ", ".join(f"{k} = {th[k]:g}" for k in ("mia_auc_max", "eps_max_recommend", "overhead_ratio_max", "seed_std_max", "seed_std_redflag") if k in th)
    add("Thresholds are heuristics",
        "The thresholds of the evaluation (`thresholds` in configs/default.yaml" + (f"; {thr}" if thr else "") + ") are heuristics fixed by the user, not derived from data. Verdicts such as "
        "\"eligible\" in R6 and the red flags depend on them; four were added in Phase 12 (SPEC_DEVIATIONS 12.1).", "configs/default.yaml; SPEC_DEVIATIONS 12.1")
    add("One dataset", "All results come from one dataset (the MQTT-IoT-IDS DoS/DDoS capture); nothing here shows that they carry over to other traffic or other networks.", "spec Definition of Done")
    b0 = (why.get("b0") or {})
    hard = (f"the real-data-only classifiers reach macro-F1 {b0['rf']:.3f} (RF) and {b0['mlp']:.3f} (MLP)" if "rf" in b0 and "mlp" in b0
            else "the real-data-only classifiers stay far below 1 (B0 about 0.45-0.50)")
    add("Attack classes are hard to tell apart packet by packet",
        f"{hard[0].upper() + hard[1:]}. A generator of independent packets cannot create separability that the features do not contain.", "g3_baseline.md; section 9.1")
    bs = block_split_shares(man)
    if bs and bs["share"]:
        text = (f"{bs['n_block']} of the {bs['n_sub']} sub-classes come from a single capture file, so their validation and test rows are consecutive blocks of the same capture, not other "
                f"captures. Dropping the TCP streams that straddle two blocks removes {pct(bs['min'])} to {pct(bs['max'])} of the eligible rows of each such sub-class (a bias toward short connections).")
    else:
        text = ("Most sub-classes come from a single capture file, so their validation and test rows are consecutive blocks of the same capture. Dropping the TCP streams that straddle "
                "two blocks removes a share of the eligible rows (a bias toward short connections); the split manifest was not found, so the shares are not shown.")
    add("Attack labels follow the capture",
        "Every row of an attack capture carries the class of the capture, whereas the authors of the dataset label packets by the address of the attack machines. What sensors, "
        "subscribers and the broker sent during an attack therefore counts as attack traffic. When these rows are left out of the scoring, most verdicts stay, but the gap between "
        "synthetic and real data grows. The attack packets of the two SYN captures are not a plain SYN flood, and one of them resembles INVALID. Shares and effects: C.31.",
        "SPEC_DEVIATIONS C.31")
    add("Block splits inside one capture", text, f"results/manifests/split_manifest_{cfg.get('label_mode', '6class')}.json; SPEC_DEVIATIONS 3.3, 3.5")   # no <mode>: Markdown would hide it as an HTML tag
    add("Normal rows extracted by the group" if (load_provenance(cfg).get("normal_authors")) else "Normal and attack rows exported differently",
        provenance_text(load_provenance(cfg)), "results/reports/data_provenance.md; SPEC_DEVIATIONS 17.1-17.4, R.1")
    add("Protocol filter",
        "Only rows with protocol TCP or MQTT are kept. The filter removes about 0.5 % of the Normal rows and the 128 RIPv2 rows of the attack data.", "SPEC_DEVIATIONS 2.9, 3.5")
    pol = (sch or {}).get("settings", {}).get("multi_policy", "first_only")
    add("Multi-valued cells",
        f"Only the first element of a multi-valued cell is kept (policy `{pol}`). The information of several MQTT messages in one packet is lost; part of it remains in `tcp_segment_len`.",
        "SPEC_DEVIATIONS 2.4, 4.3")
    tc = time_delta_clip(sch)
    if tc and tc["share"] is not None:
        sc = f" after the x{tc['scale']:g} scaling" if tc.get("scale") else ""
        add("Tail of the time-gap feature",
            f"The tail of `{tc['column']}` is still clipped at {tc['sigma']:g} sigma: {tc['rows']} of {tc['n_rows']:,} train rows ({pct(tc['share'], 2)}){sc}; without the scaling it was 1.04 %. "
            "Extreme gaps are therefore merged in the features and in the generated rows.", "feature_schema.json audit; SPEC_DEVIATIONS 4.10")
    else:
        add("Tail of the time-gap feature",
            "The tail of the time-gap feature is still clipped at 5 sigma (a small share of the train rows); extreme gaps are merged in the features and in the generated rows.",
            "feature_schema.json audit; SPEC_DEVIATIONS 4.10")
    add("Very sparse columns",
        "Columns that are empty in almost every row (but not all) use the statistics of the rows where they apply, with an `_is_na` flag (`ultra_sparse_fix`); this departs from the rule of spec v1.1.",
        "SPEC_DEVIATIONS 4.5")
    a3 = _a3_text(load_robustness(cfg))
    add("DoS and DDoS are merged",
        "In the 6-class mode used for the experiment matrix the DoS / DDoS sub-classes of an attack family are one class, so neither the classifiers nor the generator separate them."
        + (a3 or " The 11-class data were prepared, but no experiment uses them."),
        "spec Definition of Done; leakage_report.md C5; configs/default.yaml g2_log" + ("; results/reports/robustness.md" if a3 else ""))
    pc = ((interp or {}).get("R4") or {}).get("positive_control") or {}
    c2st = [v for v in (why.get("c2st") or {}).values() if isinstance(v, (int, float))]
    c2st_txt = f"C2ST AUC is {min(c2st):.4f}-{max(c2st):.4f}" if c2st else "C2ST is close to 1"
    mia = (f" The attack did not detect an over-fitted CVAE (AUC {pc['overfit_cvae_auc']:.3f}), so the positive control the spec asks for is not met for the CVAE: an AUC near 0.5 does not show privacy."
           if pc.get("available") and not pc.get("overfit_cvae_detected") else " The membership-inference attack is weak, so an AUC near 0.5 does not show privacy by itself.")
    from ppfeddata.interpret_report import _mia_clause
    mm = _mia_clause(interp or {}) if interp else None
    add("Weak fidelity and privacy diagnostics",
        f"{c2st_txt} for the generators (a classifier tells synthetic rows from real ones almost perfectly).{mia}" + (f" {mm} It tests one attack family at record level, not group privacy." if mm else ""),
        "b2_cvae.md; section 4 and 9.4")
    add("Seed-to-seed spread",
        "Seed-to-seed spread includes the sensitivity of FL training to tiny perturbations: two runs that differ only by noise of 1e-5 differ by about 0.03 macro-F1 in TSTR. "
        "A standard deviation over three seeds is a rough estimate.", "SPEC_DEVIATIONS 10.4")
    add("Intervals and verdicts",
        "The intervals and verdicts of section 9 reflect the sampling of test rows (or of whole streams) and three training seeds only. They do not cover the choice of capture groups, "
        "the hyper-parameters or the data sampling.", "section 9")
    fc = (_read(Path(cfg["compute"]["runs_csv"]).parent / "fed_classifier.json") or {}) if (cfg.get("compute") or {}).get("runs_csv") else {}
    smote = "FedMLPsm" in (fc.get("classifiers") or {})
    ddp = bool((fc.get("distributed") or {}).get("comparisons"))
    add("What was not compared",
        "The CVAE was the premise of the spec; the optimisation round compared it with one other generator, FedDP-Marginal, which the framework now uses (section 9.9b). "
        "Training the classifier itself by FL was tested with and without the protections" + (", and with federated SMOTE (round R)" if smote else "")
        + (", and with distributed DP (DP-FedSGD with the noise split over the clients, Gaussian accounting)" if ddp else "") + " (section 9.9). "
        "Not tested: FLAIM / AIM (Private-PGM was not installed), DP-CTGAN or other deep generators in the federation" + ("" if smote else ", federated SMOTE")
        + (", a discrete (Skellam) mechanism for the classifier trained with distributed DP." if ddp else ", a classifier trained by FL with distributed DP."),
        "sections 9.9, 9.9b; SPEC_DEVIATIONS 12.10, O3.2" + (", R.6" if smote else "") + (", R.7" if ddp else ""))
    # optimisation round (spec v1.5): FedDP-Marginal
    add("Distributed DP assumes honest clients",
        "The distributed variant of FedDP-Marginal splits the noise over the clients: its epsilon holds when every client adds its share. If only h of the K clients do (the others "
        "collude with the aggregator), the epsilon is larger; it is reported for every h (at epsilon 5 with 5 clients: 14.2 with one honest client) and it grows with the number of "
        "clients. The local variant (every client adds the full noise) needs no such trust but loses utility." + honest_t,
        "SPEC_DEVIATIONS O2.3, O4.2" + (", P1.2" if honest_t else "") + "; results/reports/robustness.md")
    add("Pairwise dependencies only",
        "FedDP-Marginal models each class with a Chow-Liu tree: every attribute depends on one parent. Higher-order structure (degree 2, a structure per class) was tried and did "
        "not help on this data, but it may on others; within a coarse bin the numeric values are drawn uniformly inside a fine bin.", "SPEC_DEVIATIONS O3.2")
    add("Synthetic rows remain distinguishable",
        "A classifier separates the synthetic rows from the real ones almost perfectly (C2ST AUC 0.999-1.000 for every generator, the CVAE and FedDP-Marginal alike); utility for an "
        "IDS trained on the synthetic data does not imply that the rows look real.", "SPEC_DEVIATIONS O3.2; scorecard.md")
    add("Rare classes and augmentation",
        "With the best protected generator the recall of the rare classes stays below the non-private federated CVAE (B3), and adding synthetic rows to the real data does not "
        "help when the real data can be pooled (TAug and TAugR gains near 0): the value of the framework is training an IDS where the raw data cannot be pooled.", "SPEC_DEVIATIONS O1.7, O3.2")
    add("Accounting choices",
        "The Skellam variant uses the RDP bound of Agarwal et al. (2021) and the RDP to (epsilon, delta) conversion of Opacus; the Gaussian variant uses zCDP with the simpler conversion, "
        "which is looser, so part of the gap between the two at the same epsilon comes from the conversion, not from the mechanism. The released marginals are post-processed "
        "(fusion, IPF) at no privacy cost; the tuning of these choices on validation is not covered by epsilon.", "SPEC_DEVIATIONS O2.3, O3.3")
    add("Abandoned and unrun parts of the round",
        "The full-scale DP search of the CVAE did not improve it (one-seed validation choices did not hold on test); the DP-FedSGD variant of the CVAE and the SecAgg bit sweep "
        "for the CVAE were written but not run after the pivot to FedDP-Marginal.", "SPEC_DEVIATIONS O1.9, O2.1, O2.2")
    return out


def render_md(items: list[dict[str, str]], with_source: bool = True) -> list[str]:
    return [f"- **{i['topic']}.** {i['text']}" + (f" *({i['source']})*" if with_source and i.get("source") else "") for i in items]
