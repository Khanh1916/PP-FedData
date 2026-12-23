# `src/ppfeddata/` — the package

Everything the CLI runs. Each sub-command of `python -m ppfeddata.cli` (`cli.py`) imports only the modules of its stage. How the pieces fit
together: [docs/ARCHITECTURE.md](../../docs/ARCHITECTURE.md). The modules are listed below by layer, in pipeline order.

## Data preparation (Phases 1-4) — `data/`

| Module | Role |
|---|---|
| `data/inventory.py` | scan the raw CSV files, count rows, assign a capture group to every file (`inventory`) |
| `data/harmonize.py` | harmonise column names, presence matrix, format audit, feature decisions for Gate G1 (`harmonize`) |
| `data/split_sample.py` | group-aware train / val / test split and streaming sampling to the class quotas (`sample`) |
| `data/parse_multi.py` | parse multi-value cells such as "Publish Message,Publish Message" |
| `data/preprocess.py` | fit-on-train encoding, `feature_schema.json`, processed arrays (`preprocess`) |
| `data/normal_extract.py` | round R: the Normal PCAP extracted again with the authors' export settings (two-pass, display filter on the packets sent to the broker), same script, own folder (`extract-normal`) |
| `data/extraction_check.py` | provenance of the raw data (`check-extraction`): the local files against the Kaggle release, the Normal PCAP-to-CSV extraction (`tools/extract_normal_pcap.py`) against the authors' attack CSV, completeness of the Normal CSV, the authors' export settings reproduced, their weight on the results |
| `data/phase0.py` | selection experiment, phase 0 (SPEC_DEVIATIONS C.6): an encoding of the 25 attributes that uses no statistic of the data (attribute rule, public ranges from the field widths of pcapng, IPv4/TCP and MQTT, integer fine bins, full MQTT enumerations, is_na flags), and the measurement representation M (66 columns) every arm of `mg-select` is scored in |

## Checks (Phase 5) — `checks/`

| Module | Role |
|---|---|
| `checks/leakage.py` | leakage and label-reliability checks C1-C5 (`check`) |
| `checks/leakage_report.py` | Markdown report and figures of those checks |

## Evaluation (Phase 6 onward) — `eval/`

| Module | Role |
|---|---|
| `eval/baselines.py` | B0 (real only), B1a (class weights), B1b (SMOTE); data loading shared by every stage; the Markdown table helper |
| `eval/utility.py` | classifiers (RF, MLP), protocols TRTR / TSTR / TAug, utility metrics |
| `eval/fidelity.py` | distances between synthetic and real data, C2ST |
| `eval/privacy.py` | duplicate rate, distance to closest record, membership attack on the synthetic data |
| `eval/overhead.py` | time, bytes per round, peak RAM |
| `eval/stats.py` | stratified bootstrap intervals |
| `eval/compare.py` | paired bootstrap comparisons between runs |
| `eval/dp_check.py` | epsilon of DP-SGD recomputed without Opacus (red flag F5) |
| `eval/runs.py` | the run ledger `results/runs.csv` and per-run predictions, with resume |
| `eval/taug_rare.py` | TAugR: real data + synthetic rows for the rare classes only |

## Generators — `models/`

| Module | Role |
|---|---|
| `models/cvae.py` | conditional VAE over the encoded features (the baseline generator) |
| `models/train.py` | CVAE training loop (reused for the local FL epochs) |
| `models/generate.py` | sampling synthetic rows from a trained CVAE |
| `models/b2.py` | B2: the centralised CVAE, trained and evaluated |
| `models/benchmark.py` | compute benchmark (plain vs DP-SGD) and extrapolation |
| `models/marginal.py` | **FedDP-Marginal**: DP class-conditional marginals, Chow-Liu tree, Gaussian / Skellam noise and accounting, post-processing, sampling |
| `models/marginal_bn.py` | FedDP-Marginal generalised to a per-class Bayesian network (option tested in O3) |

## Federated learning — `fl/` and the partition

| Module | Role |
|---|---|
| `partition.py` | per-class Dirichlet split of the train pool over K clients |
| `group_dp.py` | stream / capture units, unit-aware partition and per-unit cap for group-level DP |
| `fl/core.py` | FedAvg itself, without Flower (unit-testable) |
| `fl/app.py` | Flower ServerApp + ClientApp around `fl/core.py` |
| `fl/run.py` | launch one Flower simulation (Ray) in its own process, with checkpoints |
| `fl/dp_utils.py` | client-side DP-SGD with Opacus and its accounting |
| `fl/dp_stats.py` | DP per-class residual statistics of the CVAE |
| `fl/secagg.py` | Flower SecAgg+ wiring for the CVAE (M2, M3), compact encodings |
| `fl/bandwidth.py` | M2 with uint32 / uint16 masked vectors |
| `fl/dpfedsgd.py` | DP-FedSGD with the noise split over the clients (M3f, simulated) |
| `fl/b3.py`, `fl/m1.py`, `fl/m2.py` | the CVAE configurations B3, M1, M2 / M3 and their reports |
| `fl/k1_check.py` | SPEC_DEVIATIONS C.17: why the one-client gate of B3 fails, three arms retrained without Flower (`b3-k1-check`) |
| `fl/mg_app.py` | the three FedDP-Marginal releases through Flower's real SecAgg+ |

