# `results/` — what the study produced

Every file here is **written by a command**; do not edit them by hand (change the code and re-run the command). Start with
[`reports/final_report.md`](reports/final_report.md): section 9.0 summarises everything. How results flow from runs to reports:
[docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md), section 6.

Not committed (too large, rebuilt by the runs): `runs.csv` (the run ledger: one row per configuration, protocol, classifier and seed) and
`summary.csv` (mean and std per configuration, written by `aggregate`).

## Reports — `reports/`

| File | Command | Content |
|---|---|---|
| `final_report.md` | `aggregate` | **the main report**: tables, figures, interpretation R1-R6 and red flags (section 9), limitations (section 10) |
| `recommend.md`, `recommend.html` | `recommend` | which configuration for which deployment requirement; the HTML page has the same filters |
| `scorecard.md` | `scorecard` | every configuration on every metric and the Pareto front |
| `privacy_units.md` | `privacy-units` | group-level DP (stream, capture) and honest-client threshold of FedDP-Marginal |
| `mg_select.md` | `mg-select --stage report` | how every number of FedDP-Marginal is chosen, at the points run (SPEC_DEVIATIONS C.2-C.13): the configuration each arm chose, comparisons on test (bootstrap over rows and over whole TCP streams), stop references, forest settings, search paths, privacy of the selection, hypotheses |
| `mg_nodp.md` | `mg-nodp` | FedDP-Marginal without DP, plain and through SecAgg+: the protection matrix, the cost of DP and of SecAgg+, the attack |
| `compare_published.md` | `compare-published` | published results on this dataset, the closest binary tasks, what the split and the identifier columns do to the score, how each study was read, where the decisions on the other citing works are |
| `split_check.md` | `split-check` | the real-data IDS with NORMAL and BCF tested on unseen captures or on blocks of their training captures, rows drawn and scores per seed |
| `noise_signal.md` | `noise-signal` | noise against signal of the two generator routes: DP-SGD per step and per class, the noise multiplier of M1 by number of rounds, the FedDP-Marginal cells against the true counts (SPEC_DEVIATIONS C.15) |
| `ids_followup.md` | `ids-followup` | IDS-side options and local augmentation at each client |
| `robustness.md` | `robustness` | FedDP-Marginal under other federations and 11 classes, the CVAE in 11 classes (A3) |
| `sensitivity.md` | `sensitivity` | other rare-class quotas (A2), other test groups (A4) and a per-stream cap (A5) |
| `data_provenance.md` | `check-extraction` | where the raw data come from: the files against the Kaggle release, the Normal CSV extracted from PCAP (complete, reproducible), the method checked on the attack captures, the authors' export settings reproduced, their weight on the results |
| `g1_feature_review.md` | `harmonize` | column formats and feature decisions (Gate G1) |
| `leakage_report.md` | `check` | leakage and label-reliability checks C1-C5 (Gate G2) |
| `g3_baseline.md` | `baseline` | baselines B0, B1a, B1b (Gate G3) |
| `b2_cvae.md` | `b2` | centralised CVAE |
| `compute_budget.md` | `benchmark` | measured cost of one epoch and extrapolation |
| `b3_k1_check.md` | `b3-k1-check` | why the one-client gate of B3 fails in round R: three arms retrained on three seeds, the recorded runs reproduced, the same evaluation rule on both sides (SPEC_DEVIATIONS C.17) |
| `b3_fl.md`, `b3_fl_11class.md` | `b3`, `b3 --label-mode 11class` | CVAE with non-IID FedAvg: the main study (6 classes) and the 11-class run of extension A3 (SPEC_DEVIATIONS C.16) |
| `m1_dp.md`, `m1_dp_tuned.md` | `m1`, `m1 --tuned` | CVAE with client-side DP-SGD (Phase 7 and DP-specific hyper-parameters) |
| `m2_m3_secagg.md` | `secagg-report` | CVAE with SecAgg+ (M2) and DP + SecAgg+ (M3), checks T-SA1-3 |
| `g4_trial.md` | `run --stage trial` | one-seed trial of the whole matrix (Gate G4) and run times |
| `dod_checklist.md` | `accept` | the spec's Definition of Done, item by item, and the failed checks of the phase reports |
| `clean_install.md` | written by hand | record of the re-run of Phases 1-5 on a clean copy (item D10) |

