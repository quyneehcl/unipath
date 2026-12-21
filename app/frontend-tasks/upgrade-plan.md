# UniPath UI/UX V2.5 — Kế hoạch thực hiện từng step

Spec: [ui-ux-v2.5.md](../frontend-spec/ui-ux-v2.5.md) · Branch: `feat/streamlit-frontend`

## Cách dùng
- Làm lần lượt, mỗi lần **một step**. Step xong khi test xanh và đạt điều kiện "Xong khi", rồi commit và tick ở bảng tiến độ.
- Lệnh test: `python -m pytest tests/app -q` (mốc ban đầu: 82 pass).
- `app/` không import `src/`, không tính lại metric, không sửa `data/app/`, không thêm package.
- Đổi chữ hoặc bố cục thì sửa test trong cùng commit. Không xóa hay nới lỏng test chỉ để cho qua.
- Step dựa trên mô tả ở mục 3–8 của spec. Mã U/L chỉ có tên thì không tự suy diễn thêm việc.
- Câu tóm tắt và 4 thẻ KPI (spec 3.1) là đề xuất: được duyệt rồi mới làm S12.

Giao cho agent: `Đọc app/frontend-tasks/ui-v2.5-plan.md, làm step S<nn>, chạy test, commit rồi dừng.`

## Tiến độ

- [ ] **S00** (GĐ0) Chuẩn bị branch và mốc test
- [x] **S01** (GĐ0) Dọn `GLOBAL_CSS`
- [x] **S02** (GĐ0) Bật CSS
- [x] **S03** (GĐ0) Footer chịu lỗi
- [x] **S04** (GĐ1) Helper format số và nhãn
- [ ] **S05** (GĐ1) Nhãn plain English
- [ ] **S06** (GĐ1) Đếm động và tên dài
- [ ] **S07** (GĐ2) Khung Heads-up trung tính
- [ ] **S08** (GĐ3) Một quy ước hòa
- [ ] **S09** (GĐ3) `build_row_summary()`
- [ ] **S10** (GĐ3) Câu tóm tắt và 4 thẻ KPI
- [ ] **S11** (GĐ3) Bảng, expander và Copy summary
- [ ] **S12** (GĐ3) Biểu đồ
- [ ] **S13** (GĐ4) Ba câu hỏi ở Tab 2
- [ ] **S14** (GĐ4) Tab About
- [ ] **S15** (GĐ5) Màu Ridge
- [ ] **S16** (GĐ5) `st.fragment`
- [ ] **S17** (GĐ5) Query params và Reset
- [ ] **S18** (GĐ5) CI
- [ ] **S19** (GĐ5) Nghiệm thu trực quan

## S00 — Chuẩn bị branch và mốc test

**Giai đoạn:** GĐ0 · **File:** (không sửa code)

- [x] `git checkout feat/streamlit-frontend`
- [x] `git fetch origin && git merge origin/main` để branch không tụt sau `main`
- [x] `pip install -r app/requirements.txt pytest`
- [x] Chạy test; chạy `streamlit run app/webapp.py` và chụp màn hình ở 1280px và 375px

**Xong khi:** 82 pass, có ảnh "trước khi sửa".

## S01 — Dọn `GLOBAL_CSS`

**Giai đoạn:** GĐ0 · **File:** `app/ui_constants.py`

- [x] Trên trình duyệt, xác nhận tab là `div[role="tab"][data-testid="stTab"]`; selector đổi theo DOM thực tế
- [x] Bỏ class `.up-*` không dùng và màu vàng/mint/coral/gradient
- [x] Màu theo `config.toml`/`UI_TOKENS`; thêm `:focus-visible`, `tabular-nums`, vùng bấm ≥ 44px
- [x] Đổi màu chữ phụ để đạt ≥ 4.5:1 cả trên nền `#EEF5FF` (đạt 6.91:1)

**Xong khi:** Test xanh; CSS chưa cần hiển thị. Hoàn tất S01; CSS chưa được bật.

**Commit:** `style: clean up global CSS`

## S02 — Bật CSS

**Giai đoạn:** GĐ0 · **File:** `app/webapp.py`

- [x] Gọi `st.markdown(GLOBAL_CSS, unsafe_allow_html=True)` sau `set_page_config`
- [x] Xóa `inject_custom_css()`
- [x] Kiểm tra ở 1280px và 375px: tab có style, trang không tràn ngang

**Xong khi:** Test xanh; tab có style đúng, không cuộn ngang. Hoàn tất S02.

**Commit:** `fix: inject global CSS`

## S03 — Footer chịu lỗi

**Giai đoạn:** GĐ0 · **File:** `app/webapp.py`, `tests/app/test_webapp.py`

- [x] Giữ việc đọc `commit`, `exported_at` từ `metadata.json`
- [x] Format `exported_at` dễ đọc; parse lỗi thì hiện chuỗi gốc
- [x] Thêm test cho ngày sai định dạng

**Xong khi:** Metadata thiếu hoặc sai không làm app crash; 84 test app xanh.

