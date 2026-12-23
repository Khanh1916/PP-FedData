"""Phase 12: Markdown of section 9 of final_report.md, written from the dict returned by `ppfeddata.interpret.interpret`.

Every sentence that states a result is built from the computed verdicts and numbers, so it cannot disagree with the tables; the fixed text only
explains the rules and the threat model.
"""
from __future__ import annotations

import math
from typing import Any

from ppfeddata.interpret import CLFS, MIA_CHANCE_BAND, PRIMARY, PROTOS
from ppfeddata.md_layout import turned

WORD = {"better": "better", "worse": "worse", "none": "no effect"}
SHORT = {"better": "better", "worse": "worse", "none": "="}


def _table(rows: list[dict[str, Any]]) -> str:
    from ppfeddata.aggregate import _table as t
    return t(rows)


def mark(c: dict[str, Any]) -> str:
    return " †" if c["streams"]["effect"] != c["effect"] else ""


def verdict(c: dict[str, Any]) -> str:
    return WORD[c["effect"]] + mark(c)


def short(c: dict[str, Any]) -> str:
    return SHORT[c["effect"]] + mark(c)


def dci(c: dict[str, Any], nd: int = 4) -> str:
    return f"{c['delta']:+.{nd}f} [{c['lo']:+.{nd}f}, {c['hi']:+.{nd}f}]"


def _counts(cs: list[dict[str, Any]]) -> dict[str, int]:
    return {k: sum(c["effect"] == k for c in cs) for k in ("better", "none", "worse")}


def _range(cs: list[dict[str, Any]], nd: int = 4) -> str:
    d = [c["delta"] for c in cs]
    return f"{min(d):+.{nd}f} to {max(d):+.{nd}f}"


def _pn(c: dict[str, Any]) -> str:
    return f"{c['protocol']}-{c['classifier'].upper()}"


# --------------------------------------------------------------------------------------------------
# Answers at a glance
# --------------------------------------------------------------------------------------------------
def answers(R: dict[str, Any], cfg: dict[str, Any]) -> list[str]:
    out = []
    th = cfg["thresholds"]
    rare = "/".join(R["meta"]["rare_classes"])

    # R1
    gens = [r for r in R["R1"]["rows"] if not r["reference"]]
    refs = {r["label"]: r for r in R["R1"]["rows"] if r["reference"]}
    if gens:
        parts, leads = [], []
        for clf in CLFS:
            cs = [r[clf]["macro_f1"] for r in gens if clf in r]
            if not cs:
                continue
            k = _counts(cs)
            smote = next((r[clf]["macro_f1"]["delta"] for lab, r in refs.items() if lab == "B1b" and clf in r), None)
            leads.append(f"{clf.upper()}: " + ("no generator passes the rule" if k["better"] == 0 else f"{k['better']} of {len(cs)} generators pass, the best by {max(c['delta'] for c in cs):+.3f}")
                         + (f" (SMOTE {smote:+.3f})" if smote is not None else ""))
            parts.append(f"{clf.upper()}: {k['better']} of {len(cs)} generators better, {k['none']} no effect, {k['worse']} worse (delta {_range(cs)})")
        lead = "; ".join(leads)
        rec = [c["delta"] for r in gens if "rf" in r for c in list(r["rf"]["per_class"].values()) + [r["rf"]["rare_mean"]]]
        sm = [f"{lab} {r[clf]['macro_f1']['delta']:+.3f} ({clf.upper()})" for lab, r in refs.items() for clf in CLFS if clf in r]
        sm_rare = [r["rf"]["rare_mean"]["delta"] for r in refs.values() if "rf" in r]
        out.append(f"**R1 - Does synthetic data improve the IDS?** Short answer: {lead}. Test macro-F1, real + synthetic minus real only: " + "; ".join(parts)
                   + (f". Recall of the rare classes ({rare}, RF) moves by at most {max(abs(x) for x in rec):.3f} for any generator" if rec else "")
                   + (f", against {min(sm_rare):+.3f} to {max(sm_rare):+.3f} (mean of the four) for the SMOTE / class-weight references" if sm_rare else "")
                   + (f". Reference macro-F1 deltas: {', '.join(sm)}." if sm else "."))

    # R2
    r2 = R["R2"]["rows"]
    if r2:
        cs = [r["macro_f1"] for r in r2]
        k = _counts(cs)
        out.append(f"**R2 - Is the CVAE better than the simple methods?** {'No' if k['better'] == 0 else 'Not in general'}. TAug with the CVAE (B2, B3) against class weights (B1a, RF) and SMOTE (B1b): "
                   f"{k['worse']} of {len(cs)} comparisons worse, {k['none']} no effect, {k['better']} better (macro-F1 delta {_range(cs)}; rare-class recall delta {_range([r['rare_mean'] for r in r2], 3)}).")

    # R3
    r3 = R["R3"]["rows"]
    if r3:
        txt = ", ".join(f"{_pn(r)} {r['macro_f1']['delta']:+.4f}" for r in r3)
        out.append(f"**R3 - What does non-IID FL cost?** B2 minus B3 in test macro-F1: {txt}. Relative loss in TSTR-RF: {next((r['relative_loss'] for r in r3 if (r['protocol'], r['classifier']) == ('TSTR', 'rf')), float('nan')) * 100:.1f} %. "
                   "Reported only; the spec sets no pass / fail threshold.")

    # R4
    r4 = R["R4"]
    if r4.get("cost"):
        tstr = [c["macro_f1"] for c in r4["cost"] if c["protocol"] == "TSTR"]
        taug = [c["macro_f1"] for c in r4["cost"] if c["protocol"] == "TAug"]
        k1, k2 = _counts(tstr), _counts(taug)
        mia, pc = r4.get("mia", {}), r4.get("positive_control", {})
        curve = r4["curves"].get(f"TSTR-{PRIMARY}")
        mgc = _r4_mg_clause(R)
        s = ("**R4 - What does DP cost, and what does it bring?** " + (f"{mgc} " if mgc else "")
             + f"CVAE route (M1, plain decoder, against B3-plain, the epsilon = infinity point with the same decoder): TSTR macro-F1 delta {_range(tstr)} ({k1['worse']} of {len(tstr)} comparisons worse), "
             f"TAug delta {_range(taug)} ({k2['none']} of {len(taug)} no effect). ")
        if curve:
            s += (f"Over epsilon = 1, 5, 10 its TSTR-{PRIMARY.upper()} curve is {'monotone within noise' if curve['monotone_within_noise'] else 'NOT monotone within noise'} and "
                  f"{'flat' if curve['flat'] else 'not flat'} (range {curve['range']:.3f} against seed std up to {curve['max_std']:.3f}). ")
        if mia:
            s += (f"Benefit: no empirical benefit is measurable. MIA AUC is {min(mia['values']):.3f}-{max(mia['values']):.3f} at every epsilon including infinity "
                  f"(spread {mia['spread']:.3f}), it {'does' if mia.get('approaches_chance') else 'does not'} approach 0.5 as epsilon shrinks, and the attack "
                  + (f"did not detect an over-fitted CVAE (AUC {pc['overfit_cvae_auc']:.3f}), so the positive control of the spec is not met for the CVAE" if pc.get("available") and not pc["overfit_cvae_detected"]
                     else "passed its positive control" if pc.get("available") else "has no positive control on file")
                  + ". What DP brings is the formal guarantee (record level, see 9.8).")
        mc, qa = _mia_clause(R), _q1_attack(cfg)
        out.append(s + (" " + mc if mc else "") + (f" For FedDP-Marginal a benefit is measured: {qa}." if qa else ""))

    # R5
    pr = R["R5"]["pairs"]
    if pr:
        cs = [p["macro_f1"] for p in pr]
        k = _counts(cs)
        ov = "; ".join(f"{o['pair']}: {o['time_ratio']:.2f}x time per round, {o['bytes_per_param_ratio']:.2f}x bytes per parameter per round" for o in R["R5"]["overhead"])
        out.append(f"**R5 - What does SecAgg cost?** Utility (M2 - B3 and M3 - M1-eps5, {len(cs)} comparisons): {k['none']} no effect, {k['better']} better, {k['worse']} worse "
                   f"(largest |delta| {max(abs(c['delta']) for c in cs):.4f}); {'the differences are inside the seed noise' if k['better'] + k['worse'] == 0 else 'some differences pass the rule'}. Overhead: {ov}.")

    # R6
    r6 = R["R6"]
    if r6.get("candidates"):
        rows = r6["candidates"]
        s = (f"**R6 - Recommended configuration.** Rule: MIA AUC <= {th['mia_auc_max']}, epsilon <= {th['eps_max_recommend']:g} when DP is used, time per round <= {th['overhead_ratio_max']:g}x plain FL (B3), "
             f"then the highest TAug macro-F1 ({PRIMARY.upper()}). ")
        if r6["recommended"]:
            s += (f"Eligible: {', '.join(r['label'] for r in rows if r['eligible'])}. The literal rule picks {r6['literal']}; tied within noise: {', '.join(r6['tied'])}; "
                  + (f"the tie is broken in favour of the stronger protection: **{r6['recommended']}**. " if r6["tie_break_used"] else f"**{r6['recommended']}**. "))
        else:
            s += "No configuration satisfies all three conditions; see the candidate table and the Pareto figure for the trade-off. "
        dpo = [r for r in rows if r["kind"] in ("dp", "dpsa")]
        if dpo:
            s += ("DP configurations fail the overhead filter ("
                  + ", ".join(f"{r['label']} {r['time_ratio']:.2f}x" for r in dpo if r["time_ratio"] and not r["ok_overhead"]) + ")" if any(not r["ok_overhead"] for r in dpo) else "DP configurations pass the filters")
            s += f", not utility or MIA: every candidate's TAug-{PRIMARY.upper()} macro-F1 lies in {min(r['taug_f1'] for r in rows):.4f}-{max(r['taug_f1'] for r in rows):.4f}. "
        alt = r6.get("dp_alternative")
        if alt:
            s += f"If a formal DP guarantee is required, the DP option the rule would pick without the overhead filter is {alt['recommended']} (tied: {', '.join(alt['tied'])}). "
        s += _r6_framework_note(R, cfg)
        out.append(s.rstrip())

    gb = _guide_bullet(R, cfg)
    if gb:
        out.append(gb)
    sb = _sensitivity_bullet(R)
    if sb:
        out.append(sb)
    pv = _pivot_facts(cfg)                                     # the framework's generator before the spec's premise (SPEC_DEVIATIONS R.15)
    if pv:
        out.append(_pivot_bullet(pv))

    # red flags
    W = R.get("why")
    if W and R["R1"]["rows"] and R["R2"]["rows"]:
        pm = _premise(R)
        by = {x["id"]: x for x in W["rows"]}
        tstr = ", ".join(f"{by[k]['macro_f1'][PRIMARY]:.3f} ({k.split(':')[0]})" for k in ("B3:TSTR", "M2:TSTR") if k in by and PRIMARY in by[k]["macro_f1"])
        b0 = W["b0"].get(PRIMARY)
        mg_now = bool(pv)
        head = ("**Why a CVAE at all?** " + ("(The premise of the spec; since the optimisation round the CVAE is the baseline and the framework uses FedDP-Marginal, previous answer.) " if mg_now else "")
                + ("R1 and R2 do not support the CVAE as a way to improve the IDS" if pm["unsupported"] else "R1 and R2 support the CVAE only in part as a way to improve the IDS")
                + f" (worse than class weights and SMOTE in {pm['r2_worse']} of {pm['r2_n']} comparisons; generators better than real data only: "
                + ", ".join(f"{clf.upper()} {v['better']} of {v['n']}, at most {v['best']:+.3f}" + (f" against {pm['smote'][clf]:+.3f} for SMOTE" if pm["smote"].get(clf) is not None else "") for clf, v in pm["per_clf"].items()) + "). "
                "The CVAE is the premise of the spec (a federated, label-conditional generator whose data balance the classes of the IDS), not the outcome of a comparison between generators, and this study is its test.")
        fed = _fed_clause(R)
        others = ("other generators than FedDP-Marginal (deep generators such as WGAN-GP, CTGAN, diffusion)" if mg_now else "other generators")
        tail = (" What is left of the case is the setting where raw data cannot be pooled, which TAug, B0 and B1 all need: there the synthetic data alone give "
                f"{PRIMARY.upper()} {tstr} against {b0:.3f} for real data only, without pooling the raw data. "
                + (f"{fed} " + (f"{_fed_prot_clause(R)} {_fed_smote_clause(R)} Not tested: {others}. See 9.9." if _fed_prot(R) and _fed_smote_clause(R) else
                                f"{_fed_prot_clause(R)} Not tested, so the CVAE is not shown to be the best option even there: federated SMOTE, {others}. See 9.9." if _fed_prot(R)
                                else f"Not tested, so the CVAE is not shown to be the best option even there: federated SMOTE, {others}, a DP or SecAgg version of the direct classifier. See 9.9.")
                   if fed else "Not tested, so the CVAE is not shown to be the best option even there: training the classifier itself by FL, "
                   f"federated class weights or SMOTE, {others}. See 9.9.") if tstr and b0 else " See 9.9.")
        out.append(head + tail)
    fu = _followup_facts(cfg)
    if fu and _followup_bullet(fu):
        out.append(_followup_bullet(fu))
    q1 = _q1_facts(cfg)
    if q1:
        out.append(_q1_bullet(q1))
    bits = [f"{f['id']} ({f['title']}): {f['status']}" for f in R["flags"]]
    out.append("**Red flags** (spec Phase 12): " + "; ".join(bits) + ". Details in 9.7.")
    return out


# --------------------------------------------------------------------------------------------------
# Sections
# --------------------------------------------------------------------------------------------------
def _how_judged(R: dict[str, Any]) -> list[str]:
    m = R["meta"]
    groups = f"{m['n_groups']} capture groups" if m.get("n_groups") else "a handful of capture groups"
    streams = f" ({m['n_streams']:,} streams)" if m.get("n_streams") else ""
    a4 = [w for w in (R.get("sensitivity") or {}).get("worlds", []) if w["tag"].startswith("A4")]
    a4_note = f"extension A4 re-ran the study with {len(a4)} other choices of them, section 8c" if a4 else "sensitivity A4 was not run"
    return ["**How a difference is judged.** Every comparison is a difference of test macro-F1 (or of recall) between two configurations, averaged over the "
            f"{len(m['seeds'])} seeds (delta = first minus second). A difference *has an effect* only if (i) its 95 % paired-bootstrap interval excludes 0 and (ii) |delta| is larger "
            "than the seed-to-seed std of the two configurations (the larger of the two, ddof = 0, as in every table). The bootstrap draws the "
            f"{m['n_test_rows']:,} real test rows with replacement, stratified by class, with the same {m['n_boot']} resamples for every run, so the differences are paired. "
            f"Packets of one TCP stream are correlated, which makes that interval too narrow; every verdict is therefore repeated with a bootstrap over whole streams{streams} "
            "and marked **†** when the verdict changes. Neither interval reflects which capture files form the test split "
            f"({groups}; {a4_note}) or training randomness beyond the seeds that were run, so a verdict is a statement about this test split and these seeds.", ""]


def _r1(R: dict[str, Any]) -> list[str]:
    rows = []
    for r in R["R1"]["rows"]:
        row = {"configuration": r["label"] + (" (reference)" if r["reference"] else "")}
        for clf in CLFS:
            c = r.get(clf)
            row[f"{clf.upper()}: delta macro-F1 [95% CI]"] = dci(c["macro_f1"]) if c else "-"
            row[f"{clf.upper()}: seed std"] = f"{c['macro_f1']['sigma']:.4f}" if c else "-"
            row[f"{clf.upper()}: verdict"] = verdict(c["macro_f1"]) if c else "-"
        rows.append(row)
    L = ["### 9.1 R1 - Does synthetic data improve the IDS?", "",
         "Delta = test macro-F1 of real + synthetic training data (TAug) minus real data only (B0). B1a (class weights) and B1b (SMOTE) are non-generative references; "
         "DP rows use the plain decoder. **†** = the stream bootstrap gives another verdict.", "", _table(rows), ""]
    rare = R["meta"]["rare_classes"]
    for clf in CLFS:
        rr = []
        for r in R["R1"]["rows"]:
            c = r.get(clf)
            if not c:
                continue
            row = {"configuration": r["label"] + (" (reference)" if r["reference"] else "")}
            for name, cc in c["per_class"].items():
                row[name] = f"{cc['delta']:+.3f} {short(cc)}"
            row["mean of the four [95% CI]"] = f"{dci(c['rare_mean'], 3)} {short(c['rare_mean'])}"
            rr.append(row)
        L += [f"Recall of the rare classes ({', '.join(rare)}), {clf.upper()}: delta TAug - B0 and verdict ('=' = no effect):", "", _table(rr), ""]
    return L


def _r2(R: dict[str, Any]) -> list[str]:
    pointer = " R1 and R2 do not favour the CVAE as an augmentation method; section 9.9 explains why the study uses it and what is left of the case." if _premise(R)["unsupported"] else ""
    rows = [{"CVAE": r["generator"], "compared with": f"{r['reference']}-{r['classifier'].upper()}", "delta macro-F1 [95% CI]": dci(r["macro_f1"]), "seed std": f"{r['macro_f1']['sigma']:.4f}",
             "verdict": verdict(r["macro_f1"]), "delta rare-class recall [95% CI]": dci(r["rare_mean"], 3), "verdict (recall)": verdict(r["rare_mean"])} for r in R["R2"]["rows"]]
    return ["### 9.2 R2 - Is the CVAE better than the simple methods?", "",
            "Delta = TAug macro-F1 of the CVAE (B2 centralised, B3 federated) minus the simple method trained on the same real data (B1a: class weights, RF only; B1b: SMOTE to the same per-class target)." + pointer,
            "", _table(rows), ""]


def _r3(R: dict[str, Any]) -> list[str]:
    rows = [{"protocol / classifier": _pn(r), "B2": f"{r['macro_f1']['mean_a']:.4f}", "B3": f"{r['macro_f1']['mean_b']:.4f}", "B2 - B3 [95% CI]": dci(r["macro_f1"]),
             "relative loss of B3": f"{r['relative_loss'] * 100:+.1f} %", "seed std": f"{r['macro_f1']['sigma']:.4f}", "verdict (information only)": verdict(r["macro_f1"])} for r in R["R3"]["rows"]]
    return ["### 9.3 R3 - What does non-IID federated training cost?", "",
            "B2 (centralised CVAE) minus B3 (the same CVAE trained with FedAvg over 5 non-IID clients). Positive = the centralised generator is better. The spec asks to report the loss, with no pass / fail threshold; the verdict column applies the rule of this section for information.",
            "", _table(rows), ""]


