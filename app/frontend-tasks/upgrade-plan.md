# UniPath UI/UX V2.5 — Kế hoạch thực hiện từng step

Spec: [ui-ux-v2.5.md](../frontend-spec/ui-ux-v2.5.md) · Branch: `feat/streamlit-frontend`

> Theo yêu cầu hiện tại, thực hiện các step nhưng chưa tạo commit hoặc push.

## Cách dùng
- Làm lần lượt, mỗi lần **một step**. Step xong khi test xanh và đạt điều kiện "Xong khi", rồi commit và tick ở bảng tiến độ.
- Lệnh test: `python -m pytest tests/app -q` (mốc ban đầu: 82 pass).
- `app/` không import `src/`, không tính lại metric, không sửa `data/app/`, không thêm package.
- Đổi chữ hoặc bố cục thì sửa test trong cùng commit. Không xóa hay nới lỏng test chỉ để cho qua.
- Step dựa trên mô tả ở mục 3–8 của spec. Mã U/L chỉ có tên thì không tự suy diễn thêm việc.
- Câu tóm tắt và 4 thẻ KPI (spec 3.1) là đề xuất: được duyệt rồi mới làm S12.

Giao cho agent: `Đọc app/frontend-tasks/ui-v2.5-plan.md, làm step S<nn>, chạy test, commit rồi dừng.`

## Tiến độ

- [x] **S00** (GĐ0) Chuẩn bị branch và mốc test
- [x] **S01** (GĐ0) Dọn `GLOBAL_CSS`
- [x] **S02** (GĐ0) Bật CSS
- [x] **S03** (GĐ0) Footer chịu lỗi
- [x] **S04** (GĐ1) Helper format số và nhãn
- [x] **S05** (GĐ1) Nhãn plain English
- [x] **S06** (GĐ1) Đếm động và tên dài
- [x] **S07** (GĐ2) Khung Heads-up trung tính
- [x] **S08** (GĐ3) Một quy ước hòa
- [x] **S09** (GĐ3) `build_row_summary()`
- [x] **S10** (GĐ3) Câu tóm tắt và 4 thẻ KPI
- [x] **S11** (GĐ3) Bảng, expander và Copy summary
- [x] **S12** (GĐ3) Biểu đồ
- [x] **S13** (GĐ4) Ba câu hỏi ở Tab 2
- [x] **S14** (GĐ4) Tab About
- [x] **S15** (GĐ5) Màu Ridge
- [x] **S16** (GĐ5) `st.fragment`
- [x] **S17** (GĐ5) Query params và Reset
- [ ] **S18** (GĐ5) CI (workflow ready; remote run awaits push)
- [x] **S19** (GĐ5) Nghiệm thu trực quan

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

- [x] `Covers {N} programs at {M} universities` từ `nunique()` của `program_id`, `university`
- [x] Bỏ số `36`/`12` viết cứng trong `PROJECT_OVERVIEW`
- [x] Cho xuống dòng với tên trường/ngành dài nhất

**Xong khi:** Fixture hiện đúng số (7 chương trình, 7 trường); tên dài hiển thị trong selector ở 375px, không tràn ngang; test webapp xanh.

**Commit:** `feat: dynamic coverage caption`

## S07 — Khung Heads-up trung tính

**Giai đoạn:** GĐ2 · **File:** `app/row_warnings.py`, `app/tab1.py`, `tests/app/test_row_warnings.py`, `test_frontend_acceptance.py`

- [x] Viết lại `text` theo: chuyện gì xảy ra → đọc dự báo thế nào; giữ nguyên `code`
- [x] Gom vào một khung `ℹ️`, viền slate-blue, hai nhóm `Why this row is different` và `Note`
- [x] Không dùng `less reliable`
- [x] Sửa các assert so chuỗi

**Xong khi:** Một khung duy nhất cho row warnings; 94 test app xanh, xác nhận một panel ở trình duyệt và không tràn ngang tại 375px.

**Commit:** `feat: neutral heads-up panel`

