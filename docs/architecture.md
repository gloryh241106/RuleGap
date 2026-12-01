# RuleGap: Kiến trúc

- Phiên bản: 1.2. Ngày: 01/12/2026.
- Căn cứ: Đặc tả RuleGap v0.6; Thiết kế mức cao (HLD) 1.2.
- Phạm vi: công nghệ, tiến trình, mã nguồn, lưu trữ, luồng thực thi, bảo mật, vận hành và triển khai. Logic nghiệp vụ, bất biến và ngữ nghĩa máy dò thuộc HLD.

---

## 1. Định nghĩa

| Thuật ngữ | Định nghĩa |
|---|---|
| Máy chủ | Một máy ảo (VPS) chạy toàn bộ hệ thống |
| Dịch vụ | Một container trong Docker Compose: `proxy`, `web` |
| Tiến trình web | Tiến trình Uvicorn trong dịch vụ `web`, phục vụ mọi yêu cầu HTTP và giữ bộ chạy |
| Pool tính toán | `ProcessPoolExecutor(max_workers=2)` tạo lúc ứng dụng khởi động, thuộc tiến trình web; mỗi tiến trình con chạy máy dò cho một tổ hợp |
| Bộ chạy | `app/runner.py`: nhận `run_id` dưới dạng background task, chạy lần chạy trên pool tính toán, ghi kết quả |
| Lần chạy | Một hàng trong bảng `run`; đồng thời là đơn vị công việc của bộ chạy |
| Khóa lần chạy | Mã băm SHA-256 của bốn đầu vào lần chạy cùng phiên bản bộ hành trình và phiên bản máy dò, ở dạng JSON chuẩn hóa |
| Phiên bản máy dò | Mã băm SHA-256 của mã nguồn `engine/` và `domain/`, tính lúc build, đóng vào ảnh Docker qua biến môi trường `ENGINE_VERSION`. Sửa tài liệu hay giao diện không đổi giá trị này, nên không làm tính lại 6 lần chạy mẫu |
| Giữ chỗ | Ghi trước vào bộ đếm lượt hoặc sổ chi phí một khoản dự kiến, trong cùng giao dịch với việc kiểm hạn mức |
| Thao tác bị giới hạn | Yêu cầu HTTP tính vào giới hạn theo IP; danh sách ở mục 8.3 |
| Tài khoản đội | Tài khoản có tên đăng nhập nằm trong biến môi trường `TEAM_USERNAMES`; dùng được chức năng nạp F15 |
| Bộ giám sát | Một dòng cron trên máy chủ, gọi `/health` mỗi 5 phút |

Tên trong mã dùng tiếng Anh. Bảng tương ứng với thuật ngữ trong HLD:

| HLD | Mã nguồn |
|---|---|
| Bộ luật | `RuleSet` / bảng `ruleset` |
| Bộ luật nháp | `Draft` / `draft`, `draft_rule` |
| Phiên bản | `Version` / `version` |
| Luật | `Rule` / `rule` |
| Câu đã phân loại | `Sentence` / `sentence` |
| Chỗ mơ hồ | `AmbiguityPoint` / `ambiguity_point` |
| Điểm ngoài mô hình | `OutOfModelPoint` / `out_of_model_point` |
| Lượt gọi AI | `AiCall` / `ai_call` |
| Lần chạy | `Run` / `run` |
| Kết quả tổ hợp | `ComboResult` / `combo_result` |
| Kết quả hành trình | `JourneyResult` / `journey_result` |
| Đề xuất vá | `PatchProposal` / `patch_proposal` |
| Ca hồi quy | `RegressionCase` / `regression_case` |
| Bộ đếm lượt AI | `QuotaCounter` / `quota_counter` |
| Sổ chi phí | `SpendLedger` / `spend_ledger` |
| Cấu hình dò | `ScanConfig` (`engine.config`); hai hằng `DEFAULT_D6`, `SPIKE_50M` |
| Resolver | `domain.resolver.resolve` |
| `xac_nhan` | `domain.confirm.confirm` |
| `tim_kiem`, `mo_phong`, `phat_lai` | `engine.search`, `engine.simulate`, `engine.replay` |
| Một tổ hợp: T5.5 → T6, T7; phát lại một chuỗi | `domain.scan.scan_combo`, `domain.scan.replay` |

---

## 2. Công nghệ

| Lớp | Lựa chọn |
|---|---|
| Ngôn ngữ | Python 3.12 |
| Khung web | FastAPI, chạy bằng Uvicorn (1 tiến trình) |
| Chạy máy dò | `concurrent.futures.ProcessPoolExecutor(max_workers=2)` trong tiến trình web |
| Giao diện | Jinja2 dựng trang phía máy chủ; HTMX cho cập nhật từng phần và hỏi trạng thái |
| Kiểu dữ liệu và kiểm lược đồ | Pydantic v2 (đầu ra AI, lược đồ luật); `dataclass(frozen=True)` trong `engine` |
| Truy cập dữ liệu | SQLAlchemy 2.0 (ORM, đồng bộ) |
| Cơ sở dữ liệu | SQLite, chế độ WAL, `busy_timeout` 5 giây |
| Mô hình AI | Gemini 3.8 Flash (`gemini-3.8-flash`, bản ổn định), Google AI Studio / Gemini API (Q1). Mức suy luận (`reasoning_effort`): `low` cho `extract_rules` (T1); `medium` cho `find_ambiguities` (T3b) và `propose_patches` (T10) |
| Gọi AI | `httpx.AsyncClient`, giao thức chat completions tương thích OpenAI, điểm cuối `https://generativelanguage.googleapis.com/v1beta/openai/`; đầu ra có cấu trúc theo JSON schema (`response_format` kiểu `json_schema`, lược đồ sinh từ mô hình Pydantic của từng tác vụ) |
| Băm mật khẩu | Argon2 (`argon2-cffi`) |
| Phiên đăng nhập | `SessionMiddleware` của Starlette, cookie có ký |
| Reverse proxy và TLS | Caddy, cấp chứng chỉ HTTPS tự động |
| Đóng gói và chạy | Docker, Docker Compose |
| Kiểm thử | pytest, chạy trên máy của đội trước mỗi lần triển khai |
| Kiểm quy tắc phụ thuộc | Một kiểm thử pytest đọc câu lệnh import (mục 5.2) |
| Lịch chạy trên máy chủ | cron |