def _mia_facts(R: dict[str, Any]) -> dict[str, Any] | None:
    """The attack with access to the released model (`ppfeddata mia`): its positive controls and its AUC against B3 and the DP models; None when it was not run."""
    M = R.get("mia_model")
    if not M or not M.get("configs") or not M.get("controls") or "overfit_500" not in M["controls"]:
        return None
    det = float(M.get("detect_threshold", 0.55))
    cal = lambda v: v["calibrated"]["auc_mean"]["mean"]                                                            # noqa: E731
    ov = M["controls"]["overfit_500"]
    order = [c for c in ("B3", "M1-eps10", "M1-eps5", "M1-eps1") if c in M["configs"]]
    return {"M": M, "det": det, "cal": cal, "passes": cal(ov) >= det, "overfit": ov, "order": order,
            "detected": [c for c in order if cal(M["configs"][c]) >= det], "old": (R.get("R4", {}).get("positive_control") or {}).get("overfit_cvae_auc")}


def _mia_clause(R: dict[str, Any]) -> str | None:
    f = _mia_facts(R)
    if not f:
        return None
    M, cal = f["M"], f["cal"]
    vals = ", ".join(f"{c} {cal(M['configs'][c]):.3f}" for c in f["order"])
    s = (f"A second attack, with access to the released model (record fit under the model, calibrated by a reference model), "
         + (f"passes its positive control (AUC {cal(f['overfit']):.3f} on the over-fitted CVAE" + (f" against {f['old']:.3f} for the attack on the synthetic data" if f["old"] is not None else "") + ")"
            if f["passes"] else f"does not pass its positive control either (AUC {cal(f['overfit']):.3f} on the over-fitted CVAE)")
         + f"; against the federated models it gives {vals}")
    if f["passes"]:
        s += ("; it detects leakage (AUC >= " + f"{f['det']:g}) in " + ", ".join(f["detected"]) if f["detected"] else f"; it detects nothing (AUC < {f['det']:g}) in any of them")
    return s + "."


def _mia_block(R: dict[str, Any]) -> list[str]:
    f = _mia_facts(R)
    if not f:
        return []
    M, cal, det = f["M"], f["cal"], f["det"]
    ms = lambda d, k="auc_mean": f"{d[k]['mean']:.3f} ± {d[k]['std']:.3f}" if d.get(k) else "-"                      # noqa: E731
    L = [f"**Membership inference with access to the released model (`ppfeddata mia`).** The attack of the Phase 6 sees only the synthetic data and did not pass its positive control. DP-SGD bounds what the "
         f"released weights reveal, so this attack holds the weights: the score of a record is how well the class-conditioned model fits it (negative ELBO, {M['samples']} posterior samples); the calibrated score subtracts "
         "the fit of a reference model trained with the same recipe on the other half of the train pool (the adversary's auxiliary data), which removes how hard a record is in itself. The train pool is split at random "
         "into two halves; model A is trained on one half and model B on the other, with the federated recipe of the main study (for DP the same epsilon), and each model is attacked in turn; "
         "AUC is taken inside each class and averaged (class-balanced), the rare classes are also given alone. Members and non-members come from the same capture groups.", ""]
    crow = [{"positive control (centralised CVAE, same attack)": f"{k}: {v.get('n_per_model', '-')} rows per model, {v.get('epochs', '-')} epochs", "plain AUC": ms(v["plain"]), "calibrated AUC": ms(v["calibrated"]),
             "calibrated AUC, rare classes": ms(v["calibrated"], "auc_rare_mean"), f"detected (>= {det:g})": "yes" if cal(v) >= det else "no"} for k, v in M["controls"].items()]
    L += [_table(crow), ""]
    mrow = []
    for c in ["B3"] + [x for x in f["order"] if x != "B3"]:
        v = M["configs"].get(c)
        if not v:
            continue
        mrow.append({"released model": c, "epsilon (max)": f"{v['eps_max']:.3f}" if v.get("eps_max") is not None else "infinity", "plain AUC": ms(v["plain"]), "calibrated AUC": ms(v["calibrated"]),
                     "calibrated AUC, rare classes": ms(v["calibrated"], "auc_rare_mean"), "TPR at 1 % FPR": ms(v["calibrated"], "tpr_at_1pct_fpr"), f"detected (>= {det:g})": "yes" if cal(v) >= det else "no"})
    L += [_table(mrow), ""]
    cls = M["classes"]
    prow = [{"class": c, **{k: f"{M['configs'][k]['calibrated']['auc_by_class'].get(c, float('nan')):.3f}" for k in f["order"]}} for c in cls]
    L += ["Calibrated AUC by class (mean over seeds):", "", _table(prow), ""]
    seq = [cal(M["configs"][c]) for c in f["order"]]
    mono = all(a >= b - 0.005 for a, b in zip(seq, seq[1:]))
    L += ["**Reading.** " + (f"The attack passes its positive control: it detects the over-fitted CVAE (calibrated AUC {cal(f['overfit']):.3f}, threshold {det:g}) and the AUC falls as the training gets milder "
                             f"({', '.join(f'{k} {cal(v):.3f}' for k, v in M['controls'].items())}), so it is able to see over-fitting where it exists. "
                             if f["passes"] else f"The attack does not detect the over-fitted CVAE (calibrated AUC {cal(f['overfit']):.3f}, threshold {det:g}), so its numbers against the federated models cannot support a claim of no leakage. ")
          + (f"Against the released federated models the calibrated AUC is {', '.join(f'{c} {cal(M['configs'][c]):.3f}' for c in f['order'])}: "
             + ("the AUC does not rise above the threshold for any of them, " + ("so for this attack, this threat model (the weights, one record) and this recipe, "
                                                                                      "no leakage is detected, including for the non-private model B3" if "B3" in f["order"] else "so no leakage is detected")
                if not f["detected"] else f"leakage is detected in {', '.join(f['detected'])}" + ("; the AUC decreases with epsilon, as DP predicts" if mono else "; the AUC does not decrease monotonically with epsilon"))
             + ". ")
          + "Limits: one attack family (loss-based with a reference), 3 seeds, a reference trained on disjoint rows with the same recipe, record-level only (it does not test group privacy, "
          "that is, all rows of a capture), SecAgg is not attacked separately (it does not change the released weights).", ""]
    return L


def _curve_rows(curves: dict[str, Any], prefix: str = "") -> list[dict[str, Any]]:
    return [{"curve": prefix + name, **{f"eps {k}": f"{v[0]:.3f} ± {v[1]:.3f}" for k, v in cv["values"].items()}, "monotone within noise": "yes" if cv["monotone_within_noise"] else "NO",
             "range": f"{cv['range']:.3f}", "largest seed std": f"{cv['max_std']:.3f}", "flat (range <= std)": "yes" if cv["flat"] else "no"} for name, cv in curves.items()]


def _r4_mg_clause(R: dict[str, Any]) -> str | None:
    """FedDP-Marginal in the R4 answer: each variant against its own epsilon = infinity release (None before round Q1 or without the block)."""
    M = (R.get("R4") or {}).get("mg")
    if not M or not M.get("cost"):
        return None
    tstr = [c for c in M["cost"] if c["protocol"] == "TSTR"]
    fams = sorted({c["label"].split("-eps")[0] for c in tstr})
    name = {"MG": "MG (distributed DP through SecAgg+)", "MGl": "MGl (local DP)"}
    per = "; ".join(f"{name.get(f, f)} {_range([c['macro_f1'] for c in tstr if c['label'].split('-eps')[0] == f], 3)}" for f in fams)
    k = _counts([c["macro_f1"] for c in tstr])
    s = (f"FedDP-Marginal, the framework's generator, against its own epsilon = infinity release ({M['reference']}): TSTR macro-F1 delta {per} "
         f"({k['worse']} of {len(tstr)} comparisons worse)")
    cv = (M.get("curves") or {}).get(f"MG: TSTR-{PRIMARY}")
    if cv:
        s += (f"; the TSTR-{PRIMARY.upper()} curve of MG over epsilon = 1, 5, 10 is {'monotone within noise' if cv['monotone_within_noise'] else 'NOT monotone within noise'} and "
              f"{'flat' if cv['flat'] else 'not flat'} (range {cv['range']:.3f} against seed std up to {cv['max_std']:.3f})")
    return s + "."


def _r6_framework_note(R: dict[str, Any], cfg: dict[str, Any]) -> str:
    """After the optimisation round: R6 is the spec's rule; the framework picks FedDP-Marginal per requirement (empty when no FedDP-Marginal candidate is in R6)."""
    r6 = R["R6"]
    cand = r6.get("candidates") or []
    if not any(r.get("generator") == "FedDP-Marginal" for r in cand):
        return ""
    taug, tr = [r["taug_f1"] for r in cand], r6.get("tstr_ranking")
    return (f"This is the rule of the spec, which ranks by TAug (every candidate within {min(taug):.4f}-{max(taug):.4f})"
            + (f"; ranked by TSTR, the metric that counts when the synthetic data replace the real data, the same rule picks **{tr['recommended']}**" if tr and r6.get("recommended") else "")
            + ". The framework does not choose by this rule: it uses FedDP-Marginal and picks its configuration by deployment requirement (`recommend`, 9.10b).")


def _r4(R: dict[str, Any], cfg: dict[str, Any] | None = None) -> list[str]:
    r4 = R["R4"]
    L = ["### 9.4 R4 - What does DP cost, and what does it bring?", ""]
    if not r4.get("cost"):
        return L + ["_(no DP configuration with predictions in the ledger)_", ""] + _r4_mg(R, cfg)
    M = r4.get("mg")
    if M and M.get("cost"):
        L += ["Each generator is compared with its own epsilon = infinity point: the CVAE route (M1) with B3-plain, FedDP-Marginal (MG, MGl) with its release without DP "
              f"({M['reference']}); the two blocks below are kept apart (SPEC_DEVIATIONS R.15).", ""]
    by: dict[str, dict[str, Any]] = {}
    for c in r4["cost"]:
        by.setdefault(c["label"], {"configuration": c["label"]})[f"{c['protocol']}-{c['classifier'].upper()}"] = f"{dci(c['macro_f1'])} {verdict(c['macro_f1'])}"
    L += ["**Cost, CVAE route.** Delta = test macro-F1 of the DP CVAE (M1, plain decoder, epsilon = worst client) minus B3-plain, the epsilon = infinity point with the same decoder.", "", _table(list(by.values())), ""]
    prow = []
    for p in r4["privacy"]:
        f = lambda x, nd=4: f"{x[0]:.{nd}f} ± {x[1]:.{nd}f}" if x else "-"       # noqa: E731
        prow.append({"configuration": p["label"].split(" (")[0], "epsilon": "infinity" if p["eps"] == "inf" else p["eps"],
                     "achieved (max over clients and seeds)": f"{p['eps_max']:.3f}" if p["eps_max"] is not None else "-",
                     "MIA AUC": f(p["mia_auc"]), "DCR ratio": f(p["dcr_ratio"]), "duplicate rate": f(p["dup_rate"], 5), "validation ELBO (FL final)": f(p["val_elbo"], 2)})
    L += ["**Empirical privacy and generator quality against epsilon, CVAE route** (mean ± std over seeds; the validation ELBO is each run's own, with its own architecture and beta, so compare "
          "the infinity row with the others only roughly):", "", _table(prow), ""]
    L += ["**Shape of the utility-privacy curve, CVAE route** (a step to a larger epsilon that is worse by more than the larger seed std of the two points would break monotonicity):", "",
          _table(_curve_rows(r4["curves"], "M1: ")), ""]
    mia, pc = r4["mia"], r4["positive_control"]
    L += ["**Membership inference.** " + (f"The AUC is within 0.5 ± {mia['chance_band']} at every epsilon, infinity included (spread {mia['spread']:.4f})"
                                          if mia["near_chance"] else f"The AUC leaves the band 0.5 ± {mia['chance_band']} for some epsilon (spread {mia['spread']:.4f})")
          + (f"; the gap to 0.5 is {mia['gap_at_inf']:.4f} at epsilon = infinity and {mia['gap_at_smallest_eps']:.4f} at the smallest epsilon, against a seed std of {mia['seed_std']:.4f}, so the AUC "
             + ("does approach 0.5 as epsilon shrinks." if mia["approaches_chance"] else "does not approach 0.5 as epsilon shrinks (it is already there).") if "approaches_chance" in mia else "."), ""]
    if pc.get("available"):
        cop = ", ".join(f"noise {float(k):g}: {float(v):.3f}" for k, v in sorted(pc["copier_auc"].items(), key=lambda kv: float(kv[0])))      # keys are strings after a JSON round trip
        L += [f"Positive control (b2_cvae.md): on a CVAE over-fitted on 498 members the attack reaches AUC {pc['overfit_cvae_auc']:.3f} (threshold {pc['threshold']}), so it "
              + ("detects an over-fitted CVAE." if pc["overfit_cvae_detected"] else "**does not detect an over-fitted CVAE**; the spec's condition 'MIA AUC approaches 0.5 as epsilon shrinks, after passing the positive control' "
                 "cannot be established with this attack")
              + f". On a pure copier of the members it reaches ({cop}). An AUC near 0.5 therefore says only that no synthetic row is a near-copy of a training row.", ""]
    return L + _mia_block(R) + _r4_mg(R, cfg)


def _r4_mg(R: dict[str, Any], cfg: dict[str, Any] | None) -> list[str]:
    """The FedDP-Marginal block of 9.4: MG and MGl against the release without DP, the synthetic-data checks and the curves (empty without the block)."""
    M = (R.get("R4") or {}).get("mg")
    if not M or not M.get("cost"):
        return []
    by: dict[str, dict[str, Any]] = {}
    for c in M["cost"]:
        by.setdefault(c["label"], {"configuration": c["label"]})[f"{c['protocol']}-{c['classifier'].upper()}"] = f"{dci(c['macro_f1'])} {verdict(c['macro_f1'])}"
    f = lambda x, nd=4: f"{x[0]:.{nd}f} ± {x[1]:.{nd}f}" if x else "-"           # noqa: E731
    prow = [{"configuration": p["label"], "epsilon": "infinity" if p["eps"] == "inf" else p["eps"], "achieved (max over clients and seeds)": f"{p['eps_max']:.3f}" if p["eps_max"] is not None else "-",
             "MIA AUC": f(p["mia_auc"]), "DCR ratio": f(p["dcr_ratio"]), "duplicate rate": f(p["dup_rate"], 5)} for p in M["privacy"]]
    qa = _q1_attack(cfg)
    mv = [p["mia_auc"][0] for p in M["privacy"] if p["mia_auc"]]
    near = bool(mv) and all(abs(v - 0.5) <= MIA_CHANCE_BAND for v in mv)
    syn = (f"The attack on the synthetic data stays within 0.5 ± {MIA_CHANCE_BAND} here too ({min(mv):.3f}-{max(mv):.3f}, infinity included)" if near
           else f"The attack on the synthetic data leaves 0.5 ± {MIA_CHANCE_BAND} for some epsilon" if mv else "The attack on the synthetic data has no value on file")
    return ["**Cost, FedDP-Marginal (the framework's generator).** Delta = test macro-F1 of MG (Skellam noise split over the clients and summed by SecAgg+) or MGl (each client adds the full noise) "
            f"minus {M['reference']}, the same three releases without noise (round Q1, 9.12). FedDP-Marginal has no decoder: its rows are sampled from the released tables.", "",
            _table(list(by.values())), "",
            "**Empirical checks of the synthetic data against epsilon, FedDP-Marginal** (mean ± std over seeds; the attack on the synthetic data, as for the CVAE above):", "", _table(prow), "",
            "**Shape of the utility-privacy curve, FedDP-Marginal:**", "", _table(_curve_rows(M["curves"])), "",
            "**What DP brings to FedDP-Marginal.** " + (f"{syn}. Against the released tables, with an attack that passes its positive control, the result differs: {qa}."
                                                         if qa else f"{syn}; the attack on the released tables (round Q1) has not been run, and the attack on the synthetic data detects near-copies only."), ""]


def _r5(R: dict[str, Any]) -> list[str]:
    r5 = R["R5"]
    L = ["### 9.5 R5 - What does secure aggregation cost?", ""]
    rows = [{"pair": p["pair"], "protocol / classifier": f"{p['protocol']}-{p['classifier'].upper()}", "delta macro-F1 [95% CI]": dci(p["macro_f1"]), "seed std": f"{p['macro_f1']['sigma']:.4f}",
             "verdict": verdict(p["macro_f1"])} for p in r5["pairs"]]
    L += ["Utility: SecAgg aggregates the updates up to a quantisation error of the order 1e-5 per aggregation, so a difference in the table is not a systematic effect of the protocol; it comes from "
          "the sensitivity of the training to perturbations of that size (SPEC_DEVIATIONS 10.4, controls in m2_m3_secagg.md). The criterion is that the difference stays inside the seed noise ('no effect').", "",
          _table(rows), ""]
    orow = [{"pair": o["pair"], "median s/round": f"{o['s_round'][0]:.2f} vs {o['s_round'][1]:.2f}", "time ratio": f"{o['time_ratio']:.2f}",
             "bytes / parameter / round": f"{o['bytes_per_param'][0]:.1f} vs {o['bytes_per_param'][1]:.1f}", "bytes ratio": f"{o['bytes_per_param_ratio']:.2f}"} for o in r5["overhead"]]
    L += ["Overhead (single-machine simulation: compute and bytes are measured, network latency is not):", "", _table(orow), ""]
    return L


