# Selection experiment: how the numbers of FedDP-Marginal are chosen (SPEC_DEVIATIONS C.2-C.10)

Seeds: 18. Points run: 1. The grid of C.3 (a) was not built: the scope was cut to epsilon 1 (SPEC_DEVIATIONS C.10), so the other points of the grid, H1, H2, H4 to H6 and the checks of C.4 (g), (h) did not run, and nothing below is claimed for another epsilon. Every number below comes from `results/mg_select.json`.

Memory budget of the rows' and the trees' upper limits (recorded at the first stage, C.8 (d)): 7.77 GB; a choice at a limit is listed with its cause and read as "at least".

## Chosen configuration of each arm, and the current configuration with the study's rows and with the rule's rows (C.8 (g))

| epsilon | arm | configuration | val macro-⁠F1 (SE) | test macro-⁠F1 (seed std) | released cells | synthetic rows per class (seed range) |
|---|---|---|---|---|---|---|
| 1 | P0-central | `P0-eps1-Bf32-Bc12-w(0.334,0.168,0.498)-tree-fuse-a1-n390` | 0.3835 (0.0059) | 0.3749 (0.0210) | 16928 | 390 |
| 1 | P0-fed | `P0-eps1-Bf128-Bc16-w(0.667,0.100,0.233)-tree-fuse-a10-n4149` | 0.3783 (0.0066) | 0.3703 (0.0213) | 27989 | 4149 |
| 1 | P0-rule | `P0-eps1-rule-tree-a1-nrule` | 0.2765 (0.0073) | 0.2719 (0.0265) | 372151 | 14739-14762 |
| 1 | PO-central | `PO-eps1-Bf16-Bc4-w(0.333,0.100,0.567)-tree-fuse-a3.16228-n2766` | 0.3904 (0.0055) | 0.3824 (0.0159) | 9467 | 2766 |
| 1 | PO-fed | `PO-eps1-Bf64-Bc16-w(0.333,0.267,0.400)-tree-fuse-a3.16228-n3688` | 0.3887 (0.0052) | 0.3833 (0.0177) | 17100 | 3688 |
| 1 | PO-rule | `PO-eps1-rule-tree-a1-nrule` | 0.2478 (0.0046) | 0.2388 (0.0147) | 447175 | 14740-14757 |
| 1 | current | `PO-eps1-Bf64-Bc16-w(0.300,0.100,0.600)-tree-a1-n5000` | 0.3724 (0.0056) | 0.3719 (0.0180) | 17369 | 5000 |
| 1 | current-rulerows | `PO-eps1-Bf64-Bc16-w(0.300,0.100,0.600)-tree-a1-nrule` | 0.3732 (0.0049) | 0.3726 (0.0162) | 17369 | 14738-14765 |

## Comparisons on test (R1 of spec v1.3)

