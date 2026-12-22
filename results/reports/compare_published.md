# Comparison with published results on DoS/DDoS-MQTT-IoT

Written by `compare-published`; do not edit. The published values are typed in `configs/published_results.yaml`.

## Against published results on the same dataset

Most published scores on this dataset are far above the macro-F1 of this study, but they answer other questions. This section sets them side by side and then measures how much the evaluation protocol alone moves the score. No number above changes (`compare-published`, SPEC_DEVIATIONS R.11; details in `results/reports/compare_published.md`).

**Which studies.**

- A score can be read only with its task, input and split: the measurement below moves the macro-F1 of one classifier on one dataset from 0.448 to 0.941 by changing the protocol alone.
- So a study enters the table only if (1) it trains or tests on this dataset and (2) its full text was read, so that those facts come from the paper itself.
- The works citing the dataset paper were found and screened by search C of the literature search (`literature_search/`), under one protocol written before screening: of the 113 citing works in OpenAlex (cites:W4377024351) on 2026-12-10, 44 needed the full text to decide, 32 of these were read, and 14 of them use the dataset.
- The other 18 name it only in related work, a table or the reference list, or cite the dataset paper for another dataset.
- With the dataset paper itself, 15 studies meet both conditions; Rudrakar et al. 2024, 2025 report the same scores in two papers, which share one row.
- The 12 citing works whose full texts could not be read remain undecided, so no score of theirs is quoted.