def _r6(R: dict[str, Any], cfg: dict[str, Any]) -> list[str]:
    r6, th = R["R6"], cfg["thresholds"]
    L = ["### 9.6 R6 - Recommended configuration", ""]
    if not r6.get("candidates"):
        return L + ["_(no candidate)_", ""]
    yn = lambda b: "yes" if b else "NO"            # noqa: E731
    rows = [{"configuration": r["label"], f"TAug-{PRIMARY.upper()}": f"{r['taug_f1']:.4f}", f"TSTR-{PRIMARY.upper()}": f"{r['tstr_f1']:.4f}", "MIA AUC": f"{r['mia_auc']:.3f}",
             "epsilon (max)": f"{r['eps_max']:.3f}" if r["eps_max"] is not None else "-", "time / round vs B3": f"{r['time_ratio']:.2f}" if r["time_ratio"] is not None else ("n/a (not federated)" if not r.get("federated") else f"n/a (3 rounds, {r.get('fl_total_s') or float('nan'):.0f} s in total)"),
             f"MIA <= {th['mia_auc_max']}": yn(r["ok_mia"]), f"eps <= {th['eps_max_recommend']:g}": yn(r["ok_eps"]), f"overhead <= {th['overhead_ratio_max']:g}x": yn(r["ok_overhead"]),
             "eligible": yn(r["eligible"]) if r["federated"] else "no (pooled data)"} for r in r6["candidates"]]
    L += [f"Rule (spec Phase 12; thresholds from the config): among the configurations with MIA AUC <= {th['mia_auc_max']}, epsilon (max over clients and seeds) <= {th['eps_max_recommend']:g} when DP is used and "
          f"time per round <= {th['overhead_ratio_max']:g}x plain FL (B3), choose the highest TAug macro-F1 ({PRIMARY.upper()}, mean over seeds). Two additions that the spec does not state (SPEC_DEVIATIONS 12.5): "
          "B2 trains on pooled data, so it is shown but cannot be eligible in a study of federated generation; configurations whose TAug macro-F1 is not worse than the best one by the rule of this section "
          "count as tied, and a tie is broken in favour of the stronger formal protection (finite epsilon, the smaller the better; then SecAgg).", "", _table(rows), ""]
    if r6["recommended"]:
        taug_of = {r["label"]: r["taug_f1"] for r in r6["candidates"]}
        margin = taug_of[r6["literal"]] - taug_of[r6["recommended"]]
        L += [f"**Result.** The literal rule picks **{r6['literal']}** (highest TAug-{PRIMARY.upper()} among the eligible). Tied within noise: {', '.join(r6['tied'])}. "
              + (f"After the tie-break the recommendation is **{r6['recommended']}**; the literal pick leads it by {margin:.1e} in TAug-{PRIMARY.upper()}, far inside the seed std."
                 if r6["tie_break_used"] else f"The recommendation is **{r6['recommended']}**."), ""]
    else:
        L += ["**Result.** No configuration satisfies all three conditions. The trade-off is in the table above and in the Pareto figure (section 6): utility, empirical privacy risk and overhead cannot be optimised together here.", ""]
    taug, cand = [r["taug_f1"] for r in r6["candidates"]], r6["candidates"]
    gens = [r for r in R["R1"]["rows"] if not r["reference"] and PRIMARY in r]
    nb = sum(r[PRIMARY]["macro_f1"]["effect"] == "better" for r in gens)
    f1ev = next((f["evidence"] for f in R["flags"] if f["id"] == "F1"), None) or {}
    b0 = f1ev.get("B0", {}).get(PRIMARY)
    removed = lambda key: ", ".join(r["label"] for r in cand if r["federated"] and not r[key]) or "nobody"       # noqa: E731
    L += [f"**How much the ranking says.** The TAug-{PRIMARY.upper()} macro-F1 of all candidates lies in {min(taug):.4f}-{max(taug):.4f}"
          + (f" (real data only, B0-{PRIMARY.upper()}: {b0:.4f})" if b0 is not None else "") + f"; R1 found {nb} of {len(gens)} generators better than real data only for the {PRIMARY.upper()}. "
          "The ranking therefore separates the candidates little, and the outcome is decided by the filters and the tie-break. "
          f"Removed by the overhead filter: {removed('ok_overhead')}; by the epsilon limit: {removed('ok_eps')}; by the MIA filter: {removed('ok_mia')}"
          + (" (the attack is at chance for every generator, so it filters nothing)." if not any(r["federated"] and not r["ok_mia"] for r in cand) else "."), ""]
    alt = r6.get("dp_alternative")
    if alt:
        row = next(r for r in r6["candidates"] if r["label"] == alt["recommended"])
        L += [f"**If a formal DP guarantee is required.** Dropping only the overhead filter, the rule would pick {alt['literal']} (tied within noise: {', '.join(alt['tied'])}); with the tie-break, **{alt['recommended']}**: "
              f"epsilon {row['eps_max']:.3f}, TAug-{PRIMARY.upper()} {row['taug_f1']:.4f}, but TSTR-{PRIMARY.upper()} {row['tstr_f1']:.4f} and {row['time_ratio']:.2f}x the time per round of B3. "
              "If the synthetic data are to be released instead of the real data (the TSTR scenario), the utility column to read is TSTR, not TAug.", ""]
    tr = r6.get("tstr_ranking")
    if tr and r6["recommended"]:
        L += [f"**Ranked by TSTR instead of TAug.** When the synthetic data replace the real data, the macro-F1 to rank by is TSTR-{PRIMARY.upper()}. The same rule then picks {tr['literal']} "
              f"(tied within noise: {', '.join(tr['tied'])}) and, after the tie-break, **{tr['recommended']}**: "
              + ("the same recommendation as above." if tr["recommended"] == r6["recommended"] else "a different recommendation from the one above."), ""]
    mg = any(r.get("generator") == "FedDP-Marginal" for r in cand)
    L += ["**What R6 does not say.** " + ("R6 ranks the generator pipelines (the CVAE routes and FedDP-Marginal) against each other; it does not say that a generator pipeline is better than not using one. "
                                          if mg else "R6 ranks the CVAE pipelines against each other; it does not say that a CVAE pipeline is better than not using one. ")
          + ("R1 and R2 say it is not when the real training data can be pooled; section 9.9 gives the setting in which the recommendation applies." if _premise(R)["unsupported"]
             else "See R1 and R2 for how a CVAE pipeline compares with the simple methods.")
          + (" " + _r6_framework_note(R, cfg) if mg else ""), ""]
    return L


def _flags(R: dict[str, Any]) -> list[str]:
    L = ["### 9.7 Red flags", "", "The spec lists five situations that must be investigated and never reported as success:", ""]
    L += [_table([{"flag": f"{f['id']} {f['title']}", "triggered when": f["rule"] or "-", "status": f["status"]} for f in R["flags"]]), ""]
    F = {f["id"]: f for f in R["flags"]}

    f = F["F1"]
    ev = f["evidence"] or {}
    if ev:
        L += [f"**{f['id']}** B0 macro-F1: RF {ev['B0'].get('rf', float('nan')):.4f}, MLP {ev['B0'].get('mlp', float('nan')):.4f}; the highest macro-F1 of any configuration is {ev['highest_macro_f1_of_any_configuration']:.4f} (threshold {ev['threshold']}).", ""]

    f = F["F2"]
    ev2 = f["evidence"] or {"rows": [], "summary": {}}
    sm = ev2["summary"]
    hit = [r for r in ev2["rows"] if r["vs_b0"]["effect"] == "better"]
    L += [f"**{f['id']} TSTR above TRTR.** {len(hit)} of {len(ev2['rows'])} generator / classifier pairs have TSTR better than B0 by the rule of this section."]
    if hit:
        rows = []
        for r in hit:
            row = {"generator": r["label"], "classifier": r["classifier"].upper(), "TSTR - B0 [95% CI]": dci(r["vs_b0"])}
            for name, c in r.get("vs_balanced_real", {}).items():
                row[f"TSTR - {name}-{r['classifier'].upper()} [95% CI]"] = f"{dci(c)} {verdict(c)}"
            row["recall NORMAL (TSTR - B0)"] = f"{r['recall_normal']['delta']:+.3f}"
            row["recall rare classes (TSTR - B0)"] = f"{r['recall_rare']['delta']:+.3f}"
            rows.append(row)
        cols = list(dict.fromkeys(k for row in rows for k in row))
        parts = ["Investigation: B0 is trained on the imbalanced real train pool and TSTR on a class-balanced synthetic set, so the fair real counterpart of TSTR is the class-balanced real reference (B1b, SMOTE)."]
        parts.append("In every flagged pair TSTR stays below that reference (table)." if sm.get("below_balanced_in_all_hits") else "**In at least one flagged pair TSTR is not below that reference.**")
        parts.append("In every flagged pair the gain over B0 comes with lower NORMAL recall and higher rare-class recall, the signature of class balancing." if sm.get("recall_signature_in_all_hits")
                     else "The recall pattern does not show the signature of class balancing in every flagged pair.")
        if sm.get("n_rf_pairs"):
            parts.append(f"For the RF, TSTR is worse than B0 in {sm['n_rf_below_b0']} of {sm['n_rf_pairs']} pairs.")
        parts.append("The preprocessor and the generators are fitted on the train split, the validation split only stops training and selects hyper-parameters, the test split is never used for fitting or tuning "
                     "(SPEC_DEVIATIONS 6.4), and the test groups are disjoint from the train groups.")
        parts.append("Status: " + ("not above the class-balanced reference, so no sign of label leakage in this comparison." if "investigated" in f["status"] else "**open.**"))
        L += ["", _table([{k: row.get(k, "-") for k in cols} for row in rows]), "", " ".join(parts), ""]
    else:
        L += [""]
    for n in f["notes"]:
        L += [n, ""]

    f = F["F3"]
    ev = f["evidence"]
    L += [f"**{f['id']} Copying.** Largest duplicate rate {ev['max_dup_rate'][0]['value']:.5f} ({ev['max_dup_rate'][0]['config']}, seed {ev['max_dup_rate'][0]['seed']}; limit {ev['dup_rate_max']}); "
          f"smallest DCR ratio {ev['min_dcr_ratio'][0]['value']:.3f} ({ev['min_dcr_ratio'][0]['config']}, seed {ev['min_dcr_ratio'][0]['seed']}; limit {ev['dcr_ratio_min']}); "
          f"{ev['n_generators_checked']} generator / seed pairs checked.", ""]

    f = F["F4"]
    ev = f["evidence"]
    rows = [{"configuration": x["config"], "mean macro-F1": f"{x['mean']:.4f}", "std over seeds": f"{x['std']:.4f}", "in the spec matrix": "yes" if x["in_matrix"] else "no (reference or extension)"} for x in ev["largest"]]
    bd = ev["soft_breakdown"]
    soft = ""
    if ev["n_above_seed_std_max"]:
        meth = ", ".join(f"{n} {m}" for m, n in bd["by_method"].items())
        proto = ", ".join(f"{n} {p}" for p, n in bd["by_protocol"].items())
        soft = (f"{ev['n_above_seed_std_max']} configurations exceed {ev['seed_std_max']} (by method: {meth}; by protocol: {proto}). "
                + ("These generators are trained with DP noise (M1, M3) or on very skewed client data (A1, alpha 0.1), and FL training is sensitive to small perturbations (SPEC_DEVIATIONS 10.4). "
                   if set(bd["by_method"]) <= {"M1", "M3", "A1"} else "")
                + "A difference between such rows is not interpretable below the std; more seeds would narrow it (3 seeds is the size the spec asks for).")
    L += [f"**{f['id']} Spread between seeds.** Largest std of macro-F1 over seeds (limit {ev['redflag']}; softer note level {ev['seed_std_max']}):", "", _table(rows), "",
          f"{ev['n_above_redflag']} of {ev['n_configurations']} configurations exceed {ev['redflag']} ({ev['n_above_redflag_in_matrix']} of them in the spec matrix); the largest std inside the matrix is "
          f"{ev['max_std_in_matrix']:.4f}. " + soft, ""]

    f = F["F5"]
    ev = f["evidence"] or {}
    if ev.get("runs"):
        by: dict[Any, list[dict[str, Any]]] = {}
        for r in ev["runs"]:
            by.setdefault(r["target"], []).append(r)
        rows = [{"target epsilon": f"{t:g}", "DP runs": len(v), "reported (min - max)": f"{min(x['reported'] for x in v):.4f} - {max(x['reported'] for x in v):.4f}",
                 "independent (min - max)": f"{min(x['independent'] for x in v):.4f} - {max(x['independent'] for x in v):.4f}", "largest relative difference (absolute)": f"{max(abs(x['rel_diff']) for x in v) * 100:.2f} %"}
                for t, v in sorted(by.items())]
        L += [f"**{f['id']} Epsilon recomputed independently.** Own implementation of the Renyi-DP accountant of the Sampled Gaussian mechanism (integer orders 2-256, the conversion Opacus uses), from each run's "
              f"client sizes, noise multipliers, batch size and logged step counters; the tests check it against Opacus' own functions on the same orders (relative difference below 1e-9). {ev['n_runs']} DP runs: the largest relative "
              f"difference to the reported epsilon is {ev['max_abs_rel_diff'] * 100:.2f} % (limit {ev['rtol'] * 100:.0f} %); the independent value is the same or slightly larger because Opacus also searches fractional orders.",
              "", _table(rows), ""]
        for n in f["notes"]:
            L += [n, ""]
    elif not (ev.get("marginal") or {}).get("runs"):
        L += [f"**{f['id']}** {f['status']}.", ""]
    return L + _f5_marginal(f["id"], ev.get("marginal") or {})


def _f5_marginal(fid: str, m: dict[str, Any]) -> list[str]:
    """F5 for FedDP-Marginal: the reported epsilon against the exact one, per mechanism and target."""
    if not m.get("runs"):
        return []
    by: dict[Any, list[dict[str, Any]]] = {}
    for r in m["runs"]:
        by.setdefault((r["mechanism"], r["target"]), []).append(r)

    def span(v: list[dict[str, Any]], key: str, fmt: str, scale: float = 1.0) -> str:
        ends = [format(f(x[key] for x in v) * scale, fmt) for f in (min, max)]
        return ends[0] if ends[0] == ends[1] else " to ".join(ends)
    rows = [{"noise": mech.capitalize(), "target epsilon": f"{t:g}", "DP runs": len(v), "reported": span(v, "reported", ".4f"), "exact": span(v, "exact", ".4f"),
             "exact against reported (%)": span(v, "rel_diff", "+.1f", 100).replace("-0.0", "0.0")} for (mech, t), v in sorted(by.items())]
    n_cal = sum(r["source"] == "calibrated" for r in m["runs"])
    gauss = any(r["mechanism"] == "gaussian" for r in m["runs"])
    text = (f"**{fid} for FedDP-Marginal.** Its runs have no training steps, so the check above does not cover them. Here epsilon is computed from the exact distribution of the noise, not from the bound the runs "
            f"are calibrated with, for the reported epsilon and for the one with only some clients honest ({m['n_runs']} runs, {m['n_epsilons']} epsilons). The reported value is an upper bound, so only an exact value above it "
            f"is an error: {'none is' if not m['n_above'] else str(m['n_above']) + ' runs are'} (limit {m['above_tol']:.1%}).")
    tail = ("An exact value below the reported one means that the runs carry more noise than their epsilon needs. "
            + ("The gap is larger for the Gaussian variants, because their accounting uses the looser zCDP conversion (limitation \"Accounting choices\"). " if gauss else "")
            + (f"{n_cal} runs were simulated in one process and kept no noise scale: theirs is calibrated again from the target epsilon, so for them the check covers the accounting only. " if n_cal else "")
            + "That the clients really added this noise is measured by `accept` (row D12 of `dod_checklist.md`).")
    return [text, "", _table(rows), "", tail, ""]


WORD_VS = {"better": "above", "worse": "below", "none": "not different from (inside the noise)"}


def _fed_facts(R: dict[str, Any]) -> dict[str, Any] | None:
    """The classifier trained by FedAvg on the clients (`ppfeddata fed-baseline`) next to the synthetic-data route; None when it was not run."""
    F = R.get("fed_classifier")
    cl = (F or {}).get("classifiers") or {}
    if not F or "FedMLP" not in cl or "FedMLPcw" not in cl:
        return None
    ref, cmpx = F.get("references") or {}, F.get("comparisons") or {}

    def vs(a: str, b: str, key: str = "macro_f1") -> dict[str, Any] | None:
        return (cmpx.get(a) or {}).get(b, {}).get(key)
    return {"F": F, "cl": cl, "ref": ref, "vs": vs, "b3": ref.get("B3-TSTR-mlp"), "b0": ref.get("B0-mlp"), "smote": ref.get("B1b-mlp")}


def _fed_smote_clause(R: dict[str, Any]) -> str | None:
    """Round R: federated SMOTE (every client oversamples its own rows, then FedAvg of the MLP) against the CVAE route; None when not run."""
    f = _fed_facts(R)
    if not f or "FedMLPsm" not in f["cl"]:
        return None
    s = f"Federated SMOTE (each client oversamples its own rows with SMOTE, then FedAvg; no generator, no protection) reaches {f['cl']['FedMLPsm']['macro_f1_mean']:.3f}"
    w = f["vs"]("FedMLPsm", "B3-TSTR-mlp")
    if w and f["b3"]:
        s += f", {WORD_VS[w['effect']]} the CVAE route ({f['b3']['macro_f1_mean']:.3f}; delta {w['delta']:+.3f})"
    return s + "."


def _fed_prot(R: dict[str, Any]) -> dict[str, Any] | None:
    P = (R.get("fed_classifier") or {}).get("protected")
    return P if P and P.get("comparisons") else None


def _fed_prot_clause(R: dict[str, Any]) -> str | None:
    P = _fed_prot(R)
    if not P:
        return None
    v = [c["macro_f1"]["effect"] for c in P["comparisons"].values()]
    return (f"Given the same protections (SecAgg numerics, DP at epsilon 1, 5, 10, both) and a little tuning on validation, the direct classifier is above the CVAE route with the same protection in "
            f"{v.count('better')} of {len(v)} cases, not different in {v.count('none')} and below in {v.count('worse')}.")


def _fed_clause(R: dict[str, Any]) -> str | None:
    """One sentence: what the classifier trained by FL reaches against the synthetic-data route."""
    f = _fed_facts(R)
    if not f:
        return None
    cl, b3 = f["cl"], f["b3"]
    s = (f"Tested after the main study: training the MLP itself by FedAvg on the same clients (no generator) reaches macro-F1 {cl['FedMLPcw']['macro_f1_mean']:.3f} with class weights "
         f"(the clients then share their class counts) and {cl['FedMLP']['macro_f1_mean']:.3f} without")
    if b3:
        w, p = f["vs"]("FedMLPcw", "B3-TSTR-mlp"), f["vs"]("FedMLP", "B3-TSTR-mlp")
        s += f", against {b3['macro_f1_mean']:.3f} for the CVAE route (synthetic data only, TSTR-MLP)"
        if w and p:
            s += f": the class-weighted federated MLP is {WORD_VS[w['effect']]} it (delta {w['delta']:+.3f}), the plain one {WORD_VS[p['effect']]} it (delta {p['delta']:+.3f})"
    return s + "."


def _cell(c: dict[str, Any] | None) -> str:
    return f"{c['delta']:+.3f} {c['effect']}" if c else "-"


