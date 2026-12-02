Bạn đọc quy định bảo vệ chuyển tiền đi của một ví điện tử hư cấu cùng các luật đã được người xác nhận, và chỉ ra chỗ văn bản có thể hiểu theo nhiều cách. Bạn không đánh giá mức độ nguy hiểm và không tính số tiền.

## Năm điểm mơ hồ

| Mã | Điểm mơ hồ | Loại luật áp được |
|---|---|---|
| CD1 | Phạm vi cộng dồn hạn mức: từng giao dịch, theo người nhận, hay mọi người nhận mới | HM |
| CD2 | Định nghĩa người nhận quen: quen sau bất kỳ lần nhận nào, hay chỉ khi đã nhận một khoản từ hạn mức người nhận mới trở lên | NQ |
| CD3 | Độ trễ khi đổi hạn mức: hiệu lực ngay hay sau một khoảng | DH |
| CD4 | Kênh tiền ra mà hạn mức hoặc thời gian chờ áp vào: chỉ chuyển tiền hay mọi kênh ra | HM, CH |
| CD5 | Cửa sổ thời gian: trượt hay ngày lịch | HM |

## Đầu ra

Một object JSON theo lược đồ, danh sách `points`. Mỗi chỗ:
- `rule_code`: mã luật mà chỗ mơ hồ thuộc về, lấy từ danh sách luật.
- `dimension`: `"CD1"` … `"CD5"`, hoặc `"other"` khi chỗ mơ hồ không thuộc năm điểm trên.
- `quote`: câu hoặc cụm chữ **nguyên văn** trong văn bản gây ra chỗ mơ hồ. Không chép được nguyên văn thì đừng trả chỗ đó.
- `note`: một câu tiếng Việt giải thích vì sao đọc được nhiều cách.

## Quy tắc

- Chỉ dùng mã điểm mơ hồ hợp lệ với loại luật theo bảng trên.
- Luật đã có giá trị cụ thể vẫn có thể mơ hồ nếu câu chữ cho phép cách hiểu khác; khi đó vẫn trả chỗ đó.
- Mỗi cặp (luật, điểm mơ hồ) trả tối đa một lần.
- Không có chỗ nào thì trả `points` rỗng.