## Machine-readable results

| File | Command | Content |
|---|---|---|
| `interpretation.json` | `aggregate` | every number of section 9 of the report (rules, intervals, red flags) |
| `scorecard.json`, `scorecard_baseline.json` | `scorecard`, `scorecard --freeze-baseline` | scorecard rows and the frozen reference of the optimisation round |
| `recommend.json` | `recommend` | requirement, front and pick of every example scenario |
| `explorer.json` | `aggregate` (when its data changed), `explorer` | what the interactive page `docs/index.html` and the animated picture of the READMEs show: scores, confusion matrices, histograms of the attributes per class, packets per gateway, and for seed 0 the counts and noise of one attribute and the tree at each epsilon; aggregates only, no data row (SPEC_DEVIATIONS C.19) |
| `privacy_units.json` | `privacy-units` | rows of the P1 tables |
| `mg_select.json` | `mg-select --stage report` | every number of `reports/mg_select.md`, the path of every search (each configuration scored) and the rule each seed computed from its Release 1 |
| `mg_nodp.json` | `mg-nodp` | rows and paired comparisons of round Q1 (section 9.12 of the report) |
| `compare_published.json` | `compare-published` | the protocol measurement per seed and the binary scores behind section 9.13 of the report (no ledger row) |
| `split_check.json` | `split-check` | the scores per seed behind section 9.14 of the report (no ledger row) |
| `b3_k1_check.json` | `b3-k1-check` | the validation loss after every epoch of each arm and seed, the recorded values it is compared with, and every number of `reports/b3_k1_check.md` (no ledger row) |
| `noise_signal.json` | `noise-signal` | every number of `reports/noise_signal.md`, per gateway and seed for the CVAE routes (no ledger row) |
| `ids_followup.json` | `ids-followup` | rows of the P2 tables, per client |
| `robustness.json` | `robustness` | federations and 11-class results |
| `sensitivity.json` | `sensitivity` | A2 / A4 / A5 verdicts |
| `mia_model.json` | `mia` | membership attack on the released CVAE models, positive controls |
| `mia_marginal.json` | `mia-marginal`, `mg-nodp` | membership attack on the released FedDP-Marginal tables, positive controls; `mg-nodp` adds the tables released without DP (round Q1) |
| `fed_classifier.json` | `fed-baseline` | the IDS trained directly by FL (plain, federated SMOTE, protected, with distributed DP) |
| `data_provenance.json` | `check-extraction` | every number of `data_provenance.md` (counts, shares, scores, hashes; no data row) |

## Figures — `figures/`

| File | Command | Shows |
|---|---|---|
| `f1_by_config.png`, `recall_rare_classes.png`, `utility_privacy.png`, `fidelity_vs_eps.png`, `overhead.png`, `pareto.png` | `aggregate` | the six figures of the final report |
| `presence_heatmap.png` | `harmonize` | which columns exist in which source |
| `c3_single_feature.png`, `c3b_leave_one_out.png`, `c4_split_gap.png` | `check` | leakage checks |
| `partition_alpha0.5_seed0.png`, `fl_convergence.png` | `b3` | class share per client, FL convergence (6 classes) |
| `partition_alpha0.5_seed0_11class.png` | `b3 --label-mode 11class` | class share per client in the 11-class run of extension A3 |
| `utility_privacy_m1.png`, `utility_privacy_m1_tuned.png` | `m1`, `m1 --tuned` | utility against epsilon for M1 |
| `secagg_checks.png` | `secagg-report` | secure vs plain aggregation per round |
| `mg_select_bins.png`, `mg_select_bins.pdf` | `mg-select --stage report` | validation macro-F1 in the last sweep of the fine and the coarse bins of each search, with the threshold of the one-standard-error rule |

## Data descriptions and reproducibility

| Path | Command | Content |
|---|---|---|
| `manifests/split_manifest_6class.json`, `manifests/split_manifest_11class.json` | `sample` | capture groups of each split, counts, hashes, library versions (no data row) |
| `manifests/feature_schema_6class.json` | `package` | encoding of every feature (copy of the processed schema) |
| `repro/` | `package` | `pip_freeze.txt`, copy of `configs/`, `environment.json`, `MANIFEST.json` (SHA-256 of the results) |