| comparison | difference | 95 % interval (rows) | seed std | effect | effect at 1 % / 10 % | power for the measured effect | resamples | 95 % interval and effect, bootstrap over whole streams |
|---|---|---|---|---|---|---|---|---|
| P0-central vs PO-central @1 | -0.0074 | [-0.0106, -0.0045] | 0.0210 | none | none / none | 0.264 | 2000 | [-0.0106, -0.0041], none |
| P0-fed vs PO-fed @1 | -0.0130 | [-0.0170, -0.0093] | 0.0213 | none | none / none | 0.507 | 2000 | [-0.0167, -0.0088], none |
| P0-rule vs PO-rule @1 | +0.0331 | [+0.0316, +0.0345] | 0.0265 | better | better / better | 0.995 | 8000 | [+0.0315, +0.0346], better |
| PO-fed vs PO-central @1 | +0.0010 | [-0.0020, +0.0038] | 0.0177 | none | none / none | 0.053 | 2000 | [-0.0020, +0.0038], none |
| P0-fed vs P0-central @1 | -0.0046 | [-0.0076, -0.0015] | 0.0213 | none | none / none | 0.079 | 2000 | [-0.0076, -0.0017], none |
| PO-rule vs PO-central @1 | -0.1435 | [-0.1476, -0.1396] | 0.0159 | worse | worse / worse | 1.000 | 4000 | [-0.1479, -0.1389], worse |
| P0-rule vs P0-central @1 | -0.1030 | [-0.1060, -0.1001] | 0.0265 | worse | worse / worse | 1.000 | 2000 | [-0.1064, -0.0997], worse |
| PO-central-pickbest vs PO-central @1 | +0.0045 | [+0.0033, +0.0058] | 0.0159 | none | none / none | 0.240 | 2000 | [+0.0024, +0.0069], none |
| P0-central-pickbest vs P0-central @1 | +0.0033 | [+0.0021, +0.0045] | 0.0210 | none | none / none | 0.103 | 2000 | [+0.0021, +0.0044], none |
| PO-fed-pickbest vs PO-fed @1 | +0.0000 | [+0.0000, +0.0000] | 0.0177 | none | none / none | 1.000 | 2000 | [+0.0000, +0.0000], none |
| P0-fed-pickbest vs P0-fed @1 | +0.0203 | [+0.0181, +0.0226] | 0.0213 | none | none / none | 0.890 | 2000 | [+0.0179, +0.0224], none |
| current-rulerows vs current @1 | +0.0006 | [-0.0001, +0.0013] | 0.0180 | none | none / none | 0.055 | 8000 | [-0.0001, +0.0013], none |
| PO-central vs current @1 | +0.0104 | [+0.0070, +0.0137] | 0.0180 | none | none / none | 0.733 | 2000 | [+0.0069, +0.0140], none |
| P0-central vs current @1 | +0.0030 | [-0.0004, +0.0063] | 0.0210 | none | none / none | 0.074 | 4000 | [-0.0003, +0.0065], none |
| PO-fed vs current @1 | +0.0114 | [+0.0097, +0.0130] | 0.0180 | none | none / none | 0.501 | 256000 (guard) | [+0.0097, +0.0131], none |
| P0-fed vs current @1 | -0.0016 | [-0.0059, +0.0025] | 0.0213 | none | none / none | 0.055 | 2000 | [-0.0055, +0.0028], none |
| PO-rule vs current @1 | -0.1331 | [-0.1369, -0.1294] | 0.0180 | worse | worse / worse | 1.000 | 2000 | [-0.1373, -0.1283], worse |
| P0-rule vs current @1 | -0.1001 | [-0.1035, -0.0968] | 0.0265 | worse | worse / worse | 1.000 | 2000 | [-0.1038, -0.0961], worse |
| PO-central vs current-rulerows @1 | +0.0098 | [+0.0065, +0.0132] | 0.0162 | none | none / none | 0.610 | 2000 | [+0.0064, +0.0132], none |
| P0-central vs current-rulerows @1 | +0.0024 | [-0.0009, +0.0056] | 0.0210 | none | none / none | 0.066 | 2000 | [-0.0008, +0.0060], none |
| PO-fed vs current-rulerows @1 | +0.0108 | [+0.0092, +0.0124] | 0.0177 | none | none / none | 0.586 | 4000 | [+0.0090, +0.0125], none |
| P0-fed vs current-rulerows @1 | -0.0022 | [-0.0065, +0.0017] | 0.0213 | none | none / none | 0.061 | 2000 | [-0.0061, +0.0022], none |
| PO-rule vs current-rulerows @1 | -0.1337 | [-0.1375, -0.1300] | 0.0162 | worse | worse / worse | 1.000 | 4000 | [-0.1379, -0.1291], worse |
| P0-rule vs current-rulerows @1 | -0.1007 | [-0.1040, -0.0974] | 0.0265 | worse | worse / worse | 1.000 | 2000 | [-0.1042, -0.0966], worse |
| PO-central vs PO-central-nodp @1 | -0.0278 | [-0.0293, -0.0263] | 0.0159 | worse | worse / worse | 1.000 | 16000 | [-0.0306, -0.0252], worse |
| PO-central vs PO-central-perm @1 | +0.2257 | [+0.2210, +0.2305] | 0.0200 | better | better / better | 1.000 | 16000 | [+0.2081, +0.2446], better |
| PO-fed vs PO-fed-nodp @1 | -0.0472 | [-0.0499, -0.0444] | 0.0177 | worse | worse / worse | 1.000 | 4000 | [-0.0529, -0.0419], worse |
| PO-fed vs PO-fed-perm @1 | +0.2223 | [+0.2178, +0.2267] | 0.0177 | better | better / better | 1.000 | 2000 | [+0.2072, +0.2385], better |
| PO-rule vs PO-rule-nodp @1 | -0.2408 | [-0.2451, -0.2364] | 0.0147 | worse | worse / worse | 1.000 | 2000 | [-0.2483, -0.2332], worse |
| PO-rule vs PO-rule-perm @1 | +0.0691 | [+0.0659, +0.0722] | 0.0147 | better | better / better | 1.000 | 2000 | [+0.0576, +0.0828], better |
| P0-central vs P0-central-nodp @1 | -0.0446 | [-0.0463, -0.0431] | 0.0210 | worse | worse / worse | 1.000 | 2000 | [-0.0464, -0.0426], worse |
| P0-central vs P0-central-perm @1 | +0.2179 | [+0.2135, +0.2223] | 0.0336 | better | better / better | 1.000 | 2000 | [+0.2014, +0.2366], better |
| P0-fed vs P0-fed-nodp @1 | -0.0527 | [-0.0553, -0.0501] | 0.0213 | worse | worse / worse | 1.000 | 2000 | [-0.0553, -0.0499], worse |
| P0-fed vs P0-fed-perm @1 | +0.2111 | [+0.2067, +0.2155] | 0.0268 | better | better / better | 1.000 | 4000 | [+0.1966, +0.2270], better |
| P0-rule vs P0-rule-nodp @1 | -0.2335 | [-0.2376, -0.2294] | 0.0265 | worse | worse / worse | 1.000 | 4000 | [-0.2389, -0.2276], worse |
| P0-rule vs P0-rule-perm @1 | +0.1163 | [+0.1131, +0.1198] | 0.0265 | better | better / better | 1.000 | 2000 | [+0.1025, +0.1324], better |
| current vs current-nodp @1 | -0.0732 | [-0.0767, -0.0696] | 0.0180 | worse | worse / worse | 1.000 | 8000 | [-0.0812, -0.0654], worse |
| current vs current-perm @1 | +0.2178 | [+0.2133, +0.2223] | 0.0194 | better | better / better | 1.000 | 2000 | [+0.2028, +0.2344], better |