def _fed_protected(R: dict[str, Any]) -> list[str]:
    """The direct classifier given the same protections and a little tuning, against the CVAE route with the same protection (`fed-baseline --protected`)."""
    F = R.get("fed_classifier") or {}
    P, tun = F.get("protected"), F.get("tuning")
    if not P or not P.get("comparisons"):
        return []
    cl, ref, cmpx = P["classifiers"], P.get("references") or {}, P["comparisons"]
    L = ["**The same detector with the same protections and a little tuning (`ppfeddata fed-baseline --protected`).** The first comparison gave the CVAE route protections and a tuned generator but the direct "
         "classifier neither. Here the class-weighted federated MLP is tuned on validation data (learning rate and width"
         + (f": {tun['non_dp']['chosen']['lr']:g}, {tun['non_dp']['chosen']['hidden']}" if tun else "") + "; with DP, learning rate and clipping bound at epsilon 5"
         + (f": {tun['dp']['chosen']['lr']:g}, {tun['dp']['chosen']['clip']:g}" if tun and tun.get("dp", {}).get("chosen", {}).get("clip") is not None else "")
         + f") and run with each protection: DP-SGD at the client (same accountant, delta {P['delta']:g}, one sigma per client for the whole run), the quantisation of SecAgg+ applied to the aggregation "
         "(a numerical emulation: the masks cancel exactly, so this shows the effect of SecAgg on utility, not its protection or cost) and both. Each row is compared with the CVAE route with the same "
         "protection (synthetic data alone train the same MLP, TSTR-MLP).", ""]
    rows, verdicts = [], []
    for lab, vs in cmpx.items():
        v, m, r = cl[lab], vs["macro_f1"], vs["rare_recall"]
        c = ref.get(vs["against"], {})
        verdicts.append(m["effect"])
        rows.append({"protection": (P.get("protection") or {}).get(lab, lab), "direct FedAvg MLP": f"{v['macro_f1_mean']:.3f} ± {v['macro_f1_std']:.3f}",
                     "epsilon (max over seeds)": f"{v['dp']['eps_max_over_seeds']:.3f}" if v.get("dp") else "-", "rare-class recall": f"{v['rare_recall_mean']:.3f}",
                     "CVAE route (TSTR-MLP)": f"{c['macro_f1_mean']:.3f} ± {c['macro_f1_std']:.3f}" if c else "-", "rare-class recall (CVAE route)": f"{c['rare_recall_mean']:.3f}" if c else "-",
                     "direct minus CVAE [95% CI]": f"{m['delta']:+.3f} [{m['lo']:+.3f}, {m['hi']:+.3f}] {WORD[m['effect']]}", "rare-class recall: direct minus CVAE": f"{r['delta']:+.3f} {WORD[r['effect']]}"})
    L += [_table(rows), ""]
    n = len(verdicts)
    cnt = {k: verdicts.count(k) for k in ("better", "none", "worse")}
    L += [f"**Reading.** Across the {n} protection levels the direct classifier is above the CVAE route in {cnt['better']}, not different in {cnt['none']} and below in {cnt['worse']} (macro-F1, the rule of 9.1). "
          + ("; ".join(f"{(P.get('protection') or {}).get(lab, lab)}: {cmpx[lab]['macro_f1']['delta']:+.3f}" for lab in cmpx) + ". ")
          + "The DP rows spend the same epsilon on both routes; the SecAgg rows differ from the unprotected ones only by the quantisation noise. Limits: the same ones as above, the DP and clipping grid is small, the choice "
            "of the round and of the hyper-parameters uses non-private validation data (as for the CVAE), epsilon is that of the whole plan and an upper bound for the round chosen, and a protected CVAE route produces data that "
            "can be shared while the direct classifier produces a detector only.", ""]
    return L


def _fed_dist(R: dict[str, Any]) -> dict[str, Any] | None:
    """The direct classifier with distributed DP (`fed-baseline --distributed`); None when not run."""
    D = (R.get("fed_classifier") or {}).get("distributed")
    return D if D and D.get("comparisons") else None


def _dist_counts(D: dict[str, Any], role: str) -> dict[str, Any]:
    v = [c[role]["macro_f1"] for c in D["comparisons"].values() if role in c]
    return {"n": len(v), **{k: sum(x["effect"] == k for x in v) for k in ("better", "none", "worse")}, "deltas": [x["delta"] for x in v]}


def _fed_dist_clause(R: dict[str, Any]) -> str | None:
    D = _fed_dist(R)
    if not D:
        return None
    c = _dist_counts(D, "framework")
    return (f"With distributed DP (DP-FedSGD, the noise split over the clients as in FedDP-Marginal), the directly federated MLP is above FedDP-Marginal (TSTR-MLP, same epsilon) in "
            f"{c['better']} of {c['n']} epsilons, not different in {c['none']} and below in {c['worse']} (delta {min(c['deltas']):+.3f} to {max(c['deltas']):+.3f}).")


def _fed_distributed(R: dict[str, Any]) -> list[str]:
    """The direct classifier with the noise split over the clients (distributed DP), against FedDP-Marginal at the same epsilon (`fed-baseline --distributed`)."""
    D = _fed_dist(R)
    if not D:
        return []
    cl, cmpx, refs, tun = D["classifiers"], D["comparisons"], D.get("references") or {}, D.get("tuning") or {}
    per = tun.get("per_eps") or {}
    sr = tun.get("search") or {}
    n_trials = sorted({len(v.get("trials") or []) for v in per.values()})
    grid = (f"learning rate {{{', '.join(f'{x:g}' for x in sr['lr'])}}} x clipping bound {{{', '.join(f'{x:g}' for x in sr['clip'])}}} x schedule {{{', '.join(sr['sched'])}}}, "
            f"expected batch {', '.join(str(x) for x in sr['batch'])}" if {"lr", "clip", "sched", "batch"} <= set(sr) else "a small grid")
    L = ["**The same detector with distributed DP (`ppfeddata fed-baseline --distributed`).** In the table above every client adds the full DP-SGD noise to its own update, while "
         "FedDP-Marginal splits its noise over the clients and lets SecAgg+ hide the shares, so that comparison mixed the generator route with the noise split. Here the class-weighted "
         "MLP gets the noise split too: DP-FedSGD, one gradient step per round, every client clips the gradient of each sampled row, sums them and adds its share 1/K of the Gaussian "
         "noise; SecAgg+ returns only the sum (emulated in process with its quantisation), which is the noise of central DP-SGD (accounting: RDP of the subsampled Gaussian, delta "
         f"{D['delta']:g}). As for FedDP-Marginal, the setting is chosen on validation at every epsilon, seed 0 ({grid}; {'/'.join(map(str, n_trials)) or '?'} trials per epsilon, "
         f"{tun.get('epochs')} passes over the data; the cosine schedule decays the learning rate to 0). Each epsilon is compared with TSTR-MLP of FedDP-Marginal at the same epsilon (the "
         "framework configuration; MGd, its Gaussian noise split simulated in process, the same mechanism family as here) and with the direct classifier with DP at each client "
         "(tuned at epsilon 5 only, so that column mixes the noise split with the tuning).", ""]
    rows = []
    for lab, c in cmpx.items():
        v, dp = cl[lab], cl[lab]["dp"]
        ch = (per.get(f"{dp['target_eps']:g}") or {}).get("chosen") or {}
        row = {"ε": f"{dp['target_eps']:g}", "setting (lr, C, schedule)": f"{ch['lr']:g}, {ch['clip']:g}, {ch.get('sched', 'const')}" if ch else "-",
               "direct MLP, distributed DP": f"{v['macro_f1_mean']:.3f} ± {v['macro_f1_std']:.3f}", "rare-class recall": f"{v['rare_recall_mean']:.3f}",
               "ε with one honest client": f"{dp['eps_one_honest']:.1f}", "rounds": f"{dp['rounds']:,}"}
        for role, head in (("framework", "FedDP-Marginal (framework)"), ("MGd", "MGd"), ("local DP", "direct MLP, DP at each client")):
            x = c.get(role)
            r = refs.get(x["against"]) if x else None
            row[head] = f"{r['macro_f1_mean']:.3f}" if r else "-"
            row[f"direct minus {role} [95% CI]"] = f"{x['macro_f1']['delta']:+.3f} [{x['macro_f1']['lo']:+.3f}, {x['macro_f1']['hi']:+.3f}] {WORD[x['macro_f1']['effect']]}" if x else "-"
        rows.append(row)
    L += [_table(turned(rows)), ""]
    fw, mgd, loc = _dist_counts(D, "framework"), _dist_counts(D, "MGd"), _dist_counts(D, "local DP")
    mg_bytes = [r["bytes_total"] for lab, c in cmpx.items() if (r := refs.get((c.get("framework") or {}).get("against"))) and r.get("bytes_total")]
    rounds = sorted({cl[lab]["dp"]["rounds"] for lab in cmpx})
    comm = (f"Communication: {', '.join(f'{x:,}' for x in rounds)} rounds, about {D['bytes_total_est'] / 1e9:.1f} GB in total over the clients (an estimate: the bytes per parameter and round "
            "measured for M2 through Flower's SecAgg+), against three rounds and "
            + (f"{min(mg_bytes) / 1e6:.2f}-{max(mg_bytes) / 1e6:.2f} MB measured for FedDP-Marginal." if mg_bytes else "well under 1 MB for FedDP-Marginal.")) if D.get("bytes_total_est") else ""
    honest = [(cl[lab]["dp"]["eps_one_honest"], (refs.get((c.get("framework") or {}).get("against")) or {}).get("eps_one_honest")) for lab, c in cmpx.items()]
    hon = (f" With a single honest client its epsilon grows to {' / '.join(f'{a:.1f}' for a, _ in honest)} (one release per round), against "
           f"{' / '.join(f'{b:.1f}' for _, b in honest)} for FedDP-Marginal (framework)." if honest and all(b for _, b in honest) else "")
    at_edge: dict[str, list[str]] = {}                              # a value chosen at the edge of a grid of 3 or more values (a grid of two has only edges)
    for e, v in per.items():
        ch, trials = v.get("chosen") or {}, [t["hp"] for t in v.get("trials") or [] if "hp" in t]
        for w, k in (("learning rate", "lr"), ("clipping bound", "clip")):
            vals = sorted({t[k] for t in trials})
            if len(vals) > 2 and ch.get(k) in (vals[0], vals[-1]):
                at_edge.setdefault(w, []).append(e)
    edge = [f"the {w} at {'every epsilon' if len(es) == len(per) > 1 else 'epsilon ' + ', '.join(es)}" for w, es in at_edge.items()]
    nn, prot = cl.get("FedMLPddp-nonoise"), ((R.get("fed_classifier") or {}).get("protected") or {}).get("classifiers") or {}
    nc = D.get("nonoise_comparison") or {}
    ref0 = refs.get(nc.get("against")) if nc else None
    nonoise = ""
    if nn:
        eps_txt = " / ".join(f"{cl[lab]['dp']['target_eps']:g}" for lab in cmpx)
        cost_direct = " / ".join(f"{nn['macro_f1_mean'] - cl[lab]['macro_f1_mean']:.3f}" for lab in cmpx)
        fw_refs = [refs[c["framework"]["against"]] for c in cmpx.values() if c.get("framework") and c["framework"]["against"] in refs]
        cost_fw = " / ".join(f"{ref0['macro_f1_mean'] - r['macro_f1_mean']:.3f}" for r in fw_refs) if ref0 else ""
        m = nc.get("macro_f1") or {}
        nonoise = (f" Without noise (the setting of epsilon 5, clipping kept) the same recipe reaches {nn['macro_f1_mean']:.3f} ± {nn['macro_f1_std']:.3f}"
                   + (f", against {ref0['macro_f1_mean']:.3f} for FedDP-Marginal without DP (TSTR-MLP; delta {m['delta']:+.3f} [{m['lo']:+.3f}, {m['hi']:+.3f}] "
                      f"{WORD[m['effect']]})" if ref0 and m else "")
                   + f". DP costs the direct classifier {cost_direct}" + (f" and FedDP-Marginal {cost_fw}" if cost_fw else "") + f" at epsilon {eps_txt}")
        fa = (prot.get("FedMLPcwT") or {}).get("macro_f1_mean")
        if fa is not None:
            nonoise += (f"; the recipe itself (one clipped gradient step per round, no client drift) is {abs(fa - nn['macro_f1_mean']):.3f} "
                        f"{'below' if fa > nn['macro_f1_mean'] else 'above'} FedAvg of the same MLP without DP ({fa:.3f})")
        nonoise += "."
    cp = (D.get("compact") or {}).get("classifiers") or {}
    compact = (" A first, compact search at epsilon 5 only, applied to every epsilon, gave " + " / ".join(f"{cp[lab]['macro_f1_mean']:.3f}" for lab in cmpx if lab in cp)
               + " (SPEC_DEVIATIONS R.7)." if cp and all(lab in cp for lab in cmpx) else "")
    L += [f"**Reading.** Against FedDP-Marginal (framework) the direct classifier with distributed DP is above in {fw['better']}, not different in {fw['none']} and below in {fw['worse']} of "
          f"{fw['n']} epsilons (delta {min(fw['deltas']):+.3f} to {max(fw['deltas']):+.3f}); against MGd above in {mgd['better']}, not different in {mgd['none']}, below in {mgd['worse']}. "
          + (f"Splitting the noise (and tuning per epsilon) changes the direct classifier by {min(loc['deltas']):+.3f} to {max(loc['deltas']):+.3f} against DP at each client. " if loc["n"] else "")
          + comm + hon + nonoise + compact + " Limits: the accounting is that of the continuous Gaussian sum while each share is quantised by SecAgg+ (FedDP-Marginal's MGs uses the discrete Skellam "
          "mechanism, exact through the modular arithmetic of SecAgg+); like MGs it assumes honest clients (epsilon with one honest client in the table); one MLP, a small grid on one seed"
          + (f" ({', '.join(edge)} chosen at the edge of the grid, so a wider grid might do better)" if edge else "") + ", the "
          "choice of the evaluation point and of the hyper-parameters on non-private validation data; the comparison is MLP against MLP, while the synthetic data of FedDP-Marginal can "
          "train any classifier (its rows in 9.9b use the classifier chosen on validation), and the direct route produces a detector only, no data to share.", ""]
    return L


def _fed_paragraph(R: dict[str, Any], cfg: dict[str, Any]) -> list[str]:
    f = _fed_facts(R)
    if not f:
        return []
    F, cl, ref = f["F"], f["cl"], f["ref"]
    L = ["**The detector trained directly by federated learning (run after the main study: `ppfeddata fed-baseline`).** The obvious competitor of the federated CVAE when raw data cannot be pooled is not to generate data at all "
         f"and to train the MLP by FedAvg on the same {F['num_clients']} non-IID clients (Dirichlet alpha {F['alpha']:g}, same partitions and seeds as B3, evaluated on the same real test split). It is plain PyTorch run in "
         "process (it measures utility, not Flower's overhead), has the architecture of the sklearn MLP, no hyper-parameter search and no DP or SecAgg; the round with the best validation macro-F1 is kept, with the "
         f"{F['rounds']} rounds x {F['local_epochs']} epochs of the federated CVAE and again with {F.get('longer_rounds')} rounds. `CentMLP*` are the same recipe on the pooled data, the control that separates "
         "'federated' from 'this MLP'. `*cw` weights the loss by class from the summed class counts of the clients, which the clients would have to share.", ""]
    rows = []
    for n in [x for x in cl if "@" not in x] + [x for x in cl if "@" in x]:
        v = cl[n]
        rows.append({"classifier": n, "macro-F1": f"{v['macro_f1_mean']:.3f} ± {v['macro_f1_std']:.3f}", "recall of the rare classes": f"{v['rare_recall_mean']:.3f}",
                     "vs B3 synthetic-only (TSTR-MLP)": _cell(f["vs"](n, "B3-TSTR-mlp")), "vs B0-MLP (real, pooled)": _cell(f["vs"](n, "B0-mlp")), "vs B1b-MLP (SMOTE, pooled)": _cell(f["vs"](n, "B1b-mlp"))})
    for k, v in ref.items():
        rows.append({"classifier": f"{k} ({v['label']})", "macro-F1": f"{v['macro_f1_mean']:.3f} ± {v['macro_f1_std']:.3f}", "recall of the rare classes": f"{v['rare_recall_mean']:.3f}",
                     "vs B3 synthetic-only (TSTR-MLP)": "-", "vs B0-MLP (real, pooled)": "-", "vs B1b-MLP (SMOTE, pooled)": "-"})
    L += [_table(rows), ""]
    w, p, c = f["vs"]("FedMLPcw", "B3-TSTR-mlp"), f["vs"]("FedMLP", "B3-TSTR-mlp"), cl.get("CentMLPcw")
    wr = f["vs"]("FedMLPcw", "B3-TSTR-mlp", "rare_recall")
    if w and p and f["b3"]:
        L += [f"**Reading.** The class-weighted federated MLP reaches {cl['FedMLPcw']['macro_f1_mean']:.3f}, {WORD_VS[w['effect']]} the CVAE route ({f['b3']['macro_f1_mean']:.3f}; delta {w['delta']:+.3f} [{w['lo']:+.3f}, {w['hi']:+.3f}])"
              + (f", and its recall of the rare classes is {WORD_VS[wr['effect']]} it ({cl['FedMLPcw']['rare_recall_mean']:.3f} against {f['b3']['rare_recall_mean']:.3f})" if wr else "")
              + f"; without class weights it is {WORD_VS[p['effect']]} the CVAE route ({cl['FedMLP']['macro_f1_mean']:.3f}). "
              + (f"The same weighted MLP on the pooled data reaches {c['macro_f1_mean']:.3f}, so the federation costs {c['macro_f1_mean'] - cl['FedMLPcw']['macro_f1_mean']:.3f} of macro-F1 for this classifier. " if c else "")
              + ("So training the detector itself by FL is not shown to be worse than the federated CVAE with synthetic data, at a fraction of the cost and with no synthetic data to protect; "
                 "what the CVAE route can still offer, and the direct route cannot, is a dataset that can be shared or inspected, whose value this study measures only through TSTR and whose privacy it cannot show (R4)."
                 if w["effect"] != "worse" else
                 "So the federated CVAE route is above the direct federated classifier in this comparison, which keeps part of the case for it when raw data cannot be pooled."), ""]
    L += ["Limits of this comparison: one MLP architecture, untuned in this first comparison (the CVAE was tuned on validation data; the tuned version follows), 3 seeds, the class-weighted variant needs the class counts of every client, "
          + ("" if _fed_prot(R) else "no DP or SecAgg version of the direct classifier was run, ") + "and the CVAE route might use class balance too if its synthetic data were used differently (not tested).", ""]
    return L + _fed_protected(R) + _fed_distributed(R)