Cấu hình gọi AI:
- Biến môi trường: `GEMINI_API_KEY` (khóa, mục 8.1), `AI_MODEL` (mặc định `gemini-3.8-flash`). Đổi mô hình hay nhà cung cấp chỉ sửa cấu hình và `ai/adapter` (N5.1).
- Đơn giá dùng để tính khoản giữ chỗ (HLD 6.3): 0,75 USD mỗi triệu token đầu vào; 3,75 USD mỗi triệu token đầu ra, kể cả token suy luận. Hiệu lực tới 31/12/2026. Lưu trong `settings.py` theo micro-USD mỗi token (0,75 và 3,75); khoản giữ chỗ làm tròn lên số nguyên micro-USD.
- Mỗi lời gọi đặt `max_tokens`; giá trị này là số token đầu ra tối đa dùng để giữ chỗ, và tính cả token suy luận.
- Trần chi trong ứng dụng: 10 USD = 10.000.000 micro-USD cho 01/12–11/12 (N9.5). Đang dùng gói miễn phí nên chi thực tế là 0; bộ đếm vẫn tính theo giá niêm yết để phòng khi đổi sang gói trả phí. Lỗi giới hạn tốc độ (HTTP 429) từ Gemini: không thử lại liên tục, trả "AI đang bận, thử lại sau".

---

## 3. Bối cảnh hệ thống

```mermaid
flowchart LR
    U["Người dùng / Giám khảo<br/>trình duyệt"]
    S["RuleGap<br/>máy chủ"]
    AI["Nhà cung cấp AI<br/>Gemini API, điểm cuối<br/>tương thích OpenAI"]
    GH["GitHub<br/>mã nguồn"]

    U -- "HTTPS" --> S
    S -- "HTTPS, chỉ từ Cổng AI" --> AI
    GH -- "git pull khi triển khai" --> S
```

- Người dùng chỉ giao tiếp với RuleGap qua HTTPS.
- RuleGap chỉ có một kết nối ra ngoài trong lúc vận hành: tới nhà cung cấp AI, và chỉ từ Cổng AI.

---

## 4. Dịch vụ và tiến trình

### 4.1. Sơ đồ

```mermaid
flowchart TB
    subgraph VPS["Máy chủ"]
        subgraph DC["Docker Compose"]
            P["proxy<br/>Caddy<br/>cổng 80, 443"]
            subgraph W["web: Uvicorn + FastAPI, 1 tiến trình"]
                WM["tiến trình web<br/>route, use case, bộ chạy"]
                PP["pool tính toán<br/>2 tiến trình con"]
            end
        end
        V[("volume data<br/>rulegap.db<br/>SQLite WAL")]
        BK[("thư mục backup<br/>7 bản gần nhất")]
        T["cron<br/>kiểm tra mỗi 5 phút<br/>sao lưu mỗi ngày"]
        L["health.log<br/>thư mục /var/log/rulegap"]
    end
    AI["Nhà cung cấp AI"]

    P -- "HTTP nội bộ" --> WM
    WM -- "đọc / ghi" --> V
    WM -- "gửi tổ hợp, nhận kết quả" --> PP
    WM -- "HTTPS" --> AI
    T -- "GET /health qua proxy" --> P
    T -- "ghi kết quả" --> L
    T -.->|"docker compose restart web"| W
    T -- "sqlite3 .backup" --> BK
```

### 4.2. Trách nhiệm

| Dịch vụ / tiến trình | Trách nhiệm | Không làm |
|---|---|---|
| `proxy` | Nhận HTTPS, cấp chứng chỉ, chuyển tiếp tới `web`, đặt `X-Forwarded-For` | Không chứa logic |
| `web`: tiến trình web | Trình bày, Ứng dụng, Lớp AI, Kiểm soát truy cập và sử dụng; tạo lần chạy; bộ chạy; ghi kết quả | Không tự chạy tìm kiếm của máy dò trong vòng sự kiện |
| `web`: tiến trình con của pool | Chạy `domain.scan.scan_combo` (Lõi miền và Máy dò) cho một tổ hợp, trả kết quả | Không đọc, ghi cơ sở dữ liệu; không gọi AI |

### 4.3. Lý do chạy máy dò trong pool của `web`

- Một lần chạy dùng CPU tới 90 giây. Tính toán nằm ở tiến trình con của pool, nên vòng sự kiện của tiến trình web vẫn phục vụ yêu cầu khác.
- Một dịch vụ ứng dụng, không hàng đợi ngoài: đội 2 người ít thứ phải vận hành. Không cần nhận việc, hạn giữ việc hay nhịp.
- Mỗi tiến trình web chỉ chạy một lần chạy tại một thời điểm, sau một semaphore. Lần chạy khác chờ ở `queued`. Hai tiến trình con chạy song song các tổ hợp của lần chạy đang chạy.
- Tiến trình web khởi động lại thì không mất lần chạy đang làm, vì trạng thái lần chạy nằm trong bảng `run`. Lúc khởi động, lần chạy `running` được đưa về `queued` và gửi lại (mục 7.4).
- B3 của HLD: gói `engine` không import `ai` hay `httpx`. Một kiểm thử pytest kiểm điều này (mục 5.2). Tiến trình con chỉ chạy hàm của `domain` và `engine`.