## Stop references on validation (C.3 (a)): each arm against its noise-free release and against permuted labels

| epsilon | arm | minus noise-free: difference [95 % interval], effect | minus permuted labels: difference [95 % interval], effect | upper stop | lower stop |
|---|---|---|---|---|---|
| 1 | P0-central | -0.0301 [-0.0329, -0.0273], worse | +0.2372 [+0.2300, +0.2443], better | False | False |
| 1 | P0-fed | -0.0611 [-0.0654, -0.0565], worse | +0.2228 [+0.2158, +0.2299], better | False | False |
| 1 | P0-rule | -0.2357 [-0.2424, -0.2288], worse | +0.1201 [+0.1144, +0.1254], better | False | False |
| 1 | PO-central | -0.0236 [-0.0259, -0.0211], worse | +0.2375 [+0.2301, +0.2447], better | False | False |
| 1 | PO-fed | -0.0385 [-0.0428, -0.0340], worse | +0.2263 [+0.2188, +0.2336], better | False | False |
| 1 | PO-rule | -0.2336 [-0.2404, -0.2268], worse | +0.0799 [+0.0749, +0.0846], better | False | False |

## Search paths (C.4): last sweep of every coordinate, the value chosen by the one-standard-error rule and the best mean

| encoding @ epsilon | arm | parameter | values tried in the last sweep | chosen | best mean (pick-the-best) |
|---|---|---|---|---|---|
| P0@1 | central | b_coarse | 2, 4, 8, 10, 12, 14, 16, 32 | 12 | 12 |
| P0@1 | central | b_fine | 12, 16, 24, 32, 48, 64, 128, 256, 512, 1024, 2048 | 32 | 32 |
| P0@1 | central | split | (0.047, 0.002, 0.951), (0.333, 0.333, 0.333), (0.300, 0.100, 0.600), (0.500, 0.100, 0.400), (0.150, 0.050, 0.800), (0.334, 0.002, 0.665), (0.500, 0.002, 0.498), (0.167, 0.168, 0.665), (0.334, 0.168, 0.498), (0.167, 0.002, 0.832) | (0.334, 0.168, 0.498) | (0.334, 0.002, 0.665) |
| P0@1 | central | struct | tree, order2, class_trees, class_maps | tree | tree |
| P0@1 | central | fuse | False, True | True | True |
| P0@1 | central | root | first, mi | first | first |
| P0@1 | central | alpha | 0.01, 0.1, 0.316228, 1, 3.16228, 10 | 1 | 0.1 |
| P0@1 | central | n_syn | 260, 390, 519, 778, 1037, 2074, 4148 | 390 | 778 |
| P0@1 | fed | b_coarse | 2, 4, 8, 12, 16, 24, 32, 64 | 16 | 24 |
| P0@1 | fed | b_fine | 16, 32, 64, 96, 128, 192, 256, 384, 512, 1024, 2048 | 128 | 384 |
| P0@1 | fed | split | (0.200, 0.002, 0.799), (0.333, 0.333, 0.333), (0.300, 0.100, 0.600), (0.500, 0.100, 0.400), (0.150, 0.050, 0.800), (0.692, 0.001, 0.307), (0.667, 0.100, 0.233), (0.333, 0.267, 0.400), (0.500, 0.267, 0.233), (0.333, 0.100, 0.567) | (0.667, 0.100, 0.233) | (0.667, 0.100, 0.233) |
| P0@1 | fed | struct | tree, order2, class_trees, class_maps | tree | tree |
| P0@1 | fed | fuse | False, True | True | True |
| P0@1 | fed | root | first, mi | first | mi |
| P0@1 | fed | alpha | 0.1, 1, 1, 3.16228, 10, 31.6228, 100 | 10 | 1 |
| P0@1 | fed | n_syn | 2766, 4149, 5532, 8298, 11064 | 4149 | 5532 |
| P0@1 | fed_first | b_coarse | 2, 3, 4, 6, 8, 16, 32 | 4 | 32 |
| P0@1 | fed_first | b_fine | 4, 8, 16, 24, 32, 48, 64, 128, 256, 512, 1024, 2048 | 32 | 32 |
| P0@1 | fed_first | split | (0.800, 0.000, 0.200), (0.333, 0.333, 0.333), (0.300, 0.100, 0.600), (0.500, 0.100, 0.400), (0.150, 0.050, 0.800), (0.633, 0.000, 0.367), (0.466, 0.167, 0.367), (0.633, 0.167, 0.200), (0.466, 0.000, 0.533) | (0.633, 0.000, 0.367) | (0.633, 0.000, 0.367) |
| P0@1 | fed_first | struct | tree, order2, class_trees, class_maps | tree | tree |
| P0@1 | fed_first | fuse | False, True | True | True |
| P0@1 | fed_first | root | first, mi | first | first |
| P0@1 | fed_first | alpha | 0.1, 1, 1, 3.16228, 10, 10 | 3.16228 | 3.16228 |
| P0@1 | fed_first | n_syn | 5532, 8298, 11064, 16596, 22128 | 11064 | 16596 |
| PO@1 | central | b_coarse | 2, 3, 4, 5, 8, 16 | 4 | 4 |
| PO@1 | central | b_fine | 4, 8, 12, 16, 24, 32, 64, 128, 256, 512, 1024, 2048 | 16 | 16 |
| PO@1 | central | split | (0.499, 0.001, 0.499), (0.333, 0.333, 0.333), (0.300, 0.100, 0.600), (0.500, 0.100, 0.400), (0.150, 0.050, 0.800), (0.333, 0.100, 0.567), (0.167, 0.267, 0.567), (0.333, 0.267, 0.400), (0.167, 0.100, 0.733) | (0.333, 0.100, 0.567) | (0.333, 0.100, 0.567) |
| PO@1 | central | struct | tree, order2, class_trees, class_maps | tree | tree |
| PO@1 | central | fuse | False, True | True | True |
| PO@1 | central | root | first, mi | first | first |
| PO@1 | central | alpha | 0.01, 0.1, 1, 1, 3.16228, 10, 10 | 3.16228 | 0.1 |
| PO@1 | central | n_syn | 1383, 2074, 2766, 4149, 5532, 11064 | 2766 | 5532 |
| PO@1 | fed | b_coarse | 2, 4, 8, 12, 16, 24, 32, 64 | 16 | 16 |
| PO@1 | fed | b_fine | 16, 32, 48, 64, 96, 128, 256, 512, 1024, 2048 | 64 | 64 |
| PO@1 | fed | split | (0.059, 0.002, 0.939), (0.333, 0.333, 0.333), (0.300, 0.100, 0.600), (0.500, 0.100, 0.400), (0.150, 0.050, 0.800), (0.333, 0.267, 0.400), (0.500, 0.267, 0.233), (0.167, 0.433, 0.400), (0.333, 0.433, 0.233), (0.167, 0.267, 0.567), (0.333, 0.100, 0.567) | (0.333, 0.267, 0.400) | (0.333, 0.267, 0.400) |
| PO@1 | fed | struct | tree, order2, class_trees, class_maps | tree | tree |
| PO@1 | fed | fuse | False, True | True | True |
| PO@1 | fed | root | first, mi | first | first |
| PO@1 | fed | alpha | 0.1, 1, 1, 3.16228, 10, 10 | 3.16228 | 3.16228 |
| PO@1 | fed | n_syn | 1844, 2766, 3688, 5532, 7375 | 3688 | 3688 |

