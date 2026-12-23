# <img src="docs/logo.svg" width="24" alt=""> PP-FedData

**English** | [Tiếng Việt](README.vi.md)

[![Python ≥ 3.10](https://img.shields.io/badge/python-%E2%89%A5%203.10-blue)](pyproject.toml) [![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

Privacy-preserving synthetic data for federated learning (FL): IoT / MQTT gateways that cannot share their raw traffic build a synthetic dataset together, under differential privacy (DP) and secure aggregation, to train an intrusion-detection system (IDS) for MQTT DoS / DDoS attacks.

The method of the framework, **FedDP-Marginal**, rests on counting. Each gateway counts its own packets in tables, for example how many packets of each attack class carry each MQTT message type, and the tables of all gateways are added up in such a way that the server sees only the noisy totals. The picture follows one cell of one table:

[![Five gateways count their packets, add noise and a mask, and send the result; the masks cancel in the sum, so the server learns only the noisy total](docs/how_it_works.svg)](https://khanh1916.github.io/PP-FedData/)

*Counts and noise come from a recorded run; the masks are drawn for the picture, because a run does not record them.*

Every cell of every table is added up like this. The server then samples a synthetic dataset from the noisy tables, and the IDS is trained on it. The next section says how well that works, [How it works](#how-it-works) shows the whole path from raw packets to report, and the [interactive page](https://khanh1916.github.io/PP-FedData/) plays all eight steps of the method and shows the results for the ε you choose.

*Headings with a triangle open and close: select one to read its section.*

## At a glance

| | |
|---|---|
| **Problem** | An IDS needs labelled attack traffic from many gateways, but the raw packets are private and each gateway sees only some of the attack classes (non-IID data). |
| **Data** | DoS/DDoS-MQTT-IoT ([Alatram et al., 2023](https://doi.org/10.1016/j.comnet.2023.109809)): 39.0 M MQTT packet rows in use, six classes; the data are not redistributed here ([Data](#data)). |
| **Approach** | **FedDP-Marginal**: every gateway (FL client) counts its own packets into per-class tables and adds its share of DP noise; the tables are summed by secure aggregation (Flower SecAgg+), so the server sees only a noisy total. A synthetic dataset is sampled from it and trains the IDS (Random Forest, MLP). |
| **Baseline** | The design the spec started from: a label-conditional CVAE trained by FL with DP-SGD and/or SecAgg+ (M1, M2, M3). |
| **Main&nbsp;result** | An IDS trained on the synthetic data only reaches test macro-F1 0.37 / 0.43 / 0.43 at ε 1 / 5 / 10, against 0.18-0.28 for the CVAE with DP and 0.41 for the CVAE without DP, in 3 rounds and under 1 MB of traffic (report section 9.9b). Without DP FedDP-Marginal itself reaches 0.46, so DP costs it about 0.1 at ε 1 and up to 0.03 at ε 5 and 10 (section 9.12). |
| **Threat&nbsp;model** | Honest-but-curious aggregation server. ε protects one packet by default; options make it cover a whole TCP stream, or hold with a minimum number t of honest gateways (section 9.11). |
| **What&nbsp;you&nbsp;get** | The framework and its CLI, a full evaluation (utility, fidelity, membership attacks, cost), a configuration guide per deployment requirement (`recommend`), a generated report and a Streamlit demo. |
| **Novelty** | Marginal-based DP synthesis is not new (MST, AIM, FLAIM). This work adds exact distributed DP through a real secure-aggregation implementation, a comparison with a CVAE under the same FL / DP / SecAgg for MQTT intrusion detection, and the requirement-driven guide. |

Section numbers (9.x) point to the [final report](results/reports/final_report.md); Phases, rounds (O, P, Q1, R) and gates (G1-G4) are stages of the study's spec, listed in the [Glossary](#glossary).

## Quick start

```bash
git clone https://github.com/Khanh1916/PP-FedData.git
cd PP-FedData
python -m pip install -r requirements.txt
python -m pip install -e .
python -m pytest -q    # 10-15 minutes on a laptop CPU; needs no raw data
```

Every result can be read without the raw data: the [final report](results/reports/final_report.md), the [configuration guide](results/reports/recommend.md) and the figures in `results/figures/`. Re-running the study needs the dataset ([Data](#data)) and the full [Installation](#installation) steps. Step by step, by what you want to do: [docs/USAGE.md](docs/USAGE.md).

## How it works

![Five steps: the captures are prepared and split; five gateways send only noisy, masked count tables; the server adds them up and draws a synthetic dataset; a detector trained on it is tested on real packets; the runs feed the report](docs/pipeline.svg)

1. **Data preparation (Phases 1-5).** The raw packet exports are inventoried, harmonised, split into train / validation / test by capture group (test groups are never seen in training), sampled to class quotas and encoded. Six classes: NORMAL, BCF, DELAYED, SYN, INVALID, WILL; one row is one packet.
2. **Federation.** The train split is divided over 5 clients with a per-class Dirichlet (α = 0.5), so most clients miss some attack classes.
3. **Generation.** FedDP-Marginal runs three releases through Flower SecAgg+: per-class 1-way tables, all attribute pairs (from which the server builds a Chow-Liu tree), then the tree's tables. Each client adds a share of Skellam noise; the privacy budget is accounted exactly. The server samples a synthetic dataset from the noisy tables. The picture at the top of this page follows one cell of such a table.
4. **Evaluation.** An IDS trained on the synthetic data (TSTR) or on real + synthetic data (TAug) is tested on the real test split; fidelity, membership attacks and cost are measured; every choice is made on validation with 3 seeds.
5. **Analysis.** A run ledger feeds the report, the scorecard of all configurations and the per-requirement guide; the numbers in this README are generated from it.

The CVAE routes (B2, B3, M1-M3) go through the same steps 1, 2, 4 and 5. Diagrams of one run, the data flow and the code map: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Glossary

<details>
<summary>Names of the configurations, suffixes, metrics and stages of the study</summary>

| Name | Meaning |
|---|---|
| **B0, B1a, B1b** | references trained on real data: real only, with class weights, with SMOTE |
| **B2, B3** | CVAE trained centrally (B2) or by FedAvg over the non-IID clients (B3); no DP, no SecAgg |
| **M1, M2, M3** | B3 + DP-SGD at each client (M1), + SecAgg+ (M2), + both (M3). M1o / M3o: re-tuned at full scale; M3f: DP-FedSGD |
| **FedDP-&#8288;Marginal&nbsp;(MG)** | the framework's generator. MGs: Skellam noise split over the clients, summed by Flower SecAgg+. MGr: MGs + post-processing. MGd: Gaussian noise split (simulated). MGl: local DP, every client adds the full noise. MGb: Bayesian-network option |
| **MG-&#8288;eps1&nbsp;/&nbsp;5&nbsp;/&nbsp;10** | the framework's main configurations: MGs, or MGr where the search on validation kept the post-processing (round R: MGs-eps1, MGr-eps5, MGs-eps10) |
| **MGs-nodp,<br>MGp-nodp** | FedDP-Marginal without DP (round Q1): the same three releases through Flower SecAgg+ (MGs-nodp, the counterpart of M2) or in plain Flower rounds (MGp-nodp, of B3); they release the same data at different costs |
| <code>-&#8288;eps&lt;e&gt;</code>, **ε, δ** | DP budget per record, ε ∈ {1, 5, 10} (FedDP-Marginal also 0.5, 2, 20), δ = 1e-5 |
| <code>-&#8288;strm&lt;m&gt;</code><br><code>-&#8288;cap&lt;m&gt;</code><br><code>-&#8288;t&lt;t&gt;</code> | ε covers a whole TCP stream / capture (at most m rows per unit); noise calibrated for t honest clients |
| **TRTR, TSTR, TAug, TAugR** | train real; train synthetic; train real + synthetic; real + synthetic for the rare classes only. Always tested on the **real** test split |
| **macro-&#8288;F1, binary&nbsp;F1, rare&nbsp;recall** | mean F1 over the 6 classes (main metric); attack vs normal; mean recall of DELAYED, SYN, INVALID, WILL |
| **MIA, C2ST** | membership-inference attack AUC (0.5 = the attacker learns nothing); classifier test real vs synthetic (0.5 = indistinguishable) |
| **SecAgg+** | Flower's secure aggregation: the server obtains only the sum of the clients' vectors |
| **K, α, h, t** | number of clients (5); Dirichlet non-IID parameter (0.5); number of honest clients; number of honest clients the noise is calibrated for |
| **Phases&nbsp;0-13, O0-&#8288;O5, P1-&#8288;P2, Q1, R, G1-&#8288;G4** | stages of the spec, the optimisation round, the follow-up round, FedDP-Marginal without DP (Q1), the re-extraction of the Normal traffic and full re-run (R), the user's approval gates |

</details>

## Where to read what

<details>
<summary>Which document answers which question</summary>

| To... | Read |
|---|---|
| use the code step by step: read the results, the demo, choose a configuration, generate data, re-run, change settings, own data, troubleshooting | [docs/USAGE.md](docs/USAGE.md) |
| understand the design and the code | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), then the README of each folder ([src/ppfeddata](src/ppfeddata/README.md), [configs](configs/README.md), [results](results/README.md), [tests](tests/README.md), [tools](tools/README.md), [demo](demo/README.md)) |
| see every result and its interpretation | [results/reports/final_report.md](results/reports/final_report.md): 9.0 summary, 9.9b why FedDP-Marginal, 9.10b per requirement, 9.11 follow-up round, 9.12 FedDP-Marginal without DP |
| choose a configuration for a deployment | [results/reports/recommend.md](results/reports/recommend.md), the interactive page `results/reports/recommend.html` (download and open it), demo page 3 |
| see the framework at work and the results as charts | the [interactive page](https://khanh1916.github.io/PP-FedData/) (the file `docs/index.html`; downloaded, it also opens without a network): FedDP-Marginal step by step with the numbers of a recorded run, then the scores, the distributions and the errors of the detector for the epsilon and the class you choose; English and Vietnamese |
| know the rules the work follows | [docs/PP-FedData_Implementation_Spec.md](docs/PP-FedData_Implementation_Spec.md) |
| know why something differs from the spec, with the evidence | [docs/SPEC_DEVIATIONS.md](docs/SPEC_DEVIATIONS.md) |
| see how the statements about prior work were searched: protocol, records, screening, counts per stage | [literature_search/README.md](literature_search/README.md) |
| check where the raw data come from | [results/reports/data_provenance.md](results/reports/data_provenance.md), section "Where the data come from" below |
| re-run everything | Installation, Data, Running each phase, Reproducing the results (below) |

</details>

## Results and how to read them

The block below is written by `python -m ppfeddata.cli aggregate` from `results/interpretation.json`; do not edit it by hand. The full text, the intervals and the
method are in the [final report](results/reports/final_report.md), section 9; which configuration fits which deployment is in `results/reports/recommend.md` and on page 3 of the demo.

<!-- BEGIN GENERATED: results -->
*Generated by `ppfeddata aggregate` from `results/interpretation.json`: 231 runs, seeds 0, 1, 2, 30,000 real test rows from 11 capture groups. Scores are macro-F1 on the real test split (0 to 1, higher is better), mean over the seeds.*

### Main result

An IDS trained **only on synthetic data** (TSTR), the raw packets never leaving the gateways. In brackets: the share of the real-data reference (0.448).

| ε | FedDP-Marginal (the framework) | best CVAE with DP |
|---|---|---|
| 1 | **0.366** (82&nbsp;%) | 0.176 (39&nbsp;%) |
| 5 | **0.425** (95&nbsp;%) | 0.254 (57&nbsp;%) |
| 10 | **0.433** (97&nbsp;%) | 0.275 (61&nbsp;%) |
| no&nbsp;DP | **0.459** (102&nbsp;%) | 0.413 (92&nbsp;%, B3) |

FedDP-Marginal: 3 rounds, 0.16-0.18 MB per round. CVAE: 15-50 rounds, 14-126 MB in total.

### Short answers

| question | answer | report |
|---|---|---|
| **R1** Do synthetic rows added to real data help the IDS? | Hardly. RF: 2 of 13 generators help, by at most +0.001 (SMOTE +0.057). MLP: 9 of 13 generators help, by at most +0.038 (SMOTE +0.134). | 9.1 |
| **R2** Is the CVAE better than simple class balancing? | No. Worse than class weights and SMOTE in 6 of 6 comparisons (−0.118 to −0.047). | 9.2 |
| **R3** What does non-&#8288;IID federated training cost? | 6.1 % of TSTR macro-F1 (RF), centralised B2 against federated B3. | 9.3 |
| **R4** What does DP cost, and what does it bring? | CVAE: TSTR down by up to 0.232, and the membership attacks see nothing even without DP. FedDP-Marginal: −0.122 to −0.076 at ε 1, −0.033 to +0.012 at ε 5-10; the attack detects its tables without DP (AUC 0.573) and less with DP (0.515-0.539). | 9.4,&nbsp;9.12 |
| **R5** What does secure aggregation cost? | No loss in utility (0 of 8 comparisons worse). CVAE: 1.12x time, 1.52x bytes per parameter. FedDP-Marginal: 1.06x time, 1.39x bytes. | 9.5,&nbsp;9.12 |
| **R6** Which configuration? | Not decided by utility: every candidate's TAug macro-F1 lies in 0.4465-0.4489; the spec's rule picks M3-eps5 by a tie-break. Choose by deployment requirement with `recommend`. | 9.6,&nbsp;9.10b |

### How to read it

- **When the real data can be pooled**, synthetic data do not help: use class weights or SMOTE (B1a 0.496 / B1b 0.505 against 0.448 for real data only).
- **When the raw data must stay at the gateways**, FedDP-Marginal trains an IDS at 82-97 % of the real-data reference under DP, far above the CVAE.
- **Against training the IDS itself by FL** (no generator, MLP against MLP): level without DP (0.467 against 0.459; federated SMOTE 0.445); with distributed DP ε 1: 0.350 against 0.337 (level); ε 5: 0.369 against 0.425 (behind); ε 10: 0.389 against 0.433 (behind), with 2,593 rounds instead of 3.
- **Robustness:** 6 of 10 verdicts hold in all 5 sensitivity worlds (other test groups, rare-class quotas, a per-stream cap).
- **Red flags:** 1 of 5 raised (F2), investigated in section 9.7.

<details><summary>Full answers (section 9.0 of the report)</summary>

- **R1 - Does synthetic data improve the IDS?**
  - Short answer: RF: 2 of 13 generators pass, the best by +0.001 (SMOTE +0.057); MLP: 9 of 13 generators pass, the best by +0.038 (SMOTE +0.134).
  - Test macro-F1, real + synthetic minus real only: RF: 2 of 13 generators better, 10 no effect, 1 worse (delta -0.0012 to +0.0012); MLP: 9 of 13 generators better, 4 no effect, 0 worse (delta +0.0049 to +0.0378).
  - Recall of the rare classes (DELAYED/SYN/INVALID/WILL, RF) moves by at most 0.007 for any generator, against +0.070 to +0.096 (mean of the four) for the SMOTE / class-weight references.
  - Reference macro-F1 deltas: B1a +0.048 (RF), B1b +0.057 (RF), B1b +0.134 (MLP).
- **R2 - Is the CVAE better than the simple methods?** No. TAug with the CVAE (B2, B3) against class weights (B1a, RF) and SMOTE (B1b): 6 of 6 comparisons worse, 0 no effect, 0 better (macro-F1 delta -0.1177 to -0.0471; rare-class recall delta -0.167 to -0.068).
- **R3 - What does non-IID FL cost?** B2 minus B3 in test macro-F1: TSTR-RF +0.0257, TSTR-MLP +0.0129, TAug-RF +0.0001, TAug-MLP +0.0181. Relative loss in TSTR-RF: 6.1 %. Reported only; the spec sets no pass / fail threshold.
- **R4 - What does DP cost, and what does it bring?**
  - FedDP-Marginal, the framework's generator, against its own epsilon = infinity release (MGs-nodp): TSTR macro-F1 delta MG (distributed DP through SecAgg+) -0.122 to +0.012; MGl (local DP) -0.183 to -0.006 (10 of 12 comparisons worse); the TSTR-RF curve of MG over epsilon = 1, 5, 10 is monotone within noise and not flat (range 0.087 against seed std up to 0.018).
  - CVAE route (M1, plain decoder, against B3-plain, the epsilon = infinity point with the same decoder): TSTR macro-F1 delta -0.2317 to -0.1922 (6 of 6 comparisons worse), TAug delta -0.0307 to -0.0008 (1 of 6 no effect).
  - Over epsilon = 1, 5, 10 its TSTR-RF curve is monotone within noise and not flat (range 0.033 against seed std up to 0.033). Benefit: no empirical benefit is measurable.
  - MIA AUC is 0.488-0.494 at every epsilon including infinity (spread 0.006), it does approach 0.5 as epsilon shrinks, and the attack did not detect an over-fitted CVAE (AUC 0.510), so the positive control of the spec is not met for the CVAE. What DP brings is the formal guarantee (record level, see 9.8).
  - A second attack, with access to the released model (record fit under the model, calibrated by a reference model), passes its positive control (AUC 0.647 on the over-fitted CVAE against 0.510 for the attack on the synthetic data); against the federated models it gives B3 0.506, M1-eps10 0.497, M1-eps5 0.499, M1-eps1 0.502; it detects nothing (AUC < 0.55) in any of them.
  - For FedDP-Marginal a benefit is measured: the attack on its released tables detects the release without DP (calibrated AUC 0.573) and less those with DP (0.515-0.539; 9.12).
- **R5 - What does SecAgg cost?** Utility (M2 - B3 and M3 - M1-eps5, 8 comparisons): 7 no effect, 1 better, 0 worse (largest |delta| 0.0216); some differences pass the rule. Overhead: M2 / B3: 1.12x time per round, 1.52x bytes per parameter per round; M3-eps5 / M1-eps5: 1.02x time per round, 1.62x bytes per parameter per round.
- **R6 - Recommended configuration.**
  - Rule: MIA AUC <= 0.55, epsilon <= 5 when DP is used, time per round <= 3x plain FL (B3), then the highest TAug macro-F1 (RF).
  - Eligible: B3, M1-eps1, M1-eps5, M2, M3-eps5, MG-eps1, MG-eps5, MGl-eps1, MGl-eps5.
  - The literal rule picks B3; tied within noise: B3, M1-eps5, M2, M3-eps5; the tie is broken in favour of the stronger protection: **M3-eps5**.
  - DP configurations pass the filters, not utility or MIA: every candidate's TAug-RF macro-F1 lies in 0.4465-0.4489.
  - If a formal DP guarantee is required, the DP option the rule would pick without the overhead filter is M1-eps1 (tied: M1-eps1, M1-eps5, M3-eps5).
  - This is the rule of the spec, which ranks by TAug (every candidate within 0.4465-0.4489); ranked by TSTR, the metric that counts when the synthetic data replace the real data, the same rule picks **MG-eps5**.
  - The framework does not choose by this rule: it uses FedDP-Marginal and picks its configuration by deployment requirement (`recommend`, 9.10b).
- **Which configuration for which requirement?**
  - The framework answers with FedDP-Marginal, chosen per deployment requirement by `recommend` (9.10b): lab → MGp-nodp, cloud-aggregator → MGd-eps5, hidden-tables → MGs-nodp, consortium → MGr-t2-eps5, strict-privacy → MGs-t3-eps1, low-bandwidth → MGs-t3-eps10, rare-attacks → MGd-eps5, honest-majority → MGs-t3-eps10, gateway-dropout → MGr-t2-eps5, session-privacy → MGs-strm1-eps5, capture-privacy → MGr-cap50-eps5.
  - Within the spec's CVAE route, kept as the baseline (9.10): utility does not decide between M1, M2 and M3 (the TAug-RF macro-F1 of every candidate lies in 0.4471-0.4489); what each one protects and what it costs does (9.10).
  - **M2** if only the aggregation server must not see the updates (1.12x time per round, 1.52x bytes per parameter, utility: 3 of 4 comparisons with B3 show no effect; no epsilon);
  - **M1-eps1** if a formal guarantee on the released model or synthetic data is required (TSTR macro-F1 -58 to -49 % against epsilon = infinity, recall of the rare classes 0.05-0.06 against 0.32, 1.9x time per round);
  - **M3-eps5** if both are needed (on top of M1-eps5: 1.02x time, 1.62x bytes per parameter, 4 of 4 utility comparisons show no effect).
  - These are costs and guarantees, not a measured privacy benefit: the empirical attacks are at chance for every CVAE configuration (R4); FedDP-Marginal differs, the attack on its released tables detects the release without DP (calibrated AUC 0.573) and less those with DP (0.515-0.539; 9.12).
  - If the goal is only a detector, training it directly by FL is the alternative to all three (9.9).
- **Do the answers depend on the test groups, the rare-class quotas or the sampling?**
  - Extensions A4-s1, A4-s2, A5-cap20, A2-r10, A2-r200 re-ran the study from Phase 3 with one setting changed:
    - 6 of 10 comparisons (R1, synthetic-only against real data, DP cost) keep their verdict in every world;
    - those that change: real + synthetic (B3) minus real only (RF): R1 (main better, A4-s1 none, A4-s2 none, A5-cap20 none, A2-r10 none, A2-r200 better);
    - FedDP-Marginal eps 5 minus the CVAE without DP (B3), synthetic only (RF) (main better, A4-s1 better, A4-s2 better, A5-cap20 none, A2-r10 none, A2-r200 none);
    - synthetic only (B3) minus real only (MLP) (main better, A4-s1 better, A4-s2 none, A5-cap20 better, A2-r10 none, A2-r200 better);
    - FedDP-Marginal eps 5 minus the CVAE without DP (B3), synthetic only (MLP) (main better, A4-s1 better, A4-s2 better, A5-cap20 none, A2-r10 better, A2-r200 none).
  - Section 8c has the numbers; the choice of other datasets and client counts is not covered.
- **Why FedDP-Marginal and not the CVAE?**
  - Under DP the CVAE route stays far from its non-DP version even after re-tuning per epsilon at full scale (O1), while the federated DP marginal generator does not (TSTR macro-F1, test, mean over seeds: ε 1: MGs-eps1 0.366 against the CVAE route best on validation M1-eps1 0.176; ε 5: MGr-eps5 0.425 against the CVAE route best on validation M3o-eps5 0.254; ε 10: MGs-eps10 0.433 against the CVAE route best on validation M1o-eps10 0.275; B3, the CVAE without DP: 0.413; FedDP-Marginal without DP: 0.459).
  - It also sends three small rounds instead of tens of model rounds, and its noise can be split over the clients through secure aggregation, with the epsilon of the nominal mechanism accounted (secret noise assumed).
  - The framework therefore uses FedDP-Marginal; the CVAE stays as the baseline. Not an algorithmic novelty (FLAIM, MST, AIM); see 9.9b.
- **Why a CVAE at all?**
  - (The premise of the spec; since the optimisation round the CVAE is the baseline and the framework uses FedDP-Marginal, previous answer.)
  - R1 and R2 support the CVAE only in part as a way to improve the IDS (worse than class weights and SMOTE in 6 of 6 comparisons; generators better than real data only: RF 2 of 13, at most +0.001 against +0.057 for SMOTE, MLP 9 of 13, at most +0.038 against +0.134 for SMOTE).
  - The CVAE is the premise of the spec (a federated, label-conditional generator whose data balance the classes of the IDS), not the outcome of a comparison between generators, and this study is its test.
  - What is left of the case is the setting where raw data cannot be pooled, which TAug, B0 and B1 all need: there the synthetic data alone give RF 0.397 (B3), 0.392 (M2) against 0.448 for real data only, without pooling the raw data.
  - Tested after the main study: training the MLP itself by FedAvg on the same clients (no generator) reaches macro-F1 0.410 with class weights (the clients then share their class counts) and 0.326 without, against 0.413 for the CVAE route (synthetic data only, TSTR-MLP): the class-weighted federated MLP is not different from (inside the noise) it (delta -0.003), the plain one below it (delta -0.087).
  - Given the same protections (SecAgg numerics, DP at epsilon 1, 5, 10, both) and a little tuning on validation, the direct classifier is above the CVAE route with the same protection in 4 of 6 cases, not different in 2 and below in 0.
  - Federated SMOTE (each client oversamples its own rows with SMOTE, then FedAvg; no generator, no protection) reaches 0.445, above the CVAE route (0.413; delta +0.033).
  - Not tested: other generators than FedDP-Marginal (deep generators such as WGAN-GP, CTGAN, diffusion). See 9.9.
- **Follow-up round (9.11).**
  - On this data, epsilon for a whole TCP stream costs FedDP-Marginal 0.03-0.05 TSTR macro-F1, for a whole capture it falls to 0.09-0.18; calibrating the noise for 3 honest clients of 5 changes it by -0.005 to +0.016;
  - class-probability weights chosen on validation raise the TSTR of the IDS (MG-eps5 RF 0.427 → 0.428, MG-eps5 MLP 0.428 → 0.423); a client that adds FedDP-Marginal rows for the classes it lacks gains +0.042 macro-F1 on average (0.384 → 0.426, 13 of 15 client models better).
- **Without DP (round Q1, 9.12).**
  - FedDP-Marginal without DP reaches TSTR macro-F1 0.459 (against B3, the CVAE without DP: RF +0.044 better, MLP +0.046 better); DP costs it ε 1 -0.122 to -0.076; ε 5 -0.033 to -0.017; ε 10 -0.026 to +0.012 (worse in 5 of 6 comparisons, rule of R1);
  - SecAgg+ costs its releases 1.39x bytes and 1.06x time and nothing in utility (the same tables and synthetic data with and without it); the membership attack detects the tables released without DP (AUC 0.573 > 0.55) and less those with DP (0.515-0.539).
- **Red flags** (spec Phase 12): F1 (macro-F1 near 1.00, B0 included): not triggered; F2 (TSTR above TRTR): TRIGGERED, investigated: not above the class-balanced real reference; F3 (model copies training data): not triggered; F4 (large spread between seeds): not triggered; F5 (reported epsilon far from an independent recomputation): not triggered. Details in 9.7.

</details>

<details><summary>Candidate configurations of the recommendation rule (R6)</summary>

Macro-F1 of the RF classifier, mean over seeds:

| configuration | TAug<br>macro-F1 | TSTR<br>macro-F1 | MIA<br>AUC | epsilon<br>(max) | time per round<br>vs B3 | eligible |
|---|---|---|---|---|---|---|
| B2 | 0.4489 | 0.4232 | 0.493 | - | - | no |
| B3 | 0.4488 | 0.3975 | 0.493 | - | 1.00 | yes |
| M1-eps1 | 0.4476 | 0.1632 | 0.494 | 1.000 | 1.93 | yes |
| M1-eps5 | 0.4488 | 0.1855 | 0.491 | 4.999 | 1.93 | yes |
| M1-eps10 | 0.4471 | 0.1967 | 0.491 | 9.999 | 1.94 | no |
| M2 | 0.4482 | 0.3919 | 0.493 | - | 1.12 | yes |
| M3-eps5 | 0.4482 | 0.1834 | 0.491 | 4.999 | 1.96 | yes |
| MG-eps1 | 0.4467 | 0.3662 | 0.492 | 1.000 | - | yes |
| MG-eps5 | 0.4468 | 0.4248 | 0.490 | 5.000 | - | yes |
| MG-eps10 | 0.4486 | 0.4535 | 0.493 | 10.000 | - | no |
| MGl-eps1 | 0.4472 | 0.2672 | 0.491 | 1.000 | - | yes |
| MGl-eps5 | 0.4465 | 0.3967 | 0.491 | 5.000 | - | yes |
| MGl-eps10 | 0.4488 | 0.4354 | 0.494 | 10.000 | - | no |

For reference (trained and tested on real data): B0 real data only: RF 0.448, MLP 0.343; B1a class weights: RF 0.496; B1b SMOTE: RF 0.505, MLP 0.477.

</details>
<!-- END GENERATED: results -->

![Test macro-F1 of every configuration](results/figures/f1_by_config.png)

*Test macro-F1 of every configuration, mean ± std over three seeds (drawn by `aggregate`; bottom row: synthetic data only). The colour is the protection, not the generator: grey real data, blue a generator without protection (B2, B3), orange DP only (M1, MGl), green SecAgg only (M2), purple DP and SecAgg (M3, MG). The table above uses, for each configuration, the classifier chosen on validation, so its numbers can differ from a single panel.*

## Demo

<details>
<summary>The Streamlit app on the results, and a live training run in the terminal</summary>

There are two demos: one shows the finished study in the browser, the other trains live in the terminal.

**In the browser** (Streamlit; the interface is in English, like the report it quotes):

```bash
python -m ppfeddata.cli demo
```

1. Data overview and class distribution.
2. Tables and figures of the results.
3. FedDP-Marginal per deployment requirement first, then the utility - privacy - overhead trade-off; the spec's rule R6 and the CVAE route are in
   collapsed sections.
4. Sample generation: choose a configuration (FedDP-Marginal listed first), a class and a number of rows; download CSV.
5. Threat model of both generators and limitations.

What to know about it:

- It only reads the `results/` and `artifacts/` that the experiments produced, and samples from the trained generators (FedDP-Marginal or a CVAE)
  through the same code path as the evaluation. On a fresh clone, pages 2 and 4 show what to run first.
- DP configurations of the CVAE are sampled with the plain decoder only (the per-class residual noise is estimated on the whole train split, so it
  lies outside epsilon).
- No telemetry is sent (`.streamlit/config.toml`).

**In the terminal** (a live training run, in English or Vietnamese):

```bash
python demo/live_demo.py    # --lang en|vi, --only mg|cvae, --no-pause, --wait 10
```

- It trains for real with the code of the study (seed 0) and shows the progress: the CVAE route M3 round by round, then the three releases of
  FedDP-Marginal, both with DP and secure aggregation. After each training it shows synthetic packets from the model just trained.
- It writes only to `artifacts/_live_demo/`, so no result of the study changes. It does not evaluate the new models: the scores of the last step are
  the recorded ones of the study.
- It needs the processed data in `data/processed/` ([docs/USAGE.md](docs/USAGE.md), section 6, step 1).

Pages, their inputs and the options of the live run: [demo/README.md](demo/README.md).

</details>

## Installation

<details>
<summary>Requirements, commands, notes for Windows, library versions</summary>

Python ≥ 3.10 is required (the experiments ran on Python 3.13, Windows 11, CPU).

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install -e .
git config core.hooksPath .githooks   # once per clone: the pre-commit check that refuses data and run outputs
python -m ppfeddata.cli --help
python -m pytest -q
```

To get exactly the versions the results were produced with: `python -m pip install -r requirements-lock.txt` (the libraries of `requirements.txt` and everything they require, at the versions of the runs; the full `pip freeze` of that machine, unrelated packages included, is `results/repro/pip_freeze.txt`).

Flower simulates FL with **Ray** (`ray` is in `requirements.txt`; the `flwr[simulation]` extra does not install Ray on Windows with Python 3.13).

On Windows, Ray is experimental with Flower: it works here, but an actor died twice mid-run (SPEC_DEVIATIONS 8.1, 9.8), so a round that lacks a
client's reply stops at once and `run_fl` restarts from the checkpoint at most twice.

For PyTorch, if you need the CPU build: `python -m pip install torch --index-url https://download.pytorch.org/whl/cpu`.

### Library versions

<!-- BEGIN GENERATED: libraries -->
Python 3.13.5 on Windows 11. Versions installed when `ppfeddata aggregate` last wrote this block; the exact lock is `requirements-lock.txt` (the full `pip freeze` of the machine is `results/repro/pip_freeze.txt`).

| library | version |
|---|---|
| numpy | 2.3.2 |
| pandas | 2.3.1 |
| pyarrow | 25.0.1 |
| scikit-learn | 1.9.1 |
| scipy | 1.18.1 |
| imbalanced-learn | 0.14.2 |
| torch | 2.14.1 |
| flwr | 1.39.0 |
| opacus | 1.6.0 |
| ray | 2.59.0 |
| optuna | 5.0.0 |
| joblib | 1.6.0 |
| matplotlib | 3.10.5 |
| pyyaml | 6.0.3 |
| streamlit | 1.65.0 |
| pytest | 9.1.1 |
| psutil | 7.2.2 |
<!-- END GENERATED: libraries -->

</details>

## Data

<details>
<summary>Where to put the raw data, where they come from, how to cite them</summary>

The raw data (the DoS-DDoS-MQTT-IoT dataset: 39.0 million packet rows in use, about 12 GB of CSV) are **not in the repository**; the repository contains no data row at all (the processed data included). Put the path on your machine in `configs/local.yaml`
(not committed) or in the environment variable `PPFEDDATA_RAW_ROOT`:

```yaml
# configs/local.yaml
paths:
  raw_root: "D:/path/to/DoS-DDoS-MQTT-IoT_Dataset"
```

### Where the data come from

The dataset is DoS/DDoS-MQTT-IoT ([Alatram et al., Computer Networks, 2023](https://doi.org/10.1016/j.comnet.2023.109809)),
as released by its authors on Kaggle ([`alaaalatram/dosddos-mqtt-iot`](https://www.kaggle.com/datasets/alaaalatram/dosddos-mqtt-iot): 362 PCAP and 49 CSV files). Its rows have two origins, and
`python -m ppfeddata.cli check-extraction` verifies both ([results/reports/data_provenance.md](results/reports/data_provenance.md)):

- **Attack rows: the authors' own CSV, used as published** (48 captures; the 49th file is empty in the release). The attack data are
  therefore the published ones, unchanged.
- **Normal rows: extracted from the authors' PCAP with the authors' export settings**, because the release ships the Normal traffic only as PCAP (49
  captures).
  - `python -m ppfeddata.cli extract-normal` runs the extraction script `tools/extract_normal_pcap.py` ([tools/README.md](tools/README.md)) with the
    two settings that reproduce the authors' attack CSV: two-pass dissection and a display filter that keeps the packets sent to the broker.
  - The row filter of the study comes later (Phase 3) and is the same for both origins.

| Question | Answer of the check |
|---|---|
| Are the local files those of the release? | yes: 411 of 411 files have the path and the size listed by Kaggle (49 attack CSV, 313 attack PCAP, 49 Normal PCAP) |
| Does the extraction procedure give the authors' values? | on the 48 attack PCAP, with the two settings: the same frames as the authors' CSV in 48 of 48 captures (filter `ip.dst==192.168.80.49` in 47, `ip`, both directions, in SYN_DDoS-AD_1), the time gap in 100 % of the rows, iRTT in 99.99 %; 0.04 % of the rows still differ in some model column (half of them TCP retransmissions, which the authors' Wireshark and TShark 4.4.7 decode differently) |
| Is the Normal extraction complete? | yes: 24,955,877 rows, one per packet the filter keeps, checked in 49 of 49 captures against a full extraction of the same PCAP (every client packet sent to the broker kept, no packet of the broker, time gap measured to the previous kept packet in 100 % of the rows) |
| Is it reproducible? | yes: the extraction is deterministic; a full extraction of three captures was repeated byte for byte |

The first study (up to commit `a4c4601`) used a one-pass extraction of every Normal packet: 44 % of its Normal rows were packets sent by the
broker, which the attack CSV do not contain. Round R re-extracted the Normal traffic as above and re-ran the whole study; the first results
stay in the git history ([docs/SPEC_DEVIATIONS.md](docs/SPEC_DEVIATIONS.md), Phases 17 and 18).

The data are not redistributed here. If you use them, cite the dataset paper:

```bibtex
@article{alatram2023,
  title   = {{DoS/DDoS-MQTT-IoT}: A dataset for evaluating intrusions in {IoT} networks using the {MQTT} protocol},
  author  = {Alatram, Abdulmohsen and Sikos, Leslie F. and Johnstone, Michael and Szewczyk, Peter and Kang, James J.},
  journal = {Computer Networks},
  volume  = {231},
  pages   = {109809},
  year    = {2023},
  doi     = {10.1016/j.comnet.2023.109809}
}
```

Committed: `results/manifests/split_manifest_<mode>.json` (group ids, counts, hashes, library versions; no data row) and `results/manifests/feature_schema_<mode>.json` (encoding parameters, counts).
Not committed: `data/`, `artifacts/`, `results/*.csv`, `configs/local.yaml`.

</details>

## Running each phase

<details>
<summary>Command and output of every phase</summary>

Every command runs from the root of the repository. Every long process writes checkpoints and can be resumed (a finished run is skipped); `--no-resume` forces a re-run. There are two label modes: `6class`
(the default, used by every experiment) and `11class` (`--label-mode 11class`: data preparation only, no run of the matrix uses it).

| Phase | Job and command | Main output |
|---|---|---|
| 0 | check the environment<br>`python -m pytest -q` | |
| 1 | provenance of the raw data: the files against the Kaggle release, the Normal CSV against its PCAP, the extraction against the authors' CSV (needs TShark; about 1.5 h)<br>`python -m ppfeddata.cli check-extraction` | `results/data_provenance.json`<br>`results/reports/data_provenance.md` |
| 1 | round R: extract the Normal PCAP with the authors' export settings (two-pass, display filter on the packets sent to the broker; needs TShark; about 30 min)<br>`python -m ppfeddata.cli extract-normal` | `NormalData/CSV_Authors_Settings/` under `paths.raw_root` |
| 1 | inventory of the raw data<br>`python -m ppfeddata.cli inventory` | `data/inventory/*.csv` |
| 2 | harmonise the schema, audit the formats (Gate G1)<br>`python -m ppfeddata.cli harmonize` | `configs/feature_decisions.yaml`<br>`results/reports/g1_feature_review.md` |
| 3 | split by group, streaming sampling<br>`python -m ppfeddata.cli sample` | `data/interim/<mode>/`<br>`split_manifest_<mode>.json` in `results/manifests/` |
| 4 | preprocessing<br>`python -m ppfeddata.cli preprocess` | `data/processed/<mode>/`<br>(`train/val/test.npz`, `feature_schema.json`, `preprocessor.joblib`) |
| 5 | leakage checks (Gate G2)<br>`python -m ppfeddata.cli check` | `results/reports/leakage_report.md` |
| 6 | baselines B0, B1a, B1b (Gate G3)<br>`python -m ppfeddata.cli baseline` | `results/runs.csv`<br>`results/reports/g3_baseline.md` |
| 7 | tune the CVAE hyper-parameters (Optuna, resumable)<br>`python -m ppfeddata.cli tune` | `configs/best_cvae.yaml` |
| 7 | B2: centralised CVAE<br>`python -m ppfeddata.cli b2` | `results/reports/b2_cvae.md` |
| 7 | resource benchmark<br>`python -m ppfeddata.cli benchmark` | `results/reports/compute_budget.md` |
| 8 | B3: CVAE + non-IID FedAvg<br>`python -m ppfeddata.cli b3` | `results/reports/b3_fl.md`<br>(with `--label-mode 11class`: `b3_fl_11class.md`) |
| 9 | M1: + DP-SGD at the client<br>`python -m ppfeddata.cli m1` | `results/reports/m1_dp.md` |
| 9 | hyper-parameter search specific to DP<br>`python -m ppfeddata.cli tune-dp` | `artifacts/optuna_dp_eps5_<mode>.db` |
| 9 | run real FL for the best trials and pick the winner on validation (`<n>`: the number of trials of `tune-dp`)<br>`python -m ppfeddata.cli verify-dp --trials <n>` | `configs/best_cvae_dp.yaml` |
| 9 | M1 with the DP-specific hyper-parameters<br>`python -m ppfeddata.cli m1 --tuned` | `results/reports/m1_dp_tuned.md` |
| 10 | M2: + SecAgg+<br>`python -m ppfeddata.cli m2` | `results/runs.csv` |
| 10 | M3: DP + SecAgg+<br>`python -m ppfeddata.cli m3` | `results/runs.csv` |
| 10 | SecAgg checks on real data (T-SA1, T-SA2, T-SA3)<br>`python -m ppfeddata.cli secagg-check` | `artifacts/secagg_checks_<mode>.json` |
| 10 | SecAgg report<br>`python -m ppfeddata.cli secagg-report` | `results/reports/m2_m3_secagg.md` |
| 11 | one-seed trial of the whole matrix (Gate G4)<br>`python -m ppfeddata.cli run --stage trial` | `results/reports/g4_trial.md` |
| 11 | the full three seeds, only after reading `g4_trial.md`<br>`python -m ppfeddata.cli run --stage full --approve-g4` | `results/runs.csv` |
| 11-12 | aggregate and interpret<br>`python -m ppfeddata.cli aggregate` | `results/summary.csv`<br>`results/figures/*.png`<br>`results/reports/final_report.md`<br>`results/interpretation.json`<br>the generated blocks of the READMEs<br>the interactive page if its data changed |
| 13 | demo<br>`python -m ppfeddata.cli demo` | |
| 13 | reproducibility bundle<br>`python -m ppfeddata.cli package` | `results/repro/`<br>`feature_schema_<mode>.json` in `results/manifests/`<br>`requirements-lock.txt` |
| 13 | acceptance: check every item of the Definition of Done against the files<br>`python -m ppfeddata.cli accept` | `results/reports/dod_checklist.md` |
| 13 | origin of a number: the files, places and commands behind a value of the text<br>`python -m ppfeddata.cli trace 0.425 --grep MGr-eps5 TSTR-rf` | printed |
| 13+ | the IDS classifier itself trained by FedAvg on the same clients (the alternative to the CVAE route); run `aggregate` after it (with `--protected`: tune it and add SecAgg numerics and DP at each client; with `--distributed`: DP with the noise split over the clients)<br>`python -m ppfeddata.cli fed-baseline`<br>then `python -m ppfeddata.cli fed-baseline --protected`<br>and `python -m ppfeddata.cli fed-baseline --distributed` | `results/fed_classifier.json` |
| 13+ | extensions A4 (other test groups) and A5 (cap on packets per stream): re-run Phase 3-4, B0, B3 (and M1-eps5) in separate worlds<br>`python -m ppfeddata.cli sensitivity` | `results/sensitivity.json`<br>`results/reports/sensitivity.md` |
| 13+ | membership inference with access to the released model, with positive controls (B3 and M1 on random halves of the train pool; hours of CPU)<br>`python -m ppfeddata.cli mia` | `results/mia_model.json` |
| O0 | optimisation round: scorecard of B3, M1, M2, M3 on every metric (macro-F1, binary F1, rare-class recall, TAug gain, epsilon, SecAgg, MIA, cost) and their Pareto front; `--freeze-baseline` once, as the reference of the later stages<br>`python -m ppfeddata.cli scorecard` | `results/scorecard.json`<br>`results/reports/scorecard.md` |
| O1 | optimisation round: DP search at full scale (real FL runs, seed 0), one study per epsilon, also over rounds, local epochs, class weights and the DP residual statistics; validation only. With `--final`: the best trial of each epsilon with every seed as `M1o-...` and `M3o-...`<br>`python -m ppfeddata.cli tune-dp-full`<br>then `python -m ppfeddata.cli tune-dp-full --final` | `configs/best_cvae_dp_full.yaml`<br>`results/runs.csv` |
| O1 | optimisation round: TAugR = all real rows + synthetic rows for the rare classes only (ratio × their real count, chosen on validation with seed 0), from the saved synthetic sets of the scorecard generators; no generator is trained again<br>`python -m ppfeddata.cli taug-rare` | `results/runs.csv`<br>(`<prefix>-TAugR-<clf>`)<br>column "TAugR gain" of the scorecard |
| O2 | optimisation round: M3-distributed = DP-FedSGD (one gradient step per round, each client adds 1/K of the Gaussian noise, the sum comes from secure aggregation; in-process simulation with the SecAgg+ quantisation), search per epsilon on validation; with `--final`: the best trial of each epsilon with every seed as `M3f-...`; epsilon also reported for a single honest client (not run in the study, so there is no result: SPEC_DEVIATIONS O2.1)<br>`python -m ppfeddata.cli tune-fedsgd`<br>then `python -m ppfeddata.cli tune-fedsgd --final` | `configs/best_cvae_fedsgd.yaml`<br>`results/runs.csv` |
| O2 | optimisation round (bandwidth): M2 with the SecAgg+ masked vectors sent as uint32 (`c32`, modulus 2^32, same aggregate as M2) or uint16 (`c16`, modulus 2^16, 2^13 quantisation levels) instead of Flower's int64; `--m3-eps 5` also runs the O1 winner with SecAgg+ at that level<br>`python -m ppfeddata.cli secagg-bits` | `results/runs.csv`<br>(`M2-c32`, `M2-c16`, `M3o-...-c16`) |
| O3 | optimisation round: second generator = federated DP marginals with a Chow-Liu tree (three releases of count tables summed by secure aggregation, Gaussian noise split over the clients or local); grid of coarse bins x budget split per epsilon on validation, then every seed as `MGd-eps<e>` (distributed) and `MGl-eps<e>` (local)<br>`python -m ppfeddata.cli tune-marginal`<br>then `python -m ppfeddata.cli tune-marginal --final` | `configs/best_marginal.yaml`<br>`results/runs.csv` |
| O3 | optimisation round: FedDP-Marginal options (per-class Bayesian network: degree 2, structure per class, bins per class, fine bins, budget split), each alone and the winning combinations, scored by the mean of 3 seeds on validation; kept only when they beat the tree by more than the seed std<br>`python -m ppfeddata.cli tune-marginal --bn` | `configs/best_marginal_bn.yaml` |
| O3 | optimisation round: membership inference with access to the released FedDP-Marginal tables (log-likelihood, calibrated by a reference model fitted on disjoint rows), with positive controls without noise<br>`python -m ppfeddata.cli mia-marginal` | `results/mia_marginal.json`<br>(MIA column of the scorecard) |
| O3 | selection of the FedDP-Marginal settings: how the numbers of FedDP-Marginal are chosen, with the pooled and the phase-0 encodings, on validation and once on test; `--stage plan` counts the runs and runs nothing, `measure` times the configurations at the corners of the grids, the training stages (`rf`, `pilot`, `select`, `hyp-n`, `hyp-block`, `test`, `checks`) need `--approve`, `report` writes the outputs (no ledger row)<br>`python -m ppfeddata.cli mg-select --stage plan` | `results/mg_select.json`<br>`results/reports/mg_select.md` |
| O4 | optimisation round: FedDP-Marginal under other federations (Dirichlet α 0.1 / 10 and 10 / 20 clients, ε 5; distributed variant one seed since the released sums do not depend on the partition, local variant 3 seeds) and with 11 classes (B0, MGs, MGr, 3 seeds)<br>`python -m ppfeddata.cli robustness` | `results/robustness.json`<br>`results/reports/robustness.md` |
| P1 | follow-up round: group-level DP of FedDP-Marginal (a TCP stream or a capture is the protected unit: whole units per client, capped at m records, m chosen on validation with 3 seeds) and the honest-client threshold t (each client adds 1/t of the noise); 3 seeds through Flower SecAgg+<br>`python -m ppfeddata.cli privacy-units` | `configs/best_group_dp.yaml`<br>`results/reports/privacy_units.md` |
| P2 | follow-up round: IDS-side options on the synthetic data (all 20,000 rows per class, class-probability weights chosen on validation; every generator) and local augmentation at each client (own real rows + synthetic rows of the federation for the classes it lacks)<br>`python -m ppfeddata.cli ids-followup` | `results/ids_followup.json`<br>`results/reports/ids_followup.md` |
| Q1 | round Q1: FedDP-Marginal without DP, the same three releases through Flower SecAgg+ (`MGs-nodp`) and in plain Flower rounds (`MGp-nodp`); coarse bins chosen on validation with 3 seeds, 3 seeds each, membership attack on the released tables<br>`python -m ppfeddata.cli mg-nodp` | `configs/best_marginal_nodp.yaml`<br>`results/mg_nodp.json`<br>`results/reports/mg_nodp.md` |
| R | published results on this dataset against the study (section 9.13): the studies that use the dataset, found by search C of the literature search (`literature_search/`) and read in full; the study's saved predictions on the binary tasks of the papers, and the real-data IDS under another split and with the identifier columns (no ledger row)<br>`python -m ppfeddata.cli compare-published` | `results/compare_published.json`<br>`results/reports/compare_published.md` |
| R | how much testing on a block of the same capture moves the score (section 9.14): the real-data IDS with the classes that have several captures redrawn by whole capture or by block (no ledger row)<br>`python -m ppfeddata.cli split-check` | `results/split_check.json`<br>`results/reports/split_check.md` |
| R | noise against signal of the two generator routes (SPEC_DEVIATIONS C.15): the DP-SGD steps of the CVAE routes from their run specifications and partitions, the noise multiplier M1 would need with fewer rounds, and the cells of the FedDP-Marginal releases against the true counts of the pooled training split; trains nothing (no ledger row)<br>`python -m ppfeddata.cli noise-signal` | `results/noise_signal.json`<br>`results/reports/noise_signal.md` |
| R | why the one-client gate of B3 fails (SPEC_DEVIATIONS C.17): FedAvg with one client (fresh Adam per round), the same with one Adam, and B2 without early stopping, retrained without Flower on seeds 0-2 with the validation loss after every epoch; the recorded runs reproduced; resumable, about 11 minutes, no ledger row<br>`python -m ppfeddata.cli b3-k1-check` | `results/b3_k1_check.json`<br>`results/reports/b3_k1_check.md` |
| O4 | optimisation round: which configuration for which deployment requirement (server / clients trusted, epsilon budget, MB per round, MB in total, rounds, priority macro / binary / rare, minimum rare recall); without options the example IoT scenarios; a static page with the same filters<br>`python -m ppfeddata.cli recommend` | `results/recommend.json`<br>`results/reports/recommend.md`<br>`results/reports/recommend.html` |
| 13 | interactive page of the study in one HTML file (SPEC_DEVIATIONS C.19): FedDP-Marginal animated with the counts, noise and tree of the recorded runs, and charts that follow epsilon and the class; aggregates only, trains nothing, under 1 minute; `aggregate` updates the page by itself after new runs; `--render-only` rebuilds the page from the JSON, without run artifacts (no ledger row); the animated picture at the top of this README is drawn with it<br>`python -m ppfeddata.cli explorer` | `results/explorer.json`<br>`docs/index.html`<br>`docs/how_it_works.svg`<br>`docs/how_it_works.vi.svg` |

`configs/best_cvae.yaml` and `configs/best_cvae_dp.yaml` are committed: you can skip `tune`, `tune-dp` and `verify-dp` and use the selected hyper-parameters directly. The configurations of the matrix are in
`configs/exp/*.yaml` (`python -m ppfeddata.cli run --stage trial --dry-run` prints the plan without running anything).

</details>

## Reproducing the results

<details>
<summary>Five steps, from the exact library versions to the reproducibility package</summary>

1. Install the exact versions: `python -m pip install -r requirements-lock.txt`, then `python -m pip install -e .`.
2. Prepare the data (Phases 1-5). The seed of the group split and of the sampling is `split.split_seed` (default 0); compare `results/manifests/split_manifest_<mode>.json` (parquet hashes) with yours.
3. Run the matrix: `python -m ppfeddata.cli run --stage trial` re-runs **the whole matrix for one seed in a workspace of its own** (`artifacts/_trial`) and compares it with the results already there; the report is `results/reports/g4_trial.md`.
   After reading it, `run --stage full --approve-g4` runs all three seeds.
4. `python -m ppfeddata.cli aggregate` regenerates the tables, the figures, the report, the generated blocks of the READMEs and the interactive page.
5. `python -m ppfeddata.cli package` writes `results/repro/`: `pip_freeze.txt`, a copy of `configs/`, `environment.json` (Python, platform, library versions, git commit, whether the tree was clean) and `MANIFEST.json`
   (SHA-256 of the run ledger, the summary, the report, the manifests, the schema, the configs). The seeds of every run are `{0, 1, 2}`; each row of `results/runs.csv` records the seed, the `config_hash` and the `git_commit`.

</details>

## Repository layout

<details>
<summary>What each folder holds</summary>

```
PP-FedData/
├── src/ppfeddata/        the package; one CLI sub-command per stage (cli.py)
│   ├── data/             Phases 1-4: inventory, harmonise, group split + sampling, preprocessing
│   ├── checks/           Phase 5: leakage checks
│   ├── eval/             Phase 6: classifiers, protocols, metrics, fidelity, privacy, bootstrap, run ledger
│   ├── models/           generators: CVAE (cvae, train, generate) and FedDP-Marginal (marginal, marginal_bn)
│   ├── fl/               Flower: FedAvg (B3), DP-SGD (M1), SecAgg+ (M2, M3), FedDP-Marginal over SecAgg+ (mg_app)
│   └── *.py              partition, experiment control and tuning, analysis (aggregate, interpret, scorecard,
│                         recommend), reporting (interpret_report, limitations, readme_gen), demo logic, acceptance, package
├── configs/              default.yaml (every parameter), best_*.yaml (settings chosen on validation), exp/ (experiment matrix),
│                         feature_decisions.yaml, label_map.yaml; local.yaml (machine paths, not committed)
├── results/              committed results: reports/, figures/, *.json, manifests/, repro/; runs.csv and summary.csv not committed
├── docs/
│   ├── ARCHITECTURE.md, ARCHITECTURE.vi.md   components, data flow, privacy mechanics, code map
│   ├── USAGE.md, USAGE.vi.md                 step-by-step use by goal, settings, own data, troubleshooting
│   ├── index.html                            the interactive page of the study (open it in a browser)
│   ├── how_it_works.svg, how_it_works.vi.svg  the animated picture at the top of this README
│   ├── pipeline.svg, pipeline.vi.svg          the five steps under "How it works"
│   ├── PP-FedData_Implementation_Spec.md     the rules (spec v1.5); .vi.md: Vietnamese
│   └── SPEC_DEVIATIONS.md                    every deviation from the spec, with evidence; .vi.md: Vietnamese
├── tests/                pytest for every stage
├── tools/                extract_normal_pcap.py: the script that made the Normal CSV from the PCAP (kept as it was run)
├── literature_search/    the literature search behind the statements about prior work (searches A, B, C): protocol,
│                         records, screening, extraction tables, counts per stage, scripts
├── demo/                 app.py and style.css (Streamlit), live_demo.py (a live run in the terminal, English or Vietnamese)
├── .streamlit/           config.toml: no usage statistics sent by the demo, its colours; pictures of the demo
├── notebooks/            empty on purpose; reserved for view-only notebooks (no logic)
├── data/                 written by the runs: processed data, partitions (not committed)
├── artifacts/            written by the runs: models, synthetic data, predictions, Optuna studies, logs (not committed)
├── .githooks/            pre-commit: refuses data and run outputs (turn on with `git config core.hooksPath .githooks`)
├── .claude/              settings.json: shared Claude Code settings (ask before push, no commit attribution)
├── AGENTS.md             instructions for AI coding agents; CLAUDE.md and GEMINI.md only import it
└── README.md, README.vi.md, LICENSE, CITATION.cff, pyproject.toml, requirements.txt, requirements-lock.txt
```

The README of each folder lists its files and how they are produced: [src/ppfeddata](src/ppfeddata/README.md),
[configs](configs/README.md), [results](results/README.md), [tests](tests/README.md), [tools](tools/README.md), [demo](demo/README.md),
[literature_search](literature_search/README.md), [.streamlit](.streamlit/README.md), [.githooks](.githooks/README.md), [.claude](.claude/README.md), [notebooks](notebooks/README.md), [artifacts](artifacts/README.md) (what the runs leave on disk), [data](data/README.md) (the working data: inventory, sampled rows,
encoded features, client partitions). How the pieces work together: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

</details>

## Reference run times

<details>
<summary>Minutes per configuration for one seed</summary>

<!-- BEGIN GENERATED: times -->
Wall time of the whole matrix for **one seed**, run from scratch with one command (`python -m ppfeddata.cli run --stage trial`, seed [0]), on Python 3.13.5, torch 2.14.1+cpu, Opacus 1.6.0, CUDA available: False (all timings are CPU, 10 threads), Intel64 Family 6 Model 186 Stepping 2, GenuineIntel: **28.0 min**. The evaluation of every generator (fidelity, privacy, TSTR and TAug with RF and MLP) is included. Source: `results/reports/g4_trial.md`; a Colab CPU session will differ.

| configuration | status | minutes |
|---|---|---|
| B0 | done | 0.4 |
| B1a | done | 0.0 |
| B1b | done | 1.7 |
| B2 | done | 2.5 |
| B3 | done | 2.6 |
| M2 | done | 3.5 |
| M1-eps1 | done | 5.3 |
| M1-eps5 | done | 3.8 |
| M1-eps10 | done | 4.1 |
| M3 | done | 4.2 |
<!-- END GENERATED: times -->

The cost of one epoch (plain and DP-SGD) and the extrapolation: `results/reports/compute_budget.md`.

</details>

## Limitations

The full list, shared with the final report (section 10) and page 5 of the demo:

<!-- BEGIN GENERATED: limitations -->
<details><summary>28 limitations (the list of section 10 of the final report and of page 5 of the demo)</summary>

- **Packet-level data, record-level epsilon.**
  - The data are packet-level and epsilon is per record (one packet).
  - Packets of one TCP stream and of one capture are correlated, so what DP protects about a whole attack session or capture is much weaker than epsilon suggests (group privacy).
  - In the train split a stream gives 1.0-1.2 rows on average, but one capture group gives up to 63-188 rows of a rare class, so the correlated unit of this data is the capture, not the stream (section 9.10).
  - FedDP-Marginal now offers epsilon for a whole unit (follow-up round P1: each unit held by one client, at most m of its rows used): a TCP stream costs 0.03-0.05 TSTR macro-F1 (0.334 vs 0.366 at epsilon 1; 0.376 vs 0.425 at epsilon 5; 0.382 vs 0.433 at epsilon 10), a whole capture does not fit the data (TSTR macro-F1 0.09-0.18, 3,675 rows kept), so captures stay protected only through the group bound.
  - *(spec Definition of Done; sections 9.8, 9.10; results/reports/privacy_units.md)*
- **Labels are not protected.** As in the spec, the claim of epsilon is scoped to the features of a record: the class label is treated as known side information. Epsilon is not claimed to hide labels, class counts or which classes a client holds. *(spec Definition of Done)*
- **Time features and independent packets.**
  - The time features (gap to the previous frame, time since the first frame of the stream, round-trip time) depend on how the capture was exported, and both generators (FedDP-Marginal and the CVAE) generate every packet independently: a generated packet has no stream context, so the temporal structure of a session is not reproduced.
  - *(spec Definition of Done; leakage_report.md (ablation without the time columns))*
- **Non-private tuning.**
  - The hyper-parameters of the CVAE (and of the DP variant) were tuned on real, non-private validation data, and so were those of FedDP-Marginal (coarse bins and the split of epsilon: 12 candidates per epsilon chosen by the 3-seed mean val macro-F1, then the post-processing options); tuning is not covered by epsilon.
  - At epsilon 5 and 10 the two best FedDP-Marginal candidates differ by 0.000016 and 0.000008 on val, less than the weight of one validation packet in the macro-F1 (1 / (6 classes x 2,000 packets) = 0.00008): whether one packet is in the validation set can decide the published choice.
  - *(SPEC_DEVIATIONS 7.3, 9.5, 9.14, R.5, R.10; configs/best_marginal.yaml)*
- **Single-machine simulation.**
  - Federated training is simulated on one machine (Flower simulation, the clients are Ray actors sharing the same CPU): no network latency is measured, so the times per round are compute time on this machine, neither the sum of the clients' times nor what a deployment would see.
  - The gateways are not configured after real devices: each has one CPU slot and no memory limit (C.34 compares the memory their work needs with real gateways). Ray on Windows was unstable (SPEC_DEVIATIONS 9.8). *(compute_budget.md; SPEC_DEVIATIONS 8.10, 9.8, C.34)*
- **Normalisation uses central statistics.**
  - Standardisation, the log1p choices, the category lists and the mask of unused categories were computed centrally on the pooled train split (88,500 rows), as if every client had shared its data once.
  - A real federation would have to compute them securely or fix them beforehand.
  - They are not covered by epsilon, and neither are the per-class scales of the residual-noise variant (the rows without the `-plain` suffix). *(spec Definition of Done; SPEC_DEVIATIONS 7.1, 8.8)*
- **Test split from few capture groups.**
  - The real test split comes from 11 capture groups and 20,485 TCP streams.
  - Sensitivity A4 was run with 2 other choices of the validation and test groups (test groups shared with the main study: 1, 0): 8 of 10 comparisons keep the same verdict in every world (section 8c).
  - The groups still come from few captures, and the sensitivity covers only these choices. *(leakage_report.md; SPEC_DEVIATIONS 3.3-3.5)*
- **Thresholds are heuristics.**
  - The thresholds of the evaluation (`thresholds` in configs/default.yaml; mia_auc_max = 0.55, eps_max_recommend = 5, overhead_ratio_max = 3, seed_std_max = 0.02, seed_std_redflag = 0.05) are heuristics fixed by the user, not derived from data.
  - Verdicts such as "eligible" in R6 and the red flags depend on them; four were added in Phase 12 (SPEC_DEVIATIONS 12.1). *(configs/default.yaml; SPEC_DEVIATIONS 12.1)*
- **One dataset.** All results come from one dataset (the MQTT-IoT-IDS DoS/DDoS capture); nothing here shows that they carry over to other traffic or other networks. *(spec Definition of Done)*
- **Attack classes are hard to tell apart packet by packet.** The real-data-only classifiers reach macro-F1 0.448 (RF) and 0.343 (MLP). A generator of independent packets cannot create separability that the features do not contain. *(g3_baseline.md; section 9.1)*
- **Attack labels follow the capture.**
  - Every row of an attack capture carries the class of the capture, whereas the authors of the dataset label packets by the address of the attack machines.
  - What sensors, subscribers and the broker sent during an attack therefore counts as attack traffic.
  - When these rows are left out of the scoring, most verdicts stay, but the gap between synthetic and real data grows.
  - The attack packets of the two SYN captures are not a plain SYN flood, and one of them resembles INVALID. Shares and effects: C.31. *(SPEC_DEVIATIONS C.31)*
- **Block splits inside one capture.** 8 of the 11 sub-classes come from a single capture file, so their validation and test rows are consecutive blocks of the same capture, not other captures. Dropping the TCP streams that straddle two blocks removes 1.2 % to 9.9 % of the eligible rows of each such sub-class (a bias toward short connections). *(results/manifests/split_manifest_6class.json; SPEC_DEVIATIONS 3.3, 3.5)*
- **Normal rows extracted by the group.**
  - The attack rows are the CSV exports of the dataset's authors; the release has no CSV of the Normal traffic, so the group extracted it from the Normal PCAP with the authors' export settings: two-pass dissection and the display filter `ip.dst==192.168.80.49` (only the packets sent to the broker), the settings that reproduce the authors' rows exactly in 47 of 48 attack captures.
  - The authors exported SYN_DDoS-AD_1 with `ip` (both directions); it is used as published, so the SYN class also holds packets sent by the broker (18.1 % of its train rows).
  - The Normal extraction (24,955,877 rows) is checked in 49 of 49 captures (one row per kept frame, none missing from a full extraction of the same PCAP) and its time gap is the gap to the previous kept packet in 100.0 % of the rows.
  - The first study used a one-pass extraction of every packet (44.2 % of its Normal train rows were packets sent by the broker); round R re-ran the study on the new extraction, and the first results stay in the git history. *(results/reports/data_provenance.md; SPEC_DEVIATIONS 17.1-17.4, R.1)*
- **Protocol filter.** Only rows with protocol TCP or MQTT are kept. The filter removes about 0.5 % of the Normal rows and the 128 RIPv2 rows of the attack data. *(SPEC_DEVIATIONS 2.9, 3.5)*
- **Multi-valued cells.** Only the first element of a multi-valued cell is kept (policy `first_only`). The information of several MQTT messages in one packet is lost; part of it remains in `tcp_segment_len`. *(SPEC_DEVIATIONS 2.4, 4.3)*
- **Tail of the time-gap feature.** The tail of `time_delta_from_previous_displayed_frame` is still clipped at 5 sigma: 1 of 88,500 train rows (0.00 %) after the x1000 scaling; without the scaling it was 1.04 %. Extreme gaps are therefore merged in the features and in the generated rows. *(feature_schema.json audit; SPEC_DEVIATIONS 4.10)*
- **Very sparse columns.** Columns that are empty in almost every row (but not all) use the statistics of the rows where they apply, with an `_is_na` flag (`ultra_sparse_fix`); this departs from the rule of spec v1.1. *(SPEC_DEVIATIONS 4.5)*
- **DoS and DDoS are merged.**
  - In the 6-class mode used for the experiment matrix the DoS / DDoS sub-classes of an attack family are one class, so neither the classifiers nor the generator separate them.
  - Besides the leakage check C5, the 11-class data are used only by extension A3 (section 9.10b): the real-data-only RF reaches test macro-F1 0.336 (0.448 in 6 classes), TSTR with FedDP-Marginal 0.238-0.308 (epsilon 1-10), with the CVAE without DP (B3) 0.249, so telling DoS from DDoS packet by packet is harder still; the CVAE with DP, SecAgg+ and the follow-up rounds were not run in 11 classes.
  - *(spec Definition of Done; leakage_report.md C5; configs/default.yaml g2_log; results/reports/robustness.md)*
- **Weak fidelity and privacy diagnostics.**
  - C2ST AUC is 0.9995-1.0000 for the generators (a classifier tells synthetic rows from real ones almost perfectly).
  - The attack did not detect an over-fitted CVAE (AUC 0.510), so the positive control the spec asks for is not met for the CVAE: an AUC near 0.5 does not show privacy.
  - A second attack, with access to the released model (record fit under the model, calibrated by a reference model), passes its positive control (AUC 0.647 on the over-fitted CVAE against 0.510 for the attack on the synthetic data); against the federated models it gives B3 0.506, M1-eps10 0.497, M1-eps5 0.499, M1-eps1 0.502; it detects nothing (AUC < 0.55) in any of them.
  - It tests one attack family at record level, not group privacy. *(b2_cvae.md; section 4 and 9.4)*
- **Seed-to-seed spread.** Seed-to-seed spread includes the sensitivity of FL training to tiny perturbations: two runs that differ only by noise of 1e-5 differ by about 0.03 macro-F1 in TSTR. A standard deviation over three seeds is a rough estimate. *(SPEC_DEVIATIONS 10.4)*
- **Intervals and verdicts.** The intervals and verdicts of section 9 reflect the sampling of test rows (or of whole streams) and three training seeds only. They do not cover the choice of capture groups, the hyper-parameters or the data sampling. *(section 9)*
- **What was not compared.**
  - The CVAE was the premise of the spec; the optimisation round compared it with one other generator, FedDP-Marginal, which the framework now uses (section 9.9b).
  - Training the classifier itself by FL was tested with and without the protections, and with federated SMOTE (round R), and with distributed DP (DP-FedSGD with the noise split over the clients, Gaussian accounting) (section 9.9).
  - Not tested: FLAIM / AIM (Private-PGM was not installed), DP-CTGAN or other deep generators in the federation, a discrete (Skellam) mechanism for the classifier trained with distributed DP. *(sections 9.9, 9.9b; SPEC_DEVIATIONS 12.10, O3.2, R.6, R.7)*
- **Distributed DP assumes honest clients.**
  - The distributed variant of FedDP-Marginal splits the noise over the clients: its epsilon holds when every client adds its share.
  - If only h of the K clients do (the others collude with the aggregator), the epsilon is larger; it is reported for every h (at epsilon 5 with 5 clients: 14.2 with one honest client) and it grows with the number of clients.
  - The local variant (every client adds the full noise) needs no such trust but loses utility.
  - With a threshold t (every client adds 1/t of the noise, follow-up round P1) the epsilon holds with any t honest clients and is smaller when all are honest; on this data t = 3 changed TSTR macro-F1 by -0.005 to +0.016, t = 2 changed TSTR macro-F1 by -0.022 to +0.000 across epsilon 1, 5, 10. *(SPEC_DEVIATIONS O2.3, O4.2, P1.2; results/reports/robustness.md)*
- **Pairwise dependencies only.** FedDP-Marginal models each class with a Chow-Liu tree: every attribute depends on one parent. Higher-order structure (degree 2, a structure per class) was tried and did not help on this data, but it may on others; within a coarse bin the numeric values are drawn uniformly inside a fine bin. *(SPEC_DEVIATIONS O3.2)*
- **Synthetic rows remain distinguishable.** A classifier separates the synthetic rows from the real ones almost perfectly (C2ST AUC 0.999-1.000 for every generator, the CVAE and FedDP-Marginal alike); utility for an IDS trained on the synthetic data does not imply that the rows look real. *(SPEC_DEVIATIONS O3.2; scorecard.md)*
- **Rare classes and augmentation.** With the best protected generator the recall of the rare classes stays below the non-private federated CVAE (B3), and adding synthetic rows to the real data does not help when the real data can be pooled (TAug and TAugR gains near 0): the value of the framework is training an IDS where the raw data cannot be pooled. *(SPEC_DEVIATIONS O1.7, O3.2)*
- **Accounting choices.**
  - The Skellam variant uses the RDP bound of Agarwal et al. (2021) and the RDP to (epsilon, delta) conversion of Opacus; the Gaussian variant uses zCDP with the simpler conversion, which is looser, so part of the gap between the two at the same epsilon comes from the conversion, not from the mechanism.
  - The released marginals are post-processed (fusion, IPF) at no privacy cost; the tuning of these choices on validation is not covered by epsilon. *(SPEC_DEVIATIONS O2.3, O3.3)*
- **Abandoned and unrun parts of the round.** The full-scale DP search of the CVAE did not improve it (one-seed validation choices did not hold on test); the DP-FedSGD variant of the CVAE and the SecAgg bit sweep for the CVAE were written but not run after the pivot to FedDP-Marginal. *(SPEC_DEVIATIONS O1.9, O2.1, O2.2)*

</details>
<!-- END GENERATED: limitations -->

## Citation

If you use this code, cite it as below. GitHub's "Cite this repository" button gives the same reference (APA and BibTeX),
read from [`CITATION.cff`](CITATION.cff). If you use the data, also cite the dataset paper ([Data](#data)).

```bibtex
@misc{nguyen2026ppfeddata,
  title        = {Privacy-Preserving Federated Synthetic Data Generation for Intrusion Detection in {MQTT}-Based {IoT} Gateways},
  author       = {Nguyen, Nam-Khanh},
  year         = {2026},
  howpublished = {\url{https://github.com/Khanh1916/PP-FedData}},
  note         = {Source code}
}
```

## Authors and acknowledgements

The code of this repository was written by Nam-Khanh Nguyen.

The study is a capstone project in Information Assurance at FPT University (Hanoi), carried out by Nam-Khanh Nguyen, Son-Truong-Giang Nguyen, Tri-Dung
Nguyen, Duc-Lam Vu and Trong-Hoang-Dat Nguyen; the other members worked on the literature survey, the theoretical background and the presentation
slides.

We thank our supervisors Anh-Nhat Nguyen, Thanh-Tuan Nguyen and Minh-Tri Luu (FPT University) for their guidance.

## License

MIT (see [`LICENSE`](LICENSE)).
