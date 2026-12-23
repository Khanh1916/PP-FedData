# Nhật ký lệch so với spec PP-FedData (từ v1.1)

[English](SPEC_DEVIATIONS.md) | **Tiếng Việt** · Spec: [PP-FedData_Implementation_Spec.vi.md](PP-FedData_Implementation_Spec.vi.md)

File này ghi mọi chỗ code hoặc quyết định thực tế **khác** spec v1.1, kèm bằng chứng. Mục đích: sửa spec một lần thành **v1.2 tại G2** mà không phải
nhớ lại.

Mỗi dòng mới thêm vào cuối bảng của Phase tương ứng; bảng giữ câu đầu của một quyết định dài, còn toàn văn nằm dưới bảng, trong mục
mang mã của dòng đó. Số liệu lấy từ `data/inventory/*.csv`, `configs/feature_decisions.yaml`,
`data/interim/6class/split_manifest.json`.

> **Cập nhật 2026-10-03 (G2):** mọi dòng trạng thái `ĐÃ DUYỆT`/`TỰ QUYẾT` bên dưới đã được gộp vào spec v1.2 (xem mục Lịch sử thay đổi trong `PP-FedData_Implementation_Spec.vi.md`). File này giữ làm nhật ký bằng chứng; không còn dòng `MỞ` nào (3.5, 3.6, 4.10, 4.11, 5.4, 5.5 đã được chốt hoặc xử lý ngày 2026-10-03; còn lại một việc theo dõi: bản khóa `pip freeze` ở Phase 7-8 và test OTHER/NONE ở Phase 7).

> **Cập nhật 2026-10-05 (spec v1.3):**
>
> - mọi dòng `ĐÃ DUYỆT`, `ĐÃ GHI`, `ĐÃ SỬA`, `ĐÃ XỬ LÝ`, `ĐÃ ĐÓNG`, `ĐÃ QUYẾT` của Phase 6-13 đã được gộp vào spec v1.3 (xem Lịch sử thay đổi trong
>   `PP-FedData_Implementation_Spec.vi.md`; spec chỉ ghi luật, số đo và kết quả vẫn nằm ở file này và ở `results/`).
> - Dòng `MỞ` (6.3 đã làm ở 7.7, 6.7 WGAN-GP tuỳ chọn, 7.6, 13.10) và việc A2-A5 chưa gộp, vì chưa có kết luận.
> - File này vẫn là nhật ký bằng chứng: code, báo cáo và test dẫn số hàng của nó, nên không xoá.

Trạng thái: `ĐÃ DUYỆT` = người dùng đồng ý (G1 hoặc trong hội thoại), `TỰ QUYẾT` = người thực hiện chọn, cần người dùng xác nhận
khi xem v1.2, `MỞ` = chưa chốt.

## Phase 2 - Hài hòa schema, kiểm toán định dạng

| # | Spec v1.1 nói | Thực tế / thay đổi | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| 2.1 | Sinh `feature_decisions.yaml` bằng luật mặc định | Cờ SUSPECT được **sinh từ số liệu**, không viết cứng; thêm kiểm toán token (`token_audit.csv`), cặp cột trùng (`duplicate_pairs.csv`), kiểm tra thứ tự cột (`header_check.csv`) | Header: 522 file, 0 lệch thứ tự | ĐÃ DUYỆT |
| 2.2 | `requested_qos` bỏ nếu trống >99,9% mọi lớp | Điều kiện **không đúng**: INVALID_DoS có 16,6% giá trị. Giữ cột; Normal chỉ có 40 packet SUBSCRIBE | `presence_matrix.csv`, `token_audit.csv` | ĐÃ DUYỆT |
| 2.3 | `_1` và `_2` của cột trùng tên đều là đặc trưng | `frame_length_on_wire_1`, `clean_session_flag_1` là bản sao của `_2` (bằng nhau 14.044.724/14.044.724 và 2.028.233/2.028.233 dòng Attack); Normal để trống `_1`. Bỏ `_1`, giữ `_2` | `duplicate_pairs.csv` | ĐÃ DUYỆT |
| 2.4 | `multi_value: {message_type: first+count, numeric_multi: sum}` | **`first_only`**, bỏ `n_mqtt_msgs`. Script trích xuất Normal dùng `-E occurrence=f`, nên Normal có 0% ô nhiều giá trị, Attack có 1,58% (`message_type`) | `format_audit.csv` | ĐÃ DUYỆT (G1) |
| 2.5 | (không nhắc) | `message_type`, `qos_level_1/2`, `requested_qos`: Normal dùng **mã số**, Attack dùng **nhãn chữ** Wireshark. Cần bảng ánh xạ `VALUE_MAPS`/`canonical_token`; 27 token `message_type` không ánh xạ được (1,19e-06) | `token_audit.csv` | ĐÃ DUYỆT |
| 2.6 | (không nhắc) | Cờ nhị phân: Normal `True/False`, Attack `Set/Not set`; parser ánh xạ cả hai về 0/1 | `format_audit.csv` | ĐÃ DUYỆT |
| 2.7 | SUSPECT: cột trống lệch >0,95 hoặc định dạng khác hẳn | Thêm quy tắc "sự kiện cha" (`PARENT_EVENT`): cột con trống ở Normal vì Normal không dùng chức năng đó thì **không** là SUSPECT (`will_message_length`, `will_topic_length`, `requested_qos`); thêm ngưỡng đếm tối thiểu `token_min_count=100`; chỉ cờ giá trị **chỉ có ở Normal** (giá trị chỉ có ở Attack là hành vi tấn công) | `will_flag` hiện diện 0,075 dòng Normal, `will_flag` Normal 3.427.904 `False` | ĐÃ DUYỆT (G1) |
| 2.8 | Đặc trưng thời gian: so phân vị, cột lệch → SUSPECT | Luật dựa trên tỉ lệ p25/p50/p75/p99 giữa hai nguồn, ngưỡng 10. `time_since_first_frame_in_this_tcp_stream` bị cờ (p99 ×9883); xuất ở dạng cột **`diagnostic`** (loại khỏi bộ chính, Phase 4 vẫn xuất để C3 đo) | `time_feature_audit.csv` | ĐÃ DUYỆT (G1), quyết định cuối ở G2 |
| 2.9 | (không nhắc) | `protocol` của Normal có 14 giao thức không thấy ở Attack (STP, LOOP, SSDP, CDP...), 0,476% token, có ở cả 49 capture. **Bộ lọc `protocol ∈ {TCP, MQTT}` cho cả Normal và Attack** (Phase 3) | `token_audit.csv`, đo trên 49 capture | ĐÃ DUYỆT (G1) |
| 2.10 | (không nhắc) | Quyết định của người dùng lưu ở `harmonize.user_overrides`/`row_filters`/`g1_log` trong `default.yaml`; chạy lại `harmonize` không ghi đè | `configs/default.yaml` | ĐÃ DUYỆT |

## Phase 3 - Chia theo nhóm và lấy mẫu

| # | Spec v1.1 nói | Thực tế / thay đổi | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| 3.1 | Reservoir sampling | Chọn trước chỉ số dòng ngẫu nhiên không hoàn lại (cùng phân phối, một lượt đọc, tất định); khả thi vì số dòng từng file đã có từ Phase 1 | `split_sample.py` | TỰ QUYẾT |
| 3.2 | Xuất `data/interim/{train,val,test}.parquet` | Xuất `data/interim/<label_mode>/...` để 6 lớp và 11 lớp không ghi đè nhau | `split_manifest.json` | TỰ QUYẾT |
| 3.3 | Block-split: chia khối, bỏ `gap_rows` dòng đệm | **Thêm** bỏ các stream TCP vắt qua nhiều khối (`split.drop_cross_block_streams`). Không có bước này: 27 stream (1.324/130.500 dòng) nằm ở nhiều split. Cái giá: loại 1,2%-9,9% dòng đủ điều kiện mỗi lớp con (SYN_DDoS: 49.375 dòng, 9,92%) | `split_manifest.json` (`cross_block`) | TỰ QUYẾT, cần ghi vào hạn chế |
| 3.4 | "Không nhóm nào ở hơn một split" | Với lớp con block-split, `group_id` = `<file>#blkNN`; file gốc ở `source_file`; thêm assert "không stream nào ở hơn một split" | manifest: `streams_in_multiple_splits = {}` | TỰ QUYẾT |
| 3.5 | Hạn chế phải nêu | Thêm: 8/11 lớp con chỉ có 1 file capture → test/val của chúng là khối liên tiếp trong cùng 1 capture (không phải capture khác); lọc `protocol` loại 128 dòng RIPv2 của Attack (SYN_DDoS) | `group_counts.csv`, manifest (đã vào danh sách hạn chế của spec v1.2) | ĐÃ DUYỆT |
| 3.6 | Thư viện ghim sau khi cài (mục 0.7) | Đã `pip install` thêm: pyarrow 25.0.1, psutil 7.2.2, scikit-learn 1.9.1, scipy 1.18.1, joblib 1.6.0. `numpy` thực tế 2.3.2 (pandas 2.3.1) trong khi `requirements.txt` ghim `numpy<2.0`: môi trường đã test khác môi trường khai báo. `torch`, `flwr`, `opacus` chưa cài | `pip` Xử lý 2026-10-03: dry-run cài cùng lúc torch 2.14.1, flwr 1.39.0, opacus 1.6.0, numpy 2.5.3, scikit-learn 1.9.1, pyarrow 25.0.1 không xung đột nên `requirements.txt` đổi thành `numpy>=1.26,<3`. Bản khóa `pip freeze` làm ở Phase 7-8 sau khi cài thật (dry-run không chứng minh API Flower/Opacus chạy đúng). | ĐÃ XỬ LÝ |
| 3.7 | `split_manifest.json` ở `data/` (không commit) | Bản sao chia sẻ được ghi thêm vào `results/manifests/split_manifest_<mode>.json` (git theo dõi): chỉ có mã nhóm, số lượng, hash, không có dòng dữ liệu hay đường dẫn máy | `paths.shared_manifest_dir` | TỰ QUYẾT |
| 3.8 | `raw_root` đặt thẳng trong `default.yaml` (spec mục 3 dùng đường dẫn máy cá nhân) | `default.yaml` chỉ có đường dẫn giữ chỗ; đường dẫn thật ở `configs/local.yaml` (git bỏ qua, merge sâu) hoặc biến môi trường `PPFEDDATA_RAW_ROOT`. Ví dụ đường dẫn trong chính spec cũng thay bằng giữ chỗ. Lịch sử git từ PR #2 vẫn còn đường dẫn cũ | `utils.load_config` | ĐÃ DUYỆT |
| 3.9 | `config_hash` (mục 0.4) | `config_hash` **bỏ mục `paths`** để cùng một thí nghiệm có cùng hash trên mọi máy | `utils.config_hash` | TỰ QUYẾT |
| 3.10 | (không nhắc) | `sample` từ chối chạy nếu thiếu `feature_decisions.yaml` (trước đó âm thầm bỏ bộ lọc); manifest ghi thêm phiên bản python/numpy/pandas/pyarrow vì hash Parquet phụ thuộc phiên bản | `split_sample.py` | TỰ QUYẾT |

## Phase 4 - Ghi chú đầu vào (rà soát dữ liệu interim 6 lớp, 130.500 dòng)

Chưa phải lệch spec, là điều Phase 4 phải xử lý (số liệu đo trên `data/interim/6class/*.parquet`). **Cả 4 mục đã được xử lý và có test** (`tests/test_preprocess.py`).

| # | Phát hiện | Việc Phase 4 phải làm |
|---|---|---|
| 4.1 | `time_delta_from_previous_displayed_frame` có 2 giá trị âm nhỏ (tối thiểu -1e-6) | Cắt về 0 trước `log1p` và ghi số dòng bị cắt (spec: "cột thời gian không âm") |
| 4.2 | Cột gần hằng số: `password_length` luôn bằng 8 khi có giá trị, `will_topic_length` luôn 15, `user_name_length` chỉ 3-9 | Chuẩn hóa phải xử lý std = 0 (đặt scale = 1), có test |
| 4.3 | Ô nhiều giá trị vẫn còn trong interim (`message_type` 4.071 ô, `topic_length` 3.912 ô, ...) vì Phase 3 giữ giá trị thô | `parse_multi` lấy phần tử đầu (`multi_policy: first_only`) |
| 4.4 | Khảo sát token: 0 token chưa ánh xạ trong mẫu 6 lớp; 11 mã `message_type` | Ô cắt cụt vẫn vào `OTHER` cho các lần chạy khác (mẫu 11 lớp, seed khác) |

## Phase 4 - Lệch spec và kết quả

| # | Spec v1.1 nói | Thực tế / thay đổi | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| 4.5 | Cờ `<col>_is_na` chỉ khi tỉ lệ trống trong (0,5%; 99,5%); điền 0, rồi log1p và chuẩn hóa trên cả cột | <a id="row-45"></a>Cột **siêu thưa** (trống ≥ 99,5% nhưng không phải 100%) dùng thống kê của các dòng áp dụng, dòng trống = 0 sau chuẩn hóa, và **có cờ**. [toàn văn ở dưới](#45) | ở dưới | TỰ QUYẾT |
| 4.6 | `multi_value: first+count`, `sum` | `first_only` cho mọi cột (đã ở 2.4); không sinh `n_mqtt_msgs` | `parse_multi.first_values` | ĐÃ DUYỆT (G1) |
| 4.7 | Xuất `data/processed/{train,val,test}.npz` | Xuất `data/processed/<label_mode>/`, kèm `X_diag` (cột `diagnostic`), `stream_id`, `class11`, `feature_schema.json`, `label_map.json`, `preprocessor.joblib` | `preprocess.run_preprocess` | TỰ QUYẾT |
| 4.8 | `feature_schema.json` liệt kê khối numeric/binary/categorical/na-flag | Bố cục cột liền khối: `[numeric][binary][na_flag][categorical]`, mỗi khối có `start`, `width` để đầu ra CVAE tách theo loại (MSE, BCE, CE) | `feature_schema.json` | TỰ QUYẾT |
| 4.9 | `inverse_transform_block` | Thêm `inverse_transform(X)` cho cả bảng: NaN khi cờ = 1 hoặc loại `NONE`. Cột không có cờ (trống < 0,5%) giữ giá trị lấp 0, hiểu là "không áp dụng" | `preprocess.py` | TỰ QUYẾT |
| 4.10 | `log1p` nếu skew > 2 | Đúng spec, nhưng với các cột thời gian giây (≤ 0,6 s) `log1p` gần như là hàm đồng nhất (std = 0,022) nên 918/88.500 dòng train (1,04%) của `time_delta_from_previous_displayed_frame` bị cắt ở 5σ (giá trị > ~0,11 s gộp lại). Chưa sửa | `feature_schema.json` (`audit`) Xử lý 2026-10-03: `preprocess.numeric_scale` nhân `time_delta...` × 1000 trước `log1p`: dòng train bị cắt 918 (1,04%) còn 72 (0,08%), val 11, test 4; macro-F1 val RF cân bằng lớp 0,4978 → 0,4973 (trong nhiễu). `irtt` không nhân vì số dòng bị cắt tăng 126 → 136. | ĐÃ XỬ LÝ |
| 4.11 | one-hot top-K + OTHER + NONE | Đúng spec, nhưng có 6 cột luôn bằng 0 trong train (OTHER/NONE không xuất hiện: `protocol` OTHER và NONE, `qos_level_1/2` OTHER, `requested_qos` OTHER; cộng `will_topic_length` hằng 15 mà cờ đã mang thông tin). Giữ để val/test và dữ liệu sinh không lỗi; Phase 7 có thể che | `feature_schema.json` Chấp nhận: giữ 6 cột; Phase 7 phải có test dữ liệu sinh không chọn các hạng mục OTHER/NONE chưa từng xuất hiện. | ĐÃ DUYỆT |
| 4.12 | (không nhắc) | Mã `message_type` = 0 (Reserved) nằm ngoài top-10 nên thành `OTHER` (đúng 1 dòng train, `train_counts.OTHER = 1`); số dòng `message_type` = NONE (54.752) đúng bằng số dòng `protocol` = TCP (54.752), nên hai cột này dư thừa một phần. Round-trip số đo trên dữ liệu thật: sai lệch tương đối tối đa 3,3e-7 trước khi sửa cột siêu thưa và 1,2e-5 trên bộ cột cuối của G2 | đo trực tiếp | ĐÃ DUYỆT |

#### 4.5

Cột **siêu thưa** (trống ≥ 99,5% nhưng không phải 100%) dùng thống kê của các dòng áp dụng, dòng trống = 0 sau chuẩn hóa, và **có cờ**. Theo đúng quy
tắc spec, cả 90 dòng train của `will_message_length` bị cắt ở +5σ nên hai giá trị 2 và 3164 (khác nhau giữa WILL_DDoS và WILL_DoS) bị gộp làm một.
Công tắc: `preprocess.ultra_sparse_fix` (false = đúng spec).

Áp dụng cho `will_message_length`, `will_topic_length` (trống 99,9%)

**Bằng chứng:** `feature_schema.json` (`ultra_sparse`), `test_ultra_sparse_keeps_distinct_values`

[quay lại dòng trong bảng](#row-45)

## Phase 5 - Kiểm tra rò rỉ (C1-C5)

| # | Spec v1.1 nói | Thực tế / thay đổi | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| 5.1 | C3: RF/stump trên từng đặc trưng, cờ nếu macro-F1 > 0,9 | RF **cân bằng lớp**, `min_samples_leaf=5`, báo thêm **F1 tốt nhất theo lớp**; cờ nếu macro-F1 hoặc F1 theo lớp > 0,9. RF không trọng số sụp về lớp đa số (train 60.000 NORMAL so với 1.000 WILL) nên mọi cột đều trông vô hại, kể cả khi có thể lộ một lớp trên một tập con packet | `leakage_report.md`, `test_column_that_identifies_one_class_only...` | TỰ QUYẾT |
| 5.2 | C4: chênh macro-F1 giữa chia ngẫu nhiên và chia theo nhóm | Thêm chia theo **stream**. Cờ chỉ dựa vào chênh (ngẫu nhiên − nhóm) và (ngẫu nhiên − stream); chênh (ngẫu nhiên − val) chỉ để tham khảo, vì fold CV giữ phân phối lớp mất cân bằng còn val cân bằng. Kiểm chứng: cùng dự đoán, đánh giá trên bản cân bằng lớp cho ngẫu nhiên 0,3998, nhóm 0,3884, val 0,3946 | đo trực tiếp (xem báo cáo C4) | TỰ QUYẾT |
| 5.3 | (không nhắc) | Thêm mô hình tham chiếu cân bằng lớp, ablation `+diagnostic` và `bỏ cột thời gian` (kèm F1 theo lớp) để phục vụ quyết định G2 | `leakage_report.md` | TỰ QUYẾT |
| 5.4 | Ngưỡng ở `thresholds` | Thêm 3 ngưỡng heuristic (cần người dùng chốt): `single_feature_f1_flag=0.9`, `na_only_f1_flag=0.5`, `dos_ddos_f1_flag=0.6`; khối `leakage` (cây, số fold, đường dẫn) | `default.yaml` Xác nhận ở G2. | ĐÃ DUYỆT |
| 5.5 | B0 kỳ vọng không ≈ 1,000 (G3) | Đã thấy sớm: RF toàn bộ đặc trưng đạt macro-F1 val 0,3946 (không trọng số), 0,4420 (cân bằng lớp). Chia ngẫu nhiên theo dòng trong train pool cũng chỉ 0,4756. Không phải rò rỉ; các lớp tấn công khó phân biệt ở mức từng packet | `leakage_report.md` (đã vào danh sách hạn chế của spec v1.2) | ĐÃ DUYỆT |

## Phase 6 - Baseline và khung đánh giá

| # | Spec v1.2 nói | Thực tế / thay đổi | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| 6.1 | B1a: RF `class_weight="balanced"` | B1a chỉ có cho RF (sklearn `MLPClassifier` không có `class_weight`; code từ chối tổ hợp này). Bộ chạy: B0-rf, B0-mlp, B1a-rf, B1b-rf, B1b-mlp | `eval/utility.make_classifier` | TỰ QUYẾT |
| 6.2 | `run_id = {config}_{seed}` | `config` đã gồm bộ phân loại (`B0-rf`, `B1b-mlp`); với chế độ 11 lớp id thêm `11class` để hai chế độ không đè nhau (`B0-rf_11class_0`) | `eval/runs.run_id` | TỰ QUYẾT |
| 6.3 | Đối chứng dương MIA: huấn luyện một CVAE cố ý overfit (500 mẫu) | CVAE chưa có (Phase 7). Phase 6 cung cấp `privacy.positive_control(generator, ...)` kèm test bằng bộ sinh sao chép (AUC > 0,9) và bộ sinh độc lập (≈ 0,5). Phase 7 phải gọi nó với CVAE overfit và báo cáo AUC | `tests/test_eval.py` | ĐÃ ĐÓNG (13.19: tấn công có truy cập mô hình phát hiện CVAE overfit, D6c PASS; tấn công trên dữ liệu sinh vẫn không phát hiện, ghi ở hạn chế) |
| 6.4 | Đánh giá trên test thật | Runner từ chối chạy nếu `feature_schema.json` không ghi `fit = {split: train, n_rows}` khớp số dòng train (Phase 4 nay ghi trường này); val chỉ để báo cáo sanity | `baselines.check_fit_on_train` | TỰ QUYẾT |
| 6.5 | `run_experiment.py` ghi `results/runs.csv` (Phase 11) | Sổ chạy đã có từ Phase 6: `eval/runs.py` (`RunLedger`, resume bỏ qua run đã xong, thay thế run cùng id), dự đoán test lưu ở `artifacts/<run_id>/preds/test.npz`; đường dẫn `compute.runs_csv` (Colab trỏ vào Drive) | `eval/runs.py` | TỰ QUYẾT |
| 6.6 | Thư viện | Cài thêm `imbalanced-learn 0.14.2` (có trong `requirements.txt`); `scikit-learn` giữ 1.9.1 | `pip` | ĐÃ DUYỆT |
| 6.7 | W: WGAN-GP tập trung (tuỳ chọn) | Chưa làm (cần `torch`, chưa cài). Bỏ qua trừ khi muốn chứng minh "WGAN-GP nặng hơn CVAE" | | KHÔNG LÀM (người dùng chọn không chạy WGAN-GP, vòng Q1 2026-10-12; ghi ở hạn chế "What was not compared") |
| 6.8 | Kỳ vọng G3 | 15 lượt chạy (5 cấu hình × 3 seed) xong trong khoảng 8 phút; MLP dừng sớm (n_iter 31-95 < 100). Bảng B0/B1 ở `results/reports/g3_baseline.md` | `results/runs.csv` | |


## Phase 7 - CVAE tập trung (B2), Optuna, benchmark

| # | Spec v1.2 nói | Thực tế / thay đổi | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| 7.1 | Sinh: cột số lấy từ decoder (MSE) | <a id="row-71"></a>Decoder MSE cho giá trị trung bình, nên dữ liệu sinh co phương sai và rơi giữa các giá trị rời rạc (`calculated_window_size`: 80 giá trị thật, 3.387 giá trị sinh; `keep_alive` 3 so với 357). [toàn văn ở dưới](#71) | ở dưới | TỰ QUYẾT |
| 7.2 | `generate` trả về cột phân loại lấy từ softmax | Loại các hạng mục có 0 dòng train (OTHER/NONE chết) bằng `dead_category_mask`; có test | `tests/test_models.py::test_generation_is_valid_and_counts_exact` | TỰ QUYẾT |
| 7.3 | Optuna 30 trial, fitness TSTR macro-F1 trên val | Chạy hai lần. Lần 1 (không nhiễu): best 0,4098 (mặc định 0,3912), lưu `artifacts/best_cvae_nonoise.yaml`, `artifacts/optuna_cvae_6class_nonoise.db`. Lần 2 sau khi thêm nhiễu (đường sinh dữ liệu cuối): best 0,4141 tại trial 1 (mặc định 0,3653) -> `configs/best_cvae.yaml`. Chênh lệch giữa các trial tốt nhất nhỏ so với nhiễu 1 seed/trial; trial 0 là cấu hình mặc định để làm mốc | `tune.py`, `configs/best_cvae.yaml` | ĐÃ GHI |
| 7.4 | Early stopping theo loss val | Có (`cvae.patience: 5`, chỉ đếm sau giai đoạn warm-up beta), nhưng chạy tối đa 30 epoch (đúng số epoch đã tune) thay vì 50 của config gốc; `best_cvae.yaml` ghi `epochs: 30` | `models/train.py` | TỰ QUYẾT |
| 7.5 | TSTR: `syn_per_class` | Dùng `tune.syn_per_class` = 5000/lớp (cùng giá trị với fitness của Optuna); TAug nâng mỗi lớp lên `generate.target_per_class` = 20000 | `models/b2.py` | TỰ QUYẾT |
| 7.6 | Gate: C2ST < 0,95 | **KHÔNG ĐẠT**: C2ST ≈ 1,000 ở cả 3 seed (RF phân biệt gần hoàn hảo thật/giả). Từng cột đơn lẻ đã đạt 0,82-0,90 (cửa sổ TCP, độ dài frame, thời gian trong stream) vì tần suất giá trị rời rạc và phân bố thời gian không khớp. Dup rate (0,0001-0,0004 < 0,01) và DCR ratio (0,94-0,96 > 0,5) đạt | `results/reports/b2_cvae.md` | ĐÃ ĐÓNG (không đạt; spec v1.3 bỏ C2ST khỏi điều kiện chặn, kết quả ghi ở hạn chế "Synthetic rows remain distinguishable") |
| 7.7 | Đối chứng dương MIA bằng CVAE overfit (mục 6.3) | <a id="row-77"></a>Làm xong: CVAE overfit trên 498 mẫu (1500 epoch, batch 32, beta 0,01, không DP) cho AUC 0,519, **không phát hiện được**. [toàn văn ở dưới](#77) | ở dưới | ĐÃ GHI (hạn chế phải nêu trong báo cáo cuối) |
| 7.8 | Thư viện | Cài `torch 2.14.1+cpu` (không có CUDA), `optuna 5.0.0`, `opacus 1.6.0`; `numpy 2.3.2` và các thư viện Phase 3-6 không đổi. Mô hình tương thích Opacus (`ModuleValidator` không lỗi, grad_sample đủ cho mọi tham số, có test). `flwr` và `ray` cài ở Phase 8, đã chốt `requirements-lock.txt` (xem 8.1) | `pip` | ĐÃ ĐÓNG ở Phase 8 |
| 7.9 | Benchmark 7.4 | Đo trên CPU (10 luồng): epoch DP-SGD đắt gấp 6,5-9,0 lần epoch thường giữa các lần đo (nhiễu máy; lần đo cuối 9,0); ngoại suy ma trận lõi + Optuna ≈ 3,5-3,8 giờ, không cần cắt giảm. `compute.budget_hours` chưa đặt, SecAgg chưa tính chi phí mật mã | `results/reports/compute_budget.md` | ĐÃ GHI |

#### 7.1

Decoder MSE cho giá trị trung bình, nên dữ liệu sinh co phương sai và rơi giữa các giá trị rời rạc (`calculated_window_size`: 80 giá trị thật, 3.387
giá trị sinh; `keep_alive` 3 so với 357).

Thêm **nhiễu Gauss theo độ lệch chuẩn phần dư tái tạo của từng lớp** (ước lượng trên train, `generate.residual_noise: true`): TSTR macro-F1 trên val
của mô hình seed 0 từ 0,377 lên 0,415.

Thử thêm gán về tập giá trị đã thấy (`snap_support`): val TSTR giảm còn 0,353 và C2ST không đổi, nên tắt (giữ làm tuỳ chọn)

**Bằng chứng:** `models/generate.py` (`GenStats`, `fit_gen_stats`), script chẩn đoán trong phiên

[quay lại dòng trong bảng](#row-71)

#### 7.7

Làm xong: CVAE overfit trên 498 mẫu (1500 epoch, batch 32, beta 0,01, không DP) cho AUC 0,519, **không phát hiện được**. Thử beta 0, 600-1500 epoch:
AUC 0,50-0,51. Đối chứng bằng bộ sao chép trên dữ liệu thật: nhiễu 0 -> 0,977; 0,05σ -> 0,669; 0,2σ -> 0,532.

Kết luận: MIA chỉ phát hiện bản sao sát; AUC ≈ 0,5 của B2 chỉ nói không có dòng sinh nào gần như là bản sao của dòng train, không chứng minh không ghi
nhớ

**Bằng chứng:** `results/reports/b2_cvae.md`, `artifacts/B2_positive_control_6class.json`

[quay lại dòng trong bảng](#row-77)

## Phase 8 - FL non-IID (B3)

| # | Spec v1.2 nói | Thực tế / thay đổi | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| 8.1 | Thư viện Flower; "chốt `pip freeze`" | `flwr 1.39.0` + `ray 2.59.0` (backend mô phỏng). Flower cảnh báo Ray trên Windows là thử nghiệm nhưng chạy ổn (mọi test và 20+ run đều xong). Khoá phiên bản: `requirements-lock.txt` (torch là bản CPU 2.14.1; numpy vẫn 2.3.2). Template lấy bằng `flwr new @flwrlabs/quickstart-pytorch` (cần `PYTHONUTF8=1` trên Windows) | `requirements-lock.txt` | ĐÃ ĐÓNG |
| 8.2 | "Dùng `flwr new` rồi thay mô hình bằng CVAE" | Dùng API tin nhắn của 1.39 (`ServerApp`, `ClientApp`, `FedAvg.start`) nhưng khởi chạy bằng `run_simulation` (Flower ghi là deprecated, chuyển sang `flwr run`) vì cần điều khiển seed/resume/spec từng run bằng mã. Mỗi run chạy trong một tiến trình riêng (`python -m ppfeddata.fl.run`) | `fl/app.py`, `fl/run.py` | TỰ QUYẾT |
| 8.3 | FedAvg có trọng số theo số mẫu | Đúng; client dùng Adam mới mỗi vòng (không giữ trạng thái), beta warm-up theo epoch toàn cục `(vòng-1)*local_epochs+e`. Phản hồi được gộp theo thứ tự mã client: không cố định thứ tự thì hai lần chạy cùng seed lệch nhau từ vòng 3 (thứ tự cộng float32), sau khi sửa hai lần chạy giống hệt từng bit (trọng số chênh 0,0) | `fl/app.py::RoundStrategy.aggregate_train`, `tests/test_fl.py` | ĐÃ SỬA |
| 8.4 | Đánh giá ELBO mỗi 5 vòng | Đúng (`eval_every=5`, kèm vòng 0 và vòng cuối); nhật ký từng vòng ở `artifacts/<run_id>/rounds.jsonl` (thời gian vòng, thời gian từng client, byte/vòng, RAM đỉnh của server, bộ đếm bước từng client) | `fl/app.py` | |
| 8.5 | Test "1 client tương đương B2 (loss val chênh < 5%)" | 1 client x 30 vòng x 1 epoch: val loss 1,7236 so với B2 1,7862, chênh 3,5 % (đạt). Lưu ý B2 dừng sớm còn FL dùng Adam khởi tạo lại mỗi vòng | `results/reports/b3_fl.md` | ĐÃ GHI |
| 8.6 | Kỳ vọng IID hội tụ nhanh hơn non-IID; nếu ngược thì giải thích | <a id="row-86"></a>**Ngược**: val loss sau 30 vòng 1,9075 (alpha=100) so với 1,7638 (alpha=0,5). [toàn văn ở dưới](#86) | `results/reports/b3_fl.md`, `results/figures/fl_convergence.png` | ĐÃ GHI |
| 8.7 | Resume: dừng ở vòng 10, resume tới 20 | Đạt: trọng số chênh 0,0, 20 dòng log, bộ đếm bước từng client bằng nhau. Checkpoint 5 vòng/lần, giữ 2 bản mới nhất, kèm trạng thái RNG và trường `dp_steps` (để trống, Phase 9 sẽ điền) | `tests/test_fl.py`, báo cáo B3 | ĐÃ GHI |
| 8.8 | Thống kê sinh dữ liệu | **`residual_std` (nhiễu theo lớp, 7.1) và hạ tầng sinh dữ liệu B3 được tính từ toàn bộ train pool tại server (mô phỏng)**; trong FL thật đây là thống kê tổng hợp từ client (n, tổng bình phương phần dư theo lớp) và không nằm trong DP-SGD. Phase 9 phải xử lý: hoặc phát hành qua cơ chế DP riêng, hoặc dùng hằng số công khai | `models/generate.py::gen_stats_from_cfg` | ĐÃ XỬ LÝ ở Phase 9 (xem 9.4) |
| 8.9 | Dữ liệu client | Chia theo hàng, không theo TCP stream, nên một stream có thể nằm ở nhiều client; kích thước client rất không đều (seed 1: một client giữ 79 % dòng) | `data/partitions/*.json`, báo cáo B3 | ĐÃ GHI (hạn chế) |
| 8.10 | Chi phí | Vòng 1 mất ~27 giây vì khởi động Ray; từ vòng 2 trung vị 1,6-2,4 giây/vòng (5 client chạy song song). Tổng thời gian client tuần tự đo được cao hơn công thức 7.4 khoảng 28 %. RAM đỉnh chỉ tính tiến trình server | `results/reports/b3_fl.md`, `compute_budget.md` | ĐÃ GHI |

#### 8.6

**Ngược**:

- val loss sau 30 vòng 1,9075 (alpha=100) so với 1,7638 (alpha=0,5).
- Giải thích đã kiểm: với alpha=0,5 client rất lệch kích thước (4.810 đến 40.106 dòng), client lớn vừa chạy nhiều bước hơn vừa có trọng số lớn hơn,
  nên mô hình gộp có 228 bước hiệu dụng mỗi vòng so với 140 của IID.
- Đối chứng IID với 4 epoch cục bộ (281 bước hiệu dụng) cho 1,7669, gần bằng non-IID.
- Phù hợp với giải thích; không tách riêng được ảnh hưởng của lệch nhãn

[quay lại dòng trong bảng](#row-86)

## Phase 9 - DP tại client (M1)

| # | Spec v1.2 nói | Thực tế / thay đổi | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| 9.1 | API Opacus theo phiên bản cài | <a id="row-91"></a>Opacus 1.6.0: `get_noise_multiplier(target_epsilon, target_delta, sample_rate, steps, accountant="rdp")`, `PrivacyEngine.make_private(..., noise_multiplier, max_grad_norm, poisson_sampling=True, noise_generator)`. [toàn văn ở dưới](#91) | `fl/dp_utils.py`, `tests/test_dp.py` | ĐÃ GHI |
| 9.2 | ε tính bằng RDP từ tổng số bước, không dùng `get_epsilon` từng vòng | Đúng: engine tạo lại mỗi vòng, ε tính lại từ (σ_i, q_i, số bước đếm được từ log/checkpoint, `dp_steps` trong checkpoint). Tính σ_i một lần cho cả kế hoạch; **resume đổi kế hoạch (số vòng, ε, δ) làm đổi σ nên bị từ chối** (`RuntimeError`); dùng `stop_after` để mô phỏng ngắt giữa chừng | `fl/run.py::run_fl`, `tests/test_dp.py` | ĐÃ GHI |
| 9.3 | ε của cấu hình = max_i ε_i | Đúng. Đạt ε_i ≤ 1,02 × mục tiêu cho mọi client ở cả 9 run: ε max 0,997-1,000; 4,996-4,999; 9,997-10,000. σ_i từ 0,62 đến 9,22 tuỳ kích thước client và ε | `results/reports/m1_dp.md` | ĐÃ GHI |
| 9.4 | (Phase 8 mục 8.8) nhiễu phần dư theo lớp không được DP bảo vệ | Mỗi mô hình DP được đánh giá hai cách: `-plain` (decoder thuần, hoàn toàn nằm trong ε, là biến thể CHÍNH của đường tiện ích-riêng tư) và biến thể có nhiễu phần dư (78 thang nhiễu tính từ toàn bộ train pool, KHÔNG nằm trong ε, chỉ để so sánh). B3 cũng được đánh giá lại là `B3-plain` | `fl/m1.py` | ĐÃ XỬ LÝ |
| 9.5 | Siêu tham số | Dùng đúng `best_cvae.yaml` (tune không DP, tập trung) và C = 1,0 mặc định cho DP; không tune lại cho DP, không quét C. Có thể là một nguyên nhân của việc chất lượng DP thấp | `configs/default.yaml` | ĐÃ XỬ LÝ một phần: xem 9.11-9.14 |
| 9.6 | Xu hướng kỳ vọng: TSTR macro-F1 giảm khi ε giảm | **Không thấy trong macro-F1**: TSTR-rf 0,201 / 0,189 / 0,198 (ε = 1/5/10) so với 0,386 không DP; chênh lệch giữa các ε nằm trong std giữa các seed (đến 0,05), tức đã chạm sàn ở ε = 10. **Thấy rõ trong val ELBO**: 9,16 / 6,64 / 6,36 so với 2,31 không DP. MIA AUC 0,490 ở mọi ε (kể cả không DP) nên không phân biệt được; đối chứng dương của MIA vốn yếu (mục 7.7) | `results/reports/m1_dp.md` | ĐÃ GHI |
| 9.7 | Kết quả TAug | TAug-rf của M1 ≈ B3 ≈ B0 (0,447-0,448, mọi ε, CI chứa 0): DP không làm giảm TAug **vì ở B2/B3 dữ liệu sinh cũng không cải thiện được so với B0**, không phải vì DP vô hại. Chỉ TAug-mlp có khác biệt có ý nghĩa nhỏ, không cùng chiều giữa các seed | báo cáo M1 | ĐÃ GHI |
| 9.8 | Độ ổn định của mô phỏng | <a id="row-98"></a>Actor Ray chết giữa chừng 2 lần (lần 1 lúc lệnh bị chuyển sang nền sau 10 phút; lần 2 trong run sanity `M1-r20_0`, không có sự kiện nào của tôi); lần 1 làm Flower chạy tiếp 10 vòng chỉ với 1 trong 5 client mà không báo lỗi (run đó đã bị xoá, không dùng). [toàn văn ở dưới](#98) | `fl/app.py`, `fl/run.py`, log vòng | ĐÃ SỬA |
| 9.9 | Chi phí | Mỗi vòng DP mất trung vị ~20 giây so với 1,8 giây của B3 (~11 lần; epoch đơn client đo ở 7.4 là 6,5-9 lần); mỗi run DP ~10-13 phút. Tổng 9 run chính + 3 run sanity + đánh giá hai biến thể ≈ 4,5 giờ trên máy này | `results/reports/m1_dp.md` | ĐÃ GHI |
| 9.10 | Sanity | σ = 0, C = 1e6 so với B3: val loss 1,8028 so với 1,7638, chênh 2,2 % (< 5 %, đạt). Resume DP (dừng ở vòng 10 của kế hoạch 20, rồi tiếp): trọng số chênh 0,0, bộ đếm bước bằng nhau, ε bằng nhau (4,9993) | báo cáo M1 | ĐÃ GHI |
| 9.11 | Tìm siêu tham số riêng cho DP (theo yêu cầu cải thiện DP) | <a id="row-911"></a>Chẩn đoán trước: gradient từng mẫu có chuẩn 4-40 (trung vị 9-17), nên với C = 1 mọi mẫu đều bị cắt; nhiễu mỗi bước ~ σ·√d/B ≈ 1,9 lớn hơn tín hiệu tối đa 1 (d = 105k tham số). [toàn văn ở dưới](#911) | `tune_dp.py`, `configs/best_cvae_dp.yaml` | ĐÃ GHI |
| 9.12 | Kiểm chứng trong FL thật | <a id="row-912"></a>4 ứng viên (trial 18, 21, 17, 7) chạy FL thật ở ε = 5, seed 0; quy tắc chọn đặt trước: max val macro-F1 TSTR-rf, hoà trong 0,01 thì chọn val ELBO thấp hơn (không dùng test). [toàn văn ở dưới](#912) | `fl/m1.py::verify_dp_candidates`, `choose_dp_candidate` | ĐÃ GHI |
| 9.13 | Kết quả sau tune (3 seed, plain decoder, RF TSTR) | <a id="row-913"></a>Val F1: 0,193 -> 0,217 (ε=1), 0,189 -> 0,239 (ε=5), 0,209 -> 0,231 (ε=10); test F1: 0,201 -> 0,227, 0,189 -> 0,245, 0,198 -> 0,229. [toàn văn ở dưới](#913) | `results/reports/m1_dp_tuned.md` | ĐÃ GHI |
| 9.14 | Hạn chế của việc tune | Chọn siêu tham số bằng dữ liệu val thật không riêng tư và không tính vào ε (như tune ở Phase 7); một seed mỗi trial; proxy một client; một ε. Phải nêu trong báo cáo cuối. Chi phí: bộ tuned dùng batch 512 nên chỉ 10.500 bước DP mỗi run và mỗi run 4-5 phút (cấu hình cũ 20.880 bước, 10-13 phút) | `m1_dp_tuned.md` | ĐÃ GHI |

#### 9.1

Opacus 1.6.0: `get_noise_multiplier(target_epsilon, target_delta, sample_rate, steps, accountant="rdp")`,
`PrivacyEngine.make_private(..., noise_multiplier, max_grad_norm, poisson_sampling=True, noise_generator)`.

Tần suất lấy mẫu của loader Poisson là `q = 1/ceil(n/B)` và mỗi epoch có `ceil(n/B)` bước (không phải `B/n` và `n/B` thô); đã kiểm bằng test với
`DPDataLoader` thật. Mở rộng dải bậc RDP (đến 512) không đổi ε, nên cận hiện tại là chặt cho các cấu hình này

[quay lại dòng trong bảng](#row-91)

#### 9.8

Actor Ray chết giữa chừng 2 lần (lần 1 lúc lệnh bị chuyển sang nền sau 10 phút; lần 2 trong run sanity `M1-r20_0`, không có sự
kiện nào của tôi); lần 1 làm Flower chạy tiếp 10 vòng chỉ với 1 trong 5 client mà không báo lỗi (run đó đã bị xoá, không
dùng).

Đã thêm: dừng ngay nếu một vòng thiếu phản hồi (`require_all_replies`) và `run_fl` tự chạy lại từ checkpoint tối đa 2 lần (kết quả resume khớp tuyệt
đối, đã kiểm). Cả 9 run chính có đủ 5/5 client ở mọi vòng (kiểm từ log)

[quay lại dòng trong bảng](#row-98)

#### 9.11

Chẩn đoán trước: gradient từng mẫu có chuẩn 4-40 (trung vị 9-17), nên với C = 1 mọi mẫu đều bị cắt; nhiễu mỗi bước ~ σ·√d/B ≈ 1,9 lớn hơn tín hiệu tối
đa 1 (d = 105k tham số).

Optuna 24 trial (`tune_dp.py`, mô phỏng một client 20 % dữ liệu theo đúng đường mã FL, fitness = val macro-F1 TSTR-rf bằng decoder thuần, chỉ dùng
val). Proxy tái hiện đúng vấn đề: trial gốc cho val F1 0,2075 và ELBO 5,99 (FL thật 0,19-0,20 và 6,6). Tốt nhất: hidden (128, 64), batch 512, lr
3,9e-3, C = 5,87, β = 0,33

[quay lại dòng trong bảng](#row-911)

#### 9.12

4 ứng viên (trial 18, 21, 17, 7) chạy FL thật ở ε = 5, seed 0; quy tắc chọn đặt trước: max val macro-F1 TSTR-rf, hoà trong 0,01 thì chọn val ELBO thấp
hơn (không dùng test). Trial 21 thắng (val F1 0,242, ELBO 4,90 so với cấu hình cũ 0,216 và 5,16).

Trial 7 (batch 1024, rộng 256) mất actor Ray ở vòng 4 trong cả 3 lần thử, chưa chẩn đoán được (có thể do bộ nhớ cho gradient từng mẫu của 5 client
chạy cùng lúc), bị loại

[quay lại dòng trong bảng](#row-912)

#### 9.13

Val F1: 0,193 -> 0,217 (ε=1), 0,189 -> 0,239 (ε=5), 0,209 -> 0,231 (ε=10); test F1: 0,201 -> 0,227, 0,189 -> 0,245, 0,198 -> 0,229. Cải thiện cùng
chiều ở cả 3 mức ε và ở cả 3 seed của ε = 5, nhưng ở ε = 1 và 10 nhỏ hơn std giữa seed (0,03-0,05).

Val ELBO: 9,16 -> 8,35, 6,64 -> 5,93, 6,36 -> 6,97 (xấu hơn ở ε = 10 do seed 1; không đơn điệu theo ε). Tune làm ở ε = 5 nên ε = 5 là điểm "trong mẫu"
của việc tune.

Vẫn thấp hơn rất nhiều so với không DP (TSTR-rf 0,386, ELBO 2,31): sàn không do siêu tham số chưa tune mà do bản chất nhiễu DP trên mô hình 100k tham
số với client nhỏ

[quay lại dòng trong bảng](#row-913)

## Phase 10 - SecAgg (M2) và DP + SecAgg (M3)

| # | Spec v1.2 nói | Thực tế / thay đổi | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| 10.1 | `SecAggPlusWorkflow` phía server và `secaggplus_mod` phía client, bắt đầu từ ví dụ `flwr new @flwrlabs/flower-secure-aggregation`; API cần xác minh theo phiên bản cài | <a id="row-101"></a>Flower 1.39.0 có cả hai (`flwr.server.workflow.SecAggPlusWorkflow`, `flwr.client.mod.secaggplus_mod`) nhưng workflow thuộc **API cũ** (đòi `LegacyContext`, `Strategy` cũ, `GridClientProxy`, layout bản ghi FitIns/FitRes cũ), còn B3/M1 dùng API thông điệp mới. [toàn văn ở dưới](#101) | `fl/secagg.py`, `fl/app.py::train_secagg`, `tests/test_secagg.py` | ĐÃ GHI |
| 10.2 | `num_shares` = số client, `reconstruction_threshold` = 3; các tham số khác để mặc định rồi kiểm tra | <a id="row-102"></a>Đã đọc mã nguồn: `num_shares` = số mảnh bí mật của mỗi client (bằng số láng giềng; với 5 client và 5 mảnh đồ thị láng giềng đầy đủ, như SecAgg gốc), `threshold` = số mảnh tối thiểu để khôi phục (ràng buộc: threshold < num_shares, num_shares > 2), nên 5/3 chịu tối đa 2 client rớt mỗi vòng. [toàn văn ở dưới](#102) | ở dưới | ĐÃ GHI |
| 10.3 | Kiểm tra max abs(w) < `clipping_range`, nếu vượt thì tăng hoặc cảnh báo | <a id="row-103"></a>Lần chạy đầu với mặc định 8: M2 seed 1 có \|w\| đến **11,37** (`out.weight`; 49/150 cập nhật vượt 8 theo tiêu chí thô của spec). [toàn văn ở dưới](#103) | ở dưới | ĐÃ SỬA |
| 10.4 | T-SA1: max abs(Δ) ≤ 1e-4; hiệu macro-F1 trong std giữa seed | <a id="row-104"></a>**Một lần tổng hợp, cùng đầu vào** (client ghi cập nhật thật ra file riêng ngoài giao thức; server so với trung bình có trọng số float64): sai lệch lớn nhất qua 30 vòng × 105.564 tham số = **3,6e-5** (cận 4,3e-5). [toàn văn ở dưới](#104) | báo cáo mục T-SA1 | ĐÃ GHI |
| 10.5 | T-SA2: vector đã mask có \|ρ\| < 0,05 với cập nhật thật và xấp xỉ đều (KS) | <a id="row-105"></a>Móc được (bọc lưới `TapGrid`, giữ vector server nhận ở giai đoạn 2 cho vòng 1-3, 5 client, 15 vector × 105.564 tham số): \|ρ\| lớn nhất **0,0070**; thống kê KS lớn nhất **0,0039** (mẫu đều cùng cỡ cho ~0,0027), p nhỏ nhất 0,08. [toàn văn ở dưới](#105) | báo cáo mục T-SA2, `tests/test_secagg.py` | ĐÃ GHI |
| 10.6 | T-SA3 (tuỳ chọn): một client rớt, tổng hợp vẫn xong nếu còn ≥ ngưỡng | <a id="row-106"></a>Đạt trong mô phỏng Flower thật: client 3 ném ngoại lệ ở vòng 2 → số client mỗi vòng [5, 4, 5], sai lệch so với trung bình có trọng số của 4 client còn lại 4,3e-5 (cận 5,1e-5). [toàn văn ở dưới](#106) | báo cáo mục T-SA3 | ĐÃ GHI |
| 10.7 | Overhead = thời gian/vòng SecAgg ÷ thời gian/vòng thường; byte/vòng | <a id="row-107"></a>Trung vị vòng 2+ trên 3 seed: B3 1,82 s, M2 2,07 s (**×1,14**, ngưỡng heuristic 3,0). [toàn văn ở dưới](#107) | báo cáo mục Cost | ĐÃ GHI |
| 10.8 | M3 = DP (Phase 9) + SecAgg, ghi ε thực đạt | <a id="row-108"></a>Dùng bộ siêu tham số DP đã chọn (M1d-t21, mục 9.12) ở ε = 5, 3 seed: ε max **4,996 / 4,998 / 4,999** (mục tiêu 5; số bước đếm giống hệt M1, SecAgg không vào sổ ε, không tuyên bố khuếch đại riêng tư). macro-F1 plain decoder M3 so với M1d: TSTR-rf 0,2565 ± 0,0313 so với 0,2451 ± 0,0039; TSTR-mlp 0,2556 so với 0,2576; TAug-rf 0,4476 so với 0,4467; TAug-mlp 0,3355 so với 0,3411, đều trong std giữa seed. [toàn văn ở dưới](#108) | báo cáo mục M3 | ĐÃ GHI (hạn chế nêu rõ) |
| 10.9 | Thông tin Flower gửi rõ | <a id="row-109"></a>`num_examples` và dict metrics của FitRes đi **không mã hoá** trong cài đặt của Flower (server biết `n_i`, công khai trong nghiên cứu này). [toàn văn ở dưới](#109) | `fl/secagg.py`, `fl/app.py` | ĐÃ GHI |
| 10.10 | Tái lập | Lượng tử hóa của Flower dùng làm tròn ngẫu nhiên từ RNG toàn cục của numpy; client gieo lại RNG này từ (seed, vòng, client) ngay trước khi mod chạy. Kết quả: mask ngẫu nhiên (`os.urandom`) triệt tiêu chính xác nên run SecAgg tái lập từng bit (val loss M2 seed 0 giống hệt giữa hai run: 1,7772) và resume khớp tuyệt đối (test mô phỏng, chênh < 1e-6) | `tests/test_secagg.py` | ĐÃ GHI |
| 10.11 | Lỗi phát hiện khi kiểm tra | <a id="row-1011"></a>`run_fl` ghi đè `spec.json` của một run **đã xong** bằng spec mới, nên spec của run đối chứng nhiễu ghi sai σ (phát hiện vì sai lệch giữa JSON và spec). [toàn văn ở dưới](#1011) | `fl/run.py`, `tests/test_fl.py`, `tests/test_secagg.py` | ĐÃ SỬA |
| 10.12 | Hạn chế phải nêu trong báo cáo cuối | <a id="row-1012"></a>(1) SecAgg bảo vệ cập nhật từng client trước server trung thực-nhưng-tò mò, không giảm rò rỉ từ mô hình toàn cục (việc của DP); M2 không có đảm bảo hình thức. [toàn văn ở dưới](#1012) | báo cáo mục Limitations | ĐÃ GHI |

#### 10.1

Flower 1.39.0 có cả hai (`flwr.server.workflow.SecAggPlusWorkflow`, `flwr.client.mod.secaggplus_mod`) nhưng workflow thuộc **API cũ** (đòi
`LegacyContext`, `Strategy` cũ, `GridClientProxy`, layout bản ghi FitIns/FitRes cũ), còn B3/M1 dùng API thông điệp mới.

Cách làm: giữ nguyên vòng lặp ServerApp của B3 (validation, log vòng, checkpoint, resume) và mỗi vòng gọi **nguyên bản** `SecAggPlusWorkflow` qua một
`Strategy` cũ tối thiểu (`secagg.run_rounds`); client dùng cùng hàm huấn luyện (thường hoặc DP-SGD) bọc trong `secaggplus_mod`.

Chạy được trong mô phỏng Ray trên Windows, nên **không cần phương án dự phòng `secagg_sim.py`**. Không chạy
`flwr new @flwrlabs/flower-secure-aggregation` (cần tải template từ mạng); thay vào đó đọc mã nguồn của workflow và mod đã cài để dựng vòng lặp

[quay lại dòng trong bảng](#row-101)

#### 10.2

Đã đọc mã nguồn: `num_shares` = số mảnh bí mật của mỗi client (bằng số láng giềng; với 5 client và 5 mảnh đồ thị láng giềng đầy đủ, như SecAgg
gốc), `threshold` = số mảnh tối thiểu để khôi phục (ràng buộc: threshold < num_shares, num_shares > 2), nên 5/3 chịu tối đa 2 client rớt mỗi
vòng.

`quantization_range` 2^22 và `modulus_range` 2^32 giữ mặc định. **`max_weight` mặc định 1000 phải nâng lên 100.000**: client có 500
đến ~70.000 dòng, nếu `n_i` > `max_weight` thì trọng số FedAvg bị cắt (test cho sai lệch > 1e-2). Đây là cận trên công khai của
`n_i`.

Cận lỗi cứng của lượng tử hóa ngẫu nhiên = (số client) × 2·clip/2^22 ÷ Σ(n_i/max_weight) = 4,3e-5 với Σ n_i = 88.500 (đạt gate
1e-4)

**Bằng chứng:** `configs/default.yaml`, `secagg.quantization_error_bound`, `tests/test_secagg.py`

[quay lại dòng trong bảng](#row-102)

#### 10.3

Lần chạy đầu với mặc định 8: M2 seed 1 có \|w\| đến **11,37** (`out.weight`; 49/150 cập nhật vượt 8 theo tiêu chí thô của spec). Giá trị bị lượng tử
hóa là giá trị **đã nhân trọng số** w·n_i/max_weight; của client lớn nhất là 7,91, tức thấp hơn 8 chỉ 1 % nên chưa bị cắt nhưng không còn biên an
toàn.

Theo quy tắc của spec đã nâng `clipping_range` lên **16** và chạy lại toàn bộ Phase 10 (kết quả lần đầu giữ ở `artifacts/_clip8`, không dùng). Với 16:
abs(w) tối đa M2 = 6,69 / 10,22 / 7,45, giá trị có trọng số tối đa 2,68 / 7,11 / 3,76; M3 (trọng số DP nhỏ hơn) 1,58 / 1,64 / 1,35. Cận lỗi lượng tử
4,3e-5.

Kiểm tra mỗi cập nhật ở mỗi vòng, ghi ra file ngoài giao thức

**Bằng chứng:** `results/reports/m2_m3_secagg.md`, `artifacts/<run>/clip_check_c*.jsonl`

[quay lại dòng trong bảng](#row-103)

#### 10.4

**Một lần tổng hợp, cùng đầu vào** (client ghi cập nhật thật ra file riêng ngoài giao thức; server so với trung bình có trọng số float64): sai lệch
lớn nhất qua 30 vòng × 105.564 tham số = **3,6e-5** (cận 4,3e-5).

**Mô hình toàn cục M2 so với B3 cùng seed**: sau vòng 1 chênh 3,3e-5, nhưng sau 30 vòng max 5,5 và trung bình 6,7e-2.

Đây KHÔNG phải lỗi tổng hợp: hai run FedAvg thường cộng nhiễu Gaussian cỡ sai số lượng tử hóa (std 7,6e-6) cho cùng đường cong lệch (trung bình 6,9e-2
và 7,1e-2 so với B3, 7,0e-2 giữa hai run nhiễu; vòng 2: 9e-4 ở cả ba).

Tức huấn luyện FL ở đây **rất nhạy** với nhiễu 1e-5 (Adam khởi tạo lại mỗi vòng); val ELBO cuối: B3 1,764; M2 1,777; nhiễu 1,774 và 1,792.
macro-F1 (3 seed): M2 − B3 = +0,0018 (TSTR-rf), −0,0033 (TSTR-mlp), 0,0000 (TAug-rf), +0,0046 (TAug-mlp), đều trong std giữa seed
(0,006-0,015).

Từng seed có chênh TSTR-rf +0,028 / 0,000 / −0,023 (CI bootstrap loại 0 ở 2 seed, trái dấu); ở seed 0 các run chỉ khác nhau do nhiễu cũng chênh +0,037
và +0,028 so với B3

[quay lại dòng trong bảng](#row-104)

#### 10.5

Móc được (bọc lưới `TapGrid`, giữ vector server nhận ở giai đoạn 2 cho vòng 1-3, 5 client, 15 vector × 105.564 tham số): \|ρ\| lớn nhất **0,0070**;
thống kê KS lớn nhất **0,0039** (mẫu đều cùng cỡ cho ~0,0027), p nhỏ nhất 0,08.

Đối chứng dương: vector chưa mask cho ρ = 1,0000 và KS ≈ 1, nên phép thử phân biệt được. Cả tổng của năm vector đã mask vẫn là nhiễu
(mask riêng chưa bị gỡ cho đến giai đoạn unmask), kiểm bằng test. Hạn chế: chỉ là kiểm thống kê trên mô phỏng, không phải chứng minh bảo
mật

[quay lại dòng trong bảng](#row-105)

#### 10.6

Đạt trong mô phỏng Flower thật: client 3 ném ngoại lệ ở vòng 2 → số client mỗi vòng [5, 4, 5], sai lệch so với trung bình có trọng số của 4
client còn lại 4,3e-5 (cận 5,1e-5). Test cùng process (workflow + mod thật): rớt 2 client vẫn xong (còn 3 = ngưỡng), rớt 3 thì giao thức
dừng.

Trong các thí nghiệm chính một vòng thiếu client **làm run dừng** rồi resume từ checkpoint (để kế hoạch và sổ ε của DP đúng thiết
kế)

[quay lại dòng trong bảng](#row-106)

#### 10.7

Trung vị vòng 2+ trên 3 seed: B3 1,82 s, M2 2,07 s (**×1,14**, ngưỡng heuristic 3,0). M3 so với M1 cùng cấu hình DP: 8,29 s so với 8,07 s
(×1,03).

Ba giai đoạn chỉ có giao thức (setup, share keys, unmask) mỗi giai đoạn ~0,10 s: đó là chu kỳ hỏi `pull_interval = 0,1 s` của lưới trong bộ nhớ của
Flower (đọc từ mã nguồn), không phải chi phí mật mã; giai đoạn mang yêu cầu huấn luyện 1,61 s gồm cả huấn luyện.

Byte đo trên lưới (kích thước protobuf): M2 6,40 MB/vòng so với 4,22 MB tải trọng float32 của B3 (×1,52); Flower gửi vector đã mask
dạng int64 (8 byte/tham số) dù modulus 2^32 chỉ cần 4 byte. Mô phỏng một máy: không đo độ trễ mạng; thời gian tuyệt đối đặc thù cho máy
này

[quay lại dòng trong bảng](#row-107)

#### 10.8

Dùng bộ siêu tham số DP đã chọn (M1d-t21, mục 9.12) ở ε = 5, 3 seed:

- ε max **4,996 / 4,998 / 4,999** (mục tiêu 5; số bước đếm giống hệt M1, SecAgg không vào sổ ε, không tuyên bố khuếch đại riêng tư). macro-F1 plain
  decoder M3 so với M1d: TSTR-rf 0,2565 ± 0,0313 so với 0,2451 ± 0,0039;
- TSTR-mlp 0,2556 so với 0,2576;
- TAug-rf 0,4476 so với 0,4467;
- TAug-mlp 0,3355 so với 0,3411, đều trong std giữa seed.

Val ELBO khớp ở seed 0 và 2 (4,87 so với 4,90; 5,36 so với 5,35) nhưng seed 1 chênh 9,24 so với 7,54: run M1d cộng nhiễu 7,6e-6 (không SecAgg) cho
8,04, tức DP với client chiếm 79 % dữ liệu cũng phản ứng mạnh với nhiễu 1e-5; chỉ một lần rút đối chứng nên chưa kết luận được 9,24 có nằm trong độ
phân tán đó. Chưa chạy M3 với siêu tham số Phase 7 (chỉ M3d)

[quay lại dòng trong bảng](#row-108)

#### 10.9

`num_examples` và dict metrics của FitRes đi **không mã hoá** trong cài đặt của Flower (server biết `n_i`, công khai trong nghiên cứu
này). Client chỉ gửi partition-id, số bước và thời gian; **không gửi loss huấn luyện cục bộ** (log vòng của M2/M3 ghi
`train_loss = null`).

Hai kênh chẩn đoán ngoài giao thức chỉ tồn tại trong mô phỏng: file kiểm clipping (mọi run) và file cập nhật thật (chỉ run kiểm `*-chk`,
`*-drop`)

[quay lại dòng trong bảng](#row-109)

#### 10.11

`run_fl` ghi đè `spec.json` của một run **đã xong** bằng spec mới, nên spec của run đối chứng nhiễu ghi sai σ (phát hiện vì sai lệch giữa JSON và
spec). Đã sửa (run xong giữ spec lúc chạy) + test; các run đối chứng bị ảnh hưởng đã xoá và chạy lại.

Ghi nhận thêm: test thống kê T-SA2 với vector nhỏ (1.545 tham số) không ổn định (mask ngẫu nhiên, sai chuẩn của ρ ~ 0,025), nên test dùng vector
100.500 tham số như mô hình thật

[quay lại dòng trong bảng](#row-1011)

#### 10.12

- (1) SecAgg bảo vệ cập nhật từng client trước server trung thực-nhưng-tò mò, không giảm rò rỉ từ mô hình toàn cục (việc của DP); M2 không có đảm bảo
  hình thức.
- (2) Không kiểm client/server độc hại, thông đồng quá ngưỡng, độ trễ mạng.
- (3) Chưa kiểm toán cài đặt mật mã của Flower.
- (4) Dải cắt 16 chọn sau khi thấy trọng số; mô hình hay huấn luyện dài hơn có thể vượt.
- (5) Huấn luyện FL nhạy với nhiễu 1e-5 nên chênh lệch giữa hai run bất kỳ không bit-đồng nhất (khác phần cứng, số luồng) cỡ ±0,03 macro-F1 ở TSTR;
  std giữa seed đã bao gồm phần này

[quay lại dòng trong bảng](#row-1012)

## Phase 11 - Điều phối thí nghiệm và tổng hợp (G4)

| # | Spec v1.2 nói | Thực tế / thay đổi | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| 11.1 | `configs/exp/`: 1 file / cấu hình thí nghiệm (B0..M3) | <a id="row-111"></a>Đã tạo 20 file: 10 cấu hình của ma trận spec (B0, B1a, B1b, B2, B3, M1-eps1/5/10, M2, M3), nhóm `reference` (B3-plain = điểm ε = ∞; `M1p7-eps*` = họ siêu tham số Phase 7) và nhóm `extension` (A1 với α = 0,1 và 10 có runner; A2-A5 đánh dấu `needs_data`, chưa có runner vì cần chạy lại Phase 3-4). [toàn văn ở dưới](#111) | `configs/exp/*.yaml`, `tests/test_experiment.py` | ĐÃ GHI |
| 11.2 | `run_experiment.py` ghi `results/runs.csv`, resume bỏ qua run xong và nạp lại run dở | <a id="row-112"></a>Sổ chạy đã có từ Phase 6 (mục 6.5), nên `run_experiment.py` là lớp điều phối … [toàn văn ở dưới](#112) | `run_experiment.py`, `tests/test_experiment.py` | ĐÃ GHI |
| 11.3 | Ma trận ghi M1-ε1/5/10 và M3 | Họ DP chính của ma trận là họ có siêu tham số riêng cho DP (`M1d-t21`, `M3d-t21`; mục 9.11-9.14) vì rẻ hơn và tốt hơn nhẹ; họ Phase 7 (`M1-eps*`) giữ làm bảng tham chiếu. M3 chỉ chạy họ này (chưa chạy với siêu tham số Phase 7). Mỗi mô hình DP có hai biến thể đánh giá: `plain` (số chính, nằm trong ε) và có nhiễu phần dư (ngoài ε) | `configs/exp/M1-eps*.yaml`, `M3.yaml`, báo cáo cuối mục 7-8 | TỰ QUYẾT (nêu là mặc định ở cuối Phase 10; người dùng trả lời "tiếp tục") |
| 11.4 | G4: chạy thử 1 seed cho mọi cấu hình, người dùng đồng ý rồi mới chạy đủ 3 seed | <a id="row-114"></a>Cả 3 seed của mọi cấu hình đã chạy xong ở Phase 6-10 (mỗi phase có gate riêng) nên G4 không còn bảo vệ khỏi một lần chạy 3 seed hỏng. [toàn văn ở dưới](#114) | `results/reports/g4_trial.md` | ĐÃ QUYẾT: người dùng chọn giữ kết quả hiện có (không chạy lại seed 1-2) và chạy A1; không chạy A2-A5 |
| 11.5 | `config_hash` trong sổ | <a id="row-115"></a>Sổ có 5 cặp (hash, commit) vì file config lớn dần theo phase: B0/B1 (`9481b098ba11`, commit 49ace43) chạy trước khi thêm `cvae.patience`, `generate.residual_noise/snap_*`, `eval.smote`, `tune.epochs`, `compute.runs_csv`, `secagg.max_weight` và đổi `secagg.clipping_range`; git diff cho thấy chỉ có khóa mới và các khóa mà B0/B1 đọc (`eval.rf`, `eval.mlp`, `generate.target_per_class`) không đổi. [toàn văn ở dưới](#115) | báo cáo cuối mục 1, `g4_trial.md` | ĐÃ GHI |
| 11.6 | (kết quả trial) | <a id="row-116"></a>Trial seed 0, cả 10 cấu hình, **39,9 phút** (B0 0,5; B1a 0,0; B1b 1,4; B2 2,0; B3 3,0; M2 3,3; M1-eps1 8,9 gồm đánh giá B3-plain; M1-eps5 6,6; M1-eps10 7,1; M3 7,1), 0 lỗi. [toàn văn ở dưới](#116) | `results/reports/g4_trial.md` | ĐÃ GHI |
| 11.7 | Thời gian/vòng | Trong trial các vòng nhanh hơn 3-14 % so với lúc chạy ở các phase trước (B3 1,41 so với 1,64 s; M2 1,68 so với 1,85; M1 6,7-7,2 so với 7,0-8,2; M3 7,31 so với 7,53), tức tỉ lệ M2/B3 là 1,19 trong trial và 1,13 ở các run cũ: tỉ lệ overhead dao động cỡ ±0,05 giữa các phiên; trial có chạy song song script nhỏ và test nên chỉ là số chỉ thị | `g4_trial.md` | ĐÃ GHI |
| 11.8 | `aggregate.py`: `summary.csv`, 6 hình, `final_report.md` sinh tự động | <a id="row-118"></a>Đã làm: `results/summary.csv` (85 cấu hình sổ, mean ± std ddof = 0 theo seed, thêm thời gian vòng trung vị lấy từ log vòng FL), 6 hình (macro-F1 theo cấu hình; recall lớp hiếm = lớp có ≤ 5000 dòng train; utility-privacy kèm MIA và DCR theo ε; độ trung thực theo ε; overhead; Pareto với kích thước điểm = thời gian/vòng so với B3), `final_report.md` (bảng và hình lấy từ sổ/log/config, không số nào gõ tay). [toàn văn ở dưới](#118) | ở dưới | ĐÃ GHI |
| 11.9 | Mở rộng A1-A5 (chỉ làm nếu còn thời gian) | <a id="row-119"></a>**A1 đã chạy** sau G4 (`run --stage full --groups extension --only A1-a0.1 A1-a10 --approve-g4`): `A1-a0.1` và `A1-a10` x 3 seed, 6 mục `done`, 18,5 phút (3,0 / 3,8 / 3,4 / 2,5 / 2,7 / 3,1), 24 dòng sổ mới (239 lên 263), 239 dòng cũ không đổi giá trị nào, không thêm cột; config hash `d94d6fe867ac`, commit `252df9f`. [toàn văn ở dưới](#119) | ở dưới | A1, A4, A5 XONG (13.17); A3 cho FedDP-Marginal và B0 (O4.2b), cho CVAE (R.6); A2 XONG (R.6) |

#### 11.1

Đã tạo 20 file: 10 cấu hình của ma trận spec (B0, B1a, B1b, B2, B3, M1-eps1/5/10, M2, M3), nhóm `reference` (B3-plain = điểm ε = ∞; `M1p7-eps*` =
họ siêu tham số Phase 7) và nhóm `extension` (A1 với α = 0,1 và 10 có runner; A2-A5 đánh dấu `needs_data`, chưa có runner vì cần chạy lại Phase
3-4).

`load_matrix` kiểm lược đồ (id = tên file, kind, group hợp lệ); mỗi file ghi `est_minutes` (ước lượng thô, thay bằng số đo từ sổ khi
có)

[quay lại dòng trong bảng](#row-111)

#### 11.2

Sổ chạy đã có từ Phase 6 (mục 6.5), nên `run_experiment.py` là lớp điều phối: `plan` so ma trận với sổ và artifacts
(done / partial / todo, tính cả dòng sổ thiếu file dự đoán và FL có checkpoint), `execute` chạy phần thiếu theo thứ tự
rẻ trước, mỗi cấu hình gọi lại runner của phase tương ứng (resume ở mức run và FL), một cấu hình lỗi không dừng các cấu
hình khác (ghi `failed` / `incomplete` rồi báo cuối phiên), trạng thái phiên ghi ở
`artifacts/experiment_status_<mode>.json`.

Dùng `run_b2_seed` thay cho `run_b2`: đối chứng dương MIA là việc một lần cho mỗi label mode, không thuộc một seed

[quay lại dòng trong bảng](#row-112)

#### 11.4

Cả 3 seed của mọi cấu hình đã chạy xong ở Phase 6-10 (mỗi phase có gate riêng) nên G4 không còn bảo vệ khỏi một lần chạy 3 seed hỏng. Xử
lý:

- (1) G4 được mã hoá vào công cụ: `--stage trial` chạy 1 seed trong workspace tách biệt (`artifacts/_trial`, sổ riêng, không đụng kết quả đã có),
  `--stage full` ném `PermissionError` nếu thiếu `--approve-g4` (có test);
- (2) trial = chạy lại **từ đầu** cả ma trận seed 0 bằng một lệnh rồi so với sổ hiện có;
- (3) câu hỏi G4 chuyển thành: giữ kết quả hiện có hay chạy lại seed 1-2 trong workspace sạch, và chạy phần mở rộng nào

[quay lại dòng trong bảng](#row-114)

#### 11.5

Sổ có 5 cặp (hash, commit) vì file config lớn dần theo phase: B0/B1 (`9481b098ba11`, commit 49ace43) chạy trước khi thêm `cvae.patience`,
`generate.residual_noise/snap_*`, `eval.smote`, `tune.epochs`, `compute.runs_csv`, `secagg.max_weight` và đổi `secagg.clipping_range`; git diff cho
thấy chỉ có khóa mới và các khóa mà B0/B1 đọc (`eval.rf`, `eval.mlp`, `generate.target_per_class`) không đổi.

Mỗi cấu hình có đúng một hash và một commit trên 3 seed (báo cáo cuối kiểm và in ra). Trial dùng một hash duy nhất
(`cc0e8aceeaa8`)

[quay lại dòng trong bảng](#row-115)

#### 11.6

Trial seed 0, cả 10 cấu hình, **39,9 phút** (B0 0,5; B1a 0,0; B1b 1,4; B2 2,0; B3 3,0; M2 3,3; M1-eps1 8,9 gồm đánh giá B3-plain; M1-eps5 6,6;
M1-eps10 7,1; M3 7,1), 0 lỗi.

**53/53 dòng sổ giống hệt kết quả đã có ở mọi chỉ số** (macro-F1, balanced acc, PR-AUC, recall từng lớp, C2ST, Wasserstein, JS, DCR, trùng lặp, MIA,
ε, σ) và **trọng số cuối của cả 6 run FL bằng nhau tuyệt đối** (chênh 0,0), dù 5 cặp (hash, commit) khác nhau.

Khác duy nhất: số byte đếm trên dây của run SecAgg lệch tối đa 33 byte (5e-6 tương đối) vì kích thước thông điệp phụ thuộc khóa ngẫu nhiên và node id.
Kết luận: toàn pipeline tái lập từng bit từ đầu bằng một lệnh

[quay lại dòng trong bảng](#row-116)

#### 11.8

Đã làm: `results/summary.csv` (85 cấu hình sổ, mean ± std ddof = 0 theo seed, thêm thời gian vòng trung vị lấy từ log vòng FL), 6 hình (macro-F1 theo
cấu hình; recall lớp hiếm = lớp có ≤ 5000 dòng train; utility-privacy kèm MIA và DCR theo ε; độ trung thực theo ε; overhead; Pareto với kích thước
điểm = thời gian/vòng so với B3), `final_report.md` (bảng và hình lấy từ sổ/log/config, không số nào gõ tay).

Quy ước: DP hiển thị bằng decoder `plain`; ε = ∞ là B3-plain; byte/vòng chuẩn hoá theo số tham số vì mô hình DP-tuned
nhỏ hơn mô hình B3/M2. Mục "Diễn giải" (R1-R6, cờ đỏ, khuyến nghị) **chưa áp dụng**, thuộc Phase 12, báo cáo ghi rõ điều
này

**Bằng chứng:** `aggregate.py`, `results/reports/final_report.md`, `tests/test_aggregate.py`

[quay lại dòng trong bảng](#row-118)

#### 11.9

**A1 đã chạy** sau G4 (`run --stage full --groups extension --only A1-a0.1 A1-a10 --approve-g4`): `A1-a0.1` và `A1-a10` x 3 seed, 6 mục `done`, 18,5
phút (3,0 / 3,8 / 3,4 / 2,5 / 2,7 / 3,1), 24 dòng sổ mới (239 lên 263), 239 dòng cũ không đổi giá trị nào, không thêm cột; config hash `d94d6fe867ac`,
commit `252df9f`.

Phân hoạch khả thi cả 3 seed (client nhỏ nhất 917 dòng, lớn nhất 71.140; chỉ alpha = 0,1 seed 0 phải rút 4 lần, các phân hoạch khác 1
lần).

Kết quả (macro-F1 test, mean ± std 3 seed; bảng đầy đủ ở mục 8b của báo cáo cuối), alpha 0,1 / 0,5 (= B3) / 10:

- TSTR-rf 0,3316 ± 0,0211 / 0,3961 ± 0,0146 / 0,4132 ± 0,0053;
- TSTR-mlp 0,3472 / 0,4199 / 0,4216;
- TAug-rf 0,4478 / 0,4478 / 0,4472 (không đổi theo alpha);
- val loss FL cuối 3,62 ± 0,63 / 2,31 ± 0,70 / 1,81 ± 0,05;
- recall trung bình 4 lớp hiếm (TSTR-rf) 0,290 / 0,336 / 0,348;
- C2ST từ 0,999 trở lên ở cả ba.

Theo từng seed (TSTR-rf): alpha 0,1 thấp hơn B3 ở cả 3 seed (chênh -0,022, -0,066, -0,106), còn alpha 10 chỉ cao hơn B3 ở 2 trong 3 seed (+0,036,
+0,026, -0,010): chênh B3 và alpha 10 cỡ độ lệch chuẩn theo seed, chỉ mức giảm ở alpha 0,1 là nhất quán. Lưu ý khi đọc:

- (1) alpha đổi cả kích thước client lẫn số bước tối ưu hiệu dụng mỗi vòng (356 / 308 / 144, xem 8.6), nên không tách riêng được tác động của độ lệch
  nhãn;
- (2) mỗi seed rút phân hoạch riêng, std gồm cả phân hoạch;
- (3) siêu tham số là của B2/B3, không tinh chỉnh lại cho từng alpha;
- (4) diễn giải thuộc Phase 12.
  - Sửa nhỏ cùng lúc:
    - `_r_a1` bỏ khoá thừa `dirichlet_alpha` (cột `alpha` đã có từ `fl_extra`, nên sổ không thêm cột);
    - `est_minutes` của A1 từ 6 xuống 3 phút theo số đo của B3 (trial 3,0 phút/seed);
    - mục 8b của báo cáo thêm kích thước client, bước hiệu dụng, val loss, C2ST, Wasserstein, recall lớp hiếm;
    - thêm 2 test (nối dây runner A1, mục 8b).
  - **A2-A5 không chạy**: cần chạy lại Phase 3-4 (hạn mức khác, `split_seed` khác, `max_rows_per_stream`) nên chưa có runner; chi phí chưa
    đo

**Bằng chứng:** `results/reports/final_report.md` mục 8b, `artifacts/experiment_status_6class.json`, `configs/exp/A*.yaml`,
`tests/test_experiment.py`, `tests/test_aggregate.py`

[quay lại dòng trong bảng](#row-119)

## Phase 12 - Quy tắc diễn giải, cờ đỏ, khuyến nghị

| # | Spec v1.2 nói | Thực tế / thay đổi | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| 12.1 | Ngưỡng nằm ở `thresholds` (🔶 heuristic, người dùng chốt) | <a id="row-121"></a>Thêm 4 khoá vào `thresholds` của `configs/default.yaml`: `eps_max_recommend: 5.0` (quy tắc khuyến nghị; spec ghi số 5 trực tiếp), `seed_std_redflag: 0.05` (cờ đỏ std giữa seed; `seed_std_max: 0.02` có sẵn giữ vai trò mức ghi chú mềm), `f1_near_one: 0.95` (cờ đỏ macro-F1 ≈ 1,00), `eps_recompute_rtol: 0.10` (cờ đỏ ε báo cáo khác xa ε tính lại: 10 %). [toàn văn ở dưới](#121) | `configs/default.yaml` | ĐÃ DUYỆT (người dùng xác nhận 2026-10-05) |
| 12.2 | R1, R2: "CI bootstrap ghép cặp của Δ loại trừ 0 và abs(Δ) > std giữa các seed" | <a id="row-122"></a>Spec chưa nói ba điểm, đã định nghĩa: (1) Δ = trung bình theo seed của hiệu macro-F1 (hoặc recall) giữa hai cấu hình cùng seed; (2) CI = khoảng phân vị 95 % của trung bình đó trên 1000 mẫu lại **dùng chung cho mọi run** (lấy mẫu lại dòng test phân tầng theo lớp; với 1 seed cho đúng CI của `paired_bootstrap_diff` của Phase 6, có test); (3) "std giữa các seed" = max của std (ddof = 0, như mọi bảng) của hai cấu hình. [toàn văn ở dưới](#122) | `eval/compare.py`, `interpret.py`, `tests/test_interpret.py` | ĐÃ GHI |
| 12.3 | (spec không có) | <a id="row-123"></a>Thêm **bootstrap theo stream** làm kiểm tra độ nhạy: các packet cùng stream tương quan (hạn chế đã biết) nên CI theo dòng quá hẹp. [toàn văn ở dưới](#123) | `eval/compare.py` (mode `streams`), báo cáo mục 9 | TỰ QUYẾT |
| 12.4 | R3, R4, R5 | <a id="row-124"></a>R3: chỉ báo cáo mức mất B2 − B3, cột kết luận chỉ để tham khảo. [toàn văn ở dưới](#124) | `interpret.py` mục R3-R5 | ĐÃ GHI |
| 12.5 | R6: luật khuyến nghị | <a id="row-125"></a>Áp dụng đúng chữ: MIA ≤ 0,55, ε (max theo client và theo seed) ≤ 5 nếu có DP, thời gian/vòng ≤ 3 × B3, rồi TAug macro-F1 (RF, trung bình seed) cao nhất. [toàn văn ở dưới](#125) | `interpret.py` (`r6`), báo cáo mục 9.6 | ĐÃ DUYỆT (người dùng xác nhận hai bổ sung 2026-10-05; mục 9.10 thêm hướng dẫn theo yêu cầu bên cạnh luật này, xem 13.12) |
| 12.6 | Cờ đỏ F1-F4 | <a id="row-126"></a>F1 (macro-F1 ≈ 1): B0-RF 0,4472, cao nhất 0,5043 → không kích hoạt. [toàn văn ở dưới](#126) | `interpret.py` (`flag_*`) | ĐÃ GHI (F2, F4 kích hoạt, chờ người dùng đọc) |
| 12.7 | Cờ đỏ F5: "ε báo cáo khác xa ε tính lại độc lập" | <a id="row-127"></a>ε tính lại bằng mã tự viết, không dùng Opacus: RDP của cơ chế Gaussian lấy mẫu con Poisson ở bậc nguyên 2-256, chuyển đổi Balle 2020 như Opacus. [toàn văn ở dưới](#127) | `eval/dp_check.py`, `fl/dp_utils.py`, `tests/test_interpret.py` | ĐÃ GHI |
| 12.8 | `final_report.md` sinh tự động, mọi số có nguồn | <a id="row-128"></a>`aggregate` chạy thêm bước diễn giải (khoảng 30 giây: đọc 147 file dự đoán, bootstrap 1000 mẫu ở hai chế độ), ghi mục 9 của `final_report.md` và `results/interpretation.json` (số liệu dạng máy đọc cho Phase 13). [toàn văn ở dưới](#128) | ở dưới | ĐÃ GHI |
| 12.9 | Kết quả diễn giải (số liệu thật) | <a id="row-129"></a>R1: RF 0/7 generator cải thiện (Δ −0,0005 đến +0,0011), MLP 6/7 (+0,007 đến +0,030), so với SMOTE +0,057 (RF) và +0,140 (MLP); recall lớp hiếm đổi tối đa 0,009 (RF). [toàn văn ở dưới](#129) | ở dưới | ĐÃ GHI |
| 12.10 | (spec không yêu cầu) Giải trình vì sao dùng CVAE | <a id="row-1210"></a>Người dùng chỉ ra báo cáo khuyến nghị một cấu hình CVAE (M2) mà không giải thích vì sao vẫn dùng CVAE khi R1, R2 không ủng hộ. [toàn văn ở dưới](#1210) | ở dưới | ĐÃ GHI (theo phản hồi của người dùng) |

#### 12.1

Thêm 4 khoá vào `thresholds` của `configs/default.yaml`: `eps_max_recommend: 5.0` (quy tắc khuyến nghị; spec ghi số 5 trực tiếp),
`seed_std_redflag: 0.05` (cờ đỏ std giữa seed; `seed_std_max: 0.02` có sẵn giữ vai trò mức ghi chú mềm), `f1_near_one: 0.95` (cờ đỏ macro-F1 ≈ 1,00),
`eps_recompute_rtol: 0.10` (cờ đỏ ε báo cáo khác xa ε tính lại: 10 %).

Đổi config làm đổi `config_hash` của các run chạy sau; không có run nào chạy sau phase này

[quay lại dòng trong bảng](#row-121)

#### 12.2

Spec chưa nói ba điểm, đã định nghĩa:

- (1) Δ = trung bình theo seed của hiệu macro-F1 (hoặc recall) giữa hai cấu hình cùng seed;
- (2) CI = khoảng phân vị 95 % của trung bình đó trên 1000 mẫu lại **dùng chung cho mọi run** (lấy mẫu lại dòng test phân tầng theo lớp; với 1 seed
  cho đúng CI của `paired_bootstrap_diff` của Phase 6, có test);
- (3) "std giữa các seed" = max của std (ddof = 0, như mọi bảng) của hai cấu hình. "Có tác dụng" khi cả hai điều kiện đúng và dấu của Δ cùng phía với
  CI. Kiểm chéo bằng mã độc lập (sklearn, RNG khác): Δ từng seed trùng đến 5 chữ số, CI theo dòng trùng đến 4 chữ số. Macro-F1 tính lại từ 147 file dự
  đoán khớp sổ chạy đến 8e-17

[quay lại dòng trong bảng](#row-122)

#### 12.3

Thêm **bootstrap theo stream** làm kiểm tra độ nhạy: các packet cùng stream tương quan (hạn chế đã biết) nên CI theo dòng quá hẹp.

Mỗi kết luận được lặp lại với bootstrap rút nguyên stream (20.343 stream, phân tầng theo lớp), đánh dấu † khi kết luận đổi; CI theo stream rộng gấp
khoảng 1,4 lần ở cặp B2 và B1b.

Ví dụ đổi kết luận: Δ recall trung bình 4 lớp hiếm của B3 − B0 (RF) là "tốt hơn" theo dòng (+0,0015 [+0,0003, +0,0028]) nhưng "không khác biệt" theo
stream. Cả hai CI đều không phản ánh việc chọn nhóm capture (11 nhóm trong test, A4 chưa chạy) và chỉ có 3 seed

[quay lại dòng trong bảng](#row-123)

#### 12.4

R3: chỉ báo cáo mức mất B2 − B3, cột kết luận chỉ để tham khảo.

R4 so DP với B3-plain (điểm ε = ∞ cùng decoder plain), không so với B3 chuẩn; "đường cong đơn điệu hợp lý" = bước sang ε lớn hơn không làm xấu đi quá
std lớn nhất của hai điểm, "phẳng" = khoảng biến thiên ≤ std lớn nhất.

Điều kiện MIA của R4 ("tiến gần 0,5 khi ε giảm, đã qua đối chứng dương") **không thiết lập được**: đối chứng dương trên CVAE overfit không qua (AUC
0,519, `b2_cvae.md`; chỉ bộ sao chép thô bị phát hiện: AUC 0,977 ở nhiễu 0), và MIA đã ở mức ngẫu nhiên cả ở ε = ∞ (khoảng cách tới 0,5 là 0,0099 ở
ε = ∞ và 0,0080 ở ε = 1, std 0,0049). Lợi ích của DP chỉ còn là bảo đảm hình thức.

R5: "trong nhiễu" = kết luận "không tác dụng" theo luật R1

[quay lại dòng trong bảng](#row-124)

#### 12.5

Áp dụng đúng chữ: MIA ≤ 0,55, ε (max theo client và theo seed) ≤ 5 nếu có DP, thời gian/vòng ≤ 3 × B3, rồi TAug macro-F1 (RF, trung bình seed) cao
nhất. **Hai bổ sung của tôi, spec không ghi:**

- (1) B2 gộp dữ liệu thật nên không đủ điều kiện (vẫn có trong bảng);
- (2) các cấu hình "không tệ hơn bản tốt nhất theo luật R1" coi là hoà, hoà được phá theo mức bảo vệ hình thức (ε hữu hạn, càng nhỏ càng mạnh; rồi
  SecAgg).
  - Kết quả: đủ điều kiện B3 và M2; luật nguyên văn chọn B3 (TAug-RF 0,4477791 so với 0,4477786 của M2, chênh 5e-7), hoà trong nhiễu, sau phá hoà →
    **M2**.
  - M1-ε1, M1-ε5, M1-ε10 và M3 bị loại bởi overhead (×4,27-4,53 so với B3), M1-ε10 còn bị ε > 5; MIA không loại ai.
  - TAug-RF của cả 7 ứng viên nằm trong 0,4467-0,4483 (B0-RF 0,4472) nên khuyến nghị do bộ lọc và luật phá hoà quyết định, không do hiệu
    năng.
  - Nhánh "cần bảo đảm DP": bỏ riêng điều kiện overhead thì luật chọn M1-ε1 (hoà với M1-ε5, M3-ε5) với TSTR-RF 0,227 và ×4,37 thời
    gian

[quay lại dòng trong bảng](#row-125)

#### 12.6

F1 (macro-F1 ≈ 1): B0-RF 0,4472, cao nhất 0,5043 → không kích hoạt. F2 (TSTR vượt TRTR): dùng chính luật R1 (TSTR − B0 "tốt hơn"); **kích hoạt cho
TSTR-MLP của B2, B3, M2** (+0,104, +0,092, +0,088).

Điều tra:

- so với B1b-MLP (thật, cân bằng lớp) TSTR vẫn thấp hơn (−0,037, −0,049, −0,052; CI loại trừ 0);
- recall NORMAL giảm 0,17-0,19 còn recall lớp hiếm tăng 0,15-0,21 (dấu hiệu cân bằng lớp);
- TSTR-RF thấp hơn B0 ở 7/7 cặp;
- B0 học trên pool mất cân bằng, TSTR trên tập sinh cân bằng;
- bộ tiền xử lý và generator chỉ fit trên train, test không dùng để fit hay tuning (mục 6.4).

Kết luận: không thấy dấu hiệu rò rỉ nhãn trong so sánh này; điều tra chỉ gồm so sánh với B1b, chưa có đối chứng "thật cân bằng đúng 5000 dòng/lớp".
F3: trùng lặp tối đa 0,00077, DCR ratio nhỏ nhất 0,927 → không kích hoạt.

F4: **kích hoạt ở 2 dòng ngoài ma trận** (họ Phase 7: M1-ε1 TSTR-MLP 0,0575; M1-ε10-plain TSTR-MLP 0,0511); trong ma trận std lớn nhất 0,0370
(M1d-t21-ε1 TSTR-RF); 19 cấu hình vượt 0,02 (14 M1, 3 M3, 2 A1), toàn là dòng TSTR

[quay lại dòng trong bảng](#row-126)

#### 12.7

ε tính lại bằng mã tự viết, không dùng Opacus: RDP của cơ chế Gaussian lấy mẫu con Poisson ở bậc nguyên 2-256, chuyển đổi Balle 2020 như
Opacus.

Khớp hàm Opacus trên cùng bậc đến 1e-9 trong test (quan sát được 1e-14); 23 run DP chênh tối đa 0,69 % so với ε báo cáo (giá trị độc lập lớn hơn hoặc
bằng vì Opacus tìm thêm bậc phân số), ngưỡng 10 % → không kích hoạt.

**Phát hiện phụ:** 7 trong 23 run (đều seed 2) có một client (n = 50.501, B = 512) chạy 98 bước/epoch thay vì ceil(n/B) = 99, vì
`DPDataLoader.__len__` = int(1/sample_rate) và 1/(1/99) = 98,99999999999999 (kiểm bằng `DPDataLoader` thật; 141 giá trị ceil(n/B) dưới 2000 bị ảnh
hưởng).

ε báo cáo dùng số bước đếm được nên vẫn đúng; chỉ σ của client đó hiệu chỉnh cho 1 bước/epoch thừa (hơi thừa an toàn). Đã sửa docstring
`fl/dp_utils.py` (trước đó ghi "ceil(n/B) bước mỗi epoch"); không đổi hành vi

[quay lại dòng trong bảng](#row-127)

#### 12.8

`aggregate` chạy thêm bước diễn giải (khoảng 30 giây: đọc 147 file dự đoán, bootstrap 1000 mẫu ở hai chế độ), ghi mục 9 của `final_report.md` và
`results/interpretation.json` (số liệu dạng máy đọc cho Phase 13).

Câu trả lời R1-R6 và các câu điều tra sinh từ kết luận, không viết tay; `--no-interpret` bỏ qua bước này; thiếu dự đoán hoặc test split thì cảnh báo
và để chỗ trống.

Test fixture của Phase 11 có lỗi nhỏ (dòng trùng `run_id` ở họ Phase 7 trong `make_ledger`), phát hiện nhờ kiểm tra khớp dự đoán và sổ chạy; đã
sửa

**Bằng chứng:** `interpret.py`, `interpret_report.py`, `aggregate.py`, `cli.py`, `tests/test_interpret.py`, `tests/test_aggregate.py`

[quay lại dòng trong bảng](#row-128)

#### 12.9

R1: RF 0/7 generator cải thiện (Δ −0,0005 đến +0,0011), MLP 6/7 (+0,007 đến +0,030), so với SMOTE +0,057 (RF) và +0,140 (MLP); recall lớp hiếm
đổi tối đa 0,009 (RF). R2: CVAE kém hơn class weight và SMOTE ở 6/6 so sánh (−0,044 đến −0,124). R3: B2 − B3 = +0,017 ở TSTR-RF (4,2 %), TAug
≈ 0.

R4: DP làm TSTR giảm 0,13-0,18 ở mọi ε, TAug không đổi; đường cong phẳng; không đo được lợi ích bằng MIA. R5: 8/8 so sánh trong nhiễu; overhead ×1,12
thời gian và ×1,52 byte/tham số. R6: M2 (hoà với B3). F2, F4 kích hoạt và đã điều tra; F1, F3, F5 không

**Bằng chứng:** `results/reports/final_report.md` mục 9, `results/interpretation.json`

[quay lại dòng trong bảng](#row-129)

#### 12.10

Người dùng chỉ ra báo cáo khuyến nghị một cấu hình CVAE (M2) mà không giải thích vì sao vẫn dùng CVAE khi R1, R2 không ủng hộ. Đã thêm mục 9.9 của báo
cáo (sinh từ số liệu, không viết tay), bullet "Why a CVAE at all?" ở 9.0, con trỏ ở R2, dòng xếp hạng R6 theo TSTR và đoạn "What R6 does not say". Nội
dung:

- (1) CVAE là **tiền đề thiết kế** của spec (câu "Ý tưởng": CVAE có điều kiện nhãn, huấn luyện bằng FL, dữ liệu sinh dùng cân bằng lớp cho IDS), không
  phải kết quả so sánh generator;
- R1 và R2 là phép thử tiền đề đó và tiền đề **không được ủng hộ** cho mục đích cân bằng lớp khi gộp được dữ liệu thật: RF 0/7 generator cải thiện,
  MLP 6/7 nhưng tối đa +0,030 so với +0,140 của SMOTE, CVAE kém class weight và SMOTE ở 6/6 so sánh.
- (2) Chỗ dựa còn lại là bối cảnh không gộp được dữ liệu thô, nơi TAug, B0, B1 đều không dùng được (cần dữ liệu thật gộp): chỉ
  dùng dữ liệu sinh (TSTR) RF đạt 0,396 (B3) và 0,398 (M2) so với 0,447 chỉ dữ liệu thật (−11 %); DP làm TSTR giảm 34-47 % so với
  ε = ∞.
- (3) Lý do thiết kế (có điều kiện nhãn, vector tham số cố định cho FedAvg và SecAgg, không BatchNorm nên Opacus tính được gradient từng mẫu, huấn
  luyện trên CPU 84 s mỗi seed cho B3 và 272 s với DP) là tính chất của thiết kế, không phải kết quả: spec không so sánh generator và baseline WGAN-GP
  tùy chọn chưa chạy (6.7).
- (4) Chưa kiểm: huấn luyện trực tiếp bộ phân loại bằng FL (ví dụ FedAvg trên MLP), lựa chọn thay thế hiển nhiên khi không gộp được dữ liệu và không
  cần chia sẻ dữ liệu sinh; class weight và SMOTE dạng liên bang (B1 chỉ chạy trên dữ liệu gộp nên R2 so với phương pháp đơn giản tập trung);
  generator khác; cách dùng dữ liệu sinh khác ngoài bù lên `target_per_class`.
  - Khuyến nghị M2 không đổi khi xếp hạng theo TSTR-RF thay cho TAug-RF (B3 và M2 hoà trong nhiễu, sau phá hoà vẫn là M2)

**Bằng chứng:** `interpret.py` (`why`, `r6`), `interpret_report.py` (`_why_cvae`), `tests/test_interpret.py`

[quay lại dòng trong bảng](#row-1210)

## Phase 13 - Demo, đóng gói, nghiệm thu

| # | Spec v1.2 nói | Thực tế / thay đổi | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| 13.1 | `streamlit` (demo), ghim phiên bản sau khi cài (mục 1); `requirements.txt` ghi `streamlit>=1.28` | <a id="row-131"></a>Streamlit chưa được cài. [toàn văn ở dưới](#131) | `requirements.txt`, `requirements-lock.txt` (git diff) | ĐÃ GHI |
| 13.2 | `demo/app.py` (Streamlit): (1) tổng quan dữ liệu và phân bố lớp, (2) bảng và hình từ `summary.csv`, (3) utility-privacy-overhead và khuyến nghị, (4) tạo mẫu (cấu hình + lớp + số lượng, bảng, tải CSV), (5) mô hình đe dọa và hạn chế | <a id="row-132"></a>Đúng 5 trang, sidebar chọn trang. [toàn văn ở dưới](#132) | ở dưới | ĐÃ GHI |
| 13.3 | Tạo mẫu: chọn cấu hình + lớp + số lượng | <a id="row-133"></a>Mẫu lấy từ mô hình đã huấn luyện (`B2: model.pt`; `B3, M1, M2, M3: final_state.pt + spec.json`) bằng `models.generate.generate`, **cùng đường mã với phần đánh giá**, rồi đưa về đơn vị gốc bằng `Preprocessor.inverse_transform` (ô trống = đặc trưng không áp dụng; cột nguyên làm tròn; cột số kẹp vào khoảng thấy ở train). [toàn văn ở dưới](#133) | `demo_lib.sample`, `tests/test_demo.py` | ĐÃ GHI |
| 13.4 | `README.md`: cách cài, cách chạy từng Phase, cách tái lập (`python -m ppfeddata.cli ...`), cấu trúc thư mục, phiên bản thư viện, thời gian chạy tham khảo | <a id="row-134"></a>Viết bằng tiếng Việt (như spec). [toàn văn ở dưới](#134) | `README.md`, `readme_gen.py`, `tests/test_demo.py` | ĐÃ GHI |
| 13.5 | DoD: "Danh sách hạn chế nêu đủ" (17 ý) | <a id="row-135"></a>**Phát hiện: mục 10 của báo cáo cuối (Phase 11-12) chỉ có 8 trong 17 ý** (thiếu: đặc trưng thời gian phụ thuộc cách xuất, chuẩn hoá dùng thống kê tập trung, ngưỡng là heuristic, 8/11 lớp con một file capture và tỉ lệ bỏ stream, bộ lọc protocol, chỉ lấy phần tử đầu của ô nhiều giá trị, đuôi `time_delta` cắt ở 5σ, cột siêu thưa, DoS/DDoS bị gộp), và chứa vài con số gõ tay. [toàn văn ở dưới](#135) | `limitations.py`, `results/reports/final_report.md` mục 10 | ĐÃ GHI |
| 13.6 | "Lưu `pip freeze`, `configs/`, `split_manifest.json`, `feature_schema.json` cùng kết quả để tái lập" | <a id="row-136"></a>Lệnh mới `ppfeddata package` ghi `results/repro/`: `pip_freeze.txt`, bản sao `configs/*.yaml` và `configs/exp/*.yaml` (25 file, **không** `local.yaml` vì chứa đường dẫn dữ liệu của máy), `environment.json` (Python, nền tảng, phiên bản 17 thư viện chính, git commit, cây có sạch không, config hash, seed), `MANIFEST.json` (SHA-256 và kích thước của sổ chạy, summary, interpretation, báo cáo cuối, split manifest, feature schema, configs, lock; đường dẫn tương đối, không lộ đường dẫn máy). [toàn văn ở dưới](#136) | `package.py`, `results/repro/`, `tests/test_demo.py` | ĐÃ GHI |
| 13.7 | Danh mục nghiệm thu cuối (Definition of Done, 10 ô) | <a id="row-137"></a>Lệnh mới `ppfeddata accept` đối chiếu từng ô với file của repo và ghi `results/reports/dod_checklist.md` (PASS / PARTIAL / MANUAL / FAIL kèm bằng chứng; file thiếu là FAIL, không bao giờ là PASS; thoát mã 1 nếu có FAIL). [toàn văn ở dưới](#137) | ở dưới | ĐÃ GHI (1 FAIL và 1 PARTIAL còn mở) |
| 13.8 | (không nhắc) Thay đổi nhỏ ở mã của Phase trước | <a id="row-138"></a>(a) Câu "Why a CVAE at all?" ở mục 9.0 (và README) thêm câu **"Not tested, so the CVAE is not shown to be the best option even there: training the classifier itself by FL, federated class weights or SMOTE, other generators"**: khẳng định "chỗ dựa còn lại là bối cảnh không gộp được dữ liệu thô" phải đi kèm ngay những phương án chưa thử, không đợi người đọc xuống mục 9.9. [toàn văn ở dưới](#138) | git diff | ĐÃ GHI |
| 13.9 | Gate Phase 13: `pytest -q` xanh; demo chạy | <a id="row-139"></a>`python -m pytest -q`: **342 passed**, 8 cảnh báo (có từ trước, của Opacus/PyTorch), 590,7 giây, mã thoát 0 (lần chạy đầu 339 passed, trước khi thêm 3 test: hai test cho `requirements.txt`/lock và một test cho demo trên bản clone không có dữ liệu). [toàn văn ở dưới](#139) | `results/reports/dod_checklist.md` | ĐÃ GHI |
| 13.10 | Việc còn mở sau Phase 13 | <a id="row-1310"></a>(1) **D6c** nay PASS qua tấn công có truy cập mô hình (13.19); tấn công trên dữ liệu sinh vẫn không qua. [toàn văn ở dưới](#1310) |  | PHẦN LỚN ĐÃ ĐÓNG: (1) 13.19, (2) O5.2, (3) 2026-10-05; (4) A2 và SMOTE liên kết ở (5) làm ở vòng R (R.6); các so sánh còn lại chưa làm (ghi ở hạn chế "What was not compared"); (6), (7) không cần |
| 13.11 | `README.md`: một bản (tiếng Việt, 13.4) | <a id="row-1311"></a>Theo yêu cầu của người dùng (2026-10-05): hai bản. [toàn văn ở dưới](#1311) | ở dưới | ĐÃ GHI (theo yêu cầu của người dùng) |
| 13.12 | (spec không có) So sánh M1, M2, M3 theo từng yêu cầu, có tính đặc thù IoT/MQTT | <a id="row-1312"></a>Người dùng chỉ ra ý tưởng ban đầu là so sánh ba cấu hình để biết đặc thù nào dùng cấu hình nào, có để ý IoT/MQTT và độ hiếm. [toàn văn ở dưới](#1312) | ở dưới | ĐÃ GHI (theo phản hồi của người dùng) |
| 13.13 | (nhận định cũ của Phase 9, 12) "gói tin cùng TCP stream tương quan mạnh" | <a id="row-1313"></a>Đo trên train: mỗi stream trung bình **1,0-1,2 dòng** (tối đa 190 ở NORMAL, 11 ở BCF, 9 ở SYN, ≤ 6 ở các lớp còn lại) vì mẫu lấy ngẫu nhiên từ capture rất lớn và `max_rows_per_stream` tắt; đơn vị tương quan trong dữ liệu là **nhóm capture** (một nhóm tới 63-188 dòng của một lớp hiếm, 147 nhóm trong train). [toàn văn ở dưới](#1313) | ở dưới | ĐÃ GHI |
| 13.14 | Kiểm tra sau các thay đổi 13.11-13.13 | <a id="row-1314"></a>`python -m pytest -q`: **355 passed**, 8 cảnh báo (có từ trước, của Opacus/PyTorch), 645 giây, mã thoát 0 (trước đó 342; thêm 13 test: 4 cho mục 9.10, 1 cho trang 3 của demo, 1 cho mục hạn chế, 2 README song ngữ, các test README chạy cho cả hai file). [toàn văn ở dưới](#1314) | `results/reports/dod_checklist.md`, `results/repro/` | ĐÃ GHI |
| 13.15 | Spec v1.3 | Theo yêu cầu của người dùng, các thay đổi của Phase 6-13 được gộp vào `PP-FedData_Implementation_Spec.md` (v1.3; các đoạn "**v1.3:**" và mục Lịch sử thay đổi); spec chỉ ghi luật, số đo và kết quả vẫn nằm ở file này và ở `results/`. File này **giữ lại** làm nhật ký bằng chứng vì code, báo cáo và test dẫn số hàng của nó; ghi chú đầu file nói các dòng nào đã gộp | `PP-FedData_Implementation_Spec.md`, đầu `SPEC_DEVIATIONS.md` | ĐÃ GHI |
| 13.16 | (spec không có) Bộ phân loại huấn luyện trực tiếp bằng FL (phương án "chưa kiểm" ở 12.10) | <a id="row-1316"></a>Lệnh mới `ppfeddata fed-baseline` (`fed_classifier.py`, PyTorch thuần chạy trong tiến trình, không qua Flower nên chỉ đo utility) … [toàn văn ở dưới](#1316) | ở dưới | ĐÃ GHI |
| 13.17 | A4, A5 (mở rộng chưa có runner, 11.9) | <a id="row-1317"></a>Lệnh mới `ppfeddata sensitivity` (`sensitivity.py`): mỗi kịch bản là một "thế giới" riêng (`data/_sens/<tag>`, `artifacts/_sens/<tag>`, manifest riêng; inventory và cache quét dữ liệu thô được chép nên không đọc lại file thô) chạy lại Phase 3-4, B0, B3 (và M1-ε5 họ DP-tuned cho A5) 3 seed, cùng siêu tham số … [toàn văn ở dưới](#1317) | ở dưới | ĐÃ GHI (A2 và A3 cho CVAE: R.6; A3 cho FedDP-Marginal và B0: O4.2b) |
| 13.18 | D10: README đủ để chạy lại từ đầu | <a id="row-1318"></a>Đã thử trên **venv sạch** (Python 3.13.5): `pip install -r requirements-lock.txt` và `pip install -e .` thoát 0, `--help`, `pytest -q` **346 passed, 9 skipped** (954,6 giây; ô bỏ qua cần dữ liệu đã xử lý hoặc mô hình), `run --stage trial --dry-run` in kế hoạch 10 cấu hình không lỗi. [toàn văn ở dưới](#1318) | `results/reports/clean_install.md`, `acceptance.py` | ĐÃ GHI (D10 PASS sau O5.2) |
| 13.19 | D6c: MIA có đối chứng dương (FAIL ở 13.7, 7.7) | <a id="row-1319"></a>Lệnh mới `ppfeddata mia` (`mia_model.py`): tấn công **có truy cập mô hình đã phát hành** (điểm = −ELBO âm của bản ghi dưới CVAE có điều kiện lớp, 8 mẫu z; điểm hiệu chỉnh = ELBO của mô hình tham chiếu − ELBO của mô hình đích, mô hình tham chiếu huấn luyện cùng công thức trên nửa kia của train pool). [toàn văn ở dưới](#1319) | ở dưới | ĐÃ GHI (D6c PASS qua tấn công có truy cập mô hình) |
| 13.20 | Công bằng của phép so sánh 13.16 (bộ phân loại trực tiếp chưa tune, chưa có DP/SecAgg, trong khi CVAE đã tune và có cả hai) | <a id="row-1320"></a>Lệnh `ppfeddata fed-baseline --protected` (`fed_protected.py`) … [toàn văn ở dưới](#1320) | ở dưới | ĐÃ GHI |
| 13.21 | Kiểm tra sau 13.19-13.20 | <a id="row-1321"></a>`python -m pytest -q`: **376 passed**, 8 cảnh báo (có từ trước), 583 giây, mã thoát 0 (365 trước đó; thêm 11 test ở `tests/test_mia.py`: nửa train pool, AUC theo lớp, điểm hiệu chỉnh bỏ độ khó của bản ghi, −ELBO tất định, tấn công phát hiện CVAE overfit và không phát hiện hai mô hình giống nhau, trung bình theo seed, bộ lượng tử hóa SecAgg+ khớp trung bình có trọng số trong cận lượng tử hóa, DP-SGD của MLP đếm bước và tái lập, các đoạn báo cáo, D6c). [toàn văn ở dưới](#1321) | `results/reports/dod_checklist.md`, `results/repro/` | ĐÃ GHI |
| 13.22 | "Không commit dữ liệu" (repo công khai) | <a id="row-1322"></a>`.gitignore` chỉ chặn `data/inventory/`, `interim/`, `processed/`, `partitions/` nên **`data/_sens/` (1.635 file: `train/val/test.parquet` của A4-s1, A4-s2, A5-cap20 và cache quét `_scan/*.npz`) đã lọt vào commit `1d67fda` và đã push**; `data/_mia/` (126 MB) chưa bị chặn. [toàn văn ở dưới](#1322) | `.gitignore`, `git ls-files data` chỉ còn `data/.gitkeep` | ĐÃ QUYẾT (người dùng chọn không viết lại lịch sử git, 2026-10-08) |

#### 13.1

Streamlit chưa được cài. `pip install --dry-run` trước: chỉ thêm 6 gói mới (altair 6.3.0, itsdangerous 2.2.0, pydeck 0.9.3, python-multipart
0.0.32, streamlit 1.65.0, toml 0.10.2), không đổi gói nào đang dùng (torch, flwr, opacus, numpy, pandas, pyarrow giữ nguyên). Đã cài **streamlit
1.65.0**.

`requirements.txt` đổi thành `streamlit>=1.65,<2.0`: demo dùng `width="stretch"` của `st.dataframe`/`st.image`, `st.download_button` với dữ liệu là
hàm, `st.bar_chart(x_label=...)`, chỉ kiểm trên 1.65.0 nên không hứa bản cũ hơn.

**`requirements.txt` còn thiếu `ray`** (tìm ra khi rà việc cài từ đầu cho README): Flower chạy mô phỏng bằng Ray, nhưng extra `flwr[simulation]` ghim
`ray==2.55.1` chỉ cho Python 3.11-3.12 và cho Python 3.13 **không phải Windows**, nên trên Windows + Python 3.13 (máy này)
`pip install -r requirements.txt` không có Ray và mọi lần chạy FL sẽ hỏng.

Đã thêm `ray>=2.55,<3.0` (đã chạy với 2.59.0, xem 8.1, 9.8) và hai test: mọi gói bên thứ ba mà mã `src/` và `demo/` import đều có trong
`requirements.txt`, và `requirements-lock.txt` ghim `==` mọi dòng của `requirements.txt` (trừ `polars`, spec ghi là tuỳ chọn và không module nào
import).

`requirements-lock.txt` ghi lại bằng `ppfeddata package` (chỉ thêm 7 dòng so với bản đã commit: 6 gói trên và một dòng chú thích)

[quay lại dòng trong bảng](#row-131)

#### 13.2

Đúng 5 trang, sidebar chọn trang. **Logic nằm ngoài script Streamlit** (`src/ppfeddata/demo_lib.py`) để test được không cần Streamlit; `demo/app.py`
chỉ dựng giao diện.

Giao diện tiếng Việt; các đoạn trích từ báo cáo (mục 1-9, danh sách hạn chế) giữ tiếng Anh vì sinh từ báo
cáo.

Không có số nào gõ tay: bảng, hình, R6, đoạn "Why a CVAE at all?" và câu ở sidebar đều đọc từ `results/` (câu ở sidebar đổi theo
`premise(R)["unsupported"]`). Cache theo thời gian sửa file nên chạy lại `aggregate` thì demo thấy ngay.

Thêm `.streamlit/config.toml` (`gatherUsageStats = false`: không telemetry). Lệnh `python -m ppfeddata.cli demo [--port] [--headless]`. Đã xem cả 5
trang trong trình duyệt thật và chạy từng trang bằng `AppTest` (5/5 không lỗi, bấm "Sinh mẫu" cho 600 dòng B2)

**Bằng chứng:** `demo/app.py`, `demo_lib.py`, `tests/test_demo.py` (`test_every_demo_page_runs_without_an_exception`)

[quay lại dòng trong bảng](#row-132)

#### 13.3

Mẫu lấy từ mô hình đã huấn luyện (`B2: model.pt`; `B3, M1, M2, M3: final_state.pt + spec.json`) bằng `models.generate.generate`, **cùng đường mã với
phần đánh giá**, rồi đưa về đơn vị gốc bằng `Preprocessor.inverse_transform` (ô trống = đặc trưng không áp dụng; cột nguyên làm tròn; cột số kẹp vào
khoảng thấy ở train).

**Đã kiểm: với seed huấn luyện 0, đúng số lượng và seed của lần đánh giá, demo sinh lại giống từng bit (max \|hiệu\| = 0) 8 trong 8 tập
`synthetic.npz` đã lưu** (B2 nhiễu dư; B3 thuần và nhiễu dư; M2 nhiễu dư; M1-ε1, ε5, ε10 và M3 bộ giải mã thuần); test
`test_real_models_reproduce_every_saved_synthetic_set` (bỏ qua nếu máy không có artifacts).

**Tự quyết (spec không nói): cấu hình DP chỉ sinh bằng bộ giải mã thuần, từ chối biến thể nhiễu dư**: các thang nhiễu theo lớp được ước lượng từ toàn
bộ train, nằm ngoài ε (SPEC_DEVIATIONS 7.1, 8.8), nên phát hành mẫu có nhiễu dư làm mất bảo đảm mà cấu hình mang tên; test
`test_dp_generator_cannot_use_the_residual_noise_and_plain_uses_only_the_weights` kiểm cả việc bộ giải mã thuần không phụ thuộc vào tập train (thay
train bằng số 0 vẫn ra đúng mẫu đó).

Giới hạn 50.000 mẫu mỗi lớp (cho giao diện). Cảnh báo trên trang: cấu hình không DP không có bảo đảm hình thức; MIA và tỉ lệ trùng chỉ là bằng chứng
yếu

[quay lại dòng trong bảng](#row-133)

#### 13.4

Viết bằng tiếng Việt (như spec).

**Mọi chỗ phụ thuộc kết quả được sinh, không gõ tay** (`readme_gen.py`, giữa các cặp `<!-- BEGIN GENERATED: ... -->`):

- khối kết quả (R1-R6, đoạn "Why a CVAE at all?", cờ đỏ, bảng ứng viên R6, B0/B1) từ `interpretation.json`;
- phiên bản thư viện;
- thời gian chạy (39,9 phút cho cả ma trận một seed, từ phiên trial G4 và phần cứng ghi ở `compute_budget.md`);
- danh sách hạn chế.

`ppfeddata aggregate` viết lại các khối này (chỉ khi ghi vào `results/` thật, không khi dùng `--out-dir`). Khối kết quả bằng tiếng Anh vì là trích mục
9.0 của báo cáo (một bộ mẫu câu, không nhân đôi).

Test: README khớp với những gì bộ sinh viết từ `interpretation.json` đã commit (README cũ hơn mã thì test đỏ), mọi lệnh `python -m ppfeddata.cli ...`
trong README parse được bằng CLI thật, mọi lệnh của CLI đều có mặt, mọi đường dẫn liên kết tồn tại.

Đoạn giải trình CVAE (tiền đề, số âm của R1/R2, chỗ dựa còn lại, chưa kiểm) nằm trong khối kết quả và khối hạn chế

[quay lại dòng trong bảng](#row-134)

#### 13.5

**Phát hiện: mục 10 của báo cáo cuối (Phase 11-12) chỉ có 8 trong 17 ý** (thiếu: đặc trưng thời gian phụ thuộc cách xuất,
chuẩn hoá dùng thống kê tập trung, ngưỡng là heuristic, 8/11 lớp con một file capture và tỉ lệ bỏ stream, bộ lọc protocol,
chỉ lấy phần tử đầu của ô nhiều giá trị, đuôi `time_delta` cắt ở 5σ, cột siêu thưa, DoS/DDoS bị gộp), và chứa vài con số gõ
tay.

Nay danh sách viết một lần ở `limitations.py` (20 mục: 17 ý của spec + khoảng cách giữa các seed, khoảng tin cậy chỉ phản ánh mẫu test và 3 seed, chưa
so sánh bộ sinh khác) dùng chung cho mục 10 của báo cáo, README và trang 5 của demo.

**Con số lấy từ file**: 8/11 lớp con và 1,2 %-9,9 % dòng bị bỏ từ `split_manifest`; 72/88.500 = 0,08 % dòng `time_delta` bị cắt và 88.500 dòng train
từ `feature_schema`; B0 RF 0,447, MLP 0,328, 11 nhóm và 20.343 stream, C2ST 0,9996-1,0000, AUC đối chứng 0,519 từ `interpretation.json`; ngưỡng từ
config; A4 "đã chạy" hay "chưa" suy từ sổ.

Con số chỉ có trong một phép đo của Phase trước (0,5 % dòng Normal và 128 dòng RIPv2 bị lọc; 1,04 % trước khi nhân 1000; 1e-5 và 0,03 của độ nhạy FL)
được dẫn bằng số hàng SPEC_DEVIATIONS (2.9, 3.5, 4.10, 10.4) chứ không coi là kết quả mới.

Khi thiếu file nguồn, mục vẫn có nhưng bỏ số (có test)

[quay lại dòng trong bảng](#row-135)

#### 13.6

Lệnh mới `ppfeddata package` ghi `results/repro/`: `pip_freeze.txt`, bản sao `configs/*.yaml` và `configs/exp/*.yaml` (25 file, **không** `local.yaml`
vì chứa đường dẫn dữ liệu của máy), `environment.json` (Python, nền tảng, phiên bản 17 thư viện chính, git commit, cây có sạch không, config hash,
seed), `MANIFEST.json` (SHA-256 và kích thước của sổ chạy, summary, interpretation, báo cáo cuối, split manifest, feature schema, configs, lock; đường
dẫn tương đối, không lộ đường dẫn máy).

`split_manifest_<mode>.json` đã nằm ở `results/manifests/`; **`feature_schema.json` được chép sang `results/manifests/feature_schema_<mode>.json`**
(tham số mã hoá và số đếm, không có dòng dữ liệu) để README, báo cáo và demo dùng được trên máy không có `data/`.

`requirements-lock.txt` ghi cùng nội dung với `pip_freeze.txt` (giữ thứ tự của pip; dòng cài editable của chính repo, vốn lộ URL/đường dẫn, thay
bằng một dòng chú thích). Hạn chế: `environment.json` ghi `git_dirty` tại lúc chạy; muốn bản ghi "cây sạch" thì chạy lại `package` sau khi
commit

[quay lại dòng trong bảng](#row-136)

#### 13.7

Lệnh mới `ppfeddata accept` đối chiếu từng ô với file của repo và ghi `results/reports/dod_checklist.md` (PASS / PARTIAL / MANUAL / FAIL kèm bằng
chứng; file thiếu là FAIL, không bao giờ là PASS; thoát mã 1 nếu có FAIL).

**Kết quả trên repo thật: 10 PASS, 1 PARTIAL, 1 FAIL** (12 dòng vì ô "ε thực đạt, T-SA1, MIA có đối chứng dương" tách thành
ba).

PASS:

- D1 mọi Phase có test (14 Phase, 17 file, 330 hàm test);
- D2 số dòng khớp hạn ngạch (88.500 / 12.000 / 30.000);
- D3 không nhóm nào ở hai split (id nhóm rời nhau: test 11, train 147, val 11; 0 TCP stream ở nhiều split; `test.parquet` khớp hash của manifest;
  `tune.py` và `tune_dp.py` không đọc split test);
- D4 `leakage_report.md` có C1-C5 và G1, G2 đã lưu (2026-10-03);
- D5 10 cấu hình × 3 seed đủ dòng;
- D6a ε đạt / mục tiêu từ 0,9964 đến 1,0000 trên 92 dòng DP (cận 1,02);
- D6b T-SA1 sai số 3,58e-5 < cận 4,31e-5;
- D7 chạy lại `aggregate` vào thư mục tạm cho báo cáo giống từng byte, và macro-F1 tính lại từ dự đoán khớp sổ (lệch
  0);
- D8 `compute_budget.md` có số đo (DP-SGD đắt gấp 8,99 lần epoch thường) và không cần cắt giảm;
- D9 17/17 ý hạn chế có trong danh sách, 20/20 có trong báo cáo và README.

**PARTIAL: D10 README** đủ cấu trúc và đủ 22 lệnh CLI nhưng chưa thử trên máy sạch (phép thử duy nhất cho "đủ"). **FAIL: D6c, đối chứng dương của
MIA không đạt với CVAE**: CVAE overfit cho AUC 0,519 < 0,55 (không phát hiện); bộ sao chép nguyên văn thì phát hiện (0,977) và mất dần khi thêm
nhiễu.

Đây là kết quả đã báo cáo ở 7.7 và mục 9.4, không phải lỗi mới; hệ quả: AUC ≈ 0,5 không chứng minh được quyền riêng tư, nên báo cáo không dùng MIA làm
bằng chứng lợi ích của DP. `pytest -q` không chạy trong lệnh này (mất khoảng 10 phút): chạy riêng, kết quả ở dòng 13.9

**Bằng chứng:** `acceptance.py`, `results/reports/dod_checklist.md`, `tests/test_accept.py`

[quay lại dòng trong bảng](#row-137)

#### 13.8

- (a) Câu "Why a CVAE at all?" ở mục 9.0 (và README) thêm câu **"Not tested, so the CVAE is not shown to be the best option even there: training the
  classifier itself by FL, federated class weights or SMOTE, other generators"**: khẳng định "chỗ dựa còn lại là bối cảnh không gộp được dữ liệu thô"
  phải đi kèm ngay những phương án chưa thử, không đợi người đọc xuống mục 9.9.
- (b) `interpret_report.premise()` công khai (trước là `_premise`) cho README và demo.
- (c) `aggregate()` chỉ ghi README khi `out_dir` là `results/` thật.
- (d) `limitations` đọc `cfg.get("paths")` nên cấu hình test không cần khoá `paths`; `make_cfg` của test thêm `paths` trỏ vào thư mục tạm để test
  không đọc manifest thật. Chạy lại `aggregate`: `interpretation.json` và 6 hình **không đổi** (git không thấy sửa), `final_report.md` chỉ đổi mục 10,
  11 và câu ở 9.0

[quay lại dòng trong bảng](#row-138)

#### 13.9

`python -m pytest -q`: **342 passed**, 8 cảnh báo (có từ trước, của Opacus/PyTorch), 590,7 giây, mã thoát 0 (lần chạy đầu 339 passed, trước khi thêm 3
test: hai test cho `requirements.txt`/lock và một test cho demo trên bản clone không có dữ liệu).

Demo: 5/5 trang chạy bằng `AppTest` và xem trong trình duyệt thật; bấm "Sinh mẫu" ra 600 dòng; `python -m ppfeddata.cli demo --headless --port 8766`
khởi động (HTTP 200, `_stcore/health` ok); trên cấu hình không có dữ liệu, kết quả hay artifacts mỗi trang chỉ hiện gợi ý chạy lệnh nào (test). Nghiệm
thu: 10 PASS, 1 PARTIAL, 1 FAIL (13.7)

[quay lại dòng trong bảng](#row-139)

#### 13.10

- (1) **D6c** nay PASS qua tấn công có truy cập mô hình (13.19); tấn công trên dữ liệu sinh vẫn không qua. Ghi chú cũ:
  (đối chứng dương của MIA với CVAE) vẫn FAIL: cần một tấn công mạnh hơn hoặc bỏ MIA khỏi lập luận; chưa làm vì ngoài
  spec.
- (2) **D10** (đã thử cài, pytest và dry-run trên venv sạch, xem 13.18; còn Phase 1-5 từ dữ liệu thô trong bản sạch): thử README trên máy sạch (venv
  mới, `pip install -r requirements-lock.txt`, `pytest`, `ppfeddata run --stage trial --dry-run`).
- (3) ~~Các lựa chọn chưa được người dùng xác nhận: 4 khoá `thresholds` mới (12.1) và hai bổ sung riêng của R6 (12.5)~~: **đã được người dùng xác nhận
  ngày 2026-10-05** (12.1, 12.5 đổi trạng thái).
- (4) **A4 và A5 đã chạy (13.17)**; A2 và A3 chưa có runner (A4 và A5 liên quan trực tiếp tới độ nhạy theo nhóm test).
- (5) Chưa so sánh: SMOTE liên bang, bản DP/SecAgg của bộ phân loại trực tiếp, bộ sinh khác (WGAN-GP tuỳ chọn); huấn luyện bộ phân loại bằng FL và
  class weight liên bang đã làm ở 13.16 (xem 12.10).
- (6) Chạy lại `benchmark` trên Colab nếu cần số đo thời gian ở đó.
- (7) Bản Gradio cho Colab: không làm (spec cho phép thay Streamlit bằng Gradio chỉ khi chạy trên Colab; demo chạy trên máy cá
  nhân)

[quay lại dòng trong bảng](#row-1310)

#### 13.11

Theo yêu cầu của người dùng (2026-10-05): hai bản. **`README.md` tiếng Anh** (bản mặc định trên GitHub, repo công khai) và **`README.vi.md` tiếng
Việt**, có liên kết qua lại ở đầu mỗi file. Cùng cấu trúc (10 mục), cùng các lệnh theo cùng thứ tự, cùng các khối sinh tự động.

**Bốn khối sinh tự động (kết quả, phiên bản thư viện, thời gian chạy, hạn chế) giống hệt nhau và bằng tiếng Anh** ở cả hai file:
chỉ có một bộ mẫu câu (`interpret_report.py`, `limitations.py`), con số do máy ghi; bản tiếng Việt nói rõ điều này ở đầu mục kết
quả.

Không làm: khối tiếng Việt sinh từ bộ mẫu câu thứ hai (nhân đôi bộ mẫu và hai nơi có thể lệch số). `ppfeddata aggregate` ghi cả hai file
(`readme_gen.update_readmes`). D10 của `accept` kiểm cả hai file (tiêu đề từng mục theo ngôn ngữ của file, và một lệnh đầy đủ cho mỗi lệnh
CLI).

Test: các test README chạy cho cả hai file; thêm test hai README nói cùng một điều (liên kết chéo, cùng lệnh và thứ tự, cùng số mục, cùng khối, cùng
đường dẫn nêu trước khối kết quả) và test `update_readmes`

**Bằng chứng:** `README.md`, `README.vi.md`, `readme_gen.py`, `acceptance.py`, `tests/test_demo.py`, `tests/test_accept.py`

[quay lại dòng trong bảng](#row-1311)

#### 13.12

Người dùng chỉ ra ý tưởng ban đầu là so sánh ba cấu hình để biết đặc thù nào dùng cấu hình nào, có để ý IoT/MQTT và độ
hiếm.

Luật R6 của spec chọn **một** cấu hình theo TAug-RF, mà cả 7 ứng viên nằm trong 0,4467-0,4483 (12.5), nên M1 và M3 bị loại bởi bộ lọc overhead chứ
không được so cho từng trường hợp dùng.

Đã thêm **mục 9.10** của báo cáo (sinh từ `interpretation.json`, khoá mới `guide`; một bullet ở 9.0, nên có cả trong README; trang 3 của
demo):

- (a) bảng chi phí đo được cho B3, B3-plain, M2, M1-ε1/5/10, M3-ε5 (bảo vệ gì, TSTR RF và MLP, recall lớp hiếm và NORMAL, thời gian và MB mỗi vòng,
  byte mỗi tham số);
- (b) bảng yêu cầu → cấu hình:
  - dữ liệu gộp được (không dùng M1-M3, xem R1, R2);
  - chỉ máy chủ gộp không được thấy cập nhật (M2: ×1,12 thời gian, ×1,52 byte/tham số, utility không đổi);
  - cần bảo đảm hình thức cho mô hình hay dữ liệu sinh phát hành ra ngoài (M1; chọn ε nhỏ nhất vì đường cong TSTR phẳng trong khoảng ε = 1, 5,
    10);
  - cần cả hai (M3-ε5: thêm ×1,02 thời gian và ×1,55 byte/tham số so với M1-ε5, utility không đổi);
  - client không đủ tính toán (M2 là cấu hình có bảo vệ duy nhất qua bộ lọc 3×);
- (c) bốn đặc thù của dữ liệu IoT/MQTT, **đo trên chính dữ liệu** và ghi rõ nguyên nhân chưa kiểm:
  - **chi phí DP rơi chủ yếu vào lớp hiếm** (recall trung bình của DELAYED, SYN, INVALID, WILL ở TSTR-RF: 0,310 với B3-plain, 0,112-0,132 với
    DP, trong khi recall NORMAL đổi từ 0,799 xuống 0,676-0,781; hàng DP còn khác B3-plain về kiến trúc và siêu tham số nên không chỉ là nhiễu
    DP);
  - **lớp hiếm mỏng ở từng client** (ô client × lớp hiếm có ≤ 10 bản ghi: 4/20, 2/20, 1/20 ở seed 0, 1, 2, trong đó một ô rỗng ở seed
    0);
  - **tấn công đến theo capture** (mỗi lớp hiếm từ 16 nhóm capture, một nhóm cho tới 63-188 dòng, nên cận nhóm kε của một capture là khoảng 187 ở ε =
    0,997, tức vô nghĩa);
  - **thiết bị hạn chế** (DP-SGD ×4,3-4,5 thời gian mỗi vòng, SecAgg ×1,12; mô hình DP nhỏ hơn nên 1,46 MB mỗi vòng so với 4,22 MB của B3 và 6,40 MB
    của M2).
  - Ba điều đi kèm:
    - luật R6 và hai bổ sung đã được duyệt không đổi (12.5);
    - không có lợi ích riêng tư đo được cho cấu hình nào (MIA ở mức ngẫu nhiên, đối chứng dương không đạt: 12.4), nên 9.10 là bảng chi phí và bảo đảm,
      không phải bảng "ai riêng tư hơn";
    - chưa kiểm: thiết bị hay mạng thật, client rớt giữa SecAgg, số client khác 5, M3 với ε khác 5, tỉ lệ lớp hiếm khác hạn ngạch (A2 chưa
      chạy).
  - Chạy lại `aggregate`: mọi khoá cũ của `interpretation.json` **không đổi**, chỉ thêm `guide`; báo cáo chỉ đổi 9.0, 9.8, 9.10 và mục
    10

**Bằng chứng:** `interpret.py` (`guide`), `interpret_report.py` (`_guide`), `demo/app.py`, `tests/test_interpret.py`

[quay lại dòng trong bảng](#row-1312)

#### 13.13

Đo trên train: mỗi stream trung bình **1,0-1,2 dòng** (tối đa 190 ở NORMAL, 11 ở BCF, 9 ở SYN, ≤ 6 ở các lớp còn lại) vì mẫu lấy ngẫu nhiên từ capture
rất lớn và `max_rows_per_stream` tắt; đơn vị tương quan trong dữ liệu là **nhóm capture** (một nhóm tới 63-188 dòng của một lớp hiếm, 147 nhóm trong
train).

Câu "tương quan mạnh" chưa được đo ở mức stream và chỉ đúng ở mức capture. Đã sửa câu ở mục 9.8 và mục hạn chế "Packet-level data, record-level
epsilon" (nay có cả con số, lấy từ `guide.privacy_unit`).

**Không sửa** docstring `fl/dp_utils.py`, `fl/m1.py` và báo cáo `m1_dp.md` của Phase 9 (vẫn nói "stream"): giữ nguyên làm lịch sử, 13.12 là bản đúng
hơn

**Bằng chứng:** `interpret.py` (`_privacy_unit`), `interpret_report.py` (`_protection`), `limitations.py`

[quay lại dòng trong bảng](#row-1313)

#### 13.14

`python -m pytest -q`: **355 passed**, 8 cảnh báo (có từ trước, của Opacus/PyTorch), 645 giây, mã thoát 0 (trước đó 342; thêm 13 test: 4 cho mục 9.10,
1 cho trang 3 của demo, 1 cho mục hạn chế, 2 README song ngữ, các test README chạy cho cả hai file).

Lần chạy tập trung đầu tiên đỏ ở `test_the_two_readmes_say_the_same_thing_in_two_languages`: chỗ giữ chỗ `<...>` của lệnh `verify-dp` được dịch theo
ngôn ngữ; test nay chuẩn hoá phần trong `<...>`. `ppfeddata accept` sau thay đổi: vẫn **10 PASS, 1 PARTIAL (D10), 1 FAIL (D6c)**; D1 nay 338 hàm
test.

`ppfeddata package` chạy lại (MANIFEST, environment, lock) vì `interpretation.json` và báo cáo đổi hash. Trang 3 của demo xem trong trình duyệt thật:
có mục "Cấu hình nào cho yêu cầu nào", không lỗi

[quay lại dòng trong bảng](#row-1314)

#### 13.16

Lệnh mới `ppfeddata fed-baseline` (`fed_classifier.py`, PyTorch thuần chạy trong tiến trình, không qua Flower nên chỉ đo utility):

- MLP 128-64 huấn luyện bằng FedAvg trên **đúng các phân hoạch client của B3** (alpha 0,5, cùng seed), đánh giá trên cùng test thật;
- không tune siêu tham số (batch 256, lr 1e-3 như CVAE);
- vòng tốt nhất chọn theo val;
- hai ngân sách (30 vòng × 2 epoch như CVAE FL và 100 vòng);
- `FedMLPcw` dùng trọng số lớp tính từ tổng số đếm lớp của các client (**client phải chia sẻ số đếm lớp**);
- `CentMLP*` là đối chứng cùng công thức trên dữ liệu gộp.

Kết quả (macro-F1 test, 3 seed, 30 vòng): FedMLP 0,319 ± 0,011, FedMLPcw 0,429 ± 0,016, CentMLP 0,349, CentMLPcw 0,512; 100 vòng: 0,337 / 0,432 /
0,366 / 0,536.

So với route CVAE chỉ dùng dữ liệu sinh (TSTR-MLP): B3 0,420, M2 0,417: FedMLPcw **không khác trong nhiễu** (+0,009 và +0,012; recall lớp hiếm 0,314
so với 0,367 của B3: thấp hơn), FedMLP thường **thấp hơn** (−0,101); CentMLPcw cao hơn cả SMOTE (B1b-MLP 0,469).

Hệ quả cho 9.9: "chỗ dựa còn lại" của CVAE yếu đi: huấn luyện chính bộ phát hiện bằng FL không kém route CVAE, ít tốn hơn và không có dữ liệu sinh cần
bảo vệ; CVAE còn lại là dữ liệu chia sẻ được, mà nghiên cứu chỉ đo qua TSTR và không chứng minh được riêng tư.

Giới hạn: một kiến trúc không tune (CVAE được tune trên val), 3 seed, không có bản DP/SecAgg của bộ phân loại trực tiếp, chưa có SMOTE liên bang.

`interpret` đọc `results/fed_classifier.json` (khoá mới `fed_classifier` trong `interpretation.json`); mục 9.9, bullet "Why a CVAE at all?" ở 9.0 (nên
có cả trong README), một hàng của bảng 9.10 và danh sách hạn chế được sinh theo file này

**Bằng chứng:** `fed_classifier.py`, `results/fed_classifier.json`, `interpret_report.py`, `tests/test_fed_classifier.py`

[quay lại dòng trong bảng](#row-1316)

#### 13.17

Lệnh mới `ppfeddata sensitivity` (`sensitivity.py`): mỗi kịch bản là một "thế giới" riêng (`data/_sens/<tag>`, `artifacts/_sens/<tag>`, manifest
riêng; inventory và cache quét dữ liệu thô được chép nên không đọc lại file thô) chạy lại Phase 3-4, B0, B3 (và M1-ε5 họ DP-tuned cho A5) 3 seed, cùng
siêu tham số: **A4-s1, A4-s2** (`split_seed` 1 và 2; test chung nhóm với bản chính: 1 và 0 trong 11 nhóm), **A5-cap20** (`max_rows_per_stream: 20`;
mỗi stream trong train tối đa 4 dòng so với 190, trung bình 1,02 so với 1,16).

Kết quả (verdict theo luật spec trên test của chính thế giới đó): TSTR so với B0 (RF) **kém hơn** ở cả 4 thế giới (−0,051 đến −0,063); TSTR so với B0
(MLP) **hơn** ở cả 4 (+0,041 đến +0,092); R1 với MLP (TAug − B0) **hơn** ở cả 4 (+0,020 đến +0,043); chi phí DP (RF, MLP) **kém hơn** ở cả hai thế
giới có chạy (chính và A5: −0,141/−0,166 và −0,131/−0,174).

**Khác nhau duy nhất: R1 với RF** (TAug − B0): "không tác dụng" ở bản chính (+0,0006) và A5 (+0,0004) nhưng "hơn" ở A4-s1 (+0,0026) và A4-s2
(+0,0014): hiệu rất nhỏ (< 0,003) mà CI vượt 0 vì std giữa seed của B0-RF cực nhỏ, nên kết luận "không cải thiện RF" là đúng về độ lớn nhưng verdict
theo luật phụ thuộc nhóm test.

Báo cáo cuối có mục 8c (và bullet ở 9.0, nên có trong README), danh sách hạn chế nói A4 đã chạy và bao nhiêu so sánh giữ nguyên
verdict.

Giới hạn: chỉ hai lựa chọn khác của `split_seed`; 8/11 lớp con chỉ có một file capture nên đổi seed chủ yếu dời khối; siêu tham số chỉ tune một lần;
A2 (hạn mức) và A3 (11 lớp) vẫn chưa chạy

**Bằng chứng:** `sensitivity.py`, `results/sensitivity.json`, `results/reports/sensitivity.md`, `tests/test_fed_classifier.py`

[quay lại dòng trong bảng](#row-1317)

#### 13.18

Đã thử trên **venv sạch** (Python 3.13.5): `pip install -r requirements-lock.txt` và `pip install -e .` thoát 0, `--help`, `pytest -q` **346
passed, 9 skipped** (954,6 giây; ô bỏ qua cần dữ liệu đã xử lý hoặc mô hình), `run --stage trial --dry-run` in kế hoạch 10 cấu hình không
lỗi.

Bản sao chỉ chứa file git theo dõi (2,8 MB, không dữ liệu), lấy trước các thay đổi 13.16-13.17. Ghi ở `results/reports/clean_install.md`
(viết tay từ log, `accept` đọc file này). **Chưa kiểm**: Phase 1-5 từ dữ liệu thô trong bản sạch và chạy ma trận ở đó; nên D10 vẫn là
PARTIAL

[quay lại dòng trong bảng](#row-1318)

#### 13.19

Lệnh mới `ppfeddata mia` (`mia_model.py`): tấn công **có truy cập mô hình đã phát hành** (điểm = −ELBO âm của bản ghi dưới CVAE có điều kiện lớp, 8
mẫu z; điểm hiệu chỉnh = ELBO của mô hình tham chiếu − ELBO của mô hình đích, mô hình tham chiếu huấn luyện cùng công thức trên nửa kia của train
pool).

Train pool chia ngẫu nhiên thành hai nửa theo seed; mô hình A huấn luyện trên nửa 1, B trên nửa 2, theo đúng công thức FL của nghiên cứu chính (cùng ε
cho DP: 0,9998 / 4,9996 / 9,9993), tấn công theo cả hai chiều rồi lấy trung bình; AUC tính trong từng lớp rồi trung bình (cân bằng lớp), lớp hiếm báo
riêng.

Thành viên và không thành viên cùng nhóm capture nên không nhầm dịch chuyển phân phối với rò rỉ. Mỗi mô hình FL chạy trên một thế giới riêng
(`data/_mia`, `artifacts/_mia`). **Đối chứng dương (CVAE tập trung, cùng tấn công, 3 seed): đạt.**

AUC hiệu chỉnh 0,664 ± 0,022 với CVAE overfit 500 dòng (lớp hiếm 0,704; TPR tại FPR 1 % là 0,049), 0,545 ± 0,011 với 5.000 dòng × 100 epoch, 0,509 ±
0,005 với nửa train pool × 30 epoch: giảm đúng theo mức overfit, trong khi tấn công trên dữ liệu sinh của Phase 6 chỉ đạt 0,519 trên cùng CVAE
overfit.

**Mô hình FL (3 seed): B3 0,500 ± 0,004, M1-ε1 0,497 ± 0,002, M1-ε5 0,496 ± 0,001, M1-ε10 0,496 ± 0,002** (lớp hiếm 0,500 / 0,496 / 0,494 / 0,494;
điểm không hiệu chỉnh 0,499-0,500): **không phát hiện rò rỉ ở mô hình nào, kể cả mô hình không riêng tư B3.**

Hệ quả: D6c nay PASS nhờ tấn công này (chỉ tấn công này, tấn công trên dữ liệu sinh vẫn không qua); và DP **không đem lại lợi
ích riêng tư đo được** vì chưa có gì để giảm: B3 (5 client, 30 vòng, 30 epoch hiệu dụng) không ghi nhớ ở mức tấn công này nhìn
thấy.

Bảo đảm ε vẫn là bảo đảm hình thức; kết luận "không phát hiện" là bằng chứng vắng mặt chỉ cho một họ tấn công (dựa trên loss, có tham chiếu), mức bản
ghi, 3 seed; không kiểm group privacy (cả capture), không kiểm tấn công mạnh hơn (shadow model nhiều lần, LiRA đầy đủ), không kiểm mô hình overfit hơn
B3 ở bối cảnh FL.

SecAgg không được tấn công riêng vì không đổi trọng số phát hành. Báo cáo mục 9.4 có bảng đối chứng, bảng mô hình và AUC theo lớp; bullet R4 ở 9.0,
mục 9.9 và danh sách hạn chế nhắc kết quả; `accept` D6c đọc file này

**Bằng chứng:** `mia_model.py`, `results/mia_model.json`, `interpret_report.py` (`_mia_block`), `acceptance.py`, `tests/test_mia.py`

[quay lại dòng trong bảng](#row-1319)

#### 13.20

Lệnh `ppfeddata fed-baseline --protected` (`fed_protected.py`): MLP FedAvg có class weight, **tune trên val** (seed 0, 30 vòng; lưới 3 learning rate ×
2 độ rộng: chọn lr 0,003, rộng (256, 128); với DP lưới 3 lr × 3 cận cắt tại ε = 5: chọn lr 0,005 và cận cắt 8, **là biên của lưới** nên lưới còn nhỏ),
rồi chạy 6 biến thể × 3 seed:

- không bảo vệ,
- **SecAgg số học** (bộ lượng tử hóa của SecAgg+: trọng số n_i/max_weight, cắt ±16, làm tròn ngẫu nhiên 2^22 mức, cộng số nguyên; mặt nạ triệt tiêu
  chính xác nên không mô phỏng: chỉ đo ảnh hưởng số học lên utility, không đo bảo vệ hay chi phí),
- **DP-SGD ở client** ε = 1,
- 5,
- 10 (Opacus, Poisson, cùng bộ kế toán RDP và δ = 1e-5, một σ cho mỗi client cho cả lần chạy; ε đạt 1,000 / 4,999 / 10,000),
- và DP ε = 5 + SecAgg số học.

Mỗi dòng so với dòng của route CVAE **có cùng bảo vệ** (TSTR-MLP của B3, M2, M1d-ε, M3d).

Kết quả (macro-F1 test, 3 seed; trực tiếp / CVAE): không bảo vệ 0,417 / 0,420 (−0,003, không khác); SecAgg 0,416 / 0,417 (−0,001, không khác); DP ε 1
0,246 / 0,205 (+0,041, **hơn**); ε 5 0,285 / 0,258 (+0,028, không khác theo luật vì dưới std giữa seed); ε 10 0,292 / 0,243 (+0,048, **hơn**); DP ε
5 + SecAgg 0,281 / 0,256 (+0,026, không khác).

Tức **trực tiếp hơn route CVAE ở 2 trong 6 mức bảo vệ, không khác ở 4, kém hơn ở 0**; recall lớp hiếm của bộ phân loại trực tiếp thấp hơn rõ ở mức
không bảo vệ (0,298 so với 0,367) và gần nhau ở các mức còn lại.

Tune trên val **không cải thiện test** so với bản chưa tune ở 13.16 (0,417 so với 0,429; nằm trong std 0,02). Hệ quả cho 9.9: ngay cả khi cho route
trực tiếp cùng DP và SecAgg, route CVAE không thắng; phần còn lại của luận cứ cho CVAE là dữ liệu sinh chia sẻ được.

Giới hạn: lưới tune nhỏ và DP chạm biên, một kiến trúc MLP, lựa chọn vòng và siêu tham số dùng val không riêng tư (như CVAE), ε là
của cả kế hoạch (cận trên cho vòng được chọn), SecAgg là mô phỏng số học, class weight cần số đếm lớp của client (nhãn không được bảo
vệ).

Hai lần chạy đầu bị sập (mã 139) khi chạy song song với `mia` (Opacus + torch): chạy lại một mình, kết quả được cache theo `config_hash` ở
`artifacts/fed_protected_cache.json` để resume

**Bằng chứng:** `fed_protected.py`, `results/fed_classifier.json` (khoá `tuning`, `protected`), `interpret_report.py` (`_fed_protected`),
`tests/test_mia.py`

[quay lại dòng trong bảng](#row-1320)

#### 13.21

`python -m pytest -q`: **376 passed**, 8 cảnh báo (có từ trước), 583 giây, mã thoát 0 (365 trước đó; thêm 11 test ở `tests/test_mia.py`: nửa train
pool, AUC theo lớp, điểm hiệu chỉnh bỏ độ khó của bản ghi, −ELBO tất định, tấn công phát hiện CVAE overfit và không phát hiện hai mô hình giống nhau,
trung bình theo seed, bộ lượng tử hóa SecAgg+ khớp trung bình có trọng số trong cận lượng tử hóa, DP-SGD của MLP đếm bước và tái lập, các đoạn báo
cáo, D6c).

`accept` sau thay đổi: **11 PASS, 1 PARTIAL (D10), 0 FAIL** (D6c từ FAIL sang PASS nhờ 13.19). `package` chạy lại

[quay lại dòng trong bảng](#row-1321)

#### 13.22

`.gitignore` chỉ chặn `data/inventory/`, `interim/`, `processed/`, `partitions/` nên **`data/_sens/` (1.635 file: `train/val/test.parquet` của A4-s1,
A4-s2, A5-cap20 và cache quét `_scan/*.npz`) đã lọt vào commit `1d67fda` và đã push**; `data/_mia/` (126 MB) chưa bị chặn.

Nay `.gitignore` chặn mọi thứ dưới `data/` trừ `data/.gitkeep`, và `data/_sens/` được bỏ khỏi index (`git rm --cached`, file trên đĩa giữ nguyên).
**Các file vẫn còn trong lịch sử git và trên GitHub** cho tới khi viết lại lịch sử (chưa làm, chờ người dùng quyết định)

[quay lại dòng trong bảng](#row-1322)

## Phase 14 - Vòng tối ưu M1, M2, M3 (O0-O5, spec v1.4)

| # | Spec nói | Thực tế / thay đổi | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| O0.1 | Bảng điểm nhiều chỉ số, mặt Pareto, mốc (Phase 14, O0) | <a id="row-o01"></a>Lệnh mới `ppfeddata scorecard` (`scorecard.py`) đọc `summary.csv`, `runs.csv` (std của recall lớp hiếm theo seed), `mia_model.json`, `fed_classifier.json`; ghi `results/scorecard.json` và `results/reports/scorecard.md`; `--freeze-baseline` ghi `results/scorecard_baseline.json` một lần (lần hai bị từ chối). [toàn văn ở dưới](#o01) | `scorecard.py`, `tests/test_scorecard.py` (10 test) | ĐÃ GHI |
| O0.2 | Luật hợp lệ | <a id="row-o02"></a>**Phát hiện khi lập bảng điểm:** các con số DP hay được dẫn nhất (M1 ε 1/5/10 = 0,266 / 0,285 / 0,292, M3 ε 5 = 0,290, TSTR-MLP) là của biến thể **có nhiễu phần dư**, mà `residual_std` tính từ train ngoài ε. [toàn văn ở dưới](#o02) | `results/reports/scorecard.md` | ĐÃ GHI |
| O0.3 | Mặt Pareto ở mốc | <a id="row-o03"></a>Mặt Pareto: B3, M2 (không DP), M1-ε1, M1-ε5, M3-ε5. [toàn văn ở dưới](#o03) | `results/scorecard_baseline.json` | ĐÃ GHI |
| O1.1 | O1(a): `residual_std` theo lớp bằng DP | <a id="row-o11"></a>`fl/dp_stats.py`: sau huấn luyện, mỗi client dùng mô hình cuối (đã DP, nên là hậu xử lý) tính phần dư trên cột số, **cắt chuẩn L2 về `res_clip` = C**, công bố (S_c = Σ r⊙r, N_c) cho mọi lớp kèm nhiễu Gauss; độ nhạy của cả lần công bố (thêm/bớt một bản ghi) là √(C⁴ + 1) vì ‖r⊙r‖₂ ≤ ‖r‖₂² ≤ C². [toàn văn ở dưới](#o11) | ở dưới | ĐÃ GHI |
| O1.2 | O1(c): cân bằng lớp ở client | <a id="row-o12"></a>Trọng số lớp trong loss (`hp.cw_power` = p): w_c = (n / (số lớp có mặt × n_c))^p, kẹp ở 10, chuẩn hoá để trung bình theo bản ghi bằng 1; tính từ nhãn của chính client (nhãn không được bảo vệ, như cả nghiên cứu). [toàn văn ở dưới](#o12) | ở dưới | ĐÃ GHI |
| O1.3 | O1(b): tune ở quy mô thật, riêng từng ε | <a id="row-o13"></a>`tune_dp_full.py`, lệnh `tune-dp-full`: mỗi thử nghiệm là một lần FL thật (Flower, 5 client, seed 0, cùng đường mã M1), 30 thử nghiệm mỗi ε (Optuna TPE, SQLite, resume được), thử nghiệm đầu là thiết lập M1d-t21 cộng thống kê 5 %. [toàn văn ở dưới](#o13) | `tune_dp_full.py`, `configs/best_cvae_dp_full.yaml` | ĐÃ GHI (tìm kiếm và bước chốt xong 2026-10-08; kết quả ở O1.9) |
| O1.4 | Kết quả từng phần của O1(b) (người dùng dừng lúc 16:35 ngày 2026-10-07 để chuyển agent) | <a id="row-o14"></a>**ε = 5 xong:** 30 thử nghiệm, 26 hoàn tất, 4 lỗi. [toàn văn ở dưới](#o14) | ở dưới | ĐÃ GHI (tiếp tục ở O1.8, O1.9) |
| O1.5 | Tiếp tục O1(b) sau bàn giao: bỏ width 256, sampler không lặp | <a id="row-o15"></a>(1) Thử nghiệm có width 256 bị **cắt ngay** (`optuna.TrialPruned`, `tune_dp_full.skip_reason`) thay vì chạy rồi chết sau ~8 phút vì hết RAM (O1.4). [toàn văn ở dưới](#o15) | `tune_dp_full.py`, `tests/test_o1.py` (2 test mới) | ĐÃ GHI |
| O1.8 | Rút gọn ngân sách tìm kiếm (người dùng duyệt 2026-10-07 23:14) | <a id="row-o18"></a>**Bằng chứng (val, 1 seed, chỉ tính thử nghiệm hoàn tất):** ε 5: tốt nhất theo thời gian 0,225 (anchor) → 0,236 sau 1,5 giờ → 0,259 sau 2,1 giờ → 0,272 sau 2,6 giờ: tìm lâu có ích (+0,047, lớn hơn độ lệch seed 0,02-0,04 của M1 trên test). [toàn văn ở dưới](#o18) | `tune_dp_full.py`, `tests/test_o1.py`, `artifacts/o1_search.log` | ĐÃ GHI |
| O1.9 | Kết quả O1 trên test (3 seed, bộ phân loại theo val; `results/reports/scorecard.md`, 2026-10-08) | <a id="row-o19"></a>**CVAE tune lại theo từng ε ở quy mô thật không cải thiện có ý nghĩa.** [toàn văn ở dưới](#o19) | ở dưới | ĐÃ GHI |
| O1.6 | So với mốc (O0) | <a id="row-o16"></a>`vs_baseline` trước đây chỉ so các nhãn có ở cả hai bảng, nên các dòng mới `M1o-eps<e>`, `M3o-eps<e>` (và `(plain)`) không được so. [toàn văn ở dưới](#o16) | `scorecard.py`, `tests/test_scorecard.py` (1 test mới) | ĐÃ GHI |
| O1.7 | Giao thức trộn mới TAugR (người dùng duyệt 2026-10-07) | <a id="row-o17"></a>TAug của Phase 6 thêm dữ liệu sinh cho mọi lớp tới 20.000 dòng, nên lớp hiếm (1.000-3.000 dòng thật) nhận tới 19.000 dòng sinh; mức lợi so với B0 ≈ 0 ở mọi cấu hình (O0.3). [toàn văn ở dưới](#o17) | ở dưới | ĐÃ CHẠY ở O3.2 (B3, M2, MGs, MGb): mức lợi ≈ 0 |
| O2.1 | O2(a): M3-distributed (người dùng chọn làm cả (a) và (b), 2026-10-07) | <a id="row-o21"></a>DP phân tán qua SecAgg không hợp lệ cho M1/M3 hiện tại (nhiều bước DP-SGD cục bộ + Adam ở client: nhiễu của client khác đã đi qua huấn luyện phi tuyến trước khi cộng). [toàn văn ở dưới](#o21) | ở dưới | KHÔNG CHẠY: đổi hướng sang FedDP-Marginal (2026-10-08, O2.3); code và test giữ lại |
| O2.2 | O2: băng thông SecAgg+ (người dùng duyệt vá Flower, 2026-10-07) | <a id="row-o22"></a>**Phát hiện:** client SecAgg+ của Flower gửi vector đã che dạng **int64** dù modulus là bao nhiêu (8 byte/tham số; `secaggplus_mod._collect_masked_vectors`), nên đổi `quantization_range`/`modulus_range` trong cấu hình không giảm byte. [toàn văn ở dưới](#o22) | ở dưới | QUÉT CHO CVAE KHÔNG CHẠY (đổi hướng); mã hoá uint32 được dùng cho FedDP-Marginal ở O2.3 |
| O3.1 | O3: bộ sinh thứ hai (người dùng chọn tự viết, 2026-10-07) | <a id="row-o31"></a>`models/marginal.py` (`MG`): 37 thuộc tính (13 cột số chia 64 bin đều trên miền mã hoá [−5; 5], miền này công khai vì giá trị đã kẹp ở `clip_sigma`; 19 cờ/nhị phân; 5 cột phân loại). [toàn văn ở dưới](#o31) | ở dưới | TÌM LƯỚI XONG (val, seed 0: ε 1 0,342 với 32 bin; ε 5 0,407 với 4 bin; ε 10 0,410 với 8 bin; chênh lệch trong lưới ≈ ±0,02), 3 SEED XONG (kết quả ở O1.9) |
| O2.3 | O2 mới (sau khi đổi hướng): DP phân tán chặt chẽ cho FedDP-Marginal (người dùng duyệt 2026-10-08) | <a id="row-o23"></a>**Đổi hướng (2026-10-08):** bộ sinh chính của khung là **FedDP-Marginal** (`models/marginal.py`, cấu hình MGd/MGl/MGs), CVAE thành đối chứng (bằng chứng O1.9); tìm kiếm DP-FedSGD và quét bit SecAgg cho CVAE không chạy. [toàn văn ở dưới](#o23) | ở dưới | ĐÃ GHI |
| O3.2 | O3: đánh giá đủ và cải tiến FedDP-Marginal (người dùng duyệt 2026-10-08) | <a id="row-o32"></a>**(b) Cải tiến** (`models/marginal_bn.py`: mạng Bayes theo lớp, cây là trường hợp bậc 1; mọi tuỳ chọn giữ nguyên số bảng mỗi bản ghi của 3 lần công bố nên kế toán không đổi). [toàn văn ở dưới](#o32) | ở dưới | ĐÃ GHI |
| O3.3 | O3 thêm: hậu xử lý các bảng đã công bố (người dùng duyệt 2026-10-08) | <a id="row-o33"></a>`marginal.refine` (không tốn thêm ε, chỉ dùng bảng đã công bố) … [toàn văn ở dưới](#o33) | ở dưới | ĐÃ GHI |
| O4.1 | O4: `ppfeddata recommend` (người dùng duyệt 2026-10-07) | <a id="row-o41"></a>`recommend.py`: đầu vào là yêu cầu triển khai: server có tin được không (không tin: chỉ giữ cấu hình có SecAgg hoặc DP cục bộ), client có thể thông đồng không (có: DP phân tán tính ε với một client trung thực), ε tối đa, MB/vòng, MB tổng, số vòng, ưu tiên (macro-F1 TSTR, F1 nhị phân, recall lớp hiếm), recall lớp hiếm tối thiểu. [toàn văn ở dưới](#o41) | ở dưới | CODE XONG (chạy khi bảng điểm có các dòng mới) |
| O4.2 | O4: độ bền, 11 lớp, recommend mở rộng, mục 9.10b (người dùng duyệt mức gọn 2026-10-08) | <a id="row-o42"></a>**(a) Liên bang (ε 5, `ppfeddata robustness`, `results/reports/robustness.md`):** FedDP-Marginal chỉ công bố tổng qua client, nên với nhiễu phân tán bảng đã công bố không phụ thuộc cách chia; nhiễu của mỗi client gieo theo (seed, lần công bố, mã client) nên α 0,1 và α 10 cho **kết quả giống hệt** (TSTR 0,412, F1 nhị phân 0,903, recall hiếm 0,287; 1 seed, đúng như kế hoạch). [toàn văn ở dưới](#o42) | ở dưới | ĐÃ GHI |
| O5.1 | O5: báo cáo và đóng gói (người dùng duyệt 2026-10-08, cả phần tuỳ chọn) | <a id="row-o51"></a>**Spec v1.5:** đổi tiền đề (FedDP-Marginal là bộ sinh chính, CVAE đối chứng), luật O2-O5 (DP phân tán Skellam qua SecAgg+ thật, ε theo số client trung thực, chọn trên val bằng 3 seed, hậu xử lý không tốn ε, không giảm nhiễu riêng cho lớp hiếm, độ bền, `recommend`), lịch sử thay đổi. [toàn văn ở dưới](#o51) | ở dưới | ĐÃ GHI |
| O5.2 | D10: chạy lại Phase 1-5 từ dữ liệu thô trên bản sao sạch (người dùng duyệt 2026-10-08) | <a id="row-o52"></a>Bản sao `git ls-files -co --exclude-standard` ở 1a0c6c8 (214 file, 3,8 MB, không có `data/`, `artifacts/`, `configs/local.yaml`), venv mới, cài theo `requirements-lock.txt` (523 s), dữ liệu thô qua `PPFEDDATA_RAW_ROOT`; `inventory` 126 s, `harmonize` 2.547 s (quét đủ, không cache), `sample` 414 s, `preprocess` 14 s, `check` 175 s, mọi lệnh exit 0. [toàn văn ở dưới](#o52) | `results/reports/clean_install.md`, `acceptance.py` | ĐÃ GHI |

#### O0.1

Lệnh mới `ppfeddata scorecard` (`scorecard.py`) đọc `summary.csv`, `runs.csv` (std của recall lớp hiếm theo seed), `mia_model.json`,
`fed_classifier.json`; ghi `results/scorecard.json` và `results/reports/scorecard.md`; `--freeze-baseline` ghi `results/scorecard_baseline.json` một
lần (lần hai bị từ chối).

Bộ phân loại của mỗi giao thức chọn theo **macro-F1 val**, nên số TSTR của bảng điểm có thể khác số "MLP" hay "RF" của báo cáo
cuối

[quay lại dòng trong bảng](#row-o01)

#### O0.2

**Phát hiện khi lập bảng điểm:**

- các con số DP hay được dẫn nhất (M1 ε 1/5/10 = 0,266 / 0,285 / 0,292, M3 ε 5 = 0,290, TSTR-MLP) là của biến thể **có nhiễu phần dư**, mà
  `residual_std` tính từ train ngoài ε.
- Báo cáo cuối đã dùng decoder thuần làm số chính (spec 7, v1.3), nhưng bảng tóm tắt khi trao đổi đã dẫn nhầm số
  này.
- Số hợp lệ (decoder thuần, bộ phân loại theo val): **M1 ε 1 / 5 / 10 = 0,227 / 0,258 / 0,243, M3 ε 5 = 0,256**; B3 0,420, M2 0,417. Tức khoảng cách
  do DP gây ra là 0,16-0,19 macro-F1, không phải 0,13

[quay lại dòng trong bảng](#row-o02)

#### O0.3

Mặt Pareto: B3, M2 (không DP), M1-ε1, M1-ε5, M3-ε5. **M1-ε10 bị M1-ε1 và M1-ε5 trội** (ε lớn hơn mà utility không hơn): đường utility
theo ε không đơn điệu, vì họ DP được tune ở ε 5 rồi dùng cho cả ba mức (O1 tune riêng từng ε). TAug gain ≈ 0 (\|Δ\| ≤ 0,001) ở mọi cấu
hình.

Bộ phân loại trực tiếp bằng FL (tham chiếu) ở DP: 0,246 / 0,285 / 0,292, **cao hơn route CVAE hợp lệ** ở cùng ε. MIA có truy cập mô hình chưa chạy cho
M2 và M3 (n/a)

[quay lại dòng trong bảng](#row-o03)

#### O1.1

`fl/dp_stats.py`: sau huấn luyện, mỗi client dùng mô hình cuối (đã DP, nên là hậu xử lý) tính phần dư trên cột số, **cắt chuẩn L2 về `res_clip` =
C**, công bố (S_c = Σ r⊙r, N_c) cho mọi lớp kèm nhiễu Gauss; độ nhạy của cả lần công bố (thêm/bớt một bản ghi) là √(C⁴ + 1) vì ‖r⊙r‖₂ ≤ ‖r‖₂² ≤
C².

Server cộng và lấy std_c = √(max(S_c, 0) / max(N_c, 1)), kẹp ở C. **Khác Phase 7:** là căn của trung bình bình phương (không trừ trung bình phần dư,
vì công bố thêm Σ r tốn thêm nhiễu) và tính trên phần dư đã cắt.

Kế toán: một lần Gauss không lấy mẫu (RDP α / 2σ²), ghép RDP với DP-SGD của từng client; `sigma_stat` đặt sao cho riêng lần công bố tốn `stat_frac` ×
ε, rồi σ huấn luyện hiệu chỉnh lại để tổng đạt ε.

Khi có thống kê, kế toán dùng thêm các bậc α tới 1024 (`STAT_ALPHAS`; với bậc mặc định ≤ 63 của Opacus, một lần công bố không thể có ε dưới ~0,12);
không có thống kê thì kế toán giữ nguyên như cũ. Bộ tính lại ε độc lập (`eval/dp_check.py`) cộng a / (2σ_stat²).

Hiệu chỉnh σ_stat tự viết (tìm nhị phân), vì `get_noise_multiplier` của Opacus bước 0,01 × 10 quá thô ở đây.

Kiểm tra: ε = 5, `stat_frac` 0,05: σ_stat 14,57, σ huấn luyện 2,7686 → 2,7715 cho client 4.000 dòng (lần công bố gần như không làm tăng nhiễu huấn
luyện); ε kết hợp 4,998 (Opacus) và 4,999 (độc lập)

**Bằng chứng:** `fl/dp_stats.py`, `fl/dp_utils.py`, `eval/dp_check.py`, `tests/test_o1.py`

[quay lại dòng trong bảng](#row-o11)

#### O1.2

Trọng số lớp trong loss (`hp.cw_power` = p): w_c = (n / (số lớp có mặt × n_c))^p, kẹp ở 10, chuẩn hoá để trung bình theo bản ghi bằng 1; tính từ nhãn
của chính client (nhãn không được bảo vệ, như cả nghiên cứu).

Dưới DP-SGD gradient từng mẫu sau khi nhân trọng số vẫn bị cắt về C nên ε không đổi; hệ quả là trọng số chỉ có tác dụng với các mẫu có gradient nhỏ
hơn C. p = 0 giữ nguyên hành vi cũ (mọi lần chạy trước không đổi).

Không dùng lấy mẫu cân bằng lớp: phá giả định lấy mẫu Poisson đều của kế toán

**Bằng chứng:** `fl/core.py` (`class_weights`), `models/cvae.py` (`loss_terms(..., weights)`)

[quay lại dòng trong bảng](#row-o12)

#### O1.3

`tune_dp_full.py`, lệnh `tune-dp-full`: mỗi thử nghiệm là một lần FL thật (Flower, 5 client, seed 0, cùng đường mã M1), 30 thử nghiệm mỗi ε (Optuna
TPE, SQLite, resume được), thử nghiệm đầu là thiết lập M1d-t21 cộng thống kê 5 %.

Không gian: latent {8, 16, 32}, width {64, 128, 256}, batch {256, 512, 1024, 2048}, β [0,1; 2], lr [5e-4; 2e-2] (rộng hơn Phase 9 vì lr chọn được
0,0045 sát biên 5e-3), C [0,5; 50], vòng {15, 30, 50}, epoch cục bộ {1, 2, 4}, `cw_power` {0; 0,5; 1}, `stat_frac` {0,02; 0,05; 0,1}, `res_clip` {0,5;
1; 2; 4}.

Điểm: macro-F1 **val** của RF (100 cây) trên 5.000 dòng sinh mỗi lớp, lấy biến thể tốt hơn giữa decoder thuần và nhiễu phần dư DP; F1 nhị phân và
recall lớp hiếm val được lưu kèm. Sổ chạy và tập test không bị đụng tới.

Bước chốt (`--final`): thử nghiệm tốt nhất của mỗi ε chạy 3 seed thành `M1o-t<n>-eps<e>` và `M3o-...` (cùng thiết lập + SecAgg+, mỗi client vẫn tự đủ
nhiễu: M3-local), mỗi mô hình đánh giá hai biến thể đều nằm trong ε

[quay lại dòng trong bảng](#row-o13)

#### O1.4

**ε = 5 xong:**

- 30 thử nghiệm, 26 hoàn tất, 4 lỗi.
- Tốt nhất là **#27**: macro-F1 val **0,272** (decoder thuần; F1 nhị phân val 0,880; recall lớp hiếm val 0,219; ε 4,9998; FL 105 s) so với **0,225**
  của anchor (#0 = thiết lập M1d-t21 + thống kê 5 %; FL 407 s).
- Tham số #27: latent 8, width 64, batch 1024, β 0,136, lr 0,0096, C 22,9, 50 vòng × 1 epoch, `cw_power` 0,5, `stat_frac` 0,02, `res_clip` 1,0 (#25
  gần như vậy: 0,271).
- Biến thể nhiễu phần dư DP thắng ở 8/26 thử nghiệm nhưng không ở nhóm đầu (tốt nhất 0,251); ở #27 nó cho 0,269.
- **ε = 1 dừng ở 5 thử nghiệm:** #0 (anchor) 0,206, #3 0,128; #1, #2 lỗi; #4 bị dừng giữa chừng và được đánh dấu FAIL. **ε = 10 chưa chạy.**
- **Lỗi:** mọi thử nghiệm có width 256 (ε 5: #1, #9, #20, #22; ε 1: #1) và một lần batch 2048 / latent 32 (ε 1: #2; cùng tham số ở ε 5 thì chạy được)
  chết vì actor Ray mất kết nối (Windows 10054) sau 3 lần thử: rất có thể hết RAM (gradient từng mẫu của Opacus × 5 actor song song, máy có 15,7 GB bộ nhớ dùng được).
  Chưa đánh giá trên test, chưa có số 3 seed

**Bằng chứng:** `artifacts/optuna_dpfull_eps{5,1}_6class.db`, `artifacts/o1_search.log`, `configs/best_cvae_dp_full.yaml` (chỉ có ε 5)

[quay lại dòng trong bảng](#row-o14)

#### O1.5

- (1) Thử nghiệm có width 256 bị **cắt ngay** (`optuna.TrialPruned`, `tune_dp_full.skip_reason`) thay vì chạy rồi chết sau ~8 phút vì hết RAM
  (O1.4).
  - Danh sách lựa chọn của `SPACE` giữ nguyên, vì study đã có từ chối phân phối categorical khác.
  - Ở ε = 5 không thử nghiệm width 256 nào hoàn tất, nên không gian thực tế của ba study vẫn như nhau.
  - Tổ hợp batch 2048 / latent 32 không bị cắt (cùng tham số chạy được ở ε 5).
- (2) Vì thử nghiệm bị cắt hay lỗi vẫn bị `study.optimize(n_trials=...)` tính vào ngân sách, vòng chạy đổi thành: lặp đến khi đủ `n_trials` thử nghiệm
  COMPLETE, tối đa 3 × `n_trials` lần thử.
- (3) `TPESampler(seed=0)` tạo lại mỗi lần gọi lệnh sẽ lặp đúng các điểm khởi đầu đã chạy (bằng chứng: #1-#4 của ε 1 trùng tham số #1-#4 của ε 5);
  sampler nay đặt lại sau khi nạp study với `seed + số thử nghiệm đã có`.
  - Hệ quả: ε 1 (resume) và ε 10 (mới, seed 1 vì anchor đã xếp hàng) có điểm khởi đầu khác ε 5; study ε 5 không bị ảnh hưởng (đã
    xong)

[quay lại dòng trong bảng](#row-o15)

#### O1.8

**Bằng chứng (val, 1 seed, chỉ tính thử nghiệm hoàn tất):**

- ε 5: tốt nhất theo thời gian 0,225 (anchor) → 0,236 sau 1,5 giờ → 0,259 sau 2,1 giờ → 0,272 sau 2,6 giờ: tìm lâu có ích (+0,047, lớn hơn độ lệch
  seed 0,02-0,04 của M1 trên test).
- ε 1: 0,206 → 0,229 sau 0,4 giờ → 0,234 sau 1,8 giờ: sau 25 phút đầu chỉ thêm +0,005, dưới độ lệch seed (0,03).
- Trong khi đó bộ sinh MG (O3.1) đạt 0,342 / 0,407 / 0,410 ở ε 1 / 5 / 10 trên val, hơn mọi thử nghiệm CVAE 0,11-0,14.
- **Thay đổi:** ε 1 dừng ở **28** thử nghiệm hoàn tất (#36 bị dừng giữa chừng, đánh dấu FAIL); ε 10 **12** thử nghiệm thay vì 30; tìm kiếm DP-FedSGD
  (O2) **12** thử nghiệm mỗi ε thay vì 30.
- Thêm chặn **width 128 + batch 2048** (`skip_reason`): #11 và #28 ở ε 1 đều chết vì actor Ray mất kết nối (10054); #28 chết khi máy không chạy gì
  khác.
- Hệ quả: ba ε không còn cùng ngân sách (30 / 28 / 12); ghi rõ trong báo cáo.
- **Kết quả tìm kiếm (val, seed 0):** ε 1: tốt nhất #33 0,234 (anchor 0,206; latent 8, width 128, batch 256, 30 vòng × 4 epoch, C 0,64, `cw_power` 1,
  `stat_frac` 0,02, `res_clip` 4, decoder thuần); ε 5: #27 0,272 (anchor 0,225); ε 10: #12 0,277 (anchor 0,267; latent 8, width 128, batch 256, 30 ×
  2, C 5,3, `cw_power` 0, `stat_frac` 0,05, nhiễu phần dư DP), 12 thử nghiệm: 9 hoàn tất, 6 bị cắt theo luật RAM

[quay lại dòng trong bảng](#row-o18)

#### O1.9

**CVAE tune lại theo từng ε ở quy mô thật không cải thiện có ý nghĩa.**

- TSTR macro-F1 (mốc O0 → O1): ε 1: M1 0,227 ± 0,030 → M1o 0,182 ± 0,019 (DP phần dư) / 0,195 ± 0,052 (thuần), M3o 0,170-0,184: **kém hơn mốc**; ε 5:
  M1 0,258 ± 0,018 → M1o 0,271-0,287 ± 0,03, M3 0,256 → M3o 0,261-0,272: trong độ lệch seed; ε 10: M1 0,243 ± 0,037 → M1o 0,271-0,289 ± 0,04-0,06, M3o
  0,261-0,263: trong độ lệch seed.
- Ở ε 1 thử nghiệm #33 tốt trên val (0,234, 1 seed) nhưng kém trên test: chọn quá khớp val khi mỗi thử nghiệm chỉ có 1 seed (winner's curse); val của
  chính các lần chạy chốt cũng thấp (0,17-0,19).
- Thống kê phần dư có DP (O1(a)) cho biến thể DP hợp lệ nhưng không hơn decoder thuần.
- Lợi ích có thật: mô hình nhỏ hơn ở ε 5 (width 64: 0,54 MB/vòng so với 1,46; FL 122 s so với 272 s).
- **Bộ sinh MG (O3) vượt xa:** MGd ε 1 / 5 / 10 = 0,349 ± 0,026 / 0,417 ± 0,009 / 0,427 ± 0,008 (B3 không DP 0,420 ± 0,014; M2 0,417), recall lớp hiếm
  0,187 / 0,291 / 0,312 (B3 0,367), F1 nhị phân 0,821 / 0,909 / 0,897; MGl (DP cục bộ) 0,253 / 0,374 / 0,413.
- Mặt Pareto: B3, M2, MGd-ε1, MGd-ε5, MGd-ε10, MGl-ε10; mọi dòng CVAE có DP đều bị trội. TAug gain vẫn ≈ 0 ở mọi cấu hình, kể cả
  MG

**Bằng chứng:** `results/reports/scorecard.md`, `results/scorecard.json`, `results/reports/recommend.md`

[quay lại dòng trong bảng](#row-o19)

#### O1.6

`vs_baseline` trước đây chỉ so các nhãn có ở cả hai bảng, nên các dòng mới `M1o-eps<e>`, `M3o-eps<e>` (và `(plain)`) không được so.

Nay mỗi dòng của vòng tối ưu được so với dòng **hợp lệ** của mốc cùng phương pháp và ε (`scorecard.counterpart`); mốc chỉ có
M3 ở ε 5, nên M3o ở ε 1 và 10 được so với M1 cùng ε (ở mốc, SecAgg hầu như không đổi utility: ε 5, M3 0,256 so với M1
0,258).

Bảng "Change against the baseline" có thêm cột `baseline` ghi dòng mốc đã dùng. Luật seed giữ nguyên

[quay lại dòng trong bảng](#row-o16)

#### O1.7

TAug của Phase 6 thêm dữ liệu sinh cho mọi lớp tới 20.000 dòng, nên lớp hiếm (1.000-3.000 dòng thật) nhận tới 19.000 dòng sinh; mức lợi so với B0 ≈ 0
ở mọi cấu hình (O0.3).

**TAugR** giữ toàn bộ dòng thật và chỉ thêm dòng sinh cho **lớp hiếm** (≤ 5.000 dòng train), số dòng = tỉ lệ × số dòng thật của lớp, tỉ lệ ∈ {0,25;
0,5; 1; 2} chọn theo macro-F1 **val** của seed 0 (mỗi bộ sinh × bộ phân loại một lựa chọn), rồi dùng cho mọi seed.

Tỉ lệ 0 (= B0) không là ứng viên: giao thức đo phần đóng góp của dữ liệu sinh. Dùng lại `synthetic.npz` đã lưu, không huấn luyện lại bộ sinh. Bảng
điểm có thêm trục utility `taugr_gain` (= macro-F1 TAugR − B0 cùng bộ phân loại; bộ phân loại chọn theo val). Mốc O0 không có trục này (n/a trong bảng
so mốc).

Hạn chế: chọn tỉ lệ trên val thật không riêng tư, như việc chọn bộ phân loại

**Bằng chứng:** `eval/taug_rare.py`, lệnh `taug-rare`, `scorecard.py`, `aggregate.py`, `tests/test_taug_rare.py` (3 test)

[quay lại dòng trong bảng](#row-o17)

#### O2.1

DP phân tán qua SecAgg không hợp lệ cho M1/M3 hiện tại (nhiều bước DP-SGD cục bộ + Adam ở client: nhiễu của client khác đã đi qua huấn luyện phi tuyến
trước khi cộng).

**(a) DP-FedSGD** (`fl/dpfedsgd.py`): mỗi vòng **một** bước; mỗi client lấy mẫu Poisson với cùng tỉ lệ q, cộng gradient từng mẫu đã cắt về C
(torch.func, vmap), thêm N(0, σ²C²/K); SecAgg trả về tổng = cơ chế Gauss của DP-SGD tập trung trên hợp dữ liệu với tỉ lệ q; server chia cho q·N công
khai, bước Adam (hậu xử lý).

Kế toán: T vòng Gauss lấy mẫu con, ghép với lần công bố thống kê phần dư có nhiễu cũng chia cho K (`noise_share` 1/K = phần **(b)**). σ hiệu chỉnh
bằng `dp_utils.calibrate_noise` (tách từ `calibrate_sigma`, hành vi cũ không đổi, có test).

**Giả định tin cậy:** client làm đúng giao thức; nếu chỉ h client thêm nhiễu thật thì σ hiệu dụng = σ√(h/K); báo cáo ε với h = K và h = 1. Ví dụ ε 5,
q 0,023, 20 vòng: σ 0,62, ε (h = K) 4,995, ε (h = 1) 34,4.

**Mô phỏng trong tiến trình** (không Flower): mặt nạ SecAgg+ triệt tiêu chính xác; lượng tử hoá ngẫu nhiên của SecAgg+ được mô phỏng (cắt ±16, 2²²
mức).

**Hạn chế:** kế toán là của tổng Gauss liên tục; vì tin nhắn của một client không tự nó DP, lượng tử hoá từng tin nhắn không hẳn là hậu xử lý;
chứng minh chặt cần cơ chế rời rạc (discrete Gaussian phân tán, Kairouz 2021; Skellam, Agarwal 2021); bước lượng tử 7,6e-6 nhỏ hơn rất nhiều so với
nhiễu.

Byte mỗi vòng là **ước tính** = byte/tham số đo ở M2 × số tham số (0,81 MB/vòng cho 13.388 tham số); số vòng lớn hơn M1/M3
nhiều nên bảng điểm có thêm cột tổng MB = MB/vòng × số vòng (trục chi phí mới `bytes_total`). Tốc độ: ~0,1-0,25 s/vòng trên 1
luồng.

Tìm kiếm `tune-fedsgd` (Optuna theo từng ε, cùng cách chấm điểm val như O1, thống kê với `noise_share` 1/K) và bước chốt `M3f-t<n>-eps<e>`

**Bằng chứng:** `fl/dpfedsgd.py`, `tune_fedsgd.py`, `fl/dp_utils.py`, `scorecard.py`, `aggregate.py`, `tests/test_dpfedsgd.py` (8 test)

[quay lại dòng trong bảng](#row-o21)

#### O2.2

**Phát hiện:**

- client SecAgg+ của Flower gửi vector đã che dạng **int64** dù modulus là bao nhiêu (8 byte/tham số; `secaggplus_mod._collect_masked_vectors`), nên
  đổi `quantization_range`/`modulus_range` trong cấu hình không giảm byte.
- **Vá** (trong tiến trình của dự án, không sửa gói đã cài; `secagg.set_compact`, bật theo từng lần chạy bằng `secagg.compact`): sau phép `mod` cuối,
  client ép kiểu về uint32 (modulus 2^32) hay uint16 (2^16); server cộng các mảng uint và tràn số chính là phép cộng mod 2^b của giao thức; `mod` phía
  server ép về int64 trước (NumPy 2 từ chối `uint16 % 65536`).
- Mức: `c32` = modulus 2^32, 2^22 mức (tổng giống M2, chỉ đổi byte); `c16` = modulus 2^16, 2^13 mức (5 × 2^13 < 2^16 nên tổng không tràn,
  `check_compact`; bước lượng tử 2·16/2^13 ≈ 0,004 trên mỗi tham số đã nhân trọng số, thô hơn M2).
- Mỗi lần chạy vẫn đi qua kiểm tra tổng từng vòng của `secagg.verify_round`.
- Cấu hình `M2-c32`, `M2-c16`, `M3o-t<n>-eps<e>-c16`; lệnh `secagg-bits`. Mặc định (không `compact`) giữ nguyên hành vi cũ

**Bằng chứng:** `fl/secagg.py`, `fl/app.py`, `fl/bandwidth.py`, `aggregate.py`, `scorecard.py`, `tests/test_secagg_compact.py` (5 test)

[quay lại dòng trong bảng](#row-o22)

#### O3.1

`models/marginal.py` (`MG`): 37 thuộc tính (13 cột số chia 64 bin đều trên miền mã hoá [−5; 5], miền này công khai vì giá trị đã kẹp ở `clip_sigma`;
19 cờ/nhị phân; 5 cột phân loại).

**Ba lần công bố**, mỗi lần là tổng qua client của bảng đếm + nhiễu Gauss (một bản ghi thêm 1 vào một ô của mỗi bảng, nên độ nhạy L2 của m bảng là
√m; tổng các bảng đếm là đúng thứ SecAgg tính, và vì mỗi lần công bố là **một** cơ chế cộng được nên chia nhiễu cho client là **hợp lệ**, khác với
M1/M3):

- (1) biên 1 chiều mịn theo lớp → bin thô theo phân vị (hậu xử lý);
- (2) mọi cặp 2 chiều trên bin thô → MI có nhiễu → cây khung lớn nhất (Chow-Liu);
- (3) bảng (gốc, y) và (cha, con, y) của các cạnh.
  - Lấy mẫu theo cây cho từng lớp, cột số tinh chỉnh bằng biên mịn rồi đều trong bin, cuối cùng qua cùng `postprocess` như CVAE. Kế toán zCDP (ρ =
    Δ²/2σ², ε = ρ + 2√(ρ ln 1/δ)), chia ρ theo `split`.
  - Biến thể `MGd` (nhiễu phân tán 1/K, ε khi một client trung thực = ρ·K) và `MGl` (mỗi client đủ nhiễu: DP cục bộ, không tin client
    khác).
  - Chọn trên val bằng lưới bins {4, 8, 16, 32} × split {(0,3; 0,1; 0,6), (0,5; 0,1; 0,4), (0,15; 0,05; 0,8)} (`tune-marginal`), rồi 3 seed.
  - **Chạy thử (val, seed 0, RF 100 cây, phân tán):** ε 5: 0,379 (8 bin) / 0,388 (16 bin); ε 1: 0,314; ε 1000: 0,410; so với CVAE tốt nhất của O1 trên
    val: ε 5 0,272, ε 1 0,229. Mỗi lần fit 2-5 s, ~15-18 nghìn ô (≈ 3 vòng truyền).
  - **Tính mới:** gần với FLAIM (AIM trong FL; Maddock, Cormode, Maple) và các bộ sinh dựa trên biên (PrivBayes, MST/AIM); điểm riêng ở đây là ứng
    dụng cho IDS MQTT và so với CVAE dưới cùng FL/DP/SecAgg.
  - Hạn chế: mã hoá (mean, std, danh mục, ô chết) lấy từ tiền xử lý không riêng tư như mọi phương pháp; lượng tử hoá SecAgg của các bảng đếm có nhiễu
    xử lý như O2.1

**Bằng chứng:** `models/marginal.py`, `tune_marginal.py`, `models/b2.py` (`sample_fn`), `tune_dp_full.val_scores_xy`, `aggregate.py`, `scorecard.py`,
`tests/test_marginal.py` (9 test)

[quay lại dòng trong bảng](#row-o31)

#### O2.3

**Đổi hướng (2026-10-08):**

- bộ sinh chính của khung là **FedDP-Marginal** (`models/marginal.py`, cấu hình MGd/MGl/MGs), CVAE thành đối chứng (bằng chứng O1.9); tìm kiếm
  DP-FedSGD và quét bit SecAgg cho CVAE không chạy.
- **(a) Skellam:** nhiễu nguyên Sk = Poisson(μ/2) − Poisson(μ/2), phương sai μ; mỗi client cộng phương sai μ/K, tổng là đúng Sk(μ) (tổng các Skellam
  độc lập là Skellam), số nguyên đi qua phép cộng mod của SecAgg không làm tròn.
- Kế toán RDP theo Agarwal, Kairouz, Liu (NeurIPS 2021, Corollary 3.6): ε(α) ≤ αΔ₂²/(2μ) + min(((2α−1)Δ₂² + 6Δ₁)/(4μ²), 3Δ₁/(2μ)), α nguyên > 1, Δ₁ =
  m, Δ₂ = √m cho m bảng;
- ghép 3 lần công bố bằng cộng RDP, đổi sang (ε, δ) như bộ kế toán RDP của Opacus. μ của từng lần công bố theo cùng tỉ lệ chia như Gauss, hệ số chung
  tìm nhị phân để ε tổng = mục tiêu (`skellam_mus`).
- Nhánh Gauss (O3.1) giữ nguyên và tái lập **từng bit** (kiểm tra với `synthetic.npz` của MGd-eps5 seed 0).
- Ghi chú công bằng: ở cùng ε, Skellam dùng nhiễu nhỏ hơn Gauss (ε 1: std 63,6 so với 77,0 cho biên 1 chiều) chủ yếu vì đổi RDP → (ε, δ) chặt hơn cách
  đổi zCDP của nhánh Gauss, không phải vì bản thân Skellam.
- **(b) Flower SecAgg+ thật** (`fl/mg_app.py`): mỗi lần công bố là một vòng Flower; client báo `num_examples = max_weight` (hệ số trọng số đúng bằng
  1, server trả về tổng / K), `quantization_range = 2 × clipping_range` (bước lượng tử 1, số nguyên không bị làm tròn), `clipping_range` 2²⁰ (có kiểm
  tra), vector che gửi dạng uint32 (O2.2).
- Tổng an toàn **khớp chính xác** tổng thật ở cả 9 lần chạy × 3 lần công bố (chênh lệch tối đa 0).
- Byte **đo thật**: 0,45-0,60 MB cho cả 3 vòng (0,15-0,20 MB/vòng); 19-22 s, phần lớn là khởi động Ray.
- Biến thể MGs dùng thiết lập (bins, split) đã chọn cho Gauss.
- **(c) ε theo số client trung thực h = 1…5:** ε 1: 2,43 / 1,65 / 1,32 / 1,13 / 1,00; ε 5: 14,2 / 8,8 / 6,8 / 5,7 / 5,0; ε 10: 36,0 / 19,8 / 14,1 /
  11,5 / 10,0.
- Client rớt mạng: SecAgg+ chịu được tới ngưỡng tái tạo 3/5 (Phase 10); khi d client rớt, nhiễu chỉ còn từ K − d client
  nên ε là giá trị ở h = K − d của đường trên (giả sử phần còn lại trung thực), và bảng đếm thiếu dữ liệu của client
  rớt.
- **Kết quả test (3 seed, `scorecard.md`):** MGs ε 1 / 5 / 10: TSTR macro-F1 0,342 ± 0,008 / 0,408 ± 0,003 / 0,429 ± 0,008 (MGd Gauss 0,349 / 0,417 /
  0,427; B3 không DP 0,420), F1 nhị phân 0,825 / 0,901 / 0,906, recall lớp hiếm 0,189 / 0,293 / 0,331; so với mốc M1 cùng ε: +0,115 / +0,151 / +0,185
  macro-F1 (đều 'better' theo luật seed). Mặt Pareto: B3, M2, MGd ×3, MGl-ε10, MGs ×3.
- Kiểm thử: `tests/test_marginal.py` (13 test), toàn bộ `pytest` 439 qua

**Bằng chứng:** `models/marginal.py`, `fl/mg_app.py`, `tune_marginal.py`, `aggregate.py`, `scorecard.py`, `tests/test_marginal.py`

[quay lại dòng trong bảng](#row-o23)

#### O3.2

**(b) Cải tiến** (`models/marginal_bn.py`: mạng Bayes theo lớp, cây là trường hợp bậc 1; mọi tuỳ chọn giữ nguyên số bảng mỗi bản ghi của 3 lần công bố
nên kế toán không đổi).

Hai thay đổi so với yêu cầu, đã được duyệt: 'kiểu AIM' thay bằng **bậc 2 kiểu PrivBayes** (cha chọn bằng MI của bảng cặp đã công
bố, hậu xử lý; AIM thật cần Private-PGM); 'dồn ngân sách cho lớp hiếm' **không hợp lệ** với DP mức bản ghi (bản ghi lớp hiếm sẽ
được bảo vệ kém hơn ε công bố) nên thay bằng **bin thô hơn cho lớp hiếm** (cỡ lớp đọc từ lần công bố 1) và **chia lại ngân
sách**.

Chọn bằng **trung bình 3 seed trên val** (bài học O1.9), Skellam phân tán; chỉ giữ tuỳ chọn hơn cây quá độ lệch seed (`tune-marginal --bn`,
`configs/best_marginal_bn.yaml`).

Val: ε 1 cây 0,358 ± 0,019, tốt nhất bậc 2 + 4 bin 0,369 (không vượt) → giữ cây; ε 5 cây 0,395 ± 0,007, không tuỳ chọn nào hơn → giữ cây; ε 10 cây
0,384 ± 0,001 (thấp bất thường; bản viết lại tương đương 0,397), bậc 2 + 128 bin mịn 0,424 ± 0,005 → chọn.

Cây riêng mỗi lớp, bin riêng mỗi lớp (2 hay 4 bin cho lớp hiếm) và 32 bin mịn đều **kém hơn** cây. **Test (3 seed):** MGb-ε10 (bậc 2 +
fine 128, Skellam, tổng mô phỏng) 0,433 ± 0,010, recall hiếm 0,323 so với MGs-ε10 0,429 ± 0,008, 0,331: **không khác trong độ lệch
seed**.

Kết luận: trong các cải tiến đã thử, không cái nào cải thiện có ý nghĩa; cây Chow-Liu là đủ cho dữ liệu này. Khoảng cách recall lớp hiếm với B3
(0,29-0,33 so với 0,367) vẫn còn.

**(c) TAugR** (O1.7; chỉ thêm dòng sinh cho lớp hiếm, tỉ lệ chọn trên val seed 0): mức lợi so với B0 0,000-0,002 ở B3, M2, MGs ε 1/5/10, MGb ε 10: dữ
liệu sinh **không giúp** khi đã có dữ liệu thật gộp được; giá trị của khung là TSTR (khi dữ liệu thô không gộp được).

**(a) Fidelity và MIA:** C2ST AUC 0,999-1,000 ở mọi bộ sinh (CVAE lẫn MG): bộ phân biệt vẫn tách được dữ liệu sinh với dữ liệu thật (như Phase
7).

MIA có truy cập các bảng đã công bố (`mia_marginal.py`, cùng thiết kế với `mia_model.py`: hai nửa, mô hình tham chiếu, AUC trong từng lớp, 3 seed):
**đối chứng dương phát hiện được** (không nhiễu, 500 dòng, 32 bin: AUC hiệu chỉnh 0,837, lớp hiếm 0,896, TPR 15,6 % ở FPR 1 %; không nhiễu, nửa dữ
liệu: 0,583), nên phép tấn công có khả năng.

Có DP: MGs ε 1 / 5 / 10 = 0,512 / 0,522 / 0,531 (lớp hiếm 0,514 / 0,529 / 0,542; TPR ở FPR 1 % 1,1-1,3 %), MGb ε 10 0,548 (lớp hiếm **0,559**,
vượt ngưỡng 0,55 của cấu hình): rò rỉ tăng theo ε như kỳ vọng, nhỏ ở ε ≤ 5; ở ε 10 lớp hiếm bắt đầu phát hiện được, cần nêu khi khuyến nghị ε
10

**Bằng chứng:** `models/marginal_bn.py`, `mia_marginal.py`, `tune_marginal.py`, `scorecard.py` (cột C2ST, MIA của MG), `tests/test_marginal_bn.py` (7
test), `results/mia_marginal.json`, `results/reports/scorecard.md`

[quay lại dòng trong bảng](#row-o32)

#### O3.3

`marginal.refine` (không tốn thêm ε, chỉ dùng bảng đã công bố):

- (1) **hợp nhất ước lượng nhiễu**:
  - biên theo lớp của mỗi thuộc tính có nhiều ước lượng độc lập (biên mịn cộng theo bin thô, bảng của chính nó, phía cha của các bảng
    con);
  - gộp theo nghịch đảo phương sai từng ô (phương sai = số ô cộng × phương sai nhiễu của lần công bố), cắt ở 0;
  - rồi **IPF** mỗi bảng (cha, con) theo lớp về hai biên đã gộp, khởi đầu từ max(bảng, 0) + α;
  - gốc cây lấy biên đã gộp;
- (2) làm trơn α ∈ {0,1; 1; 10};
- (3) gốc cây theo tổng MI có nhiễu (định hướng lại cùng cây vô hướng).
  - Ma trận MI của lần công bố cặp nay được lưu trong mô hình (`info['mi']`), không đổi kết quả cũ.
  - Kiểm thử: hợp nhất giảm sai số bình phương của biên so với biên mịn đơn lẻ (5 seed).
  - Chọn bằng trung bình 3 seed trên val (`tune-marginal --refine`, `configs/best_marginal_refine.yaml`): ε 1: hợp nhất, α 1, gốc 0: 0,380 ± 0,012 so
    với 0,358 ± 0,019 → chọn; ε 5: không tổ hợp nào hơn → giữ; ε 10: α 0,1: 0,396 so với 0,384 → chọn (biên nhỏ).
  - **Test (3 seed, qua Flower SecAgg+ thật, cấu hình MGr):** MGr-ε1 **0,389 ± 0,010** (MGs-ε1 0,342 ± 0,008), F1 nhị phân 0,875 (0,825),
    recall lớp hiếm **0,253** (0,189): cải thiện có ý nghĩa ở ε 1; MGr-ε10 0,433 ± 0,008 (MGs-ε10 0,429 ± 0,008): không khác. Gốc theo MI không
    giúp.
  - Hậu xử lý nên ε và đảm bảo DP không đổi; MIA chưa chạy riêng cho MGr

**Bằng chứng:** `models/marginal.py`, `fl/mg_app.py`, `tune_marginal.py`, `aggregate.py`, `scorecard.py`, `tests/test_marginal.py` (2 test mới)

[quay lại dòng trong bảng](#row-o33)

#### O4.1

`recommend.py`: đầu vào là yêu cầu triển khai: server có tin được không (không tin: chỉ giữ cấu hình có SecAgg hoặc DP cục bộ), client có thể thông
đồng không (có: DP phân tán tính ε với một client trung thực), ε tối đa, MB/vòng, MB tổng, số vòng, ưu tiên (macro-F1 TSTR, F1 nhị phân, recall lớp
hiếm), recall lớp hiếm tối thiểu.

Lọc các dòng hợp lệ của `results/scorecard.json`, dựng mặt Pareto **trên các trục triển khai** (3 chỉ số utility với luật seed, ε dưới giả định tin
cậy, SecAgg, MB/vòng, MB tổng; không dùng thời gian FL và TAug), chọn dòng tốt nhất theo ưu tiên, liệt kê dòng ngang nhau trong độ lệch seed và lệnh
để chạy lại.

6 kịch bản IoT/MQTT mẫu (`SCENARIOS`: lab, cloud-aggregator, consortium, strict-privacy, low-bandwidth, rare-attacks) → `results/recommend.json`,
`results/reports/recommend.md`; trang tĩnh `results/reports/recommend.html` (tiếng Việt, cùng luật viết lại bằng JS, không cần server, đã kiểm tra
trong trình duyệt). Mục 9.10 của báo cáo cuối sẽ dùng cùng logic ở O5

**Bằng chứng:** `recommend.py`, lệnh `recommend`, `tests/test_recommend.py` (5 test)

[quay lại dòng trong bảng](#row-o41)

#### O4.2

**(a) Liên bang (ε 5, `ppfeddata robustness`, `results/reports/robustness.md`):**

- FedDP-Marginal chỉ công bố tổng qua client, nên với nhiễu phân tán bảng đã công bố không phụ thuộc cách chia; nhiễu của mỗi client gieo theo
  (seed, lần công bố, mã client) nên α 0,1 và α 10 cho **kết quả giống hệt** (TSTR 0,412, F1 nhị phân 0,903, recall hiếm 0,287; 1 seed, đúng như kế
  hoạch).
- Số client: K 10 → 0,396, K 20 → 0,431 (1 seed; MGs-ε5 K 5 3 seed 0,408 ± 0,003).
- Thứ phụ thuộc K là **giả định tin cậy và băng thông**: ε khi chỉ một client trung thực 14,2 (K 5) → 25,4 (K 10) → 49,9 (K 20); tổng byte cả liên
  bang 0,44 → 0,88 → 1,80 MB (byte mỗi client không đổi).
- DP cục bộ MGl (3 seed): K 5 / 10 / 20 = 0,374 / 0,381 / 0,355 ± 0,01-0,02 (giảm ở K 20 vì tổng mang K lần phương sai).
- **(b) 11 lớp** (DoS và DDoS tách riêng, lớp hiếm = hạn ngạch train ≤ 5.000 dòng; `rare_labels` nay đọc `quota_11class`): B0 (dữ liệu thật) RF 0,326,
  MLP 0,222; MGs ε 1/5/10 = 0,215 / 0,273 / 0,296; MGr ε 1 / 10 = 0,229 / 0,312 (3 seed). F1 nhị phân MGr-ε10 0,936 > B0 0,828. Chế độ 6 lớp vẫn là
  chính (C5: DoS/DDoS gần ngẫu nhiên).
- **(c) `recommend`:** thêm `--honest-clients h` (ε theo đường đo được ε(h); khi không có đường thì dùng ε một client trung thực, bảo thủ) và
  `--max-mia` (AUC hiệu chỉnh phải dưới ngưỡng; cấu hình chưa bị tấn công thì bị loại); kịch bản mới `honest-majority` (5 operator, tối đa 2 thông
  đồng, ε ≤ 10, MIA < 0,55) chọn MGs-ε5 (ε đúng với 3 client trung thực 6,83).
- Đường ε(h) đưa vào sổ chạy và bảng điểm (`dp_eps_honest_h`).
- Trang HTML có ô số client trung thực và MIA tối đa. MIA cho MGr (hậu xử lý): ε 1 0,514, ε 10 0,531 (như MGs).
- **(d) Mục 9.10b** của báo cáo cuối sinh từ `recommend.json` và `robustness.json` (bảng kịch bản → cấu hình, các đặc thù IoT/MQTT đo được); viết lại
  phần còn lại của báo cáo là O5

**Bằng chứng:** `robustness.py`, `tune_marginal.py` (`tag`), `tune_dp_full.rare_labels`, `recommend.py`, `scorecard.py`, `aggregate.py`,
`mia_marginal.py`, `interpret_report.py` (`_guide_o4`), `tests/test_recommend.py`, `tests/test_marginal.py`

[quay lại dòng trong bảng](#row-o42)

#### O5.1

**Spec v1.5:**

- đổi tiền đề (FedDP-Marginal là bộ sinh chính, CVAE đối chứng), luật O2-O5 (DP phân tán Skellam qua SecAgg+ thật, ε theo số client
  trung thực, chọn trên val bằng 3 seed, hậu xử lý không tốn ε, không giảm nhiễu riêng cho lớp hiếm, độ bền, `recommend`), lịch sử thay
  đổi.
- **Báo cáo cuối:** `aggregate.entries` thêm `MG-eps1/5/10` (cấu hình chính của khung: MGr-ε1, MGs-ε5, MGs-ε10; màu DP + SecAgg) và `MGl-eps*` (DP cục
  bộ) vào bảng, hình, R4, R6; R6 chọn **MG-eps5** (cũng theo TSTR); dung sai số thực cho điều kiện ε ≤ 5 (MGl-ε5 = 5,000000000000005); cột thời gian
  của MG ghi '3 vòng, … s tổng'.
- Mục **9.9b** (vì sao đổi sang FedDP-Marginal; bảng CVAE tốt nhất so với cấu hình chính của khung theo ε; tính mới so với FLAIM / DistAIM (KDD 2024),
  CaPS (ICML 2024), HeteroFedSyn (preprint 2026); những gì chưa thử) và gạch đầu dòng ở 9.0, sinh từ `scorecard.json`.
- **Hạn chế mới** (`limitations.py`): DP phân tán giả định client trung thực, chỉ phụ thuộc cặp, dữ liệu sinh vẫn phân biệt được
  (C2ST ≈ 1), lớp hiếm và tăng cường, lựa chọn kế toán (đổi RDP so với zCDP), các phần bỏ hoặc không chạy; 'What was not compared'
  cập nhật.
- **README** (EN + vi): phần mở đầu viết lại theo spec v1.5; các khối sinh tự động cập nhật.
- **Demo Streamlit:** bộ sinh `MG-eps1/5/10` (trang 4 lấy mẫu từ `mg_model.pkl` của các lần chạy Flower, MGr áp hậu xử lý), trang 3 có bộ lọc theo yêu
  cầu triển khai gọi `recommend`, trang 5 hiện mục 9.9b.
- **D10:** `accept` cho PASS khi `clean_install.md` ghi nhận Phase 1-5 từ dữ liệu thô chạy lại trên bản sao sạch và cho dữ liệu đã xử lý giống hệt bản
  chính; nếu không vẫn PARTIAL (kết quả ở O5.2)

**Bằng chứng:** `PP-FedData_Implementation_Spec.md`, `aggregate.py`, `interpret.py`, `interpret_report.py`, `limitations.py`, `README.md`,
`README.vi.md`, `demo_lib.py`, `demo/app.py`, `acceptance.py`, `tests/test_demo.py`, `tests/test_accept.py`

[quay lại dòng trong bảng](#row-o51)

#### O5.2

Bản sao `git ls-files -co --exclude-standard` ở 1a0c6c8 (214 file, 3,8 MB, không có `data/`, `artifacts/`, `configs/local.yaml`), venv mới, cài theo
`requirements-lock.txt` (523 s), dữ liệu thô qua `PPFEDDATA_RAW_ROOT`; `inventory` 126 s, `harmonize` 2.547 s (quét đủ, không cache), `sample` 414 s,
`preprocess` 14 s, `check` 175 s, mọi lệnh exit 0.

**Dữ liệu đã xử lý giống hệt bản chính** (train 88.500 × 60, val 12.000 × 60, test 30.000 × 60 bằng nhau từng mảng;
`feature_schema.json`, `feature_decisions.yaml` bằng nhau); manifest chia tách cùng nội dung, chỉ khác trường lý lịch
(`git_commit`/`git_dirty` vì bản sao không là repo git, `config_hash` vì đường dẫn dữ liệu thô lấy từ biến môi trường, RAM
đỉnh).

Ghi tay vào `results/reports/clean_install.md`; D10 nay PASS. Không chạy lại Phase 6-14 trên bản sao

[quay lại dòng trong bảng](#row-o52)

## Phase 15 - Vòng tiếp theo: DP mức nhóm và ngưỡng client trung thực (P1), phía IDS và tăng cường cục bộ (P2)

Người dùng chọn mục 1, 2, 5, 6 trong danh sách cải thiện (2026-10-08): đơn vị bảo vệ cả stream và capture, t ∈ {3, 2}, bộ sinh cho P2 là cấu hình chính và đối chứng. Gate P1 = mục 1 + 2, Gate P2 = mục 5 + 6.

| # | Spec nói | Thực tế / thay đổi | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| P1.1 | ε của FedDP-Marginal ở mức bản ghi (một gói tin) | <a id="row-p11"></a>**DP mức nhóm (mục 1).** [toàn văn ở dưới](#p11) | ở dưới | ĐÃ GHI |
| P1.2 | DP phân tán: mỗi client thêm 1/K phương sai, ε đích chỉ đúng khi cả K client trung thực (O2) | <a id="row-p12"></a>**Ngưỡng client trung thực t (mục 2).** [toàn văn ở dưới](#p12) | ở dưới | ĐÃ GHI |
| P1.3 | Bảng điểm và `recommend` (O0, O4) chỉ có ε mức bản ghi | <a id="row-p13"></a>`scorecard`: regex MG nhận hậu tố `-strm{m}`, `-cap{m}`, `-t{t}`; mỗi dòng có `unit` (packet / stream / capture, None khi không DP) và `honest_t`. [toàn văn ở dưới](#p13) | ở dưới | ĐÃ GHI |
| P2.1 | TSTR: IDS học trên `tune.syn_per_class` = 5.000 dòng sinh mỗi lớp, lấy arg-max xác suất (Phase 6) | <a id="row-p21"></a>**Tuỳ chọn phía IDS (mục 5)**, bộ sinh giữ nguyên: (a) dùng cả 20.000 dòng sinh đã lưu mỗi lớp; (b) nhân xác suất lớp với vector trọng số chọn trên **val** (tìm theo toạ độ trên {0,25; 0,5; 1; 2; 4}, 2 vòng, cực đại trung bình macro-F1 val của 3 seed), rồi lấy arg-max. [toàn văn ở dưới](#p21) | ở dưới | ĐÃ GHI |
| P2.2 | TAug (Phase 6): dữ liệu thật + dữ liệu sinh từ chính các dòng đó, ở máy chủ | <a id="row-p22"></a>**Tăng cường cục bộ ở từng client (mục 6).** [toàn văn ở dưới](#p22) | ở dưới | ĐÃ GHI |
| P2.3 | Báo cáo cuối và README (người dùng duyệt 2026-10-08) | <a id="row-p23"></a>Báo cáo: mục mới **9.11** (đơn vị bảo vệ, ngưỡng t, tuỳ chọn phía IDS, tăng cường cục bộ; 4 bảng) và một gạch đầu dòng 'Follow-up round (9.11)' ở 9.0, sinh từ `results/privacy_units.json` và `results/ids_followup.json` (`interpret_report._followup`, `_followup_bullet`); gạch đầu dòng 9.0 vào khối kết quả của hai README. [toàn văn ở dưới](#p23) | ở dưới | ĐÃ GHI |
| P2.4 | Ngưỡng t (P1.2): có lấy t = 3 làm mặc định của khung? | <a id="row-p24"></a>**Người dùng chọn phương án B (2026-10-08):** mặc định giữ t = K (việc t = 3 không tốn utility mới đo ở K = 5; t cố định sẽ đắt hơn khi K lớn); t là tuỳ chọn mà `recommend` chọn theo yêu cầu. [toàn văn ở dưới](#p24) | ở dưới | ĐÃ GHI |
| P2.5 | Báo cáo sinh tự động hiển thị đúng (Phase 11, 13) | <a id="row-p25"></a>Kiểm tra cú pháp và hiển thị (người dùng yêu cầu 2026-10-08) trên 19 báo cáo `.md`, `recommend.html`, hai README, spec và nhật ký này … [toàn văn ở dưới](#p25) | ở dưới | ĐÃ GHI |
| P2.6 | Phase 13: README đủ để người khác chạy lại (D10) | <a id="row-p26"></a>**Tài liệu định hướng cho người mới (người dùng duyệt 2026-10-09).** [toàn văn ở dưới](#p26) | ở dưới | ĐÃ GHI |
| P2.7 | Spec và nhật ký nằm ở thư mục gốc (spec mục 2) | Người dùng duyệt (2026-10-09): `PP-FedData_Implementation_Spec.md` và `SPEC_DEVIATIONS.md` chuyển vào `docs/` bằng `git mv` (giữ lịch sử). Không mã hay test nào đọc hai tệp theo đường dẫn; các chỗ nhắc theo tên ("SPEC_DEVIATIONS 3.5") vẫn đúng. Đã sửa: liên kết và cây thư mục của hai README, liên kết trong `docs/ARCHITECTURE*`, dòng cấu trúc repo trong spec mục 2 | `docs/`, `README.md`, `README.vi.md`, `tests/test_docs.py` | ĐÃ GHI |

#### P1.1

**DP mức nhóm (mục 1).** Đơn vị bảo vệ: `stream` = (nhóm capture, TCP stream), 76.463 đơn vị trong train; `capture` = nhóm capture, 147 đơn vị,
62-1.277 dòng. Hai điều kiện để cận đúng:

- (a) mỗi đơn vị do MỘT client giữ: phân hoạch mới `group_dp.unit_partition` (Dirichlet(α) theo lớp đa số của đơn vị, rồi gán cả
  đơn vị cho client, rút lại tới khi mỗi client ≥ 200 dòng), thay cho phân hoạch theo dòng vốn cắt stream / capture qua nhiều
  client;
- (b) mỗi client giữ tối đa m dòng mỗi đơn vị (`cap`, ngẫu nhiên có seed).
  - Độ nhạy của một lần công bố T bảng: Δ1 = m·T, Δ2 = m·√T (`sigma_for`, `skellam_rdp`, `skellam_mus`, `noise_scales`, `eps_at` có tham số `rows` =
    m; Gaussian: σ nhân m; Skellam: μ nhân khoảng m²).
  - Đường Gaussian với `rows` = 1 cho kết quả giống hệt trước (đã kiểm).
  - **Chọn m trên val** cho từng đơn vị và ε trong {1, 2, 4} (stream) và {25, 50, 100} (capture), trung bình 3 seed, Skellam mô phỏng trong tiến
    trình; cấu hình bins / split giữ như `best_marginal.yaml`, hậu xử lý (MGr) chỉ ở ε 1 như cấu hình chính.
  - Chọn: stream m = 1 ở ε 1 và ε 10, m = 2 ở ε 5 (0,362 so với 0,360 của m = 1, trong độ lệch seed; luật lấy trung bình lớn nhất); capture m = 25 ở
    cả ba ε.
  - **Chạy cuối** qua Flower SecAgg+ thật, 3 seed (`privacy_units.final`, `mg_app.run(rows=m, unit=..., parts_path=...)`), tên
    `MG{r,s}-strm{m}-eps{ε}`, `MG{r,s}-cap{m}-eps{ε}`.
  - Kết quả TSTR test: stream mất 0,02-0,04 macro-F1 so với mức gói tin (ε 1: 0,353 so với 0,389; ε 5: 0,371 so với 0,408; ε 10: 0,409 so với 0,429);
    capture sụp (0,15-0,20) vì chỉ giữ được 3.675 dòng hoặc phải thêm nhiễu rất lớn

**Bằng chứng:** `src/ppfeddata/group_dp.py`, `privacy_units.py`, `models/marginal.py`, `fl/mg_app.py`, `configs/best_group_dp.yaml`,
`results/reports/privacy_units.md`, `tests/test_group_dp.py`

[quay lại dòng trong bảng](#row-p11)

#### P1.2

**Ngưỡng client trung thực t (mục 2).**

- Mỗi client thêm 1/t phương sai đã hiệu chỉnh (`fit(..., honest_t=t)`, `noise_share` = 1/t trong `mg_app`), nên ε đích đúng khi còn ít nhất t client
  trung thực; khi cả 5 trung thực ε thực tế nhỏ hơn (`privacy_info` trả thêm `eps_all_honest`, `eps_one_honest`; `eps_honest_curve` theo số client
  trung thực). t ∈ {3, 2}, các ε 1, 5, 10, 3 seed, Flower SecAgg+ thật, tên `MG{r,s}-t{t}-eps{ε}`.
- Kết quả: t = 3 không mất utility (ε 5: 0,408 so với 0,408; ε 10: 0,428 so với 0,429; ε 1: 0,392 so với 0,389), ε khi cả 5 trung thực giảm còn 0,76 /
  3,72 / 7,10; t = 2 mất 0,01-0,05 (ε 1: 0,341).
- Tham số mặc định (t = K) giữ nguyên đặc tả lần chạy, nên các lần chạy cũ vẫn khớp khi resume

**Bằng chứng:** `models/marginal.py`, `fl/mg_app.py`, `privacy_units.py`, `tests/test_group_dp.py`

[quay lại dòng trong bảng](#row-p12)

#### P1.3

`scorecard`: regex MG nhận hậu tố `-strm{m}`, `-cap{m}`, `-t{t}`; mỗi dòng có `unit` (packet / stream / capture, None khi không DP) và
`honest_t`.

`recommend`: `Requirement.unit` (loại cấu hình có đơn vị thấp hơn yêu cầu), hai kịch bản mới `session-privacy` (stream, ε ≤ 5) và `capture-privacy`
(capture, ε ≤ 10); lệnh tái tạo của các cấu hình `-strm`, `-cap`, `-t` là `privacy-units --stage final`.

`limitations`: hai mục 'Packet-level data, record-level epsilon' và 'Distributed DP assumes honest clients' thêm câu sinh từ
`results/privacy_units.json` (giá của mức stream và capture, của t = 3 và t = 2).

`aggregate`: thêm `dp_eps_all_honest`, `dp_unit_rows`, `dp_honest_t`, `rows_kept`, `dp_eps_honest_1..20` vào `summary.csv`.

Ghi chú: tệp phân hoạch mức bản ghi của K = 20 (O4) dùng tên có hậu tố `_k20`, và `make_partition` kiểm `num_clients` và số dòng trước khi dùng tệp đã
lưu, rút lại nếu không khớp (tất định theo seed), nên không ảnh hưởng kết quả

**Bằng chứng:** `scorecard.py`, `recommend.py`, `aggregate.py`, `limitations.py`, `cli.py` (`privacy-units`), `results/reports/recommend.md`,
`tests/test_group_dp.py`

[quay lại dòng trong bảng](#row-p13)

#### P2.1

**Tuỳ chọn phía IDS (mục 5)**, bộ sinh giữ nguyên:

- (a) dùng cả 20.000 dòng sinh đã lưu mỗi lớp;
- (b) nhân xác suất lớp với vector trọng số chọn trên **val** (tìm theo toạ độ trên {0,25; 0,5; 1; 2; 4}, 2 vòng, cực đại trung bình macro-F1 val của
  3 seed), rồi lấy arg-max.
  - Val và test cân bằng lớp như dữ liệu sinh, nên đây không phải sửa lệch tỉ lệ lớp: IDS học trên dữ liệu sinh gán quá nhiều dòng thật
    vào NORMAL / BCF, trọng số chọn ra hạ NORMAL (0,25-0,5) ở 12/14 cặp (trọng số với 5.000 dòng mỗi lớp) và hạ BCF ở MG-ε1, MG-ε5,
    MGl-ε5.
  - 7 bộ sinh (B3, M2, M1o-ε5, MG-ε1/5/10, MGl-ε5) × RF, MLP × 3 seed, test thật.
  - Kết quả: trọng số tăng macro-F1 ở 13/14 cặp (cặp còn lại: trọng số chọn ra toàn 1); với MG tăng 0,02-0,065 (MG-ε5: RF 0,414 → 0,432, MLP 0,404 →
    0,444; MG-ε1 MLP 0,363 → 0,428; MG-ε10 MLP cả 20.000 dòng + trọng số 0,470), với B3 / M2 tăng 0,01-0,02 (M2 trong độ lệch seed), M1o-ε5 vẫn
    0,25-0,28. Thêm dòng một mình: thay đổi nhỏ, không đều (-0,013 đến +0,037).
  - Recall lớp hiếm của MG tăng (MG-ε5 RF 0,304 → 0,380), của B3 / M2 giảm nhẹ (trọng số tối ưu macro-F1).
  - Ghi chú: là cải tiến của IDS, không của bộ sinh, nên `runs.csv`, bảng điểm và `recommend` không đổi; trọng số dùng val không riêng tư như mọi lựa
    chọn khác của nghiên cứu và phải chọn lại khi tỉ lệ lớp của lưu lượng khác

**Bằng chứng:** `src/ppfeddata/ids_followup.py` (`item5`, `choose_weights`), `cli.py` (`ids-followup`), `results/ids_followup.json`,
`results/reports/ids_followup.md`, `tests/test_ids_followup.py`

[quay lại dòng trong bảng](#row-p21)

#### P2.2

**Tăng cường cục bộ ở từng client (mục 6).**

- Mỗi client (phân hoạch non-IID α = 0,5 của seed) học IDS RF trên dòng thật của mình (`local`), rồi trên dòng thật + dòng sinh của bộ sinh liên kết
  cho mọi lớp nó có dưới 5.000 dòng (bù tới 5.000; quy tắc cố định, không chọn trên val); tham chiếu: IDS chỉ học trên 5.000 dòng sinh mỗi lớp (một mô
  hình mỗi seed, chung cho mọi client).
- 15 mô hình client (5 × 3 seed), test thật. Kết quả macro-F1: local 0,387 ± 0,053; + MG-ε5 0,422 (+0,036 ± 0,043, **15/15 client tốt hơn**), + MG-ε10
  +0,039 (14/15), + MGl-ε5 +0,036 (13/15), + MG-ε1 +0,033 (10/15); bộ sinh không DP: + B3 +0,036 (14/15), + M2 +0,037 (15/15); + M1o-ε5 (CVAE có DP)
  +0,016 (12/15). Recall lớp hiếm tăng ít (0,291 → 0,305 với MG-ε5).
- Chỉ dữ liệu sinh MG-ε5: 0,414, tốt hơn local ở 10/15 client, binary F1 cao hơn (0,901 so với 0,854).
- Đây là cách dùng dữ liệu sinh có thể thêm thông tin (client nhận lớp nó hiếm khi thấy), khác TAug của nghiên cứu chính (gain ≈ 0)

**Bằng chứng:** `src/ppfeddata/ids_followup.py` (`item6`), `results/ids_followup.json`, `results/reports/ids_followup.md`,
`tests/test_ids_followup.py`

[quay lại dòng trong bảng](#row-p22)

#### P2.3

Báo cáo: mục mới **9.11** (đơn vị bảo vệ, ngưỡng t, tuỳ chọn phía IDS, tăng cường cục bộ; 4 bảng) và một gạch đầu dòng 'Follow-up round (9.11)' ở 9.0,
sinh từ `results/privacy_units.json` và `results/ids_followup.json` (`interpret_report._followup`, `_followup_bullet`); gạch đầu dòng 9.0 vào khối kết
quả của hai README.

Cột 'best option' của mục 5 đọc trên test, chỉ để tham khảo, không dùng để chọn. README (EN + vi): phần mở đầu thêm một câu về vòng tiếp theo, phần
'Kết quả' trỏ tới 9.11

**Bằng chứng:** `interpret_report.py`, `README.md`, `README.vi.md`, `results/reports/final_report.md`, `tests/test_ids_followup.py`

[quay lại dòng trong bảng](#row-p23)

#### P2.4

**Người dùng chọn phương án B (2026-10-08):** mặc định giữ t = K (việc t = 3 không tốn utility mới đo ở K = 5; t cố định sẽ đắt hơn khi K lớn); t là
tuỳ chọn mà `recommend` chọn theo yêu cầu.

- (a) **MIA cho mọi t:**
  - `mia_marginal.threshold_settings` thêm các cấu hình t = 3 và t = 2 (cùng bins / split / hậu xử lý như `privacy_units.final`, mô hình công bố với
    mọi client trung thực mang K/t lần phương sai);
  - chạy lại `mia-marginal`: 6 cấu hình cũ và 2 đối chứng cho số giống hệt lần trước (tất định);
  - AUC hiệu chỉnh t = 3: 0,511 / 0,520 / 0,525, t = 2: 0,506 / 0,511 / 0,532 ở ε 1 / 5 / 10 (so với 0,514 / 0,522 / 0,531 của t = 5).
- (b) **Kịch bản mới `gateway-dropout`** (như cloud-aggregator, nhưng tối đa 2 trong 5 gateway có thể rớt khỏi một vòng hoặc lộ phần nhiễu: ε ≤ 5 khi
  3 client thêm phần của mình) → **MGs-t2-eps5** (TSTR 0,396, ε 3,94 với 3 client); MGs-t3-eps5 (0,408 ± 0,025, ε 5,00) bị trội vì utility hoà trong
  độ lệch seed và ε cao hơn.
- (c) Kịch bản `honest-majority` (ε ≤ 10 với 3 client, MIA < 0,55) nay chọn **MGs-t3-eps10** (0,428, ε 10,0) thay cho MGs-eps5 (ε 6,83 với 3 client),
  vì các cấu hình t đã có MIA.
- (d) Mục 9.11 thêm đoạn về mặc định và lựa chọn của `recommend` (đọc `results/recommend.json`). Spec: thêm khối 'Bổ sung cho v1.5 — vòng tiếp theo
  P1-P2' (luật, không có kết quả) và dòng lịch sử

**Bằng chứng:** `mia_marginal.py`, `recommend.py`, `interpret_report.py`, `PP-FedData_Implementation_Spec.md`, `results/mia_marginal.json`,
`results/recommend.json`, `results/reports/recommend.md`, `tests/test_group_dp.py`

[quay lại dòng trong bảng](#row-p24)

#### P2.5

Kiểm tra cú pháp và hiển thị (người dùng yêu cầu 2026-10-08) trên 19 báo cáo `.md`, `recommend.html`, hai README, spec và nhật ký này: số ô mỗi hàng
bảng, dòng trống trong bảng, code fence, backtick, `**`, thẻ `<...>` ngoài mã, `~` / `$` / `*` đơn, mojibake, ký tự điều khiển, placeholder chưa
định dạng, nan / None trong chữ, liên kết tới tệp không có; `recommend.html` mở trong trình duyệt (không lỗi console, chọn kịch bản cho đúng khuyến
nghị).

**Bốn lỗi thật, đã sửa:**

- (1) cột `\|diff\| > seed std` có dấu `\|` không thoát nên GitHub đếm 8 ô so với 6 ở hàng phân cách và hiện bảng so sánh cặp thành chữ thô trong
  `g3_baseline.md`, `b2_cvae.md`, `b3_fl.md`, `m1_dp.md`, `m1_dp_tuned.md`: `eval.baselines._table` (hàm bảng chung của mọi báo cáo) nay thoát `\|`
  trong tiêu đề và ô;
- năm báo cáo sửa tay đúng dòng tiêu đề đó (sinh lại cần chạy lại huấn luyện);
- (2) một dòng trống giữa bảng Phase 3 của nhật ký này làm các hàng 3.8 trở đi hiện thành chữ thô: đã bỏ;
- (3) nguồn của hạn chế 'Block splits inside one capture' ghi `split_manifest_<mode>.json` ngoài mã, GitHub ẩn `<mode>` như thẻ HTML: nay ghi tên thật
  (`split_manifest_6class.json`); thông báo FAIL của D6b đặt tên tệp trong backtick;
- (4) (người dùng báo ảnh không hiện) ảnh của `b3_fl.md`, `m1_dp.md`, `m1_dp_tuned.md`, `m2_m3_secagg.md` có đường dẫn kiểu Windows `..\figures\x.png`
  (do `Path` trên Windows), GitHub không đọc được: `fl/b3.py`, `fl/m1.py`, `fl/m2.py` nay ghi `.as_posix()`, 5 liên kết trong 4 báo cáo sửa tay; test
  mới kiểm mọi liên kết của `results/reports/*.md` dùng `/` và trỏ tới tệp có thật.
  - Spec: thêm đoạn đầu giải thích quan hệ spec (luật) và SPEC_DEVIATIONS (bằng chứng)

**Bằng chứng:** `eval/baselines.py`, `limitations.py`, `acceptance.py`, `fl/b3.py`, `fl/m1.py`, `fl/m2.py`, các báo cáo trên, `README.md`,
`README.vi.md`, `results/reports/final_report.md`, `PP-FedData_Implementation_Spec.md`, `tests/test_eval.py`, `tests/test_demo.py`

[quay lại dòng trong bảng](#row-p25)

#### P2.6

**Tài liệu định hướng cho người mới (người dùng duyệt 2026-10-09).** README (EN + vi):

- phần mở đầu viết lại thành 'At a glance' (bài toán, cách làm, đối chứng, kết quả chính, mô hình đe dọa, sản phẩm, tính mới),
- 'How it works' (sơ đồ Mermaid 3 giai đoạn và 5 bước),
- 'Glossary' (B0-B3, M1-M3, MG*, hậu tố -eps / -strm / -cap / -t, TSTR / TAug, chỉ số, K / α / h / t, Phase / O / P / G),
- 'Where to read what'; mục 'Repository layout' viết lại theo mã hiện tại (thiếu nhiều mô-đun trước đó); mục Demo nêu cả FedDP-Marginal. Tệp mới:
  `docs/ARCHITECTURE.md`,
- `docs/ARCHITECTURE.vi.md` (hệ thống và mô hình đe dọa, hai hướng sinh, một lần chạy FedDP-Marginal, đường ống từng bước với mã / đầu vào / đầu ra,
  dữ liệu, đánh giá, từ lần chạy đến kết luận, cấu hình, bản đồ mã, quy tắc thiết kế, cách mở rộng; 4 sơ đồ Mermaid, đã kiểm cả 10 sơ đồ vẽ được bằng
  Mermaid 10.9.1); README tiếng Anh cho `src/ppfeddata/`,
- `configs/`,
- `results/`,
- `tests/`,
- `demo/` (vai trò, từng tệp, lệnh tạo ra nó). Test mới `tests/test_docs.py`: liên kết và đường dẫn trong các tài liệu này tồn tại,
- README của gói liệt kê mọi mô-đun,
- README của `results/` / `configs/` / `tests/` liệt kê mọi tệp được commit,
- lệnh nêu làm nguồn là lệnh CLI có thật. GitHub: mô tả repo và 9 topics

**Bằng chứng:** `README.md`, `README.vi.md`, `docs/`, `src/ppfeddata/README.md`, `configs/README.md`, `results/README.md`, `tests/README.md`,
`demo/README.md`, `tests/test_docs.py`

[quay lại dòng trong bảng](#row-p26)

## Phase 16 - Vòng Q1: FedDP-Marginal không DP, thường và qua SecAgg+

Người dùng duyệt (2026-10-12) chạy hai ô còn trống của ma trận bảo vệ FedDP-Marginal (không DP + SecAgg+, không DP + không SecAgg), như B3 và M2 với CVAE; FL + MG + DP đã có (MGl), WGAN-GP không chạy. Gate Q1 = mã, chạy, đo; Gate Q2 = tích hợp.

| # | Spec nói | Thực tế / thay đổi | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| Q1.1 | FedDP-Marginal chỉ có cấu hình DP (v1.5) | <a id="row-q11"></a>**Chế độ không DP và vòng Flower thường.** [toàn văn ở dưới](#q11) | ở dưới | ĐÃ GHI |
| Q1.2 | Chọn trên val bằng 3 seed (v1.5) | <a id="row-q12"></a>Bin thô không DP, lưới {4, 8, 16, 32, 64} (64 = không gộp bin), macro-F1 val trung bình 3 seed: 0,406 / 0,394 / **0,408** / 0,398 / 0,402 (std 0,003-0,021) → **16**; mọi mức nằm trong std seed của nhau. [toàn văn ở dưới](#q12) | `configs/best_marginal_nodp.yaml`, `results/reports/mg_nodp.md` | ĐÃ GHI |
| Q1.3 | R4 (giá và lợi của DP) chỉ đo được cho CVAE, so với B3 | <a id="row-q13"></a>**Giá DP của FedDP-Marginal so với chính nó** (luật R1: bootstrap ghép cặp + std seed, RF / MLP): ε 1 −0,055 / −0,063, ε 5 −0,036 / −0,043, ε 10 −0,031 / −0,016 → kém hơn ở 5/6 phép so (ε 10 MLP: không tác dụng); recall lớp hiếm −0,004 đến −0,115. [toàn văn ở dưới](#q13) | `results/mg_nodp.json`, `results/mia_marginal.json` | ĐÃ GHI |
| Q1.4 | Báo cáo, bảng điểm, `recommend` (Phase 12, O0, O4) | <a id="row-q14"></a>**Không đưa vào ma trận R1-R6:** hai lượt công bố cùng dữ liệu nên sẽ bị đếm hai lần, và R1-R6 giữ ma trận của spec (các số như "RF 1/13 bộ sinh" không đổi). [toàn văn ở dưới](#q14) | ở dưới | ĐÃ GHI |

#### Q1.1

**Chế độ không DP và vòng Flower thường.**

- `eps=None`: bảng đếm chính xác, ε không định nghĩa (`noise_scales` trả 0, `privacy_info` trả ε None, `eps_honest_curve` rỗng, `refine` từ chối vì
  không có nhiễu để hợp nhất).
- `mg_app.run(..., secure=False)`: cùng ba vòng nhưng không SecAgg+ (`default_fit_workflow` của Flower, `client_app_plain` không có
  `secaggplus_mod`; client gửi vector số nguyên dạng int32, server tự cộng); byte đo bằng cùng `TapGrid`, nay đặt tên vòng thường theo loại
  message.
- `mia_marginal.run_all(merge=True, controls=False)`: thêm cấu hình vào `results/mia_marginal.json` mà giữ nguyên các cấu hình và đối chứng cũ (đã
  kiểm tra: giống hệt). Lệnh mới `mg-nodp` (`--stage search / final / mia / report`)

**Bằng chứng:** `models/marginal.py`, `fl/mg_app.py`, `fl/secagg.py`, `mia_marginal.py`, `mg_nodp.py`, `tests/test_mg_nodp.py` (7 test)

[quay lại dòng trong bảng](#row-q11)

#### Q1.2

Bin thô không DP, lưới {4, 8, 16, 32, 64} (64 = không gộp bin), macro-F1 val trung bình 3 seed: 0,406 / 0,394 / **0,408** / 0,398 / 0,402 (std
0,003-0,021) → **16**; mọi mức nằm trong std seed của nhau. Chia ngân sách không dùng.

Chạy cuối 3 seed qua Flower thật: `MGs-nodp` và `MGp-nodp` TSTR macro-F1 **0,444 ± 0,017** (F1 nhị phân 0,908, recall lớp hiếm 0,335); max \|tổng −
tổng chính xác\| = 0 ở mọi vòng; **bảng và dữ liệu sinh giống hệt từng bit ở 3/3 seed**; byte 0,174 so với 0,129 MB/vòng (**1,34×**), thời gian 23,1
so với 21,1 s cho ba vòng (**1,10×**)

[quay lại dòng trong bảng](#row-q12)

#### Q1.3

**Giá DP của FedDP-Marginal so với chính nó** (luật R1: bootstrap ghép cặp + std seed, RF / MLP): ε 1 −0,055 / −0,063, ε 5 −0,036 / −0,043, ε 10
−0,031 / −0,016 → kém hơn ở 5/6 phép so (ε 10 MLP: không tác dụng); recall lớp hiếm −0,004 đến −0,115.

**MIA lên bảng công bố:** không DP 0,560 (lớp hiếm 0,582, TPR 1,6 % ở FPR 1 %), vượt ngưỡng 0,55; DP 0,514 / 0,522 / 0,531 (ε 1 / 5 / 10); đối chứng
không nhiễu trên nửa dữ liệu 0,583. Khác CVAE (MIA ở mức ngẫu nhiên kể cả ε = ∞), ở đây phép tấn công tách được bản không DP với các bản có DP. **So
với B3** (CVAE không DP, TSTR): RF +0,048, MLP +0,024 (hơn)

[quay lại dòng trong bảng](#row-q13)

#### Q1.4

**Không đưa vào ma trận R1-R6:**

- hai lượt công bố cùng dữ liệu nên sẽ bị đếm hai lần, và R1-R6 giữ ma trận của spec (các số như "RF 1/13 bộ sinh" không đổi).
- Theo luật R6, `MGs-nodp` qua các bộ lọc (MIA trên dữ liệu sinh 0,498, không ε, 3 vòng) nhưng TAug-RF 0,4447 kém MG-eps5 0,4482 (luật R1) → R6 không
  đổi.
- `aggregate.parse_config` nhận họ `q1 marginal no DP`; `scorecard` nhận `MG{s,p}-nodp` (54 dòng; `MGp-nodp` trên mặt Pareto);
- `recommend`: `lab` → `MGp-nodp` (0,444; hoà MGr-eps10, MGs-eps10), kịch bản mới `hidden-tables` (không tin máy chủ, không cần ε) → **MGr-eps10**
  (0,433, ε 10): `MGs-nodp` bị trội vì theo luật hoà std seed của bảng điểm (thô hơn luật R1) nó không hơn, mà MGr-eps10 có thêm ε và gửi ít byte hơn
  (0,158 so với 0,174 MB/vòng).
- Báo cáo: mục 9.12, một gạch ở 9.0, dòng ε = ∞ ở bảng 9.9b; README (bảng thuật ngữ, bảng lệnh, "Kết quả chính"), `docs/ARCHITECTURE*`, README các thư
  mục.
- Demo không đổi (trang lấy mẫu giả định mọi cấu hình MG có ε)

**Bằng chứng:** `interpret_report.py`, `scorecard.py`, `recommend.py`, `aggregate.py`

[quay lại dòng trong bảng](#row-q14)

## Phase 17 - Nguồn gốc dữ liệu thô: CSV Normal trích từ PCAP

Người dùng yêu cầu (2026-10-13) chứng minh CSV Normal mà nhóm trích từ PCAP là chuẩn, vì bản phát hành trên Kaggle chỉ có CSV cho các capture tấn
công.

Người dùng duyệt: ghi phép kiểm chứng và lập luận vào repo; **trích lại Normal theo thiết lập của tác giả rồi chạy lại toàn bộ (phương án A) để
sau**.

Lệnh mới `check-extraction` (`data/extraction_check.py`), script trích giữ nguyên trong `tools/extract_normal_pcap.py` (SHA-256 `4a436c1b…`); mọi số
dưới đây ở `results/data_provenance.json` và `results/reports/data_provenance.md` (chỉ số đếm, tỉ lệ, điểm, hash).

| # | Spec nói | Thực tế / thay đổi | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| 17.1 | Phase 1: Normal đọc từ `normal_csv_dir` (spec coi như đã có CSV) | <a id="row-171"></a>**Nguồn và tính đầy đủ.** [toàn văn ở dưới](#171) | mục 0, 2, 3 của `data_provenance.md` | ĐÃ GHI |
| 17.2 | (spec không có) | <a id="row-172"></a>**Quy trình so với CSV của tác giả.** [toàn văn ở dưới](#172) | mục 1 | ĐÃ GHI |
| 17.3 | (spec không có) | <a id="row-173"></a>**Tái tạo thiết lập xuất của tác giả.** [toàn văn ở dưới](#173) | mục 4 | ĐÃ GHI |
| 17.4 | (spec không có) | <a id="row-174"></a>**Ảnh hưởng lên kết quả.** [toàn văn ở dưới](#174) | mục 5; `limitations.py`; `tests/test_extraction_check.py` | ĐÃ GHI (trích lại: làm ở Phase 18) |

#### 17.1

**Nguồn và tính đầy đủ.**

- Bản phát hành `alaaalatram/dosddos-mqtt-iot` (411 tệp, 41,46 GB) có CSV của 48 capture tấn công (thêm `BF1_DoS_AD_11.csv` rỗng) và chỉ có PCAP cho
  49 capture Normal (NormalData1-50, không có 40).
- CSV Normal do nhóm trích bằng `tools/extract_normal_pcap.py` (TShark 4.4.7, một lượt, không bộ lọc hiển thị, 33 cột theo CSV tấn công cộng `Label`,
  `Capture_ID`).
- Kiểm tra: 411/411 tệp trên máy trùng đường dẫn và kích thước bản phát hành (49 CSV tấn công, 313 PCAP tấn công, 49 PCAP Normal); 49/49 capture
  Normal có số dòng = số gói (`capinfos`), tổng 45.580.102, số khung 1..N đúng một lần, nhãn Normal, Capture_ID đúng tệp; trích lại NormalData1, 31,
  50 cho 20, 5, 3 phần giống từng byte (SHA-256).
- Tổng 45.580.102 + 14.044.724 dòng tấn công = 59.624.826, đúng `expected_counts` của Phase 1

[quay lại dòng trong bảng](#row-171)

#### 17.2

**Quy trình so với CSV của tác giả.**

- Chính hàm `extract_pcap` của script chạy trên 48 PCAP tấn công, so từng dòng theo số khung, sau các bộ phân tích của `preprocess.py` (14.044.724
  dòng chung): 23/25 cột mô hình dùng khớp ≥ 99,98 %; hai cột lệch: `time_delta_from_previous_displayed_frame` 55,0 %, `irtt` 94,1 %.
- CSV của tác giả chỉ có khoảng 60 % số gói: giữ 13.862.034/13.863.436 gói do client gửi, 182.690/9.160.608 gói do broker `192.168.80.49` gửi (tất cả
  ở SYN_DDoS-AD_1), 0/26.213 gói không IP; trong CSV của tác giả, "time delta" bằng khoảng cách tới gói **được giữ** liền trước ở 100 % số dòng mọi
  capture, tức CSV được xuất qua bộ lọc hiển thị.
- CSV Normal giữ mọi gói: 44,8 % dòng là gói broker gửi, 0,5 % không IP

[quay lại dòng trong bảng](#row-172)

#### 17.3

**Tái tạo thiết lập xuất của tác giả.**

- Cùng script, thêm `-2` (phân tích hai lượt, như giao diện Wireshark) và `-Y <bộ lọc>`: `ip.dst==192.168.80.49` cho đúng tập khung ở 47/47 capture,
  `ip` ở SYN_DDoS-AD_1 (tác giả giữ cả hai chiều ở capture này) → 48/48.
- Khi đó `time_delta` khớp 100 %, `irtt` 99,993 % (một lượt để trống iRTT trên gói SYN; hai lượt điền khi bắt tay hoàn tất về sau); mọi cột mô hình
  dùng ≥ 99,98 %; chỉ 5.860/14.044.724 dòng (0,042 %) còn khác ở ít nhất một cột mô hình dùng, 53,9 % trong đó là gói TCP truyền lại (trên
  Sub_DoS_AD_11: Wireshark của tác giả giải phần tải truyền lại thành MQTT, TShark 4.4.7 ghi TCP).
- Cột không dùng vẫn khác: `frame_length_on_wire_1` 0 % và `clean_session_flag_1` 85,6 % (trường liệt kê hai lần trong lệnh TShark chỉ được điền ở lần
  sau; bản kia của mỗi cặp khớp 100 %), `stream_index` 22 % (cùng cách gom luồng, số đánh lệch từ các SYN dùng lại cổng, quan sát trên Sub_DoS_AD_11),
  `info` 19 % (khác cách viết, ví dụ mũi tên cổng).
- **Kết luận:** mọi khác biệt có ảnh hưởng (tập dòng, `time_delta`, `irtt`) đến từ hai thiết lập xuất của tác giả; phần còn lại do khác phiên bản
  Wireshark (0,04 % dòng) hoặc nằm ở cột không dùng

[quay lại dòng trong bảng](#row-173)

#### 17.4

**Ảnh hưởng lên kết quả.**

- Dữ liệu đã lấy mẫu: gói broker gửi chiếm 44,2 % dòng NORMAL train (44,7 % test), 18,1 % SYN (từ SYN_DDoS-AD_1), 0 % các lớp
  khác.
- Gói SYN có iRTT trống: NORMAL 100 %, các lớp tấn công 53,5-84,8 %.
- `time_delta` của dòng Normal do client gửi: trung vị theo cách của tác giả chỉ dài hơn 1,01-1,04 lần (3 capture).
- Chấm lại dự đoán đã lưu của 795 run (281 cấu hình, 6 lớp) trên 26.929/30.000 dòng test do client gửi: macro-F1 đổi trung bình
  −0,019 (−0,029 đến −0,009); Spearman giữa hai cách chấm 0,993; 678/39.340 cặp cấu hình đổi thứ tự, mọi cặp đó cách nhau dưới
  0,014.
- Gói do broker gửi được nhận là NORMAL gần như tuyệt đối (recall 0,88-1,00 ở các cấu hình chính, so với 0,63-0,96 ở gói do client
  gửi).
- RF học lại khi bỏ dòng broker gửi: điểm trên dòng client gần như không đổi (0,427 / 0,428 / 0,426 so với 0,427 / 0,428 / 0,425).
- **Quyết định của người dùng (2026-10-13):** giữ dữ liệu hiện có; thêm hạn chế "Normal and attack rows exported differently" (sinh từ
  `results/data_provenance.json`, có trong mục 10 của báo cáo và README); thêm mục "Nguồn gốc dữ liệu" vào hai README, `docs/ARCHITECTURE*`, khối bổ
  sung của spec v1.5.
- Trích lại Normal bằng `-2 -Y "ip.dst==192.168.80.49"` rồi chạy lại toàn bộ (ước tính 25-40 giờ máy) để sau

[quay lại dòng trong bảng](#row-174)

## Phase 18 - Vòng R: trích lại Normal theo thiết lập của tác giả và chạy lại toàn bộ nghiên cứu

Người dùng duyệt (2026-10-15) phương án A **bản đầy đủ** (chạy lại cả các tìm kiếm của CVAE), cùng: giữ SYN_DDoS-AD_1 như bản Kaggle (tác giả giữ cả
hai chiều ở capture này), thêm ε 0,5 / 2 / 20 cho FedDP-Marginal, lưới O3.1 với 3 seed, mở rộng A2, A3 cho CVAE và SMOTE liên kết; không chạy AIM
(Private-PGM vẫn không cài). Mỗi giai đoạn R0-R6 dừng ở một cổng.

Kết quả của nghiên cứu thứ nhất được giữ: `data_v1/`, `artifacts_v1/`, `results/runs_v1.csv`, `results/summary_v1.csv` (không commit) và trong lịch sử
git (commit `a4c4601` trở về trước).

| # | Spec nói | Thực tế / thay đổi | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| R.1 | Phase 1: `normal_csv_dir` = CSV Normal đã có | <a id="row-r1"></a>**R0, trích lại.** [toàn văn ở dưới](#r1) | ở dưới | ĐÃ GHI |
| R.2 | Phase 1-5 trên dữ liệu cũ | <a id="row-r2"></a>**R1, chuẩn bị dữ liệu.** [toàn văn ở dưới](#r2) | ở dưới | ĐÃ GHI |
| R.3 | Phase 6-11 (ma trận CVAE, G4) | <a id="row-r3"></a>**R2** (2026-10-15 18:27 → 10-16 00:53, script `artifacts/_round_r/r2.sh`, cùng lệnh và cùng thứ tự như nghiên cứu thứ nhất): `baseline`, `tune` (30 thử nghiệm), `b2`, `benchmark`, `b3`, `m1`, `tune-dp` (24), `verify-dp` với 4 thử nghiệm tốt nhất trên proxy (18, 13, 10, 23; luật 9.12), `m1 --tuned`, `m2`, `m3`, `secagg-check`, `secagg-report`, `run --stage trial`. [toàn văn ở dưới](#r3) | ở dưới | ĐÃ GHI |
| R.4 | Phase 13+ và O0-O1 | <a id="row-r4"></a>**R2b + R3** (10-16 01:07 → 14:03, `artifacts/_round_r/r2b_r3.sh`, người dùng duyệt chạy liền) … [toàn văn ở dưới](#r4) | ở dưới | ĐÃ GHI |
| R.5 | O3 (lưới 1 seed), cấu hình chính MG-eps1/5/10 = MGr-eps1, MGs-eps5, MGs-eps10 (spec v1.5) | <a id="row-r5"></a>**Giai đoạn 4 của vòng R** (10-16 14:06 → 20:49, `artifacts/_round_r/r4.sh`): lưới O3.1 nay chọn bằng **trung bình 3 seed** trên val (`tune_marginal.search(seeds=(0, 1, 2))`), cho ε 0,5 / 1 / 2 / 5 / 10 / 20 (thêm ba mức theo duyệt): chọn 8 bin (0,15/0,05/0,8), 16 (0,3/0,1/0,6), 32 (0,15/0,05/0,8), 16 (0,15/0,05/0,8), 8 (0,5/0,1/0,4), 8 (0,5/0,1/0,4). [toàn văn ở dưới](#r5) | ở dưới | ĐÃ GHI |
| R.6 | Mở rộng A2, A3 (11.9), SMOTE liên kết (13.10) chưa làm | <a id="row-r6"></a>**Chạy lại theo luật mới và giai đoạn 5** (10-16 21:06 → 22:58, `artifacts/_round_r/r4b_r5.sh`). [toàn văn ở dưới](#r6) | ở dưới | ĐÃ GHI |
| R.7 | Hạn chế "What was not compared": chưa thử bộ phân loại huấn luyện bằng FL với DP phân tán | <a id="row-r7"></a>**Sau vòng R (2026-10-17, người dùng duyệt bản gọn, rồi duyệt thêm tinh chỉnh từng ε và đối chứng không nhiễu).** [toàn văn ở dưới](#r7) | ở dưới | ĐÃ GHI |
| R.8 | Một spec và một nhật ký, bằng tiếng Việt; khối `results` của README giống hệt và bằng tiếng Anh ở hai README (13.11) | <a id="row-r8"></a>**Tài liệu sau vòng R (người dùng duyệt 2026-10-21; rà soát đồng bộ 2026-10-25).** [toàn văn ở dưới](#r8) | ở dưới | ĐÃ GHI |
| R.9 | Báo cáo: "Not tested here" của 9.10, đoạn cách đánh giá một chênh lệch, gạch đầu dòng độ nhạy (9.0 và hai README), tiêu đề 8c | <a id="row-r9"></a>**Câu lỗi thời sau vòng R (phát hiện 2026-10-28 khi giải thích phần dữ liệu cho người dùng; người dùng yêu cầu sửa ngay).** [toàn văn ở dưới](#r9) | ở dưới | ĐÃ SỬA |
| R.10 | Hạn chế "Non-private tuning" (mục 10 của báo cáo, hai README) | <a id="row-r10"></a>**Hạn chế ghi thiếu (phát hiện 2026-11-05 khi giải thích bước chọn cấu hình cho người dùng; người dùng yêu cầu sửa ngay).** [toàn văn ở dưới](#r10) | ở dưới | ĐÃ SỬA |
| R.11 | Báo cáo chưa đối chiếu kết quả với công bố nào trên bộ dữ liệu này | <a id="row-r11"></a>**Thêm mục 9.13 (2026-11-09, người dùng yêu cầu và duyệt: mục trong báo cáo, script và số trong repo, chỉ giữ bài đã đọc toàn văn).** [toàn văn ở dưới](#r11) | ở dưới | ĐÃ GHI |
| R.12 | Báo cáo có nói 8 trên 11 lớp con được kiểm tra trên một khối của chính capture huấn luyện, nhưng chưa đo việc đó làm điểm thay đổi bao nhiêu | <a id="row-r12"></a>**Thêm mục 9.14 (2026-11-17, người dùng yêu cầu và duyệt sau khi giảng viên hỏi cách chia dữ liệu ảnh hưởng thế nào đến tính tổng quát).** [toàn văn ở dưới](#r12) | ở dưới | ĐÃ GHI |
| R.13 | Một bản review luận văn từ bên ngoài (2026-11-22) chỉ ra hai chỗ code làm khác với luận văn: route CVAE dùng để so với FedDP-Marginal được chọn theo macro-F1 trên tập **test**, và các lần chạy t = 2 của vòng ngưỡng gateway trung thực dùng ngưỡng khôi phục Shamir **3**, trong khi luận văn viết t = 2 cần 4 | <a id="row-r13"></a>**Đã sửa cả hai trong code (2026-11-23, người dùng yêu cầu sửa mọi điểm của bản review).** [toàn văn ở dưới](#r13) | ở dưới | ĐÃ SỬA |
| R.14 | `requirements-lock.txt`, file mà README bảo người đọc cài để có "đúng các phiên bản đã dùng cho kết quả", là toàn bộ `pip freeze` của máy: 175 gói, trong đó 70 gói không liên quan đến nghiên cứu (ví dụ `yt-dlp`, `weasyprint`, họ `mkdocs`, `pyinstaller`) | <a id="row-r14"></a>**Đã sửa (2026-11-23, phát hiện khi rà repo, người dùng yêu cầu sửa).** [toàn văn ở dưới](#r14) | ở dưới | ĐÃ SỬA |
| R.15 | Sau khi chuyển sang FedDP-Marginal (spec v1.5), bộ sinh của khung là FedDP-Marginal và CVAE là đường cơ sở; bộ sinh báo cáo của Phase 12 và demo của Phase 13 được viết cho CVAE, và code của chúng coi mọi mục DP là M1 | <a id="row-r15"></a>**Đã sửa (2026-11-26, người dùng phát hiện trong demo; người dùng yêu cầu rà soát toàn bộ dự án và duyệt sửa mọi điểm tìm được).** [toàn văn ở dưới](#r15) | ở dưới | ĐÃ SỬA |
| R.16 | Demo trộn hai ngôn ngữ: giao diện riêng của nó (tên trang, tiêu đề, ô chọn, chú thích trợ giúp, bảng mô hình đe dọa, thanh bên) bằng tiếng Việt, còn mọi đoạn trích từ báo cáo (mục 9.0-9.10b, các hạn chế, bảng R6) bằng tiếng Anh; trang tương tác `recommend.html` mà trang 3 của demo trỏ tới cũng bằng tiếng Việt | <a id="row-r16"></a>**Đã sửa (2026-11-26, người dùng yêu cầu demo chỉ dùng tiếng Anh).** [toàn văn ở dưới](#r16) | ở dưới | ĐÃ SỬA |

#### R.1

**R0, trích lại.**

- Lệnh mới `extract-normal` (`data/normal_extract.py`): cùng script `tools/extract_normal_pcap.py`, thêm `-2 -Y "ip.dst==192.168.80.49"`,
  vào `NormalData/CSV_Authors_Settings` (bản trích đầu giữ nguyên ở `CSV_Extracted_Split`); 49/49 capture, **24.955.877 dòng**, khoảng 30
  phút.
- Kiểm tra (`check-extraction --stages normal_authors`, mục 6 của `data_provenance.md`):
  - 49/49 capture đủ dòng, khung tăng dần, mọi khung có trong bản trích đầu, nhãn và Capture_ID đúng;
  - giữ 24.955.877/24.968.083 gói client, 0/20.402.992 gói broker, 0/209.027 gói không IP;
  - "time delta" = khoảng cách tới gói được giữ liền trước ở 100 % dòng;
  - so với cùng khung của bản trích đầu: mọi cột ≥ 99,999 % trừ `time_delta` (35,0 %, đổi định nghĩa) và `irtt` (96,2 %, phân tích hai lượt điền iRTT
    cho gói SYN)

**Bằng chứng:** `data/normal_extract.py`, `results/reports/data_provenance.md` mục 6, `tests/test_extraction_check.py`

[quay lại dòng trong bảng](#row-r1)

#### R.2

**R1, chuẩn bị dữ liệu.**

- `paths.normal_csv_dir` = `NormalData/CSV_Authors_Settings`; `expected_counts`: NORMAL 24.955.877, tổng 39.000.601 (bản đầu 45.580.102 /
  59.624.826).
- `inventory` khớp mọi số đếm; `harmonize`: **không quyết định đặc trưng nào đổi** (chỉ số thống kê); tỉ lệ Normal / tấn công của
  `time_since_first_frame_in_this_tcp_stream` ở p99 từ 9.883 xuống 2,2 (cờ nghi ngờ cũ của G1 không còn), giao thức chỉ Normal có (STP, LOOP, CDP…)
  chỉ còn ICMP 80 gói.
- `sample`: cùng nhóm val/test cho mọi lớp con (NormalData5, NormalData20 cho Normal), cùng hạn ngạch 88.500 / 12.000 / 30.000; D = 59 (bản đầu 60:
  hạng mục `message_type` = 13, PINGRESP, gói broker gửi, không còn trong train).
- `check`: không cờ C1-C4; C5 vẫn chỉ cờ BCF; RF cân bằng lớp trên val 0,500 ± 0,000 (bản đầu 0,498), F1 NORMAL 0,556 (0,620), SYN 0,561 (0,434); bỏ
  ba cột thời gian còn 0,346 (0,389)

**Bằng chứng:** `configs/default.yaml`, `configs/label_map.yaml`, `configs/feature_decisions.yaml`, `results/reports/leakage_report.md`,
`results/reports/g1_feature_review.md`, `results/manifests/split_manifest_*.json`

[quay lại dòng trong bảng](#row-r2)

#### R.3

**R2** (2026-10-15 18:27 → 10-16 00:53, script `artifacts/_round_r/r2.sh`, cùng lệnh và cùng thứ tự như nghiên cứu thứ nhất): `baseline`, `tune` (30
thử nghiệm), `b2`, `benchmark`, `b3`, `m1`, `tune-dp` (24), `verify-dp` với 4 thử nghiệm tốt nhất trên proxy (18, 13, 10, 23; luật 9.12),
`m1 --tuned`, `m2`, `m3`, `secagg-check`, `secagg-report`, `run --stage trial`.

**G4: 53/53 dòng của trial giống hệt từng chỉ số**, trọng số FL cuối giống hệt. TSTR-rf test (mới / cũ): B0-rf 0,448 / 0,447; B2 0,423 / 0,413; B3
0,397 / 0,396; M2 0,392 / 0,398; M1 ε 1/5/10 0,166 / 0,189 / 0,194 (cũ 0,201 / 0,189 / 0,198).

`verify-dp` chọn **#18** (val 0,196; lần đầu #21, 0,242), nên M1d và M3d thấp hơn lần đầu (M1d ε 5 0,186 so với 0,245; M3d 0,183 so với
0,256): lựa chọn 1 seed trên proxy một client dao động giữa hai lần chạy (hạn chế 9.14). Quyết định G4 như lần đầu: giữ ma trận 3 seed của
từng phase

**Bằng chứng:** `results/reports/g4_trial.md`, `configs/best_cvae.yaml`, `configs/best_cvae_dp.yaml`, `results/reports/m1_dp*.md`,
`results/reports/m2_m3_secagg.md`

[quay lại dòng trong bảng](#row-r3)

#### R.4

**R2b + R3** (10-16 01:07 → 14:03, `artifacts/_round_r/r2b_r3.sh`, người dùng duyệt chạy liền):

- A1 (α 0,1 / 10: TSTR-rf 0,347 / 0,426; cũ 0,332 / 0,413);
- `fed-baseline` (FedMLPcw 0,410, CentMLPcw 0,497; cũ 0,429 / 0,512) và `--protected` (FedMLPcwT 0,425, + SecAgg 0,416, DP ε 5 0,276; cũ 0,417 / 0,416
  / 0,285);
- `sensitivity` A4, A5 (4/6 so sánh giữ verdict ở mọi thế giới; đổi: R1 với RF và TSTR B3 − B0 với MLP);
- `mia` (B3, M1 0,497-0,506 như cũ; đối chứng overfit 0,647, cũ 0,664);
- `scorecard --freeze-baseline` (mốc mới; mốc cũ chuyển vào `artifacts_v1/`);
- `tune-dp-full` 30 / 30 / 12 thử nghiệm ở ε 5 / 1 / 10 (ngân sách O1.8): tốt nhất val #28 0,254, #33 0,234, #3 0,283;
- `--final` (M1o, M3o, 3 seed).

**Test:** M1o ε 1/5/10 0,167 / 0,244 / 0,275 so với mốc M1 0,176 / 0,186 / 0,189: lần này O1 cải thiện ở ε 5 và 10 (mốc yếu hơn lần đầu), không ở ε 1;
số tuyệt đối gần lần đầu (0,168 / 0,232 / 0,271).

DP-FedSGD và quét bit SecAgg cho CVAE không chạy, như lần đầu. Thử nghiệm mốc (#0) của mỗi study vẫn là thiết lập M1d-t21 của nghiên cứu thứ nhất
(`tune_dp_full.ANCHOR`, viết cứng): chỉ là điểm xuất phát của tìm kiếm

**Bằng chứng:** `results/reports/scorecard.md`, `results/scorecard_baseline.json`, `configs/best_cvae_dp_full.yaml`, `results/fed_classifier.json`,
`results/sensitivity.json`, `results/mia_model.json`

[quay lại dòng trong bảng](#row-r4)

#### R.5

**Giai đoạn 4 của vòng R** (10-16 14:06 → 20:49, `artifacts/_round_r/r4.sh`): lưới O3.1 nay chọn bằng **trung bình 3 seed** trên val
(`tune_marginal.search(seeds=(0, 1, 2))`), cho ε 0,5 / 1 / 2 / 5 / 10 / 20 (thêm ba mức theo duyệt): chọn 8 bin (0,15/0,05/0,8), 16 (0,3/0,1/0,6), 32
(0,15/0,05/0,8), 16 (0,15/0,05/0,8), 8 (0,5/0,1/0,4), 8 (0,5/0,1/0,4).

`--bn`: chỉ ε 5 giữ tuỳ chọn (128 bin mịn → MGb-eps5); `--refine`: giữ hậu xử lý ở **ε 2 và ε 5** (α 0,1, hợp nhất, gốc theo MI), **không ở ε
1**.

TSTR test: MGs ε 0,5/1/2/5/10/20 = 0,317 / 0,366 / 0,407 / 0,408 / 0,433 / 0,438; MGr ε 2 / 5 = 0,394 / 0,425; MGl 0,224 / 0,267 / 0,328 / 0,397 /
0,406 / 0,424; không DP 0,459 (lần đầu 0,444); MIA lên bảng 0,50-0,54 (ε ≤ 10), 0,550 ở ε 20, 0,573 không DP.

**Lỗi đã sửa:**

- `ids_followup.GENERATORS` và `fed_protected.PAIRS` viết cứng tên của nghiên cứu thứ nhất (`M1o-t27`, `MGr-eps1`, `M1d-t21`, `M3d-t21`):
  `ids-followup` dừng với lỗi, còn `fed-baseline --protected` ở giai đoạn 2b đã bỏ qua không báo các so sánh có DP;
- nay tên đọc từ các file tìm kiếm (`ids_followup.generators`, `fed_protected.pairs`, `tune_marginal.framework_name`) và phần so sánh được tính lại
  (bộ đệm, không huấn luyện lại).

**Quyết định của người dùng (2026-10-16): cấu hình chính chọn theo val ở mọi ε** = MGr nơi tìm kiếm hậu xử lý giữ nó, MGs ở nơi khác (luật cũ dùng MGr
chỉ ở ε 1, chốt sau khi đã xem test): MG-eps1/5/10 = **MGs-eps1 0,366 / MGr-eps5 0,425 / MGs-eps10 0,433**.

Áp vào `privacy_units._setting`, `aggregate`, `demo_lib`, `interpret_report`, `mg_nodp`, `sensitivity`; chạy lại `privacy-units`, `mia-marginal`,
`ids-followup`, báo cáo Q1. Các dòng P1 ở ε 5 theo luật cũ (`MGs-strm1-eps5`, `MGs-t2/t3-eps5`, `MGs-cap25-eps5`) vẫn ở sổ chạy như biến thể hợp
lệ

**Bằng chứng:** `configs/best_marginal*.yaml`, `results/scorecard.json`, `results/recommend.json`, `src/ppfeddata/tune_marginal.py`

[quay lại dòng trong bảng](#row-r5)

#### R.6

**Chạy lại theo luật mới và giai đoạn 5** (10-16 21:06 → 22:58, `artifacts/_round_r/r4b_r5.sh`).

P1 (TSTR test): mức stream ε 1 / 5 / 10 = 0,334 (MGs) / 0,376 (MGr, m 1) / 0,382 (MGs, m 2) so với mức gói tin 0,366 / 0,425 / 0,433; mức capture
0,091 / 0,177 / 0,148; ngưỡng t = 3: 0,373 / 0,420 / 0,449, t = 2: 0,344 / 0,425 / 0,420.

**A3 (CVAE, 11 lớp):** B3 TSTR-rf 0,249 (lớp hiếm 0,244) so với B0-rf 0,336, MGs ε 1/5/10 0,238 / 0,284 / 0,308, MGr-eps5 0,274.

**A2** (thế giới của `sensitivity`, hạn ngạch train lớp hiếm ×6 và ×0,3): B0-rf 0,511 (10 : 1) / 0,405 (200 : 1) so với 0,448 (60 : 1); B3 TSTR-rf
0,427 / 0,372; khung ở ε 5 (MGr-eps5) TSTR-rf 0,432 / 0,388, MLP 0,446 / 0,372.

Mọi thế giới (A2, A4, A5) nay có khung ở ε 5: "khung kém B0 với RF" và "khung hơn B0 với MLP" giữ verdict ở cả 6 thế giới; "khung hơn B3" giữ ở 3/6
(RF) và 4/6 (MLP), các thế giới còn lại "không khác".

**SMOTE liên kết** (`FedMLPsm`: mỗi client SMOTE trên dữ liệu của chính nó tới `generate.target_per_class` × tỉ phần dòng của client, lớp dưới 2 dòng
giữ nguyên, rồi FedAvg như `FedMLP`; `fed-baseline --only FedMLPsm --merge`): macro-F1 0,445 (100 vòng: 0,457), lớp hiếm 0,324, **hơn** CVAE B3
TSTR-MLP (0,413; +0,033) và FedMLPcw (0,410), dưới CentMLPcw (0,497); không có DP hay SecAgg.

Báo cáo, hạn chế "What was not compared" và mục 9.9 nay nói SMOTE liên kết đã thử

**Bằng chứng:** `results/privacy_units.json`, `results/robustness.json`, `results/sensitivity.json`, `results/fed_classifier.json`,
`src/ppfeddata/fed_classifier.py`, `src/ppfeddata/sensitivity.py`, `tests/test_fed_classifier.py`

[quay lại dòng trong bảng](#row-r6)

#### R.7

**Sau vòng R (2026-10-17, người dùng duyệt bản gọn, rồi duyệt thêm tinh chỉnh từng ε và đối chứng không nhiễu).**

- Lệnh `fed-baseline --distributed` (`fed_distributed.py`):
  - MLP có trọng số lớp của `fed_protected.py` (rộng 256-128) huấn luyện bằng **DP-FedSGD**: mỗi vòng một bước gradient, mỗi client lấy mẫu Poisson
    với tỉ lệ chung q = B / N, cắt gradient từng dòng về chuẩn L2 C, cộng lại và thêm phần nhiễu N(0, σ²C²/K) của mình;
  - SecAgg+ chỉ trả về tổng (mô phỏng trong tiến trình, có lượng tử hóa của SecAgg+), tức nhiễu của DP-SGD tập trung;
  - kế toán RDP của Gaussian lấy mẫu con, δ 1e-5, kèm ε khi chỉ một client trung thực.
- **(1) Bản gọn** (01:51 → 02:56, log `artifacts/fed_distributed.log`): tinh chỉnh chỉ ở ε 5, seed 0, lr {0,001; 0,005; 0,02} × C {0,5; 2; 8} × B
  {1024; 4096}, 30 lượt; chọn lr 0,02, C 8, B 1024 (lr và C ở biên lưới; B 4096 thua ở cả 9 cặp); test 0,346 / 0,354 / 0,346 ở ε 1 / 5 / 10, không
  tăng theo ε (đường val dao động 0,29-0,36).
- Chẩn đoán một seed khi đó (script tạm, C 8, không nhiễu): 0,385, nên đã tạm kết luận "khoảng cách do công thức, không do nhiễu"; **kết luận này
  sai**, xem (2).
- **(2) Tinh chỉnh từng ε như FedDP-Marginal** (11:41 → 13:52, log `artifacts/fed_distributed_pereps.log`): lưới mở rộng lên phía biên, lr {0,02;
  0,05} × C {2; 8; 32} × lịch lr {cố định; cosine về 0}, B 1024, 30 lượt, 12 lần thử mỗi ε (2 lần ở ε 5 lấy lại từ bản gọn); cả 3 ε chọn lr 0,02, C
  32, cố định (**C ở biên trên**; cosine không giúp).
- Chạy cuối 3 seed, 2.593 vòng: test **0,350 / 0,369 / 0,389** (lớp hiếm 0,197 / 0,210 / 0,232).
- So sánh cặp với TSTR-MLP cùng ε: khung (MGs-eps1 / MGr-eps5 / MGs-eps10 = 0,337 / 0,425 / 0,433) **+0,013 không khác / −0,057 kém / −0,043
  kém**; MGd −0,015 / −0,032 / −0,042, kém ở cả 3; so với MLP với DP tại từng client (`FedMLPcwT-dp`, chỉ tinh chỉnh ở ε 5): +0,105 / +0,092 /
  +0,099.
- **Đối chứng không nhiễu** (`FedMLPddp-nonoise`, cấu hình của ε 5, vẫn cắt C 32, 3 seed): **0,467 ± 0,008**, so với FedDP-Marginal không DP (MGs-nodp
  TSTR-MLP 0,459): +0,008 [+0,004; +0,012] (hơn, sát ngưỡng độ lệch giữa các seed), và cao hơn FedAvg của chính MLP đó không DP (FedMLPcwT 0,425)
  0,042 (một bước mỗi vòng trên hợp các lô không bị lệch client).
- Vậy **không có DP hai hướng ngang nhau; DP làm MLP mất 0,117 / 0,098 / 0,077, làm khung mất 0,122 / 0,033 / 0,026** ở ε 1 / 5 / 10: ở ε 1 hai bên
  ngang, ở ε 5 và 10 khung chịu DP tốt hơn nhiều.
- Truyền thông: 2.593 vòng, ước tính ~7,7 GB tổng các client (byte/tham số/vòng đo của M2 qua SecAgg+ của Flower × 49.030 tham số) so với 3 vòng
  0,48-0,53 MB đo được của khung.
- ε khi chỉ 1 client trung thực: 3,1 / 58,6 / 142,0 (mỗi vòng một lần công bố) so với 2,4 / 14,2 / 33,1 của khung.
- Hạn chế: kế toán của tổng Gaussian liên tục trong khi mỗi phần nhiễu bị lượng tử hóa (MGs dùng Skellam rời rạc, chính xác); lưới nhỏ, một seed, C
  chọn ở biên trên ở cả 3 ε (lưới rộng hơn có thể tốt hơn); chọn điểm đánh giá và siêu tham số trên val không riêng tư; chỉ so MLP với MLP (dữ liệu
  sinh của khung huấn luyện được cả RF).
- Kết quả bản gọn giữ trong khối `compact`.
- Báo cáo mục 9.9 (bảng mới), 9.9b (gạch đầu dòng mới, mục "Not tested" nay chỉ còn cơ chế Skellam cho bộ phân loại) và hạn chế "What was not
  compared" đọc từ khối `distributed` của `results/fed_classifier.json`

**Bằng chứng:** `results/fed_classifier.json` (khối `distributed`, `compact`, `nonoise_comparison`), `artifacts/fed_distributed.log`,
`artifacts/fed_distributed_pereps.log`, `src/ppfeddata/fed_distributed.py`, `tests/test_fed_distributed.py`

[quay lại dòng trong bảng](#row-r7)

#### R.8

**Tài liệu sau vòng R (người dùng duyệt 2026-10-21; rà soát đồng bộ 2026-10-25).**

- (1) Spec và nhật ký này mỗi tệp có bản tiếng Anh (`.md`, mặc định trên GitHub) và bản tiếng Việt (`.vi.md`), như README; hai bản khớp nhau từng dòng
  (cùng tiêu đề, hàng bảng và mã dòng, nên câu dẫn như "SPEC_DEVIATIONS 3.5" đúng ở cả hai); các từ trạng thái được dịch (ĐÃ DUYỆT = APPROVED, TỰ
  QUYẾT = OWN CHOICE, ĐÃ GHI = RECORDED, …).
- (2) Lời văn trung tính: spec là giao thức của nghiên cứu, ai chạy cũng vậy, tự tay hay nhờ AI agent, qua các lệnh `python -m ppfeddata.cli` của
  README; "người thực hiện" thay cho "agent"; lời nhắc cho AI agent thành phụ lục.
- (3) Mục 3 và Phase 1 của spec ghi `normal_csv_dir` và `expected_counts` của vòng R (39.000.601 dòng); Phase 4, 5, 9 và 11 đánh dấu số và tên của
  nghiên cứu thứ nhất (D = 60, `M1d-t21`) cạnh số và tên của vòng R (D = 59, `M1d-t18`).
- (4) Khối `results` của README viết theo ngôn ngữ của từng tệp (`readme_gen.TEXT`, dấu phẩy thập phân ở bản tiếng Việt):
  - bảng chính (TSTR macro-F1 theo ε, FedDP-Marginal so với CVAE có DP tốt nhất, tỉ lệ so với mốc dữ liệu thật),
  - bảng trả lời ngắn R1-R6 kèm mục báo cáo,
  - năm gạch đầu dòng cách đọc,
  - rồi câu trả lời đầy đủ của báo cáo (tiếng Anh) và bảng ứng viên R6 gấp trong `<details>`; điều này thay luật "giống hệt và bằng tiếng Anh" của
    13.11 cho khối này (các khối thư viện, thời gian và hạn chế vẫn bằng tiếng Anh).
- (5) Rà soát đồng bộ (2026-10-25):
  - `main` trùng `origin/main`, không có dấu conflict, không tệp dữ liệu nào bị theo dõi;
  - nhánh `ieee` và nhánh của worktree cũ không có commit nào ngoài `main`;
  - tài liệu tiếng Anh và tiếng Việt khớp nhau;
  - danh sách lệnh của spec khớp CLI;
  - `MANIFEST.json` khớp 40/40 hash;
  - tệp lock trùng các gói đã cài;
  - `accept` 12/12 PASS (bản checklist đã commit còn đếm 342 hàm test, nay 343);
  - đã sửa docstring của test tổng số dòng (còn ghi 59.624.826) và chú thích của `extraction_check.HEADLINE` (cố ý liệt kê tên của nghiên cứu thứ
    nhất, mục 5 của báo cáo nguồn gốc)

**Bằng chứng:** `docs/*.md`, `README.md`, `README.vi.md`, `src/ppfeddata/readme_gen.py`, `tests/test_demo.py`, `tests/test_docs.py`,
`results/reports/dod_checklist.md`

[quay lại dòng trong bảng](#row-r8)

#### R.9

**Câu lỗi thời sau vòng R (phát hiện 2026-10-28 khi giải thích phần dữ liệu cho người dùng; người dùng yêu cầu sửa ngay).**

- Các câu sinh tự động vẫn mô tả nghiên cứu thứ nhất: 9.10 ghi là chưa thử "extension A2 was not run", "M3 with an epsilon other than 5", "a
  classifier trained by FL" và "clients that drop out during SecAgg"; đoạn cách đánh giá một chênh lệch ghi "sensitivity A4 was not run"; gạch đầu
  dòng độ nhạy ghi rằng hạn mức khác chưa được xét; tiêu đề 8c chỉ nêu A4 và A5.
- Mọi mục này đã chạy: A4 (R.4), A2 (R.6), M3o ở ε 1 và 10 (O1.3, O1.9), bộ phân loại huấn luyện bằng FL (R.6, R.7), FedDP-Marginal với 10 và 20
  client (O4.2), phép thử rớt client của SecAgg+ (10.6).
- Câu chữ nay đọc từ kết quả, như `limitations.a4_text` đã làm: `interpret_report._not_tested` dựng dòng của 9.10 từ các thế giới độ nhạy,
  `robustness.json`, `scorecard.json`, bộ phân loại FL và `m2_m3_secagg.md`, rồi chuyển những gì một vòng sau đã chạy sang "Run in a later round";
  `_how_judged` và `_sensitivity_bullet` đọc các thế giới A4 và A2; `aggregate` đặt tiêu đề 8c theo các mở rộng có mặt.
- Không có các kết quả này thì câu cũ hiện lại (thế giới thử của `test_interpret.py` vẫn kiểm chúng).
- Chạy lại `aggregate`: chỉ các câu này đổi trong `final_report.md` và hai README; số liệu, hình và `interpretation.json` không đổi

**Bằng chứng:** `src/ppfeddata/interpret_report.py`, `src/ppfeddata/aggregate.py`, `tests/test_fed_classifier.py` (1 test mới, 1 test mở rộng),
`results/reports/final_report.md`, `README.md`, `README.vi.md`

[quay lại dòng trong bảng](#row-r9)

#### R.10

**Hạn chế ghi thiếu (phát hiện 2026-11-05 khi giải thích bước chọn cấu hình cho người dùng; người dùng yêu cầu sửa ngay).**

- Câu chỉ nêu CVAE, trong khi FedDP-Marginal, bộ sinh chính, chọn số bin thô và cách chia ε theo cùng cách (12 ứng viên mỗi ε, macro-F1 val trung bình
  3 seed trên dữ liệu thật, R.5), rồi chọn các tùy chọn hậu xử lý.
- Khoảng cách thật giữa hai ứng viên tốt nhất trên val: ε 0,5 / 1 / 2 / 5 / 10 / 20 = 0,0056 / 0,0128 / 0,0034 / **0,000016** / **0,000008** / 0,0065;
  ở ε 5 và 10 khoảng cách nhỏ hơn trọng số của một gói val trong macro-F1 (1 / (6 × 2.000) ≈ 0,00008), nên việc một gói có nằm trong val hay không có
  thể quyết định cấu hình được công bố.
- `limitations.tuning_text` nay viết câu từ `configs/best_marginal.yaml` và hạn mức val (số ứng viên và seed, các ε gần hòa như vậy); thiếu tệp thì
  giữ câu cũ.
- Chạy lại `aggregate`: chỉ hạn chế này đổi trong `final_report.md` và hai README

**Bằng chứng:** `src/ppfeddata/limitations.py`, `tests/test_accept.py` (1 test mới), `results/reports/final_report.md`, `README.md`, `README.vi.md`

[quay lại dòng trong bảng](#row-r10)

#### R.11

**Thêm mục 9.13 (2026-11-09, người dùng yêu cầu và duyệt: mục trong báo cáo, script và số trong repo, chỉ giữ bài đã đọc toàn văn).** Lệnh
`compare-published`: không huấn luyện bộ sinh, không ghi dòng nào vào sổ, không đổi số nào của nghiên cứu.

- (1) Kết quả đã công bố được gõ trong `configs/published_results.yaml`, mỗi giá trị ghi rõ đọc ở đâu.
  - Một nghiên cứu chỉ vào bảng nếu đánh giá trên bộ dữ liệu này và đã đọc toàn văn tại nguồn, vì điểm số ít có ý nghĩa nếu không biết bài toán, đầu
    vào và cách chia: Alatram và cộng sự 2023, Zhang và cộng sự 2026, Parra & Bayas 2026.
  - Dandapat & Mondal 2026 (chỉ đọc tóm tắt), Swain và cộng sự 2025 và FLUID (điểm chỉ biết qua một bảng của Zhang và cộng sự) được nêu tên kèm lý do,
    không dẫn điểm số.
  - Sàng lọc: 103 công trình trích dẫn trên OpenAlex, 21 không có tóm tắt, 36 nhắc tới MQTT và phát hiện, mở những bài có khả năng cao nhất; không
    phải tổng quan hệ thống.
- (2) Dự đoán đã lưu trên tập test được chấm theo các bài toán nhị phân của những bài đó: F1 bình thường / BCF + DELAYED 0,837 (dữ liệu thật, B1a) và
  0,832 (MGs-eps10, MLP) so với 0,846 (Parra & Bayas).
- (3) IDS của B0 (RF, 3 seed, cùng số mẫu mỗi lớp), macro-F1: cách chia của nghiên cứu 0,448 (bằng đúng sổ), chia ngẫu nhiên từng gói 0,464, thêm IP
  nguồn 0,496, thêm thời gian tuyệt đối, chỉ số phiên và thời gian từ đầu capture 0,941, thêm tất cả định danh 0,939, cách chia của nghiên cứu với tất
  cả định danh 0,842.
  - Vậy riêng cách chia và riêng IP giải thích ít, còn các cột thời gian và phiên giải thích bước nhảy.
  - Mục này không khẳng định điểm công bố nào bị thổi phồng: Alatram và cộng sự không nói bộ phân loại nhận những cột nào.
  - Chạy lại `aggregate`: chỉ mục mới và một câu ở mục 11 đổi trong `final_report.md`

**Bằng chứng:** `src/ppfeddata/compare_published.py`, `src/ppfeddata/cli.py`, `src/ppfeddata/interpret_report.py`, `src/ppfeddata/aggregate.py`,
`configs/published_results.yaml`, `results/compare_published.json`, `results/reports/compare_published.md`, `results/reports/final_report.md`,
`tests/test_compare_published.py`

[quay lại dòng trong bảng](#row-r11)

#### R.12

**Thêm mục 9.14 (2026-11-17, người dùng yêu cầu và duyệt sau khi giảng viên hỏi cách chia dữ liệu ảnh hưởng thế nào đến tính tổng quát).**

- Lệnh `split-check`: không huấn luyện bộ sinh, không ghi dòng nào vào sổ, không đổi số nào của nghiên cứu.
- Chỉ NORMAL (49 capture), BCF_DoS (19) và BCF_DDoS (21) được chia theo capture; 8 lớp con của DELAYED, SYN, INVALID và WILL mỗi lớp chỉ có một
  capture nên chia theo khối.
- Với 3 lớp con chia theo capture, các dòng đã lấy mẫu của ba tập được gộp lại rồi chia lại theo hai cách: (a) theo capture nguyên vẹn, (b) theo khối
  trong cùng capture (mỗi capture lấy một đoạn liền ở vị trí ngẫu nhiên làm tập kiểm tra, phần trước và sau đoạn đó làm tập huấn luyện, bỏ các TCP
  stream vắt qua ranh giới, như cách chia theo khối của nghiên cứu, nơi khối kiểm tra nằm giữa các khối huấn luyện), giữ cỡ tập kiểm tra của nghiên
  cứu và cùng cỡ tập huấn luyện ở hai nhánh (NORMAL 55.186 đến 55.448 trên 60.000, vì nhánh khối bỏ các stream vắt qua ranh giới);
- các lớp khác giữ nguyên dòng của nghiên cứu.
- IDS của B0 (RF, 3 seed); cách chia của nghiên cứu cho đúng B0 trong sổ.
- F1 theo lớp, theo capture / theo khối: NORMAL 0,521 / 0,517, BCF 0,555 / 0,559; macro-F1 0,448 / 0,447.
- Chênh lệch lớn nhất (0,004) nằm trong hai lần độ lệch chuẩn giữa các seed lớn nhất (0,009), nên với các lớp này, kiểm tra trên một khối của cùng
  capture cho điểm như kiểm tra trên capture chưa thấy, khi đã bỏ các cột định danh.
- Đây không phải là phép hiệu chỉnh cho DELAYED, SYN, INVALID và WILL, vì mỗi lớp chỉ có một capture nên không có capture chưa thấy để kiểm tra.
- Đã chạy lại `aggregate`: trong `final_report.md` chỉ mục mới và một câu ở mục 11 thay đổi

**Bằng chứng:** `src/ppfeddata/split_check.py`, `src/ppfeddata/cli.py`, `src/ppfeddata/interpret_report.py`, `src/ppfeddata/aggregate.py`,
`results/split_check.json`, `results/reports/split_check.md`, `results/reports/final_report.md`, `tests/test_split_check.py`

[quay lại dòng trong bảng](#row-r12)

#### R.13

**Đã sửa cả hai trong code (2026-11-23, người dùng yêu cầu sửa mọi điểm của bản review).**

- (1) `interpret_report._pivot_facts` giờ chọn, với mỗi ε, route CVAE hợp lệ có classifier được chọn với macro-F1 **validation** cao nhất
  (`results/summary.csv`), không bao giờ dùng điểm test.
  - Kết quả vẫn ra đúng ba route cũ: ε 1 M1-eps1 (val 0,193, kế đến M1o-eps1 0,176), ε 5 M3o-eps5 (0,244, kế đến M1o-eps5 0,233), ε 10 M1o-eps10
    (0,261, kế đến M3o-eps10 0,253), nên không số nào đổi; chỉ câu chữ "best CVAE route" đổi thành "CVAE route best on validation".
- (2) `mg_app.recon_threshold`: một lần chạy hiệu chỉnh cho t client trung thực dùng T_recon = max(giá trị cấu hình 3, K − t + 1), nên t = 2 với K = 5
  dùng 4 (ba client thông đồng không dựng lại được mặt nạ của một client trung thực; chịu được 1 client rớt thay vì 2); t = 3 và t = K giữ 3, nên spec
  của các lần chạy đó không đổi.
  - 12 lần chạy có t = 2 (MGs-t2-eps1, MGr-t2-eps5, MGs-t2-eps10 và MGs-t2-eps5 cũ, mỗi cấu hình 3 seed) được chạy lại với T_recon = 4 (thay 66 dòng
    sổ; bản sao lưu để ngoài repo).
  - Mọi macro-F1 giống hệt giá trị cũ (chênh lớn nhất 0,0), max \|secure − exact\| bằng 0 ở mọi vòng, chỉ số byte thay đổi vài chục byte vì phụ thuộc
    khóa ngẫu nhiên. Các epsilon không đổi (một client trung thực: 7,63 với ε 5).
  - Luận văn được sửa ở các điểm còn lại của bản review (chỉ sửa chữ, không chạy thêm):
    - trọng số SecAgg+ của CVAE (n_k / max_weight, chia cho tổng trọng số, khớp trong cận lỗi lượng tử hóa),
    - tỉ lệ lấy mẫu Opacus q = 1/⌈n/B⌉ và cỡ batch kỳ vọng,
    - hằng số truyền của route marginal (clip 2^20, bước 1, dừng khi vượt ngưỡng),
    - ablation MI và độ ổn định cạnh ghi là chưa chạy,
    - cap chọn trên validation,
    - luật sàng lọc với ddof 0 và std lớn hơn,
    - bootstrap có điều kiện trên các run đã fit,
    - nhiễu theo seed và file chẩn đoán (không phải phát hành thật),
    - truyền thông của các cặp so khớp,
    - tăng cường cục bộ kèm nhánh chỉ dùng dữ liệu tổng hợp,
    - bộ phát hiện huấn luyện trực tiếp không nhiễu (+0,008 macro-F1, −0,040 rare recall),
    - bảng metric → tập dữ liệu,
    - MGb/MGl là tổng mô phỏng.

**Bằng chứng:** `src/ppfeddata/interpret_report.py`, `src/ppfeddata/fl/mg_app.py`, `tests/test_marginal.py` (1 test mới), `results/runs.csv` (không có
trong git), `results/summary.csv`, `results/scorecard.json`, `results/privacy_units.json`, `results/reports/*.md`, `README.md`, `README.vi.md`

[quay lại dòng trong bảng](#row-r13)

#### R.14

**Đã sửa (2026-11-23, phát hiện khi rà repo, người dùng yêu cầu sửa).**

- `package` giờ ghi hai file: `results/repro/pip_freeze.txt` giữ toàn bộ `pip freeze` (phần đầu file ghi rõ có cả gói không liên quan), còn
  `requirements-lock.txt` chỉ giữ bao đóng phụ thuộc của `requirements.txt` (`package.dependency_closure`: các gói được liệt kê và mọi thứ
  chúng cần, đọc từ metadata đã cài, điều kiện môi trường đánh giá theo máy này, có theo extra; `keep_only` cắt bản freeze theo thứ tự của
  pip).
- Lock được cắt một lần từ lock đã commit (bản freeze lúc chạy), không lấy từ môi trường hiện tại, nên mọi phiên bản là phiên bản lúc chạy: giữ 105
  gói, bỏ 70, không gói nào của bao đóng bị thiếu.
- Từ đó đến nay hai phụ thuộc gián tiếp trên máy này đã bị nâng lên, `idna` 3.11 → 3.20 và `click` 8.3.0 → 8.5.1; lock giữ 3.11 và 8.3.0 như lúc chạy,
  còn `results/repro/pip_freeze.txt` cho thấy bản đang cài.
- `packaging` (đã cài sẵn, 25.0) nay được ghi trong `requirements.txt` vì `package` import nó. `polars` vẫn là tùy chọn và chưa cài. Không kết quả nào
  đổi

**Bằng chứng:** `src/ppfeddata/package.py`, `src/ppfeddata/readme_gen.py`, `requirements.txt`, `requirements-lock.txt`, `results/repro/`,
`tests/test_demo.py` (3 test mới, 1 test sửa), `README.md`, `README.vi.md`

[quay lại dòng trong bảng](#row-r14)

#### R.15

**Đã sửa (2026-11-26, người dùng phát hiện trong demo; người dùng yêu cầu rà soát toàn bộ dự án và duyệt sửa mọi điểm tìm được).** Đã tìm
thấy:

- (1) demo mở trang 3 bằng "Why a CVAE at all?" và ô xanh "Khuyến nghị: M3-eps5" (quy tắc R6), thanh bên dẫn tới "vì sao dùng CVAE", trang 4 xếp B2
  đầu tiên và gọi mọi bộ sinh là bộ giải mã CVAE (với MG thì ghi "DP-SGD ở client" và "chỉ sinh bằng bộ giải mã thuần"), trang 5 không có hàng
  FedDP-Marginal trong mô hình đe dọa;
- (2) ở 9.4, `interpret.r4` lấy mọi mục DP nên MGl bị so với B3-plain dưới tiêu đề "plain decoder", đường cong theo epsilon (khóa theo epsilon) giữ
  giá trị của MGl thay cho M1, và bảng riêng tư có hai hàng không nhãn ở mỗi epsilon;
- (3) `why.dp_tstr_relative_loss` trộn MGl vào mức giảm của CVAE, nên 9.9 ghi DP làm giảm macro-F1 chỉ dùng dữ liệu sinh 12-58 %, trong khi RF của
  MGl-eps10 cao hơn B3-plain 12 %;
- (4) hướng dẫn ở 9.10 liệt kê MG và MGl cạnh M1 và M3 với chi phí của CVAE ("1.9x time per round"), ghi "only epsilon = 1, 5, 5, 10 was run" và "M2
  is the only protected configuration" mà không nói FedDP-Marginal không có vòng huấn luyện;
- (5) 9.0 kết thúc câu trả lời về CVAE bằng "Not tested: other generators", 9.6 và 9.9 ghi "R6 ranks the CVAE pipelines" và "a federated CVAE, M3-eps5
  by the rule of 9.6";
- (6) hình `utility_privacy.png` và `fidelity_vs_eps.png` chỉ có CVAE, còn `pareto.png` vẽ FedDP-Marginal rỗng như B2 (không liên
  kết);
- (7) hạn chế về đặc trưng thời gian chỉ nhắc CVAE.
  - Đã đổi:
    - R4 giữ khối CVAE (M1 so với B3-plain) và thêm khối FedDP-Marginal (MG và MGl so với MGs-nodp, bản phát hành không DP của chúng, vòng Q1), mỗi
      khối có đường cong riêng có nhãn;
    - MGs-nodp thành hàng tham chiếu của mục 8 nên dự đoán của nó vào bootstrap (231 lần chạy thay vì 219);
    - mức giảm do DP ở 9.9 và các bảng của 9.10 chỉ dùng các hàng CVAE, và 9.10 mở đầu bằng lời dẫn tới 9.10b;
    - ở 9.0 "Why FedDP-Marginal" đứng trước "Why a CVAE";
    - R6 nói rõ đây là quy tắc của spec và khung chọn theo yêu cầu;
    - 9.8 mô tả FedDP-Marginal;
    - mục 7 chỉ giữ các hàng CVAE;
    - các hình vẽ MG và MGl với MGs-nodp ở epsilon = vô cùng;
    - demo đưa FedDP-Marginal lên đầu ở mọi trang, còn quy tắc R6, hướng dẫn của CVAE và tiền đề nằm trong các mục thu gọn.
  - Không chạy lại lần nào.
  - R1, R2, R3, R5, các cờ đỏ và các phép so sánh M1 của R4 không đổi trong `results/interpretation.json`; mức giảm do DP của CVAE ở 9.9 nay là 49-58
    %

**Bằng chứng:** `src/ppfeddata/interpret.py`, `src/ppfeddata/interpret_report.py`, `src/ppfeddata/aggregate.py`, `src/ppfeddata/demo_lib.py`,
`src/ppfeddata/limitations.py`, `demo/app.py`, `demo/README.md`, `results/interpretation.json`, `results/reports/final_report.md`,
`results/reports/dod_checklist.md` (350 hàm test), `results/figures/` (3 hình), `tests/test_interpret.py` (2 test mới, 2 test sửa),
`tests/test_demo.py` (1 test mới, 3 test sửa), `README.md`, `README.vi.md`

[quay lại dòng trong bảng](#row-r15)

#### R.16

**Đã sửa (2026-11-26, người dùng yêu cầu demo chỉ dùng tiếng Anh).**

- `demo/app.py`: mọi chữ của giao diện dịch sang tiếng Anh, giữ nguyên bố cục, logic, con số và nguồn; bỏ các ghi chú "(tiếng Anh)" cạnh đoạn trích vì
  nay không còn ngôn ngữ nào khác; hàm phụ `protections_vi` đổi tên thành `protections_text`.
- Mẫu HTML `recommend.HTML`: nhãn, lựa chọn, tiêu đề bảng và lý do loại bằng tiếng Anh, `lang="en"`; chạy lại `recommend`, lệnh này chỉ đổi
  `recommend.html` (`recommend.json` và `recommend.md` giống từng byte).
- Một test mới kiểm tra `demo/app.py` và mẫu HTML không còn chữ cái tiếng Việt. README tiếng Việt vẫn mô tả demo bằng tiếng Việt. Không chạy lại lần
  nào, không số nào đổi

**Bằng chứng:** `demo/app.py`, `demo/README.md`, `src/ppfeddata/recommend.py`, `results/reports/recommend.html`, `results/reports/dod_checklist.md`
(351 hàm test), `tests/test_demo.py` (1 test mới, 3 test sửa, tên các trang), `tests/test_recommend.py` (1 test sửa), `README.md`, `README.vi.md`,
spec (Phase 13, demo)

[quay lại dòng trong bảng](#row-r16)

## Phase 19 - Căn cứ của mọi con số của FedDP-Marginal và dữ liệu dùng trước các lần công bố liên kết

Hai khoảng trống của FedDP-Marginal được ghi nhận ngày 2026-12-06: các siêu tham số, trong đó có 64 bin mịn và 16 bin thô, chưa có căn cứ khoa học
được nêu, và các bước trước các lần công bố (biên bin chung cho mọi gateway, thống kê tiền xử lý, việc chọn cấu hình) dùng dữ liệu mà chỉ góc nhìn gộp
các gateway mới có, nên chưa nói được một hệ liên kết lấy chúng từ đâu.

Người dùng yêu cầu trả lời bằng thử nghiệm, quyết định trước khi chạy, và đặt chuẩn là không con số nào được giải thích bằng tự chọn hay bằng một
thiết lập nghiên cứu đã có: mỗi con số phải nói nó đến từ đâu, xác định bằng cách nào, tốt nhất theo nghĩa nào, chống bias ra sao, và không cần dữ
liệu nào ngoài giao thức liên kết (2026-12-08).

Các dòng C.2 đến C.6 xếp các con số vào năm loại: S (do đặc tả quy định), T (suy ra, hoặc được chứng minh không làm đổi kết quả), O (tối ưu hoá trên
validation), Q (tham số của câu hỏi, được quét hoặc chứng minh không ảnh hưởng, không bao giờ được chọn) và C (quy ước thống kê, có trích dẫn và được
kiểm tra ở các giá trị lân cận).

| # | Spec nói | Thực tế / thay đổi | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| C.1 | Phase 4: `Preprocessor` chỉ fit trên train; luận văn liệt kê thống kê chuẩn hóa, lựa chọn log(1+x), danh sách danh mục và mặt nạ danh mục không dùng là thông tin công khai ngoài ε | <a id="row-c1"></a>**Hai khoảng trống, đã kiểm tra trong code và dữ liệu (2026-12-08).** [toàn văn ở dưới](#c1) | ở dưới | ĐÃ GHI |
| C.2 | (không có trong spec) Cấu hình FedDP-Marginal chọn bằng lưới O3.1, O3(b) và O3.3 trên tập validation thật với 3 seed và ba quy tắc khác nhau (C.1 (6)); quy tắc quyết định R1 của spec v1.3 | <a id="row-c2"></a>**Quy tắc của thử nghiệm, quyết định trước khi chạy (viết lại ngày 2026-12-09 theo chuẩn ngày 2026-12-08; thay bản đầu của dòng này).** [toàn văn ở dưới](#c2) | ở dưới | ĐÃ QUYẾT; đã chạy ở ε = 1 (C.13), phần còn lại chưa chạy (C.10 (c)) |
| C.3 | Bảng quota, quy tắc chia, ε ∈ {1, 5, 10}, δ = 10⁻⁵, K = 5 gateway, Dirichlet α = 0,5, `min_client_size` 500, mọi gateway trung thực | <a id="row-c3"></a>**Tham số của câu hỏi: được quét hoặc chứng minh không ảnh hưởng, không bao giờ được chọn (2026-12-09).** [toàn văn ở dưới](#c3) | ở dưới | ĐÃ QUYẾT; đã chạy ở ε = 1 (C.13), phần còn lại chưa chạy (C.10 (c)) |
| C.4 | (không có trong spec) `FINE` = 64; bin thô và cách chia ω từ lưới O3.1; các tuỳ chọn cấu trúc (`rare_limit` 5.000, `bins_rare`) từ O3(b); pseudo-count, gộp ước lượng và gốc từ O3.3 | <a id="row-c4"></a>**Các con số của bộ sinh (2026-12-09).** [toàn văn ở dưới](#c4) | ở dưới | ĐÃ QUYẾT; đã chạy ở ε = 1 (C.13), phần còn lại chưa chạy (C.10 (c)) |
| C.5 | `eval.rf` 200 cây, `tune.rf_trees` 100, các thiết lập RF khác để mặc định của scikit-learn; `tune.syn_per_class` 5.000; chọn trên tập validation thật đã gộp | <a id="row-c5"></a>**Bộ phân loại, hàng tổng hợp, chọn liên kết và các nhánh (2026-12-09).** [toàn văn ở dưới](#c5) | ở dưới | ĐÃ QUYẾT; đã chạy ở ε = 1 (C.13), phần còn lại chưa chạy (C.10 (c)) |
| C.6 | Phase 4: `Preprocessor` fit trên train (C.1 (1)); `postprocess` cắt về min và max thô của train (C.1 (3)) | <a id="row-c6"></a>**Phase 0: mã hoá không dùng thống kê nào của dữ liệu (2026-12-09).** [toàn văn ở dưới](#c6) | ở dưới | ĐÃ QUYẾT; đã chạy ở ε = 1 (C.13), phần còn lại chưa chạy (C.10 (c)) |
| C.7 | (không có trong spec) C.2 đến C.6 như bản viết đầu (2026-12-09); C.6 (f) (iii) nói rằng bản sao thứ hai của trường được export hai lần bị bỏ | <a id="row-c7"></a>**Hiện thực C.2 đến C.6, quyết định trước khi chạy phần chọn (2026-12-09).** [toàn văn ở dưới](#c7) | ở dưới | ĐÃ QUYẾT; đã chạy ở ε = 1 (C.13), phần còn lại chưa chạy (C.10 (c)) |
| C.8 | C.5 (b): số dòng sinh mỗi lớp nhân đôi đến khi lỗi out-of-bag của rừng trên dòng sinh thôi giảm quá một sai số chuẩn; C.7 (k) tìm nó cùng các thiết lập khác của rừng | <a id="row-c8"></a>**Số dòng sinh mỗi lớp chọn trên validation, như các con số loại O khác (quyết định của người dùng, 2026-12-09).** [toàn văn ở dưới](#c8) | ở dưới | ĐÃ QUYẾT; đã chạy ở ε = 1 (C.13), phần còn lại chưa chạy (C.10 (c)) |
| C.9 | C.8 (d), (h): rừng của một tác vụ seed được scikit-learn huấn luyện một lần, nên bộ nhớ của nó tăng theo số cây và số cây dừng ở số lớn nhất còn vừa ngân sách bộ nhớ; C.5 (a), C.7 (k): điểm out-of-bag theo cách scikit-learn tính | <a id="row-c9"></a>**Rừng huấn luyện theo từng đợt cây, và điểm out-of-bag tính trên các dòng có phiếu (quyết định của người dùng, 2026-12-09).** [toàn văn ở dưới](#c9) | ở dưới | ĐÃ QUYẾT; đã chạy ở ε = 1 (C.13), phần còn lại chưa chạy (C.10 (c)) |
| C.10 | C.3 (a), C.7 (l): lưới ε mở rộng từ 1 bằng cách nhân đôi và chia đôi cho tới khi mọi nhánh tới các điểm dừng của nó, rồi đến 5, 10 và các trung điểm; H4 đến H6 (C.3 (f), C.4 (i)) ở ε 1, 5 và 10 và ở mọi điểm của lưới; các kiểm tra của C.4 (g), (h) ở điểm gần ε 5 nhất và ở 1, 5 và 10 | <a id="row-c10"></a>**Thu phạm vi về điểm ε = 1 (quyết định của người dùng, 2026-12-10).** [toàn văn ở dưới](#c10) | ở dưới | ĐÃ DUYỆT |
| C.11 | C.2 (d), (f): bootstrap phân tầng của các dòng giữ dưới dạng bội số [n, B] (uint8), rút một lần cho mỗi lớp, và các ma trận nhầm lẫn tính bằng một phép nhân với cả B lần lấy mẫu lại đổi sang float32; C.10 (e): bootstrap theo cả luồng mở rộng thành một bội số cho mỗi dòng | <a id="row-c11"></a>**Các lần lấy mẫu lại của bootstrap được rút và cộng theo khối: cùng các con số trong bộ nhớ có giới hạn (2026-12-10).** [toàn văn ở dưới](#c11) | ở dưới | ĐÃ SỬA |
| C.12 | C.5 (g): một lần trên test, cấu hình mỗi nhánh đã chọn và ứng viên chọn-cái-tốt-nhất của nó | <a id="row-c12"></a>**Các lần chạy test dùng các thiết lập như đã lưu trong trạng thái, với 8 chữ số thập phân (2026-12-10).** [toàn văn ở dưới](#c12) | ở dưới | ĐÃ GHI |
| C.13 | C.2 đến C.10: phép chọn ở ε = 1 như đã quyết trước khi chạy; C.4 (i): H3 và H7 được xét theo từng điểm | <a id="row-c13"></a>**Kết quả ở ε = 1 (2026-12-10).** [toàn văn ở dưới](#c13) | ở dưới | ĐÃ GHI |
| C.14 | R.11 (1): mục 9.13 dẫn các nghiên cứu của một lần lấy danh sách trích dẫn ngày 2026-11-09, không theo hệ thống: 3 nghiên cứu đọc toàn văn, 3 nghiên cứu nêu tên không kèm điểm | <a id="row-c14"></a>**Kết quả đã công bố lấy từ lượt tìm C của phần tìm kiếm tài liệu (2026-12-13, người dùng duyệt).** [toàn văn ở dưới](#c14) | ở dưới | ĐÃ DUYỆT |
| C.15 | Báo cáo chỉ giải thích bằng lời vì sao FedDP-Marginal giữ được nhiều lớp hiếm hơn CVAE với DP-SGD ở cùng epsilon; chưa có con số nào về cơ chế | <a id="row-c15"></a>**Nhiễu so với tín hiệu, từ những gì các lần chạy đã ghi (2026-12-14, người dùng yêu cầu).** [toàn văn ở dưới](#c15) | ở dưới | ĐÃ DUYỆT |
| C.16 | 3.2, 6.2: các tệp dữ liệu và run id mang chế độ nhãn để 6 lớp và 11 lớp không ghi đè nhau; báo cáo B3 và các hình của nó dùng một tên cho cả hai chế độ | <a id="row-c16"></a>**Lần chạy B3 11 lớp đã ghi đè báo cáo và hình phân chia của nghiên cứu chính (phát hiện 2026-12-16).** [toàn văn ở dưới](#c16) | ở dưới | ĐÃ SỬA |
| C.17 | 8.5: kiểm tra một client (FedAvg với một client giữ mọi dòng so với B2 tập trung, val loss chênh dưới 5 %); ở vòng R kiểm tra này không đạt (C.16 (d)) và nguyên nhân chưa được xem xét | <a id="row-c17"></a>**Vì sao kiểm tra một client không đạt ở vòng R (xem xét 2026-12-16, người dùng yêu cầu).** [toàn văn ở dưới](#c17) | ở dưới | ĐÃ DUYỆT |
| C.18 | R.16: demo chỉ bằng tiếng Anh; các lệnh của nghiên cứu chỉ in một dòng khi xong một bước, còn đầu ra của Flower nằm trong `fl.log` | <a id="row-c18"></a>**Demo chạy trực tiếp trong terminal bằng hai ngôn ngữ (2026-12-18, người dùng yêu cầu): cách nhẹ để xem khung hoạt động mà không phải chạy cả nghiên cứu.** [toàn văn ở dưới](#c18) | `demo/live_demo.py`, `tests/test_live_demo.py`, `demo/README.md` | ĐÃ DUYỆT |
| C.19 | R.16, C.18: kết quả chỉ xem được bằng hình tĩnh, trong demo Streamlit hoặc trong terminal, hai cách sau đều phải cài đặt; `results/reports/recommend.html` là trang tương tác duy nhất và chỉ có phần chọn cấu hình | <a id="row-c19"></a>**Trang tương tác của nghiên cứu trong một file HTML (2026-12-21, người dùng yêu cầu): framework hoạt động có chuyển động và kết quả bằng biểu đồ, cho người đọc kho mã mà không cài gì.** [toàn văn ở dưới](#c19) | ở dưới | ĐÃ DUYỆT |
| C.20 | R.16, C.19: demo Streamlit dùng giao diện mặc định của Streamlit, không giống trang tương tác | <a id="row-c20"></a>**Demo có giao diện giống trang tương tác (2026-12-21, người dùng yêu cầu).** [toàn văn ở dưới](#c20) | ở dưới | ĐÃ DUYỆT |
| C.21 | C.19: mỗi README dài gần 500 dòng, người đọc phải lướt qua mọi mục để tới mục cần đọc | <a id="row-c21"></a>**Các mục dài để tra cứu của README đóng mở được (2026-12-22, người dùng yêu cầu).** [toàn văn ở dưới](#c21) | `README.md`, `README.vi.md`, `tests/test_docs.py` | ĐÃ DUYỆT |
| C.22 | C.2 đến C.9, C.19, R.14: một lần rà soát toàn bộ kho mã (2026-12-22) thấy các đoạn chữ không còn khớp với mã hoặc với tình trạng của nghiên cứu | <a id="row-c22"></a>**Các đoạn chữ được sửa cho khớp với mã (2026-12-22, người dùng yêu cầu).** [toàn văn ở dưới](#c22) | ở dưới | ĐÃ SỬA |
| C.23 | C.21: các bảng của hai README bẻ nhãn ngắn, tiêu đề cột và lệnh thành nhiều dòng ở bề rộng mà GitHub dành cho chúng | <a id="row-c23"></a>**Bảng xuống dòng ở chỗ hợp lý (2026-12-22, người dùng yêu cầu).** [toàn văn ở dưới](#c23) | ở dưới | ĐÃ SỬA |
| C.24 | C.23: các bảng của `final_report.md` và `recommend.md` bẻ một giá trị như 0.964 ± 0.000 thành hai hoặc ba dòng, và bảng rộng nhất có 17 cột | <a id="row-c24"></a>**Bảng báo cáo giữ nguyên từng giá trị (2026-12-22, người dùng yêu cầu).** [toàn văn ở dưới](#c24) | ở dưới | ĐÃ SỬA |
| C.25 | (không có trong spec) Báo cáo, README, spec và nhật ký này có những đoạn văn, mục danh sách và ô bảng dài tới 13.800 ký tự trong một khối | <a id="row-c25"></a>**Tài liệu và báo cáo được trình bày cho dễ đọc (2026-12-22, người dùng yêu cầu).** [toàn văn ở dưới](#c25) | ở dưới | ĐÃ SỬA |
| C.26 | (không có trong spec) Có link từ dòng của nhật ký này tới toàn văn (C.25), nhưng không có link quay lại | **Mỗi mục toàn văn kết thúc bằng một link quay lại dòng của nó (2026-12-22, người dùng yêu cầu).** Các tài liệu khác không thêm: vài link trong trang của chúng dẫn tới mục đọc tiếp, không rời khỏi một bảng | cả hai nhật ký, `tests/test_docs.py` | ĐÃ SỬA |
| C.27 | C.21: tiêu đề là dòng bấm của phần thu gọn, nên biểu tượng link của GitHub nằm đè lên mũi tên và nhận cú bấm | **Tiêu đề của mục thu gọn đứng phía trên phần thu gọn (2026-12-22, người dùng yêu cầu).** Dòng bấm để mở nói bên trong có gì; chín mục của C.21 vẫn thu gọn | `README.md`, `README.vi.md`, `tests/test_docs.py` | ĐÃ SỬA |
| C.28 | C.18: live demo trong terminal được mô tả ở `demo/README.md` và hướng dẫn sử dụng, nhưng mục Demo của README chỉ nêu trang Streamlit | **Mục Demo mô tả cả hai demo (2026-12-22, người dùng yêu cầu).** Năm trang của ứng dụng thành danh sách, còn live demo có lệnh chạy, huấn luyện gì, ghi vào đâu và cần gì | `README.md`, `README.vi.md` | ĐÃ SỬA |
| C.29 | 12.7: F5 chỉ tính lại ε cho các run CVAE; 13.7: `accept` không cho thấy các kiểm tra không đạt nằm trong báo cáo từng phase | <a id="row-c29"></a>**FedDP-Marginal có trong kiểm tra ε, và `accept` cho thấy các kiểm tra không đạt của từng phase (2026-12-23, người dùng yêu cầu).** [toàn văn bên dưới](#c29) | `src/ppfeddata/audit.py`, `results/reports/dod_checklist.md`, `tests/test_audit.py` | TỰ QUYẾT (luật ở (b)), phần còn lại ĐÃ SỬA |
| C.30 | (không có trong spec) Tên còn sót trong code: 4 tên không nơi nào dùng, 6 hàm chỉ test dùng | **Đã bỏ code còn sót (2026-12-23, người dùng duyệt).** Báo cáo cuối và `results/summary.csv` tạo ra khi không có chúng giống hệt từng byte. Các test của `classify_value` kiểm một bản sao; nay chúng chạy hàm đếm định dạng thật, `format_audit_chunk`, vốn chưa có test nào. `preprocess.multi_value` cũng không được code nào đọc, nhưng được giữ kèm ghi chú: bỏ nó thì config hash của các run đã ghi thay đổi | `demo_lib.py`, `fed_classifier.py`, `mg_select.py`, `models/marginal.py`, `data/harmonize.py`, `data/parse_multi.py`, `eval/overhead.py`, `configs/default.yaml`, `tests/test_harmonize.py` | ĐÃ SỬA |
| C.31 | (không có trong spec) Tác giả bộ dữ liệu gán nhãn gói theo địa chỉ của máy tấn công; nghiên cứu gán cho mọi dòng của capture tấn công lớp của capture đó, và chưa biết tỷ lệ các dòng liên quan | <a id="row-c31"></a>**Giữ nhãn theo capture; tỷ lệ các dòng do máy khác gửi đã được đo (2026-12-23, người dùng quyết định).** [toàn văn bên dưới](#c31) | cột `source` của `data/interim/6class/`, `artifacts/*/preds/test.npz` | ĐÃ QUYẾT |
| C.32 | C.29 (g): `robustness` đổi thẳng `fl.num_clients`, nên cách chia 10 và 20 client của nó lấy tên file của cách chia chính | **Cách chia có số client khác 5 có file riêng, `_k<K>` (2026-12-23).** Các file chính giữ nguyên tên và nội dung: 14 file mức bản ghi trên đĩa trùng với bản bốc lại từ seed, và không run nào phải chạy lại. Đặc tả đã lưu của `MGs-k10-eps5` và `MGs-k20-eps5` (seed 0) vẫn ghi tên file chính, nên D12 vẫn bốc lại client của hai run này | `src/ppfeddata/partition.py`, `tests/test_fl.py` | ĐÃ SỬA |
| C.33 | C.12 (c): điểm chạy sau của `mg-select` phải lưu thiết lập không làm tròn | **State của `mg-select` lưu đủ mọi chữ số của thiết lập (2026-12-23).** Nhờ đó bản được test ở một ε sau đúng là bản được chọn. `select` cũng giữ các điều kiện dừng đã ghi của ε = 1, nơi nó vốn sẽ huấn luyện lại 8 cấu hình tham chiếu, và lần chạy tiếp chốt số lần lấy mẫu lại của bootstrap trên cùng cấu hình như lần đầu. Bản ghi của ε = 1 không đổi: lưu lại cho ra đúng file cũ. `select --eps` chạy từng điểm riêng, và `report` nêu các điểm được thêm sau và giữ các phép so sánh của mọi điểm. ε = 5, điểm mà C.10 đã bỏ, được bắt đầu chạy bằng tùy chọn này; chưa có kết quả | `mg_select.py` (`_exact`, `save_state`, `run_select`, báo cáo), `cli.py`, `tests/test_mg_select.py` | ĐÃ SỬA |
| C.34 | 8 (mô phỏng): mỗi gateway là một Flower client trong một Ray actor; chưa nêu gateway thật nào làm mẫu | <a id="row-c34"></a>**Các gateway giả lập không được cấu hình theo gateway thật; bộ nhớ mà phần việc của chúng cần được đo và đối chiếu với thiết bị thật (2026-12-23, người dùng yêu cầu).** [toàn văn bên dưới](#c34) | ở dưới | ĐÃ GHI |

#### C.1

**Hai khoảng trống, đã kiểm tra trong code và dữ liệu (2026-12-08).**

- (1) Mọi con số suy ra từ dữ liệu đi vào FedDP-Marginal trước các lần công bố đều lấy từ dữ liệu gộp của các gateway:
  - `Preprocessor` được fit trên tập train gộp (88.500 dòng) trước khi chia (log(1+x) khi độ lệch lớn hơn 2, mean và std, cắt ở ±5σ, cờ is_na khi
    tỉ lệ thiếu nằm trong (0,005; 0,995) hoặc, với cột siêu thưa, lớn hơn mức đó, top-10 danh mục, danh mục không dùng, min và max thô, cờ số
    nguyên);
  - bộ thuộc tính được quyết định một phần dựa trên dữ liệu (G2: giữ `time_since_first_frame_in_this_tcp_stream` vì val macro-F1 tăng từ 0,442 lên
    0,499);
  - bin thô và cách chia ω được chọn trên tập validation thật (12.000 dòng), giữ tập trung.
- (2) Biên bin mịn làm lộ thống kê gộp: biên b_j = expm1(μ + σ z_j) với z_j = −5 + 10j/64; với `tcp_segment_len` μ = 1,7933 và σ = 2,4992 (của
  log(1 + số byte)), bin 37 là [41,34; 61,57) byte, in thành [41, 62) trên slide trình bày của nghiên cứu, và hai biên kề nhau cho lại chính xác μ và
  σ.
  - Với giá trị trong khoảng của train (0 đến 1.460 byte), một gói làm μ đổi tối đa log(1 + 1.460)/88.500 = 7,29/88.500 ≈ 8×10⁻⁵, nên lỗi nằm ở chỗ
    các con số cần dữ liệu gộp và nằm ngoài ε, không phải ở độ lớn của phần lộ.
- (3) `postprocess` cắt mọi giá trị sinh ra về min và max thô của train, mỗi giá trị do một gói duy nhất quyết định (`password_length`: min = max =
  8), và luận văn không liệt kê chúng là thông tin công khai.
- (4) `FINE = 64` không có căn cứ được ghi lại (đặt trong commit fa212f2 ngày 2026-10-08, giống cách chia (0,3; 0,1; 0,6)); vì lưới trải trên ±5σ, chỉ
  193 trong 832 bin mịn của 13 cột số có ít nhất một dòng train (1 đến 39 trên 64 mỗi cột; `tcp_segment_len` 17), các bin còn lại chỉ chứa nhiễu.
- (5) Đúng như thiết kế: các điểm cắt bin thô và cây lấy từ các lần công bố có nhiễu (hậu xử lý); tổng các bảng đếm bằng bảng đếm gộp
  dù chia thế nào; lưới chung cho mọi gateway là bắt buộc để cộng an toàn từng ô (FL theo chiều ngang: mọi gateway có cùng thuộc
  tính).
- (6) *Cách chọn bin thô, kiểm tra ngày 2026-12-09:* lưới O3.1 (4 số bin thô × 3 cách chia, seed 0 đến 2) giữ cấu hình có trung bình val macro-F1 cao
  nhất, không có dung sai; B_coarse được chọn là 8, 16, 32, 16, 8, 8 ở ε = 0,5; 1; 2; 5; 10; 20, và cách chia được chọn cũng đổi theo ε ((0,3; 0,1;
  0,6) ở ε = 1, (0,15; 0,05; 0,8) ở ε = 5, (0,5; 0,1; 0,4) ở ε = 10).
  - Theo chính quy tắc hoà của nghiên cứu (chênh lệch không lớn hơn độ lệch chuẩn seed lớn hơn của hai cấu hình), 7 trong 12 cấu hình hoà với
    cấu hình tốt nhất ở ε = 1 và 8 trong 12 ở ε = 5, trải đủ mọi B_coarse từ 4 đến 32, nên số liệu 3 seed không tách được 16 với 4, 8 hay 32 ở
    đó;
  - với 3 seed (2 bậc tự do), khoảng 95 % của độ lệch chuẩn seed thật trải từ 0,52 đến 6,28 lần độ lệch chuẩn mẫu (mẫu số n −
    1).
  - Ở ε = 10 và 20, 8 bin thắng 16 bin quá độ lệch chuẩn seed (ε = 20: 0,440 ± 0,003 so với 0,406 ± 0,011), ngược với điều riêng nhiễu dự đoán (nhiễu
    ít hơn cho phép nhiều bin hơn).
  - Ba lần tìm dùng ba quy tắc: O3.1 giữ trung bình cao nhất, O3(b) và O3.3 giữ mặc định (cây bậc 1; làm trơn 1, không gộp, gốc = thuộc tính đầu) trừ
    khi một tuỳ chọn thắng quá độ lệch chuẩn seed, nên các mặc định, vốn không có căn cứ được ghi lại, được ưu tiên.
  - Các cấu hình được báo cáo là MGs-eps1, MGr-eps5 (làm trơn 0,1, gộp với IPF, gốc theo MI có nhiễu) và MGs-eps10, cả ba với B_fine = 64; B_fine =
    128 chỉ dùng ở biến thể phụ MGb-eps5.
- (7) *Lỗi trong luận văn, đã sửa ngày 2026-12-09:* luận văn ghi "B_coarse ∈ {4, 8, 16, 32} (default 16)", nhưng không có mặc định 16 (các lần chạy
  dùng 16, 16 và 8 ở ε = 1, 5, 10; `marginal.fit` mặc định là 8), và lấy B_coarse = 16 làm giá trị cho bậc tự do của độ lệch MI; cả hai câu nay ghi
  lưới và việc chọn trên validation

**Bằng chứng:** `data/preprocess.py`, `results/manifests/feature_schema_6class.json`, `models/marginal.py`, `models/generate.py`, `tune_marginal.py`,
`configs/feature_decisions.yaml`, `configs/best_marginal.yaml`, `configs/best_marginal_bn.yaml`, `configs/best_marginal_refine.yaml`, git log

[quay lại dòng trong bảng](#row-c1)

#### C.2

**Quy tắc của thử nghiệm, quyết định trước khi chạy (viết lại ngày 2026-12-09 theo chuẩn ngày 2026-12-08; thay bản đầu của dòng này).**

- (a) *Nguyên tắc:* dữ liệu dùng để **đo** (tập validation và test, phép chia mô phỏng) được phép dùng; dữ liệu dùng để **xây** phương pháp (mọi con
  số đi vào bộ sinh) phải lấy được bên trong giao thức liên kết: các bảng đã cộng nhiễu được công bố, một đặc tả hoặc một phép suy ra.
- (b) *"Tốt nhất" nghĩa là gì với từng loại:*
  - S có một giá trị đúng, được trích kèm số mục sau khi đọc tài liệu và được kiểm tra trên 362 file capture;
  - T có một giá trị, được một unit test hoặc một phép kiểm tra tái lập;
  - O tốt nhất theo nghĩa thống kê: không ứng viên nào trong miền tìm hơn nó quá một sai số chuẩn, và trong các ứng viên hoà nhau thì lấy cái đơn giản
    nhất theo thứ tự ở (d);
  - Q không có giá trị tốt nhất (độ hữu ích tăng theo ε, nên ε tối ưu cho độ hữu ích là không bảo mật gì cả), nên được quét với hai đầu do kết quả
    quyết định, hoặc được chứng minh không làm đổi kết quả;
  - C không có giá trị tốt nhất nếu không có chi phí của hai loại sai, mà nghiên cứu không có, nên nguồn được trích sau khi đọc và mọi kết luận được
    kiểm tra lại ở các giá trị lân cận.
- (c) *Chống bias cho mọi con số:* chỉ chọn trên validation; tập test dùng một lần, ở cuối, cho cấu hình mỗi nhánh đã chọn; mọi nhánh dùng cùng quy
  trình, cùng seed, cùng hàng validation và cùng quy tắc cho bộ phân loại; thiết kế được ghi vào nhật ký này trước khi chạy; người nghiên cứu đã thấy
  dữ liệu và các kết quả trước, và H1, H5 của C.4 được viết sau khi đã thấy lưới O3.1 (một hạn chế).
- (d) *Một quy tắc chọn cho mọi con số loại O [C]:* quy tắc một sai số chuẩn (Hastie, Tibshirani và Friedman, mục 7.10.1, tr. 244, đã đọc, đã dùng
  trong luận văn).
  - Sai số chuẩn của trung bình val macro-F1 của một cấu hình gộp phần do seed (độ lệch chuẩn mẫu với mẫu số n − 1, chia cho √n) và một bootstrap
    trên các hàng validation với cùng các lần lấy lại cho mọi cấu hình, vì các hàng validation giống nhau ở mọi seed và nếu không thì không đi vào
    sai số.
  - Khi hoà, chọn theo một thứ tự viết ngay bây giờ: ít ô được công bố hơn (ít byte hơn, tổng nhiễu ít hơn), rồi làm trơn mạnh hơn, rồi ít tuỳ chọn
    được bật hơn.
  - Không thiết lập nào được ưu tiên làm mặc định, khác với O3(b) và O3.3 (C.1 (6)).
  - Quy tắc được kiểm tra bằng cách báo cáo thêm lựa chọn lấy điểm cao nhất và xem có kết luận nào trên test đổi không.
- (e) *Seed: 18, đánh số 0 đến 17 [T từ C]:*
  - hiệu ứng cần phát hiện là độ lệch chuẩn giữa các seed của một cấu hình [T: R1 chỉ coi một chênh lệch là thật khi nó vượt độ lệch chuẩn đó, vì
    chênh lệch nhỏ hơn có thể do đổi seed sinh ra];
  - với hai cấu hình có cùng độ lệch chuẩn và giả sử các seed không tương quan (trường hợp thận trọng: tương quan dương giữa các seed ghép cặp làm
    giảm số seed cần), hiệu ứng này bằng 1/√2 độ lệch chuẩn của các chênh lệch ghép cặp;
  - kiểm định t ghép cặp hai phía ở mức 5 % của các khoảng 95 % trong nghiên cứu [C] khi đó có power 0,807 với 18 seed, 0,781 với 17, 0,514 với 10 và
    0,117 với 3 seed dùng đến nay.
  - Mục tiêu power 0,8 là một quy ước [C]: Cohen (1992, tr. 156, đã đọc) đề xuất power 0,80 để dùng chung, vì giá trị thấp hơn nhiều khiến khả năng bỏ
    sót một hiệu ứng quá lớn, còn giá trị cao hơn nhiều cần nhiều quan sát hơn mức một nghiên cứu thường có, và cùng với mức 5 % quy ước, nó đặt hai
    rủi ro theo tỉ lệ 4 trên 1 (0,20 trên 0,05);
  - bài báo không suy ra nó từ chi phí nào, nên báo cáo còn ghi số seed cần cho power 0,9 (24), power đạt được với các hiệu ứng đo thật, và mọi kết
    luận ở mức 1 % và 10 %.
  - Các cấu hình hiện tại MGs-eps1, MGr-eps5 và MGs-eps10 được chạy lại với cùng 18 seed.
- (f) *Số lần bootstrap [T]:* tăng gấp đôi đến khi sai số Monte Carlo của mỗi đầu khoảng không làm đổi chữ số nào được báo cáo (các kết quả trước dùng
  1.000; con số đó có đủ không là một phần của phép kiểm tra); số chữ số được báo cáo theo sai số chuẩn

**Bằng chứng:** `tune_marginal.py` (`search`, `search_bn`, `search_refine`), `configs/best_marginal.yaml`, `configs/best_marginal_bn.yaml`,
`configs/best_marginal_refine.yaml`, spec v1.3 (R1)

[quay lại dòng trong bảng](#row-c2)

#### C.3

**Tham số của câu hỏi: được quét hoặc chứng minh không ảnh hưởng, không bao giờ được chọn (2026-12-09).**

- (a) *ε [Q]:* kết quả là một đường cong độ hữu ích theo ε, chủ dữ liệu đọc nó tại ε mà chính sách của họ đặt ra.
  - Các điểm nằm trên lưới hình học, vì độ lệch chuẩn nhiễu mỗi ô giảm gần như theo một luỹ thừa của ε (độ dốc log-log từ −0,93 đến −0,62 mỗi lần gấp
    đôi với ε từ 0,25 đến 32; Skellam, lần công bố 1, tính bằng `noise_scales`), nên các tỉ số ε bằng nhau cho các bước nhiễu tương đương; lưới gấp
    đôi từ ε = 1, còn 5 và 10 chỉ được giữ để so với các kết quả trước.
  - Đầu dưới [T]: việc chia đôi dừng ở ε đầu tiên mà val macro-F1 không phân biệt được theo R1 với giá trị đó của cùng bộ phân loại huấn luyện trên
    cùng các hàng tổng hợp nhưng nhãn bị hoán vị (mức ngẫu nhiên được đo, không giả định).
  - Đầu trên [T]: việc gấp đôi dừng ở ε đầu tiên mà kết quả không phân biệt được với bản công bố không nhiễu của cùng nhánh (MGs-nodp với cách mã hoá
    gộp, bản tương ứng của phase 0 với nhánh kia).
  - Khi hai điểm kề nhau khác nhau quá ngưỡng R1, thêm điểm giữa theo trung bình nhân, đến khi mỗi điểm giữa nằm trong một sai số chuẩn của phép nội
    suy, để bước gấp đôi không định hình đường cong.
- (b) *δ [Q, T]:* cơ chế được định nghĩa bằng nhiễu của nó; δ chỉ có mặt khi đổi sang (ε, δ).
  - Nhiễu của mỗi lần chạy vẫn đặt cho (ε, δ = 10⁻⁵) như trước, để các lần chạy so được với kết quả trước, và báo cáo ghi, với cùng nhiễu đó, ε theo δ
    xuống đến mức δ mà các nguồn yêu cầu.
  - Phát hiện: 1/N = 1/88.500 = 1,13×10⁻⁵, nên δ = 10⁻⁵ = 0,885/N, tức là cỡ 1/N. Dwork và Roth (mục 2.3, tr. 18, sau Định nghĩa 2.4, đã đọc) muốn δ
    nhỏ hơn nghịch đảo của mọi đa thức theo cỡ cơ sở dữ liệu và gọi δ cỡ 1/‖x‖₁ là "very dangerous", vì nó cho phép một cơ chế công bố nguyên vẹn bản
    ghi của một vài người; ở đây δ = 10⁻⁵ thuộc đúng cỡ đó, một hạn chế của mọi kết quả đến nay.
  - Yêu cầu này mang tính tiệm cận và không nêu giá trị nào cho một N cố định, nên báo cáo ghi, với cùng nhiễu, đường cong ε theo δ từ 10⁻⁵ xuống đến
    1/N² = 1,28×10⁻¹⁰, phần tử kế tiếp của họ 1/N^k sau phần tử mà nguồn loại trừ (ε tại δ nhỏ hơn suy ra từ cùng công thức, vốn đơn điệu theo δ), và
    luận văn nêu hạn chế này.
- (c) *K [T]:* tổng của K biến Skellam độc lập có phương sai μ/K là biến Skellam có phương sai μ, và tổng các bảng đếm không phụ thuộc cách chia hàng,
  nên các bảng công bố có cùng phân phối với mọi K; kiểm tra bằng unit test ở K = 1, 5, 10 và 20 (bảng không nhiễu khớp từng bit; phương sai của tổng
  nhiễu khớp μ).
  - K chỉ làm đổi số byte, thời gian và giả định về gateway trung thực ở (d), nên không thay đổi trong các lần chạy.
- (d) *Gateway trung thực [Q, T]:* không chọn: ε được báo cáo cho mọi số gateway trung thực h = 1, ..., K (`eps_honest_curve`), và các lần chạy theo
  ngưỡng t ∈ {5, 3, 2} được báo cáo như thiết lập chính sách.
  - T_recon và `num_shares` [T, Q]: Bell và cộng sự (2020, mục 3, Định nghĩa 3.1, tr. 5, đã đọc; thiết lập semi-honest, client bị chiếm từ trước khi
    chạy) yêu cầu không client trung thực nào có từ T_recon láng giềng bị chiếm trở lên, vì các láng giềng đó có thể gộp các phần chia mình giữ để
    dựng lại bí mật của client này;
  - khi mọi client chia sẻ với mọi client khác (đồ thị đầy đủ), điều kiện này đúng với mọi tập client bị chiếm miễn là T_recon lớn hơn số client đó
    (chú thích, tr. 5), và tính liên thông sau khi rời mạng (Định nghĩa 3.2, tr. 6) hiển nhiên đúng.
  - Với K = 5 gateway, `num_shares` = 5 chính là đồ thị đầy đủ đó [T]; các đồ thị thưa của bài báo chỉ tiết kiệm truyền thông, điều không giới hạn 5
    gateway.
  - Khi nhiễu được hiệu chỉnh cho t gateway trung thực thì K − t gateway còn lại có thể thông đồng, nên T_recon ≥ K − t + 1 [T], cho 4 khi t = 2.
  - Server dừng khi một client còn ít hơn T_recon láng giềng gửi phần chia (tr. 5), nên tối đa `num_shares` − T_recon gateway được rời mạng: trong
    miền K − t + 1 ≤ T_recon ≤ `num_shares`, T_recon đánh đổi khả năng chống thông đồng với khả năng chịu rời mạng, một thiết lập chính sách [Q] mà
    báo cáo lập bảng cho mọi giá trị thay vì chọn một.
  - T_recon = 3 trong cấu hình không có căn cứ được ghi lại (commit đầu tiên 252bd55; `SecAggPlusWorkflow` của Flower bắt buộc truyền giá trị này và
    không có mặc định, flwr 1.39.0) và là một hàng của bảng đó.
  - Không giá trị nào trong hai giá trị này làm đổi các bảng tổng (tổng an toàn bằng tổng chính xác: max \|secure − exact\| = 0 trong cả 376 lần chạy
    có ghi đại lượng này), nên không giá trị nào có thể làm đổi một kết quả về độ hữu ích.
- (e) *Dirichlet α, `min_client_size` [T]:* cùng lập luận với (c): tổng không phụ thuộc cách chia (bảng không nhiễu của 5 gateway bằng bảng của một
  nơi giữ duy nhất, kiểm tra ngày 2026-12-08; phù hợp với điều đó, MGs-a0.1-eps5 và MGs-a10-eps5, seed 0, cho cùng test 0,3978 và val 0,4082); chúng
  chỉ có vai trò với CVAE, nằm ngoài thử nghiệm này.
- (f) *Cỡ dữ liệu và cỡ lớp [Q]:* cỡ các lớp trong dữ liệu đã trải từ 1.000 đến 60.000 hàng (gấp 60 lần); hàng train của mọi lớp được lấy mẫu con theo
  các bước 4 lần [T: với tỉ số tín hiệu/nhiễu cố định B_coarse ∝ √n và B_fine ∝ n, nên một bước 4 lần làm B_coarse dự đoán dịch một luỹ thừa của 2 và
  B_fine dịch hai], đến khi kết quả không phân biệt được với mức ngẫu nhiên như ở (a).
- (g) *Quota, cách chia, cỡ tập validation và test [T]:* chúng chỉ phục vụ việc đo; cỡ của chúng quyết định độ chính xác, đi vào sai số chuẩn (C.2
  (d)) và bootstrap ghép cặp của R1, không gây bias. Việc chia theo nguyên capture so với chia theo khối của cùng capture đã được đo: chênh lệch F1
  lớp lớn nhất là 0,004, trong hai lần độ lệch chuẩn seed lớn nhất (0,009) (`split-check`, R.12)

**Bằng chứng:** `models/marginal.py` (`noise_scales`, `eps_honest_curve`), `fl/mg_app.py`, `configs/default.yaml` (`secagg`), `results/runs.csv`
(`sa_max_abs_diff`), `results/summary.csv`, `results/reports/split_check.md`

[quay lại dòng trong bảng](#row-c3)

#### C.4

**Các con số của bộ sinh (2026-12-09).**

- (a) *B_fine và B_coarse [O; lưới T]:* luỹ thừa của 2, vì tỉ số tín hiệu/nhiễu của một ô phụ thuộc n/B trong bảng 1 chiều và n/B² trong bảng 2 chiều,
  nên lưới hình học cho các bước tương đương, và hệ số 2 làm các lưới mịn chia đều lồng vào nhau.
  - B_coarse bắt đầu từ 2 (giá trị nhỏ nhất chia được một thuộc tính); B_fine bắt đầu từ B_coarse (một bin thô là hợp của các bin mịn).
  - Đầu trên: luỹ thừa của 2 nhỏ nhất không nhỏ hơn √(n_max/σ₃) với B_coarse và n_max/σ₁ với B_fine; vượt mức đó thì mọi ô, kể cả của lớp lớn nhất, có
    kỳ vọng đếm nhỏ hơn một độ lệch chuẩn nhiễu;
  - σ_r là độ lệch chuẩn nhiễu mỗi ô của lần công bố r tại ε và ω đó, còn n_max đọc từ lần công bố 1 (tổng theo lớp của bảng có nhiễu của một thuộc
    tính hạng mục, không phụ thuộc B_fine), nên cận này không cần dữ liệu nào khác và không tốn thêm ε.
  - Tại ε = 1, 5, 10 với ba cách chia của O3.1, các cận chưa làm tròn nằm trong khoảng 39 đến 125 (B_coarse) và 944 đến 12.601 (B_fine), nên lưới
    dừng ở 64 hoặc 128 và ở 1.024 đến 16.384; lần công bố 2 đạt một độ lệch chuẩn nhiễu mỗi ô tại √(N/σ₂) = 16,4 với ε = 1 và ω = (0,3; 0,1;
    0,6).
  - Các cận này giả định dữ liệu trải đều và chỉ chặn miền tìm từ phía trên: số liệu O3.1 đã cho thấy ít bin hơn lại thắng ở ε = 10 và 20 (C.1 (6)),
    và chỉ 23 % bin mịn có hàng (C.1 (4)).
  - Kiểm tra biên: nếu giá trị tốt nhất hoặc giá trị được chọn nằm ở một đầu của miền, miền được mở rộng thêm một luỹ thừa của 2, lặp lại đến khi
    không còn nằm ở đầu.
  - Làm mịn: quanh giá trị được chọn, thử B·3/4 và B·3/2 (điểm giữa của hai khoảng kề), rồi chia đôi bước tiếp khi trung bình tốt nhất còn đổi quá một
    sai số chuẩn, để hệ số 2 không quyết định kết quả (làm mịn cục bộ, một hạn chế).
- (b) *Cách chia ω [O; ứng viên T]:* mọi phần đều lớn hơn 0, vì lần công bố nào cũng cần.
  - Ứng viên:
    - cách chia maximin ω_r ∝ m_r/c_r², làm tỉ số tín hiệu/nhiễu của ba lần công bố bằng nhau (m = (37, 666, 37) bảng; c_r là kỳ vọng đếm mỗi ô:
      n_min/B_fine, N/B_coarse², n_min/B_coarse², với tổng theo lớp lấy từ lần công bố 1 như ở (a));
    - lưới đơn hình thô nhất có điểm trong (bước 1/3, điểm (1/3, 1/3, 1/3));
    - và ba cách chia của O3.1, chỉ giữ để so với lựa chọn trước.
  - Sau đó chia đôi bước quanh điểm tốt nhất khi trung bình tốt nhất còn đổi quá một sai số chuẩn.
  - Khi triển khai, ω phải cố định trước lần công bố 1, nên H6 kiểm tra ω tốt nhất có dịch theo n không.
- (c) *Điểm cắt bin thô [T]:* phân vị cùng tần suất của lần công bố 1 có nhiễu: với số bin cố định, bin cùng tần suất làm lớn nhất kỳ vọng đếm của bin
  nhỏ nhất, cùng tiêu chí maximin với (b); là hậu xử lý, không tốn thêm ε.
- (d) *Cấu trúc [O]:* cây bậc 1, bậc 2, cây theo lớp và bản đồ theo lớp vào cùng một lần tìm theo C.2 (d). Bỏ `rare_limit` (5.000
  hàng) và `bins_rare`: số bin thô của một lớp theo cận ở (a) với tổng n_c của lớp đó lấy từ lần công bố 1, như thêm một ứng
  viên.
- (e) *Gốc [O]:* {thuộc tính đầu, thuộc tính có tổng MI có nhiễu lớn nhất}; với bảng chính xác, mọi gốc cho cùng phân phối (tính chất của mô hình
  cây), nên gốc chỉ có ảnh hưởng thông qua nhiễu.
- (f) *Pseudo-count α [O]:* lưới hình học từ 1 theo các bước 10 lần về hai phía, mở rộng bằng kiểm tra biên và làm mịn bằng cách chia đôi bước log khi
  trung bình tốt nhất còn đổi quá một sai số chuẩn, để cả điểm bắt đầu lẫn hệ số không quyết định kết quả (cục bộ, một hạn chế); khi hoà, chọn α lớn
  hơn (làm trơn mạnh hơn, C.2 (d)).
- (g) *Hằng số tính toán [T]:* số 10⁻³ cộng vào MI và vào trọng số trong bin, 10⁻⁹ và 10⁻¹², 50 vòng IPF, dung sai chia đôi và lưới
  bậc RDP được kiểm tra bằng cách đổi mỗi hằng số 100 lần lên và xuống: cây, các bảng và ε không được đổi ở chữ số nào được báo
  cáo;
- lưới bậc RDP nào cũng cho một cận trên hợp lệ và lưới mịn hơn chỉ làm ε nhỏ đi, kiểm tra với mọi bậc nguyên từ 2 đến 2.048.
- (h) *Lấy mẫu trong một bin mịn [T]:* cả 13 cột số đều là số nguyên (C.6 (e)), và khi chỉ biết bin thì phân phối có entropy cực đại là phân phối đều
  trên các số nguyên của bin; cách lấy đều trên thang log hiện tại được chạy làm phép kiểm tra.
- (i) *Giả thuyết nêu trước khi chạy:*
  - H1 B_coarse được chọn không giảm khi ε tăng (mô hình nhiễu; ước lượng điểm 3 seed của O3.1 đã đi ngược lại, C.1 (6));
  - H2 như vậy với B_fine;
  - H3 cách chia maximin nằm trong một sai số chuẩn của cách chia tốt nhất;
  - H4 khi lấy mẫu con hàng train (C.3 (f)) các số bin được chọn giảm xuống, B_coarse một luỹ thừa của 2 và B_fine hai cho mỗi bước 4 lần;
  - H5 sự đảo chiều ở ε cao là do hàng validation của NORMAL và BCF lấy từ các capture khác: khi các hàng đó được rút lại theo khối của cùng capture
    (quy trình của `split-check`, R.12) và chỉ thay đổi B_coarse, B_coarse được chọn tăng theo ε;
  - H6 ω tốt nhất không dịch theo n quá một sai số chuẩn (cần để cố định ω trước lần công bố 1);
  - H7 quy tắc lấy mỗi B ở cận của (a) và ω maximin, tính chỉ từ lần công bố 1, nằm trong một sai số chuẩn của cấu hình được
    chọn.
  - Giả thuyết nào số liệu không ủng hộ thì báo cáo đúng như vậy, và sự đảo chiều nào chưa giải thích được thì báo cáo là chưa giải thích được

**Bằng chứng:** `models/marginal.py`, `models/marginal_bn.py`, `tune_marginal.py`, `configs/best_marginal.yaml`

[quay lại dòng trong bảng](#row-c4)

#### C.5

**Bộ phân loại, hàng tổng hợp, chọn liên kết và các nhánh (2026-12-09).**

- (a) *Thiết lập RF [O]:* số cây gấp đôi từ 1; `max_features` theo luỹ thừa của 2 từ 1 (biến chia ngẫu nhiên) đến d, số cột đầu vào của nhánh (mọi
  cột, tức là bagging); `min_samples_leaf` theo luỹ thừa của 2 từ 1 (cây mọc hết), mở rộng bằng kiểm tra biên; độ sâu để không giới hạn vì lá có ít
  nhất m hàng đã chặn cây ở tối đa n/m lá, nên đó không phải một núm chỉnh thứ hai.
  - Chọn bằng lỗi out-of-bag trên các hàng tổng hợp theo C.2 (d) (khi hoà: ít cây hơn, lá lớn hơn); không dùng hàng thật nào, nên không tốn ε và hợp
    giao thức (chủ dữ liệu tinh chỉnh IDS của mình trên những gì mình có).
  - Chạy trước trên các cấu hình hiện tại (MGs-eps1, MGr-eps5, MGs-eps10); sau khi chọn, các thiết lập được tinh chỉnh lại trên cấu hình mỗi nhánh đã
    chọn, và nếu chúng đổi, việc chọn được làm lại một lần với thiết lập mới (có báo cáo).
- (b) *Số hàng tổng hợp mỗi lớp [O]:* tăng gấp đôi đến khi lỗi out-of-bag của RF trên các hàng tổng hợp ngừng giảm quá một sai số chuẩn, chọn theo C.2
  (d); không dùng hàng thật.
- (c) *Các lớp cân bằng [T]:* tập test cân bằng và macro-F1 coi các lớp ngang nhau, nên prior huấn luyện cân bằng khớp với prior của phép
  đo.
- (d) *Hàm đánh giá [T]:* val macro-F1 của RF huấn luyện trên các hàng tổng hợp: cùng thước đo với quyết định trên test (R1), đo trên các hàng tách
  rời khỏi train.
- (e) *Chọn liên kết [T]:* tập validation được chia cho các gateway theo cùng quy trình chia tập train; với mỗi ứng viên, mỗi gateway gửi ma trận nhầm
  lẫn của mình, vốn cộng được, nên tổng không nhiễu đúng bằng ma trận của tập validation gộp; nhiễu trên các ma trận được đặt sao cho độ lệch chuẩn nó
  gây ra trên macro-F1 nhỏ hơn một sai số chuẩn.
  - Báo cáo ghi ε của việc chọn trên các hàng validation (tách rời khỏi train, nên hợp thành song song) và, với các hàng train, phép hợp thành theo số
    ứng viên, vì mỗi ứng viên cần các lần công bố riêng: ε báo cáo đến nay chưa tính lần tìm.
  - Đã đọc các cận về chọn riêng tư: Liu và Talwar (mục 3.2, Định lý 3.2) chứng minh rằng khi mỗi lần chạy là ε₁-DP và việc tìm dừng sau mỗi lần chạy
    với một xác suất cố định γ, thì trả về lần chạy tốt nhất là 3ε₁-DP;
  - Papernot và Steinke (mục 3.4) cho các cận Rényi-DP khi số lần chạy được rút từ phân phối nhị thức âm cắt cụt (Định lý 2; (2 + η)ε với DP thuần ở
    Hệ quả 3, trường hợp hình học η = 1 cho đúng 3ε của Liu và Talwar) hoặc từ phân phối Poisson (Định lý 6).
  - Các cận này chỉ đúng khi chạy lặp một bộ sinh ứng viên ngẫu nhiên với số lần chạy ngẫu nhiên, không áp dụng cho kiểm tra biên và làm mịn ở C.4,
    vốn chọn ứng viên kế tiếp dựa trên kết quả trước;
  - vì vậy nhánh liên kết báo cáo phép hợp thành RDP trên mọi ứng viên nó đã chạy (Mironov, Mệnh đề 1, quy tắc mà luận văn đã dùng cho ba lần công bố,
    trong đó các lần sau cũng phụ thuộc các lần trước).
- (f) *Các nhánh:* cách mã hoá {gộp như hiện nay, phase 0 (C.6)} × cách chọn {trên tập validation gộp như hiện nay, liên kết (e), quy tắc của C.4 H7
  tính từ lần công bố 1 không cần tìm}; mọi nhánh được giải mã về đơn vị gốc với đầy đủ danh sách hạng mục và chấm bằng cùng quy tắc RF trên cùng các
  hàng thật.
- (g) *Test một lần:* cấu hình mỗi nhánh đã chọn được chạy một lần trên test với 18 seed; chênh lệch giữa các nhánh được đánh giá bằng R1 của spec
  v1.3 (bootstrap ghép cặp, độ lệch chuẩn seed)

**Bằng chứng:** `eval/utility.py` (`make_classifier`), `configs/default.yaml` (`eval`, `tune`), `tune_marginal.py`

[quay lại dòng trong bảng](#row-c5)

#### C.6

**Phase 0: mã hoá không dùng thống kê nào của dữ liệu (2026-12-09).**

- (a) *Miền giá trị số [S]:* lấy từ độ rộng trường trong các đặc tả; dữ liệu chỉ dùng để kiểm tra.
  - Các cột thời gian (`time_delta`, `irtt`, `time_since_first`) là hiệu của các mốc thời gian 64 bit tính bằng tick 10⁻⁶ s, nên ±(2⁶⁴ − 1) tick
    (pcapng, draft-ietf-opsawg-pcapng-06, mục 4.2 và 4.3; `if_tsresol` = 6 trong cả 362 file capture, đều là pcapng với một interface mỗi file,
    LinkType 1, SnapLen 262.144, kiểm tra ngày 2026-12-08); `frame_length` 0 đến 2³² − 1 (Original Packet Length, mục 4.3);
  - `tcp_segment_len` 0 đến 65.495 (RFC 791 mục 3.1, Total Length 16 bit với header ít nhất 20 byte; RFC 9293 mục 3.1, Data Offset ít nhất 5);
    `calculated_window_size` 0 đến 65.535 × 2¹⁴ (RFC 9293 mục 3.1; RFC 7323 mục 2.3, shift tối đa 14; Wireshark dịch window theo hệ số scale và chặn
    shift ở 14, `packet-tcp.c`); `keep_alive` 0 đến 65.535 s (MQTT 3.1.1 và 5.0 mục 3.1.2.10);
  - độ dài user name, password, will topic, will message và topic 0 đến 65.535 (mục 1.5.3 và 3.1.3.2 đến 3.1.3.5; MQTT 5.0 mục 1.5.4 và 1.5.6, cùng
    trường độ dài hai byte; MQTT 3.1.1 mục 4.7.3 yêu cầu tên topic có ít nhất một ký tự, nhưng MQTT 5.0 mục 3.3.2.3.4 cho phép tên topic dài 0 khi có
    topic alias, nên miền hợp bắt đầu từ 0);
  - `msg_len` 0 đến 268.435.455 (mục 2.2.3; MQTT 5.0 mục 1.5.5, tối đa bốn byte).
  - Giá trị sinh ra được cắt về các miền này, không bao giờ về min và max thô.
- (b) *Thang [T]:* log(1 + x), và sign(x)·log(1 + \|x\|) với các cột thời gian có dấu.
  - Giá trị 0 và một đơn vị phải rơi vào hai bin khác nhau (payload 0 là một gói ACK thuần, hiệu thời gian 0 là cùng một tick);
  - với bin đều, điều này cần log₂(1 + U) bin trên thang log (16 với trường 16 bit, 64 với thời gian 64 bit, 128 với miền có dấu), U bin trên thang
    tuyến tính (65.495 đến 1,8×10¹⁹, vượt mọi cận nhiễu của C.4 (a)) và √U bin trên thang căn bậc hai (256 với trường 16 bit nhưng 4,3×10⁹ với thời
    gian 64 bit), nên thang log là thang duy nhất trong ba thang hợp với mọi cột;
  - các bin mịn chia đều trên thang này trên miền công khai.
- (c) *Hạng mục [S]:*
  - liệt kê đầy đủ theo hợp của MQTT 3.1.1 và 5.0, để phủ cả hai phiên bản: loại gói điều khiển 1 đến 14 (MQTT 3.1.1 mục 2.2.1) và 15 (AUTH, MQTT 5.0
    mục 2.1.2, Bảng 2-1);
  - QoS và Will QoS {0, 1, 2} (giá trị 3 bị cấm: 3.1.1 mục 3.3.1.2 và 3.1.2.6, 5.0 mục 3.1.2.6);
  - requested QoS {0, 1, 2} (3.1.1 mục 3.8.3: giá trị khác 0, 1 hoặc 2 làm gói SUBSCRIBE dị dạng; 5.0 mục 3.8.3.1: giá trị 3 là lỗi giao
    thức);
  - protocol {TCP, MQTT} theo phạm vi;
  - OTHER cho giá trị nằm ngoài đặc tả (gói dị dạng).
- (d) *Cờ is_na [S]:*
  - theo ngữ nghĩa giao thức: trường chỉ có trong CONNECT, chỉ có khi một cờ của CONNECT bật (user name mục 3.1.2.8, password 3.1.2.9, will topic và
    message 3.1.2.5), chỉ có trong PUBLISH, hoặc có trong mọi gói MQTT;
  - `irtt` chỉ có khi capture chứa gói SYN của kết nối: Wireshark đo nó từ gói SYN không có ACK gần nhất đến gói đầu tiên sau đó có ACK bật và SYN
    tắt, và để trống khi không bắt được SYN nào (`tcp.analysis.initial_rtt` trong `packet-tcp.c`, đã đọc);
  - `time_since_first` đếm từ gói đầu tiên của cuộc hội thoại TCP, nên không phụ thuộc lúc bắt đầu capture;
  - dự kiến ra đúng 12 cờ như hiện nay, code sẽ kiểm tra.
- (e) *Cờ số nguyên [S]:* độ dài là số octet nguyên và thời gian là số tick nguyên, nên cả 13 cột số đều là số nguyên.
- (f) *Tập thuộc tính [S]:*
  - 33 cột trong các file CSV tác giả đã công bố (theo cài đặt export của họ; trường TShark của từng cột được liệt kê trong
    `tools/extract_normal_pcap.py` và được `check-extraction` kiểm tra), trừ ba loại cột được định nghĩa theo trường, không theo dữ liệu: (i) các
    trường đặt gói tin vào một vị trí trong file capture hay trong phiên của công cụ, khiến cùng một gói nhận giá trị khác ở capture khác, và phần tóm
    tắt dạng văn bản tự do:
    - `frame.number`,
    - `frame.time_epoch`,
    - `frame.time_relative` (tính từ gói đầu tiên của file),
    - `tcp.stream` (chỉ số công cụ gán cho mỗi cuộc hội thoại TCP của file) và `_ws.col.info` (văn bản ghép từ các trường khác);
  - (ii) địa chỉ host `_ws.col.Source`, vốn định danh một thiết bị chứ không mô tả lưu lượng của nó (bản export không có cột cổng hay cột đích; bộ lọc
    hiển thị chỉ giữ các gói gửi đến broker);
  - (iii) cột đứng trước trong hai cột của cùng một trường TShark được export hai lần, `frame.len` và `mqtt.conflag.cleansess` (dữ liệu đã hài hoà giữ
    các tiêu đề sau, `frame_length_on_wire_2` và `clean_session_flag_2`; sửa ngày 2026-12-09, C.7 (a)).
  - Còn lại 25 cột, đúng các cột hiện nay; cùng 12 cờ is_na dự kiến từ (d), nhánh phase 0 có đúng 37 thuộc tính như hiện nay.
  - Kiểu của mỗi cột theo đặc tả của nó: độ dài, thời gian, window và keep-alive là số đếm (13 cột số); các cờ TCP và các bit cờ MQTT là bit đơn (7
    cột nhị phân); loại gói, ba trường QoS và protocol là các phép liệt kê (5 cột hạng mục).
  - `time_since_first` không bị (i) loại vì nó đếm từ gói đầu tiên của cuộc hội thoại TCP (xem (d)), còn `time_delta` đếm từ gói trước đó được bộ
    lọc hiển thị giữ lại, bộ lọc này giống nhau ở mọi capture; vì vậy quyết định G2 dựa trên dữ liệu (C.1 (1)) và quy tắc công khai cho cùng kết
    quả.
  - Code áp dụng quy tắc lên tên các cột và dừng nếu nó cho một tập khác 25 cột này.
  - Khi một trường xuất hiện nhiều lần trong một gói, dùng lần xuất hiện đầu tiên [T]: bản export Normal chỉ giữ lần đó (`-E occurrence=f`), nên đó là
    giá trị duy nhất hai nguồn cùng có; nó ảnh hưởng tối đa 1,5769 % ô Attack của một cột (`configs/feature_decisions.yaml`), và export mọi lần xuất
    hiện sẽ cần trích xuất lại, nằm ngoài thiết kế này.
- (g) *Không dùng:* một lần công bố DP R0 cho miền giá trị, vì phần ngân sách, lưới và các mức phân vị của nó sẽ là những con số mới không có nguồn.
- (h) *Phạm vi:* chỉ TCP/IP và MQTT (MQTT 3.1.1 và 5.0). Mọi nguồn của (a) đến (f) đều đã được đọc nguyên văn; MQTT 3.1.1 mục 3.8.3 và 4.7.3, MQTT 5.0
  và `packet-tcp.c` của Wireshark được đọc ngày 2026-12-09.
- (i) *Hạn chế còn lại:* giả định nhãn có ở gateway, một bộ dữ liệu, nhiễu có seed, mô phỏng trên một máy, người nghiên cứu đã thấy dữ liệu và các kết
  quả trước.
- (j) *Chi phí:* một lần chạy (fit, lấy mẫu, RF, validation) mất 2,1 s (B_fine 64), 2,1 s (1.024), 3,4 s (8.192) và 1,9 s (B_coarse 128) trên máy này;
  code đếm số lần chạy của toàn bộ thiết kế trước khi bắt đầu, và con số đó được đưa người dùng duyệt

**Bằng chứng:** `data/preprocess.py`, `models/generate.py`, `results/manifests/feature_schema_6class.json`, `configs/feature_decisions.yaml`,
`tools/extract_normal_pcap.py` (chỉ đọc), 362 file capture (chỉ đọc)

[quay lại dòng trong bảng](#row-c6)

#### C.7

**Hiện thực C.2 đến C.6, quyết định trước khi chạy phần chọn (2026-12-09).**

- (a) *Sửa C.6 (f) (iii) [S]:* dữ liệu đã hài hoà giữ tiêu đề sau của mỗi trường được export hai lần (`frame_length_on_wire_2`,
  `clean_session_flag_2`), nên (iii) bỏ cột đứng trước; C.6 đã được sửa.
  - Mọi bước có chạy cấu hình đều áp quy tắc lên danh sách trường của tác giả trước và dừng nếu kết quả khác 25 cột của
    `configs/feature_decisions.yaml` hoặc khác thứ tự trong CSV (`check_attribute_rule`: 33 cột, 5 cột bỏ theo (i), 1 theo (ii), 2 theo (iii), giữ 25,
    12 cờ, 37 thuộc tính).
  - Phase 0 xếp thuộc tính như mã hoá gộp (số, nhị phân, cờ, danh mục, mỗi nhóm theo thứ tự CSV), nên gốc "thuộc tính đầu tiên" của C.4 (e) là cùng
    một thuộc tính ở cả hai nhánh.
- (b) *Biểu diễn đo M [S, T]:* 66 cột của `data/phase0.py`: 13 giá trị số theo đơn vị của chúng (0 khi vắng), 7 trường nhị phân, 12 cờ và mã one-hot
  trên đủ các bảng liệt kê (17 + 5 + 5 + 5 + 2).
  - Phase 0 được giải mã bằng một lần rút đều trên các số nguyên của bin mịn (C.4 (h));
  - mã hoá gộp bằng cùng cách rút trên các số nguyên của khoảng thô ứng với bin đã chuẩn hoá (bin không chứa số nguyên nào lấy trung điểm đã làm
    tròn), cắt về min và max thô của train, danh mục chết được thay bằng một lần rút đều trên các danh mục còn sống, như `postprocess` làm: nhánh gộp
    giữ các thống kê gộp của nó, đó chính là điều phép so sánh đo.
- (c) *Tìm kiếm theo toạ độ [C]:* từ cấu hình của quy tắc H7, tính bằng trung bình qua 18 seed của cỡ lớp đọc từ Release 1, các toạ độ được tìm từng
  cái một với các toạ độ khác giữ nguyên, theo thứ tự B_coarse, B_fine, ω, cấu trúc, gộp ước lượng, gốc, α (`PARAMS`), và vòng được lặp đến khi không
  toạ độ nào đổi.
  - Bin đi trước vì ứng viên maximin của ω được tính từ chúng; thứ tự là một quy ước viết ngay bây giờ, và lựa chọn lấy-tốt-nhất cùng quy tắc được báo
    cáo bên cạnh cấu hình đã chọn (C.2 (d)); tìm theo toạ độ có thể dừng ở một cực trị cục bộ (một giới hạn).
  - Gộp ước lượng và gốc chỉ được tìm cho cây (các cấu trúc khác không có hai tuỳ chọn này) và không bao giờ khi không có nhiễu (với bảng chính xác
    chúng không đổi gì, C.4 (e)).
- (d) *Mức chặn [T]:* tối đa 3 vòng cho một lần tìm theo toạ độ (`CYCLES`), 8 lần mở rộng hoặc chia đôi cho một khoảng (`GUARD`), 2²⁰ dòng sinh mỗi
  lớp trong lần tìm của C.8, 2¹⁴ cây và lá tối đa bằng nửa số dòng trong lần tìm của rừng (lá lớn hơn nửa số dòng khiến cây không tách được lần nào),
  và 8 lần nhân đôi số mẫu bootstrap (từ 1.000 khi chốt B, từ B đã chốt trong một phép so sánh).
  - Chúng chặn khối tính toán và không quyết định giá trị nào trừ khi bị chạm tới; mọi mức chặn bị chạm được báo cáo cùng lần tìm của nó (guard hits,
    `cycle_cap_reached`, `caps`), và một kết quả đã chạm mức chặn được đọc là "ít nhất" hoặc "chưa hội tụ".
- (e) *Tinh chỉnh [T]:* luôn quanh giá trị đã chọn (lựa chọn theo quy tắc một sai số chuẩn), như C.4 (a) nói, cả với ω, chỗ C.4 (b) viết "điểm tốt
  nhất": lần tìm trả về điểm đã chọn, nên tinh chỉnh ở đó.
  - Bước đầu bằng nửa bước lưới: B ở trung điểm số học của các giá trị lưới kề bên (B·3/4 và B·3/2 giữa các luỹ thừa của 2), làm tròn thành số nguyên,
    đến khi không còn trung điểm nguyên nào; ω ở các điểm láng giềng trên simplex với h = 1/6, nửa bước lưới 1/3 (một phần chia nhường h cho phần
    khác; điểm có phần chia bằng hoặc dưới 0 bị bỏ); α ở 10^±0,5 lần giá trị đã chọn, nửa bậc thập phân.
  - Mỗi lần chia đôi tiếp tục khi trung bình tốt nhất tăng hơn một sai số chuẩn. Cách chia của cấu hình khởi đầu vẫn nằm trong các ứng viên của ω.
- (f) *Sai số chuẩn và số mẫu lại [T, C]:* SE² = s²/S + SE_boot², với s là độ lệch chuẩn theo seed (mẫu số S − 1) và SE_boot là độ lệch chuẩn qua các
  mẫu lại của macro-F1 trung bình theo seed, cộng như hai phương sai độc lập; bootstrap được phân tầng (mỗi lớp giữ cỡ của nó), như các khoảng của
  nghiên cứu.
  - B nhân đôi từ 1.000 đến khi sai số chuẩn và hai đầu 2,5 % và 97,5 % của phân phối bootstrap, làm tròn ở chữ số có nghĩa đầu tiên của sai số chuẩn,
    thôi thay đổi;
  - B được chốt một lần cho mỗi tập, trên cấu hình được chấm đầu tiên, rồi dùng cho mọi cấu hình, để tất cả dùng chung các mẫu lại (C.2 (d)); mỗi phép
    so sánh R1 lại nhân đôi B đến khi hai đầu khoảng của chính nó thôi thay đổi ở chữ số có nghĩa đầu tiên của sai số chuẩn của nó, nên mỗi khoảng đều
    đạt C.2 (f).
  - Ở cách nhìn khối của H5 mỗi seed có dòng validation riêng và mẫu lại riêng, dùng chung cho mọi cấu hình.
- (g) *Độ mạnh và các mức [C]:* mỗi phép so sánh trên test báo R1 ở mức 5 %, cùng quyết định ở 1 % và 10 %, và độ mạnh của kiểm định t cặp hai phía
  cho hiệu ứng chuẩn hoá đo được; báo cáo cũng cho độ mạnh với hiệu ứng bằng một độ lệch chuẩn seed khi có 18 seed và số seed cần cho 0,8 và 0,9 (code
  tái tạo C.2 (e): 0,807, 0,781, 0,514 và 0,117 cho 18, 17, 10 và 3 seed; 18 và 24 seed).
- (h) *Quy tắc H7 [T]:* cách chia maximin của C.4 (b) cần số đếm kỳ vọng c_r, tức cần cỡ lớp mà chỉ Release 1 cho, nên không thể chốt ω₁ trước
  Release 1.
  - Vì vậy quy tắc đi tuần tự.
  - Release 1 dùng nhiễu của cách chia đều ω₁ = 1/3, điểm trong của lưới thô nhất ở C.4 (b), phần chia duy nhất không ưu ái lần công bố nào; nó được
    làm thành hai phần, hợp lại như một lần công bố 37 bảng: trước là 24 bảng cờ và danh mục, từ đó đọc cỡ lớp, sau là 13 bảng số ở B_fine = n̂_max/σ₁
    làm tròn lên luỹ thừa của 2, chặn trên của C.4 (a).
  - Cỡ lớp n̂ kết hợp tổng theo lớp của 24 bảng có nhiễu với trọng số tỉ lệ nghịch với phương sai nhiễu của chúng (μ₁ nhân số giá trị của thuộc tính),
    cách kết hợp không chệch có phương sai nhỏ nhất của các ước lượng độc lập, cắt tại 0.
  - Phần ngân sách còn lại chia cho Release 2 và 3 theo tỉ lệ ω₂/ω₃ = (m₂/m₃)(n_min/N)², cách chia maximin giới hạn trên hai lần công bố này, không
    phụ thuộc B_coarse, rồi co giãn để ε hợp thành bằng mục tiêu; B_coarse = min(√(n̂_max/σ₃) làm tròn lên luỹ thừa của 2, B_fine). Mỗi seed tính quy
    tắc từ Release 1 của chính nó.
  - Nhánh quy tắc dùng cây với thuộc tính đầu tiên làm gốc, không gộp ước lượng và α = 1, điểm đầu của lưới ở C.4 (f), và được kiểm ở α = 0,1 và 10
    tại mọi điểm của lưới.
- (i) *Class maps [T]:* trong cấu trúc `class_maps` lớp c có min(B_fine, √(n̂_c/σ₃) làm tròn lên luỹ thừa của 2) bin thô, với n̂_c từ Release 1, thay
  cho `rare_limit` và `bins_rare` (C.4 (d)); các cấu trúc khác giữ một B_coarse cho mọi lớp.
- (j) *Chọn kiểu liên kết [T]:* nhiễu được hiệu chỉnh một lần cho mỗi lần tìm, trên cấu hình khởi đầu của nó, và giữ cho cả lần tìm: μ lớn nhất thoả
  √(μ‖∇F1‖²/S) ≤ SE, cả hai chỉ tính trên các ma trận đã công bố.
  - Nó bắt đầu từ chặn Popoviciu (độ lệch chuẩn của một điểm số trong [0, 1] không quá 0,5) với gradient lớn nhất mà một ma trận có cỡ lớp công khai
    có thể có, chuyển sang μ = S·SE²/‖∇F1‖² ở mỗi lần công bố, và dừng khi điều kiện đúng với dư không tới hệ số 2 (bước của các lưới hình học ở C.4),
    với khoảng kẹp của C.8 (i);
  - khi chạm mức chặn, hoặc khi sai số chuẩn bằng 0 (mọi seed và mọi mẫu lại cho cùng một điểm, như với một bộ phân loại hằng, nên không μ dương nào
    thoả được), nó dừng ở μ lớn nhất đã thoả, hoặc ở μ của chặn Popoviciu nếu chưa μ nào thoả, không bao giờ ở μ = 0, và lần tìm được báo là chưa hiệu
    chỉnh được (`calibrated`).
  - Sai số chuẩn của nhánh này chỉ dùng ma trận đã công bố: phương sai theo seed trừ phương sai nhiễu đã biết (phương pháp delta tại ma trận đã công
    bố, μ‖∇F1‖²), và một bootstrap tham số của mỗi ma trận đã công bố (đa thức trong mỗi lớp thật, cỡ lớp công khai).
  - Ma trận của các gateway được mô phỏng bằng ma trận gộp cộng Skellam(μ) ở mỗi ô, cùng phân phối với tổng của K gateway mỗi gateway cộng
    Skellam(μ/K) (C.3 (c)); ô âm được đặt về 0 sau khi cộng (hậu xử lý).
  - ε của các dòng validation hợp thành bằng RDP mọi lần công bố khi hiệu chỉnh (mỗi μ khác nhau một lần, mỗi lần 18 ma trận) và 18 ma trận của mọi
    cấu hình khác trong lần tìm; một dòng validation cộng 1 vào một ô của mỗi ma trận.
  - ε huấn luyện của một lần tìm hợp thành mọi lần fit khác nhau (các biến thể chỉ khác α, gộp ước lượng hoặc gốc dùng lại một lần fit), cho cả 18
    seed và cho một seed.
- (k) *Rừng [O, T]:* macro-F1 out-of-bag trên dòng sinh với SE = độ lệch chuẩn theo seed/√18 (dòng out-of-bag là dòng sinh riêng của mỗi seed, nên
  không có dòng chung để bootstrap); các toạ độ n_trees, max_features, min_leaf (`RF_PARAMS`; số dòng sinh mỗi lớp chuyển sang lần tìm chính, C.8),
  lặp vòng như (c); hoà thì chọn ít cây hơn, ít biến tách hơn và lá lớn hơn.
  - Lưới là lưới của C.5 (a), các luỹ thừa của 2, nhưng điểm dừng là kiểm tra biên của C.4 (a) với quy tắc áp trên mọi giá trị đã xét, không phải lần
    nhân đôi đầu tiên không nâng điểm quá một SE: một lần kiểm tra mã trên 3 seed với ít dòng (không phải kết quả) cho thấy điểm dừng đó kết thúc ở
    một hoặc hai dòng mỗi lớp và một cây, vì điểm out-of-bag của quá ít dòng có SE lớn, và phần chọn lặp lại với rừng đó rơi về một bộ phân loại
    hằng.
  - Số cây lấy mọi luỹ thừa của 2 từ 1 đến hai lần giá trị hiện tại, tất cả từ một rừng huấn luyện tiếp (warm start) cho mỗi seed (phép nhân đôi từ 1
    của C.5 (a) với giá một lần chạy), đầu trên của chúng được mở rộng như C.8 (h);
  - min_leaf lấy luỹ thừa của 2 gần giá trị hiện tại nhất theo thang log (hoà thì lấy giá trị lớn) và hai giá trị kề bên; một miền được mở rộng thêm
    một luỹ thừa của 2 ở mỗi đầu có giá trị tốt nhất hoặc giá trị được chọn, lặp lại đến khi không giá trị nào nằm ở đầu, tới các mức chặn ở (d);
  - max_features lấy 1, 2, 4, ..., 64 và d = 66, số cột của M. Một điểm của lưới dùng thiết lập đã chỉnh trên cấu hình hiện tại gần nhất theo thang
    log của ε (hoà thì lấy ε lớn hơn).
  - Sau phần chọn ở mỗi điểm, rừng được chỉnh lại trên lựa chọn của mỗi nhánh; nhánh nào có thiết lập đổi thì lặp lại phần chọn của nó một lần với
    thiết lập mới (C.5 (a)), nhánh liên kết hiệu chỉnh lại nhiễu và tính các lần công bố của cả hai lượt; cả hai lượt được báo cáo, và sau đó mỗi
    nhánh dùng rừng của riêng nó ở các điểm dừng, trên test và trong các phép so sánh.
- (l) *Lưới ε:* như C.3 (a); ở mỗi điểm mọi nhánh của cả hai mã hoá đều được xét, lưới mở rộng khi còn nhánh nào chưa tới điểm dừng, và trung điểm
  chạy tối đa 8 lượt (mức chặn ở (d)).
- (m) *Kiểm tra:*
  - các hằng số của C.4 (g) được dịch tại lựa chọn trung tâm của mỗi mã hoá gần ε = 5 nhất, lên và xuống 100 lần, trừ 50 vòng lặp raking, dịch ×100 và
    /10 vì 50/100 dưới một vòng;
  - hằng số của phần fit phải giữ nguyên bảng, cây và ε;
  - hằng số của bộ lấy mẫu (`FINE_PSEUDO`, `IPF_PSEUDO`, `IPF_FLOOR`, `IPF_ITERS`, `FUSED_ALPHA`) không thể đổi một lần công bố (unit test) và được
    xét bằng R1 trên validation so với lần chạy chưa dịch.
  - Cách rút số nguyên được so với cách rút trên thang log trước đây (C.4 (h)) cho mọi nhánh ở 1, 5 và 10.
  - Đường cong δ của C.3 (b) lấy 10⁻⁵, 10⁻⁶, ..., 10⁻¹⁰ và 1/N² với N là số dòng train (1/N lớn hơn 10⁻⁵ nên bị bỏ).
  - Lưới bậc RDP cho cùng ε như mọi bậc nguyên từ 2 đến 2.048 ở ε = 0,25, 1 và 10 với cách chia đều (chênh lệch 0, tính ngày 2026-12-09); một unit
    test giữ chênh lệch dưới 10⁻³ ε.
- (n) *Thực thi:* `python -m ppfeddata.cli mg-select --stage {plan, measure, rf, pilot, select, hyp-n, hyp-block, test, checks, report}`; `plan`,
  `measure` và `report` chạy không cần duyệt, mọi bước khác từ chối chạy nếu thiếu `--approve`.
  - Cache, trạng thái và nhật ký `run.log` nằm trong `<work_dir>/mg_select/` (git bỏ qua); mọi lần đánh giá được lưu cache và trạng thái được lưu sau
    mỗi bước, nên một bước bị dừng giữa chừng sẽ chạy tiếp khi gọi lại đúng lệnh đó; đầu ra là `results/mg_select.json` và
    `results/reports/mg_select.md`.
- (o) *Chi phí, đo trước khi duyệt:* trung vị 42,9 s cho một cấu hình ở 14.750 dòng sinh mỗi lớp với rừng của nghiên cứu (C.8; 18 seed, 4 worker × 4
  job rừng; 8 cấu hình ở các góc của lưới, `mg-select --stage measure`; 18,7 s ở 5.000 dòng của nghiên cứu trước C.8).
  - Sau giai đoạn rừng (`rf`, 2026-12-09, 74 lần chạy rừng, không chạm mức chặn nào: 256 cây, 8 biến tách và lá 2 dòng ở ε 1; 512, 16 và 4 ở ε 5;
    1.024, 8 và 2 ở ε 10), các góc được đo lại với rừng mà các lần tìm ở mỗi ε dùng: 83,1 s ở ε 1 và 251,8 s ở ε 5 (chỉ 2 trong 4 tiến trình seed vừa
    bộ nhớ còn trống);
  - rừng của ε 10 cần 9,55 GB theo cận trên của C.8 (d) ở 14.750 dòng, quá ngân sách 7,77 GB, nên không chạy, và các giai đoạn ở ε 10 đã chờ quyết
    định (quyết ở C.9: rừng huấn luyện theo đợt).
  - Với rừng theo đợt của C.9, giai đoạn rừng chọn đúng các cấu hình cũ, và mười góc, đo lại với đủ 4 tiến trình seed (2026-12-09), mất trung vị 72,4
    s ở ε 1, 204,5 s ở ε 5 và 246,9 s ở ε 10.
  - `mg-select --stage plan` đếm, cho mỗi điểm của lưới và cả hai mã hoá, ít nhất 120 đến 134 cấu hình và nhiều nhất 5.368 đến 5.608 (các mức chặn ở
    (d)), tức 2,4 đến 2,5 giờ và 108,0 đến 109,9 giờ cho ε đến 2, 7,3 giờ và 313,1 giờ cho ε 4 và 5, và 8,9 đến 9,2 giờ và 379,6 đến 384,6 giờ cho ε
    từ 8 trở lên;
  - lưới có ít nhất bốn điểm, và một lần tìm của rừng tốn ít nhất 11 lần chạy khi bắt đầu từ thiết lập của nghiên cứu, 9 khi bắt đầu từ thiết lập đã
    nằm trên lưới (lần chỉnh lại), nhiều nhất 108.
  - Số thật chỉ biết sau khi chạy, nên điểm ε = 1 (`pilot`) chạy trước và phần còn lại được ước tính từ nó trước khi được duyệt.
- (p) *Đã thấy trước phần chọn [giới hạn]:* code đã được kiểm từ đầu đến cuối với 3 seed, 300 dòng mỗi lớp và 20 cây, và `measure` đã in macro-F1
  validation của các cấu hình của nó (8 với rừng của nghiên cứu, 8 với các rừng của giai đoạn `rf`); cả hai đều không phải kết quả và không vào báo
  cáo, và người nghiên cứu đã thấy cả hai (như ở C.2 (c))

**Bằng chứng:** `mg_select.py`, `data/phase0.py`, `models/marginal.py` (các hằng số có tên, `class_totals`, `fit_codes` với `scales` và
`fine_tables`), `models/marginal_bn.py`, `cli.py` (`mg-select`), `tests/test_phase0.py`, `tests/test_mg_select.py`

[quay lại dòng trong bảng](#row-c7)

#### C.8

**Số dòng sinh mỗi lớp chọn trên validation, như các con số loại O khác (quyết định của người dùng, 2026-12-09).**

- (a) *Vì sao thay C.5 (b) [bằng chứng]:* điểm out-of-bag trên dòng sinh đo mức một rừng học được phân phối sinh, mà mức này cứ tăng khi rút thêm dòng
  từ phân phối đó, và không nói gì về dòng thật.
  - Trong lần kiểm tra mã của C.7 (p) (3 seed, không phải kết quả) nó tăng quá một sai số chuẩn ở mọi lần nhân đôi từ 128 đến 131.072 dòng mỗi lớp, và
    rừng kế tiếp làm máy hết bộ nhớ (lắp 16 GB, dùng được 15,7 GB); với 18 seed sai số chuẩn nhỏ hơn, nên lần tìm sẽ chạy tới mức chặn 2²⁰ dòng mỗi lớp (C.7 (d)), mức máy
    này không huấn luyện được.
  - Người nghiên cứu được đưa ba cách (validation, một cỡ cố định, điểm out-of-bag với mức chặn theo bộ nhớ) và đã chọn validation.
- (b) *Nhánh quy tắc và điểm khởi đầu của các lần tìm [T]:* `rule_rows`: tổng theo lớp đọc từ Release 1 (tổng có nhiễu bị âm thì tính là 0), cộng lại
  rồi chia cho số lớp; nhánh quy tắc tính nó cho mỗi seed từ Release 1 của chính seed đó, và các lần tìm bắt đầu từ giá trị tính trên trung bình của
  18 seed (C.7 (c)).
  - Khi đó tập sinh cân bằng (C.5 (c)) có số dòng bằng số dòng train thật của mọi gateway, đúng số dòng mà baseline dữ liệu thật dùng để huấn luyện,
    nên nhánh quy tắc so sánh dữ liệu cùng cỡ; đây là hậu xử lý của Release 1 (không tốn ε), và nhánh quy tắc vẫn không dùng dòng validation nào. Trên
    quota công khai, giá trị này là 88.500/6 = 14.750 dòng mỗi lớp.
- (c) *Lần tìm [O]:* số dòng là toạ độ cuối của lần tìm ở C.7 (c) (`PARAMS`, sau α: việc lấy mẫu đi sau lần fit), được chấm như mọi cấu hình: trên tập
  validation gộp ở nhánh tập trung, trên các ma trận nhầm lẫn có nhiễu ở nhánh liên kết, và các lần công bố của nhánh này được tính vào ε của nó (C.7
  (j)).
  - Lưới:
    - hệ số 2, neo tại giá trị hiện tại (điểm khởi đầu 14.750 không phải luỹ thừa của 2, và ở đây không có lập luận lồng nhau như với các bin, C.4
      (a)), giá trị lẻ thì chia đôi làm tròn lên và khi nhân đôi thì trở về giá trị ban đầu (7.375 → 3.688 → 7.375), nên không chạy một cấu hình chỉ
      cách một cấu hình đã chạy một dòng;
    - kiểm tra biên ở cả hai đầu như ở C.4 (a);
    - làm mịn tại các điểm giữa quanh giá trị được chọn khi trung bình tốt nhất còn tăng quá một sai số chuẩn (C.7 (e)).
  - Khi hoà (C.2 (d)): sau ít ô công bố hơn là ít dòng hơn (số dòng không đổi lần công bố nào, và ít dòng thì tốn ít tính toán hơn), rồi đến các tiêu
    chí hoà trước đó.
  - Các biến thể chỉ khác số dòng dùng lại một lần fit (nhiễu của một seed là như nhau), nên không cộng gì vào ε huấn luyện.
  - H4, H5 và H6 giữ số dòng của lựa chọn ở nhánh tập trung, như các thiết lập khác của nó (C.4 (i)).
  - Các cấu hình hiện tại giữ 5.000 dòng của nghiên cứu (`tune.syn_per_class`), nên chúng được so sánh đúng như nghiên cứu đã chạy.
- (d) *Bộ nhớ [T]:* trước mỗi lần chạy, code chặn trên bộ nhớ của một tác vụ seed: tiến trình đã nạp dữ liệu (đo được), với mỗi dòng sinh là các mã,
  dòng đã giải mã và bản sao của rừng, và một rừng có tối đa 2L − 1 nút mỗi cây, với L bị chặn bởi số dòng khác nhau kỳ vọng của một mẫu bootstrap và
  bởi n/min_leaf, mỗi nút bằng một bản ghi nút của scikit-learn cộng k giá trị lớp.
  - Các giới hạn có thể làm đổi một kết quả theo một ngân sách bộ nhớ được ghi vào tệp trạng thái ở giai đoạn đầu tiên (`memory_budget_bytes`: bộ nhớ
    còn trống lúc đó trừ tiến trình đã nạp dữ liệu) và dùng lại ở mọi giai đoạn sau và mọi lần chạy tiếp, nên chúng không phụ thuộc vào bộ nhớ còn
    trống lúc chạy; ngân sách được in trong báo cáo.
  - Số dòng dừng ở giá trị nhỏ hơn giữa 2²⁰ mỗi lớp và số dòng lớn nhất mà tác vụ còn vừa ngân sách; một lựa chọn chạm giới hạn đó được báo cáo cùng
    nguyên nhân (`guard_hits`) và đọc là "ít nhất".
  - Số seed chạy song song là số tác vụ vừa với bộ nhớ còn trống lúc chạy, nhiều nhất bằng số worker; kết quả không phụ thuộc vào nó (mỗi seed có
    trạng thái ngẫu nhiên riêng).
  - Khi thiếu bộ nhớ, các tiến trình seed đang rảnh mà lần chạy song song trước để lại (mỗi tiến trình giữ dữ liệu) được đóng trước, và một tác vụ duy
    nhất chạy trong tiến trình chính, vốn đã giữ dữ liệu, nên chỉ cần phần phụ thuộc vào cấu hình.
  - Một tác vụ vừa ngân sách nhưng không vừa bộ nhớ còn trống thì chờ bộ nhớ tối đa 30 phút, đọc lại mỗi 30 giây; quá thời gian đó, giai đoạn dừng lại
    và chạy tiếp từ cache và tệp trạng thái khi chạy lại (lần chạy `rf` đầu tiên, 2026-12-09, dừng ở một rừng 2.048 cây tại ε 10, khoảng 6,4 GB theo
    cận trên, vừa ngân sách 7,77 GB nhưng không vừa bộ nhớ còn trống lúc đó).
- (e) *Rừng [O]:* C.7 (k) vẫn áp cho số cây, max_features và kích thước lá, tại số dòng của cấu hình (nhánh quy tắc: giá trị khởi đầu cho giới hạn
  lá). Điểm out-of-bag của chúng cũng đo mức khớp với phân phối sinh chứ không đo mức chuyển sang dòng thật; C.5 (a) giữ nó cho các thiết lập này
  (không dùng dòng thật, không tốn ε), một giới hạn được báo cáo cùng kết quả.
- (f) *Chi phí:* số đếm và thời gian mỗi cấu hình, đo lại ở 14.750 dòng mỗi lớp, nằm ở C.7 (o).
- (g) *Mốc tham chiếu cho số dòng [T] (quyết định của người dùng, 2026-12-09):* các cấu hình hiện tại giữ số dòng của nghiên cứu, nên chênh lệch giữa
  một nhánh và chúng trộn lẫn phương pháp với số dòng.
  - Ở ε = 1, 5 và 10, cấu hình hiện tại được chạy thêm với số dòng theo quy tắc ở (b), tính cho mỗi seed từ Release 1 của chính nó, và cùng rừng, một
    lần trên validation và một lần trên test (`current_refs`; thêm một cấu hình ở mỗi điểm này).
  - R1 so nó với cấu hình hiện tại như nghiên cứu đã chạy (tác động của riêng số dòng), và so mọi nhánh với cả hai; với nhánh quy tắc, phép so ở số
    dòng của quy tắc tách riêng phương pháp, với các nhánh tìm kiếm nó gồm phương pháp và lựa chọn số dòng của chính nhánh đó.
  - Hai mã hoá được so với nhau trong cùng một nhánh (C.5 (f)), nơi cả hai chọn số dòng theo cùng một cách, nên phép so đó không bị trộn như
    vậy.
- (h) *Số cây [T]:* các rừng của một seed cho 1, 2, 4, ... cây lồng nhau (một rừng huấn luyện tiếp), nên điểm out-of-bag tăng theo số cây và số cây
  tốt nhất luôn nằm ở đầu trên của miền; khi đó kiểm tra biên của C.7 (k) ("giá trị tốt nhất ở một đầu") không bao giờ dừng, và trong lần kiểm tra mã
  (3 seed, không phải kết quả) nó nhân đôi số cây đến khi hết bộ nhớ.
  - Nay đầu trên chỉ được mở rộng khi nó là giá trị được chọn hoặc tăng quá một sai số chuẩn so với số cây ngay dưới, đúng điểm dừng mà C.5 (b) đã
    viết cho số dòng ("thôi giảm quá một sai số chuẩn"), áp lên lưới huấn luyện tiếp của số cây; quy tắc một sai số chuẩn vẫn chọn trên mọi số cây đã
    xét.
  - Số cây cũng từng dừng ở số lớn nhất mà tác vụ seed còn vừa ngân sách bộ nhớ của (d), có báo cáo (`caps`); C.9 bỏ giới hạn này.
  - Giai đoạn `rf` lưu các mức chặn này vào tệp trạng thái cùng với cấu hình rừng và số lần chạy rừng, và báo cáo liệt kê chúng cho từng ε.
  - Kích thước lá giữ kiểm tra biên của C.7 (k) và số dòng giữ kiểm tra biên của C.4 (a): điểm số của chúng không lồng nhau (trong cùng lần kiểm tra
    mã, điểm validation giảm ở cả hai phía của số dòng theo quy tắc).
- (i) *Hiệu chỉnh nhiễu [T]:* trong cùng lần kiểm tra mã, phép hiệu chỉnh của C.7 (j) không hội tụ ở vòng đầu: sai số chuẩn đo trên các ma trận đã
  công bố giảm khi nhiễu tăng, nên ước lượng μ = S·SE²/‖∇F1‖² nhảy qua ngưỡng ở mỗi lần công bố (tám lần công bố luân phiên giữa 120 và 334 và giữa
  24.909 và 37.126; 3 seed, không phải kết quả) và mức chặn kết thúc nó với trạng thái chưa hiệu chỉnh được.
  - Nay khi một mức nhiễu đã thoả nằm dưới một mức không thoả, μ tiếp theo là trung điểm hình học của khoảng kẹp đó, cho đến khi hai đầu cách nhau
    chưa tới hệ số 2 (dung sai mà C.7 (j) đã dùng); lần tìm giữ mức nhiễu đã thoả ở đầu dưới.
  - Trong cả hai vòng của lần kiểm tra mã, mọi mức nhiễu đã thoả đều nằm dưới mọi mức không thoả, nên khoảng kẹp chứa ngưỡng; nếu một lần công bố có
    nhiễu phá thứ tự đó, khoảng kẹp dùng mức lớn nhất đã thoả và mức nhỏ nhất không thoả nằm trên nó.
  - Trước khi có khoảng kẹp, ước lượng được dùng như trước, và mọi lần công bố vẫn được tính vào ε của các dòng validation.

**Bằng chứng:** `mg_select.py` (`Gen.n_syn`, `rule_rows`, `current_refs`, `Search._rows_coord`, `choose`, `tune_rf`, `run_rf`, `report_md`,
`calibrate_mu`, `Runner.task_bytes`, `fits_budget`, `jobs_for`, `jobs_wait`, `max_rows`, `_end_idle_workers`), `cli.py` (`mg-select`),
`tests/test_mg_select.py`

[quay lại dòng trong bảng](#row-c8)

#### C.9

**Rừng huấn luyện theo từng đợt cây, và điểm out-of-bag tính trên các dòng có phiếu (quyết định của người dùng, 2026-12-09).**

- (a) *Lý do [bằng chứng]:* giới hạn bộ nhớ cho số cây của C.8 (h) được tính tại số dòng của các cấu hình mà lần tìm rừng tinh chỉnh (các cấu hình
  hiện tại, 5.000 dòng mỗi lớp), nhưng rừng của mỗi ε còn được dùng cho các lần tìm của ε đó, vốn bắt đầu từ 14.750 dòng của quy tắc (C.8 (b)).
  - Lần chạy `rf` đầu tiên chọn 1.024 cây ở ε 10 (macro-F1 out-of-bag 0,5494 so với 0,5484 ở 512 cây; ngưỡng của quy tắc một sai số chuẩn 0,5486);
    theo cận trên của C.8 (d), rừng đó cần 9,55 GB ở 14.750 dòng, quá ngân sách đã ghi 7,77 GB, nên nhánh quy tắc, điểm khởi đầu các lần tìm và mốc
    tham chiếu C.8 (g) không chạy được ở ε 10.
  - Nếu thay vào đó chặn số cây tại số dòng của quy tắc thì lựa chọn của quy tắc sẽ bị thay bằng một giới hạn của máy này (512 cây ở ε 10, đọc là "ít
    nhất"). Người nghiên cứu được đưa cả hai cách và chọn huấn luyện theo đợt.
- (b) *Rừng theo đợt [T]:* `chunked_forest` huấn luyện rừng của scikit-learn bằng warm start, mỗi lần một đợt cây; sau mỗi đợt, mỗi cây mới cộng xác
  suất các lớp của nó vào tổng của các dòng thật cần dự đoán và của các dòng out-of-bag của nó, rồi bị xoá, nên mỗi lúc chỉ giữ nhiều nhất một đợt cây
  đã huấn luyện.
  - Cây thứ i nhận đúng seed nó nhận trong rừng huấn luyện một lần (warm start bỏ qua seed của các cây đã làm), và các tổng được cộng qua các
    cây theo đúng thứ tự scikit-learn dùng khi chạy một luồng, nên nhãn, xác suất và quyết định out-of-bag trùng với scikit-learn đến từng bit:
    đã kiểm trên dữ liệu sinh bằng `tests/test_mg_select.py` (đợt 1, 7, 16 và 40 cây, 1 và 2 luồng) và trên cache của lần chạy `rf` đầu tiên
    (e).
  - Khi chạy nhiều luồng, scikit-learn cộng xác suất của các cây theo thứ tự các luồng xong việc, nên chính xác suất của nó không lặp lại được đến
    từng bit (trên dữ liệu sinh với 4 luồng, xác suất lệch ở các chữ số cuối trong khi nhãn vẫn trùng); rừng theo đợt cộng theo thứ tự cây dù chạy bao
    nhiêu luồng.
- (c) *Cỡ đợt [T]:* kết quả không phụ thuộc vào nó (b), nên chỉ bộ nhớ quyết định: cả rừng nếu mọi tiến trình seed cùng vừa ngân sách đã ghi với cỡ
  đó, nếu không thì lũy thừa của 2 lớn nhất bên dưới mà chúng còn vừa, nếu vẫn không thì làm như vậy cho một tác vụ, ít nhất là 1
  (`Runner.chunk_trees`).
  - Cận trên của C.8 (d) nay tính các cây đang giữ và các cây đang được dựng (một cây đang dựng có thể giữ tới gấp đôi số nút của nó trong lúc mảng
    của nó nhân đôi), tổng và số phiếu out-of-bag, tổng xác suất và bản sao float32 của các dòng thật cần dự đoán, và các dự đoán đang chờ cộng (nhiều
    nhất hai cho mỗi luồng của rừng cộng với dự đoán đang được cộng, theo cách joblib giao việc trước).
  - Một tác vụ vừa ngân sách khi nó vừa với một cây mỗi lần, nên số cây không còn giới hạn bộ nhớ nào (mức chặn ở (h) của C.8 được bỏ; mức chặn 2¹⁴
    cây của C.7 vẫn giữ), và giới hạn số dòng của C.8 (d) theo cận trên với một cây.
- (d) *Dòng out-of-bag không có phiếu [bằng chứng, lỗi đã sửa]:* scikit-learn 1.9.1, phiên bản của các lần chạy, cho một dòng mà cây nào cũng rút vào
  mẫu bootstrap xác suất bằng 0 cho mọi lớp chứ không phải NaN; code định bỏ các dòng như thế ra (nó chỉ giữ các dòng có xác suất hữu hạn), nên lần
  chạy `rf` đầu tiên tính chúng là lớp 0.
  - Một dòng nằm trong một mẫu bootstrap với xác suất 1 − (1 − 1/n)ⁿ ≈ 1 − e⁻¹, nên tỉ lệ kỳ vọng của các dòng không có phiếu là khoảng 0,632^T với T
    cây: 63 % ở 1 cây, 16 % ở 4 cây, 2,5 % ở 8 cây, 0,07 % ở 16 cây, khoảng một dòng trên 2 triệu ở 32 cây.
  - Trong cổng kiểm tra (e), số đếm khớp với tỉ lệ này (trung bình qua 18 seed ở 30.000 dòng sinh: 18.945, 4.801, 764 và 20 dòng ở 1, 4, 8 và 16 cây,
    nhiều nhất 1 dòng ở 32 cây và không dòng nào từ 64 cây trở lên), và điểm của lần chạy đầu thấp hơn 0,189 đến 0,250 ở 1 cây, 0,047 đến 0,064 ở 4
    cây, 0,008 đến 0,011 ở 8 cây và nhiều nhất 0,0004 ở 16 cây (điểm khởi đầu lần tìm ở ba ε).
  - Điểm nay được tính trên các dòng có ít nhất một phiếu out-of-bag, đúng như code định làm; số dòng không có phiếu và điểm theo cách của
    scikit-learn được lưu bên cạnh trong cache.
  - Các số cây được chọn (256 đến 1.024 cây) và việc chấm max_features cùng kích thước lá (256 cây trở lên) có kỳ vọng không dòng nào thiếu phiếu, nên
    điểm của chúng không đổi;
  - tại cấu hình được chọn của mọi ε, các số cây từ 32 trở xuống thấp hơn ngưỡng của quy tắc một sai số chuẩn ít nhất 0,0134 trong lần chạy `rf` đầu
    tiên (ε 5, 32 cây, nơi lỗi làm điểm xê dịch nhiều nhất một dòng), và các số cây nhỏ hơn, nơi lỗi tác động mạnh hơn, còn thấp hơn nữa (ít nhất
    0,059 ở 8 cây và 0,305 ở 1 cây), nên các lựa chọn được dự kiến không đổi;
  - lần chạy lại ở (f) ghi lại các số đếm và cho thấy chúng có đổi hay không.
- (e) *Cổng kiểm tra [bằng chứng]:* trước mọi lần chạy mới, bảy lần chạy của các lần chạy đầu được làm lại với đợt 16 cây và 4 luồng, không ghi gì vào
  cache: với mỗi ε, lần chạy số cây đầu tiên của lần tìm `rf` (1 đến 256 cây ở cấu hình khởi đầu của nó) và lần chạy max_features đầu tiên của nó (256
  hoặc 512 cây), cùng một lần chạy validation của `measure` (ε 1, 14.750 dòng mỗi lớp, rừng của ε 1: 256 cây, max_features 8, lá 2).
  - Điểm out-of-bag theo cách của scikit-learn bằng đúng giá trị trong cache ở mọi seed và mọi số cây của sáu lần chạy out-of-bag, và nhãn dự đoán của
    12.000 dòng validation trùng nhau ở cả 18 seed (không dòng nào lệch), dù lần chạy đầu dự đoán bằng 4 luồng.
  - Khi đọc lại từ cache, ba lần tìm của lần chạy đầu cho đúng cấu hình rừng trong tệp trạng thái.
- (f) *Chạy lại:*
  - tên tệp cache mang phiên bản rừng (`FOREST_VERSION` = 2), nên không kết quả nào của các lần chạy đầu được đọc lại;
  - lần tìm rừng (`rf`) đã chạy lại với rừng theo đợt (2026-12-09, 74 lần chạy rừng, 5.897 s, không chạm mức chặn nào) và chọn đúng các cấu hình cũ
    theo đúng đường tìm cũ ở mọi ε (256 cây, 8 biến tách và lá 2 dòng ở ε 1; 512, 16 và 4 ở ε 5; 1.024, 8 và 2 ở ε 10);
  - điểm theo cách của scikit-learn bằng đúng điểm của lần chạy đầu ở cả 195 số cây của 74 lần chạy, dòng không có phiếu chỉ xuất hiện từ 32 cây trở
    xuống (nhiều nhất 1 dòng ở 32 cây), và với điểm tính trên các dòng có phiếu, các số cây đó vẫn thấp hơn ngưỡng ít nhất 0,0134 (ở 1 cây thấp hơn
    0,086 đến 0,155, thay vì 0,305 đến 0,415).
  - Phép đo thời gian (`measure`) và kế hoạch được đo lại (C.7 (o)): mọi góc chạy với đủ 4 tiến trình seed, kể cả các góc của ε 10.

**Bằng chứng:** `mg_select.py` (`chunked_forest`, `_seed_task`, `_oob`, `FOREST_VERSION`, `Runner._bytes`, `chunk_trees`, `var_bytes`, `fits_budget`,
`max_rows`, `tune_rf`), `cli.py` (`mg-select`), `tests/test_mg_select.py`

[quay lại dòng trong bảng](#row-c9)

#### C.10

**Thu phạm vi về điểm ε = 1 (quyết định của người dùng, 2026-12-10).**

- (a) *Lý do [bằng chứng]:* bản sửa luận văn có các kết quả này phải xong trong 1 đến 1,5 ngày kể từ 2026-12-10, và thiết kế không vừa thời gian đó.
  - Ở ε 1, riêng mã hoá gộp đã mất 2 giờ 05 phút cho quy tắc, hai lần tìm và việc hiệu chỉnh nhiễu (20:57 đến 23:02; lần tìm của nhánh tập trung chạy
    133 cấu hình và chạm mức chặn 3 vòng, lần tìm của nhánh liên kết 108), so với tối thiểu 2,4 đến 2,5 giờ cho cả điểm, cả hai mã hoá (C.7 (o)); mức
    tối thiểu của một lưới bốn điểm là 21,0 đến 21,5 giờ, chưa kể H4 đến H6, các kiểm tra và việc viết.
- (b) *Phần được chạy [T]:*
  - toàn bộ điểm ε = 1, đúng như thiết kế ở C.2 đến C.9: cả hai mã hoá;
  - với mỗi mã hoá, ba nhánh (tập trung, liên kết, quy tắc) cùng lần dò lại rừng của C.5 (a) và lần chọn lại của nhánh có rừng thay đổi;
  - các mốc tham chiếu điểm dừng của C.3 (a) (mỗi nhánh so với bản công bố không nhiễu của nó và với cùng rừng trên nhãn bị hoán vị);
  - rồi chạy một lần trên test các cấu hình của C.5 (g) ở điểm đó: ba nhánh và hai lựa chọn lấy-tốt-nhất của mỗi mã hoá, cấu hình hiện tại với số dòng
    của nghiên cứu và với số dòng của quy tắc (C.8 (g)), và, vì ε 1 vừa là điểm lớn nhất vừa là điểm nhỏ nhất được chạy, mốc không nhiễu và mức ngẫu
    nhiên của mọi nhánh và của cấu hình hiện tại với số dòng của nghiên cứu.
  - Không phần nào của điểm bị rút gọn, và H3, H7, vốn được xét theo từng điểm, được xét ở ε 1.
- (c) *Phần không chạy:* các điểm khác của lưới (nhân đôi, chia đôi, 5, 10 và các trung điểm), H4 và H6 (dòng lấy mẫu con), H5 (góc nhìn theo khối) và
  các kiểm tra của C.4 (g), (h); H1 và H2 (số bin theo ε) cần ít nhất hai điểm nên không được xét. Chúng giữ nguyên như đã quyết định trước khi chạy,
  và có thể chạy sau từ cùng trạng thái và cache.
- (d) *Cách đọc kết quả [giới hạn]:* kết quả chỉ trả lời hai câu hỏi của phase này ở ε = 1; không khẳng định gì cho ε khác, và việc các điểm dừng có
  đạt ở ε 1 hay không được báo đúng như đo, không phải là điểm kết thúc của một lưới. Báo cáo nêu phạm vi này ngay ở đầu.
- (e) *Bootstrap theo cả stream [C], quyết định trước khi chạy test:* mọi kết luận trên test được lặp lại với bootstrap rút nguyên các stream TCP bên
  trong lớp của chúng, như nghiên cứu làm với mọi kết luận (12.3), với số lần lấy mẫu lại mà bootstrap theo dòng đã chốt, và kết luận nào đổi thì được
  đánh dấu †; các packet cùng một stream tương quan với nhau, nên khoảng chỉ tính theo dòng là quá hẹp.
  - Các so sánh trên validation và các sai số chuẩn dẫn dắt việc chọn giữ bootstrap theo dòng của C.2 (d) (C.10 không đổi gì trong việc chọn, phần này
    đã chạy); khoảng của chúng cũng quá hẹp vì cùng sự tương quan đó (một giới hạn).

**Bằng chứng:** `mg_select.py` (`points_run`, `run_test`, `StreamBoot`, `compare`, `report`, `report_md`, stream của mọi dòng trong dữ liệu), `cli.py`
(`mg-select`), `tests/test_mg_select.py`

[quay lại dòng trong bảng](#row-c10)

#### C.11

**Các lần lấy mẫu lại của bootstrap được rút và cộng theo khối: cùng các con số trong bộ nhớ có giới hạn (2026-12-10).**

- (a) *Lý do [bằng chứng]:* lần chạy đầu của `report` dừng ở phép so sánh đầu tiên trên test.
  - Số lần lấy mẫu lại của bootstrap theo dòng đã nhân đôi tới B = 64.000 trên 30.000 dòng test, và việc đổi tất cả sang float32 cùng lúc đòi 7,15 GiB
    (numpy `_ArrayMemoryError`, kích thước (30000, 64000)) trên một máy có 15,73 GB bộ nhớ, trong đó 6,15 GB còn trống.
  - Bản thân bước rút giữ một mảng int64 cỡ số dòng của một lớp nhân B, và bootstrap theo luồng mở rộng bội số từ 20.485 luồng ra 30.000 dòng. Không
    kết quả nào được ghi, và các lần chạy test vẫn nằm trong cache.
- (b) *Thay đổi [T]:* các lần lấy mẫu lại được rút theo khối B_START = 1.000 cho mỗi lớp.
  - Cách này dùng bộ sinh số theo đúng thứ tự cũ, nên cho cùng các con số như một lần rút cả B. Chúng được giữ dạng uint8 tới 2 GiB (`BOOT_BYTES`);
    quá mức đó, chỉ trạng thái của bộ sinh số ở đầu mỗi khối được giữ, và khối được rút lại ở nơi dùng nó. Các ma trận nhầm lẫn được cộng theo từng
    khối.
  - Bootstrap theo luồng giữ một bội số cho mỗi luồng và cộng các dòng của một luồng trước khi nhân trọng số, và các lần lấy mẫu lại theo dòng và theo
    luồng không còn nằm trong bộ nhớ cùng lúc.
  - Mọi tổng là số nguyên nhỏ hơn 2²⁴, mà float32 giữ đúng, nên không giá trị nào đổi.
- (c) *Kiểm tra [bằng chứng]:* trên 30.000 dòng test, với các dự đoán test trong cache của một cấu hình (18 seed), code cũ và code mới cho cùng
  macro-F1 ở mọi seed và mọi lần lấy mẫu lại ở B = 8.000, cho các dòng và cho các luồng; một kiểm thử đơn vị so các khối với một lần rút, khi giữ và
  khi rút lại.
  - Ở B = 64.000 code mới giữ các lần lấy mẫu lại (đỉnh 2,27 GiB cho các dòng và 1,71 GiB cho các luồng; 72 s và 49 s để rút, 48 s và 34 s để chấm 18
    seed).
  - Ở B = 128.000 nó rút lại (đỉnh 0,48 GiB; 139 s và 95 s để rút, 259 s và 188 s để chấm).
  - Phép chọn, các điểm dừng và mọi con số đã có trong trạng thái không đổi.

**Bằng chứng:** `mg_select.py` (`BOOT_BYTES`, `Boot`, `StreamBoot`, `Runner.FB`, `_with_streams`), `tests/test_mg_select.py`

[quay lại dòng trong bảng](#row-c11)

#### C.12

**Các lần chạy test dùng các thiết lập như đã lưu trong trạng thái, với 8 chữ số thập phân (2026-12-10).**

- (a) *Điều đã xảy ra [bằng chứng]:* trạng thái được ghi qua `to_jsonable`, hàm làm tròn mọi số thực về 8 chữ số thập phân, trong khi các lần tìm kiếm
  chấm ứng viên với các phần của ω và giá trị α_smooth ở 10 chữ số có nghĩa; `test` và `report` đọc các thiết lập từ trạng thái.
  - Với các thiết lập đã chọn của PO-fed, P0-central và P0-fed, và các thiết lập chọn-cái-tốt-nhất của PO-central, P0-central và P0-fed, giá trị đã
    lưu khác giá trị lúc tìm kiếm ở chữ số thập phân thứ 9 hoặc 10 (ví dụ ω₁ = 0,33353668 so với 0,3335366816), nên cache coi chúng là các cấu hình
    khác.
  - Chênh lệch này đổi các thang nhiễu chưa tới 10⁻⁸ giá trị của chúng, nhưng vẫn làm dịch một số số đếm có nhiễu sau khi làm tròn, nên các bản phát
    hành và các dòng tổng hợp khác nhau.
  - Trên validation (12.000 dòng, 18 seed, 216.000 dự đoán), bản đã lưu và bản lúc tìm kiếm khác nhau ở 2.399 dự đoán với PO-fed, 10.176 với
    P0-central và 589 với P0-fed.
  - PO-central đã chọn cho cùng các dự đoán ở cả hai bản, và các nhánh rule không lưu phần nào bị làm tròn.
- (b) *Cách đọc [bằng chứng]:* các lần chạy test của những thiết lập này là các lần rút mới của cùng các cấu hình trên cùng các seed, không phải các
  lần rút mà phép chọn đã chấm.
  - Trên các dòng validation gộp, bản đã lưu của ba thiết lập đã chọn đạt 0,3887, 0,3835 và 0,3783, so với 0,3900, 0,3846 và 0,3786 của bản lúc tìm
    kiếm.
  - Các chênh lệch ghép cặp là −0,0013, −0,0011 và −0,0004, với độ lệch chuẩn qua các seed 0,0044, 0,0032 và 0,0017, nhỏ hơn các sai số chuẩn đã dẫn
    phép chọn (0,0042 đến 0,0060).
  - Cả ba đều thấp hơn, đúng như điều được chờ đợi khi một lần rút được chọn giữa nhiều lần đã được chính nhiễu của nó giúp; một lần rút mới không
    chịu phép chọn đó.
  - Mọi điểm validation mà `report` đưa cho một cấu hình chạy trên test là điểm của bản chạy trên test, nên cột validation và cột test mô tả cùng các
    bản phát hành. Không có gì được chạy lại.
- (c) *Các điểm sau [hạn chế]:* code được giữ như khi đã chạy, để trạng thái và cache của ε = 1 khớp nhau; một điểm sau của lưới sẽ lưu các thiết lập
  không làm tròn, để bản được test là bản đã chọn.

**Bằng chứng:** `mg_select.py` (`save_state`, `_gen_of`, `run_test`, `report`), `interpret.py` (`to_jsonable`)

[quay lại dòng trong bảng](#row-c12)

#### C.13

**Kết quả ở ε = 1 (2026-12-10).**

- (a) *Các lần chạy [bằng chứng]:* `pilot` chạy 644 cấu hình (11.592 lần chạy seed, 59.456 s), `test` 25 cấu hình (450 lần chạy seed, 4.166 s), và
  `report` không chạy cấu hình nào; mọi con số dưới đây nằm trong `results/mg_select.json` và `results/reports/mg_select.md`, với các điểm validation
  của C.12 (b) và bootstrap của C.11.
- (b) *Validation:* phép chọn tập trung chọn 16 bin mịn và 4 bin thô cho PO (macro-F1 validation 0,3904, SE 0,0055) và 32 và 12 cho P0 (0,3835, SE
  0,0059); phép chọn liên kết chọn 64 và 16 cho PO, đúng số bin của MGs-eps1 (0,3887, SE 0,0052), và 128 và 16 cho P0 (0,3783, SE 0,0066); quy tắc của
  Release 1 đặt 2.048 và 64 ở mọi seed (0,2478 cho PO, 0,2765 cho P0).
  - Ba trong bốn lần tìm kiếm dừng ở giới hạn ba vòng (tất cả trừ lần tìm kiếm liên kết của PO), nên các lựa chọn của chúng được đọc là tốt nhất tìm
    được trong giới hạn.
  - H3 không đạt ở cả hai mã hoá: phần chia maximin chưa lần nào nằm trong một sai số chuẩn của phần chia tốt nhất trong lần tìm kiếm tập trung.
  - H7 không đạt ở cả hai mã hoá: quy tắc đạt 0,2478 và 0,2765 so với 0,3904 (SE 0,0055) và 0,3846 (SE 0,0060) mà các phép chọn tập trung đã dùng để
    chọn (các bản lúc tìm kiếm, C.12).
  - Mọi nhánh đều kém hơn bản phát hành không nhiễu của nó và hơn cùng rừng cây trên nhãn hoán vị, trên validation và trên test, nên không điểm dừng
    nào của C.3 (a) đạt ở ε 1.
- (c) *Test [bằng chứng]:* theo quy tắc quyết định, không cấu hình đã chọn nào khác MGs-eps1 (+0,0104 với PO-central, +0,0114 với PO-fed, +0,0030 với
  P0-central, −0,0016 với P0-fed).
  - Khoảng theo dòng của hai nhánh PO không chứa 0 ([+0,0070, +0,0137] và [+0,0097, +0,0130]), nhưng cả hai chênh lệch đều nhỏ hơn độ lệch chuẩn theo
    seed 0,0180 mà quy tắc đòi hỏi.
  - P0 không khác PO (−0,0074 với các phép chọn tập trung, −0,0130 với các phép chọn liên kết), và phép chọn liên kết không khác phép chọn tập trung
    (+0,0010 với PO, −0,0046 với P0).
  - Các nhánh rule kém hơn các phép chọn tập trung và kém hơn MGs-eps1 (−0,1001 đến −0,1435), và P0-rule hơn PO-rule (+0,0331).
  - MGs-eps1 với số dòng của quy tắc không khác MGs-eps1 với 5.000 dòng mỗi lớp (+0,0006). Không kết luận nào đổi dưới bootstrap theo cả
    luồng.
  - Một phép so sánh, PO-fed với MGs-eps1, chạm giới hạn số lần lấy mẫu lại (256.000): hai đầu khoảng của nó vẫn dịch ở chữ số thập phân thứ tư, và
    kết luận của nó giống nhau ở mức 1 % và 10 %.
- (d) *Quyền riêng tư của phép chọn [bằng chứng]:* phép chọn liên kết tiêu ε 4,12 (PO) và 5,53 (P0) trên các dòng validation ở δ = 10⁻⁵.
  - Cộng dồn qua các lần khớp phân biệt của mỗi lần tìm kiếm, các dòng huấn luyện sẽ tiêu ε 48,7 qua 18 seed và 7,37 cho một seed trong lần tìm kiếm
    tập trung của PO, 42,0 và 6,63 trong lần tìm kiếm liên kết của nó, 18,0 và 3,15 trong lần tìm kiếm tập trung của P0, và 14,7 và 2,68 trong lần tìm
    kiếm liên kết của nó;
  - đây là mức một hệ thống triển khai chạy phép tìm kiếm trên các gateway của nó sẽ tiêu thêm ngoài ε của một lần khớp.
- (e) *Cách đọc [hạn chế]:* ở ε 1 các phép chọn chọn từ 16 đến 128 bin mịn và từ 4 đến 16 bin thô, phép chọn liên
  kết trên mã hoá gộp tự chọn 64 và 16, và không cấu hình đã chọn nào khác MGs-eps1 trên test theo quy tắc quyết
  định.
  - Vì vậy 64 và 16 của không gian (d) là một thành viên của một nhóm thiết lập không có chênh lệch đo được ở điểm này, không phải một điểm tối ưu duy
    nhất.
  - Mã hoá phase-0, không dùng thống kê nào của dữ liệu gộp, đạt điểm trong độ phân tán theo seed của mã hoá gộp (0,3749 và 0,3703 so với 0,3824 và
    0,3833 trên test).
  - Với 18 seed, độ mạnh là 0,807 cho một hiệu ứng bằng một độ lệch chuẩn theo seed và 0,053 đến 0,733 cho các chênh lệch đo được giữa các cấu hình đã
    chọn và so với MGs-eps1, nên các chênh lệch thật nhỏ hơn không bị loại trừ.

**Bằng chứng:** `results/mg_select.json`, `results/reports/mg_select.md`, `results/figures/mg_select_bins.png`

[quay lại dòng trong bảng](#row-c13)

#### C.14

**Kết quả đã công bố lấy từ lượt tìm C của phần tìm kiếm tài liệu (2026-12-13, người dùng duyệt).**

- (a) *Các nghiên cứu:* `configs/published_results.yaml` chứa các nghiên cứu mà lượt tìm C (`literature_search/`, một protocol viết trước khi sàng
  lọc; các công trình trích dẫn bài báo bộ dữ liệu trên OpenAlex, 2026-12-10) xác định là huấn luyện hoặc kiểm thử trên bộ dữ liệu này, mỗi bài đã đọc
  toàn văn: trong 113 công trình trích dẫn sau khi bỏ trùng, 69 bị loại qua tiêu đề và tóm tắt, 44 cần toàn văn, 32 đã đọc và 14 dùng bộ dữ liệu; tính
  cả bài báo bộ dữ liệu là 15 nghiên cứu trong 14 dòng (Rudrakar và cộng sự 2024 và 2025 báo cáo cùng một bộ điểm).
  - 12 công trình chưa đọc được toàn văn vẫn chưa quyết định và không dẫn điểm nào của chúng.
  - Dandapat & Mondal 2026, Swain và cộng sự 2025 và Saiyed & Al-Anbagi 2023, trước đây chỉ nêu tên không kèm điểm, đã được đọc toàn văn và vào bảng;
    KouhiRonaghi & Lashkari 2026, trước đây được xếp là đánh giá trên dữ liệu khác theo tóm tắt, dùng bộ dữ liệu này gộp với MQTTset. Một test đối
    chiếu các số đếm trong YAML với các file của lượt tìm C.
- (b) *Các bài toán nhị phân gần nhất:* của các nghiên cứu huấn luyện một bộ phân loại nhị phân trên riêng bộ dữ liệu này và báo cáo F1 mà không cố
  định tỉ lệ dương tính giả; thêm Dandapat & Mondal (bình thường / BCF, công bố 0,954; dữ liệu thật 0,888, MGs-eps10 0,857) và Otor và cộng sự 2023
  (bình thường / INVALID, công bố 0,9588; 0,786, 0,728) bên cạnh Parra & Bayas và Zhang và cộng sự.
- (c) *Chạy lại:* `compare-published` cho đúng phép đo cách đánh giá theo từng seed như trước; chạy lại `aggregate`: trong `final_report.md` chỉ mục
  9.13 thay đổi

**Bằng chứng:** `configs/published_results.yaml`, `src/ppfeddata/compare_published.py`, `tests/test_compare_published.py`,
`results/compare_published.json`, `results/reports/compare_published.md`, `results/reports/final_report.md`

[quay lại dòng trong bảng](#row-c14)

#### C.15

**Nhiễu so với tín hiệu, từ những gì các lần chạy đã ghi (2026-12-14, người dùng yêu cầu).**

- (a) *Lệnh:* `noise-signal` không huấn luyện gì và không ghi dòng nào vào sổ.
  - Với các hướng DP-SGD (M1 ở epsilon 1, 5 và 10, và các hướng được so ở từng ngân sách: M1o-t33-eps1, M3o-t28-eps5, M1o-t3-eps10), lệnh đọc hệ số
    nhiễu của từng gateway, batch, ngưỡng cắt và cách chia từ đặc tả lần chạy, rồi tính hai cận dưới của tỉ lệ nhiễu trên tín hiệu của một bước: theo
    một lớp, sigma / (B n_ck / n_k), và trên toàn bộ cập nhật, sigma sqrt(d) / B. Với cách hiệu chỉnh của các lần chạy, lệnh tính lại hệ số nhiễu mà
    M1-eps5 cần nếu chạy 1, 3, 10 và 30 vòng.
  - Với FedDP-Marginal (MGs-eps1, MGr-eps5, MGs-eps10), lệnh tính độ lệch chuẩn của nhiễu trên mỗi ô của từng lần công bố và, trên
    tập train gộp (bảng cộng lại bằng bảng gộp), tỉ lệ bản ghi của mỗi lớp nằm trong các ô có số đếm thật nhỏ hơn độ lệch chuẩn
    đó.
- (b) *Kết quả:* ở epsilon 1, mỗi bước của M1 mang cho WILL một lượng nhiễu ít nhất gấp 3,03 lần tín hiệu lớn nhất của lớp (trung vị qua các gateway
  và seed; INVALID 1,46, DELAYED 0,94), và một batch chứa 1,8 bản ghi WILL (trung vị); ở MGs-eps1, 1,9 % bản ghi WILL nằm trong các ô của Release 3
  dưới một độ lệch chuẩn nhiễu (31,8) và nhiễu trung vị bằng 3,9 % số đếm.
  - M1-eps5 cần hệ số nhiễu 0,59 đến 0,81 nếu chạy một vòng và 0,89 đến 1,88 với 30 vòng đã chạy.
- (c) *Xấp xỉ:* bin thô và cây lấy từ bảng không nhiễu; các tỉ lệ DP-SGD là cận dưới; trọng số lớp của M3o-t28 không được mô hình hoá. Các con số cho
  thấy độ lớn của hai loại nhiễu; chúng không kiểm chứng riêng nguyên nhân

**Bằng chứng:** `src/ppfeddata/noise_signal.py`, `tests/test_noise_signal.py`, `results/noise_signal.json`, `results/reports/noise_signal.md`

[quay lại dòng trong bảng](#row-c15)

#### C.16

**Lần chạy B3 11 lớp đã ghi đè báo cáo và hình phân chia của nghiên cứu chính (phát hiện 2026-12-16).**

- (a) *Chuyện gì đã xảy ra [bằng chứng]:* vòng R chạy `b3` ở 6 lớp (R.3), rồi `b3 --label-mode 11class --skip-sanity` cho mở rộng A3 (R.6,
  `artifacts/_round_r/r4b_r5.sh`).
  - `fl/b3.write_b3_report` ghi `results/reports/b3_fl.md` và `results/figures/partition_alpha0.5_seed0.png` không kèm chế độ, nên lần chạy 11 lớp ghi
    sau cùng, và từ commit của vòng R trở đi kho mã giữ lần chạy 11 lớp dưới tên của nghiên cứu chính: tiêu đề "(11class)", 11 cột lớp con, kích thước
    client của seed 0 là 11.220 / 3.666 / 7.831 / 33.618 / 32.165.
  - Cách chia chính của seed 0 (`data/partitions/alpha0.5_seed0.json`, tệp có tên trong đặc tả lần chạy B3 seed 0) có 7.557 / 7.270 / 4.810 / 28.757 /
    40.106, đúng khoảng mà 8.6 trích; demo hiển thị cùng hình này.
  - `fl_convergence.png` không bị ảnh hưởng: hình chỉ được vẽ khi có các lần chạy kiểm tra, mà lần chạy 11 lớp đã bỏ qua.
- (b) *Cách sửa:* báo cáo và các hình của nó lấy hậu tố của tệp phân chia (`fl/b3.mode_suffix`): tên 6 lớp giữ nguyên, tên 11 lớp kết thúc bằng
  `_11class` (`b3_fl_11class.md`, `partition_alpha0.5_seed0_11class.png`, và `fl_convergence_11class.png` nếu sau này chạy các lần kiểm tra của nó).
  Tuỳ chọn mới `b3 --report-only` viết lại báo cáo và các hình từ các lần chạy đã xong mà không bắt đầu lần chạy hay lần kiểm tra nào.
- (c) *Tạo lại, không huấn luyện:* báo cáo chỉ đọc sổ chạy, dự đoán trên test, nhật ký vòng, các cách chia và `artifacts/b3_sanity_6class.json`;
  `b3 --report-only` và `b3 --label-mode 11class --report-only` đã viết lại cả hai báo cáo.
  - Báo cáo 11 lớp giống bản đã commit trừ đường dẫn hình, và hình của nó có cùng điểm ảnh với hình cũ; `fl_convergence.png` vẽ lại có cùng điểm ảnh
    với bản đã commit, nên giữ bản đã commit.
  - Báo cáo 6 lớp khớp với `results/summary.csv` (B3-TSTR-rf 0,3975 ± 0,0053, B0-rf 0,4477 ± 0,0005), báo cáo 11 lớp khớp với A3 ở R.6 (B3-TSTR-rf
    0,249, B0-rf 0,336).
- (d) *Kết quả kiểm tra của vòng R, lần đầu có trong một báo cáo đã commit:* một client so với B2 tập trung, val loss 1,2757 so với 1,1853, chênh 7,62
  %, nên ngưỡng "< 5 %" của 8.5 KHÔNG ĐẠT (nghiên cứu đầu 1,7236 so với 1,7862, 3,5 %).
  - Chạy tiếp giống hệt (chênh trọng số lớn nhất 0, mỗi bên 20 dòng nhật ký, cùng bộ đếm bước).
  - IID so với non-IID 1,2575 so với 1,2344, non-IID lại tốt hơn; đối chứng IID với 4 epoch cục bộ (281 bước hiệu dụng, so với 228 của non-IID và 140
    của IID) kết thúc ở 1,1546, nên kiểm tra `noniid_explained` đạt như ở 8.6.
  - Dòng 8.5 và 8.6 giữ số của nghiên cứu đầu; nguyên nhân của 7,62 % chưa được xem xét

**Bằng chứng:** `src/ppfeddata/fl/b3.py`, `src/ppfeddata/cli.py`, `tests/test_fl.py`, `results/reports/b3_fl.md`, `results/reports/b3_fl_11class.md`,
`results/figures/partition_alpha0.5_seed0.png`, `results/figures/partition_alpha0.5_seed0_11class.png`, `artifacts/b3_sanity_6class.json`

[quay lại dòng trong bảng](#row-c16)

#### C.17

**Vì sao kiểm tra một client không đạt ở vòng R (xem xét 2026-12-16, người dùng yêu cầu).**

- (a) *Lệnh:*
  - `b3-k1-check` huấn luyện lại không qua Flower, với siêu tham số của B2 và 2 luồng torch (như các client Flower), ba nhánh trên seed 0, 1 và 2, mỗi
    nhánh 30 epoch, và ghi val loss của B2 (beta cuối, seed đánh giá cố định) sau mỗi epoch: `fl` chạy `fl.core.local_train` qua từng vòng với Adam
    mới ở mỗi vòng, như B3-k1;
  - `fl_adam` giữ cùng seed từng vòng nhưng dùng một Adam cho cả lần chạy;
  - `b2` là `train_cvae` không dừng sớm.
  - Hai lần chạy của kiểm tra bắt đầu từ cùng trọng số, đi cùng 10.380 bước với cùng lịch beta.
  - Lệnh không ghi dòng nào vào sổ, không lưu mô hình, và chạy tiếp từ các nhánh đã lưu.
- (b) *Tái lập:* `fl` seed 0 kết thúc ở 1,2757, đúng B3-k1 đã ghi. `b2` seed 0 với số luồng mặc định của máy (10) cho đúng 1,1853 đã ghi, còn với 2
  luồng cho 1,1685: chỉ riêng số luồng đã làm giá trị được so thay đổi.
- (c) *Nguyên nhân [bằng chứng]:* kiểm tra so vòng cuối của B3-k1 với epoch tốt nhất mà B2 khôi phục, trên một seed.
  - Ở seed 0, epoch tốt nhất của B2 là epoch cuối của nó, thấp hơn 5,3 % so với trung bình 10 epoch cuối của chính nó (1,2520), sau một lần giảm 7,5 %
    so với epoch trước, mức thay đổi lớn nhất giữa hai epoch sau giai đoạn khởi động.
  - Khi hai bên dùng cùng một quy tắc, seed 0 cho +2,4 % (trung bình 10 epoch cuối) và +2,6 % (tốt nhất so với tốt nhất); trên ba seed, `fl` so với
    `b2` là +2,3 % (trung bình 10 epoch cuối), +3,7 % (epoch tốt nhất) và +4,2 % (epoch cuối), đều dưới 5 %.
  - Riêng việc tạo Adam mới ở mỗi vòng làm trung bình 10 epoch cuối thay đổi +1,4 % (seed 0, 1, 2: +2,7, +0,6, +0,8 %); với một Adam, nhánh này cách
    B2 +0,9 %.
  - Trong 10 epoch cuối, các đường cong dao động với độ lệch chuẩn 0,021 đến 0,054 (1,6 đến 4,3 % trung bình của chúng), nên một cặp giá trị được so
    với một ngưỡng cùng bậc; ở nghiên cứu đầu, cùng kiểm tra này cho -3,5 % (8.5).
- (d) *Quyết định (người dùng đã duyệt):* ngưỡng của 8.5 và kết quả KHÔNG ĐẠT giữ nguyên, vì đổi ngưỡng sau khi thấy kết quả là chỉnh ngưỡng cho vừa
  kết quả; báo cáo B3 dẫn tới phần xem xét này ngay dưới kiểm tra. Dòng 8.5 và 8.6 giữ số của nghiên cứu đầu

**Bằng chứng:** `src/ppfeddata/fl/k1_check.py`, `src/ppfeddata/fl/b3.py`, `src/ppfeddata/cli.py`, `tests/test_k1_check.py`,
`results/b3_k1_check.json`, `results/reports/b3_k1_check.md`, `results/reports/b3_fl.md`

[quay lại dòng trong bảng](#row-c17)

#### C.18

**Demo chạy trực tiếp trong terminal bằng hai ngôn ngữ (2026-12-18, người dùng yêu cầu): cách nhẹ để xem khung hoạt động mà không phải chạy cả nghiên
cứu.**

- (a) *Script:* `demo/live_demo.py` hỏi tiếng Anh hay tiếng Việt, rồi cho xem một lần chạy thật kèm tiến độ: dữ liệu, chia cho client, đường CVAE M3
  (DP-SGD ở epsilon 5 và SecAgg+, bộ giải mã thuần), FedDP-Marginal ở epsilon 5 qua SecAgg+ (MGs), và sinh mẫu từ cả hai mô hình mới.
- (b) *Cùng mã, đầu ra riêng:* script gọi `fl.run.run_fl` và `fl.mg_app.run` với seed 0 và chỉ ghi vào `artifacts/_live_demo/`; không dòng sổ chạy,
  báo cáo hay mô hình đã huấn luyện nào của nghiên cứu thay đổi.
- (c) *Điểm số:* các mô hình mới không được đánh giá; bước cuối dẫn `results/summary.csv` và nói rõ điều đó.
- (d) Demo Streamlit vẫn bằng tiếng Anh (R.16).
- (e) `--wait N` tự đi tiếp sau N giây thay cho phím Enter. Khi một tiến trình của mô phỏng bị chết (đã gặp một lần, ở vòng 17 của M3), M3 chạy tiếp
  từ checkpoint gần nhất và FedDP-Marginal chạy lại các lần công bố, tối đa ba lần thử

[quay lại dòng trong bảng](#row-c18)

#### C.19

**Trang tương tác của nghiên cứu trong một file HTML (2026-12-21, người dùng yêu cầu): framework hoạt động có chuyển động và kết quả bằng biểu đồ, cho
người đọc kho mã mà không cài gì.**

- (a) *Lệnh:* `explorer` không train gì và không ghi dòng nào vào sổ. Lệnh đọc các lần chạy đã ghi, ghi `results/explorer.json`, rồi đưa vào mẫu
  `explorer_page.html` để tạo `docs/index.html`, trang này không tải gì từ mạng. `--render-only` dựng lại trang từ JSON.
- (b) *Phần chuyển động:* tám bước của FedDP-Marginal với seed 0 ở epsilon 0,5, 1, 2, 5, 10, 20 và không DP, trên MQTT message type: số đếm thật của
  từng gateway lấy từ phân hoạch, noise mỗi gateway đã rút (vector Release 1 đã ghi trừ số đếm), tổng của chúng, tree của Release 2, tỷ lệ trong
  synthetic data và recall của detector.
  - Mask của SecAgg+ không được ghi lại, nên trang tự rút các mask theo cặp modulo 2³² và nói rõ điều đó.
- (c) *Biểu đồ:* cấu hình của framework ở từng epsilon và đường CVAE mà README so sánh cùng (epsilon 1, 5, 10 và không DP); ở các mức khác trang ghi
  là CVAE không được chạy.
- (d) *Kiểm tra:* lệnh dừng nếu macro-F1 tính lại từ dự đoán test đã lưu lệch `summary.csv` quá 10⁻⁶, hoặc nếu bảng công bố không bằng tổng các vector
  của gateway.
- (e) *Giới hạn:* JSON chỉ chứa số tổng hợp, không có dòng dữ liệu nào. Số đếm thật và noise của từng gateway được cho xem dù một triển khai thật
  không bao giờ công bố chúng; ở đây dataset là công khai và gateway là mô phỏng. Trang nói rõ synthetic data không thay được real data gộp lại, một
  classifier vẫn phân biệt được hai loại, và trang không cho thấy lợi ích về privacy đo được.
- (f) `docs/.nojekyll` để GitHub Pages phục vụ thư mục đúng như nó có, nếu được bật.
- (g) *Cập nhật (người dùng yêu cầu):* `aggregate` kết thúc bằng việc đưa trang về dữ liệu mới nhất.
  - JSON giữ mã SHA-256 của điểm số và của mọi file chạy đứng sau trang; nếu mã không đổi thì không dựng gì (khoảng 1 giây), nếu đổi thì trang được
    dựng lại (khoảng 20 giây).
  - Điểm số lấy từ `summary.csv` và sổ chạy, không lấy từ `results/scorecard.json`, file chỉ đổi khi chạy `scorecard`.
  - Sổ chạy thử, chế độ nhãn khác hoặc `--out-dir` không đụng đến trang, và khi có lỗi (ví dụ thiếu thư mục chạy) lệnh chỉ cảnh báo và giữ trang
    cũ.
- (h) *Giao diện:*
  - mỗi thứ một màu trên mọi hình (FedDP-Marginal, CVAE, noise, real data), đã kiểm tra cho người mù màu;
  - phẳng theo lựa chọn của người dùng (góc vuông, không đổ bóng, không gradient), màu mận và cam thay cho màu xanh ngọc ban đầu;
  - noise vẽ theo một cách trên thanh trượt ε và trong các gateway, là các cột quanh đường 0 với một thang căn bậc hai cho mọi ε, ở bước cộng là phần
    màu vàng giữa thanh có noise và vạch tổng thật, còn masked table vẽ bằng nét gạch;
  - bố cục đã kiểm tra ở sáu bề rộng từ 360 đến 1920 điểm ảnh, cả hai thứ tiếng;
  - bản tiếng Việt giữ các từ chuyên ngành bằng tiếng Anh (noise, packet, class, masked table), theo yêu cầu của người dùng;
  - mỗi con số trong hoạt ảnh có tên của nó, và dưới hình có một ô (PUBLISH) được theo dõi bằng một phép cộng từ số đếm, qua noise và mask, đến tổng
    mà server nhận được, để người đọc không phải đoán;
  - một mũi tên đánh dấu ô đó trong hình, và nhấn vào cột bất kỳ (hoặc dùng phím mũi tên) thì mũi tên chuyển tới đó và hiện phép tính của ô đó, ngay
    bên cạnh (2026-12-22, người dùng yêu cầu);
  - ở bước mask và bước cộng, dòng số dưới hình được thay bằng hình vẽ mười cặp gateway: cùng một khối, hướng lên ở gateway cộng mask và hướng xuống ở
    gateway trừ mask, và ở bước cộng hai khối gặp nhau rồi biến mất;
  - trong biểu đồ điểm số, các lần chạy không có noise đứng ở một cột riêng kèm giá trị;
  - hình thứ hai, hình tĩnh `docs/pipeline.svg` (mỗi ngôn ngữ một hình, `explorer_svg.pipeline`), thay sơ đồ Mermaid ở mục "Cách hoạt
    động": năm bước đánh số như phần chữ, giữa gateway và server chỉ có bảng đếm đã thêm noise và mask, packet test thật đi một đường
    riêng;
  - các cột là phần thật của mỗi class ở từng gateway;
  - các sơ đồ của `docs/ARCHITECTURE.vi.md` vẫn dùng Mermaid, với màu của trang (2026-12-22, người dùng yêu cầu);
  - tiêu đề của trang nêu mục đích (train attack detector mà không cần chia sẻ raw traffic), và logo ε có ở tab và trước tên
    trang;
  - các class tấn công hiện tên đầy đủ trong `configs/label_map.yaml`.
- (i) *Hình ở đầu README (người dùng yêu cầu, 2026-12-21):*
  - một file SVG chuyển động chỉ bằng CSS, vì GitHub không chạy script trong README;
  - hình theo đúng ô đó (SYN, PUBLISH, ε = 5) từ năm số đếm đến tổng có noise, bằng cả hai thứ tiếng, và được vẽ từ `results/explorer.json` mỗi khi
    trang được ghi, nên không bao giờ có số cũ hơn trang;
  - người đọc đã chọn giảm chuyển động sẽ thấy khung cuối;
  - tiêu đề của hình nói điều đang diễn ra và nêu ô đó như một ví dụ, còn đoạn chữ trước và sau hình trong hai README dẫn vào hình rồi dẫn tiếp tới
    các mục bên dưới

**Bằng chứng:** `src/ppfeddata/explorer.py`, `src/ppfeddata/explorer_page.html`, `src/ppfeddata/cli.py`, `src/ppfeddata/scorecard.py`,
`src/ppfeddata/interpret_report.py`, `tests/test_explorer.py`, `results/explorer.json`, `docs/index.html`, `docs/.nojekyll`,
`src/ppfeddata/explorer_svg.py`, `docs/how_it_works.svg`, `docs/how_it_works.vi.svg`

[quay lại dòng trong bảng](#row-c19)

#### C.20

**Demo có giao diện giống trang tương tác (2026-12-21, người dùng yêu cầu).**

- (a) *Theme:* `.streamlit/config.toml` giữ hai bảng màu của trang (sáng và tối, theo hệ thống của người đọc), góc vuông và font của hệ thống, nên
  không tải gì từ mạng; dữ liệu thật có màu xám trong biểu đồ, như trên trang; `st.success` và `st.info` có nền cam nhạt và mận nhạt, không phải xanh
  lá và xanh dương, còn lỗi vẫn màu đỏ.
- (b) *Style sheet:* `demo/style.css` lo phần theme không có tùy chọn: dải màu mận chứa tiêu đề, danh sách trang thành các dòng phẳng, các con số nằm
  dưới một đường kẻ và không bao giờ bị cắt, bảng rộng cuộn trong khung riêng trên điện thoại.
- (c) *Giữ nguyên:* các trang, chữ và số của chúng; các hình trong `results/figures/` giữ màu cũ, vì báo cáo cũng dùng chúng.
- (d) *Kiểm tra:* năm trang ở bề rộng 390, 768 và 1280 pixel, nền sáng và nền tối; một test giữ cho màu luôn bằng màu của trang.
- (e) *Ảnh:* ba trang của demo đang chạy có trong `.streamlit/README.md`.
- (f) *Logo (2026-12-22, người dùng yêu cầu):* logo ε của trang, `docs/logo.svg`, đứng trước tên trong hai README và trong demo, và ở tab của
  demo

**Bằng chứng:** `.streamlit/config.toml`, `.streamlit/README.md`, `.streamlit/page_1_data.png`, `.streamlit/page_3_recommendation.png`,
`.streamlit/page_4_samples_dark.png`, `demo/app.py`, `demo/style.css`, `docs/logo.svg`, `tests/test_demo.py`

[quay lại dòng trong bảng](#row-c20)

#### C.21

**Các mục dài để tra cứu của README đóng mở được (2026-12-22, người dùng yêu cầu).**

- Thuật ngữ, Đọc gì để biết gì, Demo, Cài đặt, Dữ liệu, Chạy từng Phase, Tái lập, Cấu trúc thư mục và Thời gian chạy tham khảo đều là một `<details>`
  có summary là chính tiêu đề, lúc đầu đóng; nhấn vào tiêu đề là mở.
- Phần người đọc cần thấy vẫn để mở: phần giới thiệu, Tóm tắt, Bắt đầu nhanh, Cách hoạt động, Kết quả và Hạn chế, cùng các mục ngắn ở
  cuối.
- Tiêu đề vẫn là tiêu đề Markdown, nên mục lục của GitHub, link tới một mục, các khối tự sinh và `accept` chạy như trước

[quay lại dòng trong bảng](#row-c21)

#### C.22

**Các đoạn chữ được sửa cho khớp với mã (2026-12-22, người dùng yêu cầu).** Không phương pháp nào và không con số nào của nghiên cứu thay đổi.

- (a) *Trạng thái:* C.2 đến C.9 được quyết định trước các lần chạy chọn cấu hình và vẫn ghi `MỞ` dù việc chọn ở ε = 1 đã chạy (C.13); nay là
  `ĐÃ QUYẾT`, và trạng thái nêu phần chưa chạy (C.10 (c)).
- (b) *Kho mã đứng độc lập:* bỏ một số mục của luận văn ở C.2 và một số chương trong bảng trích xuất của tìm kiếm A; bản đối chiếu review luận văn
  ngày 2026-11-22, so từng trang với luận văn, chỉ có tiếng Việt và không tài liệu nào nhắc tới, được xoá (hai điểm nó thấy trong mã là R.13; file vẫn
  còn trong lịch sử git).
- (c) *Lệnh:* USAGE không còn đếm số lệnh (trước ghi 41, thực tế có 45); danh sách trong spec thêm sáu lệnh còn thiếu (`split-check`, `mg-select`,
  `compare-published`, `noise-signal`, `b3-k1-check`, `explorer`); hai README ghi rõ `tune-fedsgd` không được chạy trong nghiên cứu (O2.1), nên file
  cấu hình mà nó sẽ ghi không tồn tại.
- (d) *Thư viện:* `pillow` trên máy này nay cũng mới hơn lúc chạy (11.3.0 → 13.0.0), cùng với `idna` và `click` (R.14); file lock giữ
  11.3.0.
- (e) *Trang tương tác:* chân trang không còn nêu file dữ liệu và số packet; nó cho biết hình nào lấy từ một lần chạy và hình nào từ ba seed, và
  ghi tên đầy đủ của cả năm class tấn công (trước đây chỉ BCF được giải thích, và tên đầy đủ chỉ hiện khi rê chuột, điều mà điện thoại không làm
  được).
- (f) *Việc nhỏ:* hai README lại có cùng số dòng, và `accept` ghi thời gian chạy bộ test đúng như các tài liệu khác (khoảng 15
  phút)

**Bằng chứng:** `docs/SPEC_DEVIATIONS.md`, `docs/PP-FedData_Implementation_Spec.md`, `docs/USAGE.md` và các bản `.vi.md`, `README.md`, `README.vi.md`,
`AGENTS.md`, `literature_search/scripts/a_extract.py`, `literature_search/A_extraction.csv`, `src/ppfeddata/explorer_page.html`,
`src/ppfeddata/acceptance.py`, `docs/index.html`, `results/explorer.json`, `results/reports/dod_checklist.md`

[quay lại dòng trong bảng](#row-c22)

#### C.23

**Bảng xuống dòng ở chỗ hợp lý (2026-12-22, người dùng yêu cầu).** Mọi bảng của hai README và của USAGE được dựng bằng chính bộ render Markdown của
GitHub và đo ở bề rộng của trang.

- (a) *Kết quả chính:* ba cột thay vì bốn; tỷ lệ so với mốc dữ liệu thật nằm trong ngoặc sau mỗi điểm số, và câu phía trên bảng nêu mốc
  đó.
- (b) *Chạy từng Phase:* lệnh đứng ở một dòng riêng dưới phần việc, không còn ở một cột hẹp nơi nó bị bẻ thành ba dòng, và mỗi file đầu ra đứng một
  dòng; mọi lệnh vẫn được ghi đầy đủ.
- (c) *Ứng viên của R6:* tiêu đề cột xuống dòng trước đơn vị hoặc phần so sánh.
- (d) *Nhãn ngắn* (không DP, số mục, cột đầu của Tóm tắt, các tên trong Thuật ngữ, vài ô của USAGE) được giữ liền bằng dấu cách không ngắt và ký tự
  nối từ, không bao giờ đặt trong một lệnh, vì người đọc sẽ sao chép lệnh. Không con số nào thay đổi

**Bằng chứng:** `src/ppfeddata/readme_gen.py`, `README.md`, `README.vi.md`, `docs/USAGE.md`, `docs/USAGE.vi.md`, `tests/test_demo.py`

[quay lại dòng trong bảng](#row-c23)

#### C.24

**Bảng báo cáo giữ nguyên từng giá trị (2026-12-22, người dùng yêu cầu).**

- (a) Khi ghi báo cáo, trung bình ± độ lệch chuẩn, khoảng tin cậy và số kèm đơn vị được nối bằng dấu cách không ngắt, chỉ trong bảng
  (`keep_values_whole`). Tên cấu hình vẫn là chữ thường, vì người đọc sao chép chúng vào `--only`; cũng vì lý do đó, ký tự nối từ của C.23 được bỏ
  khỏi MGs-nodp và MGp-nodp trong Thuật ngữ của hai README.
- (b) Bảng recall của mọi lớp bỏ các cột n/a ở mọi hàng (các lớp con, chỉ có trong các lần chạy phụ với 11 lớp): 7 cột thay
  vì 17.
- (c) Ba bảng ít hàng nhiều cột được xoay lại: phía huấn luyện của A1, bộ phân loại trực tiếp với DP phân tán, và macro-F1 của các world trong phân
  tích độ nhạy. Đã đối chiếu từng ô với bản trước: ngoài các cột n/a, không giá trị nào mất và không giá trị nào đổi

**Bằng chứng:** `src/ppfeddata/eval/baselines.py`, `aggregate.py`, `interpret_report.py`, `recommend.py`, `sensitivity.py`,
`results/reports/final_report.md`, `recommend.md`, `sensitivity.md`, `README.md`, `README.vi.md`, `tests/test_aggregate.py`

[quay lại dòng trong bảng](#row-c24)

#### C.25

**Tài liệu và báo cáo được trình bày cho dễ đọc (2026-12-22, người dùng yêu cầu).**

- (a) *Báo cáo:* mọi báo cáo tự sinh được ghi qua `md_layout.py`.
  - Đoạn văn, mục danh sách hoặc phần liệt kê dài hơn 420 ký tự được tách ở cuối câu, dấu chấm phẩy hoặc các phần (a), (b) thành đoạn ngắn và gạch đầu
    dòng; giá trị trong bảng giữ nguyên trên một dòng (C.24).
  - Các báo cáo mà lệnh của chúng cần chạy lâu không được chạy lại: cùng hàm đó được áp dụng lên file đã commit, và một test kiểm tra mỗi báo cáo đúng
    bằng những gì hàm ghi ra.
- (b) *`recommend.md`:* các cấu hình bị loại được gom theo lý do, kèm giá trị vượt giới hạn sau mỗi cấu hình.
- (c) *Nhật ký này:* bảng giữ câu đầu của một quyết định dài; toàn văn và bằng chứng nằm dưới bảng, trong mục mang mã của dòng
  đó.
- (d) *README, kiến trúc, hướng dẫn, spec:* cùng cách tách, làm bằng script chạy tay, số dòng ở hai ngôn ngữ bằng nhau.
- (e) *Kiểm tra:* trong nhật ký này, mọi phần chữ chuyển xuống dưới bảng đều được tìm lại đủ, và `recommend.md` vẫn nêu mọi cấu hình bị loại (có test).
  - Ở mọi tài liệu và báo cáo khác, bỏ khoảng trắng, gạch đầu dòng và ngắt dòng thì chữ giống hệt trước.
  - Không con số và không câu nào thay đổi

**Bằng chứng:** `src/ppfeddata/md_layout.py`, `src/ppfeddata/recommend.py`, `src/ppfeddata/readme_gen.py`, `src/ppfeddata/demo_lib.py`, mọi chỗ ghi
báo cáo, `results/reports/`, các tài liệu Markdown, `tests/test_md_layout.py`

[quay lại dòng trong bảng](#row-c25)

#### C.29

**FedDP-Marginal có trong kiểm tra ε, và `accept` cho thấy các kiểm tra không đạt của từng phase (2026-12-23, người dùng yêu cầu).**

- (a) *Epsilon:* F5 nay kiểm cả mọi run FedDP-Marginal có DP, 121 run và 566 giá trị ε (giá trị báo cáo, và giá trị khi chỉ một số client trung
  thực).
  - Nhiễu Skellam: phân kỳ Rényi được cộng trực tiếp trên xác suất của nhiễu, không lấy từ cận dùng để hiệu chỉnh các run.
  - Nhiễu Gaussian: giải đường đánh đổi chính xác của cơ chế, không dùng phép đổi từ zCDP.
  - Không giá trị chính xác nào cao hơn giá trị báo cáo. Nó thấp hơn 0 đến 12,1 % với Skellam và 11,5 đến 29,6 % với nhiễu Gaussian.
- (b) *Luật (tự quyết):* ε báo cáo của bộ sinh này là cận trên, nên F5 chỉ kích hoạt khi giá trị chính xác cao hơn nó quá 0,1 %.
  Giá trị thấp hơn nằm ở phía an toàn và chỉ được nêu ra. Luật cho CVAE không đổi.
- (c) *Phần không kiểm được:* 45 run của MGd, MGl và MGb không lưu mức nhiễu. Mức nhiễu của chúng được hiệu chỉnh lại, nên chỉ phần tính ε được kiểm.
- (d) *Danh mục nghiệm thu:* `accept` có thêm ba dòng, và D3 nay đọc stream từ chính các dòng dữ liệu, không từ bản ghi của phép chia.
  - D11 nêu tên mọi kiểm tra không đạt trong báo cáo từng phase. Dòng này là PARTIAL khi còn một mục không đạt, và là FAIL nếu nhật ký chưa xem xét mục đó.
  - D12 lấy vector mỗi client đã gửi trừ số đếm thật của nó: 94 run, 10.578.650 giá trị, phương sai bằng 0,986 đến 1,023 lần mức cần có, độ lệch lớn
    nhất 3,5 sai số chuẩn. Sai lệch 2 đến 6 % của phương sai sẽ bị phát hiện, tuỳ lần phát hành.
  - D13 áp lại luật của từng lần tìm kiếm đã ghi lên điểm validation của nó: 26 trên 26 cho đúng lựa chọn đã ghi.
- (e) *Các kiểm tra không đạt:* 6 trên 33. Ba mục đã được xem xét trước đây (7.6, 8.6, C.17), ba mục được xem xét ở đây.
  - `val_loss_monotone_in_eps`: validation loss trung bình là 5,81 ở ε 5 và 5,97 ở ε 10. Một seed gây ra điều này (7,71 lên 8,55); hai seed kia giảm (4,29
    xuống 4,18, 5,43 xuống 5,17). Ba seed chưa đủ để kết luận thứ tự.
  - `m2_f1_within_seed_std_of_b3`: TAug-MLP của M2 cao hơn B3 0,0216, độ lệch chuẩn theo seed 0,0115, ở cả ba seed (+0,0102, +0,0296, +0,0251). Các run chỉ
    khác nhau ở nhiễu cỡ 1e-5 chỉ có cho seed 0, và chúng lệch nhau tới 0,0161. Secure aggregation không có lý do gì để tăng điểm: nguyên nhân còn để ngỏ.
  - `m3_f1_within_seed_std_of_m1`: 1 trên 8 phép so sánh, TAug-RF của biến thể ngoài ε, +0,0004 với độ lệch chuẩn theo seed 0,0002.
- (f) *Nguồn của một con số:* `trace 0.425 --grep MGr-eps5 TSTR-rf` liệt kê mọi giá trị đã lưu làm tròn ra số đó, vị trí và lệnh ghi ra nó.
  Không kèm từ khoá thì riêng 0.425 khớp khoảng 200 giá trị, nên khớp không phải là bằng chứng.
- (g) *Phát hiện trong lúc làm, chưa sửa:* `robustness` lưu cách chia 10 và 20 client dưới tên file của cách chia chính, rồi cách chia chính được bốc lại
  từ seed. Không con số nào sai, nhưng file không còn giữ các client của hai run đó; D12 bốc lại chúng.
- (h) *Giới hạn:* các kiểm tra này do cùng người làm nghiên cứu viết. Chúng tìm ra chỗ lệch giữa hai đoạn mã, không tìm ra ý tưởng sai mà cả hai cùng
  mắc; việc đó vẫn cần người ngoài đọc.

**Bằng chứng:** `src/ppfeddata/audit.py`, `src/ppfeddata/eval/dp_check.py`, `src/ppfeddata/interpret.py`, `interpret_report.py`, `acceptance.py`,
`cli.py` (`trace`), `tests/test_audit.py` (cài một lỗi cho mỗi kiểm tra), `results/interpretation.json`, `results/reports/dod_checklist.md`

[quay lại dòng trong bảng](#row-c29)

#### C.31

**Giữ nhãn theo capture; tỷ lệ các dòng do máy khác gửi đã được đo (2026-12-23, người dùng quyết định).**

- (a) *Khác biệt:* với tác giả, chỉ gói từ 192.168.90.100, .101 và .102 là tấn công (Alatram et al. 2023, mục 4.1). Nghiên cứu theo
  thư mục của bản phát hành, nên những gì cảm biến, subscriber và broker gửi trong lúc có tấn công đều mang lớp tấn công.
- (b) *Tỷ lệ:* 6.932 trên 28.500 dòng tấn công ở train (24,3 %), 3.235 trên 10.000 ở validation (32,4 %) và 8.444 trên 25.000 ở test (33,8 %).
  - Trong CSV tấn công được phát hành là 3.009.038 trên 14.044.596 dòng TCP và MQTT (21,4 %), từ 17,6 % ở BCF đến 70,5 % ở SYN.
  - Trong SYN, broker gửi 542, 388 và 838 dòng trong số này (train, validation, test), tất cả đều gửi tới máy không phải máy tấn công.
- (c) *Ảnh hưởng:* các dự đoán test đã lưu được chấm lại khi bỏ các dòng này. Đây là chẩn đoán; không chọn gì dựa trên nó.
  - RF trên dữ liệu thật: macro-F1 0,561 thay vì 0,448. Khi huấn luyện với các dòng này gán lại là NORMAL, nó đạt 0,560 trên cùng các dòng test.
  - Luật của R1 trên 61 phép so sánh: 50 giữ nguyên kết luận, 11 thay đổi.
  - MGs-eps10 trừ dữ liệu thật (TSTR, RF): +0,006, không khác, thành -0,058, kém hơn.
  - DP ở ε 5 (MGr-eps5 trừ MGs-nodp, TSTR): RF -0,017, kém hơn, thành +0,015, tốt hơn; MLP -0,033, kém hơn, thành -0,006, không khác.
- (d) *Quyết định:* nhãn, mô hình và kết quả đã ghi giữ nguyên, không chạy lại thí nghiệm nào. Lựa chọn này là một hạn chế của nghiên cứu.
- (e) *Chưa đo:* bộ sinh huấn luyện với nhãn theo địa chỉ, chế độ 11 lớp, các tấn công thành viên và các thế giới độ nhạy.
- (f) *Nguồn của các con số:* script chạy tay trên các file ở cột cuối, không phải một lệnh của repo này. Một lần đếm thứ hai, làm riêng, cho
  cùng tỷ lệ và cùng điểm RF.
- (g) *Nội dung hai capture SYN:* trong SYN_DDoS-AD_1, cả 96.659 gói của máy tấn công đều là RST/ACK, không gói nào là SYN.
  - Trong SYN_DoS_AD_1 chúng gửi mỗi loại khoảng 16.000 gói SYN, ACK, CONNECT, SUBSCRIBE và RST, cùng thành phần với Sub_DoS_AD_11, một capture của
    INVALID.
  - Các file được dùng đúng như bản phát hành. Điểm của SYN và INVALID, và nhầm lẫn giữa hai lớp, cần đọc với lưu ý này.

**Bằng chứng:** `data/interim/6class/{train,val,test}.parquet`, CSV tấn công được phát hành, `artifacts/*/preds/test.npz`, `results/runs.csv`

[quay lại dòng trong bảng](#row-c31)

#### C.34

**Các gateway giả lập không được cấu hình theo gateway thật; bộ nhớ mà phần việc của chúng cần được đo và đối chiếu với thiết bị thật (2026-12-23,
người dùng yêu cầu).**

- (a) *Gateway giả lập:* một tiến trình dùng một suất CPU của laptop, không giới hạn bộ nhớ. Bộ dữ liệu không mô tả gateway nào; số năm gateway và cách
  chia Dirichlet là lựa chọn của nghiên cứu này.
- (b) *Thiết bị thật*, đọc trong các trang và tài liệu có liên kết ở đây. Đây không phải tìm kiếm có hệ thống.

| Thiết bị | Vai trò theo nguồn | CPU | RAM |
|---|---|---|---|
| Milesight UG65 | gateway có tích hợp MQTT ([Milesight](https://www.milesight.com/iot/product/lorawan-gateway/ug65)) | 4 x Cortex-A53, 1,5 GHz | 512 MB |
| Siemens SIMATIC IOT2050 | IoT gateway; không nêu MQTT ([trang sản phẩm](https://www.siemens.com/en-us/products/simatic-industrial-computing/iot2050/), [tài liệu, 1.2](https://cache.industry.siemens.com/dl/files/016/109779016/att_1018122/v2/iot2050_operating_instructions_en_en-US.pdf)) | TI AM6528 hoặc AM6548, 1 GHz | 1 hoặc 2 GB |
| Moxa UC-8100A-ME-T | IIoT gateway; không nêu MQTT ([data sheet, tr. 2](https://moxa.com/getmedia/11085ce9-ac8b-4a2f-b7ea-0bc95ce9b820/moxa-uc-8100a-me-t-series-datasheet-v3.2.pdf)) | Cortex-A8, 1 GHz | 1 GB |
| MultiTech Conduit | gateway cho IoT công nghiệp; không nêu MQTT ([data sheet](https://multitech.com/wp-content/uploads/86002282.pdf)) | ARM9, 400 MHz | in là "128X16 MB DDR" (256 MB nếu là 128M x 16 bit) |
| Raspberry Pi 3 B+ | publisher và subscriber MQTT trong testbed của bộ dữ liệu ([Bảng 3](https://doi.org/10.1016/j.comnet.2023.109809), [trang sản phẩm](https://www.raspberrypi.com/products/raspberry-pi-3-model-b-plus/)) | 4 x Cortex-A53, 1,4 GHz | 1 GB |

- (c) *Đã đo:* phần việc của một gateway trong một tiến trình riêng, trên một nhân, chỉ với các dòng của chính nó; rồi gateway lớn nhất (69.578 dòng)
  khi giới hạn bộ nhớ của tiến trình.

| Phần việc của một gateway | Bộ nhớ đỉnh | Chạy xong với | Không chạy được với |
|---|---|---|---|
| FedDP-Marginal với SecAgg+, cả lần chạy (MGr-eps5, 15 gateway của 3 seed) | 239 đến 314 MB | 512 MB | 256 MB |
| CVAE, một vòng (B3, gateway lớn nhất) | 299 đến 301 MB | 512 MB | 256 MB |
| CVAE với DP-SGD, một vòng (M3o-t28-eps5, batch 512, lớp 64 và 32, gateway lớn nhất) | 417 đến 418 MB | 512 MB | 256 MB |
| CVAE với DP-SGD, một vòng (M1d-t18-eps1, batch 1024, lớp 64 và 32, gateway lớn nhất) | 464 đến 469 MB | 512 MB | 256 MB |
| CVAE với DP-SGD, một vòng (M1-eps5, batch 256, lớp 256 và 128, gateway lớn nhất) | 632 đến 635 MB | 1 GB | 512 MB |
| CVAE với DP-SGD, một vòng (M1o-t3-eps10, batch 1024, lớp 128 và 64, gateway lớn nhất) | 661 đến 694 MB | 1 GB | 512 MB |

- (d) *Cách đọc:* phần việc vừa với bộ nhớ của các thiết bị có từ 1 GB. Với 512 MB, các lần chạy không có DP-SGD vừa, còn
  trong các lần có DP-SGD chỉ hai lần dùng mạng nhỏ hơn vừa. Với 256 MB thì không phần nào chạy được với code hiện tại.
  - Hệ điều hành và MQTT broker cần thêm bộ nhớ bên cạnh, và không nằm trong các số này.
  - Phần cứng của gateway làm đổi thời gian và bộ nhớ, không làm đổi điểm số, nên không chạy lại lần nào.
- (e) *Chưa mô phỏng hoặc chưa đo:* bộ xử lý chậm hơn của gateway, độ trễ mạng, việc bắt gói và trích đặc trưng. Phép đo chạy trên Windows với bộ xử lý
  x86, không phải Linux trên ARM.
- (f) *Nguồn của các số:* script chạy tay, không phải một lệnh của repo này. Các vector của FedDP-Marginal trùng với những gì các gateway đã gửi trong
  các run đã ghi.

**Bằng chứng:** `src/ppfeddata/fl/mg_app.py`, `src/ppfeddata/fl/run.py` (tài nguyên của client), `artifacts/MGr-eps5_*`, `artifacts/B3_1`, `artifacts/M1-eps5_1`,
`artifacts/M1d-t18-eps1_1`, `artifacts/M3o-t28-eps5_1`, `artifacts/M1o-t3-eps10_1`

[quay lại dòng trong bảng](#row-c34)