- P0@1 central: start `P0-eps1-Bf2048-Bc64-w(0.334,0.002,0.665)-tree-a1-n14751`; 125 configurations, 3 cycles (cap reached: read as at least); chosen `P0-eps1-Bf32-Bc12-w(0.334,0.168,0.498)-tree-fuse-a1-n390`, pick-the-best `P0-eps1-Bf32-Bc12-w(0.334,0.168,0.498)-tree-fuse-a1-n778`.
- P0@1 fed: start `P0-eps1-Bf2048-Bc64-w(0.334,0.002,0.665)-tree-a1-n14751`; 132 configurations, 3 cycles (cap reached: read as at least); chosen `P0-eps1-Bf128-Bc16-w(0.667,0.100,0.233)-tree-fuse-a10-n4149`, pick-the-best `P0-eps1-Bf448-Bc16-w(0.417,0.017,0.567)-tree-fuse-mi-a0.316228-n14751`.
- P0@1 fed_first: start `P0-eps1-Bf2048-Bc64-w(0.334,0.002,0.665)-tree-a1-n14751`; 82 configurations, 2 cycles; chosen `P0-eps1-Bf32-Bc4-w(0.633,0.000,0.367)-tree-fuse-a3.16228-n11064`, pick-the-best `P0-eps1-Bf32-Bc32-w(0.633,0.000,0.367)-tree-fuse-a3.16228-n11064`.
- P0@1 rule of Release 1, per seed: B_fine [2048], B_coarse [64], share of Release 2 0.0014 to 0.0016.
- PO@1 central: start `PO-eps1-Bf2048-Bc64-w(0.334,0.002,0.665)-tree-a1-n14750`; 133 configurations, 3 cycles (cap reached: read as at least); chosen `PO-eps1-Bf16-Bc4-w(0.333,0.100,0.567)-tree-fuse-a3.16228-n2766`, pick-the-best `PO-eps1-Bf16-Bc5-w(0.333,0.100,0.567)-tree-fuse-a3.16228-n29500`.
- PO@1 fed: start `PO-eps1-Bf2048-Bc64-w(0.334,0.002,0.665)-tree-a1-n14750`; 108 configurations, 3 cycles; chosen `PO-eps1-Bf64-Bc16-w(0.333,0.267,0.400)-tree-fuse-a3.16228-n3688`, pick-the-best `PO-eps1-Bf64-Bc16-w(0.333,0.267,0.400)-tree-fuse-a3.16228-n3688`.
- PO@1 rule of Release 1, per seed: B_fine [2048], B_coarse [64], share of Release 2 0.0014 to 0.0016.