---

## 5. Mã nguồn

### 5.1. Cấu trúc thư mục

```
rulegap/
  engine/        Máy dò: state, rules, gates, actions,
                 search, simulate, replay, types,
                 config (ScanConfig, DEFAULT_D6, SPIKE_50M)
  domain/        Lõi miền: schema, draft, confirm, catalog,
                 merge, combos, resolver, baseline,
                 regression, money_parser, sentences,
                 quote_check, masking, scan
  ai/            Lớp AI: gateway, adapter, tasks/
                 (extract_rules, find_ambiguities,
                 propose_patches), prompts/
  access/        Tài khoản, quyền, quyền đội (F15), lượt,
                 trần chi, giới hạn IP
  storage/       Mô hình SQLAlchemy, session, repository
  app/           Use case; runner.py (bộ chạy, pool tính toán)
  web/           Route FastAPI, template Jinja, static,
                 texts (chuỗi cố định S7, F5.5, N9.x)
  settings.py    Cấu hình từ biến môi trường
seed/            Dữ liệu 3 mẫu (JSON), kèm bản vá đã lưu
tests/
  engine/        Kiểm thử đơn vị máy dò
  acceptance/    Ví dụ 50.000.000 đ (N8.1), fixture SPIKE_50M
  domain/  ai/  app/
  test_imports.py  Kiểm quy tắc phụ thuộc
deploy/
  docker-compose.yml  Caddyfile  Dockerfile
  predeploy.sh   pytest + quét khóa, chạy trước triển khai
  crontab        Hai dòng cron: kiểm tra còn sống, sao lưu
```

### 5.2. Quy tắc phụ thuộc

```mermaid
flowchart TB
    web --> app
    app --> domain
    app --> ai
    app --> access
    app --> storage
    ai --> domain
    ai --> access
    ai --> storage
    access --> storage
    domain --> engine
```

- `engine` không import gói nào của dự án, và không import `sqlite3`, `sqlalchemy`, `httpx`, `time`, `datetime`, `random`.
- `domain` chỉ import `engine`.
- `web` chỉ import `app`; không import `engine` hay `domain`. Phát lại cho F7 đi qua use case `XemChiTiet` (mục 7.5).
- `app/runner.py` gửi vào pool hàm `domain.scan.scan_combo`, không gọi `engine` trực tiếp.
- Các quy tắc trên được kiểm bằng `tests/test_imports.py`: đọc câu lệnh import của mọi tệp trong `engine/`, `domain/`, `web/` bằng mô-đun `ast`, trượt khi gặp gói bị cấm. Kiểm thử này chạy cùng toàn bộ pytest trước mỗi lần triển khai.

---

## 6. Lưu trữ

### 6.1. Sơ đồ dữ liệu

```mermaid
erDiagram
    ACCOUNT ||--o{ RULESET : "sở hữu"
    RULESET ||--o{ DRAFT : "có"
    RULESET ||--o{ VERSION : "có"
    RULESET ||--o{ SENTENCE : "có"
    RULESET ||--o{ REGRESSION_CASE : "có"
    RULESET ||--o{ AI_CALL : "liên quan"
    DRAFT ||--o{ DRAFT_RULE : "chứa"
    VERSION ||--o{ RULE : "chứa"
    VERSION ||--o{ AMBIGUITY_POINT : "có"
    VERSION ||--o{ OUT_OF_MODEL_POINT : "có"
    VERSION ||--o{ PATCH_PROPOSAL : "có"
    VERSION ||--o{ RUN : "được chạy"
    VERSION |o--o{ VERSION : "cha của"
    RUN ||--o{ COMBO_RESULT : "cho"
    RUN ||--o{ JOURNEY_RESULT : "cho"
    ACCOUNT ||--o{ QUOTA_COUNTER : "đếm"

    ACCOUNT {
        int id PK
        string username UK
        string password_hash
        bool is_shared
        datetime created_at
    }
    RULESET {
        int id PK
        int owner_id FK
        bool is_sample
        string origin
        text source_text_masked
        datetime created_at
    }
    DRAFT {
        int id PK
        int ruleset_id FK
        int base_version_id FK
        string status
        datetime created_at
    }
    DRAFT_RULE {
        int id PK
        int draft_id FK
        string rule_code
        string type
        json fields
        json ai_fields
        text quote
        json evidence
        string origin
        string status
    }
    VERSION {
        int id PK
        int ruleset_id FK
        int number
        int parent_id FK
        string origin
        datetime created_at
    }
    RULE {
        int id PK
        int version_id FK
        string rule_code
        string type
        json fields
        text quote
        json evidence
        string origin
        string label
    }
    SENTENCE {
        int id PK
        int ruleset_id FK
        int idx
        text text
        string category
        string reason
        string rule_code
    }
    AMBIGUITY_POINT {
        int id PK
        int version_id FK
        string rule_code
        string field
        string dimension
        json interpretations
        json selected
        text quote
        string source
    }
    OUT_OF_MODEL_POINT {
        int id PK
        int version_id FK
        text quote
        text note
    }
    AI_CALL {
        int id PK
        int account_id FK
        int ruleset_id FK
        string task
        string model
        string status
        text raw_output
        int cost_reserved
        int cost_actual
        bool counted
        int duration_ms
        datetime created_at
    }
    RUN {
        int id PK
        int version_id FK
        string run_key UK
        json combos
        json capabilities
        json scan_config
        string journey_set
        string engine_version
        json truncated
        string status
        datetime started_at
        datetime finished_at
        text error
    }
    COMBO_RESULT {
        int id PK
        int run_id FK
        int combo_index
        json combo
        int loss
        json steps
        json unblocked_rules
        json gates
    }
    JOURNEY_RESULT {
        int id PK
        int run_id FK
        int combo_index
        int journey_no
        string outcome
        int delay_hours
        int blocked_step
    }
    PATCH_PROPOSAL {
        int id PK
        int version_id FK
        int ai_call_id FK
        json changes
        text sentence_vi
        json targets
        string status
    }
    REGRESSION_CASE {
        int id PK
        int ruleset_id FK
        int source_run_id FK
        json combo
        json steps
        int loss
    }
    QUOTA_COUNTER {
        int account_id PK
        date day PK
        int reserved
        int used
    }
    SPEND_LEDGER {
        int id PK
        int reserved
        int actual
    }
```

