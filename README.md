# RuleGap
Finds the gaps in money-transfer rules for fintech risk teams, before fraudsters do.

- Tài liệu: `docs/spec.md`, `docs/hld.md`, `docs/architecture.md`, `CONVENTION.md`, `docs/product-plan.md`.
- Công nghệ: Python 3.12, FastAPI, Jinja2 + HTMX, SQLAlchemy 2.0 + SQLite, Pydantic v2, httpx, Argon2, Docker Compose + Caddy.

## Chủ đề

An ninh mạng: phát hiện lỗ hổng logic nghiệp vụ trong luật chống chiếm tài khoản (chuyển tiền, hạn mức, người nhận mới). Máy dò tính toán xác định (không dùng AI) tìm chuỗi hành động của kẻ gian lợi dụng chỗ luật mơ hồ hoặc chồng chéo, rồi báo mức mất tối đa bằng số tiền cụ thể.

## Thành viên và phân công

| Thành viên | Phần việc |
|---|---|
| Hoàng | Lõi tính toán: `engine`, `domain` (combos, resolver, baseline, scan, catalog, merge), `seed`, kiểm thử engine và acceptance |
| Hùng | Sản phẩm: `domain` phần văn bản và lược đồ luật, `ai`, `access`, `storage`, `app`, `web`, `settings`, `deploy` |

## Chạy trên máy

```bash
python3.12 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
set -a; . ./.env; set +a
uvicorn rulegap.web.main:app --reload
```

Biến môi trường chính: `GEMINI_API_KEY` (khóa chỉ nằm ở máy chủ, không vào repo), `AI_MODEL`. Xem `.env.example`.

Kiểm tra trước khi push: `deploy/predeploy.sh`. Triển khai: `deploy/deploy.sh` trên máy chủ (architecture 10).

## Kiểm thử

Trên Windows thay `python` bằng `.venv/Scripts/python`.

```bash
python -m ruff format --check .
python -m ruff check .
python -m pytest -q
```

Ví dụ 50.000.000 đ của spec mục 9 là kiểm thử nghiệm thu (`tests/acceptance/test_spike_50m.py`): máy dò phải tự tính ra kết quả, không ghi sẵn đáp án.

## Thư viện mã nguồn mở

Phiên bản ghim trong `requirements.txt` và `requirements-dev.txt`. Giấy phép lấy từ metadata của gói đã cài.

| Tên | Phiên bản | Giấy phép |
|---|---|---|
| pydantic | 2.14.4 | MIT |
| fastapi | 0.165.0 | MIT |
| starlette | 1.10.0 | BSD-3-Clause |
| uvicorn | 0.55.0 | BSD-3-Clause |
| jinja2 | 3.1.6 | BSD (theo classifier; BSD-3-Clause) |
| python-multipart | 0.0.34 | Apache-2.0 |
| itsdangerous | 2.2.0 | BSD (theo classifier; BSD-3-Clause) |
| sqlalchemy | 2.1.9 | MIT |
| httpx | 0.29.0 | BSD-3-Clause |
| argon2-cffi | 25.1.0 | MIT |
| pytest (chỉ dev) | 9.2.0 | MIT |
| ruff (chỉ dev) | 0.17.6 | MIT |
| htmx (`rulegap/web/static/htmx.min.js`, chép sẵn) | 2.0.4 | 0BSD (giấy phép của kho htmx; tệp nén không kèm dòng giấy phép) |

Mã của RuleGap dùng giấy phép MIT (xem `LICENSE`).

## Công cụ AI đã dùng

Trong sản phẩm:
- Gemini API (Google) qua endpoint tương thích OpenAI, mô hình `gemini-3.5-flash-lite` (đặt bằng `AI_MODEL`), cho 3 việc: chuyển văn bản luật thành luật có cấu trúc, tìm chỗ mơ hồ, đề xuất bản vá.
- Máy dò (`engine`) không dùng AI. Số tiền trong báo cáo do máy dò tính. Nội dung do AI tạo có nhãn "AI đề xuất".

Trong quá trình phát triển:
- Claude Code (Anthropic), cả hai thành viên dùng để viết mã, kiểm thử và tài liệu. Các commit phía sản phẩm do phiên Claude Code tạo và ký tên "Claude".
- Một mô hình quyết định dựa trên LLM (Perplexity qua MCP) dùng làm người rà soát thêm.

## Tài sản có sẵn

- Mã làm trước cuộc thi: [[Hoàng xác nhận]]. Spec (F14.1) và HLD nêu: nếu dùng lại mã từ spike thì phải khai báo spike là tài sản có sẵn. Trong repo, "SPIKE_50M" chỉ là tên một cấu hình dò (`engine/config.py`) khớp ví dụ spec mục 9; tài liệu không cho biết mã spike có được dùng lại hay không.
- Thư viện bên thứ ba chép sẵn trong repo: `htmx.min.js` (xem bảng trên).
- Mọi mục không liệt kê ở đây được hiểu là tạo ra trong thời gian cuộc thi.

## Dữ liệu

- Mọi bộ luật và mẫu (`seed/`) là tổ chức hư cấu và khách hàng mô phỏng. Không có dữ liệu cá nhân hay dữ liệu doanh nghiệp thật; lược đồ không có trường danh tính khách hàng (spec S2).
- Màn hình dán nhắc người dùng chỉ dán luật của tổ chức hư cấu. Dữ liệu định danh được che trước khi lưu và trước khi gửi AI; AI chỉ nhận văn bản đã che (F2.11).
- Đánh giá có người đọc (spec E2 cách 4, mức P2): [[Hoàng/Hùng xác nhận]] có thực hiện hay không. Nếu có, ghi tại đây: người đọc là sinh viên, không phải chuyên viên; ẩn danh; có đồng ý.