Figure `results/figures/mg_select_bins.png` (and `.pdf`): validation macro-F1 in the last sweep of the fine and the coarse bins of each search (other settings as at that step), with one standard error, the threshold of the rule and the value chosen at that step.

Seeds: 18; power of the paired t-test for an effect of one seed std (standardised 0.7071): 0.807; seeds for power 0.8: 18, for 0.9: 24 (C.2 (e)).

## Forest settings of the searches, on the current configurations (C.5 (a), stage `rf`)

| epsilon | settings | values tried, last cycle | forest runs | caps reached |
|---|---|---|---|---|
| 1 | `{"n_trees": 256, "max_features": 8, "min_leaf": 2}` | n_trees 1-512; max_features 1-66; min_leaf 1-4 | 20 | none |
| 5 | `{"n_trees": 512, "max_features": 16, "min_leaf": 4}` | n_trees 1-1024; max_features 1-66; min_leaf 1-8 | 30 | none |
| 10 | `{"n_trees": 1024, "max_features": 8, "min_leaf": 2}` | n_trees 1-2048; max_features 1-66; min_leaf 1-4 | 24 | none |

## Forest settings tuned again on each arm's choice (C.5 (a))

| encoding @ epsilon | arm | settings | changed (selection repeated) | caps reached |
|---|---|---|---|---|
| P0@1 | central | `{"n_trees": 256, "max_features": 8, "min_leaf": 2}` | False | none |
| P0@1 | fed | `{"n_trees": 256, "max_features": 16, "min_leaf": 4}` | True | none |
| P0@1 | rule | `{"n_trees": 512, "max_features": 32, "min_leaf": 2}` | True | none |
| PO@1 | central | `{"n_trees": 256, "max_features": 8, "min_leaf": 2}` | False | none |
| PO@1 | fed | `{"n_trees": 256, "max_features": 8, "min_leaf": 2}` | False | none |
| PO@1 | rule | `{"n_trees": 128, "max_features": 64, "min_leaf": 8}` | True | cycles |