**Commit:** `fix: tolerate bad export timestamp`

## S04 — Helper format số và nhãn

**Giai đoạn:** GĐ1 · **File:** `app/ui_constants.py`, `app/tab1_logic.py`, `app/tab2_logic.py`, test tương ứng

- [x] Thêm `METHOD_LABELS`, `METRIC_LABELS`, `COMBO_HELP`
- [x] Một helper: điểm 2 chữ số, `PM − B1` 3 chữ số, dấu âm `−`, thiếu → `N/A`
- [x] Logic vẫn trả mã (`B1`, `PM`); chỉ đổi sang nhãn ở tầng UI

**Xong khi:** Có test cho số âm và giá trị thiếu; 86 test app xanh.

**Commit:** `refactor: shared labels and number formatting`

## S05 — Nhãn plain English

**Giai đoạn:** GĐ1 · **File:** `app/tab1.py`, `app/tab1_logic.py`, `app/data_loader.py`, `app/tab2.py`, `app/charts.py`, `app/webapp.py`, test

- [x] `By program` → `Program explorer`; `Test year` → `Admission year`
- [x] `(non-main)` → `(alternate)` kèm `help=`, sửa cả `get_filter_options()` và `data_loader.combos()`
- [x] Mã khối chưa đối chiếu hiện `Subject group <code>`
- [x] Áp `METHOD_LABELS`, `METRIC_LABELS` cho bảng và biểu đồ
- [x] Sửa assert trong `test_webapp.py`, `test_tab1_apptest.py`, `test_tab1_logic.py`, `test_frontend_acceptance.py`

**Xong khi:** Giao diện dùng nhãn mới, không còn `(non-main)` hoặc `Test year`; 91 test app xanh; xác nhận không tràn ngang ở 375px.

**Commit:** `feat: plain English labels`

## S06 — Đếm động và tên dài

**Giai đoạn:** GĐ1 · **File:** `app/webapp.py`, `app/tab1.py`, `app/ui_constants.py`, `app/about_content.py`

- [ ] `Covers {N} programs at {M} universities` từ `nunique()` của `program_id`, `university`
- [ ] Bỏ số `36`/`12` viết cứng trong `PROJECT_OVERVIEW`
- [ ] Cho xuống dòng với tên trường/ngành dài nhất

**Xong khi:** Fixture hiện đúng số của fixture; 375px không tràn.

**Commit:** `feat: dynamic coverage caption`

## S07 — Khung Heads-up trung tính

**Giai đoạn:** GĐ2 · **File:** `app/row_warnings.py`, `app/tab1.py`, `tests/app/test_row_warnings.py`, `test_frontend_acceptance.py`

- [ ] Viết lại `text` theo: chuyện gì xảy ra → đọc dự báo thế nào; giữ nguyên `code`
- [ ] Gom vào một khung `ℹ️`, viền slate-blue, hai nhóm `Why this row is different` và `Note`
- [ ] Không dùng `less reliable`
- [ ] Sửa các assert so chuỗi

**Xong khi:** Một khung duy nhất, không còn `st.warning` rời.

**Commit:** `feat: neutral heads-up panel`

## S08 — Một quy ước hòa

**Giai đoạn:** GĐ3 · **File:** `app/tab1_logic.py`, `tests/app/test_tab1_logic.py`

- [ ] `find_best_methods()` dùng `TIE_TOL` như `data_loader.forecast_table()`
- [ ] Đổi `★ Best on row` → `★ Closest on this row`, ghi `in hindsight, this row only` (`app/tab1.py`)
- [ ] Thêm test hai sai số lệch nhau dưới `TIE_TOL`

**Xong khi:** Test hòa đúng.

**Commit:** `fix: consistent tie rule`

## S09 — `build_row_summary()`

**Giai đoạn:** GĐ3 · **File:** `app/tab1_logic.py`, `app/data_loader.py`, `tests/app/test_tab1_logic.py`

- [ ] Viết test trước theo Data Contract (spec mục 3)
- [ ] Đổi `_na_reason` thành `na_reason` để dùng lại
- [ ] Hàm thuần, không gọi `st.*`, không trừ hay quy đổi điểm
- [ ] Test: thang 30, thang 40, thiếu dòng PM, 2023, `alternate`

**Xong khi:** Test mới xanh.

**Commit:** `feat: row summary data contract`

## S10 — Câu tóm tắt và 4 thẻ KPI

**Giai đoạn:** GĐ3 · **File:** `app/tab1.py`, `test_tab1_apptest.py`

- [ ] Thứ tự: filter → ngữ cảnh `Trường · Ngành · Tổ hợp · Năm` → câu tóm tắt → 4 thẻ → Heads-up
- [ ] Dùng mẫu ở spec 3.1 và `st.columns(4)`
- [ ] Câu tóm tắt tối đa `72ch`

**Xong khi:** Số trên thẻ khớp bảng phương pháp.

**Commit:** `feat: conclusion-first program view`

## S11 — Bảng, expander và Copy summary