### 6.2. Quy ước

- Tiền lưu kiểu số nguyên, đơn vị đồng. Chi phí AI lưu số nguyên, đơn vị phần triệu đô la Mỹ (micro-USD).
- Các trường `json` lưu JSON với khóa sắp xếp, không khoảng trắng thừa. Đây cũng là dạng chuẩn hóa dùng để tính khóa lần chạy.
- `rule_code` giữ nguyên qua các phiên bản của một bộ luật. Luật mới nhận mã kế tiếp theo dạng `R1`, `R2`, …
- `version` và `rule` không có câu lệnh cập nhật nào trong mã. Tầng `storage` chỉ cung cấp hàm thêm và đọc cho hai bảng này.
- `ambiguity_point.dimension` nhận `CD1` đến `CD5`.
- `ruleset.origin`: `paste` (dán văn bản) hoặc `team_import` (đội nạp, F15). `rule.origin` và `draft_rule.origin`: `ai`, `manual`, `patch`, `team_import`. `version.origin`: `extract`, `team_import`, `edit`, `patch`.
- `run.scan_config` lưu tên và đủ bảy trường của cấu hình dò; số bước tối đa "không giới hạn" lưu là `null`. Số người nhận tối đa lưu giá trị thật đã dùng (6, hoặc 5 nếu đã hạ theo Q25), nên đổi giá trị này đổi khóa lần chạy. `run.run_key` tính từ `version_id`, `combos`, `capabilities`, `scan_config`, `journey_set`, `engine_version`, và là duy nhất.
- Tạo lần chạy với khóa đã có: `done` thì trả về lần chạy đó; `queued` hoặc `running` thì trả về và chờ; `failed` thì đặt lại `queued`, xóa `error`, gửi lại bộ chạy (N2.4). Lần chạy `failed` không bao giờ được dùng lại hay hiện báo cáo.
- `ai_call.status`: `pending`, `ok`, `timeout`, `error`. Hàng `pending` lúc khởi động là lời gọi không hoàn tất (mục 10.2).
- `spend_ledger` có đúng một hàng (`id = 1`), cộng dồn cả thời gian cuộc thi 01/12–11/12, không theo ngày.
- Lược đồ cơ sở dữ liệu được tạo bằng `create_all` lúc khởi động dịch vụ `web`.
- Thời gian lưu theo UTC. Ngày của `quota_counter` tính theo múi giờ `Asia/Ho_Chi_Minh`.

### 6.3. Đồng thời

- Chỉ tiến trình web mở tệp SQLite. Tiến trình con của pool không mở cơ sở dữ liệu: chúng nhận đầu vào và trả kết quả qua pool, tiến trình web ghi.
- Chế độ WAL cho phép đọc song song với một ghi, và cho phép sao lưu bằng `.backup` khi `web` đang chạy.
- Các thao tác giữ chỗ lượt và chi phí dùng `BEGIN IMMEDIATE` để lấy khóa ghi ngay từ đầu giao dịch.

---

## 7. Luồng thực thi

### 7.1. Chạy mẫu

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant Web as web: route
    participant UC as app: ChayDo
    participant DB as SQLite
    participant R as app: runner
    participant PP as pool tính toán

    U->>Web: POST /samples/{id}/run (năng lực)
    Web->>UC: chạy(phiên bản mẫu, lựa chọn mặc định, năng lực, D6 mặc định)
    UC->>UC: tính tổ hợp, tính run_key
    UC->>DB: tìm run theo run_key
    alt đã có và done
        DB-->>UC: run
    else chưa có hoặc failed
        UC->>DB: INSERT run status=queued, hoặc đặt lại queued
        UC->>R: background task gửi run_id
    end
    UC-->>Web: run_id
    Web-->>U: trang chờ, HTMX hỏi mỗi 2 giây
    R->>R: chờ semaphore
    R->>DB: status=running
    R->>PP: scan_combo cho từng tổ hợp
    PP-->>R: kết quả từng tổ hợp
    R->>DB: ghi kết quả, status=done
    U->>Web: GET /runs/{id}/status
    Web->>DB: đọc run
    Web-->>U: báo cáo