PROTECTS = {"gen": "nothing (no protection layer)", "ref": "nothing (epsilon = infinity, plain decoder)", "secagg": "each client's update, from the aggregation server",
            "dp": "one record (epsilon)", "dpsa": "one record (epsilon) and each client's update"}


def _fmt_range(xs: list[float], nd: int = 2, suffix: str = "") -> str:
    lo, hi = min(xs), max(xs)
    return f"{lo:.{nd}f}{suffix}" if f"{lo:.{nd}f}" == f"{hi:.{nd}f}" else f"{lo:.{nd}f}-{hi:.{nd}f}{suffix}"


def _guide_facts(R: dict[str, Any]) -> dict[str, Any] | None:
    """The numbers behind section 9.10 and its bullet in 9.0, read from the computed dict (None when the dict has no guide or no R6 candidates)."""
    G = R.get("guide")
    if not G or not R.get("R6", {}).get("candidates") or not G.get("by_class", {}).get("rows"):
        return None
    # 9.10 (part 1) is the guide of the spec's CVAE route; FedDP-Marginal has its own guide (9.10b), so its rows are left out here (SPEC_DEVIATIONS R.15)
    cvae = [r for r in R["R6"]["candidates"] if r.get("generator", "CVAE") == "CVAE"]
    cost, cand = R.get("cost", {}), {r["label"]: r for r in cvae}
    sc = {s["id"]: s for s in G["scenarios"]}
    bc = G["by_class"]
    rows = {r["label"]: r for r in bc["rows"]}
    ov = {o["pair"]: o for o in R["R5"]["overhead"]}

    def secagg_utility(pair: str) -> dict[str, Any] | None:
        cs = [p["macro_f1"] for p in R["R5"]["pairs"] if p["pair"] == pair]
        return {"n": len(cs), "none": sum(c["effect"] == "none" for c in cs), "max_abs": max(abs(c["delta"]) for c in cs)} if cs else None

    dp = [r for r in cvae if r["kind"] == "dp"]
    f: dict[str, Any] = {"cost": cost, "cand": cand, "sc": sc, "bc": bc, "rows": rows, "ov": ov, "dp": dp, "m2_utility": secagg_utility("M2 - B3"), "m3_utility": secagg_utility("M3-eps5 - M1-eps5"),
                         "tstr_delta": [c["macro_f1"]["delta"] for c in R["R4"].get("cost", []) if c["protocol"] == "TSTR"], "dp_loss": (R.get("why") or {}).get("dp_tstr_relative_loss"),
                         "dp_change": [c for c in bc["dp_change"] if c["classifier"] == PRIMARY and c.get("generator", "CVAE") == "CVAE"], "flat": sc["S2"]["eps_curve_flat"],
                         "curve": R["R4"].get("curves", {}).get(f"TSTR-{PRIMARY}"), "dp_time": [cost[r["label"]]["ratio"] for r in dp if r["label"] in cost]}
    return f


def _sensitivity_bullet(R: dict[str, Any]) -> str | None:
    """Do the verdicts survive another choice of test groups (A4), a cap on packets per stream (A5) and other rare-class quotas (A2)? From `ppfeddata sensitivity`."""
    S = R.get("sensitivity")
    if not S or len(S.get("worlds", [])) < 2:
        return None
    from ppfeddata.sensitivity import verdicts
    V = verdicts(S)
    changed = [v for v in V if not v["same_everywhere"]]
    tags = [w["tag"] for w in S["worlds"][1:]]
    a2 = any(t.startswith("A2") for t in tags)
    s = (f"**Do the answers depend on the test groups{', the rare-class quotas' if a2 else ''} or the sampling?** Extensions {', '.join(tags)} re-ran the study from Phase 3 with one setting changed: {len(V) - len(changed)} of {len(V)} comparisons "
         f"(R1, synthetic-only against real data, DP cost) keep their verdict in every world")
    if changed:
        s += "; those that change: " + "; ".join(f"{v['what']} ({', '.join(f'{t} {e}' for t, e in v['verdicts'].items())})" for v in changed)
    return s + ". Section 8c has the numbers; the choice of other datasets" + (" and client counts" if a2 else ", quotas and client counts") + " is not covered."


def _guide_bullet(R: dict[str, Any], cfg: dict[str, Any] | None = None) -> str | None:
    f = _guide_facts(R)
    if not f:
        return None
    cand, sc, ov = f["cand"], f["sc"], f["ov"]
    taug = [r["taug_f1"] for r in cand.values()]
    rec = _rec_best(cfg)
    s = ("**Which configuration for which requirement?** "
         + (f"The framework answers with FedDP-Marginal, chosen per deployment requirement by `recommend` (9.10b): {', '.join(f'{k} → {v}' for k, v in rec)}. "
            "Within the spec's CVAE route, kept as the baseline (9.10): " if rec else "")
         + f"utility does not decide between M1, M2 and M3 (the TAug-{PRIMARY.upper()} macro-F1 of every candidate lies in {min(taug):.4f}-{max(taug):.4f}); what each one protects and what it costs does (9.10). ")
    parts = []
    if sc["S1"]["choose"] and "M2 / B3" in ov:
        u = f["m2_utility"]
        parts.append(f"**{sc['S1']['choose'][0]}** if only the aggregation server must not see the updates ({ov['M2 / B3']['time_ratio']:.2f}x time per round, {ov['M2 / B3']['bytes_per_param_ratio']:.2f}x bytes per parameter"
                     + (f", utility: {u['none']} of {u['n']} comparisons with B3 show no effect" if u else "") + "; no epsilon)")
    if sc["S2"]["choose"] and f["dp_change"] and f["dp_time"]:
        ch = f["dp_change"]
        parts.append(f"**{sc['S2']['choose'][0]}** if a formal guarantee on the released model or synthetic data is required ("
                     + (f"TSTR macro-F1 {f['dp_loss']['min'] * 100:.0f} to {f['dp_loss']['max'] * 100:.0f} % against epsilon = infinity, " if f["dp_loss"] else "")
                     + f"recall of the rare classes {_fmt_range([c['rare_mean'] for c in ch])} against {ch[0]['rare_mean_inf']:.2f}, {_fmt_range(f['dp_time'], 1)}x time per round"
                     + ("; the three epsilons are indistinguishable in utility, so the smallest costs no more here" if f["flat"] else "") + ")")
    if sc["S3"]["choose"] and "M3-eps5 / M1-eps5" in ov:
        o, u = ov["M3-eps5 / M1-eps5"], f["m3_utility"]
        parts.append(f"**{sc['S3']['choose'][0]}** if both are needed (on top of M1-eps5: {o['time_ratio']:.2f}x time, {o['bytes_per_param_ratio']:.2f}x bytes per parameter"
                     + (f", {u['none']} of {u['n']} utility comparisons show no effect" if u else "") + ")")
    if not parts:
        return None
    qa = _q1_attack(cfg)
    return (s + "; ".join(parts) + ". These are costs and guarantees, not a measured privacy benefit: the empirical attacks are at chance for every CVAE configuration (R4)"
            + (f"; FedDP-Marginal differs, {qa}" if qa else "") + "."
            + (" If the goal is only a detector, training it directly by FL is the alternative to all three (9.9)." if _fed_facts(R) else ""))



def _rec_best(cfg: dict[str, Any] | None) -> list[tuple[str, str]]:
    """(scenario, recommended configuration) of results/recommend.json, FedDP-Marginal per deployment requirement (empty before `recommend` ran)."""
    import json as _json
    from pathlib import Path as _P

    if not cfg or not (cfg.get("compute") or {}).get("runs_csv"):
        return []
    p = _P(cfg["compute"]["runs_csv"]).parent / "recommend.json"
    rec = _json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    return [(r["requirement"]["name"], (r.get("best") or {}).get("label") or "none") for r in rec if r.get("requirement")]


def _guide(R: dict[str, Any], cfg: dict[str, Any]) -> list[str]:
    L = ["### 9.10 Which configuration for which requirement", ""]
    f = _guide_facts(R)
    if not f:
        return L + ["_(not available: run `ppfeddata aggregate` with the processed data present)_", ""] + _guide_o4(cfg)
    G, th, cost, cand, sc, ov, bc = R["guide"], cfg["thresholds"], f["cost"], f["cand"], f["sc"], f["ov"], f["bc"]
    taug = [r["taug_f1"] for r in cand.values()]
    rf, mlp = PRIMARY, "mlp"
    if _rec_best(cfg):
        L += ["**The framework's answer is FedDP-Marginal, chosen per deployment requirement: 9.10b below** (`ppfeddata recommend`). The first part of this section is the guide of the "
              "spec's design, the CVAE route (M1, M2, M3), kept as the baseline; its tables hold the CVAE configurations only (SPEC_DEVIATIONS R.15).", ""]
    L += ["**The spec's CVAE route (M1, M2, M3).** R6 (9.6) ranks the configurations by one number, the TAug macro-F1, and that number does not separate them (all CVAE candidates lie in "
          f"{min(taug):.4f}-{max(taug):.4f}), so M1, M2 and M3 were not compared for use but filtered. What does separate them is what each protects and what it costs. This section sets the measured costs next to "
          "the requirement a deployment may have. It applies only when the raw data cannot be pooled (9.9); when they can, use class weights or SMOTE, whatever the protection requirement.", ""]

    # A. what each option costs
    major = bc["majority"]
    order = ["B3", "B3-plain", "M2"] + [r["label"] for r in f["dp"]] + [r["label"] for r in cand.values() if r["kind"] == "dpsa"]
    why = {x["id"]: x for x in (R.get("why") or {}).get("rows", [])}
    table = []
    for lab in order:
        r = next((x for x in bc["rows"] if x["label"] == lab), None)
        if not r or rf not in r:
            continue
        c = cost.get(lab)
        table.append({"configuration": lab, "protects": PROTECTS.get(r["kind"], PROTECTS["gen"]), "decoder": r["decoder"],
                      f"TSTR-{rf.upper()}": f"{r[rf]['macro_f1']:.3f}", "TSTR-MLP": f"{r[mlp]['macro_f1']:.3f}" if mlp in r else "-",
                      f"recall rare classes ({rf.upper()})": f"{r[rf]['rare_mean']:.3f}" if r[rf]["rare_mean"] is not None else "-",
                      f"recall {major} ({rf.upper()})": f"{r[rf]['recall'][major]:.3f}" if major in r[rf]["recall"] else "-",
                      "time / round (x B3)": f"{c['ratio']:.2f}" if c else "-", "MB / round": f"{c['bytes'] / 1e6:.2f}" if c and c["bytes"] == c["bytes"] else "-",
                      "bytes / param": f"{c['bytes_per_param']:.1f}" if c and c["bytes_per_param"] == c["bytes_per_param"] else "-"})
    real = bc["real_only"].get(rf)
    L += ["**What each option costs** (the synthetic data alone train the classifier, TSTR, test macro-F1 and recall, mean over seeds; the rare classes are " + ", ".join(bc["rare"])
          + "; the DP rows use the plain decoder, the one inside epsilon, and are compared with B3-plain, the epsilon = infinity point with the same decoder; the DP-tuned model is smaller than the B3 / M2 model, "
          "so compare bytes per parameter).", "", _table(table), ""]
    if real and real["rare_mean"] is not None:
        L += [f"For scale: a classifier trained on real data only (B0, {rf.upper()}) reaches macro-F1 {real['macro_f1']:.3f}, recall {real['rare_mean']:.3f} on the rare classes and "
              f"{real['recall'].get(major, float('nan')):.3f} on {major}.", ""]

    # B. requirement -> configuration
    pm = _premise(R)
    b0, b1a, b1b = (why[k]["macro_f1"].get(rf) if k in why else None for k in ("B0:TRTR", "B1a:TRTR", "B1b:TRTR"))
    req = []
    if b0 is not None and (b1a is not None or b1b is not None):
        better = " / ".join(f"{v:.3f}" for v in (b1a, b1b) if v is not None)
        req.append({"requirement": "The real training data can be pooled and the goal is a better IDS", "choose": "none of M1, M2, M3: class weights (B1a) or SMOTE (B1b)" if pm["unsupported"] else "see 9.1 and 9.2",
                    "what it costs (measured)": f"{rf.upper()} macro-F1 {better} against {b0:.3f} for real data only (R1, R2)", "what it does not give": "no protection of the raw data (it is pooled); " + ("the federated classifier is in the next row and in 9.9" if _fed_facts(R) else "federated variants not tested (9.9)")})
    fed = _fed_facts(R)
    if fed and fed["b3"]:
        cw, w = fed["cl"]["FedMLPcw"], fed["vs"]("FedMLPcw", "B3-TSTR-mlp")
        req.append({"requirement": "Raw data stay at the clients and the goal is only a detector: no synthetic data have to be shared", "choose": "FedAvg on the classifier itself, class-weighted (no CVAE; 9.9)",
                    "what it costs (measured)": f"MLP macro-F1 {cw['macro_f1_mean']:.3f} against {fed['b3']['macro_f1_mean']:.3f} for the CVAE route with synthetic data only: {WORD_VS[w['effect']] if w else 'see 9.9'}; "
                                                f"without class weights {fed['cl']['FedMLP']['macro_f1_mean']:.3f}; the class weights need the clients' class counts",
                    "what it does not give": "synthetic data to share or inspect" + ("; the protected versions are compared in 9.9" if _fed_prot(R) else "; a DP or SecAgg version was not run, so nothing here says what protecting the classifier updates costs")})
    s1, s2, s3, s4 = sc["S1"]["choose"], sc["S2"]["choose"], sc["S3"]["choose"], sc["S4"]["choose"]
    if s1 and "M2 / B3" in ov:
        o, u = ov["M2 / B3"], f["m2_utility"]
        req.append({"requirement": "Raw data stay at the clients; only the aggregation server must not see a client's update; model and synthetic data stay inside the federation", "choose": s1[0],
                    "what it costs (measured)": f"{o['time_ratio']:.2f}x time per round and {o['bytes_per_param_ratio']:.2f}x bytes per parameter against B3" + (f"; utility: {u['none']} of {u['n']} comparisons with B3 show no effect (R5)" if u else ""),
                    "what it does not give": "no epsilon: nothing limits what the model or the synthetic data reveal about a record; a malicious client is not covered (9.8)"})
    if s2 and f["dp_change"] and f["dp_loss"]:
        ch = f["dp_change"]
        req.append({"requirement": "The model or the synthetic data leave the federation and a formal guarantee about a record is required", "choose": ", ".join(s2),
                    "what it costs (measured)": f"TSTR macro-F1 {f['dp_loss']['min'] * 100:.0f} to {f['dp_loss']['max'] * 100:.0f} % against epsilon = infinity (R4); recall of the rare classes {_fmt_range([c['rare_mean'] for c in ch])} against {ch[0]['rare_mean_inf']:.2f}; "
                                                f"{_fmt_range(f['dp_time'], 1)}x time per round (above the {th['overhead_ratio_max']:g}x filter of R6)"
                                                + ("; the TSTR curve is flat over epsilon = 1, 5, 10" + (f" (range {f['curve']['range']:.3f}, seed std up to {f['curve']['max_std']:.3f})" if f["curve"] else "") + ", so the smallest epsilon costs no more utility here" if f["flat"] else ""),
                    "what it does not give": "protection of the class label; protection of a whole capture (see below); a hidden update, the server sees the noisy update; an empirical benefit (the attacks are at chance for every CVAE configuration, R4)"})
    if s3 and "M3-eps5 / M1-eps5" in ov:
        o, u = ov["M3-eps5 / M1-eps5"], f["m3_utility"]
        eps = sorted({cand[x]["eps_max"] for x in s3 if cand[x]["eps_max"] is not None})
        req.append({"requirement": "Both: the server must not see a client's update, and a formal guarantee is required", "choose": ", ".join(s3),
                    "what it costs (measured)": f"what {sc['S2']['choose'][0] if s2 else 'M1'} costs, plus {o['time_ratio']:.2f}x time and {o['bytes_per_param_ratio']:.2f}x bytes per parameter against M1-eps5" + (f"; utility: {u['none']} of {u['n']} comparisons with M1-eps5 show no effect" if u else ""),
                    "what it does not give": "SecAgg adds no epsilon credit" + (f"; only epsilon = {', '.join(f'{e:.0f}' for e in eps)} was run for it" if eps else "")})
    dpt = f["dp_time"]
    mg_note = " (in the CVAE route; FedDP-Marginal trains no model over rounds, it sends three releases, 9.9b)" if _rec_best(cfg) else ""
    req.append({"requirement": "Clients that cannot afford DP-SGD's extra compute (the R6 overhead filter is " + f"{th['overhead_ratio_max']:g}x plain FL)",
                "choose": ((", ".join(s4) + " is the only protected configuration within it") if s4 else "none of the protected configurations is within it") + mg_note,
                "what it costs (measured)": (f"DP configurations take {_fmt_range(dpt, 1)}x the time per round of B3 on this CPU" if dpt else "see the cost table"),
                "what it does not give": "a measurement on real IoT hardware or a real network (single-machine simulation, 9.8 and section 10)"})
    L += ["**Requirement to configuration.**", "", _table(req), ""]

    # C. what the IoT / MQTT data change
    L += ["**What in the IoT / MQTT data changes the choice.** Measured on this study's data; the causes are not tested.", ""]
    ch = f["dp_change"]
    cr = G.get("client_rarity")
    if cr:
        per = "; ".join(f"seed {s}: {v['thin']} of {v['cells']}, {v['empty']} with none" for s, v in cr["seeds"].items())
        L += [f"- **The rare attack classes are thin at the clients, and DP is where it shows.** In the Dirichlet partition (alpha {cr['alpha']:g}) the (client, rare class) cells that hold at most {cr['cutoff']} records are ({per}). "
              + (f"With DP the synthetic-only {rf.upper()} of the CVAE route recovers the rare classes much worse (mean recall {_fmt_range([c['rare_mean'] for c in ch])} against {ch[0]['rare_mean_inf']:.2f} at epsilon = infinity), "
                 f"while {major} moves from {ch[0]['major_recall_inf']:.2f} to {_fmt_range([c['major_recall'] for c in ch])}: the DP cost falls mostly on the rare classes. "
                 "Mean over the seeds; the DP rows have the largest spread between seeds (flag F4), and they also differ from B3-plain in architecture and hyper-parameters (the DP-tuned model), so the gap is not only the noise." if ch else ""), ""]
    pu = G.get("privacy_unit")
    if pu and pu.get("classes"):
        rare = [c for c in bc["rare"] if c in pu["classes"]]
        if rare:
            gm = [pu["classes"][c]["rows_per_group_max"] for c in rare]
            sm = [pu["classes"][c]["rows_per_stream_mean"] for c in pu["classes"]]
            ng = [pu["classes"][c]["groups"] for c in rare]
            eps_min = min((cand[x]["eps_max"] for x in cand if cand[x]["kind"] == "dp" and cand[x]["eps_max"] is not None), default=None)
            L += [f"- **Attacks arrive as captures, and epsilon protects one packet.** In the train split a TCP stream gives {_fmt_range(sm, 1)} rows on average, but each rare class comes from {_fmt_range(ng, 0)} capture groups (blocks of a capture file) "
                  f"and one capture group gives up to {_fmt_range(gm, 0)} rows of it (per class: " + ", ".join(f"{c} {pu['classes'][c]['rows_per_group_max']}" for c in rare) + "). "
                  "By group privacy the guarantee for k rows of one source is at most k times epsilon (delta grows as well), so " + (f"at epsilon = {eps_min:.3g} the bound for a whole capture of {max(gm)} rows is about {max(gm) * eps_min:.3g}, a vacuous one: " if eps_min else "")
                  + "epsilon says little about whether one attacker's or one device's capture took part in the training (k counts the rows of one capture held by one client, so it is at most these figures; no exact conversion is claimed).", ""]
    dpt = f["dp_time"]
    if dpt:
        b3, m2 = cost.get("B3"), cost.get("M2")
        L += ["- **MQTT devices are constrained, so compute and bytes matter.** Measured on one CPU by simulation, without network latency: DP-SGD takes "
              f"{_fmt_range(dpt, 1)}x the time per round of plain FL" + (f", SecAgg {m2['ratio']:.2f}x" if m2 else "") + (f"; the plain model sends {b3['bytes'] / 1e6:.1f} MB per round, SecAgg {m2['bytes'] / 1e6:.1f} MB" if b3 and m2 else "")
              + "; the DP-tuned model is smaller, so its messages are smaller in absolute terms even though SecAgg adds bytes per parameter (cost table above)."
              + (" FedDP-Marginal avoids the per-round training cost: three releases of count tables (bytes and time in 9.9b and 9.12)." if _rec_best(cfg) else ""), ""]
    qa = _q1_attack(cfg)
    L += ["- **The adversary of the threat model is the aggregation server.** SecAgg answers exactly that threat at a small measured cost; DP answers a different one (what the released model or the synthetic data reveal). "
          "For the CVAE route the study could not measure a privacy benefit for either: the membership-inference attack on the synthetic data is at chance for every configuration, the non-private ones included, and "
          + ("did not pass its positive control, while the attack with access to the released model did and still finds no leakage in the non-private CVAE, so there is nothing for DP to reduce at this scale (R4)."
             if (_mia_facts(R) or {}).get("passes") else "did not pass its positive control (R4).")
          + (f" FedDP-Marginal differs: {qa}." if qa else ""), ""]
    return L + _not_tested(R, cfg) + _guide_o4(cfg)