## Experiment control and tuning

| Module | Role |
|---|---|
| `run_experiment.py` | the experiment matrix of `configs/exp/*.yaml` (`run --stage trial / full`) |
| `tune.py` | Optuna search of the CVAE on non-private data (`tune`) |
| `tune_dp.py` | DP search of the CVAE on a one-client proxy (`tune-dp`, `verify-dp`) |
| `tune_dp_full.py` | DP search of the CVAE at full scale, one study per epsilon (`tune-dp-full`) |
| `tune_fedsgd.py` | search and final runs of DP-FedSGD (`tune-fedsgd`) |
| `tune_marginal.py` | settings of FedDP-Marginal chosen on validation (3 seeds), final runs, options and post-processing (`tune-marginal`); `framework_name`: the framework's configuration at each epsilon |
| `privacy_units.py` | group-level DP and honest-client threshold (`privacy-units`) |
| `mg_nodp.py` | FedDP-Marginal without DP, through SecAgg+ and in plain Flower rounds (`mg-nodp`, round Q1) |
| `mg_select.py` | selection experiment (SPEC_DEVIATIONS C.2-C.13, `mg-select`): every number of FedDP-Marginal chosen on validation by a coordinate search with the one-standard-error rule, central or on noisy federated confusion matrices, or by the rule computed from Release 1 alone, in the pooled and the phase-0 encoding;<br><br>the grid of epsilon, the hypotheses H1-H7, the checks, the plan and its counts; `test` and `report` on the points run when `select` has not built the grid (C.10), every test verdict also with the bootstrap over whole TCP streams;<br><br>the report keeps the path of every search and draws validation macro-F1 against the bins (`results/figures/mg_select_bins.png`) |
| `compare_published.py` | section 9.13: published results on this dataset, binary scores from saved predictions, effect of the split and of the identifier columns (`compare-published`) |
| `split_check.py` | section 9.14: the real-data IDS with NORMAL and BCF redrawn by whole capture or by block of the same capture (`split-check`) |
| `noise_signal.py` | SPEC_DEVIATIONS C.15: noise against signal of the two generator routes, from the run specifications, the partitions, the ledger and the pooled training split; trains nothing (`noise-signal`) |
| `ids_followup.py` | IDS-side options and local augmentation (`ids-followup`) |
| `robustness.py` | FedDP-Marginal under other federations and 11 classes, with the CVAE in 11 classes (A3) (`robustness`) |
| `sensitivity.py` | other rare-class quotas (A2), other test groups (A4) and a per-stream cap (A5), each world with the framework at epsilon 5 (`sensitivity`) |
| `fed_classifier.py`, `fed_protected.py` | the IDS itself trained by FL, plain, with federated SMOTE (`FedMLPsm`) and protected (`fed-baseline`) |
| `fed_distributed.py` | the same IDS with distributed DP: DP-FedSGD, the noise split over the clients and summed by SecAgg+ (`fed-baseline --distributed`), against FedDP-Marginal at the same epsilon |
| `mia_model.py`, `mia_marginal.py` | membership attacks with access to the released CVAE / FedDP-Marginal model (`mia`, `mia-marginal`) |

## Analysis and reporting

| Module | Role |
|---|---|
| `aggregate.py` | ledger -> `results/summary.csv`, six figures, `final_report.md`, README blocks (`aggregate`) |
| `interpret.py` | rules R1-R6, red flags, recommendation rule, from the ledger and the predictions |
| `interpret_report.py` | section 9 of the final report, built from `interpret.py` and the JSON results |
| `limitations.py` | the list of limitations shared by the report, the READMEs and the demo |
| `scorecard.py` | every configuration on every metric, Pareto front (`scorecard`) |
| `recommend.py` | configurations that meet a deployment requirement, example IoT scenarios (`recommend`) |
| `md_layout.py` | the layout of every generated report: long paragraphs and lists split into short ones, table values kept on one line (`save_report`) |
| `readme_gen.py` | the generated blocks of README.md and README.vi.md |

## Delivery and plumbing

| Module | Role |
|---|---|
| `cli.py` | the single entry point; one sub-command per stage |
| `utils.py` | config loading, seeding, hashing, logging |
| `demo_lib.py` | the logic of the Streamlit demo (`demo/app.py`), testable without Streamlit |
| `explorer.py`, `explorer_page.html` | the interactive page `docs/index.html`: aggregates of the recorded runs (`results/explorer.json`) and the template with the animation, the charts and the texts in both languages (`explorer`; `aggregate` calls it when the runs behind the page changed) |
| `explorer_svg.py` | the animated picture at the top of the two READMEs (`docs/how_it_works.svg`, `.vi.svg`) and the five steps under "How it works" (`docs/pipeline.svg`, `.vi.svg`), drawn from the same JSON whenever the page is written |
| `acceptance.py` | Definition of Done checked against the files (`accept`) |
| `audit.py` | rows D11-D13 of `accept` (failed checks of the phase reports, noise the clients sent, recorded choices) and the origin of a number (`trace`) |
| `package.py` | reproducibility bundle `results/repro/` (`package`) |
| `__init__.py`, `__main__.py` | package marker; `python -m ppfeddata` |
