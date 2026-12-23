# `tests/` — pytest for every stage

```bash
python -m pytest -q
```

The whole suite takes about 15 minutes on a laptop CPU and needs no raw data: the tests build small synthetic datasets with the real column layout,
and a few read the committed results (`results/*.json`) to check that the reports and READMEs match them.

Some tests start real Flower simulations with Ray; on Windows a Ray worker can occasionally hang (the progress stops and the CPU stays idle): stop the
run and start it again. Run one file with `python -m pytest -q tests/test_marginal.py`.

| File | Covers |
|---|---|
| `test_config.py`, `test_seed.py` | config loading and hashing, deterministic seeding |
| `test_inventory.py`, `test_harmonize.py` | Phases 1-2: inventory, schema harmonisation, format audit |
| `test_extraction_check.py` | provenance of the raw data: CSV / PCAP name pairing, the Kaggle listing match, the column comparison, the sender of a packet and the display filter, the extra TShark options, the Normal extraction with the authors' settings against the first one, the report and the limitation |
| `test_split_sample.py`, `test_preprocess.py` | Phases 3-4: group split, streaming sampling, multi-value parsing, preprocessing |
| `test_leakage.py` | Phase 5: leakage checks on data with leakage planted on purpose |
| `test_eval.py` | Phase 6: metrics, protocols, bootstrap, fidelity, privacy, overhead, run ledger, Markdown tables |
| `test_models.py` | Phase 7: CVAE shapes, loss, generation, conditioning, reproducibility |
| `test_fl.py` | Phase 8: Dirichlet partition, FedAvg, checkpoint / resume through a real Flower simulation, B3 report names per label mode |
| `test_dp.py` | Phase 9: DP-SGD accounting and training, DP resume through Flower |
| `test_secagg.py`, `test_secagg_compact.py` | Phase 10: SecAgg+ correctness, hiding, dropout, compact uint16 / uint32 encodings |
| `test_experiment.py` | Phase 11: the experiment matrix, planning against the ledger, resume |
| `test_aggregate.py`, `test_interpret.py` | Phases 11-12: summary, figures, final report, interpretation rules R1-R6 and red flags |
| `test_demo.py`, `test_accept.py` | Phase 13: limitations, demo logic, generated README blocks and links, report links, acceptance checks |
| `test_audit.py` | SPEC_DEVIATIONS C.29: the exact epsilon of FedDP-Marginal and the rows D11-D13 of `accept`, each with a planted error it has to find; `trace` |
| `test_live_demo.py` | the live terminal demo: same messages in both languages, language menu, progress reader, timed pause, retry after a dead worker, outputs apart from the study |
| `test_explorer.py` | the interactive page: the committed page equals the template with the committed JSON, same texts in both languages, scores equal to the scorecard, shares and counts add up, no network request, a flat look (no rounded corner, shadow or gradient), the full names of the attack classes, the animated picture of the READMEs (drawn from the committed JSON, masks that cancel, moves by CSS alone, last frame without motion), bins and shares on toy columns, the update after `aggregate` (rebuilt once for new runs, old page kept on a failure, only for the recorded study) |
| `test_fed_classifier.py`, `test_mia.py` | follow-ups: the IDS trained by FL, federated SMOTE, sensitivity worlds (A2, A4, A5), membership attacks with model access |
| `test_fed_distributed.py` | the IDS trained by FL with distributed DP: per-sample clipping, the noise shares adding up to central DP-SGD, the epsilon spent, the comparison block |
| `test_scorecard.py`, `test_o1.py`, `test_taug_rare.py` | optimisation O0-O1: scorecard and Pareto front, DP residual statistics, TAugR |
| `test_dpfedsgd.py` | optimisation O2: DP-FedSGD with the noise split over the clients |
| `test_marginal.py`, `test_marginal_bn.py` | optimisation O3: FedDP-Marginal (accounting, tree, sampling) and its Bayesian-network option |
| `test_recommend.py` | optimisation O4: configurations per deployment requirement |
| `test_group_dp.py`, `test_ids_followup.py` | follow-up round P1-P2: group-level DP, honest-client threshold, IDS-side options, local augmentation, report section 9.11 |
| `test_compare_published.py` | section 9.13: the redrawn split, binary scoring of saved predictions, only studies read at the source in the table, no second-hand score, no claim that published scores are inflated |
| `test_split_check.py` | section 9.14: no capture shared by the group draw, one contiguous stretch per capture and no straddling stream in the block draw, the verdict read from the JSON |
| `test_k1_check.py` | SPEC_DEVIATIONS C.17: the curve statistics, the same-rule comparisons and the reproduction flags, the report on stored curves |
| `test_noise_signal.py` | SPEC_DEVIATIONS C.15: the DP-SGD ratios, the records in cells below one noise standard deviation, the class tables count every record once per table, the report |
| `test_mg_nodp.py` | round Q1: FedDP-Marginal without DP (exact sums, no epsilon), the plain Flower releases, the grid tap, the round report |
| `test_phase0.py` | selection experiment, phase 0: the attribute rule gives the 25 columns in CSV order (the later copy of a field exported twice), the public ranges from the field widths, integer fine bins without empty bins, the 66 columns of M, the codes-to-M round trip, the parsing of units and of values outside the specification |
| `test_mg_select.py` | selection experiment `mg-select`: the secure sum and its noise do not depend on the number of gateways, the grid of RDP orders against every integer order, the delta curve, T_recon, the constants of the sampler leave the releases unchanged, the one-standard-error rule and its tie order, R1, the stratified bootstrap, the delta method against finite differences, the federated scoring and its noise calibration,<br><br>the rule of H7 composing to the target, the maximin split, the coordinate search with its range check, refinement and guard, the counts of the plan, the forest fitted in chunks of trees against the forest fitted at once (labels and out-of-bag score bit for bit), the out-of-bag score over the rows with a vote, the chunk of trees set by the memory budget,<br><br>the points run without the grid of `select` and the test stage refusing without one, the scope line and the stop references of the report, the bootstrap over whole streams and the mark of a verdict it changes, the resamples drawn in blocks with the numbers of one draw, kept in memory or drawn again from saved generator states, the last sweep of a coordinate read from the search path,<br><br>the search paths in the report and the figure of the bins |
| `test_docs.py` | the folder READMEs, the architecture documents and `AGENTS.md` name only modules, files and commands that exist; links inside a document lead somewhere, and every full text of the deviation log has a link from its row and one back |
| `test_md_layout.py` | the layout of the reports: long paragraphs, lists and lettered parts are split, table values stay whole, no text is lost, the committed reports have the layout |
| `test_repo_hygiene.py` | no tracked file breaks the rules of `.githooks/pre-commit` (the hook itself is run on every tracked file), and the hook refuses data, run outputs, local files and files over 5 MB |