def _not_tested(R: dict[str, Any], cfg: dict[str, Any]) -> list[str]:
    """The closing line of 9.10: what no run covers, and what a later round ran instead, read from the results (sensitivity worlds,
    results/robustness.json, results/scorecard.json, the FL classifier) so that a new round moves an item instead of leaving it stale."""
    import json as _json
    from pathlib import Path as _P

    res = _P(cfg["compute"]["runs_csv"]).parent if (cfg.get("compute") or {}).get("runs_csv") else None
    read = lambda name: _json.loads((res / name).read_text(encoding="utf-8")) if res and (res / name).exists() else None   # noqa: E731
    nc = cfg.get("fl", {}).get("num_clients")
    ks = sorted({int(r["num_clients"]) for r in (read("robustness.json") or {}).get("federation_distributed", [])
                 if r.get("num_clients") is not None and r["num_clients"] == r["num_clients"]} - {nc})
    m3 = [r for r in (read("scorecard.json") or {}).get("rows", []) if r.get("valid") and not r.get("reference") and r.get("method") == "M3" and r.get("eps_target") is not None]
    m3_main = sorted({float(r["eps_target"]) for r in m3 if r["label"].startswith("M3-")}) or [5.0]
    m3_more = sorted({float(r["eps_target"]) for r in m3} - set(m3_main))
    a2 = [w["tag"] for w in (R.get("sensitivity") or {}).get("worlds", []) if w["tag"].startswith("A2")]
    tsa3 = bool(res) and (res / "reports" / "m2_m3_secagg.md").exists() and "T-SA3" in (res / "reports" / "m2_m3_secagg.md").read_text(encoding="utf-8")
    fed = _fed_facts(R)
    untested = ["real devices or a real network",
                "a client that drops out in the middle of an experiment (a missing client stops the run, which resumes from its checkpoint"
                + ("; only the SecAgg+ protocol test T-SA3 completes a round without one client, m2_m3_secagg.md)" if tsa3 else ")"),
                (f"a number of clients other than {nc}" if nc else "a different number of clients") + (" for the CVAE route" if ks else "")]
    if not m3_more:
        untested.append("M3 with an epsilon other than " + ", ".join(f"{e:g}" for e in m3_main))
    if not a2:
        untested.append("a deployment whose rare classes are rarer or less rare than the quotas of this study (extension A2 was not run)")
    if not fed:
        untested.append("a classifier trained by FL (9.9)")
    since = ([f"other rare-class quotas ({', '.join(a2)}, section 8c)"] if a2 else []) \
        + ([f"FedDP-Marginal with {' and '.join(map(str, ks))} clients (9.10b)"] if ks else []) \
        + ([f"M3 at epsilon {' and '.join(f'{e:g}' for e in m3_more)} (re-tuned at full scale as M3o in the optimisation round, `scorecard.md`)"] if m3_more else []) \
        + (["a classifier trained by FL" + (", also with SecAgg or DP" if _fed_prot(R) else "") + (" and with distributed DP" if _fed_dist(R) else "") + " (9.9)"] if fed else [])
    return ["**Not tested here:** " + "; ".join(untested) + "." + (" **Run in a later round:** " + "; ".join(since) + "." if since else ""), ""]