| Study | Task | Input | Split | Reported result |
|---|---|---|---|---|
| [Alatram et al. 2023](https://doi.org/10.1016/j.comnet.2023.109809) | attack / normal (labels 1 / 0, assigned from the source IP); Table 10 is captioned for the Sub_DDoS set | packets; the 30-feature list (Table 6) has ip.src, tcp.stream, frame.time_epoch, frame.time_relative; the paper does not say which columns the classifiers received | not described; 3,654,560 records used (2.3 %) | accuracy, Random Forest 92.69 to 100.00 %, XGBoost 92.72 to 100.00 % over the five unlabelled blocks of Table 10; no F1 |
| [Saiyed & Al-Anbagi 2023](https://doi.org/10.1016/j.iot.2023.100976) | TCP SYN flood against normal traffic | flows per time window; flow features, entropy and KL divergence compared with thresholds | no training on attacks; thresholds from the mean of 12 runs of legitimate traffic (which traffic for this dataset is not stated) | accuracy 97 %, precision 95 %, recall 90 %, F1 93 % (Table 11) |
| [Otor et al. 2023](https://doi.org/10.30534/ijatcse/2023/031262023) | binary, on the Invalid Subscription flooding subset | states estimated by a Kalman filter, then RF, ANN, KNN or SVM; features not listed | 75 / 25; how records were assigned is not stated | F1 (RF) 0.9588, accuracy 95.7 %; ANN 0.9554, 95.5 % |
| [Rudrakar et al. 2024, 2025](https://doi.org/10.1038/s41598-025-02635-2) | the five attacks listed for the dataset; normal traffic not listed | not described | not described | F1 (KNN) 99.56 %; DT, RF, SVM 97.15 to 98.39 %; averaging not stated; the same scores in both papers |
| [Otor et al. 2024](https://doi.org/10.5120/ijca2024923505) | normal against SYN flood | packets of the captures matched by custom Snort rules | no split; the rules were written from the normal and SYN flood captures and run on the same captures | precision 0.9381, recall 0.8114, F1 0.8702 (Figure 9) |
| [Nguyen et al. 2024](https://doi.org/10.1109/jiot.2024.3459015) | detector trained on CICDDoS2019; this dataset as unseen test data | tabular features turned into images; vision transformer | training on another dataset | no score for this dataset; accuracy on unseen data stated only as about 2 to 3 % lower |
| [Swain et al. 2025](https://doi.org/10.1016/j.cose.2025.104526) | binary, per MQTT TCP flow (also per attack) | sequences of MQTT messages from deep packet inspection of the payloads | normal profile from 200,000 normal flows; threshold from normal and attack mismatch values; 3,094,119 benign and 5,544,416 malicious flows tested; overlap with the profile not stated | accuracy 98.50 % (window 3) to 99.79 % (window 9); false positive rate 0.01 to 0.02 %; no F1 |
| [Puccetti & Ceccarelli 2026](https://doi.org/10.1007/s10664-025-10766-3) | attack against normal; five attacks inserted as sequences into normal traffic | packets; up to 100 features chosen by Laplacian score after removing highly correlated ones | normal traffic of two different days for training and test; attack packets drawn at random for each | at a false positive rate of at most 0.01: F1 (Extra Trees) 0.787, recall 0.66 (Table 4); F1 per attack 0.716 to 0.843 (Table 5) |
| [Zhang et al. 2026](https://doi.org/10.1186/s42400-025-00495-x) | binary, each attack against benign; DDoS variants of BF, Delay, Sub, WILL only; SYN excluded because it has no payload | packet payload: keywords of 7-14 bytes found in windows of 30 packets grouped by IP addresses and protocol, hashed (MD5) to 8 integers | a contiguous part of the captures, balanced by selection (Table 4); the train / test ratio is not stated | F1 (RF): BF 1.0000, Delay 1.0000, Sub 0.9928, WILL 0.9988 (Table 5); 99.88 % in Table 6 |
| [Parra & Bayas 2026](https://doi.org/10.3390/technologies14050253) | binary, normal against flooding_basic and flooding_delayed | TCP flows in windows of 1 s; 4 statistics: inter-arrival time, packet rate, byte rate, frame length | stratified 70 / 30 and stratified 5-fold; no separation by capture stated; at most 300,000 records per category | F1 0.846, accuracy 0.802, AUC 0.876 (hold-out, Table 3); 5-fold F1 0.842, Random Forest 0.839 (Table 4) |
| [Dandapat & Mondal 2026](https://doi.org/10.1007/s12065-026-01256-6) | binary, normal against Basic Connect Flooding (DoS and DDoS) | 3,112,389 records with 33 features, preprocessed as by Alatram et al.; duplicates removed; PSO feature selection; SMOTE | stratified random 80 / 20; no separation by capture | F1 (XGBoost) 95.4 %, accuracy 91.23 %; LightGBM 94.51 %, 89.62 % |
| [KouhiRonaghi & Lashkari 2026](https://doi.org/10.1007/s11227-026-08485-7) | 10 classes: this dataset merged with MQTTset (normal and 9 attacks) | MQTT flows from MQTTFlowLyzer; at most 3,000 flows per class | stratified random 80 / 20 of the merged data; no score per source dataset | TabNet: accuracy 81 %, macro-F1 0.81 (Table 8) |
| [Chaudhary et al. 2026](https://doi.org/10.1109/access.2026.3705409) | malicious packets hidden among LLM-made fake-normal packets, at four ratios | 30 numeric packet features and the payload text | disjoint pools of 20,000 packets per category; 5,000 per class held out for test; five seeds | recall at ratio 15:1: MaID-Agent 0.981 (0.988 in the abstract); TranAD baseline 0.200 |
| [Sunitha & Shaik 2026](https://doi.org/10.1038/s41598-026-80251-4) | attack windows against normal windows; four MQTT flooding attacks, DoS and DDoS | distribution of MQTT control-message types per window; Hellinger distance to a normal profile | no training on attacks; benign traffic split into reference, calibration and held-out evaluation subsets | accuracy 98.18 %, recall 100 %, false positive rate 1.86 % |
| **This study** | 6 classes, one packet at a time (and the binary tasks below) | packets; 59 encoded features, without source IP, absolute time or stream index | by capture, or by block of a capture for 8 of 11 sub-classes; 30,000 real test packets, class-balanced | macro-F1: real data 0.448, SMOTE 0.505, MGs-eps10 (synthetic data only, ε 10) 0.433; binary F1 0.786, 0.821, 0.843 |

Most of these studies separate attack from normal traffic or detect a single attack. Rudrakar et al. classify the five attacks, and KouhiRonaghi & Lashkari classify nine attacks and normal traffic on this dataset merged with MQTTset, without a score for each dataset.

Three studies split the records at random (Parra & Bayas, Dandapat & Mondal, KouhiRonaghi & Lashkari), and several others do not say how the records were assigned.

Puccetti & Ceccarelli are the only ones who keep the normal traffic of different days apart, and Saiyed & Al-Anbagi and Sunitha & Shaik set thresholds from normal traffic without training on attacks.

Swain et al. do not say whether their normal profile and their test flows overlap, and Otor et al. 2024 write their rules from the captures that they then evaluate. None of the studies read combines federated learning, differential privacy and synthetic data on this dataset, so the protected results have no published reference.

**On the closest binary tasks.** The tasks are those of the studies that train a binary classifier on this dataset alone and report its F1 without fixing the false positive rate. The saved test predictions are scored as a binary detector: every attack class counts as "attack", with no retraining. Real data = class weights, RF (B1a); synthetic data = MGs-eps10, MLP (the classifier chosen on validation). Mean of 3 seeds.

| Task | Published | Study | Real data | Synthetic data (ε 10) |
|---|---|---|---|---|
| Normal / BCF + DELAYED | 0.846 | Parra & Bayas 2026 | 0.837 | 0.832 |
| Normal / BCF | 1.000 | Zhang et al. 2026 | 0.888 | 0.857 |
| Normal / BCF | 0.954 | Dandapat & Mondal 2026 | 0.888 | 0.857 |
| Normal / DELAYED | 1.000 | Zhang et al. 2026 | 0.738 | 0.723 |
| Normal / INVALID | 0.993 | Zhang et al. 2026 | 0.786 | 0.728 |
| Normal / INVALID | 0.959 | Otor et al. 2023 | 0.786 | 0.728 |
| Normal / WILL | 0.999 | Zhang et al. 2026 | 0.853 | 0.836 |

The tasks are close, not identical: the papers train a binary model, this study reuses its 6-class models; the first row holds 2 attack packets for 1 normal one, the others 1 for 1; BCF here has both the DoS and the DDoS variant, BF in Zhang et al. the DDoS one.

**How much the protocol alone moves the score.** The IDS of B0 (RF, 3 seeds, the same class sizes) on the 130,500 sampled packets of the study; only the split and the identifier columns change. The first row is exactly the ledger's B0.

| Split | Identifier columns added | Macro-F1 | Binary F1 |
|---|---|---|---|
| by capture or block, as in the study | none, as in the study | 0.448 ± 0.000 | 0.786 ± 0.000 |
| by capture or block, as in the study | all of them | 0.842 ± 0.003 | 0.974 ± 0.001 |
| random, row by row | none, as in the study | 0.464 ± 0.001 | 0.799 ± 0.001 |
| random, row by row | source IP | 0.496 ± 0.001 | 0.848 ± 0.001 |
| random, row by row | absolute time, stream index, time since capture start | 0.941 ± 0.003 | 0.989 ± 0.001 |
| random, row by row | all of them | 0.939 ± 0.002 | 0.987 ± 0.001 |

- **The split alone explains little:** row by row instead of by capture, macro-F1 moves by +0.017.
- **Source IP alone explains little:** +0.032 on top of the random split.
- **The time and stream columns explain much of the gap:** +0.476, to 0.941. Each capture was recorded at its own time, so absolute time can identify the capture, hence the class; a deployed detector cannot use that. This is why the study drops these columns.
- **A split by capture does not stop this leak** (0.842 with all identifiers). The likely reason: the test rows of 8 of 11 sub-classes are a block of the same capture as their train rows.
- **What this does not show:** that any published score is inflated. Alatram et al. list these columns but do not say which ones the classifiers received; Zhang et al. use the payload, which this measurement does not touch; Parra & Bayas give their classifier four traffic statistics, none of these columns. It covers one classifier and the sampled packets of the study.

## Scores per seed

| Split | Identifiers | Seed | Macro-F1 | Accuracy | Binary F1 | Share of RF importance of the added columns |
|---|---|---|---|---|---|---|
| capture | none | 0 | 0.4472 | 0.4804 | 0.7865 | 0.000 |
| capture | none | 1 | 0.4483 | 0.4811 | 0.7856 | 0.000 |
| capture | none | 2 | 0.4475 | 0.4806 | 0.7864 | 0.000 |
| capture | all | 0 | 0.8434 | 0.8531 | 0.9734 | 0.661 |
| capture | all | 1 | 0.8383 | 0.8479 | 0.9727 | 0.658 |
| capture | all | 2 | 0.8447 | 0.8544 | 0.9748 | 0.663 |
| random | none | 0 | 0.4648 | 0.4946 | 0.7986 | 0.000 |
| random | none | 1 | 0.4632 | 0.4927 | 0.8000 | 0.000 |
| random | none | 2 | 0.4652 | 0.4954 | 0.7993 | 0.000 |
| random | ip | 0 | 0.4964 | 0.5251 | 0.8471 | 0.242 |
| random | ip | 1 | 0.4970 | 0.5248 | 0.8488 | 0.246 |
| random | ip | 2 | 0.4956 | 0.5245 | 0.8476 | 0.239 |
| random | time_stream | 0 | 0.9410 | 0.9411 | 0.9891 | 0.572 |
| random | time_stream | 1 | 0.9366 | 0.9366 | 0.9885 | 0.586 |
| random | time_stream | 2 | 0.9451 | 0.9452 | 0.9906 | 0.593 |
| random | all | 0 | 0.9399 | 0.9399 | 0.9858 | 0.666 |
| random | all | 1 | 0.9364 | 0.9365 | 0.9864 | 0.671 |
| random | all | 2 | 0.9399 | 0.9400 | 0.9873 | 0.664 |

## How each study was read

| Study | Record | Citation | How it was read |
|---|---|---|---|
| Alatram et al. 2023 | dataset paper | Alatram, Sikos, Johnstone, Szewczyk, Kang. Computer Networks 231:109809, 2023 | full text, published version (CC BY, figshare copy), Tables 6 and 10 |
| Saiyed & Al-Anbagi 2023 | C027 | Saiyed, Al-Anbagi. Internet of Things 24:100976, 2023 | full text, Table 11 |
| Otor et al. 2023 | C074 | Otor et al. International Journal of Advanced Trends in Computer Science and Engineering 12(6):277-283, 2023 | full text, Section 4 and Table 1 |
| Rudrakar et al. 2024, 2025 | C022, C066 | Rudrakar, Rughani, Sadineni. ICCCNT 2024; Rudrakar et al. Scientific Reports 15:17797, 2025 | full text of both papers, Table III (2024), Tables 9 and 11 (2025) |
| Otor et al. 2024 | C068 | Otor et al. International Journal of Computer Applications 186(12), 2024 | full text, Figure 9 and its text |
| Nguyen et al. 2024 | C036 | Nguyen et al. IEEE Internet of Things Journal, 2024 | full text, the subsection on generalization to unseen data |
| Swain et al. 2025 | C016 | Swain et al. Computers & Security 157:104526, 2025 | full text, Tables 8 and 9 |
| Puccetti & Ceccarelli 2026 | C038 | Puccetti, Ceccarelli. Empirical Software Engineering 31:23, 2026 | full text, Tables 4 and 5 |
| Zhang et al. 2026 | C014 | Zhang, Cui, Cui, Huang, Li, Shi, Lan. Cybersecurity 9:65, 2026 | full text (open access), Tables 4, 5, 6 |
| Parra & Bayas 2026 | C087 | Parra, Bayas. Technologies 14(5):253, 2026 | full text (open access), Tables 3, 4 |
| Dandapat & Mondal 2026 | C034 | Dandapat, Mondal. Evolutionary Intelligence 19:138, 2026 | full text, Table 6 and the results text |
| KouhiRonaghi & Lashkari 2026 | C013 | KouhiRonaghi, Lashkari. The Journal of Supercomputing 82:334, 2026 | full text, Table 8 |
| Chaudhary et al. 2026 | C094 | Chaudhary et al. IEEE Access 14, 2026 (the dataset is called DDMI there) | full text, the results of the camouflage stage and the abstract |
| Sunitha & Shaik 2026 | C111 | Sunitha, Shaik. Scientific Reports, 2026 (article in press) | full text (article in press), Table 4 and its text |

## The other citing works

115 records were identified and 113 remained after removing duplicates; 69 were excluded on title and abstract, 18 at full text, and 12 remain undecided because their full texts could not be read. The decision on each record, with its reason, is in `literature_search/C_screen_ta.txt` (title and abstract) and `literature_search/C_fulltext.csv` (full text); `literature_search/flow_counts.md` gives the counts per stage.
