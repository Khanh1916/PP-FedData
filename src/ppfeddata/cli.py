"""Unified CLI entry point for PP-FedData."""
from __future__ import annotations

import argparse
import sys

from ppfeddata.utils import setup_logging


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level argument parser."""
    parser = argparse.ArgumentParser(
        prog="ppfeddata",
        description="PP-FedData: Privacy-Preserving Federated Data Generation for IoT IDS",
    )
    parser.add_argument(
        "--config", type=str, default=None, help="Path to YAML config file"
    )
    parser.add_argument(
        "--log-level", type=str, default="INFO", help="Logging level"
    )

    sub = parser.add_subparsers(dest="command", help="Available commands")

    # Phase 1
    sub.add_parser("inventory", help="Scan and inventory raw data files")
    # Phase 2
    p_h = sub.add_parser("harmonize", help="Harmonize schema and audit formats")
    p_h.add_argument("--recompute", action="store_true",
                     help="Redo all streaming statistics instead of using cached CSVs")
    p_h.add_argument("--decisions-only", action="store_true",
                     help="Skip streaming; rebuild feature_decisions.yaml and heatmap from cached CSVs")
    # Phase 3
    p_s = sub.add_parser("sample", help="Group-split and sample data")
    p_s.add_argument("--label-mode", choices=["6class", "11class"], default=None,
                     help="Override label_mode from the config (output goes to data/interim/<mode>/)")
    p_s.add_argument("--no-cache", action="store_true", help="Ignore the pass-A scan cache")
    # Phase 4
    p_p = sub.add_parser("preprocess", help="Parse multi-value cells and preprocess features")
    p_p.add_argument("--label-mode", choices=["6class", "11class"], default=None,
                     help="Override label_mode from the config (reads data/interim/<mode>/)")
    # Phase 5
    p_c = sub.add_parser("check", help="Leakage and label reliability checks")
    p_c.add_argument("--label-mode", choices=["6class", "11class"], default=None)
    # Phase 6
    p_b = sub.add_parser("baseline", help="Run baseline evaluations (B0, B1a, B1b) and write the G3 report")
    p_b.add_argument("--label-mode", choices=["6class", "11class"], default=None)
    p_b.add_argument("--configs", nargs="+", default=None, help="subset of B0-rf B0-mlp B1a-rf B1b-rf B1b-mlp")
    p_b.add_argument("--seeds", nargs="+", type=int, default=None)
    p_b.add_argument("--no-resume", action="store_true", help="re-run runs that are already in results/runs.csv")
    # Phase 7
    p_t = sub.add_parser("tune", help="Optuna hyperparameter tuning for CVAE (resumes from artifacts/optuna_cvae_*.db)")
    p_t.add_argument("--label-mode", choices=["6class", "11class"], default=None)
    p_t.add_argument("--n-trials", type=int, default=None, help="target total number of trials (default tune.n_trials)")
    p_b2 = sub.add_parser("b2", help="Centralised CVAE (B2): train, generate, evaluate TSTR/TAug, fidelity, privacy")
    p_b2.add_argument("--label-mode", choices=["6class", "11class"], default=None)
    p_b2.add_argument("--seeds", nargs="+", type=int, default=None)
    p_b2.add_argument("--no-resume", action="store_true")
    p_bench = sub.add_parser("benchmark", help="7.4 compute benchmark (plain vs DP-SGD epoch time, RAM) -> compute_budget.md")
    p_bench.add_argument("--label-mode", choices=["6class", "11class"], default=None)
    # Phase 8
    p_b3 = sub.add_parser("b3", help="CVAE + FedAvg over non-IID clients (B3): runs, sanity checks and report")
    p_b3.add_argument("--label-mode", choices=["6class", "11class"], default=None)
    p_b3.add_argument("--seeds", nargs="+", type=int, default=None)
    p_b3.add_argument("--no-resume", action="store_true")
    p_b3.add_argument("--skip-sanity", action="store_true", help="skip the single-client / IID / resume sanity runs")
    p_b3.add_argument("--report-only", action="store_true", help="only rewrite the report and its figures from the finished runs (no training)")
    # Phase 9
    p_m1 = sub.add_parser("m1", help="CVAE + FedAvg + client-side DP-SGD (M1): runs, sanity checks and report")
    p_m1.add_argument("--label-mode", choices=["6class", "11class"], default=None)
    p_m1.add_argument("--eps", nargs="+", type=float, default=None, help="target epsilons (default dp.epsilons)")
    p_m1.add_argument("--seeds", nargs="+", type=int, default=None)
    p_m1.add_argument("--no-resume", action="store_true")
    p_m1.add_argument("--skip-sanity", action="store_true")
    p_m1.add_argument("--tuned", action="store_true", help="use the DP-specific hyper-parameters selected in configs/best_cvae_dp.yaml")
    p_td = sub.add_parser("tune-dp", help="Optuna search of the CVAE hyper-parameters under client-side DP-SGD (single-client proxy)")
    p_td.add_argument("--label-mode", choices=["6class", "11class"], default=None)
    p_td.add_argument("--eps", type=float, default=5.0)
    p_td.add_argument("--n-trials", type=int, default=24, help="target total number of trials")
    p_vd = sub.add_parser("verify-dp", help="Real FL runs (one seed) of the best DP-search trials; selects the winner on validation")
    p_vd.add_argument("--trials", nargs="+", type=int, required=True)
    p_vd.add_argument("--eps", type=float, default=5.0)
    p_vd.add_argument("--label-mode", choices=["6class", "11class"], default=None)
    # Phase 10
    p_m2 = sub.add_parser("m2", help="CVAE + FedAvg + secure aggregation (M2): runs and ledger rows")
    p_m2.add_argument("--label-mode", choices=["6class", "11class"], default=None)
    p_m2.add_argument("--seeds", nargs="+", type=int, default=None)
    p_m2.add_argument("--no-resume", action="store_true")
    p_m3 = sub.add_parser("m3", help="CVAE + FedAvg + client-side DP + secure aggregation (M3): runs and ledger rows")
    p_m3.add_argument("--label-mode", choices=["6class", "11class"], default=None)
    p_m3.add_argument("--eps", type=float, default=5.0)
    p_m3.add_argument("--seeds", nargs="+", type=int, default=None)
    p_m3.add_argument("--no-resume", action="store_true")
    p_m3.add_argument("--untuned", action="store_true", help="use the Phase 7 hyper-parameters instead of the DP-specific ones")
    p_sc = sub.add_parser("secagg-check", help="T-SA1/T-SA2/T-SA3 on real data (seed 0): secure vs plain per round, masked vectors, a dropping client")
    p_sc.add_argument("--label-mode", choices=["6class", "11class"], default=None)
    p_sc.add_argument("--seed", type=int, default=0)
    p_sc.add_argument("--rounds", type=int, default=None)
    p_sc.add_argument("--no-resume", action="store_true")
    p_sr = sub.add_parser("secagg-report", help="Write results/reports/m2_m3_secagg.md from the ledger and the check results")
    p_sr.add_argument("--label-mode", choices=["6class", "11class"], default=None)
    p_sr.add_argument("--eps", type=float, default=5.0)
    p_sr.add_argument("--untuned", action="store_true")
    # Phase 11
    p_run = sub.add_parser("run", help="Run the experiment matrix of configs/exp/*.yaml. stage trial = one seed in an isolated workspace (Gate G4); "
                                       "stage full = all seeds in the main workspace, needs --approve-g4")
    p_run.add_argument("--stage", choices=["trial", "full"], default="trial")
    p_run.add_argument("--label-mode", choices=["6class", "11class"], default=None)
    p_run.add_argument("--seeds", nargs="+", type=int, default=None, help="default: config seeds (trial: the first one)")
    p_run.add_argument("--only", nargs="+", default=None, help="configuration ids, e.g. M1-eps5 M3")
    p_run.add_argument("--groups", nargs="+", choices=["matrix", "reference", "extension"], default=["matrix"])
    p_run.add_argument("--workspace", choices=["main", "trial"], default=None, help="default: trial for stage trial, main for stage full")
    p_run.add_argument("--dry-run", action="store_true", help="print the plan only")
    p_run.add_argument("--no-resume", action="store_true")
    p_run.add_argument("--approve-g4", action="store_true", help="the user has read results/reports/g4_trial.md and agrees to the full run")
    p_run.add_argument("--report", action="store_true", help="only rewrite results/reports/g4_trial.md from the saved trial session (nothing is run)")
    p_ag = sub.add_parser("aggregate", help="Summarise the run ledger: results/summary.csv, the six figures and results/reports/final_report.md; then the interactive page docs/index.html if its data changed")
    p_ag.add_argument("--label-mode", choices=["6class", "11class"], default=None)
    p_ag.add_argument("--runs-csv", default=None, help="ledger to summarise (default compute.runs_csv)")
    p_ag.add_argument("--artifacts-dir", default=None, help="artifacts of that ledger (default compute.artifacts_dir)")
    p_ag.add_argument("--out-dir", default=None, help="write summary.csv, figures/ and reports/ here instead of results/ (e.g. for a preview)")
    p_ag.add_argument("--no-interpret", action="store_true", help="skip the Phase 12 interpretation (R1-R6, red flags, recommendation); it re-reads every prediction file and bootstraps, ~30 s")
    p_ag.add_argument("--n-boot", type=int, default=None, help="bootstrap resamples of the interpretation (default eval.bootstrap)")
    # Phase 13
    p_demo = sub.add_parser("demo", help="Launch the Streamlit demo (demo/app.py); needs results/ and artifacts/ from the experiments")
    p_demo.add_argument("--port", type=int, default=None, help="server port (default: Streamlit's, 8501)")
    p_demo.add_argument("--headless", action="store_true", help="do not open a browser window")
    p_ac = sub.add_parser("accept", help="Check the Definition of Done of the spec against the files of the repository -> results/reports/dod_checklist.md (exit 1 if a row FAILS)")
    p_ac.add_argument("--label-mode", choices=["6class", "11class"], default=None)
    p_ac.add_argument("--no-regenerate", action="store_true", help="do not re-run `aggregate` into a scratch folder to compare the final report with what the code produces (about 40 s)")
    p_tr = sub.add_parser("trace", help="Where a number comes from: every stored value that rounds to it, with its file, its place and the command that writes the file")
    p_tr.add_argument("number", help="as written in the text, e.g. 0.425 or 7.6%%")
    p_tr.add_argument("--grep", nargs="+", default=[], metavar="WORD", help="only places whose name holds every word, e.g. MGr-eps5 macro_f1 (without words a short number is found somewhere by chance)")
    p_fc = sub.add_parser("fed-baseline", help="Train the IDS classifier itself by FedAvg on the same non-IID clients as B3 (and the pooled controls) -> results/fed_classifier.json; run `aggregate` after it")
    p_fc.add_argument("--label-mode", choices=["6class", "11class"], default=None)
    p_fc.add_argument("--seeds", nargs="+", type=int, default=None, help="default: config seeds")
    p_fc.add_argument("--only", nargs="+", default=None, help="subset of FedMLP FedMLPcw CentMLP CentMLPcw, or FedMLPsm (federated SMOTE, round R)")
    p_fc.add_argument("--merge", action="store_true", help="add the classifiers to results/fed_classifier.json and keep the rest of it")
    p_fc.add_argument("--protected", action="store_true", help="instead: tune the class-weighted FedAvg MLP on validation and run it with SecAgg numerics, DP (eps 1, 5, 10) and both -> adds `tuning` and `protected` to results/fed_classifier.json (run after the plain baseline)")
    p_fc.add_argument("--distributed", action="store_true", help="instead: the class-weighted MLP by DP-FedSGD with the noise split over the clients and summed by SecAgg+ (distributed DP, eps 1, 5, 10), "
                      "tuned on validation at eps 5 -> adds `distributed` to results/fed_classifier.json (run after --protected)")
    p_mi = sub.add_parser("mia", help="Membership inference with access to the released model (loss-based, calibrated by a reference model) with positive controls: B3 and M1 on random halves of the train pool -> results/mia_model.json")
    p_mi.add_argument("--label-mode", choices=["6class", "11class"], default=None)
    p_mi.add_argument("--seeds", nargs="+", type=int, default=None)
    p_mi.add_argument("--configs", nargs="+", default=None, help="subset of B3 M1-eps1 M1-eps5 M1-eps10")
    p_mi.add_argument("--controls-only", action="store_true", help="only the centralised positive controls")
    p_sc = sub.add_parser("scorecard", help="Optimisation round O0: scorecard of B3, M1, M2, M3 on every metric and their Pareto front -> results/scorecard.json, results/reports/scorecard.md (run after `aggregate`)")
    p_sc.add_argument("--label-mode", choices=["6class", "11class"], default=None)
    p_sc.add_argument("--freeze-baseline", action="store_true", help="also save it as results/scorecard_baseline.json, the reference of the later stages (refused when it exists)")
    p_tf = sub.add_parser("tune-dp-full", help="Optimisation O1: DP search at full scale (real FL runs, seed 0), one Optuna study per epsilon, also over rounds, local epochs, class weights and the DP residual statistics; validation only -> configs/best_cvae_dp_full.yaml")
    p_tf.add_argument("--eps", nargs="+", type=float, default=None, help="default dp.epsilons")
    p_tf.add_argument("--n-trials", type=int, default=30, help="trials per epsilon (resumable)")
    p_tf.add_argument("--final", action="store_true", help="instead: train the best trial of each epsilon with every seed as M1o-t<n>-eps<e> and M3o-... (with SecAgg) into the run ledger; run `aggregate` and `scorecard` after it")
    p_tf.add_argument("--seeds", nargs="+", type=int, default=None)
    p_tg = sub.add_parser("tune-fedsgd", help="Optimisation O2(a): M3-distributed = DP-FedSGD with the noise split over SecAgg (in-process simulation); search per epsilon on validation (seed 0) -> configs/best_cvae_fedsgd.yaml")
    p_tg.add_argument("--eps", nargs="+", type=float, default=None, help="default dp.epsilons")
    p_tg.add_argument("--n-trials", type=int, default=12, help="trials per epsilon (resumable; 12 by the budget cut of O1.8)")
    p_tg.add_argument("--final", action="store_true", help="instead: train the best trial of each epsilon with every seed as M3f-t<n>-eps<e> into the run ledger; run `aggregate` and `scorecard` after it")
    p_tg.add_argument("--seeds", nargs="+", type=int, default=None)
    p_tg.add_argument("--threads", type=int, default=4, help="torch threads")
    p_sb = sub.add_parser("secagg-bits", help="Optimisation O2 (bandwidth): M2 with the masked vectors sent as uint32 (c32, same aggregate) or uint16 (c16, 2^13 quantisation levels) instead of Flower's int64 -> results/runs.csv (M2-c32, M2-c16); `--m3-eps` also runs the O1 winner at that epsilon with SecAgg+ and the level")
    p_sb.add_argument("--levels", nargs="+", choices=["c32", "c16"], default=None)
    p_sb.add_argument("--seeds", nargs="+", type=int, default=None)
    p_sb.add_argument("--m3-eps", type=float, default=None, help="also M3o at this epsilon (needs configs/best_cvae_dp_full.yaml)")
    p_tm = sub.add_parser("tune-marginal", help="Optimisation O3: second generator = federated DP marginals + Chow-Liu tree; grid (coarse bins x budget split) per epsilon on validation (seed 0) -> configs/best_marginal.yaml; `--final`: every seed as MGd-eps<e> (distributed noise via SecAgg) and MGl-eps<e> (local DP)")
    p_tm.add_argument("--eps", nargs="+", type=float, default=None, help="default dp.epsilons")
    p_tm.add_argument("--final", action="store_true")
    p_tm.add_argument("--refine", action="store_true", help="O3 extra: post-processing of the released tree (smoothing, fused marginals + IPF, root by mutual information), 3 seeds on validation -> configs/best_marginal_refine.yaml")
    p_tm.add_argument("--bn", action="store_true", help="O3(b): try the per-class Bayesian-network options one at a time and their combinations, 3 seeds on validation -> configs/best_marginal_bn.yaml")
    p_tm.add_argument("--seeds", nargs="+", type=int, default=None)
    p_tm.add_argument("--jobs", type=int, default=-1, help="RF jobs of the validation scoring")
    p_rc = sub.add_parser("recommend", help="Optimisation O4: configurations of the scorecard that meet a deployment requirement and their front; without options: the example IoT scenarios -> results/recommend.json, results/reports/recommend.md, results/reports/recommend.html (run after `scorecard`)")
    p_rc.add_argument("--untrusted-server", action="store_true", help="the aggregator must not see a client's update in the clear")
    p_rc.add_argument("--untrusted-clients", action="store_true", help="clients may collude: distributed DP counts with a single honest client")
    p_rc.add_argument("--max-eps", type=float, default=None)
    p_rc.add_argument("--max-mb-round", type=float, default=None)
    p_rc.add_argument("--max-mb-total", type=float, default=None)
    p_rc.add_argument("--max-rounds", type=int, default=None)
    p_rc.add_argument("--priority", choices=["macro", "binary", "rare"], default="macro")
    p_rc.add_argument("--min-rare-recall", type=float, default=None)
    p_rc.add_argument("--honest-clients", type=int, default=None, help="distributed DP must hold with only this many honest clients (measured curve)")
    p_rc.add_argument("--max-mia", type=float, default=None, help="calibrated model-access MIA AUC must stay below this (not attacked = excluded)")
    p_ex = sub.add_parser("explorer", help="SPEC_DEVIATIONS C.19: interactive page of the study in one HTML file (English / Vietnamese, no server): FedDP-Marginal animated step by step with the counts, noise and tree of the recorded runs, and charts that follow epsilon and the class; trains nothing; `aggregate` updates it by itself -> results/explorer.json, docs/index.html, docs/how_it_works*.svg")
    p_ex.add_argument("--render-only", action="store_true", help="only rebuild docs/index.html, docs/how_it_works*.svg and docs/pipeline*.svg from results/explorer.json (needs no run artifacts)")
    p_mm = sub.add_parser("mia-marginal", help="Optimisation O3(a): membership inference with access to the released FedDP-Marginal tables (log-likelihood, calibrated by a reference model), positive controls without noise -> results/mia_marginal.json")
    p_mm.add_argument("--seeds", nargs="+", type=int, default=None)
    p_mm.add_argument("--eps", nargs="+", type=float, default=None, help="epsilons of the released configurations, default dp.epsilons (round R adds 0.5, 2, 20)")
    p_rb = sub.add_parser("robustness", help="Optimisation O4: FedDP-Marginal under other federations (Dirichlet alpha 0.1 / 10, 10 / 20 clients) and with 11 classes -> results/robustness.json, results/reports/robustness.md")
    p_rb.add_argument("--report-only", action="store_true", help="only rewrite the report from the ledger")
    p_pu = sub.add_parser("privacy-units", help="Follow-up round P1: group-level DP (TCP stream, capture) and honest-client threshold for FedDP-Marginal; m chosen on validation (3 seeds), then 3 seeds through Flower SecAgg+ -> configs/best_group_dp.yaml, results/runs.csv, results/reports/privacy_units.md")
    p_pu.add_argument("--stage", choices=["all", "search", "final", "report"], default="all")
    p_ce = sub.add_parser("check-extraction", help="Provenance of the raw data: the local files against the Kaggle release (network), the group's PCAP-to-CSV extraction (tools/extract_normal_pcap.py) against the authors' attack CSV, the Normal CSV (frames 1..N, rows recorded), the Normal PCAP (packets = rows, byte-identical re-extraction), the authors' export settings reproduced, the weight of the broker-sent Normal rows on the results; needs TShark -> results/data_provenance.json, results/reports/data_provenance.md")
    p_ce.add_argument("--extractor", default="tools/extract_normal_pcap.py")
    p_ce.add_argument("--stages", nargs="+", choices=["kaggle", "method", "normal_csv", "normal_pcap", "recipe", "impact", "normal_authors"],
                      default=["kaggle", "method", "normal_csv", "normal_pcap", "recipe", "impact"])
    p_ce.add_argument("--only", nargs="+", default=None, help="attack captures (CSV names without .csv) for the method and recipe checks; default all")
    p_ce.add_argument("--reextract", nargs="+", default=["NormalData31.pcap", "NormalData50.pcap", "NormalData1.pcap"],
                      help="Normal PCAP files to extract again and compare byte by byte")
    p_xn = sub.add_parser("extract-normal", help="Round R: extract the Normal PCAP again with the authors' export settings (two-pass, display filter ip.dst==<broker>) into NormalData/CSV_Authors_Settings, with the same script (tools/extract_normal_pcap.py); resumable; needs TShark")
    p_xn.add_argument("--extractor", default="tools/extract_normal_pcap.py")
    p_xn.add_argument("--broker", default=None, help="the broker's address; default the one found by check-extraction (results/data_provenance.json)")
    p_xn.add_argument("--out-dir", default=None, help="folder under NormalData, default CSV_Authors_Settings")
    sub.add_parser("compare-published", help="Section 9.13: published results on this dataset (configs/published_results.yaml), the study's saved predictions scored on their binary tasks, and how much the split and the identifier columns move the real-data IDS -> results/compare_published.json, results/reports/compare_published.md (no ledger row)")
    sub.add_parser("noise-signal", help="SPEC_DEVIATIONS C.15: noise against signal of the two generator routes, from the run specifications, the partitions, the ledger and the pooled training split (DP-SGD steps of the CVAE routes, sigma by rounds for M1, the cells of the FedDP-Marginal releases); trains nothing -> results/noise_signal.json, results/reports/noise_signal.md (no ledger row)")
    p_k1 = sub.add_parser("b3-k1-check", help="SPEC_DEVIATIONS C.17: why the B3 one-client gate fails: three arms retrained without Flower "
                          "(fresh Adam per round as B3-k1, one Adam, B2 without early stopping), seeds 0-2, validation loss after every epoch, "
                          "resumable; no ledger row -> results/b3_k1_check.json, results/reports/b3_k1_check.md")
    p_k1.add_argument("--seeds", nargs="+", type=int, default=[0, 1, 2])
    p_k1.add_argument("--report-only", action="store_true", help="only rewrite the report from results/b3_k1_check.json (no training)")
    p_k1.add_argument("--force", action="store_true", help="retrain every arm instead of continuing from the stored ones")
    sub.add_parser("split-check", help="Section 9.14: the real-data IDS with the classes that have several captures redrawn by whole capture or by block of the same capture, to measure how much testing on the same capture moves the score -> results/split_check.json, results/reports/split_check.md (no ledger row)")
    p_nd = sub.add_parser("mg-nodp", help="Round Q1: FedDP-Marginal without DP, through Flower SecAgg+ (MGs-nodp) and in plain Flower rounds (MGp-nodp); bins chosen on validation (3 seeds), 3 seeds each, membership attack -> configs/best_marginal_nodp.yaml, results/runs.csv, results/mia_marginal.json, results/reports/mg_nodp.md")
    p_nd.add_argument("--stage", choices=["all", "search", "final", "mia", "report"], default="all")
    p_ms = sub.add_parser("mg-select", help="Selection experiment (SPEC_DEVIATIONS C.2-C.10): FedDP-Marginal with the pooled encoding and the phase-0 encoding, each chosen on the pooled validation split, by a federated selection and by the Release-1 rule; 18 seeds, one-standard-error rule, epsilon grid by stop rules, test once. Stages: plan (counts, runs nothing), measure, rf, pilot (epsilon 1), select, hyp-n, hyp-block, test, checks, report -> <work_dir>/mg_select/, results/mg_select.json, results/reports/mg_select.md (no ledger row)")
    p_ms.add_argument("--stage", choices=["plan", "measure", "rf", "pilot", "select", "hyp-n", "hyp-block", "test", "checks", "report"], default="plan")
    p_ms.add_argument("--approve", action="store_true", help="needed by every stage that trains generators beyond `measure`: a person has read the plan and approved the cost")
    p_ms.add_argument("--workers", type=int, default=None, help="parallel seed processes (default: CPU count / 4)")
    p_ms.add_argument("--encs", nargs="+", choices=["PO", "P0"], default=["PO", "P0"])
    p_ms.add_argument("--eps", nargs="+", type=float, default=None, help="stage select: only these epsilons (default: the whole grid by the stop rules)")
    p_if = sub.add_parser("ids-followup", help="Follow-up round P2: IDS-side options on synthetic data (all rows, class-probability weights chosen on validation) and local augmentation at each client -> results/ids_followup.json, results/reports/ids_followup.md")
    p_if.add_argument("--items", nargs="+", choices=["5", "6"], default=["5", "6"])
    p_tr = sub.add_parser("taug-rare", help="Optimisation round: TAugR = real data + synthetic rows for the rare classes only, ratio chosen on validation (seed 0), from the saved synthetic sets of the scorecard generators -> results/runs.csv (`<prefix>-TAugR-<clf>`); run `aggregate` and `scorecard` after it")
    p_tr.add_argument("--prefixes", nargs="+", default=None, help="generator prefixes, default the valid rows of the scorecard")
    p_tr.add_argument("--seeds", nargs="+", type=int, default=None)
    p_se = sub.add_parser("sensitivity", help="Extensions A2 (rare-class train quotas, round R), A4 (other split_seed) and A5 (max_rows_per_stream): re-run Phase 3-4, B0, B3, MGs-eps5 (and M1-eps5 for A5) in separate worlds, then write results/sensitivity.json and results/reports/sensitivity.md")
    p_se.add_argument("--tags", nargs="+", default=None, help="worlds to run, default all: A4-s1 A4-s2 A5-cap20 A2-r10 A2-r200")
    p_se.add_argument("--report-only", action="store_true", help="do not run anything, only rewrite the report from the worlds that exist")
    p_se.add_argument("--seeds", nargs="+", type=int, default=None)
    p_pk = sub.add_parser("package", help="Reproducibility bundle: results/repro/ (pip freeze, configs, environment, checksums), the feature schema next to the split manifests, requirements-lock.txt")
    p_pk.add_argument("--label-mode", choices=["6class", "11class"], default=None)
    p_pk.add_argument("--out-dir", default=None, help="default results/repro")
    p_pk.add_argument("--no-update-lock", action="store_true", help="do not rewrite requirements-lock.txt")

    return parser


def main(argv: list[str] | None = None) -> None:
    """Main CLI entry point."""
    parser = build_parser()
    args = parser.parse_args(argv)
    logger = setup_logging(args.log_level)

    if args.command is None:
        parser.print_help()
        sys.exit(0)

    logger.info("Command: %s", args.command)

    from ppfeddata.utils import load_config

    def cmd_inventory(a):
        from ppfeddata.data.inventory import run_inventory
        c = load_config(a.config)
        result = run_inventory(c)
        if result["verification_errors"]:
            logger.error("Verification FAILED")
            sys.exit(1)
        logger.info("Inventory complete. Groups per subclass:")
        print(result["group_counts_df"].to_string(index=False))
        if result["low_group_warnings"]:
            for w in result["low_group_warnings"]:
                logger.warning(w)

    def cmd_harmonize(a):
        from ppfeddata.data.harmonize import run_harmonize
        c = load_config(a.config)
        result = run_harmonize(c, recompute=a.recompute, decisions_only=a.decisions_only)
        logger.info("Harmonize complete.")
        if result["suspects"]:
            logger.warning("SUSPECT columns found:")
            for col, reason in result["suspects"]:
                logger.warning("  %s: %s", col, reason)

    def cmd_sample(a):
        from ppfeddata.data.split_sample import QuotaError, run_sample
        c = load_config(a.config)
        if a.label_mode:
            c["label_mode"] = a.label_mode
        try:
            m = run_sample(c, use_cache=not a.no_cache)
        except QuotaError as e:
            logger.error("STOP: %s", e)
            raise SystemExit(2)
        logger.info("rows=%s peak_rss_gb=%s", m["rows"], m["peak_rss_gb"])

    def cmd_preprocess(a):
        from ppfeddata.data.preprocess import run_preprocess
        c = load_config(a.config)
        if a.label_mode:
            c["label_mode"] = a.label_mode
        s = run_preprocess(c)
        logger.info("D=%d, is_na flags=%d, diagnostic features=%d", s["n_features"], s["n_na_flags"],
                    s["diagnostic"]["n_features"])
        for split, dist in s["class_distribution"].items():
            logger.info("%s: %s", split, dist)

    def cmd_check(a):
        from ppfeddata.checks.leakage import run_leakage
        c = load_config(a.config)
        if a.label_mode:
            c["label_mode"] = a.label_mode
        r = run_leakage(c)
        logger.info("reference macro-F1 on val: %.4f", r["results"]["reference"]["macro_f1"][0])

    def cmd_baseline(a):
        from ppfeddata.eval.baselines import run_baselines, write_g3_report
        c = load_config(a.config)
        if a.label_mode:
            c["label_mode"] = a.label_mode
        run_baselines(c, a.configs, a.seeds, resume=not a.no_resume)
        gate = write_g3_report(c)
        logger.info("G3 checks: %s", gate)

    def cmd_tune(a):
        from ppfeddata.tune import run_tune
        c = load_config(a.config)
        if a.label_mode:
            c["label_mode"] = a.label_mode
        r = run_tune(c, a.n_trials)
        logger.info("best: %s", r)

    def cmd_b2(a):
        from ppfeddata.models.b2 import run_b2, write_b2_report
        c = load_config(a.config)
        if a.label_mode:
            c["label_mode"] = a.label_mode
        run_b2(c, a.seeds, resume=not a.no_resume)
        logger.info("B2 gate: %s", write_b2_report(c))

    def cmd_b3(a):
        from ppfeddata.fl.b3 import run_b3, run_sanity, write_b3_report
        c = load_config(a.config)
        if a.label_mode:
            c["label_mode"] = a.label_mode
        if not a.report_only:
            run_b3(c, a.seeds, resume=not a.no_resume)
            if not a.skip_sanity:
                run_sanity(c, resume=not a.no_resume)
        logger.info("B3 gate: %s", write_b3_report(c))

    def cmd_m1(a):
        from ppfeddata.fl.m1 import run_dp_sanity, run_m1, write_m1_report
        c = load_config(a.config)
        if a.label_mode:
            c["label_mode"] = a.label_mode
        run_m1(c, a.eps, a.seeds, resume=not a.no_resume, tuned=a.tuned)
        if not a.skip_sanity and not a.tuned:
            run_dp_sanity(c, resume=not a.no_resume)
        logger.info("M1 gate: %s", write_m1_report(c, tuned=a.tuned))

    def cmd_tune_dp(a):
        from ppfeddata.tune_dp import run_tune_dp
        c = load_config(a.config)
        if a.label_mode:
            c["label_mode"] = a.label_mode
        run_tune_dp(c, a.eps, a.n_trials)

    def cmd_verify_dp(a):
        from ppfeddata.fl.m1 import choose_dp_candidate, verify_dp_candidates
        c = load_config(a.config)
        if a.label_mode:
            c["label_mode"] = a.label_mode
        verify_dp_candidates(c, a.trials, a.eps)
        logger.info("selected: %s", choose_dp_candidate(c, a.trials, a.eps))

    def cmd_m2(a):
        from ppfeddata.fl.m2 import run_m2
        c = load_config(a.config)
        if a.label_mode:
            c["label_mode"] = a.label_mode
        run_m2(c, a.seeds, resume=not a.no_resume)

    def cmd_m3(a):
        from ppfeddata.fl.m2 import run_m3
        c = load_config(a.config)
        if a.label_mode:
            c["label_mode"] = a.label_mode
        run_m3(c, a.eps, a.seeds, resume=not a.no_resume, tuned=not a.untuned)

    def cmd_secagg_check(a):
        from ppfeddata.fl.m2 import run_checks
        c = load_config(a.config)
        if a.label_mode:
            c["label_mode"] = a.label_mode
        r = run_checks(c, a.seed, resume=not a.no_resume, rounds=a.rounds)
        logger.info("T-SA1 largest aggregation error %.2e (bound %.2e); T-SA2 largest |rho| %.4f; T-SA3 clients per round %s", r["tsa1"]["agg_err_max"],
                    r["tsa1"]["error_bound"], max(abs(x["rho"]) for x in r["tsa2"]), r["tsa3"]["n_clients_per_round"])

    def cmd_secagg_report(a):
        from ppfeddata.fl.m2 import write_secagg_report
        c = load_config(a.config)
        if a.label_mode:
            c["label_mode"] = a.label_mode
        logger.info("Phase 10 gate: %s", write_secagg_report(c, eps=a.eps, tuned=not a.untuned))

    def cmd_run(a):
        from ppfeddata.run_experiment import execute, load_matrix, write_trial_report
        c = load_config(a.config)
        if a.label_mode:
            c["label_mode"] = a.label_mode
        exps = load_matrix()
        seeds = a.seeds if a.seeds is not None else list(c["seeds"])
        if a.report:
            from ppfeddata.run_experiment import status_path, workspace_cfg
            import json as _json
            session = _json.loads(status_path(workspace_cfg(c, "trial")).read_text(encoding="utf-8"))
            logger.info("trial report: %s", write_trial_report(c, session, exps))
            return
        try:
            session = execute(c, exps, seeds, stage=a.stage, workspace=a.workspace, approved=a.approve_g4, groups=tuple(a.groups), only=a.only,
                              resume=not a.no_resume, dry_run=a.dry_run)
        except PermissionError as e:
            logger.error("%s", e)
            raise SystemExit(3)
        if a.stage == "trial" and not a.dry_run and session["workspace"] == "trial":
            logger.info("trial report: %s", write_trial_report(c, session, exps))
        if any(r["status"] in ("failed", "incomplete") for r in session["items"]):
            raise SystemExit(1)

    def cmd_aggregate(a):
        from ppfeddata.aggregate import aggregate
        c = load_config(a.config)
        if a.label_mode:
            c["label_mode"] = a.label_mode
        if a.runs_csv:
            c["compute"]["runs_csv"] = a.runs_csv
        if a.artifacts_dir:
            c["compute"]["artifacts_dir"] = a.artifacts_dir
        out = aggregate(c, out_dir=a.out_dir, with_interpretation=not a.no_interpret, n_boot=a.n_boot)
        logger.info("aggregate: %s", out)
        if a.out_dir is None and out["interpretation"]:                    # the page shows the results that were just written
            from ppfeddata.explorer import refresh
            logger.info("interactive page (docs/index.html): %s", refresh(c))

    def cmd_demo(a):
        import subprocess
        from pathlib import Path

        try:
            import streamlit  # noqa: F401
        except ImportError:
            logger.error("streamlit is not installed: pip install -r requirements.txt")
            raise SystemExit(2)
        root = Path(__file__).resolve().parents[2]
        # no usage statistics even if the environment or a user config of Streamlit turns them on (.streamlit/config.toml says the same)
        cmd = [sys.executable, "-m", "streamlit", "run", str(root / "demo" / "app.py"), "--browser.gatherUsageStats", "false"]
        if a.port:
            cmd += ["--server.port", str(a.port)]
        if a.headless:
            cmd += ["--server.headless", "true"]
        if a.config:
            cmd += ["--", "--config", str(Path(a.config).resolve())]
        logger.info("launching: %s", " ".join(cmd))
        raise SystemExit(subprocess.run(cmd, cwd=root).returncode)

    def cmd_accept(a):
        from ppfeddata.acceptance import write_report
        c = load_config(a.config)
        if a.label_mode:
            c["label_mode"] = a.label_mode
        path, items = write_report(c, regenerate=not a.no_regenerate)
        for i in items:
            logger.info("%-4s %-8s %s", i.id, i.status, i.criterion)
        logger.info("written: %s", path)
        if any(i.status == "FAIL" for i in items):
            raise SystemExit(1)

    def cmd_trace(a):
        from ppfeddata.audit import trace
        hits = trace(a.number, a.grep)
        for h in hits[:40]:
            print(f"{h['value']:<12.6g} {h['file']}  {h['where']}  <- {h['command']}")
        print(f"{len(hits)} stored values round to {a.number}" + (" (the first 40 are listed: add words with --grep)" if len(hits) > 40 else ""))
        if not hits:
            raise SystemExit(1)

    def cmd_fed_baseline(a):
        from ppfeddata.fed_classifier import NAMES, run_all
        c = load_config(a.config)
        if a.label_mode:
            c["label_mode"] = a.label_mode
        if a.protected:
            from ppfeddata.fed_protected import run_all as run_protected
            r = run_protected(c, seeds=a.seeds)
            for n, v in r["protected"]["classifiers"].items():
                logger.info("%s: macro-F1 %.4f +- %.4f, recall of the rare classes %.3f%s", n, v["macro_f1_mean"], v["macro_f1_std"], v["rare_recall_mean"],
                            f", epsilon max {v['dp']['eps_max_over_seeds']:.3f}" if "dp" in v else "")
            return
        if a.distributed:
            from ppfeddata.fed_distributed import run_all as run_distributed
            r = run_distributed(c, seeds=a.seeds)
            for n, v in r["distributed"]["classifiers"].items():
                d = v["dp"]
                logger.info("%s: macro-F1 %.4f +- %.4f, recall of the rare classes %.3f, %s, %d rounds", n, v["macro_f1_mean"], v["macro_f1_std"], v["rare_recall_mean"],
                            "no noise" if d["eps_max_over_seeds"] is None else f"epsilon max {d['eps_max_over_seeds']:.3f} (one honest client {d['eps_one_honest']:.1f})", d["rounds"])
            return
        r = run_all(c, seeds=a.seeds, names=tuple(a.only) if a.only else NAMES, merge=a.merge)
        for n, v in r["classifiers"].items():
            logger.info("%s: macro-F1 %.4f +- %.4f, recall of the rare classes %.3f", n, v["macro_f1_mean"], v["macro_f1_std"], v["rare_recall_mean"])

    def cmd_mia(a):
        from ppfeddata.mia_model import CONFIGS, run_all
        c = load_config(a.config)
        if a.label_mode:
            c["label_mode"] = a.label_mode
        r = run_all(c, seeds=a.seeds, configs=() if a.controls_only else tuple(a.configs or CONFIGS))
        for n, v in {**r["controls"], **r["configs"]}.items():
            logger.info("%s: calibrated AUC %.3f (rare %.3f), plain %.3f", n, v["calibrated"]["auc_mean"]["mean"], v["calibrated"].get("auc_rare_mean", {}).get("mean", float("nan")), v["plain"]["auc_mean"]["mean"])

    def cmd_scorecard(a):
        from ppfeddata.scorecard import run
        c = load_config(a.config)
        if a.label_mode:
            c["label_mode"] = a.label_mode
        sc = run(c, freeze_baseline=a.freeze_baseline)
        logger.info("scorecard: front %s", ", ".join(sc["front"]))

    def cmd_tune_dp_full(a):
        from ppfeddata.tune_dp_full import run_final, run_search
        c = load_config(a.config)
        if a.final:
            logger.info("O1 final runs: %s", run_final(c, a.eps, a.seeds))
            return
        for e in (a.eps or c["dp"]["epsilons"]):
            y = run_search(c, float(e), n_trials=a.n_trials)
            s = y.get("searches", {}).get(f"eps{float(e):g}", {})
            logger.info("eps %g: best trial %s, val macro-F1 %s (%s; anchor %s)", e, s.get("best_trial"), s.get("val_macro_f1"), s.get("variant"), s.get("anchor_val_macro_f1"))

    def cmd_tune_fedsgd(a):
        import torch

        from ppfeddata.tune_fedsgd import run_final, run_search
        torch.set_num_threads(int(a.threads))
        c = load_config(a.config)
        if a.final:
            logger.info("O2 DP-FedSGD final runs: %s", run_final(c, a.eps, a.seeds))
            return
        for e in (a.eps or c["dp"]["epsilons"]):
            y = run_search(c, float(e), n_trials=a.n_trials)
            s = y.get("searches", {}).get(f"eps{float(e):g}", {})
            logger.info("fedsgd eps %g: best trial %s, val macro-F1 %s (%s; anchor %s)", e, s.get("best_trial"), s.get("val_macro_f1"), s.get("variant"), s.get("anchor_val_macro_f1"))

    def cmd_secagg_bits(a):
        from ppfeddata.fl.bandwidth import run_m2_levels, run_m3o_level
        c = load_config(a.config)
        logger.info("O2 bandwidth: %s", run_m2_levels(c, a.levels, a.seeds))
        if a.m3_eps is not None:
            for lv in a.levels or ["c16"]:
                logger.info("O2 bandwidth: %s", run_m3o_level(c, a.m3_eps, lv, a.seeds))

    def cmd_tune_marginal(a):
        from ppfeddata.tune_marginal import run_final, search, search_bn, search_refine
        c = load_config(a.config)
        if a.refine:
            for e, s_ in search_refine(c, a.eps, n_jobs=a.jobs)["searches"].items():
                logger.info("MG-refine %s: chosen %s", e, s_["chosen"])
            return
        if a.bn:
            for e, s_ in search_bn(c, a.eps, n_jobs=a.jobs)["searches"].items():
                logger.info("MG-bn %s: chosen %s", e, s_["chosen"])
            return
        if a.final:
            logger.info("O3 final runs: %s", run_final(c, a.eps, a.seeds))
            return
        for e, s in search(c, a.eps, n_jobs=a.jobs)["searches"].items():
            logger.info("MG %s: best %s, val macro-F1 %.4f", e, s["best"], s["val_macro_f1"])

    def cmd_recommend(a):
        from ppfeddata.recommend import Requirement, run
        c = load_config(a.config)
        custom = any([a.untrusted_server, a.untrusted_clients, a.max_eps is not None, a.max_mb_round is not None, a.max_mb_total is not None,
                      a.max_rounds is not None, a.priority != "macro", a.min_rare_recall is not None, a.honest_clients is not None, a.max_mia is not None])
        req = Requirement("custom", not a.untrusted_server, not a.untrusted_clients, a.max_eps, a.max_mb_round, a.max_mb_total, a.max_rounds,
                          a.priority, a.min_rare_recall, honest_clients=a.honest_clients, max_mia=a.max_mia) if custom else None
        for r in run(c, req):
            b = r["best"]
            logger.info("%s: %s", r["requirement"]["name"], f"{b['label']} ({r['priority_metric']} {b.get(r['priority_metric']):.3f}, epsilon {b['eps_eff']:.3g}); "
                        f"front {[x['label'] for x in r['front']]}; command: {r['command']}" if b else "no valid configuration meets it")

    def cmd_explorer(a):
        from ppfeddata.explorer import run
        logger.info("explorer: %s", run(load_config(a.config), render_only=a.render_only))

    def cmd_mia_marginal(a):
        from ppfeddata.mia_marginal import run_all
        r = run_all(load_config(a.config), seeds=a.seeds, eps_list=a.eps)
        for n, v in {**r["controls"], **r["configs"]}.items():
            logger.info("%s: calibrated AUC %.3f, plain %.3f", n, v["calibrated"]["auc_mean"]["mean"], v["plain"]["auc_mean"]["mean"])

    def cmd_robustness(a):
        from ppfeddata.robustness import report, run
        c = load_config(a.config)
        out = report(c) if a.report_only else run(c)
        logger.info("robustness: %d federation rows, %d local rows, %d 11-class rows", len(out["federation_distributed"]), len(out["federation_local"]), len(out["eleven_classes"]))

    def cmd_privacy_units(a):
        from ppfeddata import privacy_units as pu
        c = load_config(a.config)
        if a.stage in ("all", "search"):
            pu.search(c)
        if a.stage in ("all", "final"):
            logger.info("P1 runs: %s", pu.final(c))
        out = pu.report(c)
        logger.info("P1: %d unit rows, %d threshold rows", len(out["units"]), len(out["thresholds"]))

    def cmd_check_extraction(a):
        from ppfeddata.data.extraction_check import run
        out = run(load_config(a.config), a.extractor, tuple(a.stages), a.only, a.reextract)
        logger.info("check-extraction: %d method rows, %d Normal captures", len(out.get("method") or []), len(out.get("normal_csv") or []))

    def cmd_extract_normal(a):
        import json
        from pathlib import Path

        from ppfeddata.data.extraction_check import broker_from
        from ppfeddata.data.normal_extract import OUT_DIR, extract_all
        c = load_config(a.config)
        pv = Path(c["compute"]["runs_csv"]).parent / "data_provenance.json"
        broker = a.broker or (broker_from(json.loads(pv.read_text(encoding="utf-8"))) if pv.exists() else None)
        if not broker:
            raise SystemExit("the broker's address is unknown: pass --broker or run check-extraction first")
        res = extract_all(Path(c["paths"]["raw_root"]), a.extractor, broker, a.out_dir or OUT_DIR)
        logger.info("extract-normal: %d captures, %s rows, statuses %s", len(res), sum(int(r.get("Rows") or 0) for r in res),
                    sorted({str(r.get("Status")) for r in res}))

    def cmd_mg_nodp(a):
        from ppfeddata import mg_nodp as nd
        c = load_config(a.config)
        if a.stage in ("all", "search"):
            nd.search(c)
        if a.stage in ("all", "final"):
            logger.info("Q1 runs: %s", nd.final(c))
        if a.stage in ("all", "mia"):
            nd.mia(c)
        out = nd.report(c)
        logger.info("Q1: bins %s, SecAgg+ cost %s, same release %s", out["bins"], out["secagg_cost"], out["same_release"])

    def cmd_mg_select(a):
        import json as _json

        import logging as _logging

        from ppfeddata import mg_select as ms
        c = load_config(a.config)
        # every stage also logs to <work_dir>/mg_select/run.log, next to state.json: a stage stopped midway is resumed by running the
        # same command again (each evaluation is cached and the state is saved after each step)
        log_path = ms.state_path(c).parent / "run.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        fh = _logging.FileHandler(log_path, encoding="utf-8")
        fh.setFormatter(_logging.Formatter("%(asctime)s | %(name)s | %(levelname)s | %(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
        _logging.getLogger("ppfeddata").addHandler(fh)
        heavy = {"rf", "pilot", "select", "hyp-n", "hyp-block", "test", "checks"}
        if a.stage in heavy and not a.approve:
            logger.error("mg-select --stage %s trains generators: read `mg-select --stage plan` first, then pass --approve", a.stage)
            sys.exit(2)
        if a.stage == "plan":
            out = ms.plan(c, timing=ms.load_state(c).get("timing"))
            p = ms.state_path(c).parent / "plan.json"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(_json.dumps(out, indent=1, default=str), encoding="utf-8")
            print(ms.plan_text(out))
            return
        # the memory budget that the rows' upper limit and the forest's chunk of trees follow is recorded at the first stage and reused on
        # every later stage and resume, so they do not depend on the memory free at the moment (SPEC_DEVIATIONS C.8 (d), C.9)
        st0 = ms.load_state(c)
        runner = ms.Runner(c, workers=a.workers, memory_budget=st0.get("memory_budget_bytes"))
        if "memory_budget_bytes" not in st0:
            st0["memory_budget_bytes"] = runner.memory_budget
            ms.save_state(c, st0)
        logger.info("mg-select: memory budget %.2f GB (recorded in the state)", runner.memory_budget / 2 ** 30)
        if a.stage == "measure":
            st = ms.load_state(c)
            st["timing"] = ms.measure(c, runner)
            ms.save_state(c, st)
            print(_json.dumps(st["timing"], indent=1, default=str))
        elif a.stage == "rf":
            ms.run_rf(c, runner)
        elif a.stage == "pilot":
            ms.run_pilot(c, runner, a.encs)
        elif a.stage == "select":
            ms.run_select(c, runner, a.encs, only=a.eps)
        elif a.stage == "hyp-n":
            ms.run_hyp_n(c, runner, a.encs)
        elif a.stage == "hyp-block":
            ms.run_hyp_block(c, runner, a.encs)
        elif a.stage == "test":
            ms.run_test(c, runner)
        elif a.stage == "checks":
            ms.run_checks(c, runner)
        elif a.stage == "report":
            out = ms.report(c, runner)
            logger.info("mg-select report: %s", out.get("paths"))
        logger.info("mg-select %s: %d configurations run (%d seed runs, %.0f s)", a.stage, runner.n_eval, runner.n_seed_runs, runner.seconds)

    def cmd_compare_published(a):
        from ppfeddata.compare_published import run
        out = run(load_config(a.config))
        logger.info("compare-published: macro-F1 %s", {f"{r['split']}/{r['identifiers']}": round(r["macro_f1"], 3) for r in out["protocol"]})

    def cmd_noise_signal(a):
        from ppfeddata.noise_signal import run
        out = run(load_config(a.config))
        logger.info("noise-signal: %d CVAE and %d FedDP-Marginal configurations", len(out["cvae"]), len(out["marginal"]))

    def cmd_b3_k1_check(a):
        from ppfeddata.fl import k1_check
        c = load_config(a.config)
        if a.report_only:
            logger.info("b3-k1-check: report %s", k1_check.report_only(c))
            return
        d = k1_check.run(c, seeds=a.seeds, force=a.force)
        logger.info("b3-k1-check: %d arms, same rule %s", len(d["arms"]),
                    {k: round(v["fl_vs_b2"], 4) for k, v in d["summary"].get("same_rule", {}).items()})

    def cmd_split_check(a):
        from ppfeddata.split_check import run
        out = run(load_config(a.config))
        logger.info("split-check: macro-F1 %s", {k: round(v["macro_f1"], 3) for k, v in out["arms"].items()})

    def cmd_ids_followup(a):
        from ppfeddata.ids_followup import run
        out = run(load_config(a.config), tuple(a.items))
        logger.info("P2: %s", sorted(out))

    def cmd_taug_rare(a):
        from ppfeddata.eval.taug_rare import run
        c = load_config(a.config)
        for p, r in run(c, a.prefixes, a.seeds).items():
            logger.info("TAugR %s: ratio %s", p, r or "(already done)")

    def cmd_sensitivity(a):
        from ppfeddata.sensitivity import SCENARIOS, report, run_world
        c = load_config(a.config)
        tags = a.tags or list(SCENARIOS)
        if not a.report_only:
            for t in tags:
                logger.info("sensitivity world %s", t)
                run_world(c, t, a.seeds)
        r = report(c, tags)
        logger.info("sensitivity: %d worlds in the report", len(r["worlds"]))

    def cmd_package(a):
        from ppfeddata.package import package
        c = load_config(a.config)
        if a.label_mode:
            c["label_mode"] = a.label_mode
        r = package(c, out_dir=a.out_dir, update_lock=not a.no_update_lock)
        logger.info("package: %s", r)
        if r["missing"]:
            logger.warning("not found (not hashed): %s", r["missing"])

    def cmd_benchmark(a):
        from ppfeddata.models.benchmark import run_benchmark
        c = load_config(a.config)
        if a.label_mode:
            c["label_mode"] = a.label_mode
        run_benchmark(c)

    # Dispatch to subcommands
    dispatch = {
        "inventory": cmd_inventory,
        "harmonize": cmd_harmonize,
        "sample": cmd_sample,
        "preprocess": cmd_preprocess,
        "check": cmd_check,
        "baseline": cmd_baseline,
        "tune": cmd_tune,
        "b2": cmd_b2,
        "b3": cmd_b3,
        "m1": cmd_m1,
        "tune-dp": cmd_tune_dp,
        "verify-dp": cmd_verify_dp,
        "m2": cmd_m2,
        "m3": cmd_m3,
        "secagg-check": cmd_secagg_check,
        "secagg-report": cmd_secagg_report,
        "run": cmd_run,
        "aggregate": cmd_aggregate,
        "benchmark": cmd_benchmark,
        "demo": cmd_demo,
        "package": cmd_package,
        "fed-baseline": cmd_fed_baseline,
        "sensitivity": cmd_sensitivity,
        "mia": cmd_mia,
        "scorecard": cmd_scorecard,
        "tune-dp-full": cmd_tune_dp_full,
        "taug-rare": cmd_taug_rare,
        "tune-fedsgd": cmd_tune_fedsgd,
        "secagg-bits": cmd_secagg_bits,
        "tune-marginal": cmd_tune_marginal,
        "recommend": cmd_recommend,
        "explorer": cmd_explorer,
        "ids-followup": cmd_ids_followup,
        "privacy-units": cmd_privacy_units,
        "mg-nodp": cmd_mg_nodp,
        "mg-select": cmd_mg_select,
        "compare-published": cmd_compare_published,
        "split-check": cmd_split_check,
        "noise-signal": cmd_noise_signal,
        "b3-k1-check": cmd_b3_k1_check,
        "check-extraction": cmd_check_extraction,
        "extract-normal": cmd_extract_normal,
        "robustness": cmd_robustness,
        "mia-marginal": cmd_mia_marginal,
        "accept": cmd_accept,
        "trace": cmd_trace,
    }
    handler = dispatch.get(args.command)
    if handler is None:
        logger.info("Command '%s' is not yet implemented.", args.command)
        sys.exit(0)
    handler(args)


if __name__ == "__main__":
    main()