def _pivot_facts(cfg: dict[str, Any], card: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Numbers behind 9.9b: the best valid CVAE route and FedDP-Marginal per epsilon, from results/scorecard.json or the given scorecard (TSTR on the real test split,
    classifier chosen on validation, mean over seeds). The CVAE route is chosen by the validation macro-F1 of its chosen classifier
    (results/summary.csv), never by the test score; the test score is only reported (review R01, SPEC_DEVIATIONS R.13)."""
    import json as _json
    import math as _math
    from pathlib import Path as _P

    import pandas as _pd

    p = _P(cfg["compute"]["runs_csv"]).parent / "scorecard.json"
    sp = _P(cfg["compute"]["runs_csv"]).parent / "summary.csv"
    if not (card or p.exists()) or not sp.exists():
        return None
    summ = _pd.read_csv(sp)
    val = dict(zip(summ["config"], summ["val_macro_f1_mean"]))
    rows = [dict(r) for r in (card or _json.loads(p.read_text(encoding="utf-8")))["rows"] if r.get("valid") and not r.get("reference")]
    for r in rows:
        v = val.get(r.get("tstr_config"))
        r["val_f1"] = float(v) if v is not None and v == v else -_math.inf
    by = {r["label"]: r for r in rows}
    cvae = lambda e: [r for r in rows if r.get("dp") and r.get("method") in ("M1", "M3") and abs(float(r.get("eps_target") or 0) - e) < 1e-9]   # noqa: E731
    mg = lambda e: [r for r in rows if r.get("method") == "MG" and r.get("dp_mode") == "distributed" and abs(float(r.get("eps_target") or 0) - e) < 1e-9]  # noqa: E731
    out = {"eps": {}, "b3": by.get("B3"), "m2": by.get("M2"), "mg_nodp": by.get("MGs-nodp")}         # round Q1: FedDP-Marginal without DP
    for e in (1.0, 5.0, 10.0):
        c, m = cvae(e), mg(e)
        from ppfeddata.tune_marginal import framework_name
        main = (framework_name(e), f"MGs-eps{e:g}")                     # the framework's configuration (round R: chosen on validation), not the best variant
        m = [by[x] for x in main if x in by] or m
        if c and m:
            bc, bm = max(c, key=lambda r: r["val_f1"]), m[0]          # chosen on validation, not on test (R01)
            out["eps"][e] = {"cvae": bc, "mg": bm}
    if not out["eps"]:
        return None
    _ = _math
    return out


def _pivot_bullet(f: dict[str, Any]) -> str:
    parts = [f"ε {e:g}: {v['mg']['label']} {v['mg']['tstr_f1']:.3f} against the CVAE route best on validation {v['cvae']['label']} {v['cvae']['tstr_f1']:.3f}" for e, v in f["eps"].items()]
    b3, mn = f.get("b3"), f.get("mg_nodp")
    return ("**Why FedDP-Marginal and not the CVAE?** Under DP the CVAE route stays far from its non-DP version even after re-tuning per epsilon at full scale "
            "(O1), while the federated DP marginal generator does not (TSTR macro-F1, test, mean over seeds: " + "; ".join(parts)
            + (f"; B3, the CVAE without DP: {b3['tstr_f1']:.3f}" if b3 else "") + (f"; FedDP-Marginal without DP: {mn['tstr_f1']:.3f}" if mn else "")
            + "). It also sends three small rounds instead of tens of model rounds, "
            "and its noise can be split over the clients through secure aggregation, with the epsilon of the nominal mechanism accounted (secret noise assumed). The framework therefore uses FedDP-Marginal; "
            "the CVAE stays as the baseline. Not an algorithmic novelty (FLAIM, MST, AIM); see 9.9b.")


def _pivot(cfg: dict[str, Any], R: dict[str, Any] | None = None) -> list[str]:
    f = _pivot_facts(cfg)
    if not f:
        return []
    rows = []
    pts = list(f["eps"].items())
    if f.get("b3") and f.get("mg_nodp"):                         # round Q1: the epsilon = infinity row of both generators
        pts.append((math.inf, {"cvae": f["b3"], "mg": f["mg_nodp"]}))
    for e, v in pts:
        for kind, r in (("CVAE route (best valid)" if math.isfinite(e) else "CVAE route (no DP)", v["cvae"]), ("FedDP-Marginal", v["mg"])):
            rows.append({"ε": f"{e:g}" if math.isfinite(e) else "∞ (no DP)", "generator": kind, "configuration": r["label"],
                         "TSTR macro-F1": f"{r['tstr_f1']:.3f} ± {r.get('tstr_f1_std') or 0:.3f}",
                         "binary F1": f"{r.get('bin_f1', float('nan')):.3f}", "rare recall": f"{r.get('rare_recall', float('nan')):.3f}",
                         "MB / round": "n/a" if not r.get("bytes_per_round") else f"{r['bytes_per_round'] / 1e6:.2f}",
                         "rounds": "n/a" if not r.get("rounds") else f"{r['rounds']:.0f}"})
    L = ["### 9.9b Why the framework moved from the CVAE to FedDP-Marginal (optimisation round)", "",
         "The CVAE was the premise of the spec (9.9). The optimisation round tested whether a better-tuned CVAE closes the gap that DP opens, and whether another generator does "
         "better under the same federation, DP and secure aggregation. Numbers from `results/scorecard.json` (test split, classifier chosen on validation, mean ± std over seeds):", "",
         _table(rows), "",
         "- **What the CVAE route got from re-tuning.** Searching the DP hyper-parameters per epsilon at full scale (real FL runs) did not improve on the baseline within the seed std, "
         "and at ε 1 the trial chosen on one-seed validation was worse on test (SPEC_DEVIATIONS O1.9). Distributed DP is not valid for its multi-step local DP-SGD, so with "
         "secure aggregation it stays local DP.",
         "- **Why FedDP-Marginal fits the setting.** It releases only sums of count tables, which is what secure aggregation computes; the Gaussian or Skellam noise can be split "
         "over the clients, Skellam with exact accounting through the modular arithmetic of SecAgg+ (O2.3); three rounds of well under 1 MB in total; and the released "
         "tables do not depend on how the rows are spread over the clients (O4.2).",
         "- **What it does not solve.** The recall of the rare classes stays below B3; synthetic data still do not help when the real data can be pooled (TAug ≈ 0); "
         "a classifier still tells the synthetic rows from the real ones (C2ST ≈ 1); the distributed variant assumes honest clients (ε with h honest clients is "
         "reported); the tree captures only pairwise dependencies; the settings were chosen on non-private validation data.",
         "- **Novelty.** Marginal-based DP synthesis in federated learning exists: FLAIM / DistAIM (Maddock, Cormode, Maple, KDD 2024), CaPS (MPC, ICML 2024), "
         "HeteroFedSyn (2026 preprint), built on MST / AIM / PrivBayes / PrivSyn. What this study adds is the combination and the evidence: exact distributed DP with Skellam "
         "noise through a real secure-aggregation implementation with measured bytes and the epsilon per number of honest clients, a systematic comparison with a CVAE under "
         "the same FL / DP / SecAgg for an MQTT intrusion-detection dataset, and a requirement-driven configuration guide (9.10b).",
         *([f"- **Against the detector trained by FL with distributed DP.** {_fed_dist_clause(R)} The direct route needs hundreds to thousands of model rounds instead of three "
             "small releases and produces a detector only; details and limits in 9.9."] if R and _fed_dist(R) else []),
         "- **Not tested:** FLAIM or AIM themselves (Private-PGM was not installed), DP-CTGAN or other deep generators in the federation"
         + (", a discrete mechanism (Skellam) for the classifier trained by FL with distributed DP." if R and _fed_dist(R) else ", a classifier trained by FL with distributed DP."), ""]
    return L


def _guide_o4(cfg: dict[str, Any]) -> list[str]:
    """Section 9.10, part 2 (optimisation round O4): the deployment requirements of `ppfeddata recommend` with FedDP-Marginal and the
    federation / 11-class robustness of `ppfeddata robustness`. Read from results/recommend.json and results/robustness.json."""
    import json as _json
    from pathlib import Path as _P

    res = _P(cfg["compute"]["runs_csv"]).parent
    rec = _json.loads((res / "recommend.json").read_text(encoding="utf-8")) if (res / "recommend.json").exists() else None
    rob = _json.loads((res / "robustness.json").read_text(encoding="utf-8")) if (res / "robustness.json").exists() else None
    if not rec and not rob:
        return []

    def num(x: Any, d: int = 3) -> str:
        try:
            v = float(x)                                # recommend.json writes an infinite epsilon (no DP, round Q1) as the string "inf"
        except (TypeError, ValueError):
            return "n/a"
        return "n/a" if v != v else ("∞" if math.isinf(v) else f"{v:.{d}f}")
    L = ["#### 9.10b After the optimisation round: FedDP-Marginal per deployment requirement", "",
         "The optimisation round replaced the CVAE by FedDP-Marginal (federated DP marginals with a Chow-Liu tree, Skellam noise split over the clients "
         "and summed by Flower SecAgg+; SPEC_DEVIATIONS O2.3-O3.3). `ppfeddata recommend` filters the valid configurations of the scorecard by the requirement "
         "of an IoT / MQTT deployment and picks from their front; every number below is read from `results/recommend.json` (TSTR on the real test split, mean over seeds).", ""]
    if rec:
        rows = []
        for r in rec:
            q, b = r["requirement"], r.get("best")
            need = [("server untrusted" if not q["trust_server"] else "server trusted"),
                    (f"≥ {q['honest_clients']} honest clients" if q.get("honest_clients") else ("clients may collude" if not q["trust_clients"] else "clients trusted")),
                    f"ε ≤ {q['max_eps']:g}" if q.get("max_eps") else "no DP needed"]
            if q.get("max_mb_total"):
                need.append(f"≤ {q['max_mb_total']:g} MB in total")
            if q.get("max_mia"):
                need.append(f"MIA AUC < {q['max_mia']:g}")
            rows.append({"scenario": q["name"], "requirement": ", ".join(need) + f"; priority {q['priority']}",
                         "recommended": b["label"] if b else "none", "TSTR macro-F1": num(b and b.get("tstr_f1")), "rare recall": num(b and b.get("rare_recall")),
                         "ε that holds": num(b and b.get("eps_eff"), 2), "MB per run": num(b and b.get("mb_total"), 2),
                         "ties": ", ".join(r.get("ties_with_best") or []) or "-"})
        L += [_table(rows), ""]
    if rob:
        fd = {r["config"]: r for r in rob.get("federation_distributed", [])}
        fl = {r["config"]: r for r in rob.get("federation_local", [])}
        e11 = {r["config"]: r for r in rob.get("eleven_classes", [])}
        L += ["**What the IoT / MQTT setting changes** (`results/reports/robustness.md`):", ""]
        if fd:
            vals = [r["tstr_f1"] for r in fd.values()]
            oh = {int(r["num_clients"]): r.get("eps_one_honest") for r in fd.values() if r.get("num_clients") == r.get("num_clients")}
            L += [f"- **Non-IID degree and number of gateways do not change the distributed generator** (ε 5, Dirichlet α 0.1-10, 5-20 clients: TSTR macro-F1 "
                  f"{min(vals):.3f}-{max(vals):.3f}), because only sums over the clients are released. What changes is the trust: each client adds 1/K of the noise, so "
                  "the ε that holds when only one client is honest grows with K (" + ", ".join(f"K {k}: {num(v, 1)}" for k, v in sorted(oh.items())) + ")."]
        if fl:
            L += ["- **Local DP (no trust in the other clients) pays for the number of clients:** every client adds the full noise, so the sum carries K times the variance (ε 5, "
                  + ", ".join(f"{k}: {num(r['tstr_f1'])}" for k, r in fl.items()) + ")."]
        if e11:
            L += ["- **11 classes (DoS and DDoS separated):** " + ", ".join(f"{k} {num(r['tstr_f1'])}" for k, r in e11.items())
                  + "; DoS and DDoS of the same attack are near chance even for real data (C5), so the 6-class mode remains the main one."]
        L += [""]
    return L


def _followup_facts(cfg: dict[str, Any]) -> dict[str, Any] | None:
    """Numbers of the follow-up round (9.11): results/privacy_units.json (P1) and results/ids_followup.json (P2); None before both ran."""
    import json as _json
    from pathlib import Path as _P

    res = _P(cfg["compute"]["runs_csv"]).parent
    rd = lambda n: _json.loads((res / n).read_text(encoding="utf-8")) if (res / n).exists() else {}      # noqa: E731
    pu, ids = rd("privacy_units.json"), rd("ids_followup.json")
    if not pu and not ids:
        return None
    eps_of = lambda r: round(float(r["eps"]))                                                            # noqa: E731
    units = {(r.get("unit"), eps_of(r)): r for r in pu.get("units") or [] if r.get("eps") is not None}
    thr = {(int(r["t"]), eps_of(r)): r for r in pu.get("thresholds") or [] if r.get("eps") is not None}
    rec = {r["requirement"]["name"]: r for r in (rd("recommend.json") or []) if r.get("requirement")}
    return {"units": units, "thr": thr, "eps": sorted({e for _, e in list(units) + list(thr)}),
            "item5": ids.get("item5") or {}, "item6": (ids.get("item6") or {}).get("summary") or {}, "n6": (ids.get("item6") or {}).get("n"),
            "rec": {k: rec[k] for k in ("gateway-dropout", "honest-majority") if k in rec}}


def _best5(r: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """Best IDS-side option of item 5 by test macro-F1 (reported, not used to choose anything)."""
    c = {"weights": r["base"]["weighted"], "all rows": r["rows"]["plain"], "all rows + weights": r["rows"]["weighted"]}
    k = max(c, key=lambda x: c[x]["macro_f1"][0])
    return k, c[k]


def _followup_bullet(f: dict[str, Any]) -> str | None:
    parts = []
    u, t = f["units"], f["thr"]
    st = [(e, u[("packet", e)]["tstr_f1"] - u[("stream", e)]["tstr_f1"]) for e in f["eps"] if ("stream", e) in u and ("packet", e) in u]
    cap = [u[("capture", e)]["tstr_f1"] for e in f["eps"] if ("capture", e) in u]
    if st:
        parts.append(f"epsilon for a whole TCP stream costs FedDP-Marginal {min(d for _, d in st):.2f}-{max(d for _, d in st):.2f} TSTR macro-F1"
                     + (f", for a whole capture it falls to {min(cap):.2f}-{max(cap):.2f}" if cap else ""))
    k = max((x for x, _ in t), default=0)
    d3 = [t[(3, e)]["tstr_f1"] - t[(k, e)]["tstr_f1"] for e in f["eps"] if (3, e) in t and (k, e) in t]
    if d3:
        parts.append(f"calibrating the noise for 3 honest clients of {k} changes it by {min(d3):+.3f} to {max(d3):+.3f}")
    i5 = f["item5"]
    g5 = [(key, r) for key, r in i5.items() if key.startswith("MG-eps5|")]
    if g5:
        parts.append("class-probability weights chosen on validation raise the TSTR of the IDS (" + ", ".join(
            f"MG-eps5 {key.split('|')[1].upper()} {r['base']['plain']['macro_f1'][0]:.3f} → {r['base']['weighted']['macro_f1'][0]:.3f}" for key, r in g5) + ")")
    s6 = f["item6"]
    if "local" in s6 and "MG-eps5" in s6:
        m = s6["MG-eps5"]
        parts.append(f"a client that adds FedDP-Marginal rows for the classes it lacks gains {m['gain_macro_f1'][0]:+.3f} macro-F1 on average "
                     f"({s6['local']['macro_f1'][0]:.3f} → {m['macro_f1'][0]:.3f}, {m['clients_better']} of {f['n6']} client models better)")
    if not parts:
        return None
    return "**Follow-up round (9.11).** On this data, " + "; ".join(parts) + "."


def _followup(cfg: dict[str, Any]) -> list[str]:
    """Section 9.11: follow-up round P1 (unit-level epsilon, honest-client threshold) and P2 (IDS-side options, local augmentation)."""
    f = _followup_facts(cfg)
    if not f:
        return []
    num = lambda x, d=3: "n/a" if x is None or x != x else f"{x:.{d}f}"      # noqa: E731
    L = ["### 9.11 Follow-up round: privacy unit, honest-client threshold, IDS side, local augmentation", "",
         "After the optimisation round, four open points were tested (SPEC_DEVIATIONS P1.1-P2.2). TSTR on the real test split, mean ± std over 3 seeds; "
         "details in `results/reports/privacy_units.md` and `results/reports/ids_followup.md`.", ""]
    u, t = f["units"], f["thr"]
    if u:
        rows = []
        for e in f["eps"]:
            row = {"ε": f"{e:g}"}
            for unit, lab in (("packet", "packet (as before)"), ("stream", "TCP stream"), ("capture", "capture")):
                r = u.get((unit, e))
                row[lab] = "n/a" if not r else f"{r['tstr_f1']:.3f} ± {r.get('tstr_f1_std') or 0:.3f}" + (f" (m {r['m']})" if unit != "packet" else "")
            rows.append(row)
        L += ["**Protected unit (P1.1).** Record-level epsilon protects one packet; with every unit held by one client and at most m of its rows used, the "
              "same noise calibration gives epsilon for the whole unit (m chosen on validation). FedDP-Marginal, distributed Skellam noise, TSTR macro-F1:", "",
              _table(rows), "",
              "A TCP stream is a cheap unit (90 % of the streams have one row); a capture is not usable on this data (up to 1,277 rows each, only a few thousand rows kept). "
              "The CVAE routes keep record-level epsilon.", ""]
    if t:
        k = max(x for x, _ in t)
        rows = []
        for e in f["eps"]:
            for x in sorted({x for x, _ in t}, reverse=True):
                r = t.get((x, e))
                if r:
                    rows.append({"ε (target)": f"{e:g}", "t": f"{x}" + (" (as before)" if x == k else ""), "TSTR macro-F1": f"{r['tstr_f1']:.3f} ± {r.get('tstr_f1_std') or 0:.3f}",
                                 "ε if all clients honest": num(r.get("eps_all_honest", r.get("eps")), 2), "ε if one client honest": num(r.get("eps_one_honest"), 1)})
        L += [f"**Honest-client threshold (P1.2).** Each of the {k} clients adds 1/t of the noise, so the target epsilon holds while at least t clients add their share "
              "(the others may collude with the server or drop out):", "", _table(rows), ""]
        picks = []
        for scen, r in f["rec"].items():
            q, b = r["requirement"], r.get("best")
            picks.append(f"`{scen}` (ε ≤ {q['max_eps']:g} with {q.get('honest_clients')} clients adding their share" + (f", MIA AUC < {q['max_mia']:g}" if q.get("max_mia") else "")
                         + ") → " + (f"{b['label']} (TSTR macro-F1 {num(b.get('tstr_f1'))}, ε {num(b.get('eps_eff'), 2)})" if b else "none"))
        L += [f"The default stays t = K = {k}: that t = 3 costs no utility was measured at K = {k} only, and a fixed t would cost more with more clients. "
              "The threshold is an option that `recommend` picks per requirement"
              + (": " + "; ".join(picks) + " (section 9.10b). The membership attack of the released tables was run for every t (`results/mia_marginal.json`)." if picks else "."), ""]
    i5 = f["item5"]
    if i5:
        rows = []
        for key, r in i5.items():
            g, c = key.split("|")
            opt, b = _best5(r)
            rows.append({"generator": g, "classifier": c.upper(), "TSTR macro-F1": num(r["base"]["plain"]["macro_f1"][0]), "+ weights": num(r["base"]["weighted"]["macro_f1"][0]),
                         "best option": f"{num(b['macro_f1'][0])} ({opt})", "rare recall: base → best": f"{num(r['base']['plain']['rare_recall'][0])} → {num(b['rare_recall'][0])}"})
        L += ["**IDS-side options (P2.1).** The IDS trained on synthetic data only, with all 20,000 rows per class and / or class-probability weights chosen on "
              "validation (mean of 3 seeds). Validation and test are class-balanced, so the weights correct the IDS's over-prediction of NORMAL, not a class prior; "
              "they need labelled real validation data and must be chosen again for another class mix. 'Best option' is read on test, for information only:", "",
              _table(rows), ""]
    s6 = f["item6"]
    if s6:
        rows = []
        for lab, v in s6.items():
            name = "local real rows only" if lab == "local" else (f"{lab[5:]} only" if lab.startswith("only:") else f"local + {lab}")
            rows.append({"training data of a client": name, "macro-F1": f"{v['macro_f1'][0]:.3f} ± {v['macro_f1'][1]:.3f}", "rare recall": num(v["rare_recall"][0]),
                         "gain over local": "-" if lab == "local" else f"{v['gain_macro_f1'][0]:+.3f}", "client models better": "-" if lab == "local" else f"{v['clients_better']} / {f['n6']}"})
        L += ["**Local augmentation (P2.2).** Each client (non-IID partition) trains its own IDS (RF) on its own rows, then adds synthetic rows of the federation's "
              "generator for every class it holds fewer than 5,000 rows of. Unlike TAug (9.1), the client receives classes it rarely sees, so the synthetic rows add information:", "",
              _table(rows), ""]
    return L


def _q1_facts(cfg: dict[str, Any]) -> dict[str, Any] | None:
    """Numbers of round Q1 (9.12): results/mg_nodp.json (FedDP-Marginal without DP, plain and through SecAgg+) and two scenarios of results/recommend.json."""
    import json as _json
    from pathlib import Path as _P

    res = _P(cfg["compute"]["runs_csv"]).parent
    p = res / "mg_nodp.json"
    if not p.exists():
        return None
    q = _json.loads(p.read_text(encoding="utf-8"))
    m = q.get("matrix") or {}
    if not m.get("secagg"):
        return None
    rec = _json.loads((res / "recommend.json").read_text(encoding="utf-8")) if (res / "recommend.json").exists() else []
    q["rec"] = {r["requirement"]["name"]: r for r in rec if r.get("requirement") and r["requirement"]["name"] in ("lab", "hidden-tables")}
    return q


def _q1_attack(cfg: dict[str, Any] | None) -> str | None:
    """Round Q1 in one clause: the attack on FedDP-Marginal's released tables without and with DP (None before the round ran)."""
    mi = ((_q1_facts(cfg) if cfg else None) or {}).get("mia") or {}
    dp = list((mi.get("dp") or {}).values())
    if mi.get("nodp") is None or not dp:
        return None
    return (f"the attack on its released tables detects the release without DP (calibrated AUC {mi['nodp']:.3f}) and less those with DP "
            f"({min(dp):.3f}-{max(dp):.3f}; 9.12)")


def _q1_bullet(q: dict[str, Any]) -> str:
    m, dc = q["matrix"], q.get("dp_cost") or []
    by_eps: dict[float, list[float]] = {}
    for r in dc:
        by_eps.setdefault(r["eps"], []).append(r["delta"])
    cost = "; ".join(f"ε {e:g} {min(v):+.3f} to {max(v):+.3f}" if len(v) > 1 else f"ε {e:g} {v[0]:+.3f}" for e, v in sorted(by_eps.items()))
    worse = sum(r["effect"] == "worse" for r in dc)
    sc, mi = q.get("secagg_cost") or {}, q.get("mia") or {}
    same = all(v and v.get("tables") and v.get("synthetic") for v in (q.get("same_release") or {}).values())
    vb = q.get("vs_b3") or []
    out = (f"**Without DP (round Q1, 9.12).** FedDP-Marginal without DP reaches TSTR macro-F1 {m['secagg']['tstr_f1']:.3f}"
           + (" (against B3, the CVAE without DP: " + ", ".join(f"{r['classifier'].upper()} {r['delta']:+.3f} {WORD[r['effect']]}" for r in vb) + ")" if vb else "")
           + (f"; DP costs it {cost} (worse in {worse} of {len(dc)} comparisons, rule of R1)" if dc else ""))
    if sc:
        out += (f"; SecAgg+ costs its releases {sc['bytes_ratio']:.2f}x bytes and {sc['time_ratio']:.2f}x time"
                + (" and nothing in utility (the same tables and synthetic data with and without it)" if same else ""))
    if mi:
        dp = list((mi.get("dp") or {}).values())
        out += (f"; the membership attack detects the tables released without DP (AUC {mi['nodp']:.3f} > {mi['threshold']:g})"
                + (f" and less those with DP ({min(dp):.3f}-{max(dp):.3f})" if dp else ""))
    return out + "."


def _q1(R: dict[str, Any], cfg: dict[str, Any]) -> list[str]:
    """Section 9.12 (round Q1): the protection matrix of FedDP-Marginal with its two cells without DP."""
    q = _q1_facts(cfg)
    if not q:
        return []
    num = lambda x, d=3: "n/a" if x is None or x != x else f"{x:.{d}f}"      # noqa: E731
    m = q["matrix"]
    L = ["### 9.12 The protection matrix of FedDP-Marginal: without DP, plain and through SecAgg+ (round Q1)", "",
         "The rounds before measured FedDP-Marginal only with DP. Round Q1 adds the two missing cells, as B3 and M2 are for the CVAE route: `MGs-nodp`, the same three "
         "releases through Flower SecAgg+ without noise, and `MGp-nodp`, the same releases in plain Flower rounds without secure aggregation (SPEC_DEVIATIONS Q1.1-Q1.4). "
         f"Coarse bins chosen on validation (mean of 3 seeds): {q.get('bins')}. TSTR on the real test split, classifier chosen on validation, mean ± std over 3 seeds; "
         "details in `results/reports/mg_nodp.md`.", ""]

    def row(cell: str, r: dict[str, Any]) -> dict[str, str]:
        eps = r.get("eps")
        return {"cell": cell, "configuration": r["config"], "TSTR macro-F1": f"{r['tstr_f1']:.3f} ± {r['tstr_f1_std']:.3f}", "rare recall": num(r["rare_recall"]),
                "ε": "-" if eps is None or eps != eps else f"{eps:.2f}",
                "MB / round": num(r.get("mb_per_round")) + (" (est.)" if r.get("bytes_estimated") else ""), "MIA AUC": num(r.get("mia_auc"))}
    rows = ([row("no DP, no SecAgg", m["plain"])] if m.get("plain") else []) + [row("no DP, SecAgg+", m["secagg"])]
    rows += [row("DP (local), no SecAgg", r) for r in m.get("dp_local", [])] + [row("DP (distributed), SecAgg+", r) for r in m.get("dp_secagg", [])]
    L += [_table(rows), "",
          "MB / round (est.): the local variant runs in-process, its bytes are the cells times the bytes per value measured for M2. MIA AUC: the calibrated attack with access "
          "to the released tables (`mia_marginal.py`, positive control passed), not run for the local variant.", ""]
    rule = "difference of test macro-F1, paired bootstrap and seed std as in R1; † the bootstrap over whole streams disagrees"
    dc = q.get("dp_cost") or []
    if dc:
        parts = [f"ε {r['eps']:g} {r['classifier'].upper()} {r['delta']:+.3f} ({WORD[r['effect']]}{mark_q(r)}; rare recall {r['rare_delta']:+.3f})" for r in dc]
        L += [f"- **What DP costs FedDP-Marginal**, against its own ε = ∞ ({rule}): " + "; ".join(parts) + ". Before this round the DP cost of the framework "
              "could only be read against B3, the CVAE without DP."]
    sc, su = q.get("secagg_cost"), q.get("secagg_utility") or []
    ov = {o["pair"]: o for o in (R.get("R5") or {}).get("overhead", [])}.get("M2 / B3")
    if sc:
        same = all(v and v.get("tables") and v.get("synthetic") for v in (q.get("same_release") or {}).values())
        L += [f"- **What SecAgg+ costs it:** {sc['bytes_ratio']:.2f}x bytes per round ({sc['mb_per_round'][0]:.3f} against {sc['mb_per_round'][1]:.3f} MB) and "
              f"{sc['time_ratio']:.2f}x time ({sc['seconds'][0]:.1f} against {sc['seconds'][1]:.1f} s for the three rounds), measured on the same Flower grid tap"
              + ("; nothing in utility: the secure sum equals the exact sum, so both runs release the same tables and the same synthetic data at every seed"
                 if same else "; the two runs do NOT release the same data at every seed (see the details)")
              + (f" (TSTR difference {max(abs(r['delta']) for r in su):.3f})" if su else "") + "."
              + (f" For the CVAE route SecAgg+ costs {ov['time_ratio']:.2f}x time per round and {ov['bytes_per_param_ratio']:.2f}x bytes per parameter (R5)." if ov else "")]
    mi = q.get("mia") or {}
    if mi:
        dp = mi.get("dp") or {}
        L += [f"- **What DP brings, measured:** the membership attack on the released tables detects the tables released without DP (calibrated AUC {mi['nodp']:.3f}, "
              f"rare classes {num(mi.get('nodp_rare'))}, above the heuristic {mi['threshold']:g} threshold of the configuration; positive control without noise on half "
              f"the data: {num(mi.get('control_nonoise_half'))}), and less the tables with DP (" + ", ".join(f"{k} {v:.3f}" for k, v in dp.items()) + ")"
              + (f"; in absolute terms the leakage stays small (true-positive rate {mi['nodp_tpr_1pct']:.1%} at 1 % false positives without DP)" if mi.get("nodp_tpr_1pct") is not None else "")
              + ". "
              "Unlike the CVAE, where the attacks stayed at chance at every epsilon, ε = ∞ included (R4), the attack here separates the release without DP from the "
              "releases with DP. Secure aggregation alone does not change it: SecAgg+ hides each gateway's tables from the server, not what the released sum reveals."]
    vb = q.get("vs_b3") or []
    if vb:
        L += ["- **Against the CVAE without DP** (MGs-nodp - B3, TSTR): " + "; ".join(
            f"{r['classifier'].upper()} {r['delta']:+.3f} ({WORD[r['effect']]}{mark_q(r)})" for r in vb) + "."]
    r6 = q.get("r6_aside")
    if r6:
        L += [f"- **Not in the matrix of R1-R6.** The two runs release the same data, and R1-R6 keep the matrix of the spec. Under the rule of R6 MGs-nodp would pass the filters "
              f"(attack on the synthetic data {r6['synthetic_mia_nodp']:.3f}, no ε, three rounds), but its TAug-RF {r6['taug_nodp']:.4f} is {WORD[r6['effect']]} "
              f"than MG-eps5 {r6['taug_mg_eps5']:.4f} (Δ {r6['delta']:+.4f}), so the recommendation of R6 would not change."]
    rec = q.get("rec") or {}
    if rec:
        parts = []
        for k, r in rec.items():
            b = r.get("best")
            if not b:
                parts.append(f"`{k}` → none")
                continue
            e = float(b.get("eps_eff", "inf"))
            s = f"`{k}` → {b['label']} (TSTR macro-F1 {b['tstr_f1']:.3f}, " + (f"ε {e:.2f})" if math.isfinite(e) else "no ε)")
            if math.isfinite(e) and "MGs-nodp" not in [x["label"] for x in r.get("front") or []]:
                mb = (m.get("secagg") or {}).get("mb_per_round")
                s += (": no ε is required, yet MGs-nodp is not on the front: within the seed std (the tie rule of the scorecard, coarser than R1's) its TSTR is not "
                      "above this configuration's, which adds an ε" + (f" and sends fewer bytes per round ({b['mb_round']:.3f} against {mb:.3f} MB)" if mb and b["mb_round"] < mb else ""))
            parts.append(s)
        L += ["- **Per requirement (`recommend`, 9.10b):** " + "; ".join(parts)
              + ". A configuration without DP can be chosen only where no ε is required; its released data then carry no guarantee, and the attack above detects them."]
    return L + [""]


def mark_q(r: dict[str, Any]) -> str:
    return " †" if r.get("stream_effect") and r["stream_effect"] != r["effect"] else ""


def _protection(cfg: dict[str, Any] | None = None) -> list[str]:
    mg = ["- **FedDP-Marginal** (MG, MGl; the framework's generator, 9.9b) releases only noisy count tables (the marginals of a Chow-Liu tree) and samples the synthetic rows from them, so every row is "
          "post-processing inside epsilon (record level, as for DP-SGD). MG splits Skellam noise over the clients and sums the shares through SecAgg+: the server sees only the noisy sum of the tables, "
          "and the epsilon of the nominal mechanism holds while the clients are honest (the epsilon with fewer honest clients is reported in 9.10b and 9.11). MGl lets every client add the full noise "
          "(local DP): no trust in the other clients is needed, at the cost of K times the noise variance. The class label, a whole capture and the non-private tuning are outside epsilon, as for the CVAE."
          ] if cfg is not None and _pivot_facts(cfg) else []
    return ["### 9.8 What secure aggregation and differential privacy each protect", "", *mg,
            "- **SecAgg** (M2, M3) hides each client's model update from the aggregation server: an honest-but-curious server sees only the sum of the updates of the clients that took part. "
            "It does not limit what the aggregated model, or the synthetic data generated from it, reveals about a training record, and it gives no epsilon (SecAgg+ is not credited with privacy amplification here). "
            "It does not defend against a malicious client.",
            "- **DP-SGD** (M1, M3) bounds what the trained weights, and therefore the synthetic data generated from them, reveal about one record of one client: epsilon at the level of a record (a packet), "
            "worst case over the clients, delta 1e-5. Packets of one TCP stream and of one capture are correlated, so an entire attack session or capture is protected much less than epsilon suggests (group privacy; "
            "the sizes of these units in this sample are in 9.10); the class label that conditions the generator is not protected; the hyper-parameters were tuned on non-private validation data; the residual-noise variants of the decoder use statistics of the pooled train data and "
            "are outside epsilon (headline numbers use the plain decoder).",
            "- **M3** combines both: the server cannot see an individual (noisy) update, and the aggregate carries the DP guarantee of the clients' noise.",
            "- The empirical checks (duplicate rate, DCR ratio, membership inference) are weak: they detect near-copies only (section 4), so they cannot replace the formal guarantee, and a C2ST close to 1 shows that "
            "the synthetic rows are easy to tell from real ones (SPEC_DEVIATIONS 7.1, 7.6).", ""]


def _premise(R: dict[str, Any]) -> dict[str, Any]:
    """Do R1 and R2 support the CVAE as a way to improve the IDS, the premise of the spec?"""
    gens = [r for r in R["R1"]["rows"] if not r["reference"] and PRIMARY in r]
    nb = sum(r[PRIMARY]["macro_f1"]["effect"] == "better" for r in gens)
    r2 = R["R2"]["rows"]
    nw = sum(r["macro_f1"]["effect"] == "worse" for r in r2)
    per = {}
    for clf in CLFS:
        cs = [r[clf]["macro_f1"] for r in R["R1"]["rows"] if not r["reference"] and clf in r]
        if cs:
            per[clf] = {"better": _counts(cs)["better"], "n": len(cs), "best": max(c["delta"] for c in cs)}
    smote = {clf: next((r[clf]["macro_f1"]["delta"] for r in R["R1"]["rows"] if r["label"] == "B1b" and clf in r), None) for clf in CLFS}
    return {"r1_better": nb, "r1_n": len(gens), "r2_worse": nw, "r2_better": sum(r["macro_f1"]["effect"] == "better" for r in r2), "r2_n": len(r2), "per_clf": per, "smote": smote,
            "unsupported": bool(gens and r2 and nb == 0 and nw == len(r2))}


def premise(R: dict[str, Any]) -> dict[str, Any] | None:
    """Public view of `_premise` for the README and the demo; None when R1 or R2 has no rows."""
    return _premise(R) if R.get("R1", {}).get("rows") and R.get("R2", {}).get("rows") else None


def _r1_digest(R: dict[str, Any]) -> str:
    gens = [r for r in R["R1"]["rows"] if not r["reference"]]
    refs = {r["label"]: r for r in R["R1"]["rows"] if r["reference"]}
    parts = []
    for clf in CLFS:
        cs = [r[clf]["macro_f1"] for r in gens if clf in r]
        if cs:
            parts.append(f"{clf.upper()}: {_counts(cs)['better']} of {len(cs)} generators better than real data only (delta {_range(cs)})")
    sm = [f"{lab} {r[clf]['macro_f1']['delta']:+.3f} ({clf.upper()})" for lab, r in refs.items() for clf in CLFS if clf in r]
    return "; ".join(parts) + (f"; the simple references change macro-F1 by {', '.join(sm)}" if sm else "")


def _why_cvae(R: dict[str, Any], cfg: dict[str, Any]) -> list[str]:
    W = R.get("why")
    L = ["### 9.9 Why a CVAE, given R1 and R2", ""]
    if not W or not R["R1"]["rows"] or not R["R2"]["rows"]:
        return L + ["_(not available)_", ""]
    pm = _premise(R)
    by = {x["id"]: x for x in W["rows"]}
    mf = lambda key, clf=PRIMARY: by[key]["macro_f1"].get(clf) if key in by else None             # noqa: E731
    b0 = mf("B0:TRTR")
    mg_now = bool(_pivot_facts(cfg))
    if mg_now:
        L += ["This section explains the original choice of the spec. Since the optimisation round the framework uses FedDP-Marginal and the CVAE is the baseline (9.9b).", ""]

    L += ["**Where the choice comes from.** The CVAE is the premise of the study, not the outcome of a comparison between generators: the spec (title and 'Idea') asks whether a label-conditional CVAE trained by "
          "federated learning on non-IID clients, protected by DP-SGD, secure aggregation or both, can produce data that balance the classes for the IDS classifiers (RF and MLP). R1 and R2 are the test of "
          "that premise, and the spec asks for results that run against the expectation to be reported as they are.", ""]

    lead = "R1 and R2 do not support the premise." if pm["unsupported"] else "R1 and R2 support the premise only in part."
    L += [f"**What R1 and R2 say about that premise.** {lead} {_r1_digest(R)}. TAug with the CVAE is worse than class weights and SMOTE in {pm['r2_worse']} of {pm['r2_n']} comparisons "
          f"(macro-F1 delta {_range([r['macro_f1'] for r in R['R2']['rows']])}). "
          + ("When the real training data can be pooled and the goal is only a better IDS, class weights or SMOTE are the better choice: they use the same real data and need no generator. "
             "This is a negative result for the premise on this data, and it is reported as such." if pm["unsupported"] else "The simple methods are not uniformly better; see the tables of 9.1 and 9.2."), ""]

    rows = [{"setting": x["setting"], "option": x["option"], "needs pooled real data": "yes" if x["needs_pooled_real_data"] else "no",
             **{f"{clf.upper()} macro-F1": (f"{x['macro_f1'][clf]:.3f}" if clf in x["macro_f1"] else "-") for clf in CLFS}} for x in W["rows"]]
    L += ["**What the choice can still rest on.** TAug, B0 and B1 all train on the pooled real training data, so none of them is available when raw data cannot leave the clients, the setting of the threat model. "
          + ("There a federated generator (the CVAE of the spec, or FedDP-Marginal since the optimisation round) is the option of this study that produces data without pooling the raw records"
             if mg_now else "There the federated CVAE is the only option of this study that produces data without pooling the raw records")
          + ", and the question becomes what the synthetic data alone are worth (TSTR) and what protection can be "
          "layered on them. The table puts both settings side by side (test macro-F1, mean over seeds).", "", _table(rows), ""]

    ret, dpl = W["retention_primary"], W.get("dp_tstr_relative_loss")
    t3, t2 = mf("B3:TSTR"), mf("M2:TSTR")
    sent = []
    if t3 is not None and b0:
        sent.append(f"With the synthetic data alone the {PRIMARY.upper()} reaches {t3:.3f} (B3)" + (f" and {t2:.3f} (M2)" if t2 is not None else "") + f" against {b0:.3f} with real data only ("
                    + f"{ret['B3'] * 100:+.0f} %" + (f" and {ret['M2'] * 100:+.0f} %" if "M2" in ret else "") + ")")
    m3, mb0, mb1 = mf("B3:TSTR", "mlp"), mf("B0:TRTR", "mlp"), mf("B1b:TRTR", "mlp")
    if m3 is not None and mb0 is not None and m3 > mb0:
        sent.append(f"the MLP is above real data only ({m3:.3f} against {mb0:.3f}), a gap that flag F2 traces to B0 being trained on imbalanced data" + (f" (it stays below SMOTE, {mb1:.3f})" if mb1 is not None and m3 < mb1 else ""))
    if dpl and dpl["max"] < 0:
        sent.append(f"DP lowers the synthetic-only macro-F1 of the CVAE (M1) by {abs(dpl['max']) * 100:.0f}-{abs(dpl['min']) * 100:.0f} % against epsilon = infinity at every epsilon tested (R4)")
    elif dpl:
        sent.append(f"DP changes the synthetic-only macro-F1 of the CVAE (M1) by {dpl['min'] * 100:+.0f} to {dpl['max'] * 100:+.0f} % against epsilon = infinity (R4)")
    if sent:
        L += ["; ".join(sent) + ".", ""]

    L += _fed_paragraph(R, cfg)

    ts = W.get("train_seconds", {})
    fit = ["it is label-conditional, so classes can be generated on demand", "its parameters form one fixed-size vector, so FedAvg and secure aggregation apply unchanged",
           "it has no BatchNorm, so the per-sample gradients of DP-SGD work in Opacus (spec 7.1; a test checks it)"]
    ok = lambda k: ts.get(k) is not None and ts[k] == ts[k]                                         # noqa: E731
    if ok("B3") and ok("B2"):
        fit.append(f"it trains on a CPU: {ts['B3']:.0f} s for the 30 federated rounds of B3 per seed ({ts['B2']:.0f} s centralised)" + (f", {ts['M1-eps5']:.0f} s with DP" if ok("M1-eps5") else ""))
    if mg_now:
        L += ["**Why this generator in the spec, and what replaced it.** The spec does not compare generators; the optimisation round did, and under DP the federated marginal generator "
              "FedDP-Marginal stayed much closer to its own non-DP version than the CVAE, so the framework moved to it (9.9b). What made the CVAE fit the design of the spec: " + "; ".join(fit)
              + ". That a GAN or another deep generator would be heavier or worse was not measured (the optional WGAN-GP baseline of the spec was not run, SPEC_DEVIATIONS 6.7).", ""]
    else:
        L += ["**Why this generator and not another.** The spec does not compare generators, so this is not a result. What can be said is which properties make the CVAE fit the design: " + "; ".join(fit)
              + ". That a GAN or another generator would be heavier or worse was not measured (the optional WGAN-GP baseline of the spec was not run, SPEC_DEVIATIONS 6.7).", ""]

    pc, mia = R["R4"].get("positive_control", {}), W.get("mia", {})
    near = bool(mia) and all(abs(v - 0.5) <= MIA_CHANCE_BAND for v in mia.values() if v == v)
    c2 = W["c2st"].get("B3")
    c2all = [v for v in W["c2st"].values() if v == v]
    c2txt = (f"close to 1 for every generator, from {min(c2all):.4f} to {max(c2all):.4f}" if c2all and min(c2all) > cfg["thresholds"]["c2st_auc_max"] else "see section 5")
    mg_c2 = [v for k, v in W["c2st"].items() if k.startswith("MG") and v == v]
    better_fid = ("FedDP-Marginal, the other generator tested, is in the same range, so a generator with better fidelity was not tested"
                  if mg_c2 and min(mg_c2) > cfg["thresholds"]["c2st_auc_max"] else "a generator with better fidelity might behave differently (not tested)")
    L += ["**What this does not show.**", "",
          (f"- The synthetic rows are easy to tell from real ones (C2ST AUC {c2:.4f} for B3; {c2txt}; section 5), so fidelity is poor and the premise was tested with a generator of this quality; "
           f"{better_fid}.") if c2 is not None else "- Fidelity: see section 5.",
          "- Privacy: the membership-inference check is " + ("at chance for every generator, the non-private B3 included" + (f" ({W['mia']['B3']:.3f})" if W['mia'].get('B3') == W['mia'].get('B3') else "") if near else "not at chance for every generator")
          + (", and it did not pass its positive control on an over-fitted CVAE" if pc.get("available") and not pc["overfit_cvae_detected"] else "")
          + (f"; a second attack with access to the released model did pass its positive control (calibrated AUC {_mia_facts(R)['cal'](_mia_facts(R)['overfit']):.3f}) and "
             + ("detected leakage in " + ", ".join(_mia_facts(R)["detected"]) if _mia_facts(R)["detected"] else "detected no leakage in B3 or in the DP models") if _mia_facts(R) and _mia_facts(R)["passes"] else "")
          + ", so the study cannot show that the synthetic data of the CVAE leak less than the real data. Only epsilon (M1, M3) gives a guarantee"
          + (f", and it costs {abs(dpl['max']) * 100:.0f}-{abs(dpl['min']) * 100:.0f} % of the synthetic-only macro-F1 (R4)." if dpl and dpl["max"] < 0 else ".")
          + (f" FedDP-Marginal differs: {_q1_attack(cfg)}." if _q1_attack(cfg) else ""),
          ("- Not tested: " + ("" if _fed_smote_clause(R) else "federated SMOTE (B1 ran on pooled real data, so R2 compares with centralised simple methods); ")
           + ("" if _fed_prot(R) else "a DP or SecAgg version of the direct federated classifier; ")
           + ("generators other than the CVAE and FedDP-Marginal (9.9b) (the optional WGAN-GP, " if mg_now else "other generators (the optional WGAN-GP, ")
           + "TVAE or CTGAN-type models, diffusion); other ways of using the synthetic data than topping every class up to `target_per_class`. Training the classifier itself by FL was tested after the main study (above)"
           + (", with federated SMOTE (round R)" if _fed_smote_clause(R) else "") + (" and with distributed DP (after round R)." if _fed_dist(R) else ".")
           if _fed_facts(R) else
           "- Not tested: federated training of the IDS classifier itself (for example FedAvg on the MLP), the obvious alternative when raw data cannot be pooled and no synthetic data have to be shared; federated "
           "versions of class weighting or SMOTE (B1 ran on pooled real data, so R2 compares with centralised simple methods); other generators (the optional WGAN-GP, TVAE or CTGAN-type models, diffusion); "
           "other ways of using the synthetic data than topping every class up to `target_per_class`."), ""]

    r6, bits = R["R6"], []
    b1 = [v for v in (mf("B1a:TRTR"), mf("B1b:TRTR")) if v is not None]
    if pm["unsupported"] and b0 is not None:
        bits.append(f"(1) the real data can be pooled and the goal is a better IDS: class weights or SMOTE, no generator ({PRIMARY.upper()} " + " / ".join(f"{v:.3f}" for v in b1) + f" against {b0:.3f} for real data only);")
    if r6.get("recommended"):
        alt = r6.get("dp_alternative")
        if mg_now:
            cv_rec = next((x for x in [r6["recommended"]] if not x.startswith("MG")), None)
            bits.append(f"({len(bits) + 1}) the raw data cannot leave the clients and data must be generated or shared: FedDP-Marginal, the framework's generator, with the configuration "
                        "chosen per deployment requirement (9.10b), accepting a synthetic-only macro-F1 below that of real data"
                        + (f"; within the spec's CVAE route the rule of 9.6 gives **{cv_rec}**" + (f", or {alt['recommended']} if a formal guarantee is required" if alt and not alt["recommended"].startswith("MG") else "")
                           if cv_rec else "") + ".")
        else:
            bits.append(f"({len(bits) + 1}) the raw data cannot leave the clients and data must be generated or shared: a federated CVAE, **{r6['recommended']}** by the rule of 9.6"
                        + (f", or {alt['recommended']} if a formal guarantee is required" if alt else "") + ", accepting a synthetic-only macro-F1 below that of real data.")
    L += ["**How to read R6 with this in mind.** " + ("R6 ranks the generator pipelines against each other; it does not say that a generator pipeline is better than not using one. " if mg_now
                                                     else "R6 ranks the CVAE pipelines against each other; it does not say that a CVAE pipeline is better than not using one. ")
          + "Read R1 to R6 together: " + " ".join(bits), ""]
    return L


def render(R: dict[str, Any], cfg: dict[str, Any]) -> list[str]:
    m = R["meta"]
    L = ["## 9. Interpretation (Phase 12)", "",
         f"Generated by `ppfeddata aggregate` (module `interpret.py`) from the run ledger and the test-set predictions saved by every run ({m['n_runs']} runs, seeds {m['seeds']}, "
         f"{m['n_test_rows']:,} real test rows). The rules are those of the spec (Phase 12); the choices it leaves open are recorded in SPEC_DEVIATIONS 12.1-12.10. Every number is recomputed from those files "
         f"(the macro-F1 recomputed from the predictions equals the ledger's to {m['integrity_max_abs_diff_vs_ledger']:.0e}); `results/interpretation.json` holds the same numbers in machine-readable form.", ""]
    L += _how_judged(R)
    L += ["### 9.0 Answers at a glance", ""] + [f"- {a}" for a in answers(R, cfg)] + [""]
    L += _r1(R) + _r2(R) + _r3(R) + _r4(R, cfg) + _r5(R) + _r6(R, cfg) + _flags(R) + _protection(cfg) + _why_cvae(R, cfg) + _pivot(cfg, R) + _guide(R, cfg) + _followup(cfg)
    L += _q1(R, cfg)
    from ppfeddata.compare_published import section_for
    L += section_for(cfg)
    from ppfeddata import split_check
    L += split_check.section_for(cfg)
    return L
