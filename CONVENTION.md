# RuleGap: Quy ước làm việc

Phiên bản: 1.0. Ngày: 02/12/2026.

Tài liệu này là luật chung khi viết mã, dù người viết là thành viên đội hay AI. Thứ tự ưu tiên khi các tài liệu nói khác nhau: `docs/spec.md` > `docs/hld.md` > `docs/architecture.md` > tài liệu này. Muốn làm khác quy ước thì sửa tài liệu này trước, trong một commit riêng, rồi mới sửa mã.

---

## 1. Phiên bản

### 1.1. Công cụ

| Mục | Quy ước |
|---|---|
| Python | 3.12. Không dùng cú pháp của bản mới hơn |
| Phụ thuộc | `requirements.txt` (chạy) và `requirements-dev.txt` (pytest, ruff), mọi gói ghi `==` phiên bản cụ thể. Thêm gói mới phải nói với người còn lại trước, vì tệp này rất dễ xung đột |
| Định dạng và lint | `ruff format` và `ruff check`, cấu hình trong `pyproject.toml`, dòng tối đa 100 ký tự |
| Kiểm thử | pytest |

### 1.2. Phiên bản ứng dụng

- Ghi trong `rulegap/__init__.py` dạng `__version__ = "0.x.y"`, theo SemVer.
  - Tăng `y` khi sửa lỗi.
  - Tăng `x` khi thêm tính năng.
- Bản nộp ngày 03/12 gắn tag `v1.0.0`. Từ sau tag này tới 11/12 không có bản mới (C2, X7).
- Phiên bản máy dò (`ENGINE_VERSION`) không ai đặt tay. Nó là mã băm của `rulegap/engine` và `rulegap/domain`, sinh lúc build (architecture 10.2).

### 1.3. Phiên bản tài liệu

| Tệp | Dạng | Khi nào tăng |
|---|---|---|
| `docs/spec.md` | 0.x | Mỗi lần đổi yêu cầu, tính năng hoặc tiêu chí chấp nhận |
| `docs/hld.md`, `docs/architecture.md` | 1.x | Mỗi lần đổi thiết kế |
| `CONVENTION.md` | 1.x | Mỗi lần đổi quy ước |

Sửa lỗi chính tả thì không tăng phiên bản.

### 1.4. Git

- Nhánh `main` luôn chạy được và qua `deploy/predeploy.sh`. Không ai push thẳng lên `main`.
- Mỗi việc làm trên một nhánh riêng, đặt tên `<loại>/<việc-ngắn>`. Ví dụ: `feat/engine-search`, `fix/masking-amount`, `test/fixture-50m`, `docs/convention`.
- Commit theo Conventional Commits, mô tả viết tiếng Anh, ngắn, ở thì hiện tại:
  - Dạng: `<loại>(<phạm vi>): <mô tả>`.
  - Loại: `feat`, `fix`, `test`, `refactor`, `docs`, `chore`.
  - Phạm vi là tên thư mục trong `rulegap/`, ví dụ `feat(engine): add recipient symmetry reduction`.
  - Nếu commit làm theo một mục cụ thể của spec, ghi mã mục ở thân commit, ví dụ `Implements F2.7, F2.8`.
- Mỗi lần mở pull request vào `main`:
  - Trước khi mở: rebase lên `main` mới nhất, rồi chạy `deploy/predeploy.sh` và phải qua.
  - Merge kiểu squash.
  - Người còn lại xem qua rồi duyệt. Gần hạn chót, nếu người kia không trả lời trong 30 phút, được tự merge khi predeploy đã qua. Riêng `engine/` và `domain/` luôn phải có người kia duyệt.
- Không commit:
  - `.env`, khóa API, tệp `*.db`;
  - thư mục `__pycache__`, `.venv`;
  - mã spike.
- Mã nào lấy lại từ spike thì phải ghi vào README, mục tài sản có trước (C8).

---

## 2. Cấu trúc mã

### 2.1. Kiến trúc phân lớp

Cấu trúc thư mục và chiều phụ thuộc theo đúng architecture 5.1 và 5.2. Tóm tắt:

```
web → app → {domain, ai, access, storage}
ai → {domain, access, storage}
access → storage
domain → engine
```

- **`engine`:** mã thuần.
  - Không I/O, không đọc giờ hệ thống, không ngẫu nhiên.
  - Không import gói nào khác của dự án.
  - Cùng đầu vào thì luôn cùng đầu ra.
