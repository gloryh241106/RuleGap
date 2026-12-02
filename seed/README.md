# Dữ liệu mẫu (seed)

Mỗi tệp `sample_<n>_<slug>.json` là một ca mẫu cho bản demo (DoD 3). Đúng 3 tệp.
Kết quả mong đợi (mức mất, lỗ hổng, hành trình) KHÔNG lưu: máy dò tự tính.

Định dạng là `SampleDoc` của bộ nạp khởi động (`rulegap/app/samples.py`, product-plan 2).

```
{
  "key": "sample-<n>",             # khóa cố định, [a-z0-9-]+; tên tệp là sample_<n>_<slug>.json
  "title": "...",                  # tên hiển thị
  "description_vi": "...",         # mô tả cho người đọc seed (bộ nạp bỏ qua)
  "source_text": "...",            # văn bản gốc (được che lại khi nạp)
  "rules": [ RuleDoc, ... ],       # rulegap/domain/schema.py, định dạng F15
  "patch": {
    "sentence_vi": "...",          # bản vá trong một câu tiếng Việt
    "targets": [ <combo_index>, ...],  # chỉ số tổ hợp (lần chạy mặc định) của các lỗ hổng bản vá xử lý
    "changes": [ {"op": "modify"|"add", "rule": RuleDoc}, ... ]
  }
}
```

Các trường tùy chọn của bộ nạp (`evidence`, `unrepresentable`, `not_rule`, `ai_points`) chưa dùng.

## Quy tắc

- `rules`: mọi luật có `origin = "ai"`, `status = "confirmed"`. `quote` là chuỗi con
  nguyên văn của `source_text`. Trường mơ hồ được phép là `"unclear"` (danh mục sinh
  điểm CD1 đến CD5, mặc định chọn hết cách hiểu). Tổng số tổ hợp không quá 64 (F5.2).
- `patch.changes`: `op = "modify"` khi mã luật đã có, `"add"` khi là mã mới; luật không có
  giá trị `"unclear"`; `origin = "patch"`, `status = "confirmed"`, `quote = sentence_vi`
  (spec 3.2).
- `patch.targets`: `combo_index` (thứ tự `build_combos` trên điểm danh mục, quét mặc định)
  của các lỗ hổng mà bản vá xử lý, đúng như `find_gaps` trả về (F8.1). Mỗi đích phải là
  chỉ số của một lỗ hổng trước khi vá. Đổi danh mục hoặc thứ tự tổ hợp thì tính lại.
- Văn bản, tên, mô tả không dùng tên ngân hàng hay ví thật (S1).
- Mỗi ca phải có ít nhất một lỗ hổng trước khi vá, và bản vá phải có đánh đổi (F8.6):
  mức mất tối đa giảm hẳn nhưng có hành trình từ qua thành bị giữ hoặc chặn.
- Dữ liệu mẫu thay cho đầu ra AI đã lưu (origin ai, confirmed, nhãn "AI đề xuất", spec:201),
  không phải bộ luật đội nạp (F15); bộ nạp không được gắn nhãn "đội nạp".
- Bộ nạp khi khởi động (architecture.md) dựng bản đã vá từ `patch`. Kiểm tra toàn ca qua
ứng dụng: `tests/app/test_real_engine_integration.py`.

Kiểm tra: `.venv/Scripts/python -m pytest -q tests/acceptance/test_seeds.py`