```

Với năng lực mặc định, lần chạy của mẫu và lần chạy sau vá đã được tính lúc khởi động (mục 10.2), nên nhánh "đã có và done" là nhánh thường gặp.

### 7.2. Chuyển luật

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant Web as web: route
    participant UC as app: ChuyenLuat
    participant DM as domain
    participant G as ai: gateway
    participant AC as access
    participant DB as SQLite
    participant AI as Nhà cung cấp AI

    U->>Web: POST /rulesets/preview (văn bản)
    Web->>UC: xem trước(văn bản)
    UC->>UC: kiểm rỗng, độ dài
    UC->>DM: che dữ liệu định danh
    UC-->>Web: văn bản đã che
    Web-->>U: hiện văn bản đã che, nút chuyển luật
    U->>Web: POST /rulesets (văn bản)
    Web->>AC: kiểm đăng nhập, giới hạn IP
    Web->>UC: chuyển(văn bản)
    UC->>UC: kiểm rỗng, độ dài
    UC->>DM: che dữ liệu định danh
    UC->>DB: INSERT ruleset (văn bản đã che)
    UC->>G: extract_rules(văn bản đã che)
    G->>AC: giữ chỗ lượt và chi phí
    AC->>DB: BEGIN IMMEDIATE, kiểm, cộng reserved, COMMIT
    alt hết lượt hoặc chạm trần
        AC-->>G: từ chối
        G-->>UC: lỗi hạn mức
        UC-->>Web: thông báo N9.4
    else được phép
        G->>DB: INSERT ai_call status=pending
        G->>AI: request, timeout 60 giây
        AI-->>G: JSON
        G->>G: kiểm lược đồ, thử lại 1 lần nếu sai toàn bộ
        G->>DB: UPDATE ai_call (đầu ra thô, status=ok)
        G->>AC: chốt lượt và chi phí thực
        G-->>UC: danh sách luật đã kiểm lược đồ
        UC->>DM: kiểm trích dẫn, đọc số tiền, đặt chưa rõ, phân loại câu
        UC->>DB: INSERT draft, draft_rule, sentence
        UC-->>Web: draft_id
        Web-->>U: màn hình xác nhận
    end
```

- Bước xem trước không lưu gì và không gọi AI. `POST /rulesets` che lại văn bản ở máy chủ, không tin văn bản trình duyệt gửi lên. Che lần hai cho cùng kết quả, vì "[đã che]" không chứa chữ số.
- Quá 60 giây: Cổng AI hủy request, hoàn lượt, chốt chi phí theo khoản đã giữ chỗ, ghi `ai_call` trạng thái `timeout`, và use case hiện thông báo F2.5.

### 7.3. Xác nhận và tìm chỗ mơ hồ

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant UC as app
    participant DM as domain
    participant G as ai: gateway
    participant DB as SQLite

    U->>UC: xác nhận nháp
    UC->>DM: confirm(nháp)
    DM-->>UC: phiên bản hoặc lỗi F3.1
    UC->>DB: INSERT version, rule
    U->>UC: tìm chỗ mơ hồ
    UC->>DM: catalog(phiên bản)
    UC->>G: find_ambiguities(văn bản, phiên bản)
    alt AI lỗi hoặc hết lượt
        G-->>UC: lỗi
    else thành công
        G-->>UC: chỗ mơ hồ AI đã kiểm
    end
    UC->>DM: merge(chỗ từ danh mục, chỗ từ AI)
    UC->>DB: INSERT ambiguity_point, out_of_model_point
    UC-->>U: danh sách chỗ mơ hồ, mặc định chọn tất cả
```

Bộ luật đội nạp (F15) chỉ chạy `catalog`, không gọi `find_ambiguities`.

### 7.4. Vòng đời lần chạy

```mermaid
stateDiagram-v2
    [*] --> queued: app tạo run
    queued --> running: bộ chạy lấy được semaphore
    running --> done: ghi kết quả thành công
    running --> failed: lỗi tính toán hoặc quá 120 giây
    running --> queued: web khởi động lại
    failed --> queued: chạy lại cùng khóa
    done --> [*]
```

- Gửi việc: use case ghi `run` trạng thái `queued`, rồi thêm một background task gọi `runner.submit(run_id)`.
- Bộ chạy giữ một `asyncio.Semaphore(1)`: mỗi tiến trình web chỉ có một lần chạy `running`. Lần chạy khác chờ ở `queued`.
- Pool tính toán `ProcessPoolExecutor(max_workers=2)` tạo một lần trong sự kiện khởi động của ứng dụng, đóng khi ứng dụng dừng.
- Khi khởi động, `web` đưa mọi lần chạy `running` về `queued`, rồi gửi lại mọi lần chạy `queued` theo thứ tự `id`.
- Lần chạy `failed` chỉ hiện thông báo lỗi và nút chạy lại; không hiện báo cáo nào (N2.4).

### 7.5. Bên trong bộ chạy

```mermaid
flowchart TB
    A["Lấy semaphore<br/>run status=running"] --> B["Đọc phiên bản, luật, tổ hợp,<br/>năng lực, cấu hình dò"]
    B --> D["Pool tính toán<br/>2 tiến trình con"]
    D --> C["Mỗi tổ hợp: domain.scan.scan_combo<br/>resolve, engine.search,<br/>engine.simulate × 6"]
    C --> F["Gộp theo combo_index"]
    F --> G["Một giao dịch:<br/>INSERT combo_result, journey_result<br/>UPDATE run status=done"]