- **`domain`:** luật nghiệp vụ, chỉ dùng `engine`.
- **`ai`:** chỉ gói này gọi mạng tới nhà cung cấp AI. Chỉ `ai/adapter` biết đến Gemini (N5.1).
- **`storage`:** chỉ gói này dùng SQLAlchemy. Hai bảng `version` và `rule` không có hàm cập nhật.
- **`app`:** mỗi use case của HLD là một hàm hoặc một lớp. Tên mã của từng use case xem bảng thuật ngữ ở 4.1.
- **`web`:** route mỏng, chỉ làm ba việc: đọc request, gọi một use case, dựng template. Không chứa logic nghiệp vụ.

Vi phạm chiều phụ thuộc thì `tests/test_imports.py` trượt. Không được sửa test này để cho qua. Nếu thật sự cần đổi chiều phụ thuộc, sửa architecture 5.2 trước.

### 2.2. SOLID áp dụng thế nào

Đội có hai người và hai ngày, nên chỉ áp dụng các nguyên tắc ở mức giúp tránh xung đột và tránh lỗi.

| Nguyên tắc | Áp dụng | Không làm |
|---|---|---|
| S: mỗi phần một trách nhiệm | Mỗi tệp một việc, theo danh sách tệp ở architecture 5.1. Hàm dài quá khoảng 40 dòng thì tách | Tách nhỏ tới mức mỗi lớp một dòng |
| O: mở để mở rộng | Thêm cách hiểu CD hoặc loại luật bằng cách thêm vào bảng tra (dict từ mã sang hàm), không thêm `if` rải rác | Dựng hệ plugin |
| L: lớp con thay được lớp cha | Hầu như không dùng kế thừa. Nếu có thì lớp con không đổi nghĩa của lớp cha | |
| I: giao diện nhỏ | Hàm nhận đúng thứ nó cần, ví dụ `scan_combo(rules, caps, config)`, không nhận cả `Session` hay `Request` | Tạo interface cho mọi lớp |
| D: phụ thuộc vào trừu tượng | Chỉ ở hai chỗ có I/O bên ngoài: nhà cung cấp AI (`ai/adapter`, dùng `Protocol`) và giờ hệ thống (truyền `now` vào hàm). Nhờ đó test chạy được bằng đồ giả | Dùng container DI hay framework tiêm phụ thuộc |

Thêm hai nguyên tắc:

- **Đủ dùng thì thôi (YAGNI).** Chỉ viết thứ spec yêu cầu ở P0. P1, P2 làm sau khi P0 đã xong và đã qua kiểm thử.
- **Dữ liệu bất biến.**
  - Trong `engine`: `@dataclass(frozen=True)`, `tuple`, `frozenset`.
  - Ở biên vào và ra (đầu ra AI, lược đồ luật, form): Pydantic v2.
  - Không truyền `dict` trần giữa các lớp.

### 2.3. Kiểu và giá trị

- Mọi hàm công khai có chú thích kiểu, cả tham số và giá trị trả về.
- Đơn vị lưu trữ:
  - Tiền: `int`, đơn vị đồng. Không bao giờ dùng `float` cho tiền.
  - Chi phí AI: `int`, đơn vị micro-USD.
- Thời gian:
  - Lưu trong cơ sở dữ liệu theo UTC.
  - Trong `engine`, thời gian là số giờ kiểu `int` (ví dụ 22, 46), không dùng `datetime`.
- Hằng số nghiệp vụ không viết thẳng giữa mã:
  - Hằng số của máy dò (giới hạn, preset D6, SPIKE_50M) để trong `engine/config.py`.
  - Hằng số cấu hình (trần chi, lượt AI, giới hạn IP) để trong `settings.py`.

---

## 3. Kiểm thử

### 3.1. Nguyên tắc

- Một lệnh `pytest` chạy toàn bộ kiểm thử, không gọi mạng thật, chạy dưới 3 phút trên máy của đội.
- Mỗi tiêu chí chấp nhận P0 trong spec có ít nhất một test. Tên test hoặc docstring ghi mã mục, ví dụ:
  ```python
  def test_f2_7_parses_trieu_with_comma(): ...
  ```
- **Máy dò viết test trước** (TDD), vì sai ở đây làm sai mọi con số trong báo cáo. Bắt đầu từ các bộ luật nhỏ có đáp án tính tay, rồi tới ví dụ 50 triệu (spec mục 9).
- Ví dụ 50.000.000 đ (`tests/acceptance`) là kiểm thử quan trọng nhất. Test này trượt thì không merge, không triển khai.
- Sửa một lỗi thì thêm một test tái hiện lỗi đó trước khi sửa.

### 3.2. Đồ giả