## S08 — Một quy ước hòa

**Giai đoạn:** GĐ3 · **File:** `app/tab1_logic.py`, `tests/app/test_tab1_logic.py`

- [x] `find_best_methods()` dùng `TIE_TOL` như `data_loader.forecast_table()`
- [x] Đổi `★ Best on row` → `★ Closest on this row`, ghi `in hindsight, this row only` (`app/tab1.py`)
- [x] Thêm test hai sai số lệch nhau dưới `TIE_TOL`

**Xong khi:** Sai số lệch nhau dưới `TIE_TOL` cùng được đánh dấu; 96 test app xanh.

**Commit:** `fix: consistent tie rule`

## S09 — `build_row_summary()`

**Giai đoạn:** GĐ3 · **File:** `app/tab1_logic.py`, `app/data_loader.py`, `tests/app/test_tab1_logic.py`

- [x] Viết test trước theo Data Contract (spec mục 3)
- [x] Đổi `_na_reason` thành `na_reason` để dùng lại
- [x] Hàm thuần, không gọi `st.*`, không trừ hay quy đổi điểm
- [x] Test: thang 30, thang 40, thiếu dòng PM, 2023, `alternate`

**Xong khi:** Contract giữ nguyên cutoff, forecast và metric được lưu (không tính lại); 101 test app xanh.

**Commit:** `feat: row summary data contract`

## S10 — Câu tóm tắt và 4 thẻ KPI

**Giai đoạn:** GĐ3 · **File:** `app/tab1.py`, `test_tab1_apptest.py`

- [x] Thứ tự: filter → ngữ cảnh `Trường · Ngành · Tổ hợp · Năm` → câu tóm tắt → 4 thẻ → Heads-up
- [x] Dùng mẫu đã duyệt và `st.columns(4)`
- [x] Câu tóm tắt tối đa `72ch`

**Xong khi:** Bốn KPI khớp dữ liệu bảng (cutoff thang gốc; sai số thang 30), N/A khi thiếu; 103 test app xanh; xác nhận không tràn ở 1280px và 375px.

**Commit:** `feat: conclusion-first program view`

## S11 — Bảng, expander và Copy summary

**Giai đoạn:** GĐ3 · **File:** `app/tab1.py`, `test_tab1_apptest.py`

- [x] Sau biểu đồ: `Copy summary` → expander `All five methods` → expander `How percentile mapping got this number`
- [x] Ẩn cột `Availability reason` khi không có N/A
- [x] `Copy summary` dùng `st.code`, có ngữ cảnh lọc và `Backtest result, not a forecast.`
- [x] Tách `render_tab1()` thành các hàm nhỏ

**Xong khi:** Copy có context/caveat, bảng ẩn hoặc hiện lý do N/A đúng trường hợp; 105 test app xanh; xác nhận DOM xếp sau biểu đồ.

**Commit:** `feat: copy summary and expanders`

## S12 — Biểu đồ

**Giai đoạn:** GĐ3 · **File:** `app/charts.py`, `app/tab1.py`, `tests/app/test_tab1_charts.py`

- [x] Lịch sử: mặc định hiện Actual, B1, PM; còn lại `visible="legendonly"`
- [x] `build_pm_mapping_chart()` trả 2 figure, đặt trong `st.columns(2)`, giữ `p_prev` và trục y `0–1`
- [x] Tooltip, font, legend đồng nhất; bỏ nút modebar chọn vùng thừa
- [x] Empty state rõ khi thiếu dòng PM

**Xong khi:** 375px xếp dọc, không tràn ngang; test biểu đồ xanh; trình duyệt xác nhận layout 1280px/375px.

**Commit:** `feat: chart polish`

## S13 — Ba câu hỏi ở Tab 2

**Giai đoạn:** GĐ4 · **File:** `app/tab2.py`, `app/tab2_logic.py`, `app/ui_constants.py`, test