```

- Đầu vào gửi sang pool là các `dataclass` bất biến của `engine` và `domain`. Chúng được tuần tự hóa bằng pickle khi chuyển giữa các tiến trình.
- Kết quả được gộp theo `combo_index`, nên thứ tự hoàn thành trong pool không ảnh hưởng tới kết quả ghi.
- Kết quả chỉ được ghi trong một giao dịch ở cuối, nên lần chạy lỗi không để lại kết quả dở.
- Chi tiết từng bước cho F7 không lưu. Route gọi use case `XemChiTiet` của `app`; use case kiểm quyền, đọc lần chạy và gọi `domain.scan.replay`, hàm này resolve tổ hợp rồi gọi `engine.replay`. Phát lại một chuỗi bước đã lưu (≤ 6 bước với D6 mặc định; SPIKE_50M không giới hạn số bước nhưng chuỗi bị giới hạn bởi 3 mốc và số dư) chạy trong vài mili giây, nên chạy ngay trong tiến trình web, không qua pool.

### 7.6. Vá và chạy lại

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant UC as app
    participant G as ai: gateway
    participant DM as domain
    participant DB as SQLite
    participant R as app: runner

    U->>UC: đề xuất vá
    UC->>G: propose_patches(phiên bản, lỗ hổng)
    G-->>UC: bản vá đã kiểm lược đồ
    UC->>DM: kiểm mã luật, thao tác, không có giá trị chưa rõ
    UC->>DB: INSERT patch_proposal
    U->>UC: chọn bản vá, sửa số tiền
    UC->>DM: confirm(nháp từ bản vá)
    UC->>DM: mang chỗ AI sang, áp tổ hợp cũ
    UC->>DB: INSERT version, rule, ambiguity_point, run
    UC->>R: background task gửi run_id
    R->>DB: tính trong pool, ghi kết quả
    UC->>DM: replay các ca hồi quy trên phiên bản mới
    UC-->>U: trước và sau, đánh đổi, còn hở / đã đóng
```

### 7.7. Nạp bộ luật của đội (F15)

```mermaid
sequenceDiagram
    actor D as Tài khoản đội
    participant Web as web: route
    participant AC as access
    participant UC as app: NapBoLuat
    participant DM as domain
    participant DB as SQLite

    D->>Web: POST /admin/rulesets/import (JSON theo lược đồ)
    Web->>AC: kiểm tài khoản đội
    alt không thuộc TEAM_USERNAMES
        AC-->>Web: từ chối
        Web-->>D: 404
    else tài khoản đội
        Web->>UC: nạp(bộ luật)
        UC->>DM: kiểm lược đồ, che văn bản đi kèm nếu có
        alt sai lược đồ
            DM-->>UC: luật và trường sai
            UC-->>Web: không tạo luật nào (F15.2)
        else đúng
            UC->>DB: INSERT ruleset origin=team_import, draft, draft_rule
            UC-->>Web: draft_id
        end
    end
```

- Không đi qua `ai`, không dùng lượt.
- Sau khi nạp, đội xác nhận và chạy như bộ luật thường. Khi chạy, đội chọn cấu hình dò `DEFAULT_D6` hoặc `SPIKE_50M`.

---

## 8. Bảo mật

### 8.1. Bí mật

- Khóa API của nhà cung cấp AI (`GEMINI_API_KEY`) và khóa ký phiên chỉ nằm trong tệp `/opt/rulegap/.env` trên máy chủ, quyền `600`. Docker Compose nạp tệp này vào `web`.
- Cả phát triển và bản triển khai dùng khóa Gemini gói miễn phí (spec Q1). Dữ liệu gửi qua gói miễn phí có thể được Google dùng để cải thiện sản phẩm, nên màn hình dán có lời dặn (spec S2). Khóa máy chủ và khóa máy cá nhân tách riêng để hai bên không ăn chung giới hạn tốc độ.
- `.env` có trong `.gitignore`. Script `deploy/predeploy.sh` quét chuỗi khóa trong repo bằng `git grep` trước mỗi lần triển khai (mục 10.2).
- `TEAM_USERNAMES` cũng nằm trong `.env`. Tên tài khoản giám khảo chung không được có trong danh sách này.
- Không bí mật nào được đưa vào template hay mã chạy trên trình duyệt.

### 8.2. Phiên đăng nhập

- Cookie phiên có ký, thuộc tính `HttpOnly`, `Secure`, `SameSite=Lax`, hết hạn sau 7 ngày.
- Mọi form và mọi yêu cầu HTMX thay đổi dữ liệu mang mã chống CSRF lưu trong phiên, gửi qua trường ẩn hoặc header `X-CSRF-Token`.

### 8.3. Giới hạn theo địa chỉ IP

- Bộ đếm cửa sổ trượt 60 giây trong bộ nhớ tiến trình web, theo địa chỉ IP lấy từ `X-Forwarded-For` do `proxy` đặt.
- Áp cho thao tác gọi AI, bắt đầu lần chạy, đăng nhập, đăng ký (N9.3): `POST /register`, `POST /login`, `POST /rulesets`, `POST /versions/{id}/ambiguities`, `POST /versions/{id}/patches`, `POST /versions/{id}/runs`, `POST /samples/{id}/run`, `POST /patches/{id}/confirm` (xác nhận vá tạo lần chạy mới).
- Không tính: xem trang, `POST /rulesets/preview`, `POST /drafts/{id}/confirm`, `GET /runs/{id}/status`, `POST /admin/rulesets/import`.
- Vượt 20 thao tác mỗi phút (N9.3, Q30): HTTP 429 kèm thông báo N9.3.

### 8.4. Kiểm quyền

- Mọi route có tham số bộ luật, nháp, phiên bản, lần chạy hoặc bản vá đều được truy về bộ luật qua một hàm duy nhất trong `access`. Hàm này kiểm chủ sở hữu, hoặc cờ mẫu với thao tác chỉ đọc và chạy.
- `GET /admin/rulesets/import` và `POST /admin/rulesets/import` (F15) chỉ cho tài khoản đội. Tài khoản khác, kể cả tài khoản giám khảo chung và người chưa đăng nhập, nhận 404 như route không tồn tại; liên kết tới trang nạp không hiện với họ (F15.4).
- `POST /versions/{id}/runs` chỉ nhận trường cấu hình dò khi bộ luật có `origin = team_import` và người gọi là tài khoản đội. Ngược lại luôn dùng `DEFAULT_D6`.