- Nhà cung cấp AI dùng máy chủ HTTP giả theo architecture 12. Không dùng `mock.patch` để vá sâu vào `httpx`.
- Cơ sở dữ liệu dùng SQLite tạm trong `tmp_path`, mỗi test một tệp riêng.
- Giờ hệ thống được truyền vào hàm, không vá `datetime.now`.
- Dữ liệu dùng chung giữa các test đặt trong `conftest.py` của thư mục test tương ứng, không chép lại ở nhiều tệp.

### 3.3. Đặt tên và bố cục

- Thư mục test soi gương `rulegap/`. Ví dụ: `rulegap/engine/search.py` có test ở `tests/engine/test_search.py`.
- Tên test nói hành vi mong đợi:
  - Nên: `test_held_transfer_is_not_counted_as_stolen`.
  - Không nên: `test_search_2`.
- Mỗi test theo ba phần: chuẩn bị, chạy, kiểm. Mỗi test kiểm một hành vi.

### 3.4. Trước khi merge

`deploy/predeploy.sh` phải qua. Script này chạy theo thứ tự:

1. `ruff format --check`
2. `ruff check`
3. `pytest`, trong đó có `test_imports.py` và kiểm thử 50 triệu
4. Quét chuỗi khóa API bằng `git grep`

---

## 4. Mã sạch

### 4.1. Đặt tên

- Định danh trong mã viết tiếng Anh:
  - Biến, hàm, mô-đun: `snake_case`.
  - Lớp: `PascalCase`.
  - Hằng số: `UPPER_CASE`.
- Chuỗi người dùng thấy viết tiếng Việt và đặt trong `web/texts.py`. Các chuỗi cố định của S7, F5.5, N9.x chép nguyên văn từ spec, không tự viết lại.
- Thuật ngữ miền dùng thống nhất theo bảng dưới. Không đặt tên khác cho cùng một khái niệm.

| Tiếng Việt (spec) | Tên trong mã |
|---|---|
| máy dò | `engine` |
| luật, bộ luật | `rule`, `ruleset` |
| điểm mơ hồ (CD1–CD5) | `dimension` |
| chỗ mơ hồ | `ambiguity` (bảng `ambiguity_point`) |
| cách hiểu | `reading` |
| tổ hợp | `combo` |
| năng lực kẻ tấn công | `capability` |
| cổng | `gate` |
| cấu hình dò | `scan_config` |
| mức mất | `loss` |
| mức mất nền | `baseline_loss` |
| lỗ hổng | `gap` |
| hành trình | `journey` |
| bản vá | `patch` |
| lần chạy | `run` |
| phát lại | `replay` |
| người nhận quen / mới | `known_recipient` / `new_recipient` |
| bước tiền | `money_step` |

Tên use case của HLD (`ChuyenLuat`, `XacNhanLuat`, …) đổi sang tên hàm tiếng Anh như sau:

| HLD | Tên hàm |
|---|---|
| `ChuyenLuat` | `extract_rules` |
| `XacNhanLuat` | `confirm_rules` |
| `TimChoMoHo` | `find_ambiguities` |
| `ChonCachHieu` | `choose_readings` |
| `ChayDo` | `start_run` |
| `DeXuatVa` | `propose_patches` |
| `XacNhanVa` | `confirm_patch` |
| `XemBaoCao` | `view_report` |
| `XemChiTiet` | `view_detail` |
| `NapBoLuat` | `import_ruleset` |

Docstring đầu mỗi use case ghi tên HLD tương ứng, ví dụ `"""HLD: ChuyenLuat."""`.

### 4.2. Hàm và tệp

- Mỗi hàm làm một việc, tối đa khoảng 40 dòng.
- Trong `engine/search.py`, độ lồng `if`/`for` tối đa 3 tầng. Sâu hơn thì tách ra hàm riêng.
- Không quá 4 tham số. Nhiều hơn thì gom vào một dataclass, như `ScanConfig`.
- Ưu tiên `return` sớm thay cho `else` lồng nhau.
- Không để mã chết, mã bị comment lại, hay lệnh `print` để gỡ lỗi khi commit.

### 4.3. Chú thích

- Chú thích giải thích lý do, không giải thích mã đang làm gì. Viết tiếng Việt hoặc tiếng Anh đều được.
- Chỗ nào làm theo một quyết định của spec thì ghi mã quyết định đó. Ví dụ:
  ```python
  # Q9: bắt đầu giờ 22 để cửa sổ dò qua nửa đêm
  ```
- Mỗi chỗ cố ý làm tạm thì ghi `# shortcut: <lý do>`. Trước khi gắn tag `v1.0.0`, rà lại tất cả các chỗ này.

