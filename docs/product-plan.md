# RuleGap: Phần sản phẩm (Người B)

- Phiên bản: 1.0. Ngày: 02/12/2026. Người giữ: Hùng.
- Căn cứ: spec v0.7, HLD 1.3, architecture 1.3, CONVENTION 1.3. Tài liệu này chỉ ghi cách phần sản phẩm được dựng, các điểm nối với lõi tính toán, và chỗ lệch nhỏ so với architecture. Khi lệch nhau, các tài liệu kia thắng.

## 1. Bản đồ mã

| Gói | Tệp | Việc |
|---|---|---|
| `domain` | `masking.py` | Che dữ liệu định danh (F2.11, HLD 7) |
| | `money_parser.py` | Đọc số tiền tiếng Việt → đồng, hoặc *cần nhập lại* (F2.7, F2.8) |
| | `quote_check.py` | Kiểm trích dẫn nguyên văn sau chuẩn hóa khoảng trắng, dấu ngoặc (HLD 5.1) |
| | `sentences.py` | Tách câu, phân loại câu (HLD 3.1, 5.2) |
| | `draft.py` | Luật nháp, bảng trường `FIELD_SPECS`, đầu ra AI → nháp, sửa (F3.2, F3.3), F2.9, NQ ngầm định, bản vá |
| | `confirm.py` | `confirm`: đường duy nhất từ nháp sang phiên bản (F3.1, B6) |
| `storage` | `models.py`, `db.py`, `repos/` | SQLAlchemy, SQLite WAL, `BEGIN IMMEDIATE`; `version`, `rule` không sửa được |
| `access` | `accounts.py`, `permissions.py`, `usage.py`, `ip_limit.py` | Tài khoản Argon2, kiểm quyền một hàm, lượt AI và trần chi, giới hạn IP |
| `ai` | `adapter.py`, `gateway.py`, `tasks/`, `prompts/` | Giao thức tương thích OpenAI, cổng AI, ba tác vụ |
| `app` | một tệp mỗi nhóm use case | `extract`, `drafts`, `versions`, `runs`, `report`, `detail`, `patches`, `importing`, `samples`, `startup`, `runner` |
| `web` | `routes_*.py`, `templates/`, `texts.py` | Route mỏng, Jinja + HTMX, chuỗi tiếng Việt |
| `deploy` | Dockerfile, compose, Caddyfile, `predeploy.sh`, `deploy.sh`, `crontab` | Architecture 9, 10 |

## 2. Điểm nối với lõi tính toán (CONVENTION 5.2, 5.3)

Phía sản phẩm chỉ gọi mã của Hoàng qua `app/engine_port.py`:

```
EnginePort(scan_combo, replay, catalog_points, merge_points,
           build_combos, baseline_loss, find_gaps)
```

- `ENGINE_MODE=real` (mặc định) trỏ vào `domain.scan`, `domain.catalog`, `domain.merge`, `domain.combos`, `domain.baseline`.
- `ENGINE_MODE=fake` trỏ vào `app/fake_engine.py`: đúng dạng hợp đồng, tất định, số liệu không có nghĩa. Báo cáo hiện dòng cảnh báo đỏ. Lần chạy giả có `engine_version` dạng `fake:…`, nên khóa lần chạy khác hẳn và kết quả giả không bao giờ được dùng lại như kết quả thật (X6, N2.3).
- Bước ghép là đặt `ENGINE_MODE=real`. Không sửa gì khác.

### Việc Hoàng cần biết khi ghép

1. `build_combos` với danh sách chỗ mơ hồ rỗng: phía sản phẩm tự dùng một tổ hợp rỗng `((),)` nếu hàm trả về không có tổ hợp nào.
2. `find_gaps` được gọi lúc ghi kết quả (tạo ca hồi quy, F9.1) và lúc dựng báo cáo; `baseline_loss` lúc dựng báo cáo.
3. `replay` chưa có thì báo cáo bỏ qua phần ca hồi quy, không lỗi; trang phát lại (F7) thì cần hàm này.
4. Áp tổ hợp cũ (HLD 3.4) và mang chỗ AI sang (HLD 3.5) đang nằm tạm ở `app/carryover.py`, có test ở `tests/app/test_carryover_and_pool.py`. HLD xếp chúng vào Lõi miền (combos, merge). Nếu muốn chuyển sang `domain`, thêm chữ ký vào hợp đồng 5.2 rồi trỏ `EnginePort` vào.
5. Luật NQ ngầm định (spec 3.3) được thêm lúc tạo nháp (`domain.draft.ensure_nq_rule`), vì phiên bản bất biến (B6) nên không thêm sau T2 được.

### Định dạng `seed/*.json` (phần của Hoàng)

Mỗi tệp là một `SampleDoc` (`app/samples.py`); nạp lúc khởi động, mẫu đã có thì bỏ qua. Mẫu tạm viết tay: `tests/fixtures/seed/sample_temp.json`.