## Privacy of the selection

| encoding @ epsilon | mu of the federated selection | epsilon of the validation rows (federated) | epsilon of the training rows over the central search, all seeds / one seed | over the federated search, all seeds / one seed |
|---|---|---|---|---|
| P0@1 | 3.89e+03 | 5.53 | 18 / 3.15 | 14.7 / 2.68 |
| PO@1 | 2.65e+03 | 4.12 | 48.7 / 7.37 | 42 / 6.63 |

## Hypotheses of C.4 (i)

- **H3**: `{"P0@1": false, "PO@1": false}`
- **H7**: `{"P0@1": {"rule_mean": 0.27652477, "chosen_mean": 0.38460726, "chosen_se": 0.00601917, "within_1se": false}, "PO@1": {"rule_mean": 0.24783105, "chosen_mean": 0.39040926, "chosen_se": 0.00552162, "within_1se": false}}`
- **H1**: `{"PO-central": {"pairs": [[1.0, 4]], "nondecreasing": null, "note": "one point: not judged (SPEC_DEVIATIONS C.10)"}, "PO-fed": {"pairs": [[1.0, 16]], "nondecreasing": null, "note": "one point: not judged (SPEC_DEVIATIONS C.10)"}, "P0-central": {"pairs": [[1.0, 12]], "nondecreasing": null, "note": "one point: not judged (SPEC_DEVIATIONS C.10)"}, "P0-fed": {"pairs": [[1.0, 16]], "nondecreasing": null, "note": "one point: not judged (SPEC_DEVIATIONS C.10)"}}`
- **H2**: `{"PO-central": {"pairs": [[1.0, 16]], "nondecreasing": null, "note": "one point: not judged (SPEC_DEVIATIONS C.10)"}, "PO-fed": {"pairs": [[1.0, 64]], "nondecreasing": null, "note": "one point: not judged (SPEC_DEVIATIONS C.10)"}, "P0-central": {"pairs": [[1.0, 32]], "nondecreasing": null, "note": "one point: not judged (SPEC_DEVIATIONS C.10)"}, "P0-fed": {"pairs": [[1.0, 128]], "nondecreasing": null, "note": "one point: not judged (SPEC_DEVIATIONS C.10)"}}`

## T_recon (C.3 (d))

| t honest | T_recon | colluding gateways resisted | dropouts tolerated |
|---|---|---|---|
| 5 | 1 | 0 | 4 |
| 5 | 2 | 1 | 3 |
| 5 | 3 | 2 | 2 |
| 5 | 4 | 3 | 1 |
| 5 | 5 | 4 | 0 |
| 3 | 3 | 2 | 2 |
| 3 | 4 | 3 | 1 |
| 3 | 5 | 4 | 0 |
| 2 | 4 | 3 | 1 |
| 2 | 5 | 4 | 0 |

## Checks (C.4 (g), (h))