---

## 9. Quan sát và vận hành

### 9.1. Nhật ký

- Cả hai dịch vụ ghi nhật ký dạng JSON một dòng ra stdout; Docker lưu với giới hạn 10 MB × 5 tệp mỗi dịch vụ.
- Mỗi lần chạy ghi một dòng: `run_id`, `ruleset_id`, `version_id`, `engine_version`, tên cấu hình dò, mô hình AI của các lượt gọi AI liên quan, giờ bắt đầu, thời lượng, số tổ hợp (N6.1). Không ghi văn bản gốc.

### 9.2. Kiểm tra còn sống

`GET /health` trả 200 khi đủ hai điều kiện:
1. truy vấn `SELECT 1` tới cơ sở dữ liệu thành công;
2. pool tính toán còn sống: pool chưa ở trạng thái hỏng (`BrokenProcessPool`) và các tiến trình con còn chạy. Kiểm tra không gửi việc vào pool, để không phải chờ lần chạy đang dở.

Ngược lại trả 503.

```mermaid
flowchart LR
    T["cron<br/>mỗi 5 phút"] --> C["curl https://domain/health<br/>timeout 10 giây"]
    C --> R{"200?"}
    R -- "có" --> OK["ghi OK + giờ<br/>vào health.log"]
    R -- "không" --> F["ghi FAIL + giờ"]
    F --> RS["docker compose restart web"]
    RS --> F2["ghi RESTART + giờ"]
```

- Docker Compose đặt `restart: unless-stopped` cho cả hai dịch vụ, nên tiến trình chết được khởi động lại ngay.
- `health.log` là bằng chứng cho F13.1 và DoD6.

### 9.3. Lịch cron

Hai dòng trong crontab của máy chủ (`deploy/crontab`), giờ theo múi giờ máy chủ:

```
*/5 * * * * cd /opt/rulegap/deploy && { curl -fsS -m 10 -o /dev/null https://DOMAIN/health && echo "$(date -Is) OK" || { echo "$(date -Is) FAIL"; docker compose restart web && echo "$(date -Is) RESTART"; }; } >> /var/log/rulegap/health.log 2>&1
0 3 * * * cd /opt/rulegap/deploy && docker compose exec -T web sqlite3 /data/rulegap.db ".backup /backup/rulegap-$(date +\%F).db" && find /opt/rulegap/backup -name 'rulegap-*.db' -mtime +6 -delete
```

- Dòng 1: kiểm tra còn sống mỗi 5 phút (mục 9.2).
- Dòng 2: sao lưu mỗi ngày lúc 03:00 bằng `sqlite3 .backup`, giữ 7 bản gần nhất. Ảnh `web` cài gói `sqlite3`; thư mục `/opt/rulegap/backup` gắn vào `/backup` của `web`.

---

## 10. Triển khai

### 10.1. Môi trường

| Mục | Giá trị |
|---|---|
| Máy chủ | VPS 2 vCPU, 4 GB RAM, Ubuntu 24.04 |
| Tên miền | Bản ghi A trỏ về máy chủ; Caddy cấp chứng chỉ |
| Thư mục | `/opt/rulegap` chứa mã, `.env`, `deploy/` |
| Dữ liệu | volume Docker `rulegap-data`, gắn vào `/data` của `web` |
| Sao lưu | `/opt/rulegap/backup` trên máy chủ, gắn vào `/backup` của `web` |
| Lịch | crontab của máy chủ, nội dung ở `deploy/crontab` (mục 9.3) |

### 10.2. Quy trình

```mermaid
flowchart LR
    A["máy của đội:<br/>deploy/predeploy.sh<br/>pytest, quét khóa"] --> C{"đạt?"}
    C -- "có" --> P["git push lên main"]
    P --> D["trên máy chủ:<br/>git pull"]
    D --> E["docker compose build<br/>ENGINE_VERSION = băm engine/ + domain/"]
    E --> F["docker compose up -d"]
    F --> G["web khởi động:<br/>create_all, chốt lời gọi AI dở,<br/>nạp 3 mẫu, tính lần chạy mẫu<br/>trước và sau vá"]
    G --> H["GET /health"]
    C -- "không" --> X["không triển khai"]
```

- `deploy/predeploy.sh` chạy trên máy của đội trước mỗi lần triển khai: `pytest` toàn bộ (kể cả `tests/test_imports.py`), rồi `git grep` tìm mẫu chuỗi khóa API trong các tệp đã commit. Một bước trượt thì dừng, không triển khai.
- Build truyền `--build-arg ENGINE_VERSION=$(git ls-files -s rulegap/engine rulegap/domain | sha256sum | cut -c1-12)`; Dockerfile đặt giá trị này vào biến môi trường `ENGINE_VERSION`.
- Thứ tự khởi động của `web`:
  1. `create_all`.
  2. Mọi `ai_call` còn `pending` được chốt bằng khoản đã giữ chỗ trong `spend_ledger`, lượt của nó được hoàn (HLD 6.3, N9.5).
  3. Mọi lần chạy `running` về `queued`.
  4. Nạp 3 mẫu: mẫu đã có thì bỏ qua. Với mỗi mẫu, tạo phiên bản sau vá từ bản vá đã lưu trong `seed/` nếu chưa có (F5.8).
  5. Với mỗi mẫu, tạo lần chạy với năng lực mặc định và `DEFAULT_D6` trên phiên bản gốc và trên phiên bản sau vá, với `ENGINE_VERSION` hiện tại. Khóa đã có lần chạy `done` thì dùng lại. Phiên bản máy dò đổi thì khóa đổi, nên các lần chạy này được tính lại (N2.3).
  6. Gửi mọi lần chạy `queued` cho bộ chạy theo thứ tự `id`.