| Trường | Nghĩa |
|---|---|
| `key` | khóa mẫu, `[a-z0-9-]+`, không đổi |
| `title`, `source_text` | tên hiển thị, văn bản gốc (được che lại khi nạp) |
| `rules` | luật theo lược đồ chung (`RuleDoc`), `origin: "ai"` cho đầu ra AI đã lưu |
| `evidence` | tùy chọn: mã luật → trường → đoạn chữ gốc |
| `unrepresentable`, `not_rule` | câu không biểu diễn được (kèm lý do), câu không phải luật |
| `ai_points` | chỗ mơ hồ AI đã lưu: `rule_code`, `dimension` (CD1–CD5 hoặc `other`), `quote`, `note`; đi qua đúng bộ kiểm của T3b |
| `patch` | bản vá đã lưu: `sentence_vi`, `targets`, `changes` (`op`, `rule`) |

## 3. Thêm so với architecture 6.1

| Bảng | Cột | Lý do |
|---|---|---|
| `ruleset` | `title`, `sample_key` | tên hiển thị; khóa mẫu trong `seed/` |
| `draft_rule` | `needs_input` | trường *cần nhập lại* (F2.8) |
| `ai_call` | `quota_day` | ngày của lượt đang giữ chỗ, để hoàn lượt lúc khởi động (HLD 6.3) |
| `run` | `total_combos`, `created_at` | F5.1; thứ tự gửi lại |
| `patch_proposal` | `result_version_id` | phiên bản tạo ra khi xác nhận bản vá (F8.5) |

Giữ chỗ lượt, giữ chỗ chi phí và thêm hàng `ai_call` `pending` nằm trong cùng một giao dịch `BEGIN IMMEDIATE`, nên mọi khoản giữ chỗ luôn có một hàng để chốt khi khởi động lại (N9.5). Lần thử lại do sai lược đồ là một hàng `ai_call` riêng với `counted = false` (F2.6).

## 4. Luồng và route

| Route | Use case | Giới hạn IP (8.3) |
|---|---|---|
| `GET /`, `GET /versions/{id}` | danh sách mẫu, trang phiên bản | không |
| `POST /samples/{ruleset_id}/run` | `runs.start_sample_run` | có |
| `POST /register`, `POST /login` | `auth.register`, `auth.login` | có |
| `POST /rulesets/preview` | `extract.preview` | không |
| `POST /rulesets` | `extract.extract_rules` | có |
| `POST /drafts/{id}/rules/{code}`, `…/status`, `POST /drafts/{id}/confirm` | `drafts.*` | không |
| `POST /versions/{id}/ambiguities` | `versions.find_ambiguities` | có |
| `POST /versions/{id}/selections` | `versions.choose_readings` | không |
| `POST /versions/{id}/runs` | `runs.start_run` | có |
| `POST /versions/{id}/patches` | `patches.propose_patches` (lỗ hổng của `run_id` trong form) | có |
| `POST /patches/{id}/confirm` | `patches.confirm_patch` | có |
| `GET /runs/{id}`, `GET /runs/{id}/status`, `GET /runs/{id}/combos/{i}` | `report`, `run_status`, `detail` | không |
| `GET/POST /admin/rulesets/import` | `importing.import_ruleset`; 404 với tài khoản ngoài đội | không |
| `GET /health` | `health.healthy` | không |

- Chỗ mơ hồ danh mục tính ngay khi xác nhận bộ luật (T3a không gọi AI), nên chạy được ngay; nút "Tìm chỗ mơ hồ" chạy danh mục + AI (F4.1, F4.2).
- Chạy một phiên bản đã có bản vá xác nhận thì chạy luôn phiên bản sau vá với tổ hợp cũ, cùng năng lực và cấu hình dò, để báo cáo luôn có trước và sau (F5.8, F5.9).

## 5. Chạy trên máy

```bash
python3.12 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env   # ENGINE_MODE=fake tới bước ghép; SEED_DIR=tests/fixtures/seed để có mẫu tạm
set -a; . ./.env; set +a
uvicorn rulegap.web.main:app --reload
```

Không có `GEMINI_API_KEY` thì phần AI báo lỗi, phần còn lại vẫn chạy. Kiểm tra trước khi push: `deploy/predeploy.sh`.

## 6. Chỗ làm tạm (`# shortcut:`), rà trước `v1.0.0`

- `ai/gateway.py`: số token đầu vào ước lượng bằng số ký tự (cận trên) để giữ chỗ chi phí.
- `app/runner.py`: đọc thuộc tính riêng của `ProcessPoolExecutor` để kiểm pool còn sống và dừng tiến trình con quá giờ (Python 3.12 chưa có API công khai).
- `app/carryover.py`: xem mục 2, ý 4.
- Thông báo lỗi lược đồ ở trang nạp F15 (chỉ tài khoản đội thấy) là thông điệp gốc của Pydantic, tiếng Anh.
