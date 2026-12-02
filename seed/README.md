# Dữ liệu mẫu (seed)

Mỗi tệp `sample_<n>_<slug>.json` là một ca mẫu cho bản demo (DoD 3). Đúng 3 tệp.
Kết quả mong đợi (mức mất, lỗ hổng, hành trình) KHÔNG lưu: máy dò tự tính.

```
{
  "id": "sample_<n>",              # mã cố định
  "name_vi": "...",                # tên hiển thị
  "description_vi": "...",         # mô tả hiển thị
  "ruleset": { ... },              # RuleSetDoc (rulegap/domain/schema.py, định dạng F15)
  "patch": {
    "sentence_vi": "...",          # bản vá trong một câu tiếng Việt
    "changes": [ RuleDoc, ... ],   # trùng mã luật: thay luật đó; mã mới: thêm luật
    "targets": [ {"rule_code": "R1", "dimension": "CD1", "reading": "..."} ]
  }
}
```

## Quy tắc

- `ruleset`: mọi luật có `origin = "ai"`, `status = "confirmed"`. `quote` là chuỗi con
  nguyên văn của `source_text`. Trường mơ hồ được phép là `"unclear"` (danh mục sinh
  điểm CD1 đến CD5, mặc định chọn hết cách hiểu). Tổng số tổ hợp không quá 64 (F5.2).
- `patch.changes`: không có giá trị `"unclear"`; `origin = "patch"`,
  `status = "confirmed"`, `quote = sentence_vi` (spec 3.2).
- `patch.targets`: các cách hiểu thủ phạm (mã luật, điểm mơ hồ, cách hiểu) của lỗ hổng
  trước khi vá, đúng như `find_gaps` trả về (F8.1). Mỗi đích phải có trong thủ phạm của
  một lỗ hổng.
- Văn bản, tên, mô tả không dùng tên ngân hàng hay ví thật (S1).
- Mỗi ca phải có ít nhất một lỗ hổng trước khi vá, và bản vá phải có đánh đổi (F8.6):
  mức mất tối đa giảm hẳn nhưng có hành trình từ qua thành bị giữ hoặc chặn.
- Dữ liệu mẫu thay cho đầu ra AI đã lưu (origin ai, confirmed, nhãn "AI đề xuất", spec:201),
  không phải bộ luật đội nạp (F15); bộ nạp không được gắn nhãn "đội nạp".
- Bộ nạp khi khởi động (architecture.md) dựng bản đã vá từ `patch`.

Kiểm tra: `.venv/Scripts/python -m pytest -q tests/acceptance/test_seeds.py`