- Triển khai mỗi ngày từ 28/11/2026, và sau mỗi lần sửa lỗi ảnh hưởng tới bản đang chạy.
- Sau 23:59:59 ngày 03/12/2026 không triển khai thêm (C2, X7). Máy chủ tiếp tục chạy tới hết 11/12/2026.

---

## 11. Hiệu năng

| Yêu cầu | Cách đạt | Cách đo |
|---|---|---|
| Máy dò ≤ 90 giây cho một mẫu (N1.1) | Các phép cắt giảm của máy dò (HLD mục 4.3); pool tính toán 2 tiến trình con trong `web`, chạy song song trên 2 lõi | Kiểm thử chấp nhận đo thời gian; chạy 3 mẫu × 3 lần trên máy chủ |
| Mở mẫu có kết quả ngay (DoD1) | Lần chạy mặc định và lần chạy sau vá của mẫu tính khi khởi động; dùng lại theo khóa | Đếm thao tác và thời gian từ link tới báo cáo |
| Mỗi lời gọi AI dừng sau 60 giây (N1.2) | `httpx` timeout 60 giây | Giả nhà cung cấp không trả lời |
| Trang không bị chặn khi máy dò chạy | Tính toán ở tiến trình con của pool; tiến trình web chỉ chờ kết quả bất đồng bộ | Mở trang khác trong lúc có lần chạy |

---

## 12. Kiểm thử

Mọi kiểm thử chạy bằng một lệnh `pytest` trên máy của đội, trước mỗi lần triển khai (mục 10.2).

| Nhóm | Nội dung |
|---|---|
| `tests/engine` | Mỗi hàm đánh giá luật × mỗi cách hiểu; HM với so sánh "≤" và "<" (cho phép đúng tại biên X, phần còn trống của "<" là X − tổng − bước tiền); hai cách hiểu CD2, kể cả khoản lịch sử của Q1; bộ đánh giá cổng theo bảng 3.5; bộ sinh hành động theo danh sách số tiền D6 (không có số ≤ 0); tìm kiếm trên các bộ luật nhỏ có đáp án tính tay; tìm kiếm có nhớ theo (trạng thái, số bước đã dùng) cho cùng kết quả với tìm không nhớ; cùng mức mất thì chọn chuỗi ít bước nhất; dừng sớm khi rút hết số dư vẫn giữ chuỗi ít bước nhất; rút gọn đối xứng người nhận cho cùng mức mất và cùng chuỗi với tìm không rút gọn; số bước "không giới hạn" vẫn kết thúc; D6 mặc định bắt đầu giờ 22 và cửa sổ ngày lịch đổi ở giờ 24; hành trình bắt đầu giờ 9, chạy tới hạn giờ 33, không bị cấu hình dò cắt; khoản 5.000.000 đ của Q1 không vào cửa sổ nào; phát lại |
| `tests/acceptance` | Ví dụ 50.000.000 đ: fixture bộ luật R1–R3 của đặc tả mục 9 nạp theo F15 và cấu hình `SPIKE_50M`; phân bố mức mất, 3 lần cùng kết quả, mỗi lần ≤ 90 giây |
| `tests/domain` | Resolver, tạo tổ hợp và cắt 64, áp tổ hợp cũ, mang chỗ AI khi giá trị trường không đổi so với phiên bản cha, bộ đọc số tiền (mọi dạng F2.7, F2.8, số tiền bị che nhầm thành "cần nhập lại"), che dữ liệu định danh (ba ví dụ F2.11, số đứng sau từ chỉ tiền, số đứng trước đơn vị tiền, dãy số dài đứng sau "từ" vẫn bị che), kiểm trích dẫn, phân loại câu, kiểm lược đồ bộ luật đội nạp |
| `tests/ai` | Cổng AI với nhà cung cấp giả: một máy chủ HTTP giả theo giao thức chat completions tương thích OpenAI (cùng đường dẫn và dạng `response_format` như điểm cuối Gemini), không gọi mạng thật; timeout, sai lược đồ rồi đúng (lần thử lại không tính lượt), sai hai lần, sai một phần; giữ chỗ và hoàn lượt; khoản giữ chỗ tính theo đơn giá đầu vào và đầu ra với `max_tokens`; trường so sánh của HM đọc đúng từ "tối đa", "không quá", "dưới", "chưa tới" và để trống khi văn bản không nói |
| `tests/app` | Các use case trên SQLite tạm: F3.1, F8.2, chạy lại sau vá; lượt AI: tài khoản thường bị từ chối ở lượt 21, tài khoản chung ở lượt 101, thông báo ghi đúng [N]; trần chi cộng dồn qua nhiều ngày; `ai_call` `pending` được chốt khi khởi động và hệ thống gọi AI được tiếp; `run_key` đổi khi `engine_version` đổi; lần chạy `failed` không được dùng lại, chạy lại thì thử lại từ đầu; F15: tài khoản đội nạp được, tài khoản thường và tài khoản chung nhận 404; giới hạn IP chỉ tính các route ở mục 8.3, thao tác thứ 21 trong một phút nhận 429, thao tác thứ 20 vẫn được; báo cáo của 3 mẫu và báo cáo không có lỗ hổng (F5.5) không chứa chữ "an toàn" |
| `tests/test_imports.py` | `engine` không import gói dự án, `ai`, `httpx` và các gói bị cấm ở mục 5.2; `domain` chỉ import `engine`; `web` không import `engine`, `domain` |
| `deploy/predeploy.sh` | Toàn bộ pytest, quét chuỗi khóa bằng `git grep` |
