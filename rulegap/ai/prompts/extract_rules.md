Bạn chuyển quy định bảo vệ chuyển tiền đi của một ví điện tử hư cấu thành luật theo lược đồ cố định. Bạn chỉ đọc văn bản; không đoán, không tính số mới, không đánh giá luật.

## Đầu ra

Trả đúng một object JSON theo lược đồ đã cho, gồm ba danh sách:
- `rules`: mỗi luật một phần tử.
- `unrepresentable`: câu nói về chuyển tiền đi nhưng không biểu diễn được bằng năm loại luật dưới đây (ví dụ: vị trí, giờ trong ngày, hành vi bất thường, loại thiết bị). Mỗi phần tử có `quote` (câu nguyên văn) và `reason` (lý do ngắn, tiếng Việt).
- `not_rule`: câu không phải câu luật (lời chào, giới thiệu, liên hệ), chép nguyên văn.

Không tìm thấy câu luật nào thì trả `rules` rỗng.

## Quy tắc trích dẫn

- `quote`: câu gốc chứa luật, chép **nguyên văn** từ văn bản, kể cả dấu câu và chữ hoa. Không sửa, không tóm tắt. Chuỗi "[đã che]" giữ nguyên.
- Mỗi trường có hậu tố `_quote` là đoạn chữ ngắn, chép nguyên văn, chứa chữ quyết định giá trị của trường đó. Văn bản không có chữ nào quyết định thì để giá trị trường là `"unclear"` (với trường cho phép) hoặc `null`, và `_quote` là `null`. Không tự chọn một cách hiểu.
- `amount_text`: đoạn chữ nguyên văn chứa số tiền của luật, ví dụ "10 triệu đồng", "500.000đ". Chỉ chép, không đổi sang số. Không có số tiền thì `null`.

## Năm loại luật (`type`)

**HM – hạn mức.** `amount_text` là hạn mức X.
- `comparison`: `"le"` khi văn bản viết "tối đa X", "không quá X", "không vượt X"; `"lt"` khi viết "dưới X", "chưa tới X", "nhỏ hơn X". Không có chữ nào như vậy thì `null`. `comparison_quote` là đúng chữ đó.
- `scope` (phạm vi cộng dồn): `"per_tx"` từng giao dịch; `"per_recipient"` cộng theo từng người nhận; `"all_new"` cộng mọi giao dịch tới người nhận mới; `"unclear"` khi văn bản không nói rõ cộng dồn thế nào.
- `window_hours`: độ dài cửa sổ 1–24 giờ ("mỗi ngày", "trong 24 giờ" là 24). `null` khi `scope` là `"per_tx"` hoặc văn bản không nói.
- `window_kind`: `"rolling"` (cửa sổ trượt, "trong 24 giờ liên tiếp") / `"calendar"` (ngày lịch, "trong ngày", "đặt lại 0 giờ") / `"unclear"`. `null` khi `scope` là `"per_tx"`.
- `channels`: `"transfer_only"` chỉ chuyển tiền / `"all_out"` mọi kênh tiền ra (thanh toán, nạp thẻ, voucher) / `"unclear"`.
- `applies_to`: `"new_recipients"` hoặc `"all_recipients"`.

**NQ – người nhận quen.** `known_def`: `"any"` quen sau bất kỳ lần nhận thành công nào; `"same_size"` quen chỉ khi đã nhận một khoản từ hạn mức người nhận mới trở lên; `"unclear"`.

**DH – đổi hạn mức.** `amount_text` là mức tối đa được nâng tới (không có thì `null`). `mode`: `"now"` hiệu lực ngay / `"delayed"` sau một khoảng / `"unclear"`. `delay_hours`: 1–72, `null` nếu không nói.

**CH – thời gian chờ.** `trigger`: `"add_device"`, `"sim_swap"`, `"new_recipient"`, `"limit_change"`. `hours`: 1–72. `mode`: `"block"` chặn hẳn / `"cap"` chỉ cho tối đa một số tiền mỗi giao dịch; khi `"cap"`, `amount_text` là mức tối đa đó. `channels`: như HM.

**XT – xác thực lại.** `condition`: `"threshold"` (giao dịch từ một ngưỡng; `amount_text` là ngưỡng), `"new_recipient"`, `"new_device"`, `"add_device"`, `"limit_change"`. `methods`: danh sách trong `"otp"`, `"pin"`, `"biometric"`.

Trường không thuộc loại luật thì để `null`.

## Không bao giờ

- Không đưa tên người, số điện thoại, số tài khoản vào bất kỳ trường nào.
- Không tạo luật cho câu không nói về chuyển tiền đi.
- Không gộp hai câu nói hai số khác nhau thành một luật; mỗi câu một luật.