**Giai đoạn:** GĐ3 · **File:** `app/tab1.py`, `test_tab1_apptest.py`

- [ ] Sau biểu đồ: `Copy summary` → expander `All five methods` → expander `How percentile mapping got this number`
- [ ] Ẩn cột `Availability reason` khi không có N/A
- [ ] `Copy summary` dùng `st.code`, có ngữ cảnh lọc và `Backtest result, not a forecast.`
- [ ] Tách `render_tab1()` thành các hàm nhỏ

**Xong khi:** Chuỗi copy có đủ ngữ cảnh và dòng cảnh báo.

**Commit:** `feat: copy summary and expanders`

## S12 — Biểu đồ

**Giai đoạn:** GĐ3 · **File:** `app/charts.py`, `app/tab1.py`, `tests/app/test_tab1_charts.py`

- [ ] Lịch sử: mặc định hiện Actual, B1, PM; còn lại `visible="legendonly"`
- [ ] `build_pm_mapping_chart()` trả 2 figure, đặt trong `st.columns(2)`, giữ `p_prev` và trục y `0–1`
- [ ] Tooltip, font, legend đồng nhất; bỏ nút modebar thừa
- [ ] Empty state rõ khi thiếu dòng PM

**Xong khi:** 375px xếp dọc; test biểu đồ xanh.

**Commit:** `feat: chart polish`

## S13 — Ba câu hỏi ở Tab 2

**Giai đoạn:** GĐ4 · **File:** `app/tab2.py`, `app/tab2_logic.py`, `app/ui_constants.py`, test

- [ ] Kết luận RQ1–RQ3 theo spec mục 4, kèm `n` và test set
- [ ] RQ2: nhóm/năm MAE cao nhất hiện `n` ngay cạnh
- [ ] RQ3: cảnh báo không so với RQ1 và `RIDGE_HYBRID_SENSITIVITY_NOTE` nằm ngoài expander
- [ ] Bỏ tiền tố `F6 —`, `F7`, `F7.3`
- [ ] Sửa `test_tab2_apptest.py`, `test_ui_constants.py`

**Xong khi:** Không kết luận nào thiếu `n`.

**Commit:** `feat: three-question results tab`

## S14 — Tab About

**Giai đoạn:** GĐ4 · **File:** `app/webapp.py`, `app/tab2.py`, `app/about_content.py`, `app/frontend-spec/*`, test

- [ ] Chuyển `PROJECT_OVERVIEW`, `CONCLUSIONS`, `GLOSSARY` sang tab thứ ba `About`
- [ ] Mục `Technical notes`, dòng đọc `65–75ch`
- [ ] Test đối chiếu số then chốt với `data/app/`; số chỉ có trong notebook thì ghi rõ
- [ ] Sửa assert tên tab và `F8 — About and glossary`

**Xong khi:** 3 tab, test xanh.

**Commit:** `feat: about tab`

## S15 — Màu Ridge

**Giai đoạn:** GĐ5 · **File:** `app/ui_constants.py`

- [ ] `SERIES_COLORS["Ridge"] = "#C2410C"`, giữ tên `SERIES_COLORS`/`SERIES_STYLES`

**Xong khi:** Tương phản ≥ 3:1 trên nền trắng.

**Commit:** `fix: Ridge color contrast`

## S16 — `st.fragment`

**Giai đoạn:** GĐ5 · **File:** `app/tab1.py`, `app/tab2.py`, test

- [ ] Bọc `render_tab1`, `render_tab2`
- [ ] Kiểm tra đổi filter không chạy lại tab kia

**Xong khi:** Test xanh, filter vẫn cascade đúng.

**Commit:** `perf: rerun tabs independently`

## S17 — Query params và Reset

**Giai đoạn:** GĐ5 · **File:** `app/tab1.py`, `test_tab1_apptest.py`

- [ ] Đọc/ghi `st.query_params` cho trường, ngành, tổ hợp, năm
- [ ] Giá trị sai thì quay về mặc định
- [ ] Nút `Reset filters` xóa state và params

**Xong khi:** Mở link có params ra đúng dòng.

**Commit:** `feat: shareable filters and reset`

## S18 — CI

**Giai đoạn:** GĐ5 · **File:** `.github/workflows/frontend-ci.yml`

- [ ] Thêm `cache: pip` và `cache-dependency-path: app/requirements.txt`

**Xong khi:** CI xanh sau khi push.

**Commit:** `ci: cache frontend dependencies`

## S19 — Nghiệm thu trực quan

**Giai đoạn:** GĐ5 · **File:** `README.md`, `app/README.md`, `app/frontend-tasks/todo.md`

- [ ] Chạy checklist UX9 (spec mục 8) ở 1280px và 375px, lưu ảnh
- [ ] Kiểm tra bàn phím, legend, tooltip, tên dài
- [ ] Kiểm tra dòng thật: 2023, `alternate`, thang 40
- [ ] Cập nhật tiến độ trong README

**Xong khi:** Checklist đạt hết, test xanh.

**Commit:** `docs: record visual acceptance`