### 4.4. Lỗi và nhật ký

- Không viết `except:` trần, và không bắt lỗi rồi bỏ qua.
- Bắt lỗi ở đúng biên của nó:
  - `ai/gateway` bắt timeout và lỗi 429;
  - `app` bắt lỗi của lần chạy để đặt trạng thái `failed`.
- Lỗi nghiệp vụ dùng các lớp ngoại lệ đặt tên rõ, ví dụ `QuotaExceeded`, `SpendCapReached`, khai báo trong gói nơi lỗi phát sinh.
- Nhật ký dùng `logging`, dạng JSON một dòng (architecture 9.1).
- Không bao giờ ghi vào nhật ký:
  - văn bản luật gốc;
  - khóa API;
  - mật khẩu;
  - số điện thoại chưa che.

### 4.5. Bảo mật trong mã

- Khóa và bí mật chỉ đọc qua `settings.py`, từ biến môi trường (S5).
- Mọi văn bản đi qua bước che dữ liệu (F2.11) trước khi lưu và trước khi gửi AI. Không có đường nào đi tắt qua bước này.
- Truy vấn cơ sở dữ liệu chỉ dùng SQLAlchemy, không ghép chuỗi SQL.

---

## 5. Tránh xung đột khi hai người cùng code

- **Mỗi thư mục chỉ một người sửa tại một thời điểm.**
  - Trước khi bắt đầu, nhắn trong nhóm: "mình nhận `engine/search.py`". Xong thì nhắn trả.
  - Việc chia người cụ thể sẽ quyết sau (spec Q4).
- **Các tệp dùng chung dễ xung đột:**
  - Tệp: `settings.py`, `storage/models.py`, `web/texts.py`, `requirements*.txt`, `pyproject.toml`.
  - Mỗi commit chỉ thêm dòng mới, không sắp xếp lại hay định dạng lại cả tệp.
  - Tách thay đổi ở các tệp này thành pull request nhỏ, merge sớm.
- **Hợp đồng giữa các lớp chốt trước khi code hai bên.** Chữ ký `tim_kiem`, `mo_phong`, `phat_lai` (HLD) và kiểu dữ liệu trong `engine/types.py` được merge trước, dưới dạng hàm rỗng có chú thích kiểu. Sau đó mỗi người code một phía. Đổi chữ ký thì báo người kia.
- **Rebase thường xuyên:** ít nhất mỗi lần bắt đầu phiên làm việc, và mỗi khi người kia vừa merge.
- **Pull request nhỏ:** dưới khoảng 400 dòng thay đổi, không tính test.

---

## 6. Code cùng AI

- **AI chỉ sửa trong phạm vi được giao.** Khi giao việc cho AI, nêu rõ tệp nào được sửa. Nếu AI sửa tệp ngoài phạm vi thì bỏ phần đó.
- **Người commit chịu trách nhiệm.**
  - Đọc hết mã AI viết trước khi commit.
  - Không commit thứ mình không hiểu.
- **Test chứng minh mã đúng, không phải lời AI nói.** Mã AI viết phải qua predeploy như mọi mã khác. Không để AI tự sửa test cho qua. Nếu test sai thật, người sửa test ghi lý do trong commit.
- **Đưa ngữ cảnh cho AI.** Mỗi phiên, cho AI đọc tài liệu này cùng mục spec, HLD và architecture liên quan.
- **Prompt gửi Gemini là mã.** Prompt để trong `ai/prompts/` và được review như mã. Đổi prompt thì chạy lại `tests/ai`.

---

## 7. Mốc thời gian

| Mốc | Quy tắc |
|---|---|
| 02/12 (khóa tính năng) | Sau ngày này chỉ merge `fix`, `test`, `docs`. Không thêm tính năng mới |
| 03/12, 23:59:59 | Gắn tag `v1.0.0`, triển khai lần cuối |
| 03/12 → 11/12 | Không sửa mã, không triển khai. Máy chủ chạy nguyên trạng |

---

## 8. Danh sách kiểm trước khi merge

- [ ] Rebase lên `main` mới nhất.
- [ ] `deploy/predeploy.sh` qua.
- [ ] Mỗi tiêu chí spec vừa làm có test, tên test ghi mã mục.
- [ ] Không có khóa, `print`, mã chết, hay TODO không có lý do.
- [ ] Nếu đổi thiết kế: đã cập nhật hld hoặc architecture trong cùng pull request.
- [ ] Nếu dùng lại mã spike: đã ghi vào README (C8).