- [x] Kết luận RQ1–RQ3 theo spec mục 4, kèm `n` và test set
- [x] RQ2: nhóm/năm MAE cao nhất hiện `n` ngay cạnh
- [x] RQ3: cảnh báo không so với RQ1 và `RIDGE_HYBRID_SENSITIVITY_NOTE` nằm ngoài expander
- [x] Bỏ tiền tố `F6 —`, `F7`, `F7.3`
- [x] Sửa assert giao diện và kiểm tra constants liên quan

**Xong khi:** Kết luận được tạo từ các metric/CI đã xuất, kèm test set và `n`; 24 test Tab 2 xanh.

**Commit:** `feat: three-question results tab`

## S14 — Tab About

**Giai đoạn:** GĐ4 · **File:** `app/webapp.py`, `app/tab2.py`, `app/about_content.py`, `app/frontend-spec/*`, test

- [x] Chuyển `PROJECT_OVERVIEW`, `CONCLUSIONS`, `GLOSSARY` sang tab thứ ba `About`
- [x] Mục `Technical notes` giới hạn dòng đọc ở `70ch`
- [x] Test đối chiếu số then chốt với `data/app/`; số chỉ có trong notebook thì ghi rõ
- [x] Sửa assert tên tab và nội dung About

**Xong khi:** 3 tab, nội dung About tách riêng, 7 test shell/About liên quan xanh.

**Commit:** `feat: about tab`

## S15 — Màu Ridge

**Giai đoạn:** GĐ5 · **File:** `app/ui_constants.py`

- [x] `SERIES_COLORS["Ridge"] = "#C2410C"`, giữ tên `SERIES_COLORS`/`SERIES_STYLES`

**Xong khi:** Tương phản ≥ 3:1 trên nền trắng; test kiểm tra màu và tỷ lệ tương phản xanh.

**Commit:** `fix: Ridge color contrast`

## S16 — `st.fragment`

**Giai đoạn:** GĐ5 · **File:** `app/tab1.py`, `app/tab2.py`, test

- [x] Bọc `render_tab1`, `render_tab2`
- [x] Kiểm tra tương tác filter và tab khác vẫn giữ nguyên trạng thái

**Xong khi:** Test xanh, filter vẫn cascade đúng.

**Commit:** `perf: rerun tabs independently`

## S17 — Query params và Reset

**Giai đoạn:** GĐ5 · **File:** `app/tab1.py`, `test_tab1_apptest.py`

- [x] Đọc/ghi `st.query_params` cho trường, ngành, tổ hợp, năm
- [x] Giá trị sai thì quay về mặc định
- [x] Nút `Reset filters` xóa state và params

**Xong khi:** URL hợp lệ mở đúng dòng; URL không hợp lệ dùng mặc định; Reset xóa filter params, đã xác nhận trong trình duyệt.

**Commit:** `feat: shareable filters and reset`

## S18 — CI

**Giai đoạn:** GĐ5 · **File:** `.github/workflows/frontend-ci.yml`

- [x] Thêm `cache: pip` và `cache-dependency-path: app/requirements.txt`

**Xong khi:** Workflow YAML đã parse hợp lệ; chưa xác nhận CI từ GitHub vì chưa push theo yêu cầu.

**Commit:** `ci: cache frontend dependencies`

## S19 — Nghiệm thu trực quan

**Giai đoạn:** GĐ5 · **File:** `README.md`, `app/README.md`, `app/frontend-tasks/todo.md`

- [x] Kiểm tra ở 1280px và 375px; `documentWidth` khớp viewport, chụp ảnh hai kích thước
- [x] Dùng phím mũi tên chuyển tab; xác nhận legend, tooltip biểu đồ và tên trường/ngành dài
- [x] Kiểm tra dữ liệu thật: dòng 2023 `alternate`, dòng thang 40 và dòng có đủ forecast
- [x] Cập nhật tiến độ trong README và ghi rõ CI/deploy còn chờ

**Xong khi:** Checklist UX9 đạt; 113 test trong `tests/app` xanh. CI từ GitHub và deploy vẫn chờ push được duyệt.

**Commit:** `docs: record visual acceptance`