# Log of deviations from the PP-FedData spec (since v1.1)

**English** | [Tiếng Việt](SPEC_DEVIATIONS.vi.md) · Spec: [PP-FedData_Implementation_Spec.md](PP-FedData_Implementation_Spec.md)

This file records every place where the code or an actual decision **differs** from spec v1.1, with the evidence. Purpose: revise the spec once into
**v1.2 at G2** without having to remember.

Every new row is added at the end of the table of its Phase; the table keeps the first sentence of a long decision, and its full text stands under the
table in a section with the code of the row. The numbers come from `data/inventory/*.csv`, `configs/feature_decisions.yaml`,
`data/interim/6class/split_manifest.json`.

> **Update 2026-10-03 (G2):** every row with status `APPROVED`/`OWN CHOICE` below has been folded into spec v1.2 (see the Change history section of `PP-FedData_Implementation_Spec.md`). This file is kept as the evidence log; no `OPEN` row remains (3.5, 3.6, 4.10, 4.11, 5.4, 5.5 were settled or handled on 2026-10-03; one follow-up remains: the `pip freeze` lock file in Phases 7-8 and the OTHER/NONE test in Phase 7).

> **Update 2026-10-05 (spec v1.3):**
>
> - every `APPROVED`, `RECORDED`, `FIXED`, `HANDLED`, `CLOSED`, `DECIDED` row of Phases 6-13 has been folded into spec v1.3 (see the Change history of
>   `PP-FedData_Implementation_Spec.md`; the spec holds only rules, the measurements and results stay in this file and in `results/`).
> - The `OPEN` rows (6.3 done in 7.7, 6.7 optional WGAN-GP, 7.6, 13.10) and the A2-A5 work are not folded in, because they have no conclusion yet.
> - This file is still the evidence log: the code, the reports and the tests cite its row numbers, so it is not deleted.

Status: `APPROVED` = the user agreed (G1 or in the conversation), `OWN CHOICE` = chosen by the implementer, to be confirmed by the user
when reviewing v1.2, `OPEN` = not settled.

## Phase 2 - Schema harmonisation, format audit

| # | Spec v1.1 says | Actual / change | Evidence | Status |
|---|---|---|---|---|
| 2.1 | Generate `feature_decisions.yaml` with default rules | The SUSPECT flags are **generated from the numbers**, not hard-coded; added a token audit (`token_audit.csv`), duplicated column pairs (`duplicate_pairs.csv`), a column-order check (`header_check.csv`) | Header: 522 files, 0 order mismatches | APPROVED |
| 2.2 | Drop `requested_qos` if empty >99.9% in every class | The condition **does not hold**: INVALID_DoS has 16.6% values. The column is kept; Normal has only 40 SUBSCRIBE packets | `presence_matrix.csv`, `token_audit.csv` | APPROVED |
| 2.3 | `_1` and `_2` of the duplicated column names are both features | `frame_length_on_wire_1`, `clean_session_flag_1` are copies of `_2` (equal on 14,044,724/14,044,724 and 2,028,233/2,028,233 Attack rows); Normal leaves `_1` empty. Drop `_1`, keep `_2` | `duplicate_pairs.csv` | APPROVED |
| 2.4 | `multi_value: {message_type: first+count, numeric_multi: sum}` | **`first_only`**, `n_mqtt_msgs` dropped. The Normal extraction script uses `-E occurrence=f`, so Normal has 0% multi-value cells, Attack 1.58% (`message_type`) | `format_audit.csv` | APPROVED (G1) |
| 2.5 | (not mentioned) | `message_type`, `qos_level_1/2`, `requested_qos`: Normal uses **numeric codes**, Attack uses Wireshark **text labels**. A mapping table `VALUE_MAPS`/`canonical_token` is needed; 27 `message_type` tokens cannot be mapped (1.19e-06) | `token_audit.csv` | APPROVED |
| 2.6 | (not mentioned) | Binary flags: Normal `True/False`, Attack `Set/Not set`; the parser maps both to 0/1 | `format_audit.csv` | APPROVED |
| 2.7 | SUSPECT: empty-share difference >0.95 or a clearly different format | Added the "parent event" rule (`PARENT_EVENT`): a child column empty in Normal because Normal does not use that feature is **not** SUSPECT (`will_message_length`, `will_topic_length`, `requested_qos`); added a minimum count threshold `token_min_count=100`; only values **present only in Normal** are flagged (values present only in Attack are attack behaviour) | `will_flag` present on 0.075 of the Normal rows, Normal `will_flag` 3,427,904 `False` | APPROVED (G1) |
| 2.8 | Time features: compare percentiles, a skewed column → SUSPECT | Rule based on the p25/p50/p75/p99 ratio between the two sources, threshold 10. `time_since_first_frame_in_this_tcp_stream` is flagged (p99 ×9883); exported as a **`diagnostic`** column (excluded from the main set, Phase 4 still exports it for C3 to measure) | `time_feature_audit.csv` | APPROVED (G1), final decision at G2 |
| 2.9 | (not mentioned) | Normal's `protocol` has 14 protocols not seen in Attack (STP, LOOP, SSDP, CDP...), 0.476% of the tokens, present in all 49 captures. **Filter `protocol ∈ {TCP, MQTT}` for both Normal and Attack** (Phase 3) | `token_audit.csv`, measured on 49 captures | APPROVED (G1) |
| 2.10 | (not mentioned) | The user's decisions are stored in `harmonize.user_overrides`/`row_filters`/`g1_log` in `default.yaml`; rerunning `harmonize` does not overwrite them | `configs/default.yaml` | APPROVED |

## Phase 3 - Group split and sampling

| # | Spec v1.1 says | Actual / change | Evidence | Status |
|---|---|---|---|---|
| 3.1 | Reservoir sampling | Random row indices chosen in advance without replacement (same distribution, one read pass, deterministic); feasible because the row count of every file is known from Phase 1 | `split_sample.py` | OWN CHOICE |
| 3.2 | Write `data/interim/{train,val,test}.parquet` | Write `data/interim/<label_mode>/...` so that 6 classes and 11 classes do not overwrite each other | `split_manifest.json` | OWN CHOICE |
| 3.3 | Block split: cut into blocks, drop `gap_rows` buffer rows | **Added**: drop the TCP streams that span several blocks (`split.drop_cross_block_streams`). Without this step: 27 streams (1,324/130,500 rows) sit in several splits. The price: 1.2%-9.9% of the eligible rows of each subclass are removed (SYN_DDoS: 49,375 rows, 9.92%) | `split_manifest.json` (`cross_block`) | OWN CHOICE, to be written in the limitations |
| 3.4 | "No group in more than one split" | For a block-split subclass, `group_id` = `<file>#blkNN`; the original file is in `source_file`; added the assert "no stream in more than one split" | manifest: `streams_in_multiple_splits = {}` | OWN CHOICE |
| 3.5 | Limitations to state | Added: 8/11 subclasses have only 1 capture file → their test/val are consecutive blocks of the same capture (not another capture); the `protocol` filter removes 128 RIPv2 rows of Attack (SYN_DDoS) | `group_counts.csv`, manifest (now in the limitations list of spec v1.2) | APPROVED |
| 3.6 | Pin the libraries after installing (item 0.7) | Extra `pip install`: pyarrow 25.0.1, psutil 7.2.2, scikit-learn 1.9.1, scipy 1.18.1, joblib 1.6.0. The actual `numpy` is 2.3.2 (pandas 2.3.1) while `requirements.txt` pins `numpy<2.0`: the tested environment differs from the declared one. `torch`, `flwr`, `opacus` not installed yet | `pip` Handled 2026-10-03: a dry-run install of torch 2.14.1, flwr 1.39.0, opacus 1.6.0, numpy 2.5.3, scikit-learn 1.9.1, pyarrow 25.0.1 together has no conflict, so `requirements.txt` becomes `numpy>=1.26,<3`. The `pip freeze` lock is made in Phases 7-8 after the real install (a dry run does not prove that the Flower/Opacus APIs work). | HANDLED |
| 3.7 | `split_manifest.json` in `data/` (not committed) | A shareable copy is also written to `results/manifests/split_manifest_<mode>.json` (tracked by git): only group ids, counts, hashes, no data rows and no machine paths | `paths.shared_manifest_dir` | OWN CHOICE |
| 3.8 | `raw_root` set directly in `default.yaml` (spec section 3 used a personal machine path) | `default.yaml` holds only a placeholder path; the real path is in `configs/local.yaml` (ignored by git, deep-merged) or the `PPFEDDATA_RAW_ROOT` environment variable. The example path in the spec itself is replaced by a placeholder too. The git history from PR #2 still has the old path | `utils.load_config` | APPROVED |
| 3.9 | `config_hash` (item 0.4) | `config_hash` **leaves out the `paths` section** so that the same experiment has the same hash on every machine | `utils.config_hash` | OWN CHOICE |
| 3.10 | (not mentioned) | `sample` refuses to run without `feature_decisions.yaml` (before, it dropped the filter silently); the manifest also records the python/numpy/pandas/pyarrow versions because the Parquet hash depends on them | `split_sample.py` | OWN CHOICE |

## Phase 4 - Input notes (review of the 6-class interim data, 130,500 rows)

Not deviations from the spec yet, but things Phase 4 must handle (measured on `data/interim/6class/*.parquet`). **All 4 items are handled and tested** (`tests/test_preprocess.py`).

| # | Finding | What Phase 4 must do |
|---|---|---|
| 4.1 | `time_delta_from_previous_displayed_frame` has 2 small negative values (minimum -1e-6) | Clip to 0 before `log1p` and record the number of clipped rows (spec: "time columns are non-negative") |
| 4.2 | Near-constant columns: `password_length` is always 8 when present, `will_topic_length` always 15, `user_name_length` only 3-9 | Standardisation must handle std = 0 (scale = 1), with a test |
| 4.3 | Multi-value cells are still in the interim data (`message_type` 4,071 cells, `topic_length` 3,912 cells, ...) because Phase 3 keeps the raw values | `parse_multi` takes the first element (`multi_policy: first_only`) |
| 4.4 | Token survey: 0 unmapped tokens in the 6-class sample; 11 `message_type` codes | Truncated cells still go to `OTHER` for other runs (11-class sample, other seeds) |

## Phase 4 - Deviations and results

| # | Spec v1.1 says | Actual / change | Evidence | Status |
|---|---|---|---|---|
| 4.5 | `<col>_is_na` flag only when the empty share lies in (0.5%; 99.5%); fill 0, then log1p and standardise over the whole column | <a id="row-45"></a>**Ultra-sparse** columns (empty ≥ 99.5% but not 100%) use the statistics of the rows where they apply, empty rows = 0 after standardisation, and **get a flag**. [full text below](#45) | below | OWN CHOICE |
| 4.6 | `multi_value: first+count`, `sum` | `first_only` for every column (already in 2.4); `n_mqtt_msgs` not produced | `parse_multi.first_values` | APPROVED (G1) |
| 4.7 | Write `data/processed/{train,val,test}.npz` | Write `data/processed/<label_mode>/`, with `X_diag` (`diagnostic` columns), `stream_id`, `class11`, `feature_schema.json`, `label_map.json`, `preprocessor.joblib` | `preprocess.run_preprocess` | OWN CHOICE |
| 4.8 | `feature_schema.json` lists the numeric/binary/categorical/na-flag blocks | Contiguous column layout: `[numeric][binary][na_flag][categorical]`, every block with `start`, `width`, so that the CVAE output splits by type (MSE, BCE, CE) | `feature_schema.json` | OWN CHOICE |
| 4.9 | `inverse_transform_block` | Added `inverse_transform(X)` for the whole table: NaN when the flag = 1 or the category is `NONE`. A column without a flag (empty < 0.5%) keeps the fill value 0, read as "not applicable" | `preprocess.py` | OWN CHOICE |
| 4.10 | `log1p` if skew > 2 | As in the spec, but for the time columns in seconds (≤ 0.6 s) `log1p` is almost the identity (std = 0.022), so 918/88,500 train rows (1.04%) of `time_delta_from_previous_displayed_frame` are clipped at 5σ (values > ~0.11 s merge). Not fixed yet | `feature_schema.json` (`audit`) Handled 2026-10-03: `preprocess.numeric_scale` multiplies `time_delta...` × 1000 before `log1p`: clipped train rows 918 (1.04%) down to 72 (0.08%), val 11, test 4; val macro-F1 of the class-balanced RF 0.4978 → 0.4973 (within the noise). `irtt` is not scaled because its clipped rows rise from 126 to 136. | HANDLED |
| 4.11 | one-hot top-K + OTHER + NONE | As in the spec, but 6 columns are always 0 in train (OTHER/NONE never occur: `protocol` OTHER and NONE, `qos_level_1/2` OTHER, `requested_qos` OTHER; plus `will_topic_length`, constant 15, whose flag already carries the information). Kept so that val/test and the generated data do not break; Phase 7 may mask them | `feature_schema.json` Accepted: keep the 6 columns; Phase 7 must test that the generated data never choose the OTHER/NONE categories that never occurred. | APPROVED |
| 4.12 | (not mentioned) | The `message_type` code 0 (Reserved) is outside the top 10, so it becomes `OTHER` (exactly 1 train row, `train_counts.OTHER = 1`); the number of rows with `message_type` = NONE (54,752) equals the number with `protocol` = TCP (54,752), so the two columns are partly redundant. Numeric round trip measured on the real data: maximum relative error 3.3e-7 before the ultra-sparse fix and 1.2e-5 on the final G2 column set | measured directly | APPROVED |

#### 4.5

**Ultra-sparse** columns (empty ≥ 99.5% but not 100%) use the statistics of the rows where they apply, empty rows = 0 after standardisation, and **get
a flag**. Under the spec's rule, all 90 train rows of `will_message_length` were clipped at +5σ, so the two values 2 and 3164 (which differ between
WILL_DDoS and WILL_DoS) merged into one. Switch: `preprocess.ultra_sparse_fix` (false = as in the spec).

Applies to `will_message_length`, `will_topic_length` (99.9% empty)

**Evidence:** `feature_schema.json` (`ultra_sparse`), `test_ultra_sparse_keeps_distinct_values`

[back to the row in the table](#row-45)

## Phase 5 - Leakage checks (C1-C5)

| # | Spec v1.1 says | Actual / change | Evidence | Status |
|---|---|---|---|---|
| 5.1 | C3: RF/stump on every feature, flag if macro-F1 > 0.9 | **Class-balanced** RF, `min_samples_leaf=5`, also reporting the **best per-class F1**; flag if macro-F1 or a per-class F1 > 0.9. An unweighted RF collapses to the majority class (train 60,000 NORMAL against 1,000 WILL), so every column looks harmless, even one that could reveal a class on a subset of packets | `leakage_report.md`, `test_column_that_identifies_one_class_only...` | OWN CHOICE |
| 5.2 | C4: macro-F1 gap between a random split and a group split | Added a **stream** split. The flag uses only the gaps (random − group) and (random − stream); the gap (random − val) is for reference only, because the CV folds keep the imbalanced class distribution while val is balanced. Check: with the same predictions, scoring on a class-balanced version gives random 0.3998, group 0.3884, val 0.3946 | measured directly (see the C4 report) | OWN CHOICE |
| 5.3 | (not mentioned) | Added a class-balanced reference model, the ablations `+diagnostic` and `without the time columns` (with per-class F1) for the G2 decision | `leakage_report.md` | OWN CHOICE |
| 5.4 | Thresholds in `thresholds` | Added 3 heuristic thresholds (to be settled by the user): `single_feature_f1_flag=0.9`, `na_only_f1_flag=0.5`, `dos_ddos_f1_flag=0.6`; a `leakage` block (trees, folds, paths) | `default.yaml` Confirmed at G2. | APPROVED |
| 5.5 | B0 expected not ≈ 1.000 (G3) | Seen early: the RF on all features reaches val macro-F1 0.3946 (unweighted), 0.4420 (class-balanced). A random row split inside the train pool also reaches only 0.4756. Not leakage; the attack classes are hard to separate at the packet level | `leakage_report.md` (now in the limitations list of spec v1.2) | APPROVED |

## Phase 6 - Baselines and the evaluation framework

| # | Spec v1.2 says | Actual / change | Evidence | Status |
|---|---|---|---|---|
| 6.1 | B1a: RF `class_weight="balanced"` | B1a exists for the RF only (sklearn's `MLPClassifier` has no `class_weight`; the code refuses that combination). Runs: B0-rf, B0-mlp, B1a-rf, B1b-rf, B1b-mlp | `eval/utility.make_classifier` | OWN CHOICE |
| 6.2 | `run_id = {config}_{seed}` | `config` already includes the classifier (`B0-rf`, `B1b-mlp`); in the 11-class mode the id adds `11class` so that the two modes do not overwrite each other (`B0-rf_11class_0`) | `eval/runs.run_id` | OWN CHOICE |
| 6.3 | MIA positive control: train a deliberately overfitted CVAE (500 samples) | No CVAE yet (Phase 7). Phase 6 provides `privacy.positive_control(generator, ...)` with tests using a copying generator (AUC > 0.9) and an independent generator (≈ 0.5). Phase 7 must call it with an overfitted CVAE and report the AUC | `tests/test_eval.py` | CLOSED (13.19: the attack with model access detects the overfitted CVAE, D6c PASS; the attack on the generated data still does not, recorded in the limitations) |
| 6.4 | Evaluate on the real test set | The runner refuses to run if `feature_schema.json` does not record `fit = {split: train, n_rows}` matching the train row count (Phase 4 now writes this field); val is only for sanity reporting | `baselines.check_fit_on_train` | OWN CHOICE |
| 6.5 | `run_experiment.py` writes `results/runs.csv` (Phase 11) | The run ledger exists from Phase 6: `eval/runs.py` (`RunLedger`, resume skips finished runs, a run with the same id is replaced), test predictions stored in `artifacts/<run_id>/preds/test.npz`; path `compute.runs_csv` (Colab points it to Drive) | `eval/runs.py` | OWN CHOICE |
| 6.6 | Libraries | Installed `imbalanced-learn 0.14.2` (in `requirements.txt`); `scikit-learn` stays 1.9.1 | `pip` | APPROVED |
| 6.7 | W: centralised WGAN-GP (optional) | Not done (needs `torch`, not installed). Skipped unless "WGAN-GP is heavier than the CVAE" has to be shown | | NOT DONE (the user chose not to run WGAN-GP, round Q1 2026-10-12; recorded in the limitation "What was not compared") |
| 6.8 | G3 expectation | 15 runs (5 configurations × 3 seeds) finish in about 8 minutes; the MLP stops early (n_iter 31-95 < 100). The B0/B1 table is in `results/reports/g3_baseline.md` | `results/runs.csv` | |


## Phase 7 - Centralised CVAE (B2), Optuna, benchmark

| # | Spec v1.2 says | Actual / change | Evidence | Status |
|---|---|---|---|---|
| 7.1 | Generation: numeric columns taken from the decoder (MSE) | <a id="row-71"></a>The MSE decoder outputs the mean, so the generated data shrink in variance and fall between the discrete values (`calculated_window_size`: 80 real values, 3,387 generated values; `keep_alive` 3 against 357). [full text below](#71) | below | OWN CHOICE |
| 7.2 | `generate` draws the categorical columns from the softmax | Categories with 0 train rows (dead OTHER/NONE) are excluded with `dead_category_mask`; tested | `tests/test_models.py::test_generation_is_valid_and_counts_exact` | OWN CHOICE |
| 7.3 | Optuna 30 trials, fitness TSTR macro-F1 on val | Run twice. Run 1 (no noise): best 0.4098 (default 0.3912), saved to `artifacts/best_cvae_nonoise.yaml`, `artifacts/optuna_cvae_6class_nonoise.db`. Run 2 after adding the noise (the final generation path): best 0.4141 at trial 1 (default 0.3653) -> `configs/best_cvae.yaml`. The differences between the best trials are small next to the noise of 1 seed per trial; trial 0 is the default configuration, as a reference | `tune.py`, `configs/best_cvae.yaml` | RECORDED |
| 7.4 | Early stopping on the val loss | Yes (`cvae.patience: 5`, counted only after the beta warm-up), but training runs at most 30 epochs (exactly the tuned number) instead of the 50 of the original config; `best_cvae.yaml` records `epochs: 30` | `models/train.py` | OWN CHOICE |
| 7.5 | TSTR: `syn_per_class` | Uses `tune.syn_per_class` = 5000 per class (the same value as the Optuna fitness); TAug raises every class to `generate.target_per_class` = 20000 | `models/b2.py` | OWN CHOICE |
| 7.6 | Gate: C2ST < 0.95 | **FAILED**: C2ST ≈ 1.000 for all 3 seeds (the RF tells real from fake almost perfectly). Single columns alone already reach 0.82-0.90 (TCP window, frame length, time within the stream) because the frequencies of the discrete values and the time distributions do not match. Dup rate (0.0001-0.0004 < 0.01) and DCR ratio (0.94-0.96 > 0.5) pass | `results/reports/b2_cvae.md` | CLOSED (failed; spec v1.3 removes C2ST from the blocking conditions, the result is recorded in the limitation "Synthetic rows remain distinguishable") |
| 7.7 | MIA positive control with an overfitted CVAE (item 6.3) | <a id="row-77"></a>Done: a CVAE overfitted on 498 samples (1500 epochs, batch 32, beta 0.01, no DP) gives AUC 0.519, **not detected**. [full text below](#77) | below | RECORDED (a limitation the final report must state) |
| 7.8 | Libraries | Installed `torch 2.14.1+cpu` (no CUDA), `optuna 5.0.0`, `opacus 1.6.0`; `numpy 2.3.2` and the Phase 3-6 libraries unchanged. The model is Opacus-compatible (`ModuleValidator` without errors, grad_sample for every parameter, tested). `flwr` and `ray` are installed in Phase 8, `requirements-lock.txt` settled (see 8.1) | `pip` | CLOSED in Phase 8 |
| 7.9 | Benchmark 7.4 | Measured on the CPU (10 threads): a DP-SGD epoch costs 6.5-9.0 times a plain epoch across the measurements (machine noise; the last measurement 9.0); the extrapolated core matrix + Optuna ≈ 3.5-3.8 hours, no cuts needed. `compute.budget_hours` not set, the cryptographic cost of SecAgg not counted yet | `results/reports/compute_budget.md` | RECORDED |

#### 7.1

The MSE decoder outputs the mean, so the generated data shrink in variance and fall between the discrete values (`calculated_window_size`: 80 real
values, 3,387 generated values; `keep_alive` 3 against 357).

Added **Gaussian noise with the per-class standard deviation of the reconstruction residuals** (estimated on train, `generate.residual_noise: true`):
the val TSTR macro-F1 of the seed-0 model rises from 0.377 to 0.415.

Also tried snapping to the set of seen values (`snap_support`): val TSTR falls to 0.353 and C2ST does not change, so it is off (kept as an option)

**Evidence:** `models/generate.py` (`GenStats`, `fit_gen_stats`), diagnostic script in the session

[back to the row in the table](#row-71)

#### 7.7

Done: a CVAE overfitted on 498 samples (1500 epochs, batch 32, beta 0.01, no DP) gives AUC 0.519, **not detected**. Tried beta 0, 600-1500 epochs: AUC
0.50-0.51. Control with a copier on the real data: noise 0 -> 0.977; 0.05σ -> 0.669; 0.2σ -> 0.532.

Conclusion: the MIA only detects near copies; the AUC ≈ 0.5 of B2 only says that no generated row is a near copy of a train row; it does not prove the
absence of memorisation

**Evidence:** `results/reports/b2_cvae.md`, `artifacts/B2_positive_control_6class.json`

[back to the row in the table](#row-77)

## Phase 8 - Non-IID FL (B3)

| # | Spec v1.2 says | Actual / change | Evidence | Status |
|---|---|---|---|---|
| 8.1 | Flower library; "settle `pip freeze`" | `flwr 1.39.0` + `ray 2.59.0` (simulation backend). Flower warns that Ray on Windows is experimental, but it runs well (every test and 20+ runs finished). Version lock: `requirements-lock.txt` (torch is the CPU build 2.14.1; numpy still 2.3.2). Template taken with `flwr new @flwrlabs/quickstart-pytorch` (needs `PYTHONUTF8=1` on Windows) | `requirements-lock.txt` | CLOSED |
| 8.2 | "Use `flwr new`, then replace the model with the CVAE" | Uses the 1.39 message API (`ServerApp`, `ClientApp`, `FedAvg.start`) but launches with `run_simulation` (Flower marks it deprecated in favour of `flwr run`) because the seed/resume/spec of every run must be controlled in code. Every run runs in its own process (`python -m ppfeddata.fl.run`) | `fl/app.py`, `fl/run.py` | OWN CHOICE |
| 8.3 | FedAvg weighted by sample count | Yes; the client uses a fresh Adam every round (no state kept), the beta warm-up follows the global epoch `(round-1)*local_epochs+e`. The replies are aggregated in client-id order: without a fixed order two runs with the same seed diverge from round 3 (float32 summation order); after the fix two runs are bit-identical (weight difference 0.0) | `fl/app.py::RoundStrategy.aggregate_train`, `tests/test_fl.py` | FIXED |
| 8.4 | ELBO evaluation every 5 rounds | Yes (`eval_every=5`, plus round 0 and the last round); the per-round log is in `artifacts/<run_id>/rounds.jsonl` (round time, per-client time, bytes per round, server peak RAM, per-client step counters) | `fl/app.py` | |
| 8.5 | Test "1 client is equivalent to B2 (val loss differs by < 5%)" | 1 client x 30 rounds x 1 epoch: val loss 1.7236 against B2 1.7862, a 3.5 % difference (pass). Note that B2 stops early while FL re-initialises Adam every round | `results/reports/b3_fl.md` | RECORDED |
| 8.6 | IID expected to converge faster than non-IID; explain the opposite | <a id="row-86"></a>**The opposite**: val loss after 30 rounds 1.9075 (alpha=100) against 1.7638 (alpha=0.5). [full text below](#86) | `results/reports/b3_fl.md`, `results/figures/fl_convergence.png` | RECORDED |
| 8.7 | Resume: stop at round 10, resume to 20 | Pass: weight difference 0.0, 20 log lines, equal per-client step counters. A checkpoint every 5 rounds, the 2 latest kept, with the RNG state and a `dp_steps` field (empty, Phase 9 fills it) | `tests/test_fl.py`, B3 report | RECORDED |
| 8.8 | Data-generation statistics | **`residual_std` (per-class noise, 7.1) and the B3 data-generation set-up are computed from the whole train pool at the (simulated) server**; in real FL these are statistics aggregated from the clients (n, per-class sum of squared residuals) and are not covered by DP-SGD. Phase 9 must handle it: either release them through a separate DP mechanism or use public constants | `models/generate.py::gen_stats_from_cfg` | HANDLED in Phase 9 (see 9.4) |
| 8.9 | Client data | Split by row, not by TCP stream, so a stream can sit on several clients; the client sizes are very uneven (seed 1: one client holds 79 % of the rows) | `data/partitions/*.json`, B3 report | RECORDED (limitation) |
| 8.10 | Cost | Round 1 takes ~27 seconds because of the Ray start-up; from round 2 the median is 1.6-2.4 seconds per round (5 clients in parallel). The measured sequential client time is about 28 % above the 7.4 formula. Peak RAM counts only the server process | `results/reports/b3_fl.md`, `compute_budget.md` | RECORDED |

#### 8.6

**The opposite**:

- val loss after 30 rounds 1.9075 (alpha=100) against 1.7638 (alpha=0.5).
- Explanation checked: with alpha=0.5 the client sizes are very uneven (4,810 to 40,106 rows), a large client both runs more steps and carries more
  weight, so the aggregated model gets 228 effective steps per round against 140 for IID.
- An IID control with 4 local epochs (281 effective steps) gives 1.7669, close to non-IID.
- Consistent with the explanation; the effect of the label skew cannot be separated

[back to the row in the table](#row-86)

## Phase 9 - Client-side DP (M1)

| # | Spec v1.2 says | Actual / change | Evidence | Status |
|---|---|---|---|---|
| 9.1 | Opacus API of the installed version | <a id="row-91"></a>Opacus 1.6.0: `get_noise_multiplier(target_epsilon, target_delta, sample_rate, steps, accountant="rdp")`, `PrivacyEngine.make_private(..., noise_multiplier, max_grad_norm, poisson_sampling=True, noise_generator)`. [full text below](#91) | `fl/dp_utils.py`, `tests/test_dp.py` | RECORDED |
| 9.2 | ε computed with RDP from the total steps, not the per-round `get_epsilon` | Yes: the engine is re-created every round, ε is recomputed from (σ_i, q_i, the steps counted from the log/checkpoint, `dp_steps` in the checkpoint). σ_i is computed once for the whole plan; **a resume that changes the plan (rounds, ε, δ) changes σ and is refused** (`RuntimeError`); `stop_after` simulates an interruption | `fl/run.py::run_fl`, `tests/test_dp.py` | RECORDED |
| 9.3 | The configuration's ε = max_i ε_i | Yes. ε_i ≤ 1.02 × the target for every client in all 9 runs: max ε 0.997-1.000; 4.996-4.999; 9.997-10.000. σ_i from 0.62 to 9.22 depending on the client size and ε | `results/reports/m1_dp.md` | RECORDED |
| 9.4 | (Phase 8 item 8.8) the per-class residual noise is not protected by DP | Every DP model is evaluated two ways: `-plain` (the decoder alone, entirely within ε, the MAIN variant of the utility-privacy curve) and the variant with residual noise (78 noise scales computed from the whole train pool, NOT within ε, for comparison only). B3 is also re-evaluated as `B3-plain` | `fl/m1.py` | HANDLED |
| 9.5 | Hyper-parameters | Uses `best_cvae.yaml` as it is (tuned without DP, centralised) and the default C = 1.0 for DP; no re-tuning for DP, no sweep over C. May be one of the causes of the low DP quality | `configs/default.yaml` | PARTLY HANDLED: see 9.11-9.14 |
| 9.6 | Expected trend: TSTR macro-F1 falls as ε falls | **Not seen in macro-F1**: TSTR-rf 0.201 / 0.189 / 0.198 (ε = 1/5/10) against 0.386 without DP; the differences between the ε lie within the std across seeds (up to 0.05), i.e. the floor is already reached at ε = 10. **Clearly seen in the val ELBO**: 9.16 / 6.64 / 6.36 against 2.31 without DP. MIA AUC 0.490 at every ε (also without DP), so it cannot separate them; the MIA positive control is weak anyway (item 7.7) | `results/reports/m1_dp.md` | RECORDED |
| 9.7 | TAug results | TAug-rf of M1 ≈ B3 ≈ B0 (0.447-0.448, every ε, CI contains 0): DP does not lower TAug **because in B2/B3 the generated data do not improve on B0 either**, not because DP is harmless. Only TAug-mlp has a small significant difference, not in the same direction across seeds | M1 report | RECORDED |
| 9.8 | Stability of the simulation | <a id="row-98"></a>A Ray actor died mid-run twice (the first time when the command was moved to the background after 10 minutes; the second in the sanity run `M1-r20_0`, with no event on my side); the first time Flower carried on for 10 rounds with only 1 of the 5 clients without any error (that run was deleted, not used). [full text below](#98) | `fl/app.py`, `fl/run.py`, round logs | FIXED |
| 9.9 | Cost | A DP round takes a median of ~20 seconds against 1.8 seconds for B3 (~11 times; the single-client epoch measured in 7.4 was 6.5-9 times); each DP run ~10-13 minutes. The 9 main runs + 3 sanity runs + the evaluation of both variants ≈ 4.5 hours on this machine | `results/reports/m1_dp.md` | RECORDED |
| 9.10 | Sanity | σ = 0, C = 1e6 against B3: val loss 1.8028 against 1.7638, a 2.2 % difference (< 5 %, pass). DP resume (stop at round 10 of a 20-round plan, then continue): weight difference 0.0, equal step counters, equal ε (4.9993) | M1 report | RECORDED |
| 9.11 | DP-specific hyper-parameter search (following the request to improve DP) | <a id="row-911"></a>Diagnosis first: the per-sample gradients have norms 4-40 (median 9-17), so with C = 1 every sample is clipped; the noise per step ~ σ·√d/B ≈ 1.9 exceeds the maximum signal 1 (d = 105k parameters). [full text below](#911) | `tune_dp.py`, `configs/best_cvae_dp.yaml` | RECORDED |
| 9.12 | Verification in real FL | <a id="row-912"></a>4 candidates (trials 18, 21, 17, 7) run in real FL at ε = 5, seed 0; selection rule fixed in advance: max val macro-F1 of TSTR-rf, within 0.01 pick the lower val ELBO (test not used). [full text below](#912) | `fl/m1.py::verify_dp_candidates`, `choose_dp_candidate` | RECORDED |
| 9.13 | Results after tuning (3 seeds, plain decoder, RF TSTR) | <a id="row-913"></a>Val F1: 0.193 -> 0.217 (ε=1), 0.189 -> 0.239 (ε=5), 0.209 -> 0.231 (ε=10); test F1: 0.201 -> 0.227, 0.189 -> 0.245, 0.198 -> 0.229. [full text below](#913) | `results/reports/m1_dp_tuned.md` | RECORDED |
| 9.14 | Limitations of the tuning | Hyper-parameters chosen with real, non-private val data, not counted in ε (as the Phase 7 tuning); one seed per trial; a one-client proxy; one ε. Must be stated in the final report. Cost: the tuned set uses batch 512, so only 10,500 DP steps per run and 4-5 minutes per run (old configuration 20,880 steps, 10-13 minutes) | `m1_dp_tuned.md` | RECORDED |

#### 9.1

Opacus 1.6.0: `get_noise_multiplier(target_epsilon, target_delta, sample_rate, steps, accountant="rdp")`,
`PrivacyEngine.make_private(..., noise_multiplier, max_grad_norm, poisson_sampling=True, noise_generator)`.

The sampling rate of the Poisson loader is `q = 1/ceil(n/B)` and every epoch has `ceil(n/B)` steps (not the raw `B/n` and `n/B`); checked by a test
with the real `DPDataLoader`. Widening the range of RDP orders (up to 512) does not change ε, so the current bound is tight for these configurations

[back to the row in the table](#row-91)

#### 9.8

A Ray actor died mid-run twice (the first time when the command was moved to the background after 10 minutes; the second in the sanity run `M1-r20_0`,
with no event on my side); the first time Flower carried on for 10 rounds with only 1 of the 5 clients without any error (that run was deleted, not
used).

Added: stop immediately when a round misses a reply (`require_all_replies`) and `run_fl` reruns from the checkpoint at most 2 times (the resumed
result matches exactly, checked). All 9 main runs have 5/5 clients in every round (checked from the logs)

[back to the row in the table](#row-98)

#### 9.11

Diagnosis first: the per-sample gradients have norms 4-40 (median 9-17), so with C = 1 every sample is clipped; the noise per step ~ σ·√d/B ≈ 1.9
exceeds the maximum signal 1 (d = 105k parameters).

Optuna 24 trials (`tune_dp.py`, simulating one client with 20 % of the data on the exact FL code path, fitness = val macro-F1 of TSTR-rf with the
plain decoder, val only). The proxy reproduces the problem: the original trial gives val F1 0.2075 and ELBO 5.99 (real FL 0.19-0.20 and 6.6). Best:
hidden (128, 64), batch 512, lr 3.9e-3, C = 5.87, β = 0.33

[back to the row in the table](#row-911)

#### 9.12

4 candidates (trials 18, 21, 17, 7) run in real FL at ε = 5, seed 0; selection rule fixed in advance: max val macro-F1 of TSTR-rf, within 0.01 pick
the lower val ELBO (test not used). Trial 21 wins (val F1 0.242, ELBO 4.90 against the old configuration's 0.216 and 5.16).

Trial 7 (batch 1024, width 256) lost a Ray actor at round 4 in all 3 attempts, not diagnosed (possibly the memory for the per-sample gradients of 5
clients running at once), dropped

[back to the row in the table](#row-912)

#### 9.13

Val F1: 0.193 -> 0.217 (ε=1), 0.189 -> 0.239 (ε=5), 0.209 -> 0.231 (ε=10); test F1: 0.201 -> 0.227, 0.189 -> 0.245, 0.198 -> 0.229. The improvement
goes the same way at all 3 ε levels and for all 3 seeds of ε = 5, but at ε = 1 and 10 it is smaller than the std across seeds (0.03-0.05).

Val ELBO: 9.16 -> 8.35, 6.64 -> 5.93, 6.36 -> 6.97 (worse at ε = 10 because of seed 1; not monotone in ε). The tuning was done at ε = 5, so ε = 5 is
the "in-sample" point of the tuning.

Still far below no DP (TSTR-rf 0.386, ELBO 2.31): the floor is not due to untuned hyper-parameters but to the nature of DP noise on a 100k-parameter
model with small clients

[back to the row in the table](#row-913)

## Phase 10 - SecAgg (M2) and DP + SecAgg (M3)

| # | Spec v1.2 says | Actual / change | Evidence | Status |
|---|---|---|---|---|
| 10.1 | `SecAggPlusWorkflow` on the server and `secaggplus_mod` on the client, starting from the example `flwr new @flwrlabs/flower-secure-aggregation`; API to be verified on the installed version | <a id="row-101"></a>Flower 1.39.0 has both (`flwr.server.workflow.SecAggPlusWorkflow`, `flwr.client.mod.secaggplus_mod`), but the workflow belongs to the **old API** (it needs `LegacyContext`, an old `Strategy`, `GridClientProxy`, the old FitIns/FitRes record layout), while B3/M1 use the new message API. [full text below](#101) | `fl/secagg.py`, `fl/app.py::train_secagg`, `tests/test_secagg.py` | RECORDED |
| 10.2 | `num_shares` = the number of clients, `reconstruction_threshold` = 3; the other parameters at their defaults, then checked | <a id="row-102"></a>From the source code: `num_shares` = the number of secret shares of every client (= the number of neighbours; with 5 clients and 5 shares the neighbour graph is complete, as in the original SecAgg), `threshold` = the minimum number of shares to reconstruct (constraints: threshold < num_shares, num_shares > 2), so 5/3 tolerates at most 2 dropped clients per round. [full text below](#102) | below | RECORDED |
| 10.3 | Check max abs(w) < `clipping_range`, raise it or warn when exceeded | <a id="row-103"></a>First run with the default 8: M2 seed 1 has \|w\| up to **11.37** (`out.weight`; 49/150 updates exceed 8 by the spec's raw criterion). [full text below](#103) | below | FIXED |
| 10.4 | T-SA1: max abs(Δ) ≤ 1e-4; macro-F1 difference within the std across seeds | <a id="row-104"></a>**One aggregation, same inputs** (the clients write their true update to a separate file outside the protocol; the server compares with the float64 weighted mean): the largest error over 30 rounds × 105,564 parameters = **3.6e-5** (bound 4.3e-5). [full text below](#104) | report section T-SA1 | RECORDED |
| 10.5 | T-SA2: the masked vector has \|ρ\| < 0.05 with the true update and is approximately uniform (KS) | <a id="row-105"></a>Hooked (a `TapGrid` grid wrapper keeps the vectors the server receives in stage 2 for rounds 1-3, 5 clients, 15 vectors × 105,564 parameters): largest \|ρ\| **0.0070**; largest KS statistic **0.0039** (a uniform sample of the same size gives ~0.0027), smallest p 0.08. [full text below](#105) | report section T-SA2, `tests/test_secagg.py` | RECORDED |
| 10.6 | T-SA3 (optional): one client drops, the aggregation still completes if ≥ the threshold remain | <a id="row-106"></a>Pass in the real Flower simulation: client 3 raises an exception in round 2 → clients per round [5, 4, 5], error against the weighted mean of the 4 remaining clients 4.3e-5 (bound 5.1e-5). [full text below](#106) | report section T-SA3 | RECORDED |
| 10.7 | Overhead = time per SecAgg round ÷ time per plain round; bytes per round | <a id="row-107"></a>Median of rounds 2+ over 3 seeds: B3 1.82 s, M2 2.07 s (**×1.14**, heuristic threshold 3.0). [full text below](#107) | report section Cost | RECORDED |
| 10.8 | M3 = DP (Phase 9) + SecAgg, record the achieved ε | <a id="row-108"></a>Uses the chosen DP hyper-parameter set (M1d-t21, item 9.12) at ε = 5, 3 seeds: max ε **4.996 / 4.998 / 4.999** (target 5; the counted steps are identical to M1, SecAgg does not enter the ε ledger, no privacy amplification claimed). [full text below](#108) | report section M3 | RECORDED (limitation stated) |
| 10.9 | What Flower sends in the clear | <a id="row-109"></a>`num_examples` and the metrics dict of FitRes travel **unencrypted** in Flower's implementation (the server knows `n_i`, public in this study). [full text below](#109) | `fl/secagg.py`, `fl/app.py` | RECORDED |
| 10.10 | Reproducibility | Flower's quantisation uses stochastic rounding from numpy's global RNG; the client reseeds this RNG from (seed, round, client) right before the mod runs. Result: the random masks (`os.urandom`) cancel exactly, so a SecAgg run reproduces bit for bit (M2 seed 0 val loss identical across two runs: 1.7772) and a resume matches exactly (simulation test, difference < 1e-6) | `tests/test_secagg.py` | RECORDED |
| 10.11 | Bug found during the checks | <a id="row-1011"></a>`run_fl` overwrote the `spec.json` of a **finished** run with the new spec, so the spec of the noise-control run recorded a wrong σ (found through a mismatch between the JSON and the spec). [full text below](#1011) | `fl/run.py`, `tests/test_fl.py`, `tests/test_secagg.py` | FIXED |
| 10.12 | Limitations to state in the final report | <a id="row-1012"></a>(1) SecAgg protects each client's update from an honest-but-curious server; it does not reduce the leakage from the global model (that is DP's job); M2 has no formal guarantee. [full text below](#1012) | report section Limitations | RECORDED |

#### 10.1

Flower 1.39.0 has both (`flwr.server.workflow.SecAggPlusWorkflow`, `flwr.client.mod.secaggplus_mod`), but the workflow belongs to the **old API** (it
needs `LegacyContext`, an old `Strategy`, `GridClientProxy`, the old FitIns/FitRes record layout), while B3/M1 use the new message API.

Approach: keep the B3 ServerApp loop unchanged (validation, round log, checkpoint, resume) and every round call `SecAggPlusWorkflow` **unchanged**
through a minimal old `Strategy` (`secagg.run_rounds`); the client uses the same training function (plain or DP-SGD) wrapped in `secaggplus_mod`.

Runs in the Ray simulation on Windows, so **the `secagg_sim.py` fallback is not needed**. `flwr new @flwrlabs/flower-secure-aggregation` was not run
(it downloads the template from the network); instead the source code of the installed workflow and mod was read to build the loop

[back to the row in the table](#row-101)

#### 10.2

From the source code: `num_shares` = the number of secret shares of every client (= the number of neighbours; with 5 clients and 5 shares the
neighbour graph is complete, as in the original SecAgg), `threshold` = the minimum number of shares to reconstruct (constraints: threshold <
num_shares, num_shares > 2), so 5/3 tolerates at most 2 dropped clients per round.

`quantization_range` 2^22 and `modulus_range` 2^32 stay at their defaults. **The default `max_weight` of 1000 must be raised to 100,000**: the clients
have 500 to ~70,000 rows, and if `n_i` > `max_weight` the FedAvg weight is clipped (the test gives an error > 1e-2). It is a public upper bound of
`n_i`.

Hard error bound of the stochastic quantisation = (number of clients) × 2·clip/2^22 ÷ Σ(n_i/max_weight) = 4.3e-5 with Σ n_i = 88,500 (meets the 1e-4
gate)

**Evidence:** `configs/default.yaml`, `secagg.quantization_error_bound`, `tests/test_secagg.py`

[back to the row in the table](#row-102)

#### 10.3

First run with the default 8: M2 seed 1 has \|w\| up to **11.37** (`out.weight`; 49/150 updates exceed 8 by the spec's raw criterion). The quantised
value is the **weighted** value w·n_i/max_weight; for the largest client it is 7.91, only 1 % below 8, so not clipped yet but without a safety
margin.

Following the spec's rule, `clipping_range` was raised to **16** and the whole of Phase 10 was rerun (the first results are kept in
`artifacts/_clip8`, not used). With 16: max abs(w) M2 = 6.69 / 10.22 / 7.45, max weighted value 2.68 / 7.11 / 3.76; M3 (smaller DP weights) 1.58 /
1.64 / 1.35. Quantisation error bound 4.3e-5.

Every update of every round is checked and written to a file outside the protocol

**Evidence:** `results/reports/m2_m3_secagg.md`, `artifacts/<run>/clip_check_c*.jsonl`

[back to the row in the table](#row-103)

#### 10.4

**One aggregation, same inputs** (the clients write their true update to a separate file outside the protocol; the server compares with the float64
weighted mean): the largest error over 30 rounds × 105,564 parameters = **3.6e-5** (bound 4.3e-5).

**The M2 global model against B3 with the same seed**: after round 1 the difference is 3.3e-5, but after 30 rounds max 5.5 and mean 6.7e-2.

This is NOT an aggregation error: two plain FedAvg runs with added Gaussian noise of the size of the quantisation error (std 7.6e-6) give the same
diverging curve (mean 6.9e-2 and 7.1e-2 against B3, 7.0e-2 between the two noisy runs; round 2: 9e-4 for all three).

So FL training here is **very sensitive** to noise of 1e-5 (Adam re-initialised every round); final val ELBO: B3 1.764; M2 1.777; noisy 1.774 and
1.792. macro-F1 (3 seeds): M2 − B3 = +0.0018 (TSTR-rf), −0.0033 (TSTR-mlp), 0.0000 (TAug-rf), +0.0046 (TAug-mlp), all within the std across seeds
(0.006-0.015).

Per seed the TSTR-rf differences are +0.028 / 0.000 / −0.023 (the bootstrap CI excludes 0 for 2 seeds, with opposite signs); at seed 0 the runs that
differ only by the noise also differ by +0.037 and +0.028 from B3

[back to the row in the table](#row-104)

#### 10.5

Hooked (a `TapGrid` grid wrapper keeps the vectors the server receives in stage 2 for rounds 1-3, 5 clients, 15 vectors × 105,564 parameters): largest
\|ρ\| **0.0070**; largest KS statistic **0.0039** (a uniform sample of the same size gives ~0.0027), smallest p 0.08.

Positive control: the unmasked vector gives ρ = 1.0000 and KS ≈ 1, so the test can tell them apart. Even the sum of the five masked vectors is still
noise (the private masks are not removed until the unmask stage), checked by a test. Limitation: only a statistical check on the simulation, not a
security proof

[back to the row in the table](#row-105)

#### 10.6

Pass in the real Flower simulation: client 3 raises an exception in round 2 → clients per round [5, 4, 5], error against the weighted mean of the 4
remaining clients 4.3e-5 (bound 5.1e-5). Same-process test (real workflow + mod): dropping 2 clients still completes (3 = the threshold remain),
dropping 3 stops the protocol.

In the main experiments a round with a missing client **stops the run**, which then resumes from the checkpoint (so that the DP plan and ε ledger stay
as designed)

[back to the row in the table](#row-106)

#### 10.7

Median of rounds 2+ over 3 seeds: B3 1.82 s, M2 2.07 s (**×1.14**, heuristic threshold 3.0). M3 against M1 with the same DP configuration: 8.29 s
against 8.07 s (×1.03).

The three protocol-only stages (setup, share keys, unmask) take ~0.10 s each: that is the `pull_interval = 0.1 s` polling period of Flower's in-memory
grid (read from the source code), not a cryptographic cost; the stage that carries the training request takes 1.61 s including the training.

Bytes measured on the grid (protobuf size): M2 6.40 MB per round against the 4.22 MB float32 payload of B3 (×1.52); Flower sends the masked vector as
int64 (8 bytes per parameter) although the modulus 2^32 needs only 4 bytes. One-machine simulation: no network latency measured; the absolute times
are specific to this machine

[back to the row in the table](#row-107)

#### 10.8

Uses the chosen DP hyper-parameter set (M1d-t21, item 9.12) at ε = 5, 3 seeds:

- max ε **4.996 / 4.998 / 4.999** (target 5; the counted steps are identical to M1, SecAgg does not enter the ε ledger, no privacy amplification
  claimed). Plain-decoder macro-F1 of M3 against M1d: TSTR-rf 0.2565 ± 0.0313 against 0.2451 ± 0.0039;
- TSTR-mlp 0.2556 against 0.2576;
- TAug-rf 0.4476 against 0.4467;
- TAug-mlp 0.3355 against 0.3411, all within the std across seeds.

Val ELBO matches at seeds 0 and 2 (4.87 against 4.90; 5.36 against 5.35) but at seed 1 it differs, 9.24 against 7.54: an M1d run with added noise of
7.6e-6 (no SecAgg) gives 8.04, so DP with a client holding 79 % of the data also reacts strongly to noise of 1e-5; only one control draw, so it is not
settled whether 9.24 lies within that spread. M3 not run with the Phase 7 hyper-parameters (M3d only)

[back to the row in the table](#row-108)

#### 10.9

`num_examples` and the metrics dict of FitRes travel **unencrypted** in Flower's implementation (the server knows `n_i`, public in this study). The
client sends only the partition id, the number of steps and the time; **it does not send the local training loss** (the round logs of M2/M3 record
`train_loss = null`).

Two diagnostic channels outside the protocol exist only in the simulation: the clipping-check file (every run) and the true-update file (only the
check runs `*-chk`, `*-drop`)

[back to the row in the table](#row-109)

#### 10.11

`run_fl` overwrote the `spec.json` of a **finished** run with the new spec, so the spec of the noise-control run recorded a wrong σ (found through a
mismatch between the JSON and the spec). Fixed (a finished run keeps the spec it ran with) + test; the affected control runs were deleted and rerun.

Also noted: the T-SA2 statistical test with a small vector (1,545 parameters) is unstable (random masks, standard error of ρ ~ 0.025), so the test
uses a 100,500-parameter vector like the real model

[back to the row in the table](#row-1011)

#### 10.12

- (1) SecAgg protects each client's update from an honest-but-curious server; it does not reduce the leakage from the global model (that is DP's job);
  M2 has no formal guarantee.
- (2) Malicious clients/servers, collusion beyond the threshold and network latency are not tested.
- (3) Flower's cryptographic implementation is not audited.
- (4) The clipping range of 16 was chosen after seeing the weights; a different model or longer training could exceed it.
- (5) FL training is sensitive to noise of 1e-5, so any two runs that are not bit-identical (different hardware, thread count) differ by about ±0.03
  TSTR macro-F1; the std across seeds already includes this

[back to the row in the table](#row-1012)

## Phase 11 - Experiment orchestration and aggregation (G4)

| # | Spec v1.2 says | Actual / change | Evidence | Status |
|---|---|---|---|---|
| 11.1 | `configs/exp/`: 1 file per experiment configuration (B0..M3) | <a id="row-111"></a>20 files created: the 10 configurations of the spec's matrix (B0, B1a, B1b, B2, B3, M1-eps1/5/10, M2, M3), the `reference` group (B3-plain = the ε = ∞ point; `M1p7-eps*` = the Phase 7 hyper-parameter family) and the `extension` group (A1 with α = 0.1 and 10 has a runner; A2-A5 marked `needs_data`, no runner yet because Phases 3-4 must be rerun). [full text below](#111) | `configs/exp/*.yaml`, `tests/test_experiment.py` | RECORDED |
| 11.2 | `run_experiment.py` writes `results/runs.csv`, resume skips finished runs and reloads unfinished ones | <a id="row-112"></a>The run ledger exists since Phase 6 (item 6.5), so `run_experiment.py` is the orchestration layer … [full text below](#112) | `run_experiment.py`, `tests/test_experiment.py` | RECORDED |
| 11.3 | The matrix lists M1-ε1/5/10 and M3 | The main DP family of the matrix is the one with DP-specific hyper-parameters (`M1d-t21`, `M3d-t21`; items 9.11-9.14) because it is cheaper and slightly better; the Phase 7 family (`M1-eps*`) is kept as a reference table. M3 runs only this family (not run with the Phase 7 hyper-parameters). Every DP model has two evaluation variants: `plain` (the main number, within ε) and with residual noise (outside ε) | `configs/exp/M1-eps*.yaml`, `M3.yaml`, final report sections 7-8 | OWN CHOICE (stated as the default at the end of Phase 10; the user answered "continue") |
| 11.4 | G4: a 1-seed trial of every configuration, the full 3 seeds only after the user agrees | <a id="row-114"></a>All 3 seeds of every configuration were already run in Phases 6-10 (each phase had its own gate), so G4 no longer protects against a broken 3-seed run. [full text below](#114) | `results/reports/g4_trial.md` | DECIDED: the user chose to keep the existing results (seeds 1-2 not rerun) and to run A1; A2-A5 not run |
| 11.5 | `config_hash` in the ledger | <a id="row-115"></a>The ledger has 5 (hash, commit) pairs because the config file grew phase by phase: B0/B1 (`9481b098ba11`, commit 49ace43) ran before `cvae.patience`, `generate.residual_noise/snap_*`, `eval.smote`, `tune.epochs`, `compute.runs_csv`, `secagg.max_weight` were added and `secagg.clipping_range` changed; the git diff shows only new keys, and the keys B0/B1 read (`eval.rf`, `eval.mlp`, `generate.target_per_class`) did not change. [full text below](#115) | final report section 1, `g4_trial.md` | RECORDED |
| 11.6 | (trial result) | <a id="row-116"></a>Trial seed 0, all 10 configurations, **39.9 minutes** (B0 0.5; B1a 0.0; B1b 1.4; B2 2.0; B3 3.0; M2 3.3; M1-eps1 8.9 including the B3-plain evaluation; M1-eps5 6.6; M1-eps10 7.1; M3 7.1), 0 errors. [full text below](#116) | `results/reports/g4_trial.md` | RECORDED |
| 11.7 | Time per round | In the trial the rounds are 3-14 % faster than in the earlier phases (B3 1.41 against 1.64 s; M2 1.68 against 1.85; M1 6.7-7.2 against 7.0-8.2; M3 7.31 against 7.53), so the M2/B3 ratio is 1.19 in the trial and 1.13 in the old runs: the overhead ratio varies by about ±0.05 between sessions; small scripts and tests ran alongside the trial, so these are indicative numbers only | `g4_trial.md` | RECORDED |
| 11.8 | `aggregate.py`: `summary.csv`, 6 figures, `final_report.md` generated automatically | <a id="row-118"></a>Done: `results/summary.csv` (85 ledger configurations, mean ± std ddof = 0 over seeds, plus the median round time from the FL round logs), 6 figures (macro-F1 per configuration; rare-class recall = classes with ≤ 5000 train rows; utility-privacy with MIA and DCR by ε; fidelity by ε; overhead; Pareto with point size = time per round relative to B3), `final_report.md` (tables and figures from the ledger/logs/config, no number typed by hand). [full text below](#118) | below | RECORDED |
| 11.9 | Extensions A1-A5 (only if time remains) | <a id="row-119"></a>**A1 run** after G4 (`run --stage full --groups extension --only A1-a0.1 A1-a10 --approve-g4`): `A1-a0.1` and `A1-a10` x 3 seeds, 6 entries `done`, 18.5 minutes (3.0 / 3.8 / 3.4 / 2.5 / 2.7 / 3.1), 24 new ledger rows (239 up to 263), none of the 239 old rows changed any value, no column added; config hash `d94d6fe867ac`, commit `252df9f`. [full text below](#119) | below | A1, A4, A5 DONE (13.17); A3 for FedDP-Marginal and B0 (O4.2b), for the CVAE (R.6); A2 DONE (R.6) |

#### 11.1

20 files created: the 10 configurations of the spec's matrix (B0, B1a, B1b, B2, B3, M1-eps1/5/10, M2, M3), the `reference` group (B3-plain = the ε = ∞
point; `M1p7-eps*` = the Phase 7 hyper-parameter family) and the `extension` group (A1 with α = 0.1 and 10 has a runner; A2-A5 marked `needs_data`, no
runner yet because Phases 3-4 must be rerun).

`load_matrix` checks the schema (id = file name, valid kind, group); every file records `est_minutes` (a rough estimate, replaced by the ledger's
measurement when available)

[back to the row in the table](#row-111)

#### 11.2

The run ledger exists since Phase 6 (item 6.5), so `run_experiment.py` is the orchestration layer: `plan` compares the matrix with the ledger and
artifacts (done / partial / todo, counting ledger rows without a prediction file and FL runs with a checkpoint), `execute` runs what is missing,
cheapest first, every configuration calls the runner of its phase (resume at the run and FL level), one failing configuration does not stop the others
(recorded as `failed` / `incomplete` and reported at the end of the session), the session state is written to
`artifacts/experiment_status_<mode>.json`.

`run_b2_seed` replaces `run_b2`: the MIA positive control is a one-off per label mode, not per seed

[back to the row in the table](#row-112)

#### 11.4

All 3 seeds of every configuration were already run in Phases 6-10 (each phase had its own gate), so G4 no longer protects against a broken 3-seed
run. Handling:

- (1) G4 is encoded in the tools: `--stage trial` runs 1 seed in a separate workspace (`artifacts/_trial`, its own ledger, the existing results
  untouched), `--stage full` raises `PermissionError` without `--approve-g4` (tested);
- (2) trial = rerun the whole seed-0 matrix **from scratch** with one command, then compare with the existing ledger;
- (3) the G4 question becomes: keep the existing results or rerun seeds 1-2 in a clean workspace, and which extensions to run

[back to the row in the table](#row-114)

#### 11.5

The ledger has 5 (hash, commit) pairs because the config file grew phase by phase: B0/B1 (`9481b098ba11`, commit 49ace43) ran before `cvae.patience`,
`generate.residual_noise/snap_*`, `eval.smote`, `tune.epochs`, `compute.runs_csv`, `secagg.max_weight` were added and `secagg.clipping_range` changed;
the git diff shows only new keys, and the keys B0/B1 read (`eval.rf`, `eval.mlp`, `generate.target_per_class`) did not change.

Every configuration has exactly one hash and one commit over its 3 seeds (the final report checks and prints it). The trial uses a single hash
(`cc0e8aceeaa8`)

[back to the row in the table](#row-115)

#### 11.6

Trial seed 0, all 10 configurations, **39.9 minutes** (B0 0.5; B1a 0.0; B1b 1.4; B2 2.0; B3 3.0; M2 3.3; M1-eps1 8.9 including the B3-plain
evaluation; M1-eps5 6.6; M1-eps10 7.1; M3 7.1), 0 errors.

**53/53 ledger rows are identical to the existing results on every metric** (macro-F1, balanced acc, PR-AUC, per-class recall, C2ST, Wasserstein, JS,
DCR, duplicates, MIA, ε, σ) and **the final weights of all 6 FL runs are exactly equal** (difference 0.0), although the 5 (hash, commit) pairs differ.

The only difference: the bytes counted on the wire for the SecAgg runs differ by at most 33 bytes (5e-6 relative) because the message size depends on
the random keys and the node ids. Conclusion: the whole pipeline reproduces bit for bit from scratch with one command

[back to the row in the table](#row-116)

#### 11.8

Done: `results/summary.csv` (85 ledger configurations, mean ± std ddof = 0 over seeds, plus the median round time from the FL round logs), 6 figures
(macro-F1 per configuration; rare-class recall = classes with ≤ 5000 train rows; utility-privacy with MIA and DCR by ε; fidelity by ε; overhead;
Pareto with point size = time per round relative to B3), `final_report.md` (tables and figures from the ledger/logs/config, no number typed by hand).

Conventions: DP is shown with the `plain` decoder; ε = ∞ is B3-plain; bytes per round normalised by the parameter count because the DP-tuned model is
smaller than the B3/M2 model. The "Interpretation" section (R1-R6, red flags, recommendation) is **not applied yet**, it belongs to Phase 12, and the
report says so

**Evidence:** `aggregate.py`, `results/reports/final_report.md`, `tests/test_aggregate.py`

[back to the row in the table](#row-118)

#### 11.9

**A1 run** after G4 (`run --stage full --groups extension --only A1-a0.1 A1-a10 --approve-g4`): `A1-a0.1` and `A1-a10` x 3 seeds, 6 entries `done`,
18.5 minutes (3.0 / 3.8 / 3.4 / 2.5 / 2.7 / 3.1), 24 new ledger rows (239 up to 263), none of the 239 old rows changed any value, no column added;
config hash `d94d6fe867ac`, commit `252df9f`.

The partitions are feasible for all 3 seeds (smallest client 917 rows, largest 71,140; only alpha = 0.1 seed 0 needed 4 draws, the other partitions
1).

Results (test macro-F1, mean ± std over 3 seeds; full table in section 8b of the final report), alpha 0.1 / 0.5 (= B3) / 10:

- TSTR-rf 0.3316 ± 0.0211 / 0.3961 ± 0.0146 / 0.4132 ± 0.0053;
- TSTR-mlp 0.3472 / 0.4199 / 0.4216;
- TAug-rf 0.4478 / 0.4478 / 0.4472 (unchanged with alpha);
- final FL val loss 3.62 ± 0.63 / 2.31 ± 0.70 / 1.81 ± 0.05;
- mean recall of the 4 rare classes (TSTR-rf) 0.290 / 0.336 / 0.348;
- C2ST 0.999 or above for all three.

Per seed (TSTR-rf): alpha 0.1 is below B3 at all 3 seeds (differences -0.022, -0.066, -0.106), while alpha 10 is above B3 at only 2 of 3 seeds
(+0.036, +0.026, -0.010): the gap between B3 and alpha 10 is of the size of the seed std, only the drop at alpha 0.1 is consistent. Notes for reading:

- (1) alpha changes both the client sizes and the effective optimiser steps per round (356 / 308 / 144, see 8.6), so the effect of the label skew
  cannot be separated;
- (2) every seed draws its own partition, so the std includes the partition;
- (3) the hyper-parameters are those of B2/B3, not re-tuned for each alpha;
- (4) the interpretation belongs to Phase 12.
  - Small fixes at the same time:
    - `_r_a1` drops the redundant key `dirichlet_alpha` (the `alpha` column already comes from `fl_extra`, so the ledger gets no new column);
    - the `est_minutes` of A1 goes from 6 to 3 minutes after the B3 measurement (trial 3.0 minutes per seed);
    - section 8b of the report adds client sizes, effective steps, val loss, C2ST, Wasserstein, rare-class recall;
    - 2 tests added (wiring of the A1 runner, section 8b).
  - **A2-A5 not run**: they need Phases 3-4 rerun (other quota, other `split_seed`, `max_rows_per_stream`), so they have no runner yet; cost not
    measured

**Evidence:** `results/reports/final_report.md` section 8b, `artifacts/experiment_status_6class.json`, `configs/exp/A*.yaml`,
`tests/test_experiment.py`, `tests/test_aggregate.py`

[back to the row in the table](#row-119)

## Phase 12 - Interpretation rules, red flags, recommendation

| # | Spec v1.2 says | Actual / change | Evidence | Status |
|---|---|---|---|---|
| 12.1 | Thresholds live in `thresholds` (🔶 heuristics, settled by the user) | <a id="row-121"></a>Added 4 keys to the `thresholds` of `configs/default.yaml`: `eps_max_recommend: 5.0` (recommendation rule; the spec writes the number 5 directly), `seed_std_redflag: 0.05` (red flag on the std across seeds; the existing `seed_std_max: 0.02` stays as the soft note level), `f1_near_one: 0.95` (red flag macro-F1 ≈ 1.00), `eps_recompute_rtol: 0.10` (red flag when the reported ε is far from the recomputed ε: 10 %). [full text below](#121) | `configs/default.yaml` | APPROVED (the user confirmed 2026-10-05) |
| 12.2 | R1, R2: "the paired-bootstrap CI of Δ excludes 0 and abs(Δ) > the std across seeds" | <a id="row-122"></a>The spec left three points open; defined: (1) Δ = the mean over seeds of the macro-F1 (or recall) difference between two configurations with the same seed … [full text below](#122) | `eval/compare.py`, `interpret.py`, `tests/test_interpret.py` | RECORDED |
| 12.3 | (not in the spec) | <a id="row-123"></a>Added a **stream bootstrap** as a sensitivity check: packets of the same stream are correlated (a known limitation), so the row CI is too narrow. [full text below](#123) | `eval/compare.py` (mode `streams`), report section 9 | OWN CHOICE |
| 12.4 | R3, R4, R5 | <a id="row-124"></a>R3: only the loss B2 − B3 is reported, the conclusion column is for reference. [full text below](#124) | `interpret.py` sections R3-R5 | RECORDED |
| 12.5 | R6: the recommendation rule | <a id="row-125"></a>Applied to the letter: MIA ≤ 0.55, ε (max over clients and seeds) ≤ 5 if DP, time per round ≤ 3 × B3, then the highest TAug macro-F1 (RF, mean over seeds). [full text below](#125) | `interpret.py` (`r6`), report section 9.6 | APPROVED (the user confirmed the two additions 2026-10-05; section 9.10 adds the guide by requirement next to this rule, see 13.12) |
| 12.6 | Red flags F1-F4 | <a id="row-126"></a>F1 (macro-F1 ≈ 1): B0-RF 0.4472, highest 0.5043 → not raised. [full text below](#126) | `interpret.py` (`flag_*`) | RECORDED (F2, F4 raised, waiting for the user to read them) |
| 12.7 | Red flag F5: "the reported ε is far from the independently recomputed ε" | <a id="row-127"></a>ε recomputed with hand-written code, without Opacus: the RDP of the Poisson-subsampled Gaussian mechanism at integer orders 2-256, the Balle 2020 conversion as in Opacus. [full text below](#127) | `eval/dp_check.py`, `fl/dp_utils.py`, `tests/test_interpret.py` | RECORDED |
| 12.8 | `final_report.md` generated automatically, every number with a source | <a id="row-128"></a>`aggregate` adds an interpretation step (about 30 seconds: reads 147 prediction files, 1000-resample bootstrap in two modes), writes section 9 of `final_report.md` and `results/interpretation.json` (machine-readable numbers for Phase 13). [full text below](#128) | below | RECORDED |
| 12.9 | Interpretation results (real numbers) | <a id="row-129"></a>R1: RF 0/7 generators improve (Δ −0.0005 to +0.0011), MLP 6/7 (+0.007 to +0.030), against SMOTE +0.057 (RF) and +0.140 (MLP); rare-class recall changes by at most 0.009 (RF). [full text below](#129) | below | RECORDED |
| 12.10 | (not required by the spec) Justification for using the CVAE | <a id="row-1210"></a>The user pointed out that the report recommends a CVAE configuration (M2) without explaining why the CVAE is still used when R1, R2 do not support it. [full text below](#1210) | below | RECORDED (following the user's feedback) |

#### 12.1

Added 4 keys to the `thresholds` of `configs/default.yaml`: `eps_max_recommend: 5.0` (recommendation rule; the spec writes the number 5 directly),
`seed_std_redflag: 0.05` (red flag on the std across seeds; the existing `seed_std_max: 0.02` stays as the soft note level), `f1_near_one: 0.95` (red
flag macro-F1 ≈ 1.00), `eps_recompute_rtol: 0.10` (red flag when the reported ε is far from the recomputed ε: 10 %).

Changing the config changes the `config_hash` of later runs; no run was made after this phase

[back to the row in the table](#row-121)

#### 12.2

The spec left three points open; defined:

- (1) Δ = the mean over seeds of the macro-F1 (or recall) difference between two configurations with the same seed;
- (2) CI = the 95 % percentile interval of that mean over 1000 resamples **shared by every run** (resampling the test rows stratified by class; with 1
  seed it gives exactly the CI of Phase 6's `paired_bootstrap_diff`, tested);
- (3) "std across seeds" = the max of the std (ddof = 0, as in every table) of the two configurations. "It works" when both conditions hold and the
  sign of Δ is on the same side as the CI. Cross-checked with independent code (sklearn, another RNG): the per-seed Δ match to 5 digits, the row CI to
  4 digits. The macro-F1 recomputed from 147 prediction files matches the run ledger to 8e-17

[back to the row in the table](#row-122)

#### 12.3

Added a **stream bootstrap** as a sensitivity check: packets of the same stream are correlated (a known limitation), so the row CI is too narrow.

Every conclusion is repeated with a bootstrap drawing whole streams (20,343 streams, stratified by class), marked † when the conclusion changes; the
stream CI is about 1.4 times wider for the B2 and B1b pairs.

Example of a changed conclusion: the Δ mean recall of the 4 rare classes for B3 − B0 (RF) is "better" by row (+0.0015 [+0.0003, +0.0028]) but "no
difference" by stream. Neither CI reflects the choice of capture groups (11 groups in test, A4 not run yet), and there are only 3 seeds

[back to the row in the table](#row-123)

#### 12.4

R3: only the loss B2 − B3 is reported, the conclusion column is for reference.

R4 compares DP with B3-plain (the ε = ∞ point with the same plain decoder), not with the standard B3; "reasonably monotone curve" = a step to a larger
ε does not get worse by more than the larger std of the two points, "flat" = the range ≤ the largest std.

The MIA condition of R4 ("approaches 0.5 as ε falls, after the positive control") **cannot be established**: the positive control on the overfitted
CVAE fails (AUC 0.519, `b2_cvae.md`; only the raw copier is detected: AUC 0.977 at noise 0), and the MIA is already at chance at ε = ∞ (distance to
0.5 is 0.0099 at ε = ∞ and 0.0080 at ε = 1, std 0.0049). The benefit of DP is then only the formal guarantee.

R5: "within the noise" = the conclusion "no effect" under the R1 rule

[back to the row in the table](#row-124)

#### 12.5

Applied to the letter: MIA ≤ 0.55, ε (max over clients and seeds) ≤ 5 if DP, time per round ≤ 3 × B3, then the highest TAug macro-F1 (RF, mean over
seeds). **Two additions of mine that the spec does not state:**

- (1) B2 pools the real data, so it is not eligible (it stays in the table);
- (2) configurations "not worse than the best under the R1 rule" count as tied, and ties are broken by the formal protection level (a finite ε, the
  smaller the stronger; then SecAgg).
  - Result: B3 and M2 are eligible; the literal rule picks B3 (TAug-RF 0.4477791 against 0.4477786 for M2, a difference of 5e-7), tied within the
    noise, after the tie-break → **M2**.
  - M1-ε1, M1-ε5, M1-ε10 and M3 are removed by the overhead (×4.27-4.53 against B3), M1-ε10 also by ε > 5; the MIA removes none.
  - The TAug-RF of all 7 candidates lies within 0.4467-0.4483 (B0-RF 0.4472), so the recommendation is decided by the filters and the tie-break rule,
    not by performance.
  - The "DP guarantee required" branch: dropping only the overhead condition, the rule picks M1-ε1 (tied with M1-ε5, M3-ε5) with TSTR-RF 0.227 and
    ×4.37 the time

[back to the row in the table](#row-125)

#### 12.6

F1 (macro-F1 ≈ 1): B0-RF 0.4472, highest 0.5043 → not raised. F2 (TSTR beats TRTR): uses the R1 rule itself (TSTR − B0 "better"); **raised for the
TSTR-MLP of B2, B3, M2** (+0.104, +0.092, +0.088).

Investigation:

- against B1b-MLP (real, class-balanced) TSTR is still lower (−0.037, −0.049, −0.052; CI excludes 0);
- NORMAL recall falls by 0.17-0.19 while the rare-class recall rises by 0.15-0.21 (a sign of class balancing);
- TSTR-RF is below B0 in 7/7 pairs;
- B0 learns on the imbalanced pool, TSTR on the balanced generated set;
- the preprocessor and the generator are fitted on train only, the test set is not used for fitting or tuning (item 6.4).

Conclusion: no sign of label leakage in this comparison; the investigation consists only of the comparison with B1b, there is no "real, balanced at
exactly 5000 rows per class" control. F3: maximum duplicates 0.00077, smallest DCR ratio 0.927 → not raised.

F4: **raised on 2 rows outside the matrix** (the Phase 7 family: M1-ε1 TSTR-MLP 0.0575; M1-ε10-plain TSTR-MLP 0.0511); inside the matrix the largest
std is 0.0370 (M1d-t21-ε1 TSTR-RF); 19 configurations exceed 0.02 (14 M1, 3 M3, 2 A1), all TSTR rows

[back to the row in the table](#row-126)

#### 12.7

ε recomputed with hand-written code, without Opacus: the RDP of the Poisson-subsampled Gaussian mechanism at integer orders 2-256, the Balle 2020
conversion as in Opacus.

Matches the Opacus function on the same orders to 1e-9 in the test (1e-14 observed); 23 DP runs differ by at most 0.69 % from the reported ε (the
independent value is larger or equal because Opacus also searches fractional orders), threshold 10 % → not raised.

**Side finding:** 7 of the 23 runs (all seed 2) have one client (n = 50,501, B = 512) running 98 steps per epoch instead of ceil(n/B) = 99, because
`DPDataLoader.__len__` = int(1/sample_rate) and 1/(1/99) = 98.99999999999999 (checked with the real `DPDataLoader`; 141 values of ceil(n/B) below 2000
are affected).

The reported ε uses the counted steps, so it is still correct; only the σ of that client was calibrated for 1 extra step per epoch (slightly
conservative). Fixed the docstring of `fl/dp_utils.py` (it said "ceil(n/B) steps per epoch"); behaviour unchanged

[back to the row in the table](#row-127)

#### 12.8

`aggregate` adds an interpretation step (about 30 seconds: reads 147 prediction files, 1000-resample bootstrap in two modes), writes section 9 of
`final_report.md` and `results/interpretation.json` (machine-readable numbers for Phase 13).

The R1-R6 answers and the investigation sentences are generated from the conclusions, not written by hand; `--no-interpret` skips this step; missing
predictions or test split give a warning and an empty slot.

The Phase 11 test fixture had a small bug (a duplicated `run_id` row in the Phase 7 family in `make_ledger`), found thanks to the check that the
predictions match the ledger; fixed

**Evidence:** `interpret.py`, `interpret_report.py`, `aggregate.py`, `cli.py`, `tests/test_interpret.py`, `tests/test_aggregate.py`

[back to the row in the table](#row-128)

#### 12.9

R1: RF 0/7 generators improve (Δ −0.0005 to +0.0011), MLP 6/7 (+0.007 to +0.030), against SMOTE +0.057 (RF) and +0.140 (MLP); rare-class recall
changes by at most 0.009 (RF). R2: the CVAE is worse than class weight and SMOTE in 6/6 comparisons (−0.044 to −0.124). R3: B2 − B3 = +0.017 in
TSTR-RF (4.2 %), TAug ≈ 0.

R4: DP lowers TSTR by 0.13-0.18 at every ε, TAug unchanged; flat curve; no benefit measurable by the MIA. R5: 8/8 comparisons within the noise;
overhead ×1.12 time and ×1.52 bytes per parameter. R6: M2 (tied with B3). F2, F4 raised and investigated; F1, F3, F5 not

**Evidence:** `results/reports/final_report.md` section 9, `results/interpretation.json`

[back to the row in the table](#row-129)

#### 12.10

The user pointed out that the report recommends a CVAE configuration (M2) without explaining why the CVAE is still used when R1, R2 do not support it.
Added section 9.9 of the report (generated from the numbers, not written by hand), the bullet "Why a CVAE at all?" in 9.0, a pointer in R2, an R6
ranking row by TSTR and the paragraph "What R6 does not say". Content:

- (1) the CVAE is the **design premise** of the spec (the "Idea" line: a label-conditional CVAE trained by FL, the generated data used to balance the
  classes for the IDS), not the result of a generator comparison;
- R1 and R2 test that premise, and the premise is **not supported** for class balancing when the real data can be pooled: RF 0/7 generators improve,
  MLP 6/7 but at most +0.030 against +0.140 for SMOTE, the CVAE is worse than class weight and SMOTE in 6/6 comparisons.
- (2) What remains is the setting where the raw data cannot be pooled, where TAug, B0, B1 are all unusable (they need pooled real data): with
  generated data only (TSTR) the RF reaches 0.396 (B3) and 0.398 (M2) against 0.447 with real data only (−11 %); DP lowers TSTR by 34-47 % against ε =
  ∞.
- (3) The design reasons (label-conditional, a fixed parameter vector for FedAvg and SecAgg, no BatchNorm so Opacus can compute per-sample gradients,
  CPU training of 84 s per seed for B3 and 272 s with DP) are properties of the design, not results: the spec does not compare generators and the
  optional WGAN-GP baseline was not run (6.7).
- (4) Not tested: training the classifier directly by FL (for example FedAvg on an MLP), the obvious alternative when the data cannot be pooled and no
  generated data need to be shared; federated class weights and SMOTE (B1 runs only on pooled data, so R2 compares with centralised simple methods);
  other generators; other uses of the generated data than topping up to `target_per_class`.
  - The M2 recommendation does not change when ranking by TSTR-RF instead of TAug-RF (B3 and M2 tied within the noise, after the tie-break still M2)

**Evidence:** `interpret.py` (`why`, `r6`), `interpret_report.py` (`_why_cvae`), `tests/test_interpret.py`

[back to the row in the table](#row-1210)

## Phase 13 - Demo, packaging, acceptance

| # | Spec v1.2 says | Actual / change | Evidence | Status |
|---|---|---|---|---|
| 13.1 | `streamlit` (demo), pin the version after installing (section 1); `requirements.txt` says `streamlit>=1.28` | <a id="row-131"></a>Streamlit was not installed. [full text below](#131) | `requirements.txt`, `requirements-lock.txt` (git diff) | RECORDED |
| 13.2 | `demo/app.py` (Streamlit): (1) data overview and class distribution, (2) tables and figures from `summary.csv`, (3) utility-privacy-overhead and recommendation, (4) sampling (configuration + class + count, table, CSV download), (5) threat model and limitations | <a id="row-132"></a>Exactly 5 pages, chosen in the sidebar. [full text below](#132) | below | RECORDED |
| 13.3 | Sampling: choose configuration + class + count | <a id="row-133"></a>Samples come from the trained model (`B2: model.pt`; `B3, M1, M2, M3: final_state.pt + spec.json`) through `models.generate.generate`, **the same code path as the evaluation**, then are brought back to the original units with `Preprocessor.inverse_transform` (empty cell = feature not applicable; integer columns rounded; numeric columns clamped to the range seen in train). [full text below](#133) | `demo_lib.sample`, `tests/test_demo.py` | RECORDED |
| 13.4 | `README.md`: installation, how to run every Phase, how to reproduce (`python -m ppfeddata.cli ...`), folder layout, library versions, reference running times | <a id="row-134"></a>Written in Vietnamese (like the spec). [full text below](#134) | `README.md`, `readme_gen.py`, `tests/test_demo.py` | RECORDED |
| 13.5 | DoD: "The limitations list covers" (17 items) | <a id="row-135"></a>**Found: section 10 of the final report (Phases 11-12) had only 8 of the 17 items** (missing: the time features depend on the export, standardisation uses centralised statistics, the thresholds are heuristics, 8/11 subclasses with one capture file and the share of dropped streams, the protocol filter, only the first element of a multi-value cell, the `time_delta` tail clipped at 5σ, ultra-sparse columns, DoS/DDoS merged), and it held a few typed numbers. [full text below](#135) | `limitations.py`, `results/reports/final_report.md` section 10 | RECORDED |
| 13.6 | "Save `pip freeze`, `configs/`, `split_manifest.json`, `feature_schema.json` with the results for reproduction" | <a id="row-136"></a>New command `ppfeddata package` writes `results/repro/`: `pip_freeze.txt`, a copy of `configs/*.yaml` and `configs/exp/*.yaml` (25 files, **not** `local.yaml` because it holds the machine's data path), `environment.json` (Python, platform, versions of 17 main libraries, git commit, whether the tree is clean, config hash, seeds), `MANIFEST.json` (SHA-256 and size of the run ledger, summary, interpretation, final report, split manifest, feature schema, configs, lock; relative paths, no machine path exposed). [full text below](#136) | `package.py`, `results/repro/`, `tests/test_demo.py` | RECORDED |
| 13.7 | Final acceptance checklist (Definition of Done, 10 boxes) | <a id="row-137"></a>New command `ppfeddata accept` checks every box against the repository files and writes `results/reports/dod_checklist.md` (PASS / PARTIAL / MANUAL / FAIL with evidence; a missing file is FAIL, never PASS; exit code 1 if any FAIL). [full text below](#137) | below | RECORDED (1 FAIL and 1 PARTIAL still open) |
| 13.8 | (not mentioned) Small changes to the code of earlier Phases | <a id="row-138"></a>(a) The "Why a CVAE at all?" sentence in section 9.0 (and the README) adds the sentence **"Not tested, so the CVAE is not shown to be the best option even there: training the classifier itself by FL, federated class weights or SMOTE, other generators"** … [full text below](#138) | git diff | RECORDED |
| 13.9 | Phase 13 gate: `pytest -q` green; the demo runs | <a id="row-139"></a>`python -m pytest -q`: **342 passed**, 8 warnings (pre-existing, from Opacus/PyTorch), 590.7 seconds, exit code 0 (the first run had 339 passed, before 3 tests were added: two for `requirements.txt`/lock and one for the demo on a clone without data). [full text below](#139) | `results/reports/dod_checklist.md` | RECORDED |
| 13.10 | Work still open after Phase 13 | <a id="row-1310"></a>(1) **D6c** now PASSES through the attack with model access (13.19); the attack on the generated data still does not. [full text below](#1310) |  | MOSTLY CLOSED: (1) 13.19, (2) O5.2, (3) 2026-10-05; (4) A2 and the federated SMOTE of (5) done in round R (R.6); the other comparisons not done (recorded in the limitation "What was not compared"); (6), (7) not needed |
| 13.11 | `README.md`: one version (Vietnamese, 13.4) | <a id="row-1311"></a>At the user's request (2026-10-05): two versions. [full text below](#1311) | below | RECORDED (at the user's request) |
| 13.12 | (not in the spec) Comparison of M1, M2, M3 by requirement, with the IoT/MQTT particulars | <a id="row-1312"></a>The user pointed out that the original idea was to compare the three configurations to know which particular need calls for which configuration, paying attention to IoT/MQTT and rarity. [full text below](#1312) | below | RECORDED (following the user's feedback) |
| 13.13 | (old statement of Phases 9, 12) "packets of the same TCP stream are strongly correlated" | <a id="row-1313"></a>Measured on train: a stream has on average **1.0-1.2 rows** (at most 190 in NORMAL, 11 in BCF, 9 in SYN, ≤ 6 in the other classes) because the sample is drawn at random from very large captures and `max_rows_per_stream` is off; the correlated unit in the data is the **capture group** (one group holds up to 63-188 rows of a rare class, 147 groups in train). [full text below](#1313) | below | RECORDED |
| 13.14 | Checks after the changes 13.11-13.13 | <a id="row-1314"></a>`python -m pytest -q`: **355 passed**, 8 warnings (pre-existing, from Opacus/PyTorch), 645 seconds, exit code 0 (before: 342; 13 tests added: 4 for section 9.10, 1 for page 3 of the demo, 1 for the limitation item, 2 for the bilingual README, the README tests run for both files). [full text below](#1314) | `results/reports/dod_checklist.md`, `results/repro/` | RECORDED |
| 13.15 | Spec v1.3 | At the user's request, the changes of Phases 6-13 were folded into `PP-FedData_Implementation_Spec.md` (v1.3; the "**v1.3:**" paragraphs and the Change history section); the spec holds only rules, the measurements and results stay in this file and in `results/`. This file is **kept** as the evidence log because the code, the reports and the tests cite its row numbers; the note at the top says which rows were folded in | `PP-FedData_Implementation_Spec.md`, top of `SPEC_DEVIATIONS.md` | RECORDED |
| 13.16 | (not in the spec) A classifier trained directly by FL (the "not tested" option of 12.10) | <a id="row-1316"></a>New command `ppfeddata fed-baseline` (`fed_classifier.py`, plain PyTorch running in-process, not through Flower, so only the utility is measured) … [full text below](#1316) | below | RECORDED |
| 13.17 | A4, A5 (extensions without a runner, 11.9) | <a id="row-1317"></a>New command `ppfeddata sensitivity` (`sensitivity.py`): every scenario is a separate "world" (`data/_sens/<tag>`, `artifacts/_sens/<tag>`, its own manifest; the inventory and the raw-data scan cache are copied, so the raw files are not read again) that reruns Phases 3-4, B0, B3 (and M1-ε5 of the DP-tuned family for A5) with 3 seeds and the same hyper-parameters … [full text below](#1317) | below | RECORDED (A2 and A3 for the CVAE: R.6; A3 for FedDP-Marginal and B0: O4.2b) |
| 13.18 | D10: the README is enough to rerun from scratch | <a id="row-1318"></a>Tried on a **clean venv** (Python 3.13.5): `pip install -r requirements-lock.txt` and `pip install -e .` exit 0, `--help`, `pytest -q` **346 passed, 9 skipped** (954.6 seconds; the skipped cases need processed data or models), `run --stage trial --dry-run` prints the plan of 10 configurations without errors. [full text below](#1318) | `results/reports/clean_install.md`, `acceptance.py` | RECORDED (D10 PASS after O5.2) |
| 13.19 | D6c: MIA with a positive control (FAIL in 13.7, 7.7) | <a id="row-1319"></a>New command `ppfeddata mia` (`mia_model.py`): an attack **with access to the released model** (score = the negative −ELBO of a record under the class-conditional CVAE, 8 z samples; calibrated score = ELBO of the reference model − ELBO of the target model, the reference model trained with the same recipe on the other half of the train pool). [full text below](#1319) | below | RECORDED (D6c PASS through the attack with model access) |
| 13.20 | Fairness of the 13.16 comparison (the direct classifier untuned, without DP/SecAgg, while the CVAE was tuned and has both) | <a id="row-1320"></a>Command `ppfeddata fed-baseline --protected` (`fed_protected.py`) … [full text below](#1320) | below | RECORDED |
| 13.21 | Checks after 13.19-13.20 | <a id="row-1321"></a>`python -m pytest -q`: **376 passed**, 8 warnings (pre-existing), 583 seconds, exit code 0 (365 before; 11 tests added in `tests/test_mia.py`: half train pools, AUC per class, the calibrated score removes the record's difficulty, deterministic −ELBO, the attack detects an overfitted CVAE and does not separate two identical models, the mean over seeds, the SecAgg+ quantiser matches the weighted mean within the quantisation bound, the MLP DP-SGD counts steps and reproduces, the report paragraphs, D6c). [full text below](#1321) | `results/reports/dod_checklist.md`, `results/repro/` | RECORDED |
| 13.22 | "Never commit data" (public repository) | <a id="row-1322"></a>`.gitignore` blocked only `data/inventory/`, `interim/`, `processed/`, `partitions/`, so **`data/_sens/` (1,635 files: the `train/val/test.parquet` of A4-s1, A4-s2, A5-cap20 and the scan cache `_scan/*.npz`) slipped into commit `1d67fda` and was pushed**; `data/_mia/` (126 MB) was not blocked. [full text below](#1322) | `.gitignore`, `git ls-files data` lists only `data/.gitkeep` | DECIDED (the user chose not to rewrite the git history, 2026-10-08) |

#### 13.1

Streamlit was not installed. A `pip install --dry-run` first: it adds only 6 new packages (altair 6.3.0, itsdangerous 2.2.0, pydeck 0.9.3,
python-multipart 0.0.32, streamlit 1.65.0, toml 0.10.2) and changes none of the packages in use (torch, flwr, opacus, numpy, pandas, pyarrow
unchanged). Installed **streamlit 1.65.0**.

`requirements.txt` becomes `streamlit>=1.65,<2.0`: the demo uses `width="stretch"` of `st.dataframe`/`st.image`, `st.download_button` with a function
as data, `st.bar_chart(x_label=...)`, checked only on 1.65.0, so older versions are not promised.

**`requirements.txt` was missing `ray`** (found while reviewing the from-scratch install for the README): Flower simulates with Ray, but the
`flwr[simulation]` extra pins `ray==2.55.1` only for Python 3.11-3.12 and for Python 3.13 **not on Windows**, so on Windows + Python 3.13 (this
machine) `pip install -r requirements.txt` has no Ray and every FL run would break.

Added `ray>=2.55,<3.0` (run with 2.59.0, see 8.1, 9.8) and two tests: every third-party package imported by the code in `src/` and `demo/` is in
`requirements.txt`, and `requirements-lock.txt` pins `==` every line of `requirements.txt` (except `polars`, which the spec lists as optional and no
module imports).

`requirements-lock.txt` rewritten by `ppfeddata package` (only 7 lines added against the committed version: the 6 packages above and one comment line)

[back to the row in the table](#row-131)

#### 13.2

Exactly 5 pages, chosen in the sidebar. **The logic is outside the Streamlit script** (`src/ppfeddata/demo_lib.py`) so it can be tested without
Streamlit; `demo/app.py` only builds the interface.

The interface is in Vietnamese; the excerpts from the report (sections 1-9, the limitations list) stay in English because they are generated from the
report.

No number is typed by hand: the tables, figures, R6, the "Why a CVAE at all?" paragraph and the sidebar sentence are all read from `results/` (the
sidebar sentence follows `premise(R)["unsupported"]`). Cached by file modification time, so rerunning `aggregate` shows up in the demo at once.

Added `.streamlit/config.toml` (`gatherUsageStats = false`: no telemetry). Command `python -m ppfeddata.cli demo [--port] [--headless]`. All 5 pages
viewed in a real browser and every page run with `AppTest` (5/5 without errors, pressing "Sinh mẫu" for 600 B2 rows)

**Evidence:** `demo/app.py`, `demo_lib.py`, `tests/test_demo.py` (`test_every_demo_page_runs_without_an_exception`)

[back to the row in the table](#row-132)

#### 13.3

Samples come from the trained model (`B2: model.pt`; `B3, M1, M2, M3: final_state.pt + spec.json`) through `models.generate.generate`, **the same code
path as the evaluation**, then are brought back to the original units with `Preprocessor.inverse_transform` (empty cell = feature not applicable;
integer columns rounded; numeric columns clamped to the range seen in train).

**Checked: with training seed 0, the count and the seed of the evaluation, the demo regenerates bit for bit (max \|difference\| = 0) 8 of the 8 stored
`synthetic.npz` sets** (B2 residual noise; B3 plain and residual noise; M2 residual noise; M1-ε1, ε5, ε10 and M3 plain decoder); test
`test_real_models_reproduce_every_saved_synthetic_set` (skipped when the machine has no artifacts).

**Own choice (the spec does not say): DP configurations generate with the plain decoder only, the residual-noise variant is refused**: the per-class
noise scales are estimated from the whole train set, outside ε (SPEC_DEVIATIONS 7.1, 8.8), so releasing samples with residual noise would void the
guarantee the configuration is named after; the test `test_dp_generator_cannot_use_the_residual_noise_and_plain_uses_only_the_weights` also checks
that the plain decoder does not depend on the train set (replacing train with zeros gives the same samples).

Limit of 50,000 samples per class (for the interface). Warning on the page: configurations without DP have no formal guarantee; the MIA and the
duplicate rate are only weak evidence

[back to the row in the table](#row-133)

#### 13.4

Written in Vietnamese (like the spec).

**Everything that depends on the results is generated, not typed** (`readme_gen.py`, between the `<!-- BEGIN GENERATED: ... -->` pairs):

- the results block (R1-R6, the "Why a CVAE at all?" paragraph, red flags, the R6 candidate table, B0/B1) from `interpretation.json`;
- the library versions;
- the running times (39.9 minutes for the whole one-seed matrix, from the G4 trial session and the hardware recorded in `compute_budget.md`);
- the limitations list.

`ppfeddata aggregate` rewrites these blocks (only when writing to the real `results/`, not with `--out-dir`). The results block is in English because
it quotes section 9.0 of the report (one set of sentence templates, not duplicated).

Tests: the README matches what the generator writes from the committed `interpretation.json` (a README older than the code turns the test red), every
`python -m ppfeddata.cli ...` command in the README parses with the real CLI, every CLI command is present, every linked path exists.

The CVAE justification (premise, the negative R1/R2 numbers, what remains, not tested) is in the results block and the limitations block

[back to the row in the table](#row-134)

#### 13.5

**Found: section 10 of the final report (Phases 11-12) had only 8 of the 17 items** (missing: the time features depend on the export, standardisation
uses centralised statistics, the thresholds are heuristics, 8/11 subclasses with one capture file and the share of dropped streams, the protocol
filter, only the first element of a multi-value cell, the `time_delta` tail clipped at 5σ, ultra-sparse columns, DoS/DDoS merged), and it held a few
typed numbers.

The list is now written once in `limitations.py` (20 items: the spec's 17 + the spread across seeds, the confidence intervals reflect only the test
sample and 3 seeds, no comparison with other generators) and shared by section 10 of the report, the README and page 5 of the demo.

**The numbers come from files**: 8/11 subclasses and 1.2 %-9.9 % dropped rows from `split_manifest`; 72/88,500 = 0.08 % clipped `time_delta` rows and
88,500 train rows from `feature_schema`; B0 RF 0.447, MLP 0.328, 11 groups and 20,343 streams, C2ST 0.9996-1.0000, control AUC 0.519 from
`interpretation.json`; thresholds from the config; whether A4 "was run" or not inferred from the ledger.

Numbers that exist only in a measurement of an earlier Phase (0.5 % of the Normal rows and 128 RIPv2 rows filtered; 1.04 % before the ×1000; 1e-5 and
0.03 of the FL sensitivity) are cited by their SPEC_DEVIATIONS row (2.9, 3.5, 4.10, 10.4) instead of being treated as new results.

When a source file is missing, the item stays but without the number (tested)

[back to the row in the table](#row-135)

#### 13.6

New command `ppfeddata package` writes `results/repro/`: `pip_freeze.txt`, a copy of `configs/*.yaml` and `configs/exp/*.yaml` (25 files, **not**
`local.yaml` because it holds the machine's data path), `environment.json` (Python, platform, versions of 17 main libraries, git commit, whether the
tree is clean, config hash, seeds), `MANIFEST.json` (SHA-256 and size of the run ledger, summary, interpretation, final report, split manifest,
feature schema, configs, lock; relative paths, no machine path exposed).

`split_manifest_<mode>.json` is already in `results/manifests/`; **`feature_schema.json` is copied to `results/manifests/feature_schema_<mode>.json`**
(encoding parameters and counts, no data rows) so that the README, the report and the demo work on a machine without `data/`.

`requirements-lock.txt` has the same content as `pip_freeze.txt` (pip's order kept; the editable-install line of the repo itself, which exposes a
URL/path, is replaced by a comment line). Limitation: `environment.json` records `git_dirty` at run time; for a "clean tree" record, rerun `package`
after committing

[back to the row in the table](#row-136)

#### 13.7

New command `ppfeddata accept` checks every box against the repository files and writes `results/reports/dod_checklist.md` (PASS / PARTIAL / MANUAL /
FAIL with evidence; a missing file is FAIL, never PASS; exit code 1 if any FAIL).

**Result on the real repository: 10 PASS, 1 PARTIAL, 1 FAIL** (12 rows because the box "achieved ε, T-SA1, MIA with a positive control" is split into
three).

PASS:

- D1 every Phase has tests (14 Phases, 17 files, 330 test functions);
- D2 the row counts match the quotas (88,500 / 12,000 / 30,000);
- D3 no group in two splits (disjoint group ids: test 11, train 147, val 11; 0 TCP streams in several splits; `test.parquet` matches the manifest
  hash; `tune.py` and `tune_dp.py` do not read the test split);
- D4 `leakage_report.md` has C1-C5 and G1, G2 are stored (2026-10-03);
- D5 10 configurations × 3 seeds all present;
- D6a achieved / target ε from 0.9964 to 1.0000 over 92 DP rows (bound 1.02);
- D6b T-SA1 error 3.58e-5 < bound 4.31e-5;
- D7 rerunning `aggregate` into a temporary folder gives a byte-identical report, and the macro-F1 recomputed from the predictions matches the ledger
  (difference 0);
- D8 `compute_budget.md` has measurements (DP-SGD costs 8.99 times a plain epoch) and no cut was needed;
- D9 17/17 limitation items are in the list, 20/20 in the report and the README.

**PARTIAL: D10 README** has the full structure and all 22 CLI commands but has not been tried on a clean machine (the only real test of "enough").
**FAIL: D6c, the MIA positive control fails with the CVAE**: the overfitted CVAE gives AUC 0.519 < 0.55 (not detected); a verbatim copier is detected
(0.977) and fades as noise is added.

This is the result already reported in 7.7 and section 9.4, not a new bug; consequence: an AUC ≈ 0.5 cannot prove privacy, so the report does not use
the MIA as evidence of a DP benefit. `pytest -q` does not run inside this command (about 10 minutes): run separately, result in row 13.9

**Evidence:** `acceptance.py`, `results/reports/dod_checklist.md`, `tests/test_accept.py`

[back to the row in the table](#row-137)

#### 13.8

- (a) The "Why a CVAE at all?" sentence in section 9.0 (and the README) adds the sentence **"Not tested, so the CVAE is not shown to be the best
  option even there: training the classifier itself by FL, federated class weights or SMOTE, other generators"**: the claim "what remains is the
  setting where the raw data cannot be pooled" must come right with the options not yet tried, without waiting for the reader to reach section 9.9.
- (b) `interpret_report.premise()` made public (it was `_premise`) for the README and the demo.
- (c) `aggregate()` writes the README only when `out_dir` is the real `results/`.
- (d) `limitations` reads `cfg.get("paths")`, so test configurations do not need a `paths` key; the tests' `make_cfg` adds `paths` pointing to a
  temporary folder so that the tests do not read the real manifest. Rerunning `aggregate`: `interpretation.json` and the 6 figures **do not change**
  (git sees no edit), `final_report.md` changes only in sections 10, 11 and the sentence in 9.0

[back to the row in the table](#row-138)

#### 13.9

`python -m pytest -q`: **342 passed**, 8 warnings (pre-existing, from Opacus/PyTorch), 590.7 seconds, exit code 0 (the first run had 339 passed,
before 3 tests were added: two for `requirements.txt`/lock and one for the demo on a clone without data).

Demo: 5/5 pages run with `AppTest` and viewed in a real browser; pressing "Sinh mẫu" gives 600 rows;
`python -m ppfeddata.cli demo --headless --port 8766` starts (HTTP 200, `_stcore/health` ok); on a configuration without data, results or artifacts,
every page only shows which command to run (tested). Acceptance: 10 PASS, 1 PARTIAL, 1 FAIL (13.7)

[back to the row in the table](#row-139)

#### 13.10

- (1) **D6c** now PASSES through the attack with model access (13.19); the attack on the generated data still does not. Old note: (the MIA positive
  control with the CVAE) still FAILS: a stronger attack is needed, or the MIA must be dropped from the argument; not done because it is outside the
  spec.
- (2) **D10** (install, pytest and dry run tried on a clean venv, see 13.18; Phases 1-5 from the raw data in the clean copy remain): try the README on
  a clean machine (new venv, `pip install -r requirements-lock.txt`, `pytest`, `ppfeddata run --stage trial --dry-run`).
- (3) ~~Choices not yet confirmed by the user: the 4 new `thresholds` keys (12.1) and the two R6 additions (12.5)~~: **confirmed by the user on
  2026-10-05** (12.1, 12.5 changed status).
- (4) **A4 and A5 have been run (13.17)**; A2 and A3 have no runner yet (A4 and A5 bear directly on the sensitivity to the test groups).
- (5) Not compared yet: federated SMOTE, a DP/SecAgg version of the direct classifier, other generators (optional WGAN-GP); training the classifier by
  FL and federated class weights were done in 13.16 (see 12.10).
- (6) Rerun `benchmark` on Colab if timings there are needed.
- (7) A Gradio version for Colab: not done (the spec allows replacing Streamlit with Gradio only when running on Colab; the demo runs on the personal
  machine)

[back to the row in the table](#row-1310)

#### 13.11

At the user's request (2026-10-05): two versions. **`README.md` in English** (the GitHub default, public repository) and **`README.vi.md` in
Vietnamese**, cross-linked at the top of each file. Same structure (10 sections), the same commands in the same order, the same generated blocks.

**The four generated blocks (results, library versions, running times, limitations) are identical and in English** in both files: there is only one
set of sentence templates (`interpret_report.py`, `limitations.py`), the numbers are written by the machine; the Vietnamese version says so at the top
of the results section.

Not done: a Vietnamese block generated from a second set of templates (duplicated templates, and two places where the numbers could drift).
`ppfeddata aggregate` writes both files (`readme_gen.update_readmes`). D10 of `accept` checks both files (section headings in the language of each
file, and a full command for every CLI command).

Tests: the README tests run for both files; added a test that the two READMEs say the same thing (cross-links, the same commands and order, the same
number of sections, the same blocks, the same paths named before the results block) and a test of `update_readmes`

**Evidence:** `README.md`, `README.vi.md`, `readme_gen.py`, `acceptance.py`, `tests/test_demo.py`, `tests/test_accept.py`

[back to the row in the table](#row-1311)

#### 13.12

The user pointed out that the original idea was to compare the three configurations to know which particular need calls for which configuration,
paying attention to IoT/MQTT and rarity.

The spec's R6 rule picks **one** configuration by TAug-RF, while all 7 candidates lie within 0.4467-0.4483 (12.5), so M1 and M3 are removed by the
overhead filter instead of being compared for each use case.

Added **section 9.10** of the report (generated from `interpretation.json`, new key `guide`; a bullet in 9.0, hence also in the README; page 3 of the
demo):

- (a) a table of measured costs for B3, B3-plain, M2, M1-ε1/5/10, M3-ε5 (what it protects, TSTR RF and MLP, rare-class and NORMAL recall, time and MB
  per round, bytes per parameter);
- (b) a requirement → configuration table:
  - the data can be pooled (do not use M1-M3, see R1, R2);
  - only the aggregation server must not see the updates (M2: ×1.12 time, ×1.52 bytes per parameter, utility unchanged);
  - a formal guarantee is needed for the model or the generated data released outside (M1; pick the smallest ε because the TSTR curve is flat over ε =
    1, 5, 10);
  - both are needed (M3-ε5: an extra ×1.02 time and ×1.55 bytes per parameter against M1-ε5, utility unchanged);
  - the clients lack compute (M2 is the only protected configuration that passes the 3× filter);
- (c) four particulars of IoT/MQTT data, **measured on the data itself**, with the causes not yet tested stated clearly:
  - **the DP cost falls mainly on the rare classes** (mean recall of DELAYED, SYN, INVALID, WILL in TSTR-RF: 0.310 with B3-plain, 0.112-0.132 with DP,
    while the NORMAL recall goes from 0.799 down to 0.676-0.781; the DP rows also differ from B3-plain in architecture and hyper-parameters, so this
    is not only DP noise);
  - **rare classes are thin at every client** (client × rare-class cells with ≤ 10 records: 4/20, 2/20, 1/20 at seeds 0, 1, 2, one of them empty at
    seed 0);
  - **attacks come by capture** (every rare class comes from 16 capture groups, one group holding up to 63-188 rows, so the group bound kε of one
    capture is about 187 at ε = 0.997, i.e. meaningless);
  - **constrained devices** (DP-SGD ×4.3-4.5 the time per round, SecAgg ×1.12; the DP model is smaller, so 1.46 MB per round against 4.22 MB for B3
    and 6.40 MB for M2).
  - Three caveats:
    - the R6 rule and its two approved additions do not change (12.5);
    - no configuration has a measurable privacy benefit (the MIA is at chance, the positive control fails: 12.4), so 9.10 is a table of costs and
      guarantees, not of "who is more private";
    - not tested: real devices or networks, clients dropping during SecAgg, a number of clients other than 5, M3 at an ε other than 5, rare-class
      shares other than the quota (A2 not run yet).
  - Rerunning `aggregate`: every old key of `interpretation.json` **is unchanged**, only `guide` is added; the report changes only in 9.0, 9.8, 9.10
    and section 10

**Evidence:** `interpret.py` (`guide`), `interpret_report.py` (`_guide`), `demo/app.py`, `tests/test_interpret.py`

[back to the row in the table](#row-1312)

#### 13.13

Measured on train: a stream has on average **1.0-1.2 rows** (at most 190 in NORMAL, 11 in BCF, 9 in SYN, ≤ 6 in the other classes) because the sample
is drawn at random from very large captures and `max_rows_per_stream` is off; the correlated unit in the data is the **capture group** (one group
holds up to 63-188 rows of a rare class, 147 groups in train).

The "strongly correlated" sentence was never measured at the stream level and only holds at the capture level. Fixed the sentence in section 9.8 and
in the limitation "Packet-level data, record-level epsilon" (now with the numbers, taken from `guide.privacy_unit`).

**Not changed**: the docstrings of `fl/dp_utils.py`, `fl/m1.py` and the Phase 9 report `m1_dp.md` (they still say "stream"): kept as history, 13.12 is
the more accurate version

**Evidence:** `interpret.py` (`_privacy_unit`), `interpret_report.py` (`_protection`), `limitations.py`

[back to the row in the table](#row-1313)

#### 13.14

`python -m pytest -q`: **355 passed**, 8 warnings (pre-existing, from Opacus/PyTorch), 645 seconds, exit code 0 (before: 342; 13 tests added: 4 for
section 9.10, 1 for page 3 of the demo, 1 for the limitation item, 2 for the bilingual README, the README tests run for both files).

The first focused run was red in `test_the_two_readmes_say_the_same_thing_in_two_languages`: the `<...>` placeholder of the `verify-dp` command is
translated per language; the test now normalises the part inside `<...>`. `ppfeddata accept` after the change: still **10 PASS, 1 PARTIAL (D10), 1
FAIL (D6c)**; D1 now 338 test functions.

`ppfeddata package` rerun (MANIFEST, environment, lock) because `interpretation.json` and the report changed hash. Page 3 of the demo viewed in a real
browser: the section "Cấu hình nào cho yêu cầu nào" is there, no error

[back to the row in the table](#row-1314)

#### 13.16

New command `ppfeddata fed-baseline` (`fed_classifier.py`, plain PyTorch running in-process, not through Flower, so only the utility is measured):

- an MLP 128-64 trained by FedAvg on **exactly the client partitions of B3** (alpha 0.5, same seed), evaluated on the same real test set;
- no hyper-parameter tuning (batch 256, lr 1e-3 as for the CVAE);
- the best round chosen on val;
- two budgets (30 rounds × 2 epochs like the CVAE FL, and 100 rounds);
- `FedMLPcw` uses class weights computed from the summed class counts of the clients (**the clients must share their class counts**);
- `CentMLP*` are controls with the same recipe on the pooled data.

Results (test macro-F1, 3 seeds, 30 rounds): FedMLP 0.319 ± 0.011, FedMLPcw 0.429 ± 0.016, CentMLP 0.349, CentMLPcw 0.512; 100 rounds: 0.337 / 0.432 /
0.366 / 0.536.

Against the CVAE route with generated data only (TSTR-MLP): B3 0.420, M2 0.417: FedMLPcw is **no different within the noise** (+0.009 and +0.012;
rare-class recall 0.314 against 0.367 for B3: lower), the plain FedMLP is **lower** (−0.101); CentMLPcw beats even SMOTE (B1b-MLP 0.469).

Consequence for 9.9: the "remaining ground" of the CVAE weakens: training the detector itself by FL is no worse than the CVAE route, cheaper, and has
no generated data to protect; what remains for the CVAE is shareable data, which the study measures only through TSTR and cannot prove private.

Limits: one untuned architecture (the CVAE was tuned on val), 3 seeds, no DP/SecAgg version of the direct classifier, no federated SMOTE yet.

`interpret` reads `results/fed_classifier.json` (new key `fed_classifier` in `interpretation.json`); section 9.9, the "Why a CVAE at all?" bullet in
9.0 (hence also in the README), one row of the 9.10 table and the limitations list are generated from this file

**Evidence:** `fed_classifier.py`, `results/fed_classifier.json`, `interpret_report.py`, `tests/test_fed_classifier.py`

[back to the row in the table](#row-1316)

#### 13.17

New command `ppfeddata sensitivity` (`sensitivity.py`): every scenario is a separate "world" (`data/_sens/<tag>`, `artifacts/_sens/<tag>`, its own
manifest; the inventory and the raw-data scan cache are copied, so the raw files are not read again) that reruns Phases 3-4, B0, B3 (and M1-ε5 of the
DP-tuned family for A5) with 3 seeds and the same hyper-parameters: **A4-s1, A4-s2** (`split_seed` 1 and 2; test groups shared with the main version:
1 and 0 of 11), **A5-cap20** (`max_rows_per_stream: 20`; a train stream has at most 4 rows against 190, mean 1.02 against 1.16).

Results (verdict by the spec's rule on the test set of that world): TSTR against B0 (RF) **worse** in all 4 worlds (−0.051 to −0.063); TSTR against B0
(MLP) **better** in all 4 (+0.041 to +0.092); R1 with the MLP (TAug − B0) **better** in all 4 (+0.020 to +0.043); DP cost (RF, MLP) **worse** in both
worlds where it ran (main and A5: −0.141/−0.166 and −0.131/−0.174).

**The only difference: R1 with the RF** (TAug − B0): "no effect" in the main version (+0.0006) and A5 (+0.0004) but "better" in A4-s1 (+0.0026) and
A4-s2 (+0.0014): a very small difference (< 0.003) whose CI clears 0 because the seed std of B0-RF is tiny, so the conclusion "no improvement for the
RF" is right in size but the rule's verdict depends on the test groups.

The final report has section 8c (and a bullet in 9.0, hence in the README); the limitations list says A4 was run and how many comparisons kept their
verdict.

Limits: only two other choices of `split_seed`; 8/11 subclasses have only one capture file, so changing the seed mostly shifts blocks; the
hyper-parameters were tuned only once; A2 (quota) and A3 (11 classes) still not run

**Evidence:** `sensitivity.py`, `results/sensitivity.json`, `results/reports/sensitivity.md`, `tests/test_fed_classifier.py`

[back to the row in the table](#row-1317)

#### 13.18

Tried on a **clean venv** (Python 3.13.5): `pip install -r requirements-lock.txt` and `pip install -e .` exit 0, `--help`, `pytest -q` **346 passed, 9
skipped** (954.6 seconds; the skipped cases need processed data or models), `run --stage trial --dry-run` prints the plan of 10 configurations without
errors.

The copy holds only the files tracked by git (2.8 MB, no data), taken before the changes 13.16-13.17. Recorded in `results/reports/clean_install.md`
(written by hand from the log, `accept` reads this file). **Not tested**: Phases 1-5 from the raw data in the clean copy and running the matrix there;
so D10 stays PARTIAL

[back to the row in the table](#row-1318)

#### 13.19

New command `ppfeddata mia` (`mia_model.py`): an attack **with access to the released model** (score = the negative −ELBO of a record under the
class-conditional CVAE, 8 z samples; calibrated score = ELBO of the reference model − ELBO of the target model, the reference model trained with the
same recipe on the other half of the train pool).

The train pool is split at random into two halves by seed; model A is trained on half 1, B on half 2, with exactly the FL recipe of the main study
(the same ε for DP: 0.9998 / 4.9996 / 9.9993), the attack runs in both directions and is averaged; the AUC is computed within every class, then
averaged (class-balanced), the rare classes reported separately.

Members and non-members come from the same capture groups, so a distribution shift is not mistaken for leakage. Every FL model runs in a separate
world (`data/_mia`, `artifacts/_mia`). **Positive control (centralised CVAE, same attack, 3 seeds): passes.**

Calibrated AUC 0.664 ± 0.022 with a CVAE overfitted on 500 rows (rare classes 0.704; TPR at 1 % FPR is 0.049), 0.545 ± 0.011 with 5,000 rows × 100
epochs, 0.509 ± 0.005 with half the train pool × 30 epochs: it falls exactly with the degree of overfitting, while the Phase 6 attack on the generated
data reaches only 0.519 on the same overfitted CVAE.

**FL models (3 seeds): B3 0.500 ± 0.004, M1-ε1 0.497 ± 0.002, M1-ε5 0.496 ± 0.001, M1-ε10 0.496 ± 0.002** (rare classes 0.500 / 0.496 / 0.494 / 0.494;
uncalibrated score 0.499-0.500): **no leakage detected for any model, not even the non-private B3.**

Consequences: D6c now PASSES thanks to this attack (only this attack; the attack on the generated data still fails); and DP **brings no measurable
privacy benefit** because there is nothing to reduce yet: B3 (5 clients, 30 rounds, 30 effective epochs) does not memorise at the level this attack
can see.

The ε guarantee is still a formal guarantee; the "not detected" conclusion is evidence of absence for one attack family only (loss-based, with a
reference), at the record level, 3 seeds; group privacy (a whole capture), stronger attacks (many shadow models, full LiRA) and models more overfitted
than B3 in the FL setting are not tested.

SecAgg is not attacked separately because it does not change the released weights. Report section 9.4 has the control table, the model table and the
AUC per class; the R4 bullet in 9.0, section 9.9 and the limitations list mention the result; `accept` D6c reads this file

**Evidence:** `mia_model.py`, `results/mia_model.json`, `interpret_report.py` (`_mia_block`), `acceptance.py`, `tests/test_mia.py`

[back to the row in the table](#row-1319)

#### 13.20

Command `ppfeddata fed-baseline --protected` (`fed_protected.py`): a FedAvg MLP with class weights, **tuned on val** (seed 0, 30 rounds; a grid of 3
learning rates × 2 widths: chose lr 0.003, width (256, 128); with DP a grid of 3 lr × 3 clipping bounds at ε = 5: chose lr 0.005 and clipping bound 8,
**at the edge of the grid**, so the grid is still small), then 6 variants × 3 seeds:

- unprotected,
- **arithmetic SecAgg** (the SecAgg+ quantiser: weight n_i/max_weight, clip ±16, stochastic rounding to 2^22 levels, integer sum; the masks cancel
  exactly, so they are not simulated: only the arithmetic effect on utility is measured, not the protection or the cost),
- **client DP-SGD** at ε = 1,
- 5,
- 10 (Opacus, Poisson, the same RDP accountant and δ = 1e-5, one σ per client for the whole run; achieved ε 1.000 / 4.999 / 10.000),
- and DP ε = 5 + arithmetic SecAgg.

Every row is compared with the CVAE-route row **with the same protection** (TSTR-MLP of B3, M2, M1d-ε, M3d).

Results (test macro-F1, 3 seeds; direct / CVAE): unprotected 0.417 / 0.420 (−0.003, no difference); SecAgg 0.416 / 0.417 (−0.001, no difference); DP ε
1 0.246 / 0.205 (+0.041, **better**); ε 5 0.285 / 0.258 (+0.028, no difference by the rule because below the seed std); ε 10 0.292 / 0.243 (+0.048,
**better**); DP ε 5 + SecAgg 0.281 / 0.256 (+0.026, no difference).

So **direct beats the CVAE route at 2 of the 6 protection levels, no difference at 4, worse at 0**; the rare-class recall of the direct classifier is
clearly lower without protection (0.298 against 0.367) and close at the other levels.

Tuning on val **does not improve test** against the untuned version of 13.16 (0.417 against 0.429; within the std of 0.02). Consequence for 9.9: even
when the direct route gets the same DP and SecAgg, the CVAE route does not win; what remains of the case for the CVAE is the shareable generated data.

Limits: a small tuning grid with DP at its edge, one MLP architecture, round and hyper-parameter choices on non-private val (as for the CVAE), ε is
that of the whole plan (an upper bound for the chosen round), SecAgg is an arithmetic simulation, class weights need the clients' class counts (the
labels are not protected).

The first two runs crashed (code 139) when run in parallel with `mia` (Opacus + torch): rerun alone, the results are cached by `config_hash` in
`artifacts/fed_protected_cache.json` for resuming

**Evidence:** `fed_protected.py`, `results/fed_classifier.json` (keys `tuning`, `protected`), `interpret_report.py` (`_fed_protected`),
`tests/test_mia.py`

[back to the row in the table](#row-1320)

#### 13.21

`python -m pytest -q`: **376 passed**, 8 warnings (pre-existing), 583 seconds, exit code 0 (365 before; 11 tests added in `tests/test_mia.py`: half
train pools, AUC per class, the calibrated score removes the record's difficulty, deterministic −ELBO, the attack detects an overfitted CVAE and does
not separate two identical models, the mean over seeds, the SecAgg+ quantiser matches the weighted mean within the quantisation bound, the MLP DP-SGD
counts steps and reproduces, the report paragraphs, D6c).

`accept` after the change: **11 PASS, 1 PARTIAL (D10), 0 FAIL** (D6c from FAIL to PASS thanks to 13.19). `package` rerun

[back to the row in the table](#row-1321)

#### 13.22

`.gitignore` blocked only `data/inventory/`, `interim/`, `processed/`, `partitions/`, so **`data/_sens/` (1,635 files: the `train/val/test.parquet` of
A4-s1, A4-s2, A5-cap20 and the scan cache `_scan/*.npz`) slipped into commit `1d67fda` and was pushed**; `data/_mia/` (126 MB) was not blocked.

Now `.gitignore` blocks everything under `data/` except `data/.gitkeep`, and `data/_sens/` is removed from the index (`git rm --cached`, the files on
disk kept). **The files are still in the git history and on GitHub** until the history is rewritten (not done, waiting for the user's decision)

[back to the row in the table](#row-1322)

## Phase 14 - Optimisation round of M1, M2, M3 (O0-O5, spec v1.4)

| # | Spec says | Actual / change | Evidence | Status |
|---|---|---|---|---|
| O0.1 | Multi-metric scorecard, Pareto front, baseline (Phase 14, O0) | <a id="row-o01"></a>New command `ppfeddata scorecard` (`scorecard.py`) reads `summary.csv`, `runs.csv` (seed std of the rare-class recall), `mia_model.json`, `fed_classifier.json`; writes `results/scorecard.json` and `results/reports/scorecard.md`; `--freeze-baseline` writes `results/scorecard_baseline.json` once (a second time is refused). [full text below](#o01) | `scorecard.py`, `tests/test_scorecard.py` (10 tests) | RECORDED |
| O0.2 | Validity rule | <a id="row-o02"></a>**Found while building the scorecard:** the most quoted DP numbers (M1 ε 1/5/10 = 0.266 / 0.285 / 0.292, M3 ε 5 = 0.290, TSTR-MLP) belong to the **residual-noise** variant, whose `residual_std` is computed from train outside ε. [full text below](#o02) | `results/reports/scorecard.md` | RECORDED |
| O0.3 | Pareto front at the baseline | <a id="row-o03"></a>Pareto front: B3, M2 (no DP), M1-ε1, M1-ε5, M3-ε5. [full text below](#o03) | `results/scorecard_baseline.json` | RECORDED |
| O1.1 | O1(a): per-class `residual_std` with DP | <a id="row-o11"></a>`fl/dp_stats.py`: after training, every client uses the final model (already DP, so this is post-processing) to compute the residuals on the numeric columns, **clips their L2 norm to `res_clip` = C**, releases (S_c = Σ r⊙r, N_c) for every class with Gaussian noise; the sensitivity of the whole release (adding/removing one record) is √(C⁴ + 1) because ‖r⊙r‖₂ ≤ ‖r‖₂² ≤ C². [full text below](#o11) | below | RECORDED |
| O1.2 | O1(c): class balancing at the client | <a id="row-o12"></a>Class weights in the loss (`hp.cw_power` = p): w_c = (n / (number of classes present × n_c))^p, clamped at 10, normalised so that the mean over records is 1; computed from the client's own labels (the labels are not protected, as in the whole study). [full text below](#o12) | below | RECORDED |
| O1.3 | O1(b): tuning at full scale, separately for every ε | <a id="row-o13"></a>`tune_dp_full.py`, command `tune-dp-full`: every trial is one real FL run (Flower, 5 clients, seed 0, the same code path as M1), 30 trials per ε (Optuna TPE, SQLite, resumable), the first trial is the M1d-t21 set-up plus a 5 % statistic. [full text below](#o13) | `tune_dp_full.py`, `configs/best_cvae_dp_full.yaml` | RECORDED (search and final step done 2026-10-08; results in O1.9) |
| O1.4 | Partial results of O1(b) (the user stopped at 16:35 on 2026-10-07 to switch agents) | <a id="row-o14"></a>**ε = 5 done:** 30 trials, 26 complete, 4 errors. [full text below](#o14) | below | RECORDED (continued in O1.8, O1.9) |
| O1.5 | O1(b) continued after the hand-over: width 256 dropped, a non-repeating sampler | <a id="row-o15"></a>(1) Trials with width 256 are **pruned at once** (`optuna.TrialPruned`, `tune_dp_full.skip_reason`) instead of running and dying after ~8 minutes for lack of RAM (O1.4). [full text below](#o15) | `tune_dp_full.py`, `tests/test_o1.py` (2 new tests) | RECORDED |
| O1.8 | Smaller search budget (approved by the user 2026-10-07 23:14) | <a id="row-o18"></a>**Evidence (val, 1 seed, completed trials only):** ε 5: best over time 0.225 (anchor) → 0.236 after 1.5 hours → 0.259 after 2.1 hours → 0.272 after 2.6 hours: a long search helps (+0.047, more than the 0.02-0.04 seed spread of M1 on test). [full text below](#o18) | `tune_dp_full.py`, `tests/test_o1.py`, `artifacts/o1_search.log` | RECORDED |
| O1.9 | O1 results on test (3 seeds, classifier by val; `results/reports/scorecard.md`, 2026-10-08) | <a id="row-o19"></a>**The CVAE re-tuned per ε at full scale does not improve meaningfully.** [full text below](#o19) | below | RECORDED |
| O1.6 | Against the baseline (O0) | <a id="row-o16"></a>`vs_baseline` used to compare only the labels present in both tables, so the new rows `M1o-eps<e>`, `M3o-eps<e>` (and `(plain)`) were not compared. [full text below](#o16) | `scorecard.py`, `tests/test_scorecard.py` (1 new test) | RECORDED |
| O1.7 | New mixing protocol TAugR (approved by the user 2026-10-07) | <a id="row-o17"></a>The TAug of Phase 6 adds generated data to every class up to 20,000 rows, so a rare class (1,000-3,000 real rows) receives up to 19,000 generated rows; the gain over B0 is ≈ 0 for every configuration (O0.3). [full text below](#o17) | below | RUN in O3.2 (B3, M2, MGs, MGb): gain ≈ 0 |
| O2.1 | O2(a): M3-distributed (the user chose to do both (a) and (b), 2026-10-07) | <a id="row-o21"></a>Distributed DP through SecAgg is not valid for the current M1/M3 (many local DP-SGD steps + Adam at the client: the noise of the other clients has passed through non-linear training before the sum). [full text below](#o21) | below | NOT RUN: change of direction to FedDP-Marginal (2026-10-08, O2.3); code and tests kept |
| O2.2 | O2: SecAgg+ bandwidth (the user approved patching Flower, 2026-10-07) | <a id="row-o22"></a>**Found:** Flower's SecAgg+ client sends the masked vector as **int64** whatever the modulus (8 bytes per parameter; `secaggplus_mod._collect_masked_vectors`), so changing `quantization_range`/`modulus_range` in the configuration does not reduce the bytes. [full text below](#o22) | below | SWEEP FOR THE CVAE NOT RUN (change of direction); the uint32 encoding is used for FedDP-Marginal in O2.3 |
| O3.1 | O3: a second generator (the user chose to write it ourselves, 2026-10-07) | <a id="row-o31"></a>`models/marginal.py` (`MG`): 37 attributes (13 numeric columns cut into 64 equal bins on the encoded domain [−5; 5], a public domain because the values are clamped at `clip_sigma`; 19 flags/binaries; 5 categorical columns). [full text below](#o31) | below | GRID SEARCH DONE (val, seed 0: ε 1 0.342 with 32 bins; ε 5 0.407 with 4 bins; ε 10 0.410 with 8 bins; differences within the grid ≈ ±0.02), 3 SEEDS DONE (results in O1.9) |
| O2.3 | New O2 (after the change of direction): rigorous distributed DP for FedDP-Marginal (approved by the user 2026-10-08) | <a id="row-o23"></a>**Change of direction (2026-10-08):** the framework's main generator is **FedDP-Marginal** (`models/marginal.py`, configurations MGd/MGl/MGs), the CVAE becomes the baseline (evidence O1.9); the DP-FedSGD search and the SecAgg bit sweep for the CVAE are not run. [full text below](#o23) | below | RECORDED |
| O3.2 | O3: full evaluation and improvement of FedDP-Marginal (approved by the user 2026-10-08) | <a id="row-o32"></a>**(b) Improvements** (`models/marginal_bn.py`: a per-class Bayesian network, the tree being the degree-1 case; every option keeps the number of tables per record of the 3 releases, so the accounting does not change). [full text below](#o32) | below | RECORDED |
| O3.3 | O3 addition: post-processing of the released tables (approved by the user 2026-10-08) | <a id="row-o33"></a>`marginal.refine` (no extra ε, uses only the released tables) … [full text below](#o33) | below | RECORDED |
| O4.1 | O4: `ppfeddata recommend` (approved by the user 2026-10-07) | <a id="row-o41"></a>`recommend.py`: the input is the deployment requirement: whether the server can be trusted (not trusted: keep only configurations with SecAgg or local DP), whether clients may collude (yes: distributed DP computes ε with one honest client), the maximum ε, MB per round, total MB, number of rounds, priority (TSTR macro-F1, binary F1, rare-class recall), minimum rare-class recall. [full text below](#o41) | below | CODE DONE (runs once the scorecard has the new rows) |
| O4.2 | O4: robustness, 11 classes, extended recommend, section 9.10b (the user approved the compact level 2026-10-08) | <a id="row-o42"></a>**(a) Federation (ε 5, `ppfeddata robustness`, `results/reports/robustness.md`):** FedDP-Marginal releases only sums over the clients, so with distributed noise the released tables do not depend on the split; every client's noise is seeded by (seed, release, client id), so α 0.1 and α 10 give **identical results** (TSTR 0.412, binary F1 0.903, rare recall 0.287; 1 seed, as planned). [full text below](#o42) | below | RECORDED |
| O5.1 | O5: report and packaging (approved by the user 2026-10-08, including the optional part) | <a id="row-o51"></a>**Spec v1.5:** the premise changes (FedDP-Marginal is the main generator, the CVAE the baseline), the O2-O5 rules (distributed Skellam DP through real SecAgg+, ε by number of honest clients, selection on val with 3 seeds, post-processing costs no ε, no lower noise for the rare classes only, robustness, `recommend`), change history. [full text below](#o51) | below | RECORDED |
| O5.2 | D10: rerun Phases 1-5 from the raw data on a clean copy (approved by the user 2026-10-08) | <a id="row-o52"></a>A copy from `git ls-files -co --exclude-standard` at 1a0c6c8 (214 files, 3.8 MB, no `data/`, `artifacts/`, `configs/local.yaml`), a new venv, installed from `requirements-lock.txt` (523 s), raw data through `PPFEDDATA_RAW_ROOT`; `inventory` 126 s, `harmonize` 2,547 s (full scan, no cache), `sample` 414 s, `preprocess` 14 s, `check` 175 s, every command exit 0. [full text below](#o52) | `results/reports/clean_install.md`, `acceptance.py` | RECORDED |

#### O0.1

New command `ppfeddata scorecard` (`scorecard.py`) reads `summary.csv`, `runs.csv` (seed std of the rare-class recall), `mia_model.json`,
`fed_classifier.json`; writes `results/scorecard.json` and `results/reports/scorecard.md`; `--freeze-baseline` writes
`results/scorecard_baseline.json` once (a second time is refused).

The classifier of every protocol is chosen by **val macro-F1**, so the TSTR numbers of the scorecard may differ from the "MLP" or "RF" numbers of the
final report

[back to the row in the table](#row-o01)

#### O0.2

**Found while building the scorecard:**

- the most quoted DP numbers (M1 ε 1/5/10 = 0.266 / 0.285 / 0.292, M3 ε 5 = 0.290, TSTR-MLP) belong to the **residual-noise** variant, whose
  `residual_std` is computed from train outside ε.
- The final report already used the plain decoder as the main number (spec 7, v1.3), but the summary table in the discussion quoted these numbers by
  mistake.
- Valid numbers (plain decoder, classifier by val): **M1 ε 1 / 5 / 10 = 0.227 / 0.258 / 0.243, M3 ε 5 = 0.256**; B3 0.420, M2 0.417. So the gap caused
  by DP is 0.16-0.19 macro-F1, not 0.13

[back to the row in the table](#row-o02)

#### O0.3

Pareto front: B3, M2 (no DP), M1-ε1, M1-ε5, M3-ε5. **M1-ε10 is dominated by M1-ε1 and M1-ε5** (a larger ε without better utility): the utility curve
over ε is not monotone, because the DP family was tuned at ε 5 and then used for all three levels (O1 tunes every ε separately). TAug gain ≈ 0 (\|Δ\|
≤ 0.001) for every configuration.

The classifier trained directly by FL (reference) under DP: 0.246 / 0.285 / 0.292, **above the valid CVAE route** at the same ε. The MIA with model
access has not been run for M2 and M3 (n/a)

[back to the row in the table](#row-o03)

#### O1.1

`fl/dp_stats.py`: after training, every client uses the final model (already DP, so this is post-processing) to compute the residuals on the numeric
columns, **clips their L2 norm to `res_clip` = C**, releases (S_c = Σ r⊙r, N_c) for every class with Gaussian noise; the sensitivity of the whole
release (adding/removing one record) is √(C⁴ + 1) because ‖r⊙r‖₂ ≤ ‖r‖₂² ≤ C².

The server sums and takes std_c = √(max(S_c, 0) / max(N_c, 1)), clamped at C. **Differences from Phase 7:** it is the root mean square (the mean
residual is not subtracted, because releasing Σ r as well costs more noise) and it is computed on the clipped residuals.

Accounting: one unsampled Gaussian release (RDP α / 2σ²), composed in RDP with every client's DP-SGD; `sigma_stat` is set so that the release alone
costs `stat_frac` × ε, then the training σ is recalibrated so that the total reaches ε.

With the statistic, the accountant also uses orders α up to 1024 (`STAT_ALPHAS`; with Opacus's default orders ≤ 63, a single release cannot have an ε
below ~0.12); without it the accounting is unchanged. The independent ε recomputation (`eval/dp_check.py`) adds a / (2σ_stat²).

The σ_stat calibration is hand-written (binary search), because Opacus's `get_noise_multiplier`, stepping by 0.01 × 10, is too coarse here.

Check: ε = 5, `stat_frac` 0.05: σ_stat 14.57, training σ 2.7686 → 2.7715 for a 4,000-row client (the release barely increases the training noise);
combined ε 4.998 (Opacus) and 4.999 (independent)

**Evidence:** `fl/dp_stats.py`, `fl/dp_utils.py`, `eval/dp_check.py`, `tests/test_o1.py`

[back to the row in the table](#row-o11)

#### O1.2

Class weights in the loss (`hp.cw_power` = p): w_c = (n / (number of classes present × n_c))^p, clamped at 10, normalised so that the mean over
records is 1; computed from the client's own labels (the labels are not protected, as in the whole study).

Under DP-SGD the per-sample gradient is still clipped to C after weighting, so ε does not change; the consequence is that the weights act only on
samples whose gradient is smaller than C. p = 0 keeps the old behaviour (every earlier run unchanged).

Class-balanced sampling is not used: it breaks the uniform Poisson sampling assumption of the accountant

**Evidence:** `fl/core.py` (`class_weights`), `models/cvae.py` (`loss_terms(..., weights)`)

[back to the row in the table](#row-o12)

#### O1.3

`tune_dp_full.py`, command `tune-dp-full`: every trial is one real FL run (Flower, 5 clients, seed 0, the same code path as M1), 30 trials per ε
(Optuna TPE, SQLite, resumable), the first trial is the M1d-t21 set-up plus a 5 % statistic.

Space: latent {8, 16, 32}, width {64, 128, 256}, batch {256, 512, 1024, 2048}, β [0.1; 2], lr [5e-4; 2e-2] (wider than Phase 9 because the chosen lr
of 0.0045 was close to the 5e-3 edge), C [0.5; 50], rounds {15, 30, 50}, local epochs {1, 2, 4}, `cw_power` {0; 0.5; 1}, `stat_frac` {0.02; 0.05;
0.1}, `res_clip` {0.5; 1; 2; 4}.

Score: **val** macro-F1 of an RF (100 trees) on 5,000 generated rows per class, taking the better variant between the plain decoder and the DP
residual noise; the binary F1 and the val rare-class recall are stored with it. The run ledger and the test set are not touched.

Final step (`--final`): the best trial of every ε runs 3 seeds as `M1o-t<n>-eps<e>` and `M3o-...` (same set-up + SecAgg+, every client still adds the
full noise itself: M3-local), every model evaluated with both variants, both within ε

[back to the row in the table](#row-o13)

#### O1.4

**ε = 5 done:**

- 30 trials, 26 complete, 4 errors.
- Best is **#27**: val macro-F1 **0.272** (plain decoder; val binary F1 0.880; val rare-class recall 0.219; ε 4.9998; FL 105 s) against **0.225** for
  the anchor (#0 = the M1d-t21 set-up + a 5 % statistic; FL 407 s).
- Parameters of #27: latent 8, width 64, batch 1024, β 0.136, lr 0.0096, C 22.9, 50 rounds × 1 epoch, `cw_power` 0.5, `stat_frac` 0.02, `res_clip` 1.0
  (#25 is almost the same: 0.271).
- The DP residual-noise variant wins in 8/26 trials but not in the leading group (best 0.251); at #27 it gives 0.269.
- **ε = 1 stopped at 5 trials:** #0 (anchor) 0.206, #3 0.128; #1, #2 errors; #4 stopped mid-run and marked FAIL. **ε = 10 not run yet.**
- **Errors:** every trial with width 256 (ε 5: #1, #9, #20, #22; ε 1: #1) and one with batch 2048 / latent 32 (ε 1: #2; the same parameters ran at
  ε 5) died because a Ray actor lost its connection (Windows 10054) after 3 attempts: most likely out of RAM (Opacus per-sample gradients × 5 parallel
  actors, a machine with 15.7 GB of usable memory). Not evaluated on test yet, no 3-seed numbers yet

**Evidence:** `artifacts/optuna_dpfull_eps{5,1}_6class.db`, `artifacts/o1_search.log`, `configs/best_cvae_dp_full.yaml` (ε 5 only)

[back to the row in the table](#row-o14)

#### O1.5

- (1) Trials with width 256 are **pruned at once** (`optuna.TrialPruned`, `tune_dp_full.skip_reason`) instead of running and dying after ~8 minutes
  for lack of RAM (O1.4).
  - The choice lists of `SPACE` are unchanged, because an existing study refuses a different categorical distribution.
  - At ε = 5 no width-256 trial completed, so the effective space of the three studies is still the same.
  - The batch 2048 / latent 32 combination is not pruned (the same parameters ran at ε 5).
- (2) Because pruned or failed trials still count against the budget of `study.optimize(n_trials=...)`, the loop now runs until `n_trials` trials are
  COMPLETE, with at most 3 × `n_trials` attempts.
- (3) A `TPESampler(seed=0)` re-created at every command call repeats exactly the starting points already run (evidence: #1-#4 of ε 1 have the same
  parameters as #1-#4 of ε 5); the sampler is now reset after loading the study with `seed + the number of existing trials`.
  - Consequence: ε 1 (resumed) and ε 10 (new, seed 1 because the anchor was already queued) have starting points different from ε 5; the ε 5 study is
    not affected (already finished)

[back to the row in the table](#row-o15)

#### O1.8

**Evidence (val, 1 seed, completed trials only):**

- ε 5: best over time 0.225 (anchor) → 0.236 after 1.5 hours → 0.259 after 2.1 hours → 0.272 after 2.6 hours: a long search helps (+0.047, more than
  the 0.02-0.04 seed spread of M1 on test).
- ε 1: 0.206 → 0.229 after 0.4 hours → 0.234 after 1.8 hours: after the first 25 minutes only +0.005, below the seed spread (0.03).
- Meanwhile the MG generator (O3.1) reaches 0.342 / 0.407 / 0.410 at ε 1 / 5 / 10 on val, 0.11-0.14 above every CVAE trial.
- **Change:** ε 1 stops at **28** completed trials (#36 stopped mid-run, marked FAIL); ε 10 **12** trials instead of 30; the DP-FedSGD search (O2)
  **12** trials per ε instead of 30.
- Added a block on **width 128 + batch 2048** (`skip_reason`): #11 and #28 at ε 1 both died because a Ray actor lost its connection (10054); #28 died
  while the machine was running nothing else.
- Consequence: the three ε no longer have the same budget (30 / 28 / 12); stated in the report.
- **Search results (val, seed 0):** ε 1: best #33 0.234 (anchor 0.206; latent 8, width 128, batch 256, 30 rounds × 4 epochs, C 0.64, `cw_power` 1,
  `stat_frac` 0.02, `res_clip` 4, plain decoder); ε 5: #27 0.272 (anchor 0.225); ε 10: #12 0.277 (anchor 0.267; latent 8, width 128, batch 256, 30 ×
  2, C 5.3, `cw_power` 0, `stat_frac` 0.05, DP residual noise), 12 trials: 9 complete, 6 pruned by the RAM rule

[back to the row in the table](#row-o18)

#### O1.9

**The CVAE re-tuned per ε at full scale does not improve meaningfully.**

- TSTR macro-F1 (baseline O0 → O1): ε 1: M1 0.227 ± 0.030 → M1o 0.182 ± 0.019 (DP residual) / 0.195 ± 0.052 (plain), M3o 0.170-0.184: **worse than the
  baseline**; ε 5: M1 0.258 ± 0.018 → M1o 0.271-0.287 ± 0.03, M3 0.256 → M3o 0.261-0.272: within the seed spread; ε 10: M1 0.243 ± 0.037 → M1o
  0.271-0.289 ± 0.04-0.06, M3o 0.261-0.263: within the seed spread.
- At ε 1 trial #33 was good on val (0.234, 1 seed) but poor on test: selection overfitted val when every trial has only 1 seed (winner's curse); the
  val score of the final runs themselves is also low (0.17-0.19).
- The DP residual statistic (O1(a)) makes the DP variant valid but does not beat the plain decoder.
- A real gain: a smaller model at ε 5 (width 64: 0.54 MB per round against 1.46; FL 122 s against 272 s).
- **The MG generator (O3) is far ahead:** MGd ε 1 / 5 / 10 = 0.349 ± 0.026 / 0.417 ± 0.009 / 0.427 ± 0.008 (B3 without DP 0.420 ± 0.014; M2 0.417),
  rare-class recall 0.187 / 0.291 / 0.312 (B3 0.367), binary F1 0.821 / 0.909 / 0.897; MGl (local DP) 0.253 / 0.374 / 0.413.
- Pareto front: B3, M2, MGd-ε1, MGd-ε5, MGd-ε10, MGl-ε10; every CVAE row with DP is dominated. The TAug gain is still ≈ 0 for every configuration, MG
  included

**Evidence:** `results/reports/scorecard.md`, `results/scorecard.json`, `results/reports/recommend.md`

[back to the row in the table](#row-o19)

#### O1.6

`vs_baseline` used to compare only the labels present in both tables, so the new rows `M1o-eps<e>`, `M3o-eps<e>` (and `(plain)`) were not compared.

Now every row of the optimisation round is compared with the **valid** baseline row of the same method and ε (`scorecard.counterpart`); the baseline
has M3 only at ε 5, so M3o at ε 1 and 10 is compared with M1 at the same ε (at the baseline SecAgg barely changes utility: ε 5, M3 0.256 against M1
0.258).

The table "Change against the baseline" gets a `baseline` column naming the baseline row used. The seed rule is unchanged

[back to the row in the table](#row-o16)

#### O1.7

The TAug of Phase 6 adds generated data to every class up to 20,000 rows, so a rare class (1,000-3,000 real rows) receives up to 19,000 generated
rows; the gain over B0 is ≈ 0 for every configuration (O0.3).

**TAugR** keeps all real rows and adds generated rows only for the **rare classes** (≤ 5,000 train rows), count = ratio × the real rows of the class,
ratio ∈ {0.25; 0.5; 1; 2} chosen by the **val** macro-F1 of seed 0 (one choice per generator × classifier), then used for every seed.

Ratio 0 (= B0) is not a candidate: the protocol measures the contribution of the generated data. The stored `synthetic.npz` are reused, the generators
are not retrained. The scorecard gets a utility axis `taugr_gain` (= TAugR macro-F1 − B0 with the same classifier; the classifier chosen by val). The
O0 baseline has no such axis (n/a in the baseline comparison).

Limitation: the ratio is chosen on real, non-private val data, like the choice of classifier

**Evidence:** `eval/taug_rare.py`, command `taug-rare`, `scorecard.py`, `aggregate.py`, `tests/test_taug_rare.py` (3 tests)

[back to the row in the table](#row-o17)

#### O2.1

Distributed DP through SecAgg is not valid for the current M1/M3 (many local DP-SGD steps + Adam at the client: the noise of the other clients has
passed through non-linear training before the sum).

**(a) DP-FedSGD** (`fl/dpfedsgd.py`): **one** step per round; every client samples with Poisson at the same rate q, sums the per-sample gradients
clipped to C (torch.func, vmap), adds N(0, σ²C²/K); SecAgg returns the sum = the Gaussian mechanism of centralised DP-SGD on the union of the data
with rate q; the server divides by the public q·N, an Adam step (post-processing).

Accounting: T rounds of the subsampled Gaussian, composed with the release of the residual statistic whose noise is also split over K (`noise_share`
1/K = part **(b)**). σ calibrated with `dp_utils.calibrate_noise` (split out of `calibrate_sigma`, old behaviour unchanged, tested).

**Trust assumption:** the clients follow the protocol; if only h clients add real noise, the effective σ = σ√(h/K); ε reported with h = K and h = 1.
Example ε 5, q 0.023, 20 rounds: σ 0.62, ε (h = K) 4.995, ε (h = 1) 34.4.

**In-process simulation** (no Flower): the SecAgg+ masks cancel exactly; the stochastic quantisation of SecAgg+ is simulated (clip ±16, 2²²
levels).

**Limitations:** the accounting is that of a continuous Gaussian sum; because one client's message is not DP by itself, quantising each message is not
strictly post-processing; a tight proof needs a discrete mechanism (distributed discrete Gaussian, Kairouz 2021; Skellam, Agarwal 2021); the
quantisation step of 7.6e-6 is far smaller than the noise.

Bytes per round are an **estimate** = bytes per parameter measured in M2 × the parameter count (0.81 MB per round for 13,388 parameters); the number
of rounds is much larger than for M1/M3, so the scorecard gets a total-MB column = MB per round × rounds (new cost axis `bytes_total`). Speed:
~0.1-0.25 s per round on 1 thread.

Search `tune-fedsgd` (Optuna per ε, the same val scoring as O1, statistic with `noise_share` 1/K) and final step `M3f-t<n>-eps<e>`

**Evidence:** `fl/dpfedsgd.py`, `tune_fedsgd.py`, `fl/dp_utils.py`, `scorecard.py`, `aggregate.py`, `tests/test_dpfedsgd.py` (8 tests)

[back to the row in the table](#row-o21)

#### O2.2

**Found:**

- Flower's SecAgg+ client sends the masked vector as **int64** whatever the modulus (8 bytes per parameter; `secaggplus_mod._collect_masked_vectors`),
  so changing `quantization_range`/`modulus_range` in the configuration does not reduce the bytes.
- **Patch** (inside the project's process, the installed package is not modified; `secagg.set_compact`, switched on per run with `secagg.compact`):
  after the final `mod`, the client casts to uint32 (modulus 2^32) or uint16 (2^16); the server sums the uint arrays and the overflow is exactly the
  protocol's addition mod 2^b; the server-side `mod` casts to int64 first (NumPy 2 refuses `uint16 % 65536`).
- Levels: `c32` = modulus 2^32, 2^22 levels (same sum as M2, only the bytes change); `c16` = modulus 2^16, 2^13 levels (5 × 2^13 < 2^16, so the sum
  does not overflow, `check_compact`; quantisation step 2·16/2^13 ≈ 0.004 on every weighted parameter, coarser than M2).
- Every run still goes through the per-round sum check of `secagg.verify_round`.
- Configurations `M2-c32`, `M2-c16`, `M3o-t<n>-eps<e>-c16`; command `secagg-bits`. The default (no `compact`) keeps the old behaviour

**Evidence:** `fl/secagg.py`, `fl/app.py`, `fl/bandwidth.py`, `aggregate.py`, `scorecard.py`, `tests/test_secagg_compact.py` (5 tests)

[back to the row in the table](#row-o22)

#### O3.1

`models/marginal.py` (`MG`): 37 attributes (13 numeric columns cut into 64 equal bins on the encoded domain [−5; 5], a public domain because the
values are clamped at `clip_sigma`; 19 flags/binaries; 5 categorical columns).

**Three releases**, each the sum over the clients of count tables + Gaussian noise (a record adds 1 to one cell of every table, so the L2 sensitivity
of m tables is √m; the sum of the count tables is exactly what SecAgg computes, and because every release is **one** additive mechanism, splitting the
noise over the clients is **valid**, unlike M1/M3):

- (1) fine 1-way marginals per class → coarse bins by quantiles (post-processing);
- (2) every 2-way pair on the coarse bins → noisy MI → maximum spanning tree (Chow-Liu);
- (3) the tables (root, y) and (parent, child, y) of the edges.
  - Sampling follows the tree for every class, the numeric columns refined by the fine marginals and then uniform within the bin, finally through the
    same `postprocess` as the CVAE. zCDP accounting (ρ = Δ²/2σ², ε = ρ + 2√(ρ ln 1/δ)), ρ split by `split`.
  - Variants `MGd` (distributed noise 1/K, ε with one honest client = ρ·K) and `MGl` (every client adds the full noise: local DP, no trust in the
    other clients).
  - Chosen on val with the grid bins {4, 8, 16, 32} × split {(0.3; 0.1; 0.6), (0.5; 0.1; 0.4), (0.15; 0.05; 0.8)} (`tune-marginal`), then 3 seeds.
  - **Trial run (val, seed 0, RF 100 trees, distributed):** ε 5: 0.379 (8 bins) / 0.388 (16 bins); ε 1: 0.314; ε 1000: 0.410; against the best CVAE of
    O1 on val: ε 5 0.272, ε 1 0.229. Each fit 2-5 s, ~15-18 thousand cells (≈ 3 transmission rounds).
  - **Novelty:** close to FLAIM (AIM in FL; Maddock, Cormode, Maple) and the marginal-based generators (PrivBayes, MST/AIM); what is specific here is
    the application to an MQTT IDS and the comparison with the CVAE under the same FL/DP/SecAgg.
  - Limitations: the encoding (mean, std, categories, dead cells) comes from the non-private preprocessing, as for every method; the SecAgg
    quantisation of the noisy count tables is handled as in O2.1

**Evidence:** `models/marginal.py`, `tune_marginal.py`, `models/b2.py` (`sample_fn`), `tune_dp_full.val_scores_xy`, `aggregate.py`, `scorecard.py`,
`tests/test_marginal.py` (9 tests)

[back to the row in the table](#row-o31)

#### O2.3

**Change of direction (2026-10-08):**

- the framework's main generator is **FedDP-Marginal** (`models/marginal.py`, configurations MGd/MGl/MGs), the CVAE becomes the baseline (evidence
  O1.9); the DP-FedSGD search and the SecAgg bit sweep for the CVAE are not run.
- **(a) Skellam:** integer noise Sk = Poisson(μ/2) − Poisson(μ/2), variance μ; every client adds variance μ/K, the sum is exactly Sk(μ) (a sum of
  independent Skellams is a Skellam), integers pass through SecAgg's modular addition without rounding.
- RDP accounting following Agarwal, Kairouz, Liu (NeurIPS 2021, Corollary 3.6): ε(α) ≤ αΔ₂²/(2μ) + min(((2α−1)Δ₂² + 6Δ₁)/(4μ²), 3Δ₁/(2μ)), integer α >
  1, Δ₁ = m, Δ₂ = √m for m tables;
- the 3 releases composed by adding the RDP, converted to (ε, δ) as Opacus's RDP accountant does. The μ of every release follows the same split ratio
  as the Gaussian, with a common factor found by binary search so that the total ε = the target (`skellam_mus`).
- The Gaussian branch (O3.1) is unchanged and reproduces **bit for bit** (checked against the `synthetic.npz` of MGd-eps5 seed 0).
- Fairness note: at the same ε, Skellam uses less noise than the Gaussian (ε 1: std 63.6 against 77.0 for the 1-way marginals) mainly because the RDP
  → (ε, δ) conversion is tighter than the zCDP conversion of the Gaussian branch, not because of Skellam itself.
- **(b) Real Flower SecAgg+** (`fl/mg_app.py`): every release is one Flower round; the client reports `num_examples = max_weight` (weight factor
  exactly 1, the server returns sum / K), `quantization_range = 2 × clipping_range` (quantisation step 1, integers are not rounded), `clipping_range`
  2²⁰ (checked), the masked vector sent as uint32 (O2.2).
- The secure sum **matches the true sum exactly** in all 9 runs × 3 releases (maximum difference 0).
- Bytes **measured for real**: 0.45-0.60 MB for all 3 rounds (0.15-0.20 MB per round); 19-22 s, mostly the Ray start-up.
- The MGs variant uses the (bins, split) set-up chosen for the Gaussian.
- **(c) ε by number of honest clients h = 1…5:** ε 1: 2.43 / 1.65 / 1.32 / 1.13 / 1.00; ε 5: 14.2 / 8.8 / 6.8 / 5.7 / 5.0; ε 10: 36.0 / 19.8 / 14.1 /
  11.5 / 10.0.
- Dropped clients: SecAgg+ tolerates down to the reconstruction threshold 3/5 (Phase 10); when d clients drop, the noise comes only from K − d
  clients, so ε is the value at h = K − d of the curve above (assuming the rest are honest), and the count tables lack the data of the dropped
  clients.
- **Test results (3 seeds, `scorecard.md`):** MGs ε 1 / 5 / 10: TSTR macro-F1 0.342 ± 0.008 / 0.408 ± 0.003 / 0.429 ± 0.008 (MGd Gaussian 0.349 /
  0.417 / 0.427; B3 without DP 0.420), binary F1 0.825 / 0.901 / 0.906, rare-class recall 0.189 / 0.293 / 0.331; against the M1 baseline at the same
  ε: +0.115 / +0.151 / +0.185 macro-F1 (all 'better' by the seed rule). Pareto front: B3, M2, MGd ×3, MGl-ε10, MGs ×3.
- Tests: `tests/test_marginal.py` (13 tests), the full `pytest` 439 passed

**Evidence:** `models/marginal.py`, `fl/mg_app.py`, `tune_marginal.py`, `aggregate.py`, `scorecard.py`, `tests/test_marginal.py`

[back to the row in the table](#row-o23)

#### O3.2

**(b) Improvements** (`models/marginal_bn.py`: a per-class Bayesian network, the tree being the degree-1 case; every option keeps the number of tables
per record of the 3 releases, so the accounting does not change).

Two changes against the request, approved: 'AIM-style' replaced by **degree 2, PrivBayes-style** (parents chosen by the MI of the released pair
tables, post-processing; real AIM needs Private-PGM); 'shifting budget to the rare classes' is **not valid** under record-level DP (rare-class records
would be protected less than the published ε), so it is replaced by **coarser bins for the rare classes** (class sizes read from release 1) and **a
re-split of the budget**.

Chosen by the **3-seed mean on val** (the lesson of O1.9), distributed Skellam; an option is kept only when it beats the tree by more than the seed
spread (`tune-marginal --bn`, `configs/best_marginal_bn.yaml`).

Val: ε 1 tree 0.358 ± 0.019, best degree 2 + 4 bins 0.369 (does not clear it) → keep the tree; ε 5 tree 0.395 ± 0.007, no option better → keep the
tree; ε 10 tree 0.384 ± 0.001 (unusually low; the rewritten equivalent gives 0.397), degree 2 + 128 fine bins 0.424 ± 0.005 → chosen.

A separate tree per class, separate bins per class (2 or 4 bins for the rare classes) and 32 fine bins are all **worse** than the tree. **Test (3
seeds):** MGb-ε10 (degree 2 + fine 128, Skellam, simulated sum) 0.433 ± 0.010, rare recall 0.323 against MGs-ε10 0.429 ± 0.008, 0.331: **no difference
within the seed spread**.

Conclusion: none of the improvements tried helps meaningfully; the Chow-Liu tree is enough for these data. The rare-class recall gap with B3
(0.29-0.33 against 0.367) remains.

**(c) TAugR** (O1.7; generated rows added only for the rare classes, ratio chosen on val seed 0): gain over B0 0.000-0.002 for B3, M2, MGs ε 1/5/10,
MGb ε 10: the generated data **do not help** when pooled real data exist; the value of the framework is TSTR (when the raw data cannot be pooled).

**(a) Fidelity and MIA:** C2ST AUC 0.999-1.000 for every generator (CVAE and MG alike): a discriminator still separates the generated data from the
real data (as in Phase 7).

MIA with access to the released tables (`mia_marginal.py`, the same design as `mia_model.py`: two halves, a reference model, AUC within each class, 3
seeds): **the positive control is detected** (no noise, 500 rows, 32 bins: calibrated AUC 0.837, rare classes 0.896, TPR 15.6 % at 1 % FPR; no noise,
half the data: 0.583), so the attack has the power to detect.

With DP: MGs ε 1 / 5 / 10 = 0.512 / 0.522 / 0.531 (rare classes 0.514 / 0.529 / 0.542; TPR at 1 % FPR 1.1-1.3 %), MGb ε 10 0.548 (rare classes
**0.559**, above the configuration's 0.55 threshold): the leakage grows with ε as expected, small at ε ≤ 5; at ε 10 the rare classes start to be
detectable, to be stated when recommending ε 10

**Evidence:** `models/marginal_bn.py`, `mia_marginal.py`, `tune_marginal.py`, `scorecard.py` (C2ST and MIA columns for MG),
`tests/test_marginal_bn.py` (7 tests), `results/mia_marginal.json`, `results/reports/scorecard.md`

[back to the row in the table](#row-o32)

#### O3.3

`marginal.refine` (no extra ε, uses only the released tables):

- (1) **fusion of the noisy estimates**:
  - the per-class marginal of every attribute has several independent estimates (the fine marginal summed over the coarse bins, its own table, the
    parent side of the child tables);
  - they are combined by the inverse variance of every cell (variance = number of cells summed × the noise variance of the release), clipped at 0;
  - then **IPF** of every (parent, child) table per class to the two fused marginals, starting from max(table, 0) + α;
  - the tree root takes the fused marginal;
- (2) smoothing α ∈ {0.1; 1; 10};
- (3) the tree root chosen by the total noisy MI (re-orienting the same undirected tree).
  - The MI matrix of the pair release is now stored in the model (`info['mi']`), old results unchanged.
  - Test: the fusion lowers the squared error of the marginals against a single fine marginal (5 seeds).
  - Chosen by the 3-seed mean on val (`tune-marginal --refine`, `configs/best_marginal_refine.yaml`): ε 1: fusion, α 1, root 0: 0.380 ± 0.012 against
    0.358 ± 0.019 → chosen; ε 5: no combination better → keep; ε 10: α 0.1: 0.396 against 0.384 → chosen (small margin).
  - **Test (3 seeds, through real Flower SecAgg+, configuration MGr):** MGr-ε1 **0.389 ± 0.010** (MGs-ε1 0.342 ± 0.008), binary F1 0.875 (0.825),
    rare-class recall **0.253** (0.189): a meaningful improvement at ε 1; MGr-ε10 0.433 ± 0.008 (MGs-ε10 0.429 ± 0.008): no difference. The MI-based
    root does not help.
  - Post-processing, so ε and the DP guarantee do not change; the MIA not run separately for MGr

**Evidence:** `models/marginal.py`, `fl/mg_app.py`, `tune_marginal.py`, `aggregate.py`, `scorecard.py`, `tests/test_marginal.py` (2 new tests)

[back to the row in the table](#row-o33)

#### O4.1

`recommend.py`: the input is the deployment requirement: whether the server can be trusted (not trusted: keep only configurations with SecAgg or local
DP), whether clients may collude (yes: distributed DP computes ε with one honest client), the maximum ε, MB per round, total MB, number of rounds,
priority (TSTR macro-F1, binary F1, rare-class recall), minimum rare-class recall.

It filters the valid rows of `results/scorecard.json`, builds the Pareto front **on the deployment axes** (3 utility measures with the seed rule, ε
under the trust assumption, SecAgg, MB per round, total MB; FL time and TAug not used), picks the best row by the priority, lists the rows tied within
the seed spread and the command to rerun.

6 sample IoT/MQTT scenarios (`SCENARIOS`: lab, cloud-aggregator, consortium, strict-privacy, low-bandwidth, rare-attacks) → `results/recommend.json`,
`results/reports/recommend.md`; a static page `results/reports/recommend.html` (Vietnamese, the same rules rewritten in JS, no server needed, checked
in a browser). Section 9.10 of the final report will use the same logic in O5

**Evidence:** `recommend.py`, command `recommend`, `tests/test_recommend.py` (5 tests)

[back to the row in the table](#row-o41)

#### O4.2

**(a) Federation (ε 5, `ppfeddata robustness`, `results/reports/robustness.md`):**

- FedDP-Marginal releases only sums over the clients, so with distributed noise the released tables do not depend on the split; every client's noise
  is seeded by (seed, release, client id), so α 0.1 and α 10 give **identical results** (TSTR 0.412, binary F1 0.903, rare recall 0.287; 1 seed, as
  planned).
- Number of clients: K 10 → 0.396, K 20 → 0.431 (1 seed; MGs-ε5 K 5 over 3 seeds 0.408 ± 0.003).
- What depends on K is the **trust assumption and the bandwidth**: ε with only one honest client 14.2 (K 5) → 25.4 (K 10) → 49.9 (K 20); total bytes
  of the whole federation 0.44 → 0.88 → 1.80 MB (bytes per client unchanged).
- Local DP MGl (3 seeds): K 5 / 10 / 20 = 0.374 / 0.381 / 0.355 ± 0.01-0.02 (lower at K 20 because the sum carries K times the variance).
- **(b) 11 classes** (DoS and DDoS separated, rare class = train quota ≤ 5,000 rows; `rare_labels` now reads `quota_11class`): B0 (real data) RF
  0.326, MLP 0.222; MGs ε 1/5/10 = 0.215 / 0.273 / 0.296; MGr ε 1 / 10 = 0.229 / 0.312 (3 seeds). Binary F1 of MGr-ε10 0.936 > B0 0.828. The 6-class
  mode stays the main one (C5: DoS/DDoS near chance).
- **(c) `recommend`:** added `--honest-clients h` (ε from the measured curve ε(h); without a curve, the one-honest-client ε is used, conservatively)
  and `--max-mia` (the calibrated AUC must be below the threshold; configurations never attacked are dropped); new scenario `honest-majority` (5
  operators, at most 2 colluding, ε ≤ 10, MIA < 0.55) picks MGs-ε5 (the ε valid with 3 honest clients is 6.83).
- The ε(h) curve goes into the run ledger and the scorecard (`dp_eps_honest_h`).
- The HTML page has fields for the number of honest clients and the maximum MIA. MIA for MGr (post-processing): ε 1 0.514, ε 10 0.531 (like MGs).
- **(d) Section 9.10b** of the final report is generated from `recommend.json` and `robustness.json` (scenario → configuration table, the measured
  IoT/MQTT particulars); rewriting the rest of the report is O5

**Evidence:** `robustness.py`, `tune_marginal.py` (`tag`), `tune_dp_full.rare_labels`, `recommend.py`, `scorecard.py`, `aggregate.py`,
`mia_marginal.py`, `interpret_report.py` (`_guide_o4`), `tests/test_recommend.py`, `tests/test_marginal.py`

[back to the row in the table](#row-o42)

#### O5.1

**Spec v1.5:**

- the premise changes (FedDP-Marginal is the main generator, the CVAE the baseline), the O2-O5 rules (distributed Skellam DP through real SecAgg+, ε
  by number of honest clients, selection on val with 3 seeds, post-processing costs no ε, no lower noise for the rare classes only, robustness,
  `recommend`), change history.
- **Final report:** `aggregate.entries` adds `MG-eps1/5/10` (the framework's main configuration: MGr-ε1, MGs-ε5, MGs-ε10; the DP + SecAgg colour) and
  `MGl-eps*` (local DP) to the tables, figures, R4, R6; R6 picks **MG-eps5** (also by TSTR); a floating-point tolerance for the condition ε ≤ 5
  (MGl-ε5 = 5.000000000000005); the time column of MG reads '3 rounds, … s total'.
- Section **9.9b** (why the move to FedDP-Marginal; a table of the best CVAE against the framework's main configuration by ε; novelty against FLAIM /
  DistAIM (KDD 2024), CaPS (ICML 2024), HeteroFedSyn (preprint 2026); what was not tried) and a bullet in 9.0, generated from `scorecard.json`.
- **New limitations** (`limitations.py`): distributed DP assumes honest clients, only pairwise dependencies, the generated data are still
  distinguishable (C2ST ≈ 1), rare classes and augmentation, the accounting choice (RDP conversion against zCDP), the parts dropped or not run; 'What
  was not compared' updated.
- **README** (EN + vi): the introduction rewritten after spec v1.5; the generated blocks updated.
- **Streamlit demo:** generators `MG-eps1/5/10` (page 4 samples from the `mg_model.pkl` of the Flower runs, MGr applies the post-processing), page 3
  has a filter by deployment requirement that calls `recommend`, page 5 shows section 9.9b.
- **D10:** `accept` gives PASS when `clean_install.md` records that Phases 1-5 were rerun from the raw data on a clean copy and gave processed data
  identical to the main version; otherwise still PARTIAL (result in O5.2)

**Evidence:** `PP-FedData_Implementation_Spec.md`, `aggregate.py`, `interpret.py`, `interpret_report.py`, `limitations.py`, `README.md`,
`README.vi.md`, `demo_lib.py`, `demo/app.py`, `acceptance.py`, `tests/test_demo.py`, `tests/test_accept.py`

[back to the row in the table](#row-o51)

#### O5.2

A copy from `git ls-files -co --exclude-standard` at 1a0c6c8 (214 files, 3.8 MB, no `data/`, `artifacts/`, `configs/local.yaml`), a new venv,
installed from `requirements-lock.txt` (523 s), raw data through `PPFEDDATA_RAW_ROOT`; `inventory` 126 s, `harmonize` 2,547 s (full scan, no cache),
`sample` 414 s, `preprocess` 14 s, `check` 175 s, every command exit 0.

**The processed data are identical to the main version** (train 88,500 × 60, val 12,000 × 60, test 30,000 × 60, every array equal;
`feature_schema.json`, `feature_decisions.yaml` equal); the split manifest has the same content, differing only in provenance fields
(`git_commit`/`git_dirty` because the copy is not a git repository, `config_hash` because the raw-data path comes from the environment variable, peak
RAM).

Recorded by hand in `results/reports/clean_install.md`; D10 now PASSES. Phases 6-14 were not rerun on the copy

[back to the row in the table](#row-o52)

## Phase 15 - Next round: group-level DP and the honest-client threshold (P1), IDS side and local augmentation (P2)

The user chose items 1, 2, 5, 6 of the improvement list (2026-10-08): both the stream and the capture as units of protection, t ∈ {3, 2}, the generators for P2 are the main configuration and the baselines. Gate P1 = items 1 + 2, Gate P2 = items 5 + 6.

| # | Spec says | Actual / change | Evidence | Status |
|---|---|---|---|---|
| P1.1 | The ε of FedDP-Marginal is at the record (one packet) level | <a id="row-p11"></a>**Group-level DP (item 1).** [full text below](#p11) | below | RECORDED |
| P1.2 | Distributed DP: every client adds 1/K of the variance, the target ε holds only when all K clients are honest (O2) | <a id="row-p12"></a>**Honest-client threshold t (item 2).** [full text below](#p12) | below | RECORDED |
| P1.3 | The scorecard and `recommend` (O0, O4) have only record-level ε | <a id="row-p13"></a>`scorecard`: the MG regex accepts the suffixes `-strm{m}`, `-cap{m}`, `-t{t}`; every row has `unit` (packet / stream / capture, None without DP) and `honest_t`. [full text below](#p13) | below | RECORDED |
| P2.1 | TSTR: the IDS learns on `tune.syn_per_class` = 5,000 generated rows per class and takes the arg-max probability (Phase 6) | <a id="row-p21"></a>**IDS-side options (item 5)**, the generator unchanged: (a) use all 20,000 stored generated rows per class; (b) multiply the class probabilities by a weight vector chosen on **val** (coordinate search over {0.25; 0.5; 1; 2; 4}, 2 passes, maximising the 3-seed mean val macro-F1), then take the arg-max. [full text below](#p21) | below | RECORDED |
| P2.2 | TAug (Phase 6): real data + data generated from those same rows, at the server | <a id="row-p22"></a>**Local augmentation at every client (item 6).** [full text below](#p22) | below | RECORDED |
| P2.3 | Final report and README (approved by the user 2026-10-08) | <a id="row-p23"></a>Report: new section **9.11** (unit of protection, threshold t, IDS-side options, local augmentation; 4 tables) and a bullet 'Follow-up round (9.11)' in 9.0, generated from `results/privacy_units.json` and `results/ids_followup.json` (`interpret_report._followup`, `_followup_bullet`); the 9.0 bullet goes into the results block of both READMEs. [full text below](#p23) | below | RECORDED |
| P2.4 | Threshold t (P1.2): should t = 3 be the framework's default? | <a id="row-p24"></a>**The user chose option B (2026-10-08):** the default stays t = K (that t = 3 costs no utility was measured only at K = 5; a fixed t gets more expensive as K grows); t is an option that `recommend` chooses by requirement. [full text below](#p24) | below | RECORDED |
| P2.5 | The generated reports render correctly (Phases 11, 13) | <a id="row-p25"></a>A syntax and rendering check (requested by the user 2026-10-08) on 19 `.md` reports, `recommend.html`, both READMEs, the spec and this log … [full text below](#p25) | below | RECORDED |
| P2.6 | Phase 13: the README is enough for others to rerun (D10) | <a id="row-p26"></a>**Orientation documents for newcomers (approved by the user 2026-10-09).** [full text below](#p26) | below | RECORDED |
| P2.7 | The spec and the log sit in the root folder (spec section 2) | Approved by the user (2026-10-09): `PP-FedData_Implementation_Spec.md` and `SPEC_DEVIATIONS.md` moved into `docs/` with `git mv` (history kept). No code or test reads the two files by path; the references by name ("SPEC_DEVIATIONS 3.5") stay valid. Fixed: the links and folder trees of both READMEs, the links in `docs/ARCHITECTURE*`, the repository-layout line in spec section 2 | `docs/`, `README.md`, `README.vi.md`, `tests/test_docs.py` | RECORDED |

#### P1.1

**Group-level DP (item 1).** Units of protection: `stream` = (capture group, TCP stream), 76,463 units in train; `capture` = capture group, 147 units,
62-1,277 rows. Two conditions for the bound to hold:

- (a) every unit is held by ONE client: a new partition `group_dp.unit_partition` (Dirichlet(α) over the majority class of the unit, then the whole
  unit assigned to a client, redrawn until every client has ≥ 200 rows), replacing the row partition, which cuts streams / captures across several
  clients;
- (b) every client keeps at most m rows per unit (`cap`, random with a seed).
  - Sensitivity of a release of T tables: Δ1 = m·T, Δ2 = m·√T (`sigma_for`, `skellam_rdp`, `skellam_mus`, `noise_scales`, `eps_at` take a `rows` = m
    parameter; Gaussian: σ times m; Skellam: μ times about m²).
  - The Gaussian path with `rows` = 1 gives results identical to before (checked).
  - **m chosen on val** for every unit and ε in {1, 2, 4} (stream) and {25, 50, 100} (capture), 3-seed mean, Skellam simulated in-process; the bins /
    split set-up kept as in `best_marginal.yaml`, post-processing (MGr) only at ε 1 as in the main configuration.
  - Chosen: stream m = 1 at ε 1 and ε 10, m = 2 at ε 5 (0.362 against 0.360 for m = 1, within the seed spread; the rule takes the largest mean);
    capture m = 25 at all three ε.
  - **Final run** through real Flower SecAgg+, 3 seeds (`privacy_units.final`, `mg_app.run(rows=m, unit=..., parts_path=...)`), named
    `MG{r,s}-strm{m}-eps{ε}`, `MG{r,s}-cap{m}-eps{ε}`.
  - Test TSTR results: the stream level loses 0.02-0.04 macro-F1 against the packet level (ε 1: 0.353 against 0.389; ε 5: 0.371 against 0.408; ε 10:
    0.409 against 0.429); the capture level collapses (0.15-0.20) because it keeps only 3,675 rows or must add very large noise

**Evidence:** `src/ppfeddata/group_dp.py`, `privacy_units.py`, `models/marginal.py`, `fl/mg_app.py`, `configs/best_group_dp.yaml`,
`results/reports/privacy_units.md`, `tests/test_group_dp.py`

[back to the row in the table](#row-p11)

#### P1.2

**Honest-client threshold t (item 2).**

- Every client adds 1/t of the calibrated variance (`fit(..., honest_t=t)`, `noise_share` = 1/t in `mg_app`), so the target ε holds while at least t
  clients are honest; when all 5 are honest the actual ε is smaller (`privacy_info` also returns `eps_all_honest`, `eps_one_honest`;
  `eps_honest_curve` by number of honest clients). t ∈ {3, 2}, ε 1, 5, 10, 3 seeds, real Flower SecAgg+, named `MG{r,s}-t{t}-eps{ε}`.
- Results: t = 3 loses no utility (ε 5: 0.408 against 0.408; ε 10: 0.428 against 0.429; ε 1: 0.392 against 0.389), the ε with all 5 honest falls to
  0.76 / 3.72 / 7.10; t = 2 loses 0.01-0.05 (ε 1: 0.341).
- The default parameter (t = K) keeps the run spec unchanged, so the old runs still match on resume

**Evidence:** `models/marginal.py`, `fl/mg_app.py`, `privacy_units.py`, `tests/test_group_dp.py`

[back to the row in the table](#row-p12)

#### P1.3

`scorecard`: the MG regex accepts the suffixes `-strm{m}`, `-cap{m}`, `-t{t}`; every row has `unit` (packet / stream / capture, None without DP) and
`honest_t`.

`recommend`: `Requirement.unit` (drops configurations whose unit is lower than required), two new scenarios `session-privacy` (stream, ε ≤ 5) and
`capture-privacy` (capture, ε ≤ 10); the reproduction command of the `-strm`, `-cap`, `-t` configurations is `privacy-units --stage final`.

`limitations`: the two items 'Packet-level data, record-level epsilon' and 'Distributed DP assumes honest clients' get a sentence generated from
`results/privacy_units.json` (the price of the stream and capture levels, of t = 3 and t = 2).

`aggregate`: adds `dp_eps_all_honest`, `dp_unit_rows`, `dp_honest_t`, `rows_kept`, `dp_eps_honest_1..20` to `summary.csv`.

Note: the record-level partition files for K = 20 (O4) use names with the suffix `_k20`, and `make_partition` checks `num_clients` and the row count
before using a stored file, redrawing if they do not match (deterministic in the seed), so the results are not affected

**Evidence:** `scorecard.py`, `recommend.py`, `aggregate.py`, `limitations.py`, `cli.py` (`privacy-units`), `results/reports/recommend.md`,
`tests/test_group_dp.py`

[back to the row in the table](#row-p13)

#### P2.1

**IDS-side options (item 5)**, the generator unchanged:

- (a) use all 20,000 stored generated rows per class;
- (b) multiply the class probabilities by a weight vector chosen on **val** (coordinate search over {0.25; 0.5; 1; 2; 4}, 2 passes, maximising the
  3-seed mean val macro-F1), then take the arg-max.
  - Val and test are class-balanced like the generated data, so this is not a correction of the class ratio: an IDS trained on generated data assigns
    too many real rows to NORMAL / BCF; the chosen weights lower NORMAL (0.25-0.5) in 12/14 pairs (weights with 5,000 rows per class) and lower BCF
    for MG-ε1, MG-ε5, MGl-ε5.
  - 7 generators (B3, M2, M1o-ε5, MG-ε1/5/10, MGl-ε5) × RF, MLP × 3 seeds, real test set.
  - Results: the weights raise macro-F1 in 13/14 pairs (in the remaining pair the chosen weights are all 1); for MG the gain is 0.02-0.065 (MG-ε5: RF
    0.414 → 0.432, MLP 0.404 → 0.444; MG-ε1 MLP 0.363 → 0.428; MG-ε10 MLP all 20,000 rows + weights 0.470), for B3 / M2 0.01-0.02 (M2 within the seed
    spread), M1o-ε5 stays at 0.25-0.28. More rows alone: small, uneven changes (-0.013 to +0.037).
  - The rare-class recall of MG rises (MG-ε5 RF 0.304 → 0.380), that of B3 / M2 falls slightly (the weights optimise macro-F1).
  - Note: this improves the IDS, not the generator, so `runs.csv`, the scorecard and `recommend` do not change; the weights use non-private val like
    every other choice of the study and must be chosen again when the class ratio of the traffic differs

**Evidence:** `src/ppfeddata/ids_followup.py` (`item5`, `choose_weights`), `cli.py` (`ids-followup`), `results/ids_followup.json`,
`results/reports/ids_followup.md`, `tests/test_ids_followup.py`

[back to the row in the table](#row-p21)

#### P2.2

**Local augmentation at every client (item 6).**

- Every client (the non-IID α = 0.5 partition of the seed) trains an RF IDS on its own real rows (`local`), then on its real rows + rows from the
  federated generator for every class it holds with fewer than 5,000 rows (topped up to 5,000; a fixed rule, not chosen on val); reference: an IDS
  trained only on 5,000 generated rows per class (one model per seed, shared by every client).
- 15 client models (5 × 3 seeds), real test set. macro-F1 results: local 0.387 ± 0.053; + MG-ε5 0.422 (+0.036 ± 0.043, **15/15 clients better**), +
  MG-ε10 +0.039 (14/15), + MGl-ε5 +0.036 (13/15), + MG-ε1 +0.033 (10/15); generators without DP: + B3 +0.036 (14/15), + M2 +0.037 (15/15); + M1o-ε5
  (CVAE with DP) +0.016 (12/15). The rare-class recall rises little (0.291 → 0.305 with MG-ε5).
- MG-ε5 generated data alone: 0.414, better than local at 10/15 clients, higher binary F1 (0.901 against 0.854).
- This is a use of generated data that can add information (a client receives classes it rarely sees), unlike the TAug of the main study (gain ≈ 0)

**Evidence:** `src/ppfeddata/ids_followup.py` (`item6`), `results/ids_followup.json`, `results/reports/ids_followup.md`,
`tests/test_ids_followup.py`

[back to the row in the table](#row-p22)

#### P2.3

Report: new section **9.11** (unit of protection, threshold t, IDS-side options, local augmentation; 4 tables) and a bullet 'Follow-up round (9.11)'
in 9.0, generated from `results/privacy_units.json` and `results/ids_followup.json` (`interpret_report._followup`, `_followup_bullet`); the 9.0 bullet
goes into the results block of both READMEs.

The 'best option' column of item 5 is read on test, for reference only, not used for choosing. README (EN + vi): the introduction gets a sentence on
the follow-up round, the 'Results' section points to 9.11

**Evidence:** `interpret_report.py`, `README.md`, `README.vi.md`, `results/reports/final_report.md`, `tests/test_ids_followup.py`

[back to the row in the table](#row-p23)

#### P2.4

**The user chose option B (2026-10-08):** the default stays t = K (that t = 3 costs no utility was measured only at K = 5; a fixed t gets more
expensive as K grows); t is an option that `recommend` chooses by requirement.

- (a) **MIA for every t:**
  - `mia_marginal.threshold_settings` adds the t = 3 and t = 2 configurations (same bins / split / post-processing as `privacy_units.final`, the
    released model with every client honest carrying K/t times the variance);
  - `mia-marginal` rerun: the 6 old configurations and 2 controls give exactly the same numbers as before (deterministic);
  - calibrated AUC t = 3: 0.511 / 0.520 / 0.525, t = 2: 0.506 / 0.511 / 0.532 at ε 1 / 5 / 10 (against 0.514 / 0.522 / 0.531 for t = 5).
- (b) **New scenario `gateway-dropout`** (like cloud-aggregator, but up to 2 of 5 gateways may drop out of a round or leak their noise share: ε ≤ 5
  when 3 clients add their share) → **MGs-t2-eps5** (TSTR 0.396, ε 3.94 with 3 clients); MGs-t3-eps5 (0.408 ± 0.025, ε 5.00) is dominated because its
  utility ties within the seed spread and its ε is higher.
- (c) The `honest-majority` scenario (ε ≤ 10 with 3 clients, MIA < 0.55) now picks **MGs-t3-eps10** (0.428, ε 10.0) instead of MGs-eps5 (ε 6.83 with 3
  clients), because the t configurations now have an MIA.
- (d) Section 9.11 adds a paragraph on the default and on the choice of `recommend` (reads `results/recommend.json`). Spec: added the block 'Addition
  to v1.5 — the next round P1-P2' (rules, no results) and a history line

**Evidence:** `mia_marginal.py`, `recommend.py`, `interpret_report.py`, `PP-FedData_Implementation_Spec.md`, `results/mia_marginal.json`,
`results/recommend.json`, `results/reports/recommend.md`, `tests/test_group_dp.py`

[back to the row in the table](#row-p24)

#### P2.5

A syntax and rendering check (requested by the user 2026-10-08) on 19 `.md` reports, `recommend.html`, both READMEs, the spec and this log: cells per
table row, blank lines inside tables, code fences, backticks, `**`, `<...>` tags outside code, single `~` / `$` / `*`, mojibake, control characters,
unformatted placeholders, nan / None in the text, links to missing files; `recommend.html` opened in a browser (no console error, choosing a scenario
gives the right recommendation).

**Four real bugs, fixed:**

- (1) the column `\|diff\| > seed std` had an unescaped `\|`, so GitHub counted 8 cells against 6 in the separator row and showed the pairwise
  comparison table as raw text in `g3_baseline.md`, `b2_cvae.md`, `b3_fl.md`, `m1_dp.md`, `m1_dp_tuned.md`: `eval.baselines._table` (the table
  function shared by every report) now escapes `\|` in headers and cells;
- the five reports were fixed by hand in exactly that header line (regenerating them needs the training rerun);
- (2) a blank line in the middle of the Phase 3 table of this log made the rows from 3.8 on render as raw text: removed;
- (3) the source of the limitation 'Block splits inside one capture' wrote `split_manifest_<mode>.json` outside code, and GitHub hid `<mode>` as an
  HTML tag: it now writes the real name (`split_manifest_6class.json`); the FAIL message of D6b puts the file name in backticks;
- (4) (the user reported that images did not show) the images of `b3_fl.md`, `m1_dp.md`, `m1_dp_tuned.md`, `m2_m3_secagg.md` had Windows-style paths
  `..\figures\x.png` (from `Path` on Windows), which GitHub cannot read: `fl/b3.py`, `fl/m1.py`, `fl/m2.py` now write `.as_posix()`, 5 links in 4
  reports fixed by hand; a new test checks that every link of `results/reports/*.md` uses `/` and points to an existing file.
  - Spec: added an opening paragraph explaining the relation between the spec (rules) and SPEC_DEVIATIONS (evidence)

**Evidence:** `eval/baselines.py`, `limitations.py`, `acceptance.py`, `fl/b3.py`, `fl/m1.py`, `fl/m2.py`, the reports above, `README.md`,
`README.vi.md`, `results/reports/final_report.md`, `PP-FedData_Implementation_Spec.md`, `tests/test_eval.py`, `tests/test_demo.py`

[back to the row in the table](#row-p25)

#### P2.6

**Orientation documents for newcomers (approved by the user 2026-10-09).** README (EN + vi):

- the introduction rewritten as 'At a glance' (problem, approach, baselines, main results, threat model, deliverables, novelty),
- 'How it works' (a Mermaid diagram of 3 stages and 5 steps),
- 'Glossary' (B0-B3, M1-M3, MG*, the suffixes -eps / -strm / -cap / -t, TSTR / TAug, metrics, K / α / h / t, Phase / O / P / G),
- 'Where to read what'; the 'Repository layout' section rewritten after the current code (many modules were missing); the Demo section also covers
  FedDP-Marginal. New files: `docs/ARCHITECTURE.md`,
- `docs/ARCHITECTURE.vi.md` (the system and the threat model, the two generation routes, one FedDP-Marginal run, the step-by-step pipeline with code /
  inputs / outputs, data, evaluation, from a run to a conclusion, configuration, code map, design rules, how to extend; 4 Mermaid diagrams, all 10
  diagrams checked to render with Mermaid 10.9.1); English READMEs for `src/ppfeddata/`,
- `configs/`,
- `results/`,
- `tests/`,
- `demo/` (role, every file, the command that produces it). New test `tests/test_docs.py`: the links and paths in these documents exist,
- the package README lists every module,
- the READMEs of `results/` / `configs/` / `tests/` list every committed file,
- the commands named as sources are real CLI commands. GitHub: repository description and 9 topics

**Evidence:** `README.md`, `README.vi.md`, `docs/`, `src/ppfeddata/README.md`, `configs/README.md`, `results/README.md`, `tests/README.md`,
`demo/README.md`, `tests/test_docs.py`

[back to the row in the table](#row-p26)

## Phase 16 - Round Q1: FedDP-Marginal without DP, plain and through SecAgg+

Approved by the user (2026-10-12): run the two empty cells of the FedDP-Marginal protection matrix (no DP + SecAgg+, no DP + no SecAgg), like B3 and M2 for the CVAE; FL + MG + DP already exists (MGl), WGAN-GP not run. Gate Q1 = code, run, measure; Gate Q2 = integration.

| # | Spec says | Actual / change | Evidence | Status |
|---|---|---|---|---|
| Q1.1 | FedDP-Marginal has DP configurations only (v1.5) | <a id="row-q11"></a>**No-DP mode and plain Flower rounds.** [full text below](#q11) | below | RECORDED |
| Q1.2 | Selection on val with 3 seeds (v1.5) | <a id="row-q12"></a>Coarse bins without DP, grid {4, 8, 16, 32, 64} (64 = no bin merging), 3-seed mean val macro-F1: 0.406 / 0.394 / **0.408** / 0.398 / 0.402 (std 0.003-0.021) → **16**; every level lies within the others' seed std. [full text below](#q12) | `configs/best_marginal_nodp.yaml`, `results/reports/mg_nodp.md` | RECORDED |
| Q1.3 | R4 (price and benefit of DP) measurable only for the CVAE, against B3 | <a id="row-q13"></a>**The DP price of FedDP-Marginal against itself** (R1 rule: paired bootstrap + seed std, RF / MLP): ε 1 −0.055 / −0.063, ε 5 −0.036 / −0.043, ε 10 −0.031 / −0.016 → worse in 5/6 comparisons (ε 10 MLP: no effect); rare-class recall −0.004 to −0.115. [full text below](#q13) | `results/mg_nodp.json`, `results/mia_marginal.json` | RECORDED |
| Q1.4 | Report, scorecard, `recommend` (Phase 12, O0, O4) | <a id="row-q14"></a>**Not entered in the R1-R6 matrix:** two release passes over the same data would be counted twice, and R1-R6 keep the spec's matrix (numbers such as "RF 1/13 generators" do not change). [full text below](#q14) | below | RECORDED |

#### Q1.1

**No-DP mode and plain Flower rounds.**

- `eps=None`: exact count tables, ε undefined (`noise_scales` returns 0, `privacy_info` returns ε None, `eps_honest_curve` empty, `refine` refuses
  because there is no noise to reconcile).
- `mg_app.run(..., secure=False)`: the same three rounds without SecAgg+ (Flower's `default_fit_workflow`, `client_app_plain` without
  `secaggplus_mod`; the client sends an int32 integer vector, the server sums it itself); bytes measured with the same `TapGrid`, which now names
  plain rounds by message type.
- `mia_marginal.run_all(merge=True, controls=False)`: adds configurations to `results/mia_marginal.json` while keeping the old configurations and
  controls unchanged (checked: identical). New command `mg-nodp` (`--stage search / final / mia / report`)

**Evidence:** `models/marginal.py`, `fl/mg_app.py`, `fl/secagg.py`, `mia_marginal.py`, `mg_nodp.py`, `tests/test_mg_nodp.py` (7 tests)

[back to the row in the table](#row-q11)

#### Q1.2

Coarse bins without DP, grid {4, 8, 16, 32, 64} (64 = no bin merging), 3-seed mean val macro-F1: 0.406 / 0.394 / **0.408** / 0.398 / 0.402 (std
0.003-0.021) → **16**; every level lies within the others' seed std. No budget split used.

Final run with 3 seeds through real Flower: `MGs-nodp` and `MGp-nodp` TSTR macro-F1 **0.444 ± 0.017** (binary F1 0.908, rare-class recall 0.335); max
\|sum − exact sum\| = 0 in every round; **tables and generated data bit-identical in 3/3 seeds**; bytes 0.174 against 0.129 MB per round (**1.34×**),
time 23.1 against 21.1 s for the three rounds (**1.10×**)

[back to the row in the table](#row-q12)

#### Q1.3

**The DP price of FedDP-Marginal against itself** (R1 rule: paired bootstrap + seed std, RF / MLP): ε 1 −0.055 / −0.063, ε 5 −0.036 / −0.043, ε 10
−0.031 / −0.016 → worse in 5/6 comparisons (ε 10 MLP: no effect); rare-class recall −0.004 to −0.115.

**MIA on the released tables:** without DP 0.560 (rare classes 0.582, TPR 1.6 % at 1 % FPR), above the 0.55 threshold; DP 0.514 / 0.522 / 0.531 (ε 1 /
5 / 10); the noiseless control on half the data 0.583. Unlike the CVAE (MIA at chance even at ε = ∞), here the attack separates the version without DP
from the versions with DP. **Against B3** (CVAE without DP, TSTR): RF +0.048, MLP +0.024 (better)

[back to the row in the table](#row-q13)

#### Q1.4

**Not entered in the R1-R6 matrix:**

- two release passes over the same data would be counted twice, and R1-R6 keep the spec's matrix (numbers such as "RF 1/13 generators" do not change).
- Under the R6 rule, `MGs-nodp` passes the filters (MIA on generated data 0.498, no ε, 3 rounds) but its TAug-RF of 0.4447 is below MG-eps5's 0.4482
  (R1 rule) → R6 does not change.
- `aggregate.parse_config` accepts the family `q1 marginal no DP`; `scorecard` accepts `MG{s,p}-nodp` (54 rows; `MGp-nodp` on the Pareto front);
- `recommend`: `lab` → `MGp-nodp` (0.444; tied with MGr-eps10, MGs-eps10), new scenario `hidden-tables` (the server is not trusted, no ε needed) →
  **MGr-eps10** (0.433, ε 10): `MGs-nodp` is dominated because under the scorecard's seed-std tie rule (coarser than the R1 rule) it is not better,
  while MGr-eps10 adds an ε and sends fewer bytes (0.158 against 0.174 MB per round).
- Report: section 9.12, a bullet in 9.0, an ε = ∞ row in the 9.9b table; README (glossary, command table, "Main results"), `docs/ARCHITECTURE*`, the
  folder READMEs.
- Demo unchanged (the sampling page assumes every MG configuration has an ε)

**Evidence:** `interpret_report.py`, `scorecard.py`, `recommend.py`, `aggregate.py`

[back to the row in the table](#row-q14)

## Phase 17 - Raw-data provenance: the Normal CSV extracted from the PCAP

The user asked (2026-10-13) for proof that the Normal CSV the team extracted from the PCAP is sound, because the Kaggle release has CSV only for the
attack captures.

Approved by the user: record the verification and the argument in the repository; **re-extract Normal with the authors' settings and rerun everything
(option A) later**.

New command `check-extraction` (`data/extraction_check.py`), the extraction script kept unchanged in `tools/extract_normal_pcap.py` (SHA-256
`4a436c1b…`); every number below is in `results/data_provenance.json` and `results/reports/data_provenance.md` (only counts, shares, scores, hashes).

| # | Spec says | Actual / change | Evidence | Status |
|---|---|---|---|---|
| 17.1 | Phase 1: Normal is read from `normal_csv_dir` (the spec assumes the CSV exists) | <a id="row-171"></a>**Source and completeness.** [full text below](#171) | sections 0, 2, 3 of `data_provenance.md` | RECORDED |
| 17.2 | (not in the spec) | <a id="row-172"></a>**The procedure against the authors' CSV.** [full text below](#172) | section 1 | RECORDED |
| 17.3 | (not in the spec) | <a id="row-173"></a>**Reproducing the authors' export settings.** [full text below](#173) | section 4 | RECORDED |
| 17.4 | (not in the spec) | <a id="row-174"></a>**Effect on the results.** [full text below](#174) | section 5; `limitations.py`; `tests/test_extraction_check.py` | RECORDED (re-extraction: done in Phase 18) |

#### 17.1

**Source and completeness.**

- The release `alaaalatram/dosddos-mqtt-iot` (411 files, 41.46 GB) has CSV for 48 attack captures (plus an empty `BF1_DoS_AD_11.csv`) and only PCAP
  for 49 Normal captures (NormalData1-50, no 40).
- The Normal CSV was extracted by the team with `tools/extract_normal_pcap.py` (TShark 4.4.7, one pass, no display filter, the 33 columns of the
  attack CSV plus `Label`, `Capture_ID`).
- Checks: 411/411 files on the machine match the path and size of the release (49 attack CSV, 313 attack PCAP, 49 Normal PCAP); 49/49 Normal captures
  have row count = packet count (`capinfos`), total 45,580,102, frame numbers 1..N each exactly once, Normal label, Capture_ID matching the file;
  re-extracting NormalData1, 31, 50 gives 20, 5, 3 byte-identical parts (SHA-256).
- The total 45,580,102 + 14,044,724 attack rows = 59,624,826, exactly the `expected_counts` of Phase 1

[back to the row in the table](#row-171)

#### 17.2

**The procedure against the authors' CSV.**

- The script's own `extract_pcap` function run on the 48 attack PCAP, compared row by row by frame number, after the parsers of `preprocess.py`
  (14,044,724 common rows): 23/25 model columns match ≥ 99.98 %; two columns differ: `time_delta_from_previous_displayed_frame` 55.0 %, `irtt` 94.1 %.
- The authors' CSV has only about 60 % of the packets: it keeps 13,862,034/13,863,436 packets sent by clients, 182,690/9,160,608 packets sent by the
  broker `192.168.80.49` (all in SYN_DDoS-AD_1), 0/26,213 non-IP packets; in the authors' CSV, "time delta" equals the gap to the previous **kept**
  packet on 100 % of the rows of every capture, i.e. the CSV was exported through a display filter.
- The Normal CSV keeps every packet: 44.8 % of the rows are packets sent by the broker, 0.5 % non-IP

[back to the row in the table](#row-172)

#### 17.3

**Reproducing the authors' export settings.**

- The same script, adding `-2` (two-pass analysis, as in the Wireshark GUI) and `-Y <filter>`: `ip.dst==192.168.80.49` gives exactly the frame set in
  47/47 captures, `ip` in SYN_DDoS-AD_1 (the authors kept both directions in this capture) → 48/48.
- Then `time_delta` matches 100 %, `irtt` 99.993 % (one pass leaves iRTT empty on SYN packets; two passes fill it once the handshake completes later);
  every model column ≥ 99.98 %; only 5,860/14,044,724 rows (0.042 %) still differ in at least one model column, 53.9 % of them TCP retransmissions (on
  Sub_DoS_AD_11: the authors' Wireshark decodes the retransmitted payload as MQTT, TShark 4.4.7 writes TCP).
- Unused columns still differ: `frame_length_on_wire_1` 0 % and `clean_session_flag_1` 85.6 % (a field listed twice in the TShark command is filled
  only at its second occurrence; the other copy of each pair matches 100 %), `stream_index` 22 % (the same stream grouping, the numbering shifted by
  SYNs reusing ports, observed on Sub_DoS_AD_11), `info` 19 % (different wording, for example the port arrow).
- **Conclusion:** every difference that matters (the row set, `time_delta`, `irtt`) comes from the two export settings of the authors; the rest comes
  from different Wireshark versions (0.04 % of the rows) or lies in unused columns

[back to the row in the table](#row-173)

#### 17.4

**Effect on the results.**

- In the sampled data: packets sent by the broker make up 44.2 % of the NORMAL train rows (44.7 % of test), 18.1 % of SYN (from SYN_DDoS-AD_1), 0 % of
  the other classes.
- SYN packets with an empty iRTT: NORMAL 100 %, the attack classes 53.5-84.8 %.
- `time_delta` of the Normal rows sent by clients: the median under the authors' method is only 1.01-1.04 times longer (3 captures).
- Rescoring the stored predictions of 795 runs (281 configurations, 6 classes) on the 26,929/30,000 test rows sent by clients: macro-F1 changes by
  −0.019 on average (−0.029 to −0.009); Spearman between the two scorings 0.993; 678/39,340 configuration pairs swap order, all of them less than
  0.014 apart.
- Packets sent by the broker are recognised as NORMAL almost perfectly (recall 0.88-1.00 for the main configurations, against 0.63-0.96 for packets
  sent by clients).
- The RF retrained without the broker rows: the score on the client rows barely changes (0.427 / 0.428 / 0.426 against 0.427 / 0.428 / 0.425).
- **The user's decision (2026-10-13):** keep the existing data; add the limitation "Normal and attack rows exported differently" (generated from
  `results/data_provenance.json`, in section 10 of the report and the README); add a "Data provenance" section to both READMEs, `docs/ARCHITECTURE*`,
  the addition block of spec v1.5.
- Re-extracting Normal with `-2 -Y "ip.dst==192.168.80.49"` and rerunning everything (estimated 25-40 machine-hours) later

[back to the row in the table](#row-174)

## Phase 18 - Round R: re-extract Normal with the authors' settings and rerun the whole study

Approved by the user (2026-10-15): option A, **the full version** (the CVAE searches rerun too), with: SYN_DDoS-AD_1 kept as in the Kaggle release
(the authors kept both directions in this capture), ε 0.5 / 2 / 20 added for FedDP-Marginal, the O3.1 grid with 3 seeds, the extensions A2, A3 for the
CVAE and federated SMOTE; AIM not run (Private-PGM still not installed). Every stage R0-R6 stops at a gate.

The results of the first study are kept: `data_v1/`, `artifacts_v1/`, `results/runs_v1.csv`, `results/summary_v1.csv` (not committed) and in the git
history (commit `a4c4601` and earlier).

| # | Spec says | Actual / change | Evidence | Status |
|---|---|---|---|---|
| R.1 | Phase 1: `normal_csv_dir` = the existing Normal CSV | <a id="row-r1"></a>**R0, re-extraction.** [full text below](#r1) | below | RECORDED |
| R.2 | Phases 1-5 on the old data | <a id="row-r2"></a>**R1, data preparation.** [full text below](#r2) | below | RECORDED |
| R.3 | Phases 6-11 (the CVAE matrix, G4) | <a id="row-r3"></a>**R2** (2026-10-15 18:27 → 10-16 00:53, script `artifacts/_round_r/r2.sh`, the same commands in the same order as the first study): `baseline`, `tune` (30 trials), `b2`, `benchmark`, `b3`, `m1`, `tune-dp` (24), `verify-dp` with the 4 best trials on the proxy (18, 13, 10, 23; rule 9.12), `m1 --tuned`, `m2`, `m3`, `secagg-check`, `secagg-report`, `run --stage trial`. [full text below](#r3) | below | RECORDED |
| R.4 | Phase 13+ and O0-O1 | <a id="row-r4"></a>**R2b + R3** (10-16 01:07 → 14:03, `artifacts/_round_r/r2b_r3.sh`, the user approved running them back to back) … [full text below](#r4) | below | RECORDED |
| R.5 | O3 (1-seed grid), main configuration MG-eps1/5/10 = MGr-eps1, MGs-eps5, MGs-eps10 (spec v1.5) | <a id="row-r5"></a>**Stage 4 of round R** (10-16 14:06 → 20:49, `artifacts/_round_r/r4.sh`): the O3.1 grid is now chosen by the **3-seed mean** on val (`tune_marginal.search(seeds=(0, 1, 2))`), for ε 0.5 / 1 / 2 / 5 / 10 / 20 (three levels added as approved): chosen 8 bins (0.15/0.05/0.8), 16 (0.3/0.1/0.6), 32 (0.15/0.05/0.8), 16 (0.15/0.05/0.8), 8 (0.5/0.1/0.4), 8 (0.5/0.1/0.4). [full text below](#r5) | below | RECORDED |
| R.6 | Extensions A2, A3 (11.9), federated SMOTE (13.10) not done | <a id="row-r6"></a>**Rerun under the new rule, and stage 5** (10-16 21:06 → 22:58, `artifacts/_round_r/r4b_r5.sh`). [full text below](#r6) | below | RECORDED |
| R.7 | Limitation "What was not compared": a classifier trained by FL with distributed DP not tried | <a id="row-r7"></a>**After round R (2026-10-17, the user approved the compact version, then also the per-ε tuning and the no-noise control).** [full text below](#r7) | below | RECORDED |
| R.8 | One spec and one log, in Vietnamese; the README `results` block identical and in English in both READMEs (13.11) | <a id="row-r8"></a>**Documents after round R (approved by the user 2026-10-21; consistency check 2026-10-25).** [full text below](#r8) | below | RECORDED |
| R.9 | Report: 9.10 "Not tested here", the paragraph on how a difference is judged, the sensitivity bullet (9.0 and both READMEs), heading 8c | <a id="row-r9"></a>**Stale sentences after round R (found 2026-10-28 while explaining the data to the user, who asked for the fix at once).** [full text below](#r9) | below | FIXED |
| R.10 | Limitation "Non-private tuning" (section 10 of the report, both READMEs) | <a id="row-r10"></a>**Incomplete limitation (found 2026-11-05 while explaining the tuning to the user, who asked for the fix at once).** [full text below](#r10) | below | FIXED |
| R.11 | The report compared no result with published work on this dataset | <a id="row-r11"></a>**Section 9.13 added (2026-11-09, asked and approved by the user: section in the report, script and numbers in the repo, only studies read in full).** [full text below](#r11) | below | RECORDED |
| R.12 | The report stated that 8 of 11 sub-classes are tested on a block of their training capture, without measuring what that does to a score | <a id="row-r12"></a>**Section 9.14 added (2026-11-17, asked and approved by the user after the supervisor asked how the split affects generalisation).** [full text below](#r12) | below | RECORDED |
| R.13 | An external review of the thesis (2026-11-22) found that the code did two things differently from what the thesis states: the CVAE route compared with FedDP-Marginal was picked by its **test** macro-F1, and the t = 2 runs of the honest-threshold follow-up used the Shamir reconstruction threshold **3**, although the thesis says t = 2 needs 4 | <a id="row-r13"></a>**Both fixed in the code (2026-11-23, the user asked to fix every point of the review).** [full text below](#r13) | below | FIXED |
| R.14 | `requirements-lock.txt`, which the README tells a reader to install for "exactly the versions the results were produced with", was the whole `pip freeze` of the machine: 175 packages, 70 of them unrelated to the study (for example `yt-dlp`, `weasyprint`, the `mkdocs` family, `pyinstaller`) | <a id="row-r14"></a>**Fixed (2026-11-23, found in a review of the repository, the user asked for the fix).** [full text below](#r14) | below | FIXED |
| R.15 | After the pivot to FedDP-Marginal (spec v1.5) the framework's generator is FedDP-Marginal and the CVAE is the baseline; the Phase 12 report generator and the Phase 13 demo were written for the CVAE, and their code took every DP entry as M1 | <a id="row-r15"></a>**Fixed (2026-11-26, found by the user in the demo; the user asked for a review of the whole project and approved fixing everything it found).** [full text below](#r15) | below | FIXED |
| R.16 | The demo mixed two languages: its own interface (page names, headings, controls, help texts, the threat-model tables, the sidebar) was in Vietnamese, while every passage it quotes from the report (sections 9.0-9.10b, the limitations, the R6 table) is in English; the interactive page `recommend.html`, which demo page 3 points to, was in Vietnamese too | <a id="row-r16"></a>**Fixed (2026-11-26, the user asked for the demo in English only).** [full text below](#r16) | below | FIXED |

#### R.1

**R0, re-extraction.**

- New command `extract-normal` (`data/normal_extract.py`): the same script `tools/extract_normal_pcap.py`, adding `-2 -Y "ip.dst==192.168.80.49"`,
  into `NormalData/CSV_Authors_Settings` (the first extraction kept unchanged in `CSV_Extracted_Split`); 49/49 captures, **24,955,877 rows**, about 30
  minutes.
- Checks (`check-extraction --stages normal_authors`, section 6 of `data_provenance.md`):
  - 49/49 captures complete, frames increasing, every frame present in the first extraction, label and Capture_ID correct;
  - keeps 24,955,877/24,968,083 client packets, 0/20,402,992 broker packets, 0/209,027 non-IP packets;
  - "time delta" = the gap to the previous kept packet on 100 % of the rows;
  - against the same frames of the first extraction: every column ≥ 99.999 % except `time_delta` (35.0 %, changed definition) and `irtt` (96.2 %, the
    two-pass analysis fills iRTT for SYN packets)

**Evidence:** `data/normal_extract.py`, `results/reports/data_provenance.md` section 6, `tests/test_extraction_check.py`

[back to the row in the table](#row-r1)

#### R.2

**R1, data preparation.**

- `paths.normal_csv_dir` = `NormalData/CSV_Authors_Settings`; `expected_counts`: NORMAL 24,955,877, total 39,000,601 (first version 45,580,102 /
  59,624,826).
- `inventory` matches every count; `harmonize`: **no feature decision changes** (only the statistics); the Normal / attack ratio of
  `time_since_first_frame_in_this_tcp_stream` at p99 falls from 9,883 to 2.2 (the old G1 suspect flag is gone), the Normal-only protocols (STP, LOOP,
  CDP…) are down to 80 ICMP packets.
- `sample`: the same val/test groups for every subclass (NormalData5, NormalData20 for Normal), the same quotas 88,500 / 12,000 / 30,000; D = 59
  (first version 60: the `message_type` = 13 category, PINGRESP, sent by the broker, no longer in train).
- `check`: no C1-C4 flag; C5 still flags only BCF; class-balanced RF on val 0.500 ± 0.000 (first version 0.498), F1 NORMAL 0.556 (0.620), SYN 0.561
  (0.434); without the three time columns 0.346 (0.389)

**Evidence:** `configs/default.yaml`, `configs/label_map.yaml`, `configs/feature_decisions.yaml`, `results/reports/leakage_report.md`,
`results/reports/g1_feature_review.md`, `results/manifests/split_manifest_*.json`

[back to the row in the table](#row-r2)

#### R.3

**R2** (2026-10-15 18:27 → 10-16 00:53, script `artifacts/_round_r/r2.sh`, the same commands in the same order as the first study): `baseline`, `tune`
(30 trials), `b2`, `benchmark`, `b3`, `m1`, `tune-dp` (24), `verify-dp` with the 4 best trials on the proxy (18, 13, 10, 23; rule 9.12), `m1 --tuned`,
`m2`, `m3`, `secagg-check`, `secagg-report`, `run --stage trial`.

**G4: 53/53 trial rows identical on every metric**, final FL weights identical. Test TSTR-rf (new / old): B0-rf 0.448 / 0.447; B2 0.423 / 0.413; B3
0.397 / 0.396; M2 0.392 / 0.398; M1 ε 1/5/10 0.166 / 0.189 / 0.194 (old 0.201 / 0.189 / 0.198).

`verify-dp` picks **#18** (val 0.196; the first time #21, 0.242), so M1d and M3d are lower than the first time (M1d ε 5 0.186 against 0.245; M3d 0.183
against 0.256): a 1-seed choice on a one-client proxy varies between the two runs (limitation 9.14). The G4 decision as the first time: keep the
3-seed matrix of every phase

**Evidence:** `results/reports/g4_trial.md`, `configs/best_cvae.yaml`, `configs/best_cvae_dp.yaml`, `results/reports/m1_dp*.md`,
`results/reports/m2_m3_secagg.md`

[back to the row in the table](#row-r3)

#### R.4

**R2b + R3** (10-16 01:07 → 14:03, `artifacts/_round_r/r2b_r3.sh`, the user approved running them back to back):

- A1 (α 0.1 / 10: TSTR-rf 0.347 / 0.426; old 0.332 / 0.413);
- `fed-baseline` (FedMLPcw 0.410, CentMLPcw 0.497; old 0.429 / 0.512) and `--protected` (FedMLPcwT 0.425, + SecAgg 0.416, DP ε 5 0.276; old 0.417 /
  0.416 / 0.285);
- `sensitivity` A4, A5 (4/6 comparisons keep their verdict in every world; changed: R1 with the RF and TSTR B3 − B0 with the MLP);
- `mia` (B3, M1 0.497-0.506 as before; overfitted control 0.647, old 0.664);
- `scorecard --freeze-baseline` (new baseline; the old baseline moved to `artifacts_v1/`);
- `tune-dp-full` 30 / 30 / 12 trials at ε 5 / 1 / 10 (the O1.8 budget): best val #28 0.254, #33 0.234, #3 0.283;
- `--final` (M1o, M3o, 3 seeds).

**Test:** M1o ε 1/5/10 0.167 / 0.244 / 0.275 against the M1 baseline 0.176 / 0.186 / 0.189: this time O1 improves at ε 5 and 10 (the baseline is
weaker than the first time), not at ε 1; the absolute numbers are close to the first time (0.168 / 0.232 / 0.271).

DP-FedSGD and the SecAgg bit sweep for the CVAE not run, as the first time. The anchor trial (#0) of every study is still the M1d-t21 set-up of the
first study (`tune_dp_full.ANCHOR`, hard-coded): only a starting point for the search

**Evidence:** `results/reports/scorecard.md`, `results/scorecard_baseline.json`, `configs/best_cvae_dp_full.yaml`, `results/fed_classifier.json`,
`results/sensitivity.json`, `results/mia_model.json`

[back to the row in the table](#row-r4)

#### R.5

**Stage 4 of round R** (10-16 14:06 → 20:49, `artifacts/_round_r/r4.sh`): the O3.1 grid is now chosen by the **3-seed mean** on val
(`tune_marginal.search(seeds=(0, 1, 2))`), for ε 0.5 / 1 / 2 / 5 / 10 / 20 (three levels added as approved): chosen 8 bins (0.15/0.05/0.8), 16
(0.3/0.1/0.6), 32 (0.15/0.05/0.8), 16 (0.15/0.05/0.8), 8 (0.5/0.1/0.4), 8 (0.5/0.1/0.4).

`--bn`: only ε 5 keeps an option (128 fine bins → MGb-eps5); `--refine`: keeps the post-processing at **ε 2 and ε 5** (α 0.1, fusion, MI-based root),
**not at ε 1**.

Test TSTR: MGs ε 0.5/1/2/5/10/20 = 0.317 / 0.366 / 0.407 / 0.408 / 0.433 / 0.438; MGr ε 2 / 5 = 0.394 / 0.425; MGl 0.224 / 0.267 / 0.328 / 0.397 /
0.406 / 0.424; without DP 0.459 (first time 0.444); MIA on the tables 0.50-0.54 (ε ≤ 10), 0.550 at ε 20, 0.573 without DP.

**Bug fixed:**

- `ids_followup.GENERATORS` and `fed_protected.PAIRS` hard-coded the names of the first study (`M1o-t27`, `MGr-eps1`, `M1d-t21`, `M3d-t21`):
  `ids-followup` stopped with an error, and `fed-baseline --protected` in stage 2b had silently skipped the DP comparisons;
- the names are now read from the search files (`ids_followup.generators`, `fed_protected.pairs`, `tune_marginal.framework_name`) and the comparisons
  were recomputed (cache, no retraining).

**The user's decision (2026-10-16): the main configuration is chosen on val at every ε** = MGr where the post-processing search keeps it, MGs
elsewhere (the old rule used MGr only at ε 1, settled after seeing the test): MG-eps1/5/10 = **MGs-eps1 0.366 / MGr-eps5 0.425 / MGs-eps10 0.433**.

Applied to `privacy_units._setting`, `aggregate`, `demo_lib`, `interpret_report`, `mg_nodp`, `sensitivity`; reran `privacy-units`, `mia-marginal`,
`ids-followup`, the Q1 report. The P1 rows at ε 5 under the old rule (`MGs-strm1-eps5`, `MGs-t2/t3-eps5`, `MGs-cap25-eps5`) stay in the run ledger as
valid variants

**Evidence:** `configs/best_marginal*.yaml`, `results/scorecard.json`, `results/recommend.json`, `src/ppfeddata/tune_marginal.py`

[back to the row in the table](#row-r5)

#### R.6

**Rerun under the new rule, and stage 5** (10-16 21:06 → 22:58, `artifacts/_round_r/r4b_r5.sh`).

P1 (test TSTR): stream level ε 1 / 5 / 10 = 0.334 (MGs) / 0.376 (MGr, m 1) / 0.382 (MGs, m 2) against the packet level 0.366 / 0.425 / 0.433; capture
level 0.091 / 0.177 / 0.148; threshold t = 3: 0.373 / 0.420 / 0.449, t = 2: 0.344 / 0.425 / 0.420.

**A3 (CVAE, 11 classes):** B3 TSTR-rf 0.249 (rare classes 0.244) against B0-rf 0.336, MGs ε 1/5/10 0.238 / 0.284 / 0.308, MGr-eps5 0.274.

**A2** (worlds of `sensitivity`, rare-class train quota ×6 and ×0.3): B0-rf 0.511 (10 : 1) / 0.405 (200 : 1) against 0.448 (60 : 1); B3 TSTR-rf 0.427
/ 0.372; the framework at ε 5 (MGr-eps5) TSTR-rf 0.432 / 0.388, MLP 0.446 / 0.372.

Every world (A2, A4, A5) now has the framework at ε 5: "framework worse than B0 with the RF" and "framework better than B0 with the MLP" keep their
verdict in all 6 worlds; "framework better than B3" holds in 3/6 (RF) and 4/6 (MLP), the remaining worlds "no difference".

**Federated SMOTE** (`FedMLPsm`: every client runs SMOTE on its own data up to `generate.target_per_class` × the client's share of the rows, classes
with fewer than 2 rows kept as they are, then FedAvg as `FedMLP`; `fed-baseline --only FedMLPsm --merge`): macro-F1 0.445 (100 rounds: 0.457), rare
classes 0.324, **better** than CVAE B3 TSTR-MLP (0.413; +0.033) and FedMLPcw (0.410), below CentMLPcw (0.497); no DP or SecAgg.

The report, the limitation "What was not compared" and section 9.9 now say federated SMOTE was tried

**Evidence:** `results/privacy_units.json`, `results/robustness.json`, `results/sensitivity.json`, `results/fed_classifier.json`,
`src/ppfeddata/fed_classifier.py`, `src/ppfeddata/sensitivity.py`, `tests/test_fed_classifier.py`

[back to the row in the table](#row-r6)

#### R.7

**After round R (2026-10-17, the user approved the compact version, then also the per-ε tuning and the no-noise control).**

- Command `fed-baseline --distributed` (`fed_distributed.py`):
  - the class-weighted MLP of `fed_protected.py` (width 256-128) trained by **DP-FedSGD**: one gradient step per round, every client samples with
    Poisson at the common rate q = B / N, clips every row's gradient to L2 norm C, sums and adds its own noise share N(0, σ²C²/K);
  - SecAgg+ returns only the sum (simulated in-process, with the SecAgg+ quantisation), i.e. the noise of centralised DP-SGD;
  - RDP accounting of the subsampled Gaussian, δ 1e-5, with the ε when only one client is honest.
- **(1) Compact version** (01:51 → 02:56, log `artifacts/fed_distributed.log`): tuning only at ε 5, seed 0, lr {0.001; 0.005; 0.02} × C {0.5; 2; 8} ×
  B {1024; 4096}, 30 passes; chose lr 0.02, C 8, B 1024 (lr and C at the edge of the grid; B 4096 loses in all 9 pairs); test 0.346 / 0.354 / 0.346 at
  ε 1 / 5 / 10, not rising with ε (the val curve oscillates within 0.29-0.36).
- A one-seed diagnostic at the time (a temporary script, C 8, no noise): 0.385, which led to the provisional conclusion "the gap comes from the
  recipe, not the noise"; **that conclusion was wrong**, see (2).
- **(2) Per-ε tuning as for FedDP-Marginal** (11:41 → 13:52, log `artifacts/fed_distributed_pereps.log`): the grid widened towards the edge, lr {0.02;
  0.05} × C {2; 8; 32} × lr schedule {constant; cosine to 0}, B 1024, 30 passes, 12 trials per ε (2 trials at ε 5 reused from the compact version);
  all 3 ε chose lr 0.02, C 32, constant (**C at the upper edge**; cosine does not help).
- Final run with 3 seeds, 2,593 rounds: test **0.350 / 0.369 / 0.389** (rare classes 0.197 / 0.210 / 0.232).
- Paired comparison with the TSTR-MLP at the same ε: the framework (MGs-eps1 / MGr-eps5 / MGs-eps10 = 0.337 / 0.425 / 0.433) **+0.013 no difference /
  −0.057 worse / −0.043 worse**; MGd −0.015 / −0.032 / −0.042, worse at all 3; against the MLP with DP at every client (`FedMLPcwT-dp`, tuned only at
  ε 5): +0.105 / +0.092 / +0.099.
- **No-noise control** (`FedMLPddp-nonoise`, the ε 5 configuration, still clipping at C 32, 3 seeds): **0.467 ± 0.008**, against FedDP-Marginal
  without DP (MGs-nodp TSTR-MLP 0.459): +0.008 [+0.004; +0.012] (better, close to the seed-spread threshold), and 0.042 above FedAvg of the same MLP
  without DP (FedMLPcwT 0.425) (one step per round on the union of the batches, free of client drift).
- So **without DP the two routes are level; DP costs the MLP 0.117 / 0.098 / 0.077 and the framework 0.122 / 0.033 / 0.026** at ε 1 / 5 / 10: level at
  ε 1, while at ε 5 and 10 the framework bears DP much better.
- Communication: 2,593 rounds, an estimated ~7.7 GB over all clients (the bytes per parameter per round measured for M2 through Flower's SecAgg+ ×
  49,030 parameters) against the framework's 3 rounds of 0.48-0.53 MB measured.
- ε with only 1 honest client: 3.1 / 58.6 / 142.0 (one release per round) against the framework's 2.4 / 14.2 / 33.1.
- Limitations: the accounting is that of a continuous Gaussian sum while every noise share is quantised (MGs uses the discrete Skellam, exact); a
  small grid, one seed, C chosen at the upper edge at all 3 ε (a wider grid might do better); the evaluation point and hyper-parameters chosen on
  non-private val; only MLP against MLP (the framework's generated data can also train an RF).
- The results of the compact version are kept in the `compact` block.
- Report section 9.9 (new table), 9.9b (new bullet; its "Not tested" item now holds only the Skellam mechanism for the classifier) and the limitation
  "What was not compared" read from the `distributed` block of `results/fed_classifier.json`

**Evidence:** `results/fed_classifier.json` (blocks `distributed`, `compact`, `nonoise_comparison`), `artifacts/fed_distributed.log`,
`artifacts/fed_distributed_pereps.log`, `src/ppfeddata/fed_distributed.py`, `tests/test_fed_distributed.py`

[back to the row in the table](#row-r7)

#### R.8

**Documents after round R (approved by the user 2026-10-21; consistency check 2026-10-25).**

- (1) The spec and this log each have an English (`.md`, the GitHub default) and a Vietnamese (`.vi.md`) version, like the README; the two versions
  mirror each other line by line (same headings, table rows and row codes, so a citation such as "SPEC_DEVIATIONS 3.5" holds in both); the status
  words are translated (ĐÃ DUYỆT = APPROVED, TỰ QUYẾT = OWN CHOICE, ĐÃ GHI = RECORDED, …).
- (2) Neutral wording: the spec is the study protocol whoever runs it, by hand or with an AI agent, through the README's `python -m ppfeddata.cli`
  commands; "the implementer" replaces "the agent"; the AI-agent prompt becomes an appendix.
- (3) Spec section 3 and Phase 1 give the round-R `normal_csv_dir` and `expected_counts` (39,000,601 rows); Phases 4, 5, 9 and 11 mark the first-study
  numbers and names (D = 60, `M1d-t21`) next to the round-R ones (D = 59, `M1d-t18`).
- (4) The README `results` block is written in the language of each file (`readme_gen.TEXT`, decimal comma in Vietnamese):
  - a main table (TSTR macro-F1 by ε, FedDP-Marginal against the best CVAE with DP, share of the real-data reference),
  - a short-answer table R1-R6 with the report sections,
  - five reading bullets,
  - then the report's full answers (English) and the R6 candidate table folded in `<details>`; this replaces the "identical and in English" rule of
    13.11 for this block (the libraries, times and limitations blocks stay English).
- (5) Consistency check (2026-10-25):
  - `main` equals `origin/main`, no conflict marker, no data file tracked;
  - the branch `ieee` and the old worktree branch hold no commit outside `main`;
  - the English and Vietnamese documents mirror each other;
  - the spec's CLI list matches the CLI;
  - `MANIFEST.json` 40/40 hashes match;
  - the lock file equals the installed packages;
  - `accept` 12/12 PASS (the committed checklist still counted 342 test functions, now 343);
  - fixed the docstring of the total-rows test (it still said 59,624,826) and the comment of `extraction_check.HEADLINE` (it lists first-study names
    on purpose, section 5 of the provenance report)

**Evidence:** `docs/*.md`, `README.md`, `README.vi.md`, `src/ppfeddata/readme_gen.py`, `tests/test_demo.py`, `tests/test_docs.py`,
`results/reports/dod_checklist.md`

[back to the row in the table](#row-r8)

#### R.9

**Stale sentences after round R (found 2026-10-28 while explaining the data to the user, who asked for the fix at once).**

- Generated sentences still described the first study: 9.10 listed as not tested "extension A2 was not run", "M3 with an epsilon other than 5", "a
  classifier trained by FL" and "clients that drop out during SecAgg"; the paragraph on how a difference is judged said "sensitivity A4 was not run";
  the sensitivity bullet said that other quotas were not covered; heading 8c named only A4 and A5.
- All of these ran: A4 (R.4), A2 (R.6), M3o at ε 1 and 10 (O1.3, O1.9), the FL classifier (R.6, R.7), FedDP-Marginal with 10 and 20 clients (O4.2),
  the dropout test of SecAgg+ (10.6).
- The text is now read from the results, as `limitations.a4_text` already was: `interpret_report._not_tested` builds the 9.10 line from the
  sensitivity worlds, `robustness.json`, `scorecard.json`, the FL classifier and `m2_m3_secagg.md`, and moves what a later round ran into "Run in a
  later round"; `_how_judged` and `_sensitivity_bullet` read the A4 and A2 worlds; `aggregate` names heading 8c after the extensions present.
- Without these results the old sentences come back (the test world of `test_interpret.py` still asserts them).
- `aggregate` re-run: only these sentences changed in `final_report.md` and the two READMEs; numbers, figures and `interpretation.json` unchanged

**Evidence:** `src/ppfeddata/interpret_report.py`, `src/ppfeddata/aggregate.py`, `tests/test_fed_classifier.py` (1 new test, 1 extended),
`results/reports/final_report.md`, `README.md`, `README.vi.md`

[back to the row in the table](#row-r9)

#### R.10

**Incomplete limitation (found 2026-11-05 while explaining the tuning to the user, who asked for the fix at once).**

- The sentence named only the CVAE, although FedDP-Marginal, the main generator, chooses its coarse bins and its split of ε the same way (12
  candidates per ε, 3-seed mean val macro-F1 on real data, R.5), then its post-processing options.
- The real gaps between the two best candidates on val: ε 0.5 / 1 / 2 / 5 / 10 / 20 = 0.0056 / 0.0128 / 0.0034 / **0.000016** / **0.000008** / 0.0065;
  at ε 5 and 10 they are smaller than the weight of one validation packet in the macro-F1 (1 / (6 × 2,000) ≈ 0.00008), so whether one packet is in val
  can decide the published choice.
- `limitations.tuning_text` now writes the sentence from `configs/best_marginal.yaml` and the val quota (number of candidates and seeds, the ε with
  such a near-tie); without the file the old sentence stays.
- `aggregate` re-run: only this limitation changed in `final_report.md` and the two READMEs

**Evidence:** `src/ppfeddata/limitations.py`, `tests/test_accept.py` (1 new test), `results/reports/final_report.md`, `README.md`, `README.vi.md`

[back to the row in the table](#row-r10)

#### R.11

**Section 9.13 added (2026-11-09, asked and approved by the user: section in the report, script and numbers in the repo, only studies read in full).**
Command `compare-published`: no generator is trained, no ledger row is written and no number of the study changes.

- (1) Published results are typed in `configs/published_results.yaml`, each with where it was read.
  - A study enters the table only if it evaluates on this dataset and its full text was read at the source, because a score means little without its
    task, input and split: Alatram et al. 2023, Zhang et al. 2026, Parra & Bayas 2026.
  - Dandapat & Mondal 2026 (abstract only), Swain et al. 2025 and FLUID (scores known only from a table of Zhang et al.) are named with the reason and
    no score is quoted.
  - Screening: 103 citing works in OpenAlex, 21 without an abstract, 36 mentioning MQTT and detection, the most likely ones opened; not a systematic
    review.
- (2) The saved test predictions scored on the binary tasks of those papers: normal / BCF + DELAYED F1 0.837 (real data, B1a) and 0.832 (MGs-eps10,
  MLP) against 0.846 (Parra & Bayas).
- (3) The IDS of B0 (RF, 3 seeds, same class sizes), macro-F1: split of the study 0.448 (equals the ledger), random row split 0.464, plus source
  IP 0.496, plus absolute time, stream index and time since capture start 0.941, all identifiers 0.939, split of the study with all identifiers
  0.842.
  - So the split alone and the IP alone explain little and the time and stream columns explain the jump.
  - The section does not claim that a published score is inflated: Alatram et al. do not say which columns the classifiers received.
  - `aggregate` re-run: only the new section and one sentence of section 11 changed in `final_report.md`

**Evidence:** `src/ppfeddata/compare_published.py`, `src/ppfeddata/cli.py`, `src/ppfeddata/interpret_report.py`, `src/ppfeddata/aggregate.py`,
`configs/published_results.yaml`, `results/compare_published.json`, `results/reports/compare_published.md`, `results/reports/final_report.md`,
`tests/test_compare_published.py`

[back to the row in the table](#row-r11)

#### R.12

**Section 9.14 added (2026-11-17, asked and approved by the user after the supervisor asked how the split affects generalisation).**

- Command `split-check`: no generator is trained, no ledger row is written and no number of the study changes.
- Only NORMAL (49 captures), BCF_DoS (19) and BCF_DDoS (21) are split by whole capture; the 8 sub-classes of DELAYED, SYN, INVALID and WILL come from
  one capture each and are block-split.
- For the 3 group-split sub-classes, the sampled rows of the three splits are pooled and drawn again (a) by whole capture and (b) by block of the same
  capture (one contiguous stretch at a random position of every capture to test, with training rows before and after it and the TCP streams that
  straddle the boundary dropped, as in the study's block split, whose test block lies between training blocks), with the study's test sizes and the
  same training size in both arms (NORMAL 55,186 to 55,448 of 60,000, because the block arm drops straddling streams);
- the other classes keep the study's rows.
- IDS of B0 (RF, 3 seeds); the study's split reproduces the ledger's B0 exactly.
- Class F1 by capture / by block: NORMAL 0.521 / 0.517, BCF 0.555 / 0.559; macro-F1 0.448 / 0.447.
- The largest difference (0.004) is within twice the largest seed standard deviation (0.009), so for these classes a test on a block of the same
  capture scores like a test on unseen captures once the identifier columns are removed.
- It is not a correction for DELAYED, SYN, INVALID and WILL, whose single capture leaves no unseen capture to test on.
- `aggregate` re-run: only the new section and one sentence of section 11 changed in `final_report.md`

**Evidence:** `src/ppfeddata/split_check.py`, `src/ppfeddata/cli.py`, `src/ppfeddata/interpret_report.py`, `src/ppfeddata/aggregate.py`,
`results/split_check.json`, `results/reports/split_check.md`, `results/reports/final_report.md`, `tests/test_split_check.py`

[back to the row in the table](#row-r12)

#### R.13

**Both fixed in the code (2026-11-23, the user asked to fix every point of the review).**

- (1) `interpret_report._pivot_facts` now picks, per ε, the valid CVAE route whose chosen classifier has the highest **validation** macro-F1
  (`results/summary.csv`), never the test score.
  - It picks the same three routes as before: ε 1 M1-eps1 (val 0.193, then M1o-eps1 0.176), ε 5 M3o-eps5 (0.244, then M1o-eps5 0.233), ε 10 M1o-eps10
    (0.261, then M3o-eps10 0.253), so no number changes; only the wording "best CVAE route" becomes "CVAE route best on validation".
- (2) `mg_app.recon_threshold`: a run calibrated for t honest clients uses T_recon = max(configured 3, K − t + 1), so t = 2 of K = 5 uses 4 (three
  colluders cannot rebuild an honest client's mask; one dropout tolerated instead of two); t = 3 and t = K keep 3, so the specs of those runs are
  unchanged.
  - The 12 runs with t = 2 (MGs-t2-eps1, MGr-t2-eps5, MGs-t2-eps10 and the earlier MGs-t2-eps5, 3 seeds each) were run again with T_recon = 4 (their
    66 ledger rows replaced; backup kept outside the repo).
  - Every macro-F1 is identical to the old value (largest difference 0.0), max \|secure − exact\| is 0 in every round, and only the byte counts move,
    by a few tens of bytes, because they depend on random keys. The epsilons are unchanged (one honest client: 7.63 for ε 5).
  - The thesis was corrected on the other points of the review (text only, no new run):
    - SecAgg+ weighting of the CVAE (n_k / max_weight, division by the summed weight, agreement within the quantisation bound),
    - Opacus sampling rate q = 1/⌈n/B⌉ and expected batch size,
    - marginal transport constants (clip 2^20, step 1, abort guard),
    - MI and edge-stability ablations stated as not run,
    - caps chosen on validation,
    - screening rule with ddof 0 and the larger std,
    - bootstrap conditional on the fitted runs,
    - seeded noise and diagnostic files (not an operational release),
    - communication of the matched pairs,
    - local augmentation with the synthetic-only arm,
    - direct detector without noise (+0.008 macro-F1, −0.040 rare recall),
    - metric-to-data map,
    - MGb/MGl as simulated aggregates.

**Evidence:** `src/ppfeddata/interpret_report.py`, `src/ppfeddata/fl/mg_app.py`, `tests/test_marginal.py` (1 new test), `results/runs.csv` (not in
git), `results/summary.csv`, `results/scorecard.json`, `results/privacy_units.json`, `results/reports/*.md`, `README.md`, `README.vi.md`

[back to the row in the table](#row-r13)

#### R.14

**Fixed (2026-11-23, found in a review of the repository, the user asked for the fix).**

- `package` now writes two files: `results/repro/pip_freeze.txt` keeps the full `pip freeze` (its header says unrelated packages are included) and
  `requirements-lock.txt` keeps only the dependency closure of `requirements.txt` (`package.dependency_closure`: the listed packages and everything
  they require, read from the installed metadata, environment markers evaluated for this machine, extras followed; `keep_only` cuts the freeze in
  pip's order).
- The lock was cut once from the committed lock (the freeze of the runs), not from the current environment, so every version is the version of the
  runs: 105 packages kept, 70 dropped, none of the closure missing.
- Two indirect dependencies have since been upgraded on this machine, `idna` 3.11 → 3.20 and `click` 8.3.0 → 8.5.1; the lock keeps 3.11 and 8.3.0 as
  at the time of the runs, and `results/repro/pip_freeze.txt` shows what is installed now.
- `packaging` (already installed, 25.0) is now listed in `requirements.txt` because `package` imports it. `polars` stays optional and uninstalled. No
  result changes

**Evidence:** `src/ppfeddata/package.py`, `src/ppfeddata/readme_gen.py`, `requirements.txt`, `requirements-lock.txt`, `results/repro/`,
`tests/test_demo.py` (3 new tests, 1 changed), `README.md`, `README.vi.md`

[back to the row in the table](#row-r14)

#### R.15

**Fixed (2026-11-26, found by the user in the demo; the user asked for a review of the whole project and approved fixing everything it found).**
Found:

- (1) the demo opened page 3 with "Why a CVAE at all?" and a green box "Recommended: M3-eps5" (the rule R6), its sidebar pointed to "why the CVAE",
  page 4 listed B2 first and called every generator a CVAE decoder (for MG it showed "DP-SGD at the client" and "plain decoder only"), page 5 had no
  FedDP-Marginal row in the threat model;
- (2) in 9.4 `interpret.r4` took every DP entry, so MGl was compared with B3-plain under the heading "plain decoder", the epsilon curve, keyed by
  epsilon, kept MGl's values in place of M1's, and the privacy table had two unlabelled rows per epsilon;
- (3) `why.dp_tstr_relative_loss` mixed MGl into the loss of the CVAE, so 9.9 said that DP lowers the synthetic-only macro-F1 by 12-58 %, while
  MGl-eps10 RF is 12 % above B3-plain;
- (4) the guide of 9.10 listed MG and MGl next to M1 and M3 with the costs of the CVAE ("1.9x time per round"), wrote "only epsilon = 1, 5, 5, 10 was
  run" and "M2 is the only protected configuration" without saying that FedDP-Marginal has no training rounds;
- (5) 9.0 ended the CVAE answer with "Not tested: other generators", 9.6 and 9.9 said "R6 ranks the CVAE pipelines" and "a federated CVAE, M3-eps5 by
  the rule of 9.6";
- (6) the figures `utility_privacy.png` and `fidelity_vs_eps.png` showed the CVAE only, and `pareto.png` drew FedDP-Marginal hollow like the
  non-federated B2;
- (7) the limitation on time features named the CVAE only.
  - Changed:
    - R4 keeps the CVAE block (M1 against B3-plain) and adds a FedDP-Marginal block (MG and MGl against MGs-nodp, their release without DP, round Q1),
      each with its own labelled curves;
    - MGs-nodp is a reference row of section 8, so its predictions enter the bootstrap (231 runs instead of 219);
    - the DP loss of 9.9 and the tables of 9.10 use the CVAE rows only, and 9.10 opens with a pointer to 9.10b;
    - in 9.0 "Why FedDP-Marginal" comes before "Why a CVAE";
    - R6 says that it is the rule of the spec and that the framework chooses by requirement;
    - 9.8 describes FedDP-Marginal;
    - section 7 holds the CVAE rows only;
    - the figures plot MG and MGl with MGs-nodp at epsilon = infinity;
    - the demo shows FedDP-Marginal first on every page, with the rule R6, the CVAE guide and the premise in collapsed sections.
  - No run was repeated.
  - R1, R2, R3, R5, the red flags and the M1 comparisons of R4 are unchanged in `results/interpretation.json`; the DP loss of the CVAE in 9.9 is now
    49-58 %

**Evidence:** `src/ppfeddata/interpret.py`, `src/ppfeddata/interpret_report.py`, `src/ppfeddata/aggregate.py`, `src/ppfeddata/demo_lib.py`,
`src/ppfeddata/limitations.py`, `demo/app.py`, `demo/README.md`, `results/interpretation.json`, `results/reports/final_report.md`,
`results/reports/dod_checklist.md` (350 test functions), `results/figures/` (3 figures), `tests/test_interpret.py` (2 new tests, 2 changed),
`tests/test_demo.py` (1 new test, 3 changed), `README.md`, `README.vi.md`

[back to the row in the table](#row-r15)

#### R.16

**Fixed (2026-11-26, the user asked for the demo in English only).**

- `demo/app.py`: every text of the interface translated to English, with the same layout, logic, numbers and sources; the notes "(in English)" next to
  quoted passages removed, since nothing is in another language now; the helper `protections_vi` renamed `protections_text`.
- The HTML template `recommend.HTML`: labels, options, table headings and reasons for exclusion in English, `lang="en"`; `recommend` rerun, which
  changed only `recommend.html` (`recommend.json` and `recommend.md` are byte for byte the same).
- A new test checks that `demo/app.py` and the HTML template contain no Vietnamese letter. The Vietnamese README still describes the demo in
  Vietnamese. No run was repeated and no number changed

**Evidence:** `demo/app.py`, `demo/README.md`, `src/ppfeddata/recommend.py`, `results/reports/recommend.html`, `results/reports/dod_checklist.md` (351
test functions), `tests/test_demo.py` (1 new test, 3 changed, the page names), `tests/test_recommend.py` (1 changed), `README.md`, `README.vi.md`, the
spec (Phase 13, demo)

[back to the row in the table](#row-r16)

## Phase 19 - Basis of every number of FedDP-Marginal and data used before the federated releases

Two gaps of FedDP-Marginal were recorded on 2026-12-06: the hyper-parameters, among them the 64 fine bins and the 16 coarse bins, had no stated
scientific basis, and the steps before the releases (the bin edges shared by every gateway, the preprocessing statistics, the selection) used data
that only a pooled view of the gateways gives, so it was not said where a federation would get them.

The user asked for an answer by experiment, decided before it runs, and set the standard that no number may be justified as a free choice or as a
setting the study already had: every number states where it comes from, how it is set, in what sense it is the best value, how bias is kept out, and
that it needs no data outside the federated protocol (2026-12-08).

Rows C.2 to C.6 sort the numbers into five kinds: S (fixed by a specification), T (derived, or shown not to change the result), O (optimised on
validation), Q (parameters of the question, swept or shown not to matter, never chosen) and C (statistical conventions, cited and checked at
neighbouring values).

| # | Spec says | Actual / change | Evidence | Status |
|---|---|---|---|---|
| C.1 | Phase 4: the `Preprocessor` is fitted on train only; the thesis lists the normalisation statistics, the log(1+x) choices, the category lists and the mask of unused categories as public side information outside ε | <a id="row-c1"></a>**The two gaps, checked in the code and the data (2026-12-08).** [full text below](#c1) | below | RECORDED |
| C.2 | (not in the spec) FedDP-Marginal settings chosen by the O3.1 grid, O3(b) and O3.3 on the real validation split with 3 seeds and three different rules (C.1 (6)); the decision rule R1 of spec v1.3 | <a id="row-c2"></a>**Rules of the experiment, decided before it runs (rewritten 2026-12-09 to the standard of 2026-12-08; replaces the first version of this row).** [full text below](#c2) | below | DECIDED; run at ε = 1 (C.13), the rest not run (C.10 (c)) |
| C.3 | Quota table, split rules, ε ∈ {1, 5, 10}, δ = 10⁻⁵, K = 5 gateways, Dirichlet α = 0.5, `min_client_size` 500, every gateway honest | <a id="row-c3"></a>**Parameters of the question: swept or shown not to matter, never chosen (2026-12-09).** [full text below](#c3) | below | DECIDED; run at ε = 1 (C.13), the rest not run (C.10 (c)) |
| C.4 | (not in the spec) `FINE` = 64; coarse bins and split ω from the O3.1 grid; structure options (`rare_limit` 5,000, `bins_rare`) from O3(b); pseudo-count, fusion and root from O3.3 | <a id="row-c4"></a>**Numbers of the generator (2026-12-09).** [full text below](#c4) | below | DECIDED; run at ε = 1 (C.13), the rest not run (C.10 (c)) |
| C.5 | `eval.rf` 200 trees, `tune.rf_trees` 100, the other RF settings at the scikit-learn defaults; `tune.syn_per_class` 5,000; selection on the pooled real validation split | <a id="row-c5"></a>**Classifier, synthetic rows, federated selection and the arms (2026-12-09).** [full text below](#c5) | below | DECIDED; run at ε = 1 (C.13), the rest not run (C.10 (c)) |
| C.6 | Phase 4: the `Preprocessor` fitted on train (C.1 (1)); `postprocess` clips to the raw min and max of train (C.1 (3)) | <a id="row-c6"></a>**Phase 0: an encoding without any statistic of the data (2026-12-09).** [full text below](#c6) | below | DECIDED; run at ε = 1 (C.13), the rest not run (C.10 (c)) |
| C.7 | (not in the spec) C.2 to C.6 as first written (2026-12-09); C.6 (f) (iii) said that the second copy of a field exported twice is removed | <a id="row-c7"></a>**Implementation of C.2 to C.6, decided before the selection runs (2026-12-09).** [full text below](#c7) | below | DECIDED; run at ε = 1 (C.13), the rest not run (C.10 (c)) |
| C.8 | C.5 (b): synthetic rows per class doubled until the out-of-bag error of the forest on the synthetic rows stops falling by more than one standard error; C.7 (k) searched them with the other forest settings | <a id="row-c8"></a>**Synthetic rows per class chosen on validation, as the other numbers of kind O (user decision, 2026-12-09).** [full text below](#c8) | below | DECIDED; run at ε = 1 (C.13), the rest not run (C.10 (c)) |
| C.9 | C.8 (d), (h): the forest of a seed task fitted at once by scikit-learn, so its memory grows with the trees and the trees stop at the most that fit in the memory budget; C.5 (a), C.7 (k): the out-of-bag score as scikit-learn computes it | <a id="row-c9"></a>**Forests fitted in chunks of trees, and the out-of-bag score over the rows with a vote (user decision, 2026-12-09).** [full text below](#c9) | below | DECIDED; run at ε = 1 (C.13), the rest not run (C.10 (c)) |
| C.10 | C.3 (a), C.7 (l): the grid of ε grows from 1 by doubling and by halving until every arm meets its stops, then 5, 10 and the midpoints; H4 to H6 (C.3 (f), C.4 (i)) at ε 1, 5 and 10 and at every point of the grid; the checks of C.4 (g), (h) at the point nearest ε 5 and at 1, 5 and 10 | <a id="row-c10"></a>**Scope cut to the point ε = 1 (user decision, 2026-12-10).** [full text below](#c10) | below | APPROVED |
| C.11 | C.2 (d), (f): the stratified bootstrap of the rows kept as multiplicities [n, B] (uint8), drawn at once for each class, and the confusion matrices computed as one product with all B resamples converted to float32; C.10 (e): the bootstrap over whole streams expanded to one multiplicity per row | <a id="row-c11"></a>**Bootstrap resamples drawn and summed in blocks: the same numbers in bounded memory (2026-12-10).** [full text below](#c11) | below | FIXED |
| C.12 | C.5 (g): once on test, the configuration each arm chose and its pick-the-best candidate | <a id="row-c12"></a>**The test runs use the settings as stored in the state, with 8 decimals (2026-12-10).** [full text below](#c12) | below | RECORDED |
| C.13 | C.2 to C.10: the selection at ε = 1 as decided before it ran; C.4 (i): H3 and H7 judged per point | <a id="row-c13"></a>**Results at ε = 1 (2026-12-10).** [full text below](#c13) | below | RECORDED |
| C.14 | R.11 (1): section 9.13 quotes the studies of a citation snapshot of 2026-11-09 that was not systematic: 3 studies read in full, 3 named without a score | <a id="row-c14"></a>**Published results from search C of the literature search (2026-12-13, approved by the user).** [full text below](#c14) | below | APPROVED |
| C.15 | The report explains only in words why FedDP-Marginal keeps more of the rare classes than the CVAE with DP-SGD at the same epsilon; no number of the mechanism was given | <a id="row-c15"></a>**Noise against signal from what the runs recorded (2026-12-14, asked by the user).** [full text below](#c15) | below | APPROVED |
| C.16 | 3.2, 6.2: the data files and the run ids carry the label mode so that 6 classes and 11 classes do not overwrite each other; the B3 report and its figures had one name for both modes | <a id="row-c16"></a>**The 11-class B3 run had overwritten the report and the partition figure of the main study (found 2026-12-16).** [full text below](#c16) | below | FIXED |
| C.17 | 8.5: the one-client check (FedAvg with one client holding every row against the centralised B2, validation loss within 5 %); in round R it fails (C.16 (d)) and its cause had not been examined | <a id="row-c17"></a>**Why the one-client check fails in round R (examined 2026-12-16, asked by the user).** [full text below](#c17) | below | APPROVED |
| C.18 | R.16: the demo is in English only; the commands of the study print a line only when a step ends, and the output of Flower goes to `fl.log` | <a id="row-c18"></a>**Live terminal demo in two languages (2026-12-18, asked by the user): a light way to see the framework work without running the study.** [full text below](#c18) | `demo/live_demo.py`, `tests/test_live_demo.py`, `demo/README.md` | APPROVED |
| C.19 | R.16, C.18: the results can be seen as fixed figures, in the Streamlit demo or in a terminal, all of which need an installation; `results/reports/recommend.html` is the only interactive page and shows only the configuration guide | <a id="row-c19"></a>**Interactive page of the study in one HTML file (2026-12-21, asked by the user): the framework animated and the results as charts, for a reader of the repository who installs nothing.** [full text below](#c19) | below | APPROVED |
| C.20 | R.16, C.19: the Streamlit demo has the default look of Streamlit, unlike the interactive page | <a id="row-c20"></a>**The demo looks like the interactive page (2026-12-21, asked by the user).** [full text below](#c20) | below | APPROVED |
| C.21 | C.19: both READMEs are close to 500 lines, and a reader has to scroll past every section to reach one | <a id="row-c21"></a>**The long look-up sections of the READMEs fold (2026-12-22, asked by the user).** [full text below](#c21) | `README.md`, `README.vi.md`, `tests/test_docs.py` | APPROVED |
| C.22 | C.2 to C.9, C.19, R.14: a check of the whole repository (2026-12-22) found texts that no longer matched the code or the state of the study | <a id="row-c22"></a>**Texts brought in line with the code (2026-12-22, asked by the user).** [full text below](#c22) | below | FIXED |
| C.23 | C.21: the tables of both READMEs broke short labels, headings and commands over several lines in the width GitHub gives them | <a id="row-c23"></a>**Tables that break at sensible places (2026-12-22, asked by the user).** [full text below](#c23) | below | FIXED |
| C.24 | C.23: the tables of `final_report.md` and `recommend.md` broke a value such as 0.964 ± 0.000 over two or three lines, and the widest one had 17 columns | <a id="row-c24"></a>**Report tables with whole values (2026-12-22, asked by the user).** [full text below](#c24) | below | FIXED |
| C.25 | (not in the spec) Reports, READMEs, the spec and this log had paragraphs, list items and table cells of up to 13,800 characters in one block | <a id="row-c25"></a>**Documents and reports laid out for reading (2026-12-22, asked by the user).** [full text below](#c25) | below | FIXED |
| C.26 | (not in the spec) A link led from a row of this log to its full text (C.25), but none led back | **Every full text ends with a link back to its row (2026-12-22, asked by the user).** The other documents get none: their few links inside a page lead on to a section, not away from a table | both logs, `tests/test_docs.py` | FIXED |
| C.27 | C.21: the heading is the summary of the fold, so the link icon of GitHub lies on the triangle and takes the click | **The heading of a folded section stands above the fold (2026-12-22, asked by the user).** The line that opens it says what is inside; the nine sections of C.21 stay folded | `README.md`, `README.vi.md`, `tests/test_docs.py` | FIXED |
| C.28 | C.18: the live demo in the terminal is described in `demo/README.md` and the usage guide, but the Demo section of the READMEs names only the Streamlit app | **The Demo section describes both demos (2026-12-22, asked by the user).** The five pages of the app are a list, and the live demo has its command, what it trains, where it writes and what it needs | `README.md`, `README.vi.md` | FIXED |
| C.29 | 12.7: F5 recomputes epsilon for the CVAE runs only; 13.7: `accept` does not show the checks that failed inside the phase reports | <a id="row-c29"></a>**FedDP-Marginal is in the epsilon check, and `accept` shows the failed checks of the phases (2026-12-23, asked by the user).** [full text below](#c29) | `src/ppfeddata/audit.py`, `results/reports/dod_checklist.md`, `tests/test_audit.py` | OWN CHOICE (the rule of (b)), the rest FIXED |
| C.30 | (not in the spec) Names left over in the code: 4 that nothing uses, 6 functions that only tests use | **Leftover code removed (2026-12-23, approved by the user).** The final report and `results/summary.csv` written without it are the same byte for byte. The tests of `classify_value` checked a copy; they now run the function that counts the formats, `format_audit_chunk`, which had none. `preprocess.multi_value` is read by no code either, but it stays with a note: removing it changes the config hash of the recorded runs | `demo_lib.py`, `fed_classifier.py`, `mg_select.py`, `models/marginal.py`, `data/harmonize.py`, `data/parse_multi.py`, `eval/overhead.py`, `configs/default.yaml`, `tests/test_harmonize.py` | FIXED |
| C.31 | (not in the spec) The authors of the dataset label a packet by the address of the attack machines; the study gives every row of an attack capture the class of the capture, and the share of the rows this concerns was not known | <a id="row-c31"></a>**The labels stay by capture; the share of the rows sent by other hosts is measured (2026-12-23, decided by the user).** [full text below](#c31) | `source` column of `data/interim/6class/`, `artifacts/*/preds/test.npz` | DECIDED |
| C.32 | C.29 (g): `robustness` changes `fl.num_clients` itself, so its partitions of 10 and 20 clients took the file name of the main one | **A partition with a number of clients other than 5 has its own file, `_k<K>` (2026-12-23).** The main files keep their name and content: the 14 record-level files on disk equal a fresh draw from the seed, and no run is repeated. The stored specifications of `MGs-k10-eps5` and `MGs-k20-eps5` (seed 0) still name the main file, so D12 keeps drawing their clients again | `src/ppfeddata/partition.py`, `tests/test_fl.py` | FIXED |
| C.33 | C.12 (c): a later point of `mg-select` must store its settings without rounding | **The state of `mg-select` keeps every setting in full (2026-12-23).** The version tested at a later ε is then exactly the version chosen. `select` also keeps the recorded stops of ε = 1, for which it would have trained 8 reference configurations again, and a resumed run settles the number of bootstrap resamples on the same configuration as the first. The record of ε = 1 does not change: saving it again gives the same file. `select --eps` runs single points, and `report` names the points added later and keeps the comparisons of every point. ε = 5 was started with it, a point left out by C.10; it has no result yet | `mg_select.py` (`_exact`, `save_state`, `run_select`, the report), `cli.py`, `tests/test_mg_select.py` | FIXED |
| C.34 | 8 (simulation): each gateway is a Flower client in a Ray actor; no real gateway was named as its model | <a id="row-c34"></a>**The simulated gateways are not configured after real ones; the memory their work needs is measured against real devices (2026-12-23, asked by the user).** [full text below](#c34) | below | RECORDED |

#### C.1

**The two gaps, checked in the code and the data (2026-12-08).**

- (1) Every number derived from data that enters FedDP-Marginal before the releases comes from pooled data of the gateways:
  - the `Preprocessor` is fitted on the pooled train split (88,500 rows) before the partition (log(1+x) when the skew is above 2, mean and std, clip
    at ±5σ, an is_na flag when the missing share lies in (0.005, 0.995) or, for an ultra-sparse column, above it, top-10 categories, unused
    categories, raw min and max, integer flag);
  - the attribute set was partly decided on data (G2: `time_since_first_frame_in_this_tcp_stream` kept because the val macro-F1 rose from 0.442 to
    0.499);
  - the coarse bins and the split ω were chosen on the real validation split (12,000 rows), held centrally.
- (2) The fine bin edges reveal the pooled statistics: the edge b_j = expm1(μ + σ z_j) with z_j = −5 + 10j/64; for `tcp_segment_len` μ = 1.7933 and
  σ = 2.4992 (of log(1 + bytes)), bin 37 is [41.34, 61.57) bytes, printed as [41, 62) in the study's presentation slides, and two adjacent edges give
  μ and σ back exactly.
  - For values inside the train range (0 to 1,460 bytes) one packet moves μ by at most log(1 + 1,460)/88,500 = 7.29/88,500 ≈ 8×10⁻⁵, so the fault is
    that the numbers need pooled data and lie outside ε, not the size of the leak.
- (3) `postprocess` clips every generated value to the raw min and max of train, each set by a single packet (`password_length`: min = max = 8), and
  the thesis does not list them as public side information.
- (4) `FINE = 64` has no recorded basis (set in commit fa212f2 on 2026-10-08, like the split (0.3, 0.1, 0.6)); because the grid spans ±5σ, only 193 of
  the 832 fine bins of the 13 numeric columns hold a train row (1 to 39 of 64 per column; `tcp_segment_len` 17), and the other bins carry noise only.
- (5) Valid as designed: the coarse cut-points and the tree come from noisy releases (post-processing); the summed count tables equal the pooled
  tables whatever the partition; a grid shared by every gateway is required for the cell-wise secure sum (horizontal FL: the same attributes at every
  gateway).
- (6) *Choice of the coarse bins, checked 2026-12-09:* the O3.1 grid (4 coarse bin counts × 3 splits, seeds 0 to 2) keeps the highest mean val
  macro-F1 with no tolerance; the chosen B_coarse is 8, 16, 32, 16, 8, 8 at ε = 0.5, 1, 2, 5, 10, 20, and the chosen split changes with ε too ((0.3,
  0.1, 0.6) at ε = 1, (0.15, 0.05, 0.8) at ε = 5, (0.5, 0.1, 0.4) at ε = 10).
  - Under the study's own tie rule (a difference no larger than the larger seed standard deviation of the two configurations), 7 of the 12
    configurations tie with the best at ε = 1 and 8 of 12 at ε = 5, covering every B_coarse from 4 to 32, so the 3-seed data do not separate 16 from
    4, 8 or 32 there;
  - with 3 seeds (2 degrees of freedom) the 95 % interval of the true seed standard deviation runs from 0.52 to 6.28 times the sample standard
    deviation (n − 1 denominator).
  - At ε = 10 and 20, 8 bins beat 16 by more than the seed standard deviation (ε = 20: 0.440 ± 0.003 against 0.406 ± 0.011), the opposite of what the
    noise alone predicts (less noise allows more bins).
  - The three searches use three rules: O3.1 keeps the best mean, O3(b) and O3.3 keep the default (order-1 tree; smoothing 1, no fusion, root = first
    attribute) unless an option beats it by more than the seed standard deviation, so the defaults, themselves without a recorded basis, are favoured.
  - The reported configurations are MGs-eps1, MGr-eps5 (smoothing 0.1, fusion with IPF, root by noisy MI) and MGs-eps10, all with B_fine = 64;
    B_fine = 128 is used only by the side variant MGb-eps5.
- (7) *Thesis errors, fixed 2026-12-09:* the thesis gave "B_coarse ∈ {4, 8, 16, 32} (default 16)", but no default of 16 exists (the runs use 16, 16
  and 8 at ε = 1, 5, 10; `marginal.fit` defaults to 8), and took B_coarse = 16 as the value for the degrees of freedom of the MI bias; both sentences
  now state the grid and the choice on validation

**Evidence:** `data/preprocess.py`, `results/manifests/feature_schema_6class.json`, `models/marginal.py`, `models/generate.py`, `tune_marginal.py`,
`configs/feature_decisions.yaml`, `configs/best_marginal.yaml`, `configs/best_marginal_bn.yaml`, `configs/best_marginal_refine.yaml`, git log

[back to the row in the table](#row-c1)

#### C.2

**Rules of the experiment, decided before it runs (rewritten 2026-12-09 to the standard of 2026-12-08; replaces the first version of this row).**

- (a) *Principle:* data used to **measure** (the validation and test splits, the simulated partition) are allowed; data used to **build** the method
  (every number that enters the generator) must be obtainable inside the federated protocol: released noisy tables, a specification or a derivation.
- (b) *What "best" means for each kind:*
  - S has one correct value, quoted with its section after the document is read and checked against the 362 captures;
  - T has one value, reproduced by a unit test or a check;
  - O is best in the statistical sense: no candidate of the searched range beats it by more than one standard error, and among the tied candidates the
    simplest by the order of (d) is taken;
  - Q has no best value (the utility grows with ε, so the utility-optimal ε is no privacy at all), so it is swept with end points set by the results,
    or shown not to change the result;
  - C has no best value without the costs of the two kinds of error, which the study does not have, so its source is cited after it is read and every
    conclusion is checked again at neighbouring values.
- (c) *Bias control for every number:* choices on validation only; the test split is used once, at the end, by the configuration each arm chose; every
  arm uses the same procedure, seeds, validation rows and classifier rule; the design is written in this log before the run; the researcher has seen
  the data and the earlier results, and H1 and H5 of C.4 were written after the O3.1 grid was seen (a limitation).
- (d) *One selection rule for every O number [C]:* the one-standard-error rule (Hastie, Tibshirani and Friedman, Sec. 7.10.1, p. 244, read, already
  used in the thesis).
  - The standard error of a configuration's mean val macro-F1 combines the seeds (sample standard deviation with denominator n − 1, divided by √n) and
    a bootstrap of the validation rows with the same resamples for every configuration, because the validation rows are the same for every seed and
    would otherwise not enter the error.
  - Ties are broken by an order written now: fewer released cells (fewer bytes, less summed noise), then stronger smoothing, then fewer options
    switched on.
  - No setting is privileged as a default, unlike O3(b) and O3.3 (C.1 (6)).
  - The rule is checked by also reporting the pick-the-best choice and whether any test conclusion changes.
- (e) *Seeds: 18, numbered 0 to 17 [T from C]:*
  - the effect to detect is the seed standard deviation of a configuration [T: R1 counts a difference as real only when it exceeds that standard
    deviation, because a smaller difference can be produced by changing the seed];
  - for two configurations with the same standard deviation and seeds assumed uncorrelated (the cautious case: a positive correlation of paired seeds
    lowers the number needed), it is 1/√2 of the standard deviation of the paired differences;
  - a two-sided paired t-test at the 5 % level of the study's 95 % intervals [C] then has power 0.807 with 18 seeds, 0.781 with 17, 0.514 with 10 and
    0.117 with the 3 seeds used so far.
  - The power target 0.8 is a convention [C]: Cohen (1992, p. 156, read) proposes power 0.80 for general use, because a much lower value makes a
    missed effect too likely and a much higher one needs more observations than a study can usually afford, and with the conventional 5 % level it
    sets the two risks in the ratio 4 to 1 (0.20 to 0.05);
  - the paper derives it from no costs, so the report also gives the seeds needed for power 0.9 (24), the power reached for the effects actually
    measured, and every conclusion at the 1 % and 10 % levels.
  - The current configurations MGs-eps1, MGr-eps5 and MGs-eps10 are run again with the same 18 seeds.
- (f) *Bootstrap resamples [T]:* doubled until the Monte Carlo error of each interval end changes no reported digit (the earlier results used 1,000;
  whether that was enough is part of the check); the number of reported digits follows the standard error

**Evidence:** `tune_marginal.py` (`search`, `search_bn`, `search_refine`), `configs/best_marginal.yaml`, `configs/best_marginal_bn.yaml`,
`configs/best_marginal_refine.yaml`, spec v1.3 (R1)

[back to the row in the table](#row-c2)

#### C.3

**Parameters of the question: swept or shown not to matter, never chosen (2026-12-09).**

- (a) *ε [Q]:* the result is a curve of utility against ε, which a data owner reads at the ε its policy sets.
  - The points lie on a geometric grid, because the noise standard deviation per cell falls roughly as a power of ε (log-log slope between −0.93 and
    −0.62 per doubling for ε from 0.25 to 32; Skellam, Release 1, computed with `noise_scales`), so equal ratios of ε give comparable steps in noise;
    the grid doubles from ε = 1, and 5 and 10 are kept only to compare with the earlier results.
  - Lower end [T]: halving stops at the first ε where the val macro-F1 is not distinguishable by R1 from that of the same classifier trained on the
    same synthetic rows with permuted labels (chance level measured, not assumed).
  - Upper end [T]: doubling stops at the first ε where it is not distinguishable from the noise-free release of the same arm (MGs-nodp for the pooled
    encoding, its phase-0 counterpart otherwise).
  - Where two adjacent points differ by more than R1, the geometric midpoint is added, until each midpoint lies within one standard error of the
    interpolation, so the doubling step does not shape the curve.
- (b) *δ [Q, T]:* the mechanism is defined by its noise; δ only enters the conversion to (ε, δ).
  - The noise of each run is set for (ε, δ = 10⁻⁵) as before, so the runs stay comparable with the earlier results, and the report gives, for the same
    noise, ε as a function of δ down to the δ the sources require.
  - Finding: 1/N = 1/88,500 = 1.13×10⁻⁵, so δ = 10⁻⁵ = 0.885/N is of the order of 1/N. Dwork and Roth (Sec. 2.3, p. 18, after Definition 2.4, read)
    want δ below the inverse of every polynomial in the size of the database and call δ of the order of 1/‖x‖₁ "very dangerous", because it lets a
    mechanism release the full records of a few people; δ = 10⁻⁵ is of that order here, a limitation of every result so far.
  - The requirement is asymptotic and names no value for a fixed N, so the report gives, for the same noise, the curve of ε against δ from 10⁻⁵ down
    to 1/N² = 1.28×10⁻¹⁰, the next member of the family 1/N^k after the one the source rules out (ε at a smaller δ follows from the same formula,
    which is monotone in δ), and the thesis states the limitation.
- (c) *K [T]:* a sum of K independent Skellam variables of variance μ/K is Skellam with variance μ, and the summed count tables do not depend on how
  the rows are split, so the released tables have the same distribution for every K; checked by a unit test at K = 1, 5, 10 and 20 (exact tables equal
  bit for bit; the variance of the summed noise matches μ).
  - K changes only the bytes, the time and the honest-gateway assumption of (d), so it is not varied in the runs.
- (d) *Honest gateways [Q, T]:* not chosen: ε is reported for every number h = 1, ..., K of honest gateways (`eps_honest_curve`), and the threshold
  runs t ∈ {5, 3, 2} are reported as policy settings.
  - T_recon and `num_shares` [T, Q]: Bell et al. (2020, Sec. 3, Definition 3.1, p. 5, read; semi-honest setting, clients corrupted before the run)
    require that no honest client have T_recon or more corrupted neighbours, since these could pool the shares they hold and rebuild that client's
    secrets;
  - when every client shares with every other (the complete graph) this holds for every set of corrupted clients as long as T_recon exceeds their
    number (footnote, p. 5), and connectivity after dropouts (Definition 3.2, p. 6) holds trivially.
  - With K = 5 gateways, `num_shares` = 5 is that complete graph [T]; the sparse graphs of the paper only save communication, which does not limit 5
    gateways.
  - With the noise calibrated for t honest gateways the other K − t may collude, so T_recon ≥ K − t + 1 [T], which gives 4 for t = 2.
  - The server aborts when a client has fewer than T_recon neighbours left that send shares (p. 5), so at most `num_shares` − T_recon gateways may
    drop out: within K − t + 1 ≤ T_recon ≤ `num_shares`, T_recon trades resistance to collusion against tolerance of dropouts, a policy setting [Q]
    that the report tabulates for every value instead of choosing one.
  - The configured T_recon = 3 has no recorded basis (initial commit 252bd55; Flower's `SecAggPlusWorkflow` requires the value and has no default,
    flwr 1.39.0) and is one row of that table.
  - Neither value changes the summed tables (secure sum equal to the exact sum: max \|secure − exact\| = 0 in all 376 runs that log it), so neither
    can change a utility result.
- (e) *Dirichlet α, `min_client_size` [T]:* same argument as (c): the sums do not depend on the partition (the exact tables of 5 gateways equal those
  of a single holder, checked 2026-12-08; consistent with this, MGs-a0.1-eps5 and MGs-a10-eps5, seed 0, give the same test 0.3978 and val 0.4082);
  they matter only for the CVAE, which is outside this experiment.
- (f) *Data size and class sizes [Q]:* the class sizes in the data already span 1,000 to 60,000 rows (a factor of 60); the training rows of every
  class are subsampled by factors of 4 [T: at a fixed signal-to-noise ratio B_coarse ∝ √n and B_fine ∝ n, so a factor 4 moves the predicted B_coarse
  by one power of 2 and B_fine by two], until the result is not distinguishable from chance as in (a).
- (g) *Quota, splits, validation and test sizes [T]:* they serve measurement only; their size sets the precision, which enters the standard errors
  (C.2 (d)) and the paired bootstrap of R1, not the bias. Splitting by whole capture against by block of the same capture was measured: the largest
  class F1 difference is 0.004, within twice the largest seed standard deviation (0.009) (`split-check`, R.12)

**Evidence:** `models/marginal.py` (`noise_scales`, `eps_honest_curve`), `fl/mg_app.py`, `configs/default.yaml` (`secagg`), `results/runs.csv`
(`sa_max_abs_diff`), `results/summary.csv`, `results/reports/split_check.md`

[back to the row in the table](#row-c3)

#### C.4

**Numbers of the generator (2026-12-09).**

- (a) *B_fine and B_coarse [O; grid T]:* powers of 2, because the signal-to-noise ratio of a cell depends on n/B in a 1-way table and on n/B² in a
  2-way table, so a geometric grid gives comparable steps, and a factor 2 nests the equal-width fine grids.
  - B_coarse starts at 2 (the smallest value that splits an attribute); B_fine starts at B_coarse (a coarse bin is a union of fine bins).
  - Upper ends: the smallest power of 2 at or above √(n_max/σ₃) for B_coarse and n_max/σ₁ for B_fine, beyond which every cell, even of the largest
    class, has an expected count below one noise standard deviation;
  - σ_r is the noise standard deviation per cell of release r at that ε and ω, and n_max is read from Release 1 (the class total of the noisy table of
    a categorical attribute, which does not depend on B_fine), so the bound needs no other data and no extra ε.
  - At ε = 1, 5, 10 with the three O3.1 splits the unrounded bounds lie between 39 and 125 (B_coarse) and between 944 and 12,601 (B_fine), so the
    grids end at 64 or 128 and at 1,024 to 16,384; Release 2 reaches one noise standard deviation per cell at √(N/σ₂) = 16.4 for ε = 1 and ω = (0.3,
    0.1, 0.6).
  - These bounds assume an even spread and only limit the search from above: the O3.1 data already show fewer bins winning at ε = 10 and 20 (C.1 (6)),
    and only 23 % of the fine bins hold a row (C.1 (4)).
  - Range check: if the best or the chosen value lies at an end of a range, the range is extended by one power of 2, again until it does
    not.
  - Refinement: around the chosen value, B·3/4 and B·3/2 (the midpoints of the neighbouring intervals) are tried, and the step is halved again while
    the best mean changes by more than one standard error, so the factor 2 does not decide the result (the refinement is local, a limitation).
- (b) *Split ω [O; candidates T]:* every share above 0, because each release is needed.
  - Candidates:
    - the maximin split ω_r ∝ m_r/c_r², which equalises the signal-to-noise ratio of the three releases (m = (37, 666, 37) tables; c_r the expected
      count per cell: n_min/B_fine, N/B_coarse², n_min/B_coarse², with the class totals from Release 1 as in (a));
    - the coarsest simplex lattice with an interior point (step 1/3, the point (1/3, 1/3, 1/3));
    - and the three O3.1 splits, kept only to compare with the earlier choice.
  - The step is then halved around the best point while the best mean changes by more than one standard error.
  - In deployment ω must be fixed before Release 1, so H6 tests whether the best ω moves with n.
- (c) *Coarse cut points [T]:* equal-frequency quantiles of the noisy Release 1: for a fixed number of bins, equal frequency maximises the smallest
  expected count per bin, the same maximin criterion as (b); post-processing, no extra ε.
- (d) *Structure [O]:* the order-1 tree, order 2, class trees and class maps enter the same search under C.2 (d). `rare_limit` (5,000 rows) and
  `bins_rare` are dropped: the number of coarse bins of a class follows the bound of (a) with that class's total n_c from Release 1, as one more
  candidate.
- (e) *Root [O]:* {first attribute, attribute with the largest sum of noisy MI}; with exact tables every root gives the same distribution (a property
  of tree models), so the root matters only through the noise.
- (f) *Pseudo-count α [O]:* a geometric grid from 1 in factors of 10 both ways, extended by the range check and refined by halving the log step while
  the best mean changes by more than one standard error, so neither the start nor the factor decides the result (local, a limitation); ties go to the
  larger α (stronger smoothing, C.2 (d)).
- (g) *Numerical constants [T]:* the 10⁻³ added in the MI and in the within-bin weights, 10⁻⁹ and 10⁻¹², the 50 IPF iterations, the bisection
  tolerance and the grid of RDP orders are checked by changing each constant by a factor of 100 up and down: the tree, the tables and ε must not
  change in any reported digit;
- any grid of RDP orders gives a valid upper bound and a finer grid only lowers ε, checked against every integer order from 2 to 2,048.
- (h) *Sampling within a fine bin [T]:* all 13 numeric columns are integers (C.6 (e)), and when only the bin is known the maximum-entropy distribution
  is uniform over the integers of the bin; the current uniform draw on the log scale is run as a check.
- (i) *Hypotheses stated before running:*
  - H1 the chosen B_coarse does not decrease as ε grows (noise model; the 3-seed O3.1 point estimates already go against it, C.1 (6));
  - H2 the same for B_fine;
  - H3 the maximin split lies within one standard error of the best split;
  - H4 with the training rows subsampled (C.3 (f)) the chosen bins move down, B_coarse by one power of 2 and B_fine by two per factor 4;
  - H5 the reversal at high ε comes from the validation rows of NORMAL and BCF being taken from other captures: with those rows drawn again by block
    of the same capture (the procedure of `split-check`, R.12) and only B_coarse varied, the chosen B_coarse grows with ε;
  - H6 the best ω does not move with n by more than one standard error (needed for a fixed ω before Release 1);
  - H7 the rule that takes each B at its bound of (a) and the maximin ω, computed from Release 1 alone, lies within one standard error of the selected
    configuration.
  - A hypothesis the data do not support is reported as such, and a reversal left unexplained is reported as unexplained

**Evidence:** `models/marginal.py`, `models/marginal_bn.py`, `tune_marginal.py`, `configs/best_marginal.yaml`

[back to the row in the table](#row-c4)

#### C.5

**Classifier, synthetic rows, federated selection and the arms (2026-12-09).**

- (a) *RF settings [O]:* the number of trees doubles from 1; `max_features` on powers of 2 from 1 (random split variables) to d, the number of input
  columns of the arm (all columns, that is bagging); `min_samples_leaf` on powers of 2 from 1 (fully grown trees), extended by the range check; the
  depth stays unlimited because a leaf size of m rows already bounds a tree to at most n/m leaves, so it is not a second knob.
  - Chosen by the out-of-bag error on the synthetic rows with C.2 (d) (ties: fewer trees, larger leaves); no real row is used, so it costs no ε and
    fits the protocol (a data owner tunes its IDS on what it holds).
  - Run first on the current configurations (MGs-eps1, MGr-eps5, MGs-eps10); after the selection the settings are tuned again on the configuration
    each arm chose, and if they change, the selection is repeated once with them (reported).
- (b) *Synthetic rows per class [O]:* doubling until the out-of-bag error of the RF on the synthetic rows stops falling by more than one standard
  error, chosen by C.2 (d); no real row.
- (c) *Balanced classes [T]:* the test split is balanced and macro-F1 weighs the classes equally, so a balanced training prior matches the prior of
  the measurement.
- (d) *Fitness [T]:* the val macro-F1 of the RF trained on the synthetic rows: the metric of the test decision (R1), measured on rows disjoint from
  train.
- (e) *Federated selection [T]:* the validation split is partitioned over the gateways by the procedure of the training partition; for each candidate
  a gateway sends its confusion matrix, which is additive, so the noise-free sum equals the matrix of the pooled validation split exactly; the noise
  on the matrices is set so that its standard deviation on the macro-F1 is below one standard error.
  - The report gives the ε of the selection on the validation rows (disjoint from train, so parallel composition) and, for the training rows, the
    composition over the number of candidates, since each candidate needs its own releases: the ε reported so far leaves the search out.
  - Bounds for private selection were read: Liu and Talwar (Sec. 3.2, Theorem 3.2) show that when each run is ε₁-DP and the search stops after each
    run with a fixed probability γ, returning the best run is 3ε₁-DP;
  - Papernot and Steinke (Sec. 3.4) give Rényi-DP bounds when the number of runs is drawn from a truncated negative binomial distribution (Theorem 2;
    (2 + η)ε for pure DP in Corollary 3, whose geometric case η = 1 gives the 3ε of Liu and Talwar) or from a Poisson distribution (Theorem 6).
  - They hold only for repeated runs of one randomised candidate generator with a random number of runs, not for the range checks and refinements of
    C.4, which choose the next candidate from the earlier results;
  - the federated arm therefore reports the RDP composition over every candidate it ran (Mironov, Proposition 1, the rule the thesis already uses for
    the three releases, of which the later ones also depend on the earlier ones).
- (f) *Arms:* encoding {pooled as now, phase 0 (C.6)} × selection {on the pooled validation split as now, federated (e), the rule of C.4 H7 computed
  from Release 1 with no search}; every arm is decoded to raw units with the full category lists and scored by the same RF rule on the same real
  rows.
- (g) *Test once:* the configuration each arm chose is run once on test with the 18 seeds; differences between arms are judged by R1 of spec v1.3
  (paired bootstrap, seed standard deviation)

**Evidence:** `eval/utility.py` (`make_classifier`), `configs/default.yaml` (`eval`, `tune`), `tune_marginal.py`

[back to the row in the table](#row-c5)

#### C.6

**Phase 0: an encoding without any statistic of the data (2026-12-09).**

- (a) *Numeric ranges [S]:* from the field widths of the specifications; the data serve only as a check.
  - The time columns (`time_delta`, `irtt`, `time_since_first`) are differences of 64-bit timestamps counted in ticks of 10⁻⁶ s, so ±(2⁶⁴ − 1) ticks
    (pcapng, draft-ietf-opsawg-pcapng-06, Sec. 4.2 and 4.3; `if_tsresol` = 6 in all 362 capture files, all pcapng with one interface each, LinkType 1,
    SnapLen 262,144, checked 2026-12-08); `frame_length` 0 to 2³² − 1 (Original Packet Length, Sec. 4.3);
  - `tcp_segment_len` 0 to 65,495 (RFC 791 Sec. 3.1, 16-bit Total Length with a header of at least 20 bytes; RFC 9293 Sec. 3.1, Data Offset at least
    5); `calculated_window_size` 0 to 65,535 × 2¹⁴ (RFC 9293 Sec. 3.1; RFC 7323 Sec. 2.3, shift at most 14; Wireshark shifts the window by the scale
    and caps the shift at 14, `packet-tcp.c`); `keep_alive` 0 to 65,535 s (MQTT 3.1.1 and 5.0 Sec. 3.1.2.10);
  - the lengths of user name, password, will topic, will message and topic 0 to 65,535 (Sec. 1.5.3 and 3.1.3.2 to 3.1.3.5; MQTT 5.0 Sec. 1.5.4 and
    1.5.6, the same two-byte length; MQTT 3.1.1 Sec. 4.7.3 asks for a topic name of at least one character, but MQTT 5.0 Sec. 3.3.2.3.4 allows a topic
    name of length 0 with a topic alias, so the union starts at 0);
  - `msg_len` 0 to 268,435,455 (Sec. 2.2.3; MQTT 5.0 Sec. 1.5.5, at most four bytes).
  - Generated values are clipped to these ranges, never to the raw min and max.
- (b) *Scale [T]:* log(1 + x), and sign(x)·log(1 + \|x\|) for the signed time columns.
  - The value 0 and one unit must fall in different bins (a payload of 0 bytes is a pure ACK, a time difference of 0 is the same tick);
  - with equal bins this takes log₂(1 + U) bins on the log scale (16 for a 16-bit field, 64 for a 64-bit time, 128 for the signed range), U bins on
    the linear scale (65,495 to 1.8×10¹⁹, beyond every noise bound of C.4 (a)) and √U bins on a square-root scale (256 for a 16-bit field but 4.3×10⁹
    for a 64-bit time), so the log is the only one of the three that fits every column;
  - the fine bins are equal on this scale over the public range.
- (c) *Categories [S]:*
  - full enumerations of the union of MQTT 3.1.1 and 5.0, so that both versions are covered: control packet types 1 to 14 (MQTT 3.1.1 Sec. 2.2.1) and
    15 (AUTH, MQTT 5.0 Sec. 2.1.2, Table 2-1);
  - QoS and Will QoS {0, 1, 2} (value 3 forbidden: 3.1.1 Sec. 3.3.1.2 and 3.1.2.6, 5.0 Sec. 3.1.2.6);
  - requested QoS {0, 1, 2} (3.1.1 Sec. 3.8.3: a value other than 0, 1 or 2 makes the SUBSCRIBE malformed; 5.0 Sec. 3.8.3.1: the value 3 is a protocol
    error);
  - protocol {TCP, MQTT} by the scope;
  - OTHER for a value outside the specification (a malformed packet).
- (d) *is_na flags [S]:*
  - from the protocol semantics: a field present only in CONNECT, only when a CONNECT flag is set (user name Sec. 3.1.2.8, password 3.1.2.9, will
    topic and message 3.1.2.5), only in PUBLISH, or in every MQTT packet;
  - `irtt` only when the capture holds the SYN of the connection: Wireshark measures it from the most recent SYN without ACK to the first later packet
    with ACK set and SYN clear, and leaves it absent when no SYN was captured (`tcp.analysis.initial_rtt` in `packet-tcp.c`, read);
  - `time_since_first` counts from the first packet of the TCP conversation, so it does not depend on when the capture started;
  - expected to give the same 12 flags as now, checked by the code.
- (e) *Integer flag [S]:* lengths are whole octets and times whole ticks, so all 13 numeric columns are integers.
- (f) *Attribute set [S]:*
  - the 33 columns of the CSV files the authors published (their export settings; the TShark field of each column is listed in
    `tools/extract_normal_pcap.py` and checked by `check-extraction`), minus three kinds of column defined by the field, not by the data: (i) fields
    that place a packet within the capture file or the tool's session, so that the same packet gets another value in another capture, and the
    free-text summary:
    - `frame.number`,
    - `frame.time_epoch`,
    - `frame.time_relative` (from the first packet of the file),
    - `tcp.stream` (an index the tool gives each TCP conversation of the file) and `_ws.col.info` (text built from the other fields);
  - (ii) the host address `_ws.col.Source`, which identifies a device rather than describing its traffic (the export has no port or destination
    column; the display filter keeps only packets sent to the broker);
  - (iii) the earlier of the two columns of one TShark field exported twice, `frame.len` and `mqtt.conflag.cleansess` (the harmonised data keep the
    later titles, `frame_length_on_wire_2` and `clean_session_flag_2`; corrected 2026-12-09, C.7 (a)).
  - This leaves 25 columns, exactly the current ones; with the 12 is_na flags expected from (d) the phase-0 arm has the same 37 attributes as now.
  - The type of each column follows its specification: lengths, times, the window and the keep-alive are counts (13 numeric); the TCP flags and the
    MQTT flag bits are single bits (7 binary); the packet type, the three QoS fields and the protocol are enumerations (5 categorical).
  - `time_since_first` is not removed by (i) because it counts from the first packet of the TCP conversation (see (d)), and `time_delta` counts from
    the previous packet kept by the display filter, which is the same for every capture; so the G2 decision taken on data (C.1 (1)) and the public
    rule give the same result.
  - The code applies the rule to the column titles and stops if it gives a set other than these 25.
  - When a field occurs several times in one packet the first occurrence is used [T]: the Normal export holds only that one (`-E occurrence=f`), so it
    is the only value the two sources share; it affects at most 1.5769 % of the Attack cells of a column (`configs/feature_decisions.yaml`), and
    exporting every occurrence would need a new extraction, outside this design.
- (g) *Not used:* a DP release R0 of the ranges, because its budget share, grid and quantile levels would be new numbers without a source.
- (h) *Scope:* TCP/IP and MQTT only (MQTT 3.1.1 and 5.0). Every source of (a) to (f) was read in the original; MQTT 3.1.1 Sec. 3.8.3 and 4.7.3, MQTT
  5.0 and Wireshark's `packet-tcp.c` were read on 2026-12-09.
- (i) *Remaining limitations:* labels assumed at the gateways, one dataset, seeded noise, simulation on one machine, the researcher has seen the data
  and the earlier results.
- (j) *Cost:* one run (fit, sampling, RF, validation) took 2.1 s (B_fine 64), 2.1 s (1,024), 3.4 s (8,192) and 1.9 s (B_coarse 128) on this machine;
  the code counts the runs of the whole design before starting, and the count goes to the user for approval

**Evidence:** `data/preprocess.py`, `models/generate.py`, `results/manifests/feature_schema_6class.json`, `configs/feature_decisions.yaml`,
`tools/extract_normal_pcap.py` (read only), the 362 capture files (read only)

[back to the row in the table](#row-c6)

#### C.7

**Implementation of C.2 to C.6, decided before the selection runs (2026-12-09).**

- (a) *Correction of C.6 (f) (iii) [S]:* the harmonised data keep the later title of each field exported twice (`frame_length_on_wire_2`,
  `clean_session_flag_2`), so (iii) removes the earlier column; C.6 is corrected.
  - Every stage that runs configurations applies the rule to the authors' field list first and stops if the result differs from the 25 columns of
    `configs/feature_decisions.yaml` or from their CSV order (`check_attribute_rule`: 33 columns, 5 removed by (i), 1 by (ii), 2 by (iii), 25 kept, 12
    flags, 37 attributes).
  - Phase 0 orders its attributes as the pooled encoding does (numeric, binary, flags, categorical, each in CSV order), so the root "first attribute"
    of C.4 (e) is the same attribute in both arms.
- (b) *Measurement representation M [S, T]:* the 66 columns of `data/phase0.py`: the 13 numeric values in their units (0 where absent), the 7 binary
  fields, the 12 flags and one-hot codes over the full enumerations (17 + 5 + 5 + 5 + 2).
  - Phase 0 is decoded by a uniform draw over the integers of the fine bin (C.4 (h));
  - the pooled encoding by the same draw over the integers of the raw interval of its standardised bin (a bin without an integer gives its rounded
    midpoint), clipped to the train raw min and max, with dead categories replaced by a uniform draw over the live ones, as `postprocess` does: the
    pooled arm keeps its pooled statistics, which is what the comparison measures.
- (c) *Coordinate search [C]:* from the configuration of the rule of H7, computed with the mean over the 18 seeds of the class sizes read from Release
  1, the coordinates are searched one at a time with the others fixed, in the order B_coarse, B_fine, ω, structure, fusion, root, α (`PARAMS`), and
  the cycle is repeated until no coordinate changes.
  - The bins come first because the maximin candidate of ω is computed from them; the order is a convention written now, and the pick-the-best choice
    and the rule are reported beside the chosen configuration (C.2 (d)); a coordinate search can stop at a local optimum (a limitation).
  - Fusion and root are searched for the tree only (the other structures have neither) and never without noise (with exact tables they change nothing,
    C.4 (e)).
- (d) *Caps [T]:* at most 3 cycles of a coordinate search (`CYCLES`), 8 extensions or halvings of one range (`GUARD`), 2²⁰ synthetic rows per class in
  the search of C.8, 2¹⁴ trees and a leaf of at most half the rows in the forest search (a leaf larger than half the rows leaves a tree with no
  split), and 8 doublings of the bootstrap resamples (from 1,000 when B is settled, from the settled B in a comparison).
  - They bound the computation and decide no value unless they are reached; every cap reached is reported with its search (guard hits,
    `cycle_cap_reached`, `caps`), and a result that reached one is read as "at least" or "not converged".
- (e) *Refinement [T]:* always around the chosen value (the one-standard-error choice), as C.4 (a) says, also for ω, where C.4 (b) wrote "the best
  point": the search returns the chosen point, so it refines there.
  - The first step is half the grid step: B at the arithmetic midpoints of the neighbouring grid values (B·3/4 and B·3/2 between powers of 2), rounded
    to integers, until no integer midpoint is left; ω at its simplex neighbours at h = 1/6, half the lattice step 1/3 (one share gives h to another; a
    point with a share at or below 0 is dropped); α at 10^±0.5 times the chosen value, half a decade.
  - Each halving goes on while the best mean gains more than one standard error. The split of the start configuration stays among the candidates of ω.
- (f) *Standard error and resamples [T, C]:* SE² = s²/S + SE_boot², with s the seed standard deviation (denominator S − 1) and SE_boot the standard
  deviation over the resamples of the seed-mean macro-F1, added as independent variances; the bootstrap is stratified (each class keeps its size), as
  the study's intervals are.
  - B doubles from 1,000 until the standard error and the 2.5 % and 97.5 % ends of the bootstrap distribution, rounded at the first significant digit
    of the standard error, stop changing;
  - it is settled once per split, on the first configuration scored, and then used for every configuration, so that all share the same resamples (C.2
    (d)); every R1 comparison doubles B again until the ends of its own interval stop changing at the first significant digit of its standard error,
    so each interval meets C.2 (f).
  - In the block view of H5 each seed has its own validation rows and its own resamples, shared by every configuration.
- (g) *Power and levels [C]:* each test comparison reports R1 at 5 %, the same decision at 1 % and 10 %, and the power of the two-sided paired t-test
  for the measured standardised effect; the report also gives the power for one seed standard deviation with 18 seeds and the seeds needed for 0.8 and
  0.9 (the code reproduces C.2 (e): 0.807, 0.781, 0.514 and 0.117 for 18, 17, 10 and 3 seeds; 18 and 24 seeds).
- (h) *Rule of H7 [T]:* the maximin split of C.4 (b) needs the expected counts c_r, hence the class sizes that only Release 1 gives, so it cannot fix
  ω₁ before Release 1.
  - The rule is therefore sequential.
  - Release 1 uses the noise of the equal split ω₁ = 1/3, the interior point of the coarsest lattice of C.4 (b), the only share that favours no
    release; it is made in two parts that compose as one release of 37 tables: first the 24 tables of flags and categories, from which the class sizes
    are read, then the 13 numeric tables at B_fine = n̂_max/σ₁ rounded up to a power of 2, the bound of C.4 (a).
  - The class sizes n̂ combine the class totals of the 24 noisy tables with weights inversely proportional to their noise variance (μ₁ times the
    number of values of the attribute), the minimum-variance unbiased combination of independent estimates, clipped at 0.
  - The rest of the budget goes to Releases 2 and 3 in the ratio ω₂/ω₃ = (m₂/m₃)(n_min/N)², the maximin split restricted to these two releases, which
    does not depend on B_coarse, scaled so that the composed ε equals the target; B_coarse = min(√(n̂_max/σ₃) rounded up to a power of 2, B_fine).
    Each seed computes the rule from its own Release 1.
  - The rule arm uses the tree with the first attribute as root, no fusion and α = 1, the start of the grid of C.4 (f), and is checked at α = 0.1 and
    10 at every point of the grid.
- (i) *Class maps [T]:* in the `class_maps` structure class c gets min(B_fine, √(n̂_c/σ₃) rounded up to a power of 2) coarse bins, with n̂_c from
  Release 1, in place of `rare_limit` and `bins_rare` (C.4 (d)); the other structures keep one B_coarse for every class.
- (j) *Federated selection [T]:* the noise is calibrated once per search, on its start configuration, and kept for the whole search: the largest μ
  with √(μ‖∇F1‖²/S) ≤ SE, both computed at the released matrices only.
  - It starts from the Popoviciu bound (the standard deviation of a score in [0, 1] is at most 0.5) with the largest gradient a matrix with the public
    class sizes can have, moves to μ = S·SE²/‖∇F1‖² at each release, and stops when the condition holds with less than a factor 2 to spare (the step
    of the geometric grids of C.4), with the bracket of C.8 (i);
  - at the guard, or when the standard error is 0 (every seed and resample gives the same score, as with a constant classifier, so no positive μ can
    hold), it stops on the largest μ that held, or on the Popoviciu μ if none held, never on μ = 0, and the search is reported as not calibrated
    (`calibrated`).
  - The standard error of this arm uses only released matrices: the seed variance less the known noise variance (delta method at the released matrix,
    μ‖∇F1‖²), and a parametric bootstrap of each released matrix (multinomial within each true class, class sizes public).
  - The gateways' matrices are simulated by the pooled matrix plus Skellam(μ) per cell, equal in distribution to the sum of K gateways that each add
    Skellam(μ/K) (C.3 (c)); negative cells are set to 0 after the sum (post-processing).
  - The ε of the validation rows composes by RDP every calibration release (one per distinct μ, 18 matrices each) and the 18 matrices of every other
    configuration of the search; a validation row adds 1 to one cell of each matrix.
  - The training ε of a search composes every distinct fit (variants that differ only in α, fusion or root reuse one fit), for all 18 seeds and for
    one seed.
- (k) *Forest [O, T]:* the out-of-bag macro-F1 on the synthetic rows with SE = seed standard deviation/√18 (the out-of-bag rows are each seed's own
  synthetic rows, so no row is shared to bootstrap); coordinates n_trees, max_features, min_leaf (`RF_PARAMS`; the synthetic rows per class moved to
  the main search, C.8), cycled as in (c); ties to fewer trees, fewer split variables and larger leaves.
  - The grids are those of C.5 (a), powers of 2, but the stop is the range check of C.4 (a) with the rule over every value visited, not the first
    doubling that does not raise the score by more than one SE: a code check on 3 seeds with few rows (not a result) showed that stop ending at one or
    two rows per class and a single tree, because the out-of-bag score of so few rows has a large SE, and the selection repeated with that forest fell
    to a constant classifier.
  - Trees take every power of 2 from 1 to twice the current value, all from one warm-started forest per seed (the doubling from 1 of C.5 (a) at the
    cost of one run), their top extended as C.8 (h) says;
  - min_leaf takes the power of 2 nearest the current value on the log scale (a tie goes up) and its two neighbours; a range is extended by one power
    of 2 at each end where the best or the chosen value lies, again until neither lies at an end, up to the caps of (d);
  - max_features takes 1, 2, 4, ..., 64 and d = 66, the columns of M. A point of the grid uses the settings tuned on the nearest current configuration
    on the log scale of ε (a tie goes to the larger ε).
  - After the selection at each point the forest is tuned again on each arm's choice; an arm whose settings change repeats its selection once with
    them (C.5 (a)), the federated arm calibrating its noise again and counting the releases of both rounds; both rounds are reported, and each arm
    then uses its own forest in the stops, on test and in the comparisons.
- (l) *Grid of ε:* as C.3 (a); at each point every arm of both encodings is judged, the grid grows while any arm has not reached its stop, and the
  midpoints run for at most 8 rounds (cap of (d)).
- (m) *Checks:*
  - the constants of C.4 (g) are moved at the central choice of each encoding nearest ε = 5, by 100 up and down, except the 50 raking iterations,
    moved ×100 and /10 because 50/100 is below one iteration;
  - constants of the fit must leave the tables, the tree and ε unchanged;
  - constants of the sampler (`FINE_PSEUDO`, `IPF_PSEUDO`, `IPF_FLOOR`, `IPF_ITERS`, `FUSED_ALPHA`) cannot change a release (unit test) and are judged
    by R1 on validation against the unmoved run.
  - The integer draw is compared with the earlier log-scale draw (C.4 (h)) for every arm at 1, 5 and 10.
  - The δ curve of C.3 (b) takes 10⁻⁵, 10⁻⁶, ..., 10⁻¹⁰ and 1/N² with N the training rows (1/N is above 10⁻⁵ and is left out).
  - The grid of RDP orders gave the same ε as every integer order from 2 to 2,048 at ε = 0.25, 1 and 10 with the equal split (difference 0, computed
    2026-12-09); a unit test keeps the difference below 10⁻³ ε.
- (n) *Execution:* `python -m ppfeddata.cli mg-select --stage {plan, measure, rf, pilot, select, hyp-n, hyp-block, test, checks, report}`; `plan`,
  `measure` and `report` start without approval, every other stage refuses to start without `--approve`.
  - Cache, state and the log `run.log` stay in `<work_dir>/mg_select/` (git-ignored); every evaluation is cached and the state is saved after each
    step, so a stage stopped midway resumes when the same command is run again; the outputs are `results/mg_select.json` and
    `results/reports/mg_select.md`.
- (o) *Cost, measured before approval:* median 42.9 s per configuration at 14,750 synthetic rows per class with the study's forest (C.8; 18 seeds, 4
  workers × 4 forest jobs; 8 configurations at the corners of the grids, `mg-select --stage measure`; 18.7 s at the study's 5,000 rows before C.8).
  - After the forest stage (`rf`, 2026-12-09, 74 forest runs, no cap reached: 256 trees, 8 split variables and leaves of 2 rows at ε 1; 512, 16 and 4
    at ε 5; 1,024, 8 and 2 at ε 10) the corners were timed again with the forest each ε's searches use: 83.1 s at ε 1 and 251.8 s at ε 5 (2 of the 4
    seed processes fitted in the memory free);
  - the forest of ε 10 needs 9.55 GB by the bound of C.8 (d) at 14,750 rows, more than the budget of 7.77 GB, so it was not run and the stages at ε 10
    waited for a decision (taken in C.9: forests fitted in chunks).
  - With the chunked forests of C.9 the forest stage chose the same settings, and the ten corners, timed again with all 4 seed processes (2026-12-09),
    took a median of 72.4 s at ε 1, 204.5 s at ε 5 and 246.9 s at ε 10.
  - `mg-select --stage plan` counts, per point of the grid and for both encodings, 120 to 134 configurations at the least and 5,368 to 5,608 at the
    most (the caps of (d)), that is 2.4 to 2.5 h and 108.0 to 109.9 h for ε up to 2, 7.3 h and 313.1 h for ε 4 and 5, and 8.9 to 9.2 h and 379.6 to
    384.6 h for ε 8 and above;
  - the grid has at least four points, and one forest search takes 11 runs at the least from the study's settings, 9 from settings already on the
    grids (the retune), 108 at the most.
  - The real counts are known only after the runs, so the point ε = 1 (`pilot`) runs first and the rest is projected from it before it is approved.
- (p) *Seen before the selection [limitation]:* the code was checked end to end on 3 seeds with 300 rows per class and 20 trees, and `measure` printed
  the validation macro-F1 of its configurations (8 with the study's forest, 8 with the forests of stage `rf`); neither is a result or enters the
  report, and the researcher has seen both (as in C.2 (c))

**Evidence:** `mg_select.py`, `data/phase0.py`, `models/marginal.py` (named constants, `class_totals`, `fit_codes` with `scales` and `fine_tables`),
`models/marginal_bn.py`, `cli.py` (`mg-select`), `tests/test_phase0.py`, `tests/test_mg_select.py`

[back to the row in the table](#row-c7)

#### C.8

**Synthetic rows per class chosen on validation, as the other numbers of kind O (user decision, 2026-12-09).**

- (a) *Why C.5 (b) is replaced [evidence]:* the out-of-bag score on the synthetic rows measures how well a forest learns the synthetic distribution,
  which keeps improving as more rows are drawn from it, and says nothing about the real rows.
  - In the code check of C.7 (p) (3 seeds, not a result) it rose by more than one standard error at every doubling from 128 to 131,072 rows per class,
    and the next forest ran out of the machine's memory (16 GB installed, 15.7 GB usable); with 18 seeds the standard error is smaller, so the search would run to the cap of
    2²⁰ rows per class (C.7 (d)), which this machine cannot train.
  - The researcher was offered three ways (validation, a fixed size, the out-of-bag score with a memory cap) and chose validation.
- (b) *Rule arm and start of the searches [T]:* `rule_rows`: the class totals read from Release 1 (a negative noisy total counts as 0), summed and
  divided by the number of classes; the rule arm computes it per seed from its own Release 1, and the searches start from it computed on the mean over
  the 18 seeds (C.7 (c)).
  - The balanced synthetic set (C.5 (c)) then has as many rows as the real training rows of all gateways, the rows the real-data baseline trains on,
    so the rule arm compares data of the same size; it is post-processing of Release 1 (no ε), and the rule arm still uses no validation row. On the
    public quota this gives 88,500/6 = 14,750 rows per class.
- (c) *Search [O]:* the rows are the last coordinate of the search of C.7 (c) (`PARAMS`, after α: the sampling follows the fit), scored as every
  configuration: on the pooled validation split in the central arm, on the noisy confusion matrices in the federated arm, whose releases count in its
  ε (C.7 (j)).
  - Grid:
    - factor 2, anchored on the current value (the start, 14,750, is no power of 2, and no nesting argument applies here as it does to the bins, C.4
      (a)), an odd value halved upwards and doubled back to the value it came from (7,375 → 3,688 → 7,375), so no configuration one row away from one
      already run is run again;
    - range check at both ends as in C.4 (a);
    - refinement at the midpoints around the chosen value while the best mean gains more than one standard error (C.7 (e)).
  - Ties (C.2 (d)): after fewer released cells, fewer rows (the rows change no release, and fewer rows cost less), then the earlier
    ties.
  - Variants that differ only in their rows reuse one fit (the noise of a seed is the same), so they add nothing to the training ε.
  - H4, H5 and H6 keep the rows of the central arm's choice, as its other settings (C.4 (i)).
  - The current configurations keep the study's 5,000 rows (`tune.syn_per_class`), so they are compared as the study ran them.
- (d) *Memory [T]:* before each run the code bounds the memory of one seed task: the process with the data loaded (measured), per synthetic row the
  codes, the decoded row and the forest's copy, and a forest of at most 2L − 1 nodes per tree, L bounded by the expected distinct rows of a bootstrap
  sample and by n/min_leaf, each node the size of a scikit-learn node record and k class values.
  - The limits that can change a result follow a memory budget recorded in the state at the first stage (`memory_budget_bytes`: the memory free then,
    less the process with the data loaded) and reused on every later stage and resume, so they do not depend on the memory free at the moment; the
    budget is printed in the report.
  - The rows stop at the smaller of 2²⁰ per class and the largest number whose task fits in the budget; a choice at that limit is reported with its
    cause (`guard_hits`) and read as "at least".
  - As many seeds run in parallel as fit in the memory free at the moment, at most the workers; the results do not depend on it (each seed has its own
    random state).
  - When memory is short, the idle seed processes left by the last parallel call (each holds the data) are ended first, and a single task runs in the
    main process, which holds the data already, so it needs only the part that depends on the configuration.
  - A task that fits in the budget but not in the memory free waits up to 30 minutes for memory, read every 30 s; after that the stage stops and
    resumes from the cache and the state when run again (the first `rf` run, 2026-12-09, stopped at a forest of 2,048 trees at ε 10, about 6.4 GB by
    the bound, which fits the budget of 7.77 GB but did not fit the memory free then).
- (e) *Forest [O]:* C.7 (k) still holds for trees, max_features and leaf size, at the rows of the configuration (the rule arm: the start value for the
  leaf limit). Their out-of-bag score also measures the fit to the synthetic distribution, not the transfer to real rows; C.5 (a) keeps it for them
  (no real row, no ε), a limitation reported with the results.
- (f) *Cost:* the counts and the time per configuration, measured again at 14,750 rows per class, are in C.7 (o).
- (g) *Reference for the rows [T] (user decision, 2026-12-09):* the current configurations keep the study's rows, so a difference between an arm and
  them mixes the method with the rows.
  - At ε = 1, 5 and 10 the current configuration is also run with the rows of the rule of (b), computed per seed from its own Release 1, and the same
    forest, once on validation and once on test (`current_refs`; one more configuration at each of these points).
  - R1 compares it with the current configuration as the study ran it (the effect of the rows alone), and every arm with both; for the rule arm the
    comparison at the rule's rows isolates the method, for the searched arms it holds the method and their own choice of rows.
  - The encodings are compared with each other within one arm (C.5 (f)), where both choose their rows the same way, so that comparison has no such
    mix.
- (h) *Trees [T]:* the forests of one seed for 1, 2, 4, ... trees are nested (one warm-started forest), so the out-of-bag score rises with the count
  and the best count sits at the top of the range by construction; the range check of C.7 (k) ("best at an end") then never stops, and in the code
  check (3 seeds, not a result) it doubled the trees until the memory ran out.
  - The top is now extended only while it is chosen or gains more than one standard error over the count below it, the stop that C.5 (b) wrote for the
    rows ("stops falling by more than one standard error"), applied to the warm-started grid of trees; the one-standard-error rule still picks over
    every count visited.
  - The trees also stopped at the most whose seed task fit in the memory budget of (d), reported (`caps`); C.9 withdraws this limit.
  - The `rf` stage keeps these caps in the state with the settings and the number of forest runs, and the report lists them for each ε.
  - Leaf size keeps the range check of C.7 (k) and the rows that of C.4 (a): their scores are not nested (in the same code check the validation score
    fell on both sides of the rule's rows).
- (i) *Noise calibration [T]:* in the same code check the calibration of C.7 (j) did not settle in the first round: the standard error measured at the
  released matrices falls as the noise grows, so the estimate μ = S·SE²/‖∇F1‖² jumped across the threshold at every release (eight releases
  alternating between 120 and 334 and between 24,909 and 37,126; 3 seeds, not a result) and the guard ended it as not calibrated.
  - Once a noise that held lies below one that failed, the next μ is now the geometric midpoint of that bracket, until its ends are less than a factor
    2 apart (the tolerance C.7 (j) already uses); the search keeps the noise that held at the lower end.
  - In both rounds of the code check every noise that held lay below every noise that failed, so the bracket contains the threshold; if a noisy
    release breaks that order, the bracket uses the largest noise that held and the smallest failed noise above it.
  - Before a bracket exists the estimate is used as before, and every release still counts in the ε of the validation rows.

**Evidence:** `mg_select.py` (`Gen.n_syn`, `rule_rows`, `current_refs`, `Search._rows_coord`, `choose`, `tune_rf`, `run_rf`, `report_md`,
`calibrate_mu`, `Runner.task_bytes`, `fits_budget`, `jobs_for`, `jobs_wait`, `max_rows`, `_end_idle_workers`), `cli.py` (`mg-select`),
`tests/test_mg_select.py`

[back to the row in the table](#row-c8)

#### C.9

**Forests fitted in chunks of trees, and the out-of-bag score over the rows with a vote (user decision, 2026-12-09).**

- (a) *Why [evidence]:* the trees' memory limit of C.8 (h) was evaluated at the rows of the configurations the forest search tunes (the current
  configurations, 5,000 rows per class), but each ε's forest also serves its searches, which start at the rule's 14,750 rows (C.8 (b)).
  - The first `rf` run chose 1,024 trees at ε 10 (out-of-bag macro-F1 0.5494 against 0.5484 at 512 trees; threshold of the one-standard-error rule
    0.5486); by the bound of C.8 (d) that forest needs 9.55 GB at 14,750 rows, above the recorded budget of 7.77 GB, so the rule arm, the start of the
    searches and the reference of C.8 (g) could not run at ε 10.
  - Capping the trees at the rule's rows instead would have replaced the choice of the rule by a limit of this machine (512 trees at ε 10, read "at
    least"). The researcher was offered both and chose the chunks.
- (b) *Chunked forest [T]:* `chunked_forest` fits the forest of scikit-learn by warm start, one chunk of trees at a time; after each chunk every new
  tree adds its class probabilities to the sums of the real rows predicted and of its out-of-bag rows, and is then dropped, so at most one chunk of
  fitted trees is held.
  - Tree i draws the seed it draws in the forest fitted at once (the warm start skips the seeds of the trees already made), and the sums run over the
    trees in the order scikit-learn uses with one job, so the labels, the probabilities and the out-of-bag decisions are those of scikit-learn bit for
    bit: checked on generated data by `tests/test_mg_select.py` (chunks of 1, 7, 16 and 40 trees, 1 and 2 threads) and on the cache of the first `rf`
    run (e).
  - With several threads scikit-learn adds the trees' probabilities in the order the threads finish, so its own probabilities are not bit-reproducible
    (on generated data with 4 threads they differed in the last digits while the labels agreed); the chunked forest adds them in tree order whatever
    the threads.
- (c) *Chunk size [T]:* the results do not depend on it (b), so memory alone sets it: the whole forest when all seed processes fit together in the
  recorded budget with it, otherwise the largest power of 2 below with which they fit, otherwise the same for one task, at least 1
  (`Runner.chunk_trees`).
  - The bound of C.8 (d) now counts the trees held at once and those being grown (a growing tree may hold up to twice its nodes while its arrays
    double), the out-of-bag sums and votes, the probability sums and the float32 copy of the real rows predicted, and the predictions in flight (at
    most two per forest job and the one being added, joblib's pre-dispatch).
  - A task fits the budget when it fits with one tree at a time, so the trees have no memory limit any more (the cap of (h) of C.8 is withdrawn; the
    cap of 2¹⁴ trees of C.7 remains), and the rows' limit of C.8 (d) follows the bound with one tree.
- (d) *Out-of-bag rows without a vote [evidence, fault fixed]:* scikit-learn 1.9.1, the version of the runs, gives a row that every tree drew into its
  bootstrap sample a probability of 0 for every class, not NaN; the code meant to leave such rows out (it kept only the rows with finite
  probabilities), so the first `rf` run scored them as class 0.
  - A row lies in one bootstrap sample with probability 1 − (1 − 1/n)ⁿ ≈ 1 − e⁻¹, so the expected share of rows without a vote is about 0.632^T for T
    trees: 63 % at 1 tree, 16 % at 4, 2.5 % at 8, 0.07 % at 16, about one row in 2 million at 32.
  - In the gate (e) the counts matched it (mean over the 18 seeds at 30,000 synthetic rows: 18,945, 4,801, 764 and 20 rows at 1, 4, 8 and 16 trees, at
    most 1 row at 32 and none at 64 or more), and the score of the first run was lower by 0.189 to 0.250 at 1 tree, 0.047 to 0.064 at 4, 0.008 to
    0.011 at 8 and at most 0.0004 at 16 (start of the search at the three ε).
  - The score now runs over the rows with at least one out-of-bag vote, as the code intended; the number of rows without a vote and scikit-learn's own
    score are kept beside it in the cache.
  - The chosen counts (256 to 1,024 trees) and the scoring of max_features and leaf size (256 trees or more) expect no row without a vote, so their
    scores do not change;
  - at the chosen settings of every ε the counts of 32 trees or fewer lay at least 0.0134 below the threshold of the one-standard-error rule in the
    first `rf` run (ε 5, 32 trees, where the fault moves the score by at most one row), and the lower counts, which the fault moved more, lay further
    below (at least 0.059 at 8 trees and 0.305 at 1 tree), so the choices are not expected to change;
  - the rerun of (f) records the counts and shows whether they do.
- (e) *Gate [evidence]:* before any new run, seven runs of the first runs were repeated with chunks of 16 trees and 4 threads, nothing written to the
  cache: for each ε the first run of the trees of the `rf` search (1 to 256 trees at its start settings) and its first run of max_features (256 or 512
  trees), and one validation run of `measure` (ε 1, 14,750 rows per class, the forest of ε 1: 256 trees, max_features 8, leaf 2).
  - Scikit-learn's own out-of-bag score equalled the cached value exactly for every seed and every tree count of the six out-of-bag runs, and the
    predicted labels of the 12,000 validation rows were the same for all 18 seeds (no row differed), although the first run predicted with 4 threads.
  - Replayed from the cache, the three searches of the first run gave the settings in the state.
- (f) *Rerun:*
  - the cache names carry the forest version (`FOREST_VERSION` = 2), so no result of the first runs is read;
  - the forest search (`rf`) ran again with the chunked forest (2026-12-09, 74 forest runs, 5,897 s, no cap) and chose the same settings by the same
    path at every ε (256 trees, 8 split variables and leaves of 2 rows at ε 1; 512, 16 and 4 at ε 5; 1,024, 8 and 2 at ε 10);
  - scikit-learn's own score equalled the first run's at all 195 tree counts of the 74 runs, rows without a vote occurred at 32 trees or fewer only
    (at most 1 row at 32), and with the score over the rows with a vote those counts still lay at least 0.0134 below the threshold (at 1 tree 0.086 to
    0.155 below, instead of 0.305 to 0.415).
  - The timing (`measure`) and the plan were measured again (C.7 (o)): every corner ran with all 4 seed processes, the corners of ε 10 included.

**Evidence:** `mg_select.py` (`chunked_forest`, `_seed_task`, `_oob`, `FOREST_VERSION`, `Runner._bytes`, `chunk_trees`, `var_bytes`, `fits_budget`,
`max_rows`, `tune_rf`), `cli.py` (`mg-select`), `tests/test_mg_select.py`

[back to the row in the table](#row-c9)

#### C.10

**Scope cut to the point ε = 1 (user decision, 2026-12-10).**

- (a) *Why [evidence]:* the thesis revision with these results is due within 1 to 1.5 days of 2026-12-10, and the design does not fit in that time.
  - At ε 1 the pooled encoding alone took 2 h 05 min for its rule, its two searches and its noise calibration (20:57 to 23:02; the central search ran
    133 configurations and reached the cap of 3 cycles, the federated search 108), against 2.4 to 2.5 h for the whole point, both encodings, at the
    least (C.7 (o)); the least of a grid of four points is 21.0 to 21.5 h, before H4 to H6, the checks and the writing.
- (b) *What runs [T]:*
  - the point ε = 1 in full, as designed in C.2 to C.9: both encodings;
  - for each, the three arms (central, federated, rule) with the forest retune of C.5 (a) and the repeated selection of an arm whose forest changes;
  - the stop references of C.3 (a) (each arm against its noise-free release and against the same forest on permuted labels);
  - then once on test the configurations of C.5 (g) at that point: the three arms and the two pick-the-best choices of each encoding, the current
    configuration with the study's rows and with the rule's rows (C.8 (g)), and, ε 1 being both the largest and the smallest point run, the noise-free
    reference and the chance level of every arm and of the current configuration with the study's rows.
  - No part of the point is shortened, and H3 and H7, which are judged per point, are judged at ε 1.
- (c) *What does not run:* the other points of the grid (doubling, halving, 5, 10 and the midpoints), H4 and H6 (subsampled rows), H5 (block view) and
  the checks of C.4 (g), (h); H1 and H2 (bins against ε) need at least two points and are not judged. They stay as decided before the runs, and can
  run later from the same state and cache.
- (d) *How the results are read [limitation]:* they answer the two questions of this phase at ε = 1 only; nothing is claimed for another ε, and
  whether the stops are met at ε 1 is reported as measured, not as the end of a grid. The report states this scope at its top.
- (e) *Bootstrap over whole streams [C], decided before the test runs:* every test verdict is repeated with the bootstrap that draws whole TCP streams
  inside their class, as the study does for every conclusion (12.3), at the number of resamples the row bootstrap settled, and a verdict that changes
  is marked †; packets of one stream are correlated, so the interval over rows alone is too narrow.
  - The comparisons on validation and the standard errors that steer the selection keep the row bootstrap of C.2 (d) (C.10 changes nothing in the
    selection, which has run); their intervals are too narrow by the same correlation (a limitation).

**Evidence:** `mg_select.py` (`points_run`, `run_test`, `StreamBoot`, `compare`, `report`, `report_md`, the stream of every row in the data), `cli.py`
(`mg-select`), `tests/test_mg_select.py`

[back to the row in the table](#row-c10)

#### C.11

**Bootstrap resamples drawn and summed in blocks: the same numbers in bounded memory (2026-12-10).**

- (a) *Why [evidence]:* the first run of `report` stopped at its first comparison on test.
  - The resamples of the row bootstrap had doubled to B = 64,000 on the 30,000 test rows, and converting them to float32 at once asked for 7.15 GiB
    (numpy `_ArrayMemoryError`, shape (30000, 64000)) on a machine with 15.73 GB of memory, 6.15 GB of it free.
  - The draw itself held an int64 array of the rows of one class times B, and the stream bootstrap expanded its multiplicities from the 20,485 streams
    to the 30,000 rows. No result was written, and the test runs stayed in the cache.
- (b) *What changes [T]:* the resamples are drawn in blocks of B_START = 1,000 for each class.
  - This consumes the generator in the same order, so it gives the same numbers as one draw of all B. They are kept as uint8 up to 2 GiB
    (`BOOT_BYTES`); beyond that, only the generator state at the start of each block is kept, and the block is drawn again where it is used. The
    confusion matrices are summed block by block.
  - The stream bootstrap keeps one multiplicity per stream and sums the rows of a stream before weighing them, and the row and stream resamples are no
    longer held in memory at the same time.
  - Every sum is a whole number below 2²⁴, which float32 holds exactly, so no value changes.
- (c) *Check [evidence]:* on the 30,000 test rows, with the cached test predictions of one configuration (18 seeds), the old and the new code give the
  same macro-F1 for every seed and resample at B = 8,000, for the rows and for the streams; a unit test compares the blocks with one draw, kept and
  drawn again.
  - At B = 64,000 the new code keeps the resamples (peak 2.27 GiB for the rows and 1.71 GiB for the streams; 72 s and 49 s to draw them, 48 s and 34 s
    to score the 18 seeds).
  - At B = 128,000 it draws them again (peak 0.48 GiB; 139 s and 95 s to draw, 259 s and 188 s to score).
  - The selection, the stops and every number already in the state are unchanged.

**Evidence:** `mg_select.py` (`BOOT_BYTES`, `Boot`, `StreamBoot`, `Runner.FB`, `_with_streams`), `tests/test_mg_select.py`

[back to the row in the table](#row-c11)

#### C.12

**The test runs use the settings as stored in the state, with 8 decimals (2026-12-10).**

- (a) *What happened [evidence]:* the state is written through `to_jsonable`, which rounds every float to 8 decimals, while the searches evaluated
  their candidates with the shares of ω and the value of α_smooth at 10 significant digits; `test` and `report` read the settings from the state.
  - For the chosen settings of PO-fed, P0-central and P0-fed, and for the pick-the-best settings of PO-central, P0-central and P0-fed, the stored
    values differ from the searched ones in the 9th or 10th decimal (for example ω₁ = 0.33353668 against 0.3335366816), so the cache holds them as
    other configurations.
  - The difference changes the noise scales by less than 10⁻⁸ of their value, yet it moves some rounded noisy counts, so the releases and the
    synthetic rows differ.
  - On validation (12,000 rows, 18 seeds, 216,000 predictions) the stored and the searched versions differ in 2,399 predictions for PO-fed, 10,176 for
    P0-central and 589 for P0-fed.
  - The chosen PO-central gives the same predictions in both versions, and the rule arms store no rounded share.
- (b) *How it is read [evidence]:* the test runs of these settings are new draws of the same configurations on the same seeds, not the draws that the
  selection scored.
  - On the pooled validation rows, the stored versions of the three chosen settings score 0.3887, 0.3835 and 0.3783, against 0.3900, 0.3846 and 0.3786
    for the searched versions.
  - The paired differences are −0.0013, −0.0011 and −0.0004, with standard deviations over the seeds of 0.0044, 0.0032 and 0.0017, smaller than the
    standard errors that steered the selection (0.0042 to 0.0060).
  - All three are lower, which is what is expected when a draw picked among many was helped by its own noise; a new draw is free of that
    selection.
  - Every validation score that `report` gives for a configuration run on test is the score of the version run on test, so the validation and test
    columns describe the same releases. Nothing is run again.
- (c) *Later points [limitation]:* the code is left as it ran, so that the state and the cache of ε = 1 stay consistent; a later point of the grid
  would store the settings without rounding, so that the version tested is the version chosen.

**Evidence:** `mg_select.py` (`save_state`, `_gen_of`, `run_test`, `report`), `interpret.py` (`to_jsonable`)

[back to the row in the table](#row-c12)

#### C.13

**Results at ε = 1 (2026-12-10).**

- (a) *Runs [evidence]:* `pilot` ran 644 configurations (11,592 seed runs, 59,456 s), `test` 25 configurations (450 seed runs, 4,166 s), and `report`
  none; every number below is in `results/mg_select.json` and `results/reports/mg_select.md`, with the validation scores of C.12 (b) and the bootstrap
  of C.11.
- (b) *Validation:* the central selection chose 16 fine and 4 coarse bins for PO (validation macro-F1 0.3904, SE 0.0055) and 32 and 12 for P0 (0.3835,
  SE 0.0059); the federated selection chose 64 and 16 for PO, the bins of MGs-eps1 (0.3887, SE 0.0052), and 128 and 16 for P0 (0.3783, SE 0.0066); the
  rule of Release 1 set 2,048 and 64 in every seed (0.2478 for PO, 0.2765 for P0).
  - Three of the four searches stopped at the cap of three cycles (all but the federated search of PO), so their choices are read as the best found
    within the cap.
  - H3 fails in both encodings: the maximin split was never within one standard error of the best split of the central search.
  - H7 fails in both encodings: the rule scores 0.2478 and 0.2765 against the 0.3904 (SE 0.0055) and 0.3846 (SE 0.0060) with which the central
    selections chose (the searched versions, C.12).
  - Every arm is worse than its noise-free release and better than the same forest on permuted labels, on validation and on test, so neither stop of
    C.3 (a) is met at ε 1.
- (c) *Test [evidence]:* by the decision rule, no chosen configuration differs from MGs-eps1 (+0.0104 for PO-central, +0.0114 for PO-fed, +0.0030 for
  P0-central, −0.0016 for P0-fed).
  - The row intervals of the two PO arms exclude 0 ([+0.0070, +0.0137] and [+0.0097, +0.0130]), but both differences are below the seed standard
    deviation of 0.0180 that the rule requires.
  - P0 does not differ from PO (−0.0074 for the central selections, −0.0130 for the federated ones), and the federated selection does not differ from
    the central one (+0.0010 for PO, −0.0046 for P0).
  - The rule arms are worse than the central selections and than MGs-eps1 (−0.1001 to −0.1435), and P0-rule is better than PO-rule (+0.0331).
  - MGs-eps1 with the rows of the rule does not differ from MGs-eps1 with 5,000 rows per class (+0.0006). No verdict changes under the bootstrap over
    whole streams.
  - One comparison, PO-fed against MGs-eps1, reached the cap of the resamples (256,000): the ends of its interval still moved in the fourth decimal,
    and its verdict is the same at the 1 % and 10 % levels.
- (d) *Privacy of the selection [evidence]:* the federated selection spends ε 4.12 (PO) and 5.53 (P0) on the validation rows at δ = 10⁻⁵.
  - Composed over the distinct fits of each search, the training rows would spend ε 48.7 over the 18 seeds and 7.37 for one seed in the
    central search of PO, 42.0 and 6.63 in its federated search, 18.0 and 3.15 in the central search of P0, and 14.7 and 2.68 in its federated
    search;
  - this is what a deployment that ran the search on its gateways would spend beyond the ε of one fit.
- (e) *How it is read [limitation]:* at ε 1 the selections chose between 16 and 128 fine bins and between 4 and 16 coarse bins, the federated
  selection on the pooled encoding chose 64 and 16 itself, and none of the chosen configurations differs on test from MGs-eps1 under the decision
  rule.
  - The 64 and 16 of space (d) is therefore one member of a group of settings with no measured difference at this point, not a unique
    optimum.
  - The phase-0 encoding, which uses no statistic of the pooled data, scores within the seed spread of the pooled one (0.3749 and 0.3703 against
    0.3824 and 0.3833 on test).
  - With 18 seeds the power is 0.807 for an effect of one seed standard deviation and 0.053 to 0.733 for the measured differences between the chosen
    configurations and against MGs-eps1, so smaller real differences are not excluded.

**Evidence:** `results/mg_select.json`, `results/reports/mg_select.md`, `results/figures/mg_select_bins.png`

[back to the row in the table](#row-c13)

#### C.14

**Published results from search C of the literature search (2026-12-13, approved by the user).**

- (a) *Studies:* `configs/published_results.yaml` holds the studies that search C (`literature_search/`, one protocol written before screening;
  OpenAlex works citing the dataset paper, 2026-12-10) found to train or test on this dataset, each read in full: of 113 citing works after removing
  duplicates, 69 were excluded on title and abstract, 44 needed the full text, 32 were read and 14 use the dataset; with the dataset paper, 15 studies
  in 14 rows (Rudrakar et al. 2024 and 2025 report the same scores).
  - The 12 works whose full texts could not be read remain undecided and no score of theirs is quoted.
  - Dandapat & Mondal 2026, Swain et al. 2025 and Saiyed & Al-Anbagi 2023, named before without a score, were read in full and enter the table;
    KouhiRonaghi & Lashkari 2026, listed before from its abstract as evaluated on other data, uses this dataset merged with MQTTset. A test checks the
    counts of the YAML against the files of search C.
- (b) *Closest binary tasks:* those of the studies that train a binary classifier on this dataset alone and report its F1 without fixing the false
  positive rate; Dandapat & Mondal (normal / BCF, published 0.954; real data 0.888, MGs-eps10 0.857) and Otor et al. 2023 (normal / INVALID, published
  0.9588; 0.786, 0.728) join Parra & Bayas and Zhang et al.
- (c) *Re-run:* `compare-published` gives the same protocol measurement per seed as before; `aggregate` re-run: only section 9.13 changed in
  `final_report.md`

**Evidence:** `configs/published_results.yaml`, `src/ppfeddata/compare_published.py`, `tests/test_compare_published.py`,
`results/compare_published.json`, `results/reports/compare_published.md`, `results/reports/final_report.md`

[back to the row in the table](#row-c14)

#### C.15

**Noise against signal from what the runs recorded (2026-12-14, asked by the user).**

- (a) *Command:* `noise-signal` trains nothing and writes no ledger row.
  - For the DP-SGD routes (M1 at epsilon 1, 5 and 10, and the routes compared at each budget: M1o-t33-eps1, M3o-t28-eps5, M1o-t3-eps10) it reads the
    noise multiplier of every gateway, the batch, the clipping bound and the partition from the run specifications, and computes two lower bounds of
    the noise-to-signal ratio of one step: along one class, sigma / (B n_ck / n_k), and over the whole update, sigma sqrt(d) / B. With the calibration
    of the runs it recomputes the noise multiplier that M1-eps5 would need with 1, 3, 10 and 30 rounds.
  - For FedDP-Marginal (MGs-eps1, MGr-eps5, MGs-eps10) it computes the noise standard deviation per cell of each release and, on the pooled training
    split (the summed tables equal the pooled ones), the share of each class's records that sit in cells whose true count is below that standard
    deviation.
- (b) *Results:* at epsilon 1, one step of M1 carries for WILL a noise at least 3.03 times the largest signal of the class (median over gateways and
  seeds; INVALID 1.46, DELAYED 0.94), and a WILL batch holds 1.8 records (median); in MGs-eps1, 1.9 % of the WILL records sit in cells of Release 3
  below one noise standard deviation (31.8) and the median noise is 3.9 % of the count.
  - M1-eps5 needs a noise multiplier of 0.59 to 0.81 with one round and 0.89 to 1.88 with the 30 rounds run.
- (c) *Approximations:* the coarse bins and the tree are taken from the tables without noise; the DP-SGD ratios are lower bounds; the class weighting
  of M3o-t28 is not modelled. The numbers give the scale of the two noises; they do not test the cause separately

**Evidence:** `src/ppfeddata/noise_signal.py`, `tests/test_noise_signal.py`, `results/noise_signal.json`, `results/reports/noise_signal.md`

[back to the row in the table](#row-c15)

#### C.16

**The 11-class B3 run had overwritten the report and the partition figure of the main study (found 2026-12-16).**

- (a) *What happened [evidence]:* round R ran `b3` in 6 classes (R.3), then `b3 --label-mode 11class --skip-sanity` for extension A3 (R.6,
  `artifacts/_round_r/r4b_r5.sh`).
  - `fl/b3.write_b3_report` wrote `results/reports/b3_fl.md` and `results/figures/partition_alpha0.5_seed0.png` without the mode, so the 11-class run
    wrote last, and from the round R commit on the repository held the 11-class run under the names of the main study: title "(11class)", 11 sub-class
    columns, client sizes of seed 0 11,220 / 3,666 / 7,831 / 33,618 / 32,165.
  - The main partition of seed 0 (`data/partitions/alpha0.5_seed0.json`, the file named in the run specification of B3 seed 0) has 7,557 / 7,270 /
    4,810 / 28,757 / 40,106, the range 8.6 cites; the demo shows the same figure.
  - `fl_convergence.png` was not affected: it is drawn only with the sanity runs, which the 11-class run skipped.
- (b) *Fix:* the report and its figures take the suffix of the partition files (`fl/b3.mode_suffix`): the 6-class names stay, the 11-class ones end in
  `_11class` (`b3_fl_11class.md`, `partition_alpha0.5_seed0_11class.png`, and `fl_convergence_11class.png` if its sanity runs are ever made). New
  option `b3 --report-only` rewrites the report and its figures from the finished runs without starting a run or a sanity run.
- (c) *Regenerated without training:* the report reads only the ledger, the test predictions, the round logs, the partitions and
  `artifacts/b3_sanity_6class.json`; `b3 --report-only` and `b3 --label-mode 11class --report-only` rewrote both reports.
  - The 11-class report equals the committed one except its figure link, and its figure has the same pixels as the old one; the redrawn
    `fl_convergence.png` has the same pixels as the committed one, which is kept.
  - The 6-class report agrees with `results/summary.csv` (B3-TSTR-rf 0.3975 ± 0.0053, B0-rf 0.4477 ± 0.0005), the 11-class one with A3 in R.6
    (B3-TSTR-rf 0.249, B0-rf 0.336).
- (d) *Sanity results of round R, in a committed report for the first time:* one client against the centralised B2, validation loss 1.2757 against
  1.1853, a difference of 7.62 %, so the gate "< 5 %" of 8.5 FAILS (first study 1.7236 against 1.7862, 3.5 %).
  - Resume identical (largest weight difference 0, 20 log rows each, the same step counters).
  - IID against non-IID 1.2575 against 1.2344, non-IID better again; the IID control with 4 local epochs (281 effective steps, against 228 for non-IID
    and 140 for IID) ends at 1.1546, so the check `noniid_explained` passes as in 8.6.
  - Rows 8.5 and 8.6 keep the numbers of the first study; the cause of the 7.62 % was not examined

**Evidence:** `src/ppfeddata/fl/b3.py`, `src/ppfeddata/cli.py`, `tests/test_fl.py`, `results/reports/b3_fl.md`, `results/reports/b3_fl_11class.md`,
`results/figures/partition_alpha0.5_seed0.png`, `results/figures/partition_alpha0.5_seed0_11class.png`, `artifacts/b3_sanity_6class.json`

[back to the row in the table](#row-c16)

#### C.17

**Why the one-client check fails in round R (examined 2026-12-16, asked by the user).**

- (a) *Command:*
  - `b3-k1-check` retrains without Flower, with the hyper-parameters of B2 and 2 torch threads (as the Flower clients), three arms on seeds 0, 1 and
    2, 30 epochs each, and records the validation loss of B2 (final beta, fixed evaluation seed) after every epoch: `fl` runs `fl.core.local_train`
    round after round with a fresh Adam in every round, as B3-k1;
  - `fl_adam` keeps the same per-round seeds with one Adam for the whole run;
  - `b2` is `train_cvae` without early stopping.
  - The two runs of the check start from the same weights and take the same 10,380 steps with the same beta schedule.
  - The command writes no ledger row and no model, and continues from the arms already stored.
- (b) *Reproduction:* `fl` seed 0 ends at 1.2757, the recorded B3-k1. `b2` seed 0 with the default thread count of the machine (10) gives the recorded
  1.1853, and with 2 threads 1.1685: the thread count alone moves the value compared.
- (c) *Cause [evidence]:* the check compares the last round of B3-k1 with the best epoch that B2 restores, on one seed.
  - On seed 0 the best epoch of B2 is its last one, 5.3 % below the mean of its own last 10 epochs (1.2520), after a fall of 7.5 % from the epoch
    before, the largest change between two epochs after the warm-up.
  - Under one rule on both sides, seed 0 gives +2.4 % (mean of the last 10 epochs) and +2.6 % (best against best); over the three seeds `fl` against
    `b2` is +2.3 % (mean of the last 10 epochs), +3.7 % (best epoch) and +4.2 % (last epoch), all below 5 %.
  - The fresh Adam of every round alone moves the mean of the last 10 epochs by +1.4 % (seeds 0, 1, 2: +2.7, +0.6, +0.8 %); with one Adam the arm is
    +0.9 % from B2.
  - Over the last 10 epochs the curves move with a standard deviation of 0.021 to 0.054 (1.6 to 4.3 % of their mean), so one pair of values is
    compared with a gate of the same order; in the first study the same check gave -3.5 % (8.5).
- (d) *Decision (approved by the user):* the gate of 8.5 and its result FAIL stay as they are, since a threshold changed after the result would be
  fitted to it; the B3 report names the examination under the check. Rows 8.5 and 8.6 keep the numbers of the first study

**Evidence:** `src/ppfeddata/fl/k1_check.py`, `src/ppfeddata/fl/b3.py`, `src/ppfeddata/cli.py`, `tests/test_k1_check.py`, `results/b3_k1_check.json`,
`results/reports/b3_k1_check.md`, `results/reports/b3_fl.md`

[back to the row in the table](#row-c17)

#### C.18

**Live terminal demo in two languages (2026-12-18, asked by the user): a light way to see the framework work without running the
study.**

- (a) *Script:* `demo/live_demo.py` asks for English or Vietnamese, then shows a real run with its progress: data, client split, the CVAE route M3
  (DP-SGD at epsilon 5 and SecAgg+, plain decoder), FedDP-Marginal at epsilon 5 through SecAgg+ (MGs), and sampling from each of the two new models.
- (b) *Same code, separate outputs:* it calls `fl.run.run_fl` and `fl.mg_app.run` with seed 0 and writes only to `artifacts/_live_demo/`; no ledger
  row, report or trained model of the study changes.
- (c) *Scores:* the new models are not evaluated; the last step quotes `results/summary.csv` and says so.
- (d) The Streamlit demo stays in English (R.16).
- (e) `--wait N` goes on after N seconds instead of Enter. When a worker process of the simulation dies (seen once, in round 17 of M3), M3 continues
  from its last checkpoint and FedDP-Marginal runs its releases again, at most three attempts

[back to the row in the table](#row-c18)

#### C.19

**Interactive page of the study in one HTML file (2026-12-21, asked by the user): the framework animated and the results as charts, for a reader of
the repository who installs nothing.**

- (a) *Command:* `explorer` trains nothing and writes no ledger row. It reads the recorded runs, writes `results/explorer.json`, and puts it into the
  template `explorer_page.html` to give `docs/index.html`, which loads nothing from the network. `--render-only` rebuilds the page from the JSON.
- (b) *Animation:* the eight steps of FedDP-Marginal with seed 0 at epsilon 0.5, 1, 2, 5, 10 and 20 and without DP, on the MQTT message type: the true
  counts of every gateway from the partition, the noise each gateway drew (its recorded vector of Release 1 minus its counts), their sum, the tree of
  Release 2, the synthetic shares and the recall of the detector.
  - The masks of SecAgg+ are not recorded, so the page draws pairwise masks modulo 2³² of its own and says so.
- (c) *Charts:* the configurations of the framework at each epsilon and the CVAE route the README compares them with (epsilon 1, 5 and 10, and none);
  at the other budgets the page says that the CVAE was not run.
- (d) *Checks:* the command stops if macro-F1 recomputed from the saved test predictions differs from `summary.csv` by more than 10⁻⁶, or if a
  released table is not the sum of the vectors of the gateways.
- (e) *Limits:* the JSON holds aggregates only, no data row. The true counts and the noise of each gateway are shown although a deployment would never
  publish them; here the dataset is public and the gateways are simulated. The page states that synthetic data do not replace pooled real data, that a
  classifier still tells them apart, and that it shows no measured privacy gain.
- (f) `docs/.nojekyll` lets GitHub Pages serve the folder as it is, if it is turned on.
- (g) *Update (asked by the user):* `aggregate` ends by bringing the page up to date.
  - The JSON keeps a SHA-256 of the scores and of every run file behind the page; if it is unchanged nothing is built (about 1 s), otherwise the page
    is built again (about 20 s).
  - The scores come from `summary.csv` and the ledger, not from `results/scorecard.json`, which changes only when `scorecard` runs.
  - A trial ledger, another label mode or `--out-dir` leaves the page alone, and a failure (for example missing run folders) is a warning that keeps
    the old page.
- (h) *Look:*
  - one colour per thing on every figure (FedDP-Marginal, CVAE, noise, real data), checked for colour-blind readers;
  - flat by the user's choice (square corners, no shadow, no gradient), plum and orange in place of the first teal;
  - noise drawn in one way on the ε slider and in the gateways, as bars around a zero line with one square-root scale for every ε, in the sum as the
    yellow part between the noisy bar and the line of the true total, and masked tables as hatching;
  - the layout checked at six widths from 360 to 1920 pixels in both languages;
  - the Vietnamese version keeps the technical terms in English (noise, packet, class, masked table), as the user asked;
  - every number in the animation carries its name, and under the figure one cell (PUBLISH) is followed as a sum from the count, through the noise and
    the mask, to the total that the server gets, so that a reader does not have to guess;
  - an arrow marks that cell in the figure, and a click on any column (or the arrow keys) moves the arrow there and shows the sum of that cell, beside
    it (2026-12-22, asked by the user);
  - in the steps of the mask and of the sum the number line under the figure is a drawing of the ten pairs of gateways: the same block up at the
    gateway that adds the mask and down at the one that subtracts it, and in the sum the two meet and vanish;
  - in the chart of the scores the runs without noise stand in a column of their own with their values;
  - a second, still picture, `docs/pipeline.svg` (one per language, `explorer_svg.pipeline`), replaces the Mermaid diagram under "How it works": the
    five steps with the numbers of the text, only noisy and masked count tables between the gateways and the server, the real test packets on a way of
    their own;
  - its columns are the real shares of each class per gateway;
  - the diagrams of `docs/ARCHITECTURE.md` keep Mermaid with the colours of the page (2026-12-22, asked by the user);
  - the heading of the page names the purpose (an attack detector trained without sharing raw traffic), and an ε mark stands in the tab and before the
    name;
  - the attack classes show their full names of `configs/label_map.yaml`.
- (i) *Picture of the READMEs (asked by the user, 2026-12-21):*
  - an SVG that moves by CSS alone, since GitHub runs no script in a README;
  - it follows the same cell (SYN, PUBLISH, ε = 5) from the five counts to the noisy total, in both languages, and is drawn from
    `results/explorer.json` whenever the page is written, so it never shows older numbers than the page;
  - a reader who asked for reduced motion sees the last frame;
  - its heading says what happens and names the cell as an example, and the text before and after it in the READMEs leads into it and on to the
    sections below

**Evidence:** `src/ppfeddata/explorer.py`, `src/ppfeddata/explorer_page.html`, `src/ppfeddata/cli.py`, `src/ppfeddata/scorecard.py`,
`src/ppfeddata/interpret_report.py`, `tests/test_explorer.py`, `results/explorer.json`, `docs/index.html`, `docs/.nojekyll`,
`src/ppfeddata/explorer_svg.py`, `docs/how_it_works.svg`, `docs/how_it_works.vi.svg`

[back to the row in the table](#row-c19)

#### C.20

**The demo looks like the interactive page (2026-12-21, asked by the user).**

- (a) *Theme:* `.streamlit/config.toml` holds the two palettes of the page (light and dark, after the reader's system), square corners and the system
  fonts, so nothing is loaded from the network; real data are grey in the charts, as on the page; `st.success` and `st.info` are orange and plum
  tints, not green and blue, and an error stays red.
- (b) *Style sheet:* `demo/style.css` does what the theme has no option for: the plum band with the title, the list of pages as flat rows, figures
  under a rule that are never cut off, wide tables that scroll in their own box on a phone.
- (c) *Unchanged:* the pages, their texts and their numbers; the figures of `results/figures/` keep their colours, because the report uses them too.
- (d) *Check:* the five pages at 390, 768 and 1280 pixels in light and dark; a test keeps the colours equal to those of the page.
- (e) *Pictures:* three pages of the running demo are shown in `.streamlit/README.md`.
- (f) *Mark (2026-12-22, asked by the user):* the ε mark of the page, `docs/logo.svg`, stands before the name in both READMEs and in the demo, and in
  the tab of the demo

**Evidence:** `.streamlit/config.toml`, `.streamlit/README.md`, `.streamlit/page_1_data.png`, `.streamlit/page_3_recommendation.png`,
`.streamlit/page_4_samples_dark.png`, `demo/app.py`, `demo/style.css`, `docs/logo.svg`, `tests/test_demo.py`

[back to the row in the table](#row-c20)

#### C.21

**The long look-up sections of the READMEs fold (2026-12-22, asked by the user).**

- Glossary, Where to read what, Demo, Installation, Data, Running each phase, Reproducing the results, Repository layout and Reference run times are
  each a `<details>` whose summary is the heading, closed at the start; a click on the heading opens them.
- What a reader must see stays open: the introduction, At a glance, Quick start, How it works, Results and Limitations, and the short sections at the
  end.
- The headings stay Markdown headings, so the outline of GitHub, the links to a section, the generated blocks and `accept` work as before

[back to the row in the table](#row-c21)

#### C.22

**Texts brought in line with the code (2026-12-22, asked by the user).** No method and no number of the study changes.

- (a) *Status:* C.2 to C.9 were decided before the selection runs and were still `OPEN` although the selection at ε = 1 has run (C.13); they are now
  `DECIDED`, and the status names what did not run (C.10 (c)).
- (b) *The repository stands on its own:* a section number of the thesis in C.2 and a chapter number in the extraction table of search A are gone; the
  check of the thesis review of 2026-11-22, a page-by-page comparison with the thesis in Vietnamese only that no document named, is removed (its two
  findings in the code are R.13; the file stays in the git history).
- (c) *Commands:* USAGE no longer counts the commands (it said 41, there are 45); the list in the spec gets the six it lacked (`split-check`,
  `mg-select`, `compare-published`, `noise-signal`, `b3-k1-check`, `explorer`); the READMEs say that `tune-fedsgd` was not run in the study (O2.1), so
  the settings file it would write does not exist.
- (d) *Libraries:* `pillow` is now also newer on this machine than in the runs (11.3.0 → 13.0.0), besides `idna` and `click` (R.14); the lock keeps
  11.3.0.
- (e) *Interactive page:* the footer no longer names the data file and the packet counts; it says which figures come from one run and which from the
  three seeds, and gives the full name of all five attack classes (before, only BCF was explained, and the full names showed only under the mouse
  pointer, which a phone does not have).
- (f) *Small:* the two READMEs have the same number of lines again, and `accept` gives the run time of the test suite that the other documents give
  (about 15 minutes)

**Evidence:** `docs/SPEC_DEVIATIONS.md`, `docs/PP-FedData_Implementation_Spec.md`, `docs/USAGE.md` and their `.vi.md`, `README.md`, `README.vi.md`,
`AGENTS.md`, `literature_search/scripts/a_extract.py`, `literature_search/A_extraction.csv`, `src/ppfeddata/explorer_page.html`,
`src/ppfeddata/acceptance.py`, `docs/index.html`, `results/explorer.json`, `results/reports/dod_checklist.md`

[back to the row in the table](#row-c22)

#### C.23

**Tables that break at sensible places (2026-12-22, asked by the user).** Every table of the READMEs and of USAGE was rendered by GitHub's own
Markdown renderer and measured at the width of the page.

- (a) *Main result:* three columns instead of four; the share of the real-data reference stands in brackets behind each score, and the sentence above
  the table names the reference.
- (b) *Running each phase:* the command stands on a line of its own under the job instead of in a narrow column where it broke into three lines, and
  every output file on its own line; every command is still given in full.
- (c) *Candidates of R6:* the headings break before the unit or the comparison.
- (d) *Short labels* (no DP, the section numbers, the first column of At a glance, the names of the Glossary, a few cells of USAGE) are held together
  by non-breaking spaces and word joiners, never inside a command, which a reader copies. No number changes

**Evidence:** `src/ppfeddata/readme_gen.py`, `README.md`, `README.vi.md`, `docs/USAGE.md`, `docs/USAGE.vi.md`, `tests/test_demo.py`

[back to the row in the table](#row-c23)

#### C.24

**Report tables with whole values (2026-12-22, asked by the user).**

- (a) When a report is written, a mean ± std, an interval and a number with its unit get non-breaking spaces, in tables only (`keep_values_whole`).
  The names of the configurations stay plain text, because a reader copies them into `--only`; for the same reason the word joiners of C.23 are taken
  out of MGs-nodp and MGp-nodp in the Glossary of both READMEs.
- (b) The table of the recall of all classes leaves out the columns that are n/a in every row (the sub-classes, which only the side runs with 11
  classes have): 7 columns instead of 17.
- (c) Three tables with few rows and many columns are turned: the training side of A1, the direct classifier with distributed DP, and the macro-F1 of
  the sensitivity worlds. Checked cell by cell against the version before: apart from the n/a columns no value is lost and none changes

**Evidence:** `src/ppfeddata/eval/baselines.py`, `aggregate.py`, `interpret_report.py`, `recommend.py`, `sensitivity.py`,
`results/reports/final_report.md`, `recommend.md`, `sensitivity.md`, `README.md`, `README.vi.md`, `tests/test_aggregate.py`

[back to the row in the table](#row-c24)

#### C.25

**Documents and reports laid out for reading (2026-12-22, asked by the user).**

- (a) *Reports:* every generated report is written through `md_layout.py`.
  - A paragraph, list item or enumeration over 420 characters is split at its sentences, semicolons or lettered parts into short paragraphs and
    bullets; table values stay whole (C.24).
  - The reports whose commands need long runs were not run again: the same function was applied to the committed files, and a test checks that every
    report equals what the function writes.
- (b) *`recommend.md`:* the excluded configurations are grouped by reason, with the value that breaks the limit behind each.
- (c) *This log:* the table keeps the first sentence of a long decision; the full text and its evidence stand under the table, in a section with the
  code of the row.
- (d) *READMEs, architecture, usage, spec:* the same splits by hand-run script, with the same lines in both languages.
- (e) *Check:* in this log every text moved below a table was found again in full, and `recommend.md` still names every excluded configuration (a test).
  - In every other document and report the text without white space, bullets and line breaks is the same as before.
  - No number and no statement changes

**Evidence:** `src/ppfeddata/md_layout.py`, `src/ppfeddata/recommend.py`, `src/ppfeddata/readme_gen.py`, `src/ppfeddata/demo_lib.py`, every writer of
a report, `results/reports/`, the documents in Markdown, `tests/test_md_layout.py`

[back to the row in the table](#row-c25)

#### C.29

**FedDP-Marginal is in the epsilon check, and `accept` shows the failed checks of the phases (2026-12-23, asked by the user).**

- (a) *Epsilon:* F5 now also covers every FedDP-Marginal run with DP, 121 runs and 566 epsilons (the reported one, and the one with only some clients
  honest).
  - Skellam noise: the Rényi divergence is summed over the probabilities of the noise, not taken from the bound the runs are calibrated with.
  - Gaussian noise: the exact trade-off of the mechanism is solved, not the zCDP conversion.
  - No exact value is above the reported one. It is 0 to 12.1 % below for Skellam and 11.5 to 29.6 % below for Gaussian noise.
- (b) *Rule (own choice):* the reported epsilon of this generator is an upper bound, so F5 triggers only when the exact value is above it by more than
  0.1 %. A value below is on the safe side and is only shown. The rule for the CVAE does not change.
- (c) *What it does not cover:* 45 runs of MGd, MGl and MGb kept no noise scale. Theirs is calibrated again, so for them only the accounting is checked.
- (d) *Checklist:* `accept` has three more rows, and D3 now reads the streams from the rows themselves, not from the record of the split.
  - D11 names every failed check of the phase reports. It is PARTIAL while one fails, and FAIL if the log does not examine one.
  - D12 takes what each client sent minus its true counts: 94 runs, 10,578,650 values, variance 0.986 to 1.023 times the expected one, largest
    deviation 3.5 standard errors. An error of 2 to 6 % in the variance would be seen, depending on the release.
  - D13 applies the rule of each recorded search again to its validation scores: 26 of 26 give the recorded choice.
- (e) *Failed checks:* 6 of 33. Three were examined before (7.6, 8.6, C.17), three are examined here.
  - `val_loss_monotone_in_eps`: the mean validation loss is 5.81 at ε 5 and 5.97 at ε 10. One seed causes it (7.71 to 8.55); the other two fall (4.29 to
    4.18, 5.43 to 5.17). Three seeds do not settle the order.
  - `m2_f1_within_seed_std_of_b3`: TAug-MLP of M2 is 0.0216 above B3, seed std 0.0115, in all three seeds (+0.0102, +0.0296, +0.0251). Runs that differ
    only by noise of 1e-5 exist for seed 0, where they differ by up to 0.0161. Secure aggregation gives no reason for a gain: the cause is open.
  - `m3_f1_within_seed_std_of_m1`: 1 of 8 comparisons, TAug-RF of the variant outside epsilon, +0.0004 with a seed std of 0.0002.
- (f) *Origin of a number:* `trace 0.425 --grep MGr-eps5 TSTR-rf` lists every stored value that rounds to it, its place and the command that writes it.
  Without words, 0.425 alone matches about 200 stored values, so a match is no proof.
- (g) *Found on the way, not changed:* `robustness` stores its partitions of 10 and 20 clients under the file name of the main one, which is then drawn
  again from the seed. No number is wrong, but the file no longer holds the clients of those two runs; D12 draws them again.
- (h) *Limit:* these checks were written by the same hands as the study. They find a slip between two pieces of code, not a wrong idea that both share;
  that still needs a reader from outside.

**Evidence:** `src/ppfeddata/audit.py`, `src/ppfeddata/eval/dp_check.py`, `src/ppfeddata/interpret.py`, `interpret_report.py`, `acceptance.py`,
`cli.py` (`trace`), `tests/test_audit.py` (plants an error for every check), `results/interpretation.json`, `results/reports/dod_checklist.md`

[back to the row in the table](#row-c29)

#### C.31

**The labels stay by capture; the share of the rows sent by other hosts is measured (2026-12-23, decided by the user).**

- (a) *The difference:* for the authors only packets from 192.168.90.100, .101 and .102 are attacks (Alatram et al. 2023, section 4.1). The study follows
  the folders of the release, so what sensors, subscribers and the broker sent during an attack carries the attack class.
- (b) *Share:* 6,932 of 28,500 attack rows in train (24.3 %), 3,235 of 10,000 in validation (32.4 %) and 8,444 of 25,000 in test (33.8 %).
  - In the released attack CSV it is 3,009,038 of 14,044,596 TCP and MQTT rows (21.4 %), from 17.6 % in BCF to 70.5 % in SYN.
  - In SYN, the broker sent 542, 388 and 838 of these rows (train, validation, test), all of them to hosts that are not attack machines.
- (c) *Effect:* the saved test predictions were scored again without these rows. This is a diagnosis; nothing is chosen on it.
  - RF on real data: macro-F1 0.561 instead of 0.448. Trained with these rows relabelled NORMAL, it has 0.560 on the same test rows.
  - Rule of R1 on 61 comparisons: 50 keep their verdict, 11 change.
  - MGs-eps10 minus real data (TSTR, RF): +0.006, no effect, becomes -0.058, worse.
  - DP at ε 5 (MGr-eps5 minus MGs-nodp, TSTR): RF -0.017, worse, becomes +0.015, better; MLP -0.033, worse, becomes -0.006, no effect.
- (d) *Decision:* labels, models and recorded results stay as they are, and no experiment is run again. The choice is a limitation of the study.
- (e) *Not measured:* generators trained with labels by address, the 11-class mode, the membership attacks and the sensitivity worlds.
- (f) *Origin of the numbers:* scripts run by hand on the files of the last column, not a command of this repository. A second, separate count gives the
  same shares and the same RF scores.
- (g) *Content of the two SYN captures:* in SYN_DDoS-AD_1 all 96,659 packets of the attack machines are RST/ACK, none is a SYN.
  - In SYN_DoS_AD_1 they sent about 16,000 each of SYN, ACK, CONNECT, SUBSCRIBE and RST, the same mix as in Sub_DoS_AD_11, a capture of INVALID.
  - The files are used as released. Scores of SYN and INVALID, and confusions between the two, are read with this in mind.

**Evidence:** `data/interim/6class/{train,val,test}.parquet`, the released attack CSV, `artifacts/*/preds/test.npz`, `results/runs.csv`

[back to the row in the table](#row-c31)

#### C.34

**The simulated gateways are not configured after real ones; the memory their work needs is measured against real devices (2026-12-23, asked by the
user).**

- (a) *The simulated gateway:* a process with one CPU slot of a laptop and no memory limit. The dataset describes no gateway; five gateways and the
  Dirichlet split are choices of this study.
- (b) *Real devices*, read in the pages and data sheets linked here. This was not a systematic search.

| Device | Role in the source | CPU | RAM |
|---|---|---|---|
| Milesight UG65 | gateway with MQTT integration ([Milesight](https://www.milesight.com/iot/product/lorawan-gateway/ug65)) | 4 x Cortex-A53, 1.5 GHz | 512 MB |
| Siemens SIMATIC IOT2050 | IoT gateway; MQTT not named ([product page](https://www.siemens.com/en-us/products/simatic-industrial-computing/iot2050/), [manual, 1.2](https://cache.industry.siemens.com/dl/files/016/109779016/att_1018122/v2/iot2050_operating_instructions_en_en-US.pdf)) | TI AM6528 or AM6548, 1 GHz | 1 or 2 GB |
| Moxa UC-8100A-ME-T | IIoT gateway; MQTT not named ([data sheet, p. 2](https://moxa.com/getmedia/11085ce9-ac8b-4a2f-b7ea-0bc95ce9b820/moxa-uc-8100a-me-t-series-datasheet-v3.2.pdf)) | Cortex-A8, 1 GHz | 1 GB |
| MultiTech Conduit | gateway for industrial IoT; MQTT not named ([data sheet](https://multitech.com/wp-content/uploads/86002282.pdf)) | ARM9, 400 MHz | printed as "128X16 MB DDR" (256 MB if 128M x 16 bit) |
| Raspberry Pi 3 B+ | MQTT publisher and subscriber in the testbed of the dataset ([Table 3](https://doi.org/10.1016/j.comnet.2023.109809), [product page](https://www.raspberrypi.com/products/raspberry-pi-3-model-b-plus/)) | 4 x Cortex-A53, 1.4 GHz | 1 GB |

- (c) *Measured:* the work of one gateway in a process of its own, on one core, with only its own rows; then the largest gateway (69,578 rows) with a
  limit on the memory of the process.

| Work of one gateway | Peak memory | Completes with | Fails with |
|---|---|---|---|
| FedDP-Marginal with SecAgg+, whole run (MGr-eps5, 15 gateways of 3 seeds) | 239 to 314 MB | 512 MB | 256 MB |
| CVAE, one round (B3, largest gateway) | 299 to 301 MB | 512 MB | 256 MB |
| CVAE with DP-SGD, one round (M3o-t28-eps5, batch 512, layers 64 and 32, largest gateway) | 417 to 418 MB | 512 MB | 256 MB |
| CVAE with DP-SGD, one round (M1d-t18-eps1, batch 1024, layers 64 and 32, largest gateway) | 464 to 469 MB | 512 MB | 256 MB |
| CVAE with DP-SGD, one round (M1-eps5, batch 256, layers 256 and 128, largest gateway) | 632 to 635 MB | 1 GB | 512 MB |
| CVAE with DP-SGD, one round (M1o-t3-eps10, batch 1024, layers 128 and 64, largest gateway) | 661 to 694 MB | 1 GB | 512 MB |

- (d) *Reading:* the work fits in the memory of the devices with 1 GB or more. With 512 MB the runs without DP-SGD fit, and of those
  with DP-SGD only the two with the smaller network. With 256 MB none does as the code is.
  - The operating system and an MQTT broker need memory beside it, and are not in these numbers.
  - The hardware of a gateway changes time and memory, not the scores, so no run is repeated.
- (e) *Not modelled or measured:* the slower processor of a gateway, network delay, packet capture and feature extraction. The measurement ran under
  Windows on an x86 processor, not under Linux on ARM.
- (f) *Origin of the numbers:* scripts run by hand, not a command of this repository. The vectors of FedDP-Marginal equal those the gateways sent in the
  recorded runs.

**Evidence:** `src/ppfeddata/fl/mg_app.py`, `src/ppfeddata/fl/run.py` (client resources), `artifacts/MGr-eps5_*`, `artifacts/B3_1`, `artifacts/M1-eps5_1`,
`artifacts/M1d-t18-eps1_1`, `artifacts/M3o-t28-eps5_1`, `artifacts/M1o-t3-eps10_1`

[back to the row in the table](#row-c34)
