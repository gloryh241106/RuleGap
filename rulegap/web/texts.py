"""Mọi chuỗi giao diện tiếng Việt (N4.1, CONVENTION 4.1).

Các câu cố định của spec (S1.1, S2, S7, F1–F8, N9.x) chép nguyên văn; sửa câu chữ thì sửa
spec trước. Báo cáo không bao giờ chứa chữ "an toàn" (X1): tests/web kiểm điều này.
"""

from __future__ import annotations

# --- Câu cố định của spec ------------------------------------------------------------------

S1_1 = "Chỉ dán luật của tổ chức hư cấu. Không dán tên tổ chức thật."
S2 = (
    "Không dán dữ liệu khách hàng (tên, số điện thoại, số tài khoản, số giấy tờ) và không dán "
    "quy định nội bộ chưa công bố. Văn bản được gửi tới dịch vụ AI bên ngoài."
)
S7 = (
    "Bạn đang dùng một công cụ có AI. Phần có nhãn 'AI đề xuất' do AI tạo và cần người kiểm "
    "lại. Số tiền trong báo cáo do máy dò tính, không do AI."
)
F1_2 = "Chưa có nội dung. Hãy dán văn bản luật hoặc chọn một mẫu có sẵn."
F1_3 = "Văn bản dài quá 5.000 ký tự. Hãy rút gọn hoặc tách thành nhiều bộ luật."
F2_3 = "Không tìm thấy câu luật nào về chuyển tiền đi. Chưa có gì để chạy."
F2_4 = (
    "Không có luật nào biểu diễn được, nên chưa chạy được. Các câu này sẽ nằm trong phần chưa kiểm."
)
F2_5 = "AI không phản hồi trong 60 giây. Bạn có thể thử lại hoặc dùng mẫu có sẵn."
F2_6 = "AI trả về kết quả không đúng lược đồ. Chưa tạo luật nào. Bạn có thể thử lại."
F2_9 = "Hai câu này nói khác nhau. Máy dò sẽ áp cả hai."
F3_1 = "Còn {n} luật chưa xác nhận."
F3_3 = "Giá trị không hợp lệ: {field} phải là {allowed}."
F4_6 = "Phần AI chưa chạy được. Kết quả hiện chỉ từ danh mục."
F5_2 = "vượt giới hạn: dò 64 trên {total} tổ hợp"
F5_5 = "Không tìm thấy lỗ hổng trong giới hạn đã dò."
F5_6 = (
    "Ngay cả với cách hiểu chặt nhất, kẻ tấn công có các năng lực đang bật vẫn rút được "
    "{amount} trong {hours} giờ."
)
F5_6_NAME = "mức mất không tránh được trong cấu hình này"
F8_3_ONE = "Một bản vá bị loại vì không đúng lược đồ."
F8_3_NONE = "AI chưa đưa ra được bản vá hợp lệ. Bạn có thể thử lại."
N9_3 = "Bạn thao tác quá nhanh. Hãy thử lại sau một phút."
N9_4_QUOTA = (
    "Tài khoản đã dùng hết {n} lượt AI hôm nay. Bạn vẫn chạy được 3 mẫu có sẵn và các bộ "
    "luật đã xác nhận. Lượt AI mở lại lúc 00:00."
)
N9_4_SPEND = (
    "RuleGap đang ở chế độ hạn chế vì đã dùng hết ngân sách AI. Bạn vẫn chạy được 3 mẫu có "
    "sẵn và các bộ luật đã xác nhận."
)
AI_BUSY = "AI đang bận, thử lại sau"  # T4

# --- Thông báo khác --------------------------------------------------------------------------

AI_FAILED = "Chưa gọi được AI. Bạn có thể thử lại hoặc dùng mẫu có sẵn."
NOT_FOUND = "Không tìm thấy trang này."
RUN_FAILED = "Lần chạy gặp lỗi và không có kết quả. Bạn có thể chạy lại."
EMPTY_SELECTION = "Mỗi chỗ mơ hồ cần giữ ít nhất một cách hiểu."
NOTHING_TO_RUN = "Mọi luật đã bị bỏ, nên không có gì để chạy."
FAKE_ENGINE = "Máy dò giả đang bật: số liệu chỉ để thử giao diện, không phải kết quả dò."
LOGIN_FAILED = "Sai tên đăng nhập hoặc mật khẩu."
USERNAME_INVALID = "Tên đăng nhập dài 3–32 ký tự, chỉ gồm chữ không dấu, số, dấu chấm, gạch."
PASSWORD_WEAK = "Mật khẩu cần ít nhất 8 ký tự."
USERNAME_TAKEN = "Tên đăng nhập này đã có người dùng."
INCOMPLETE = "Luật còn trường cần nhập: {fields}."
NONE = "không có"

# --- Nhãn ----------------------------------------------------------------------------------

LABELS = {"ai_suggested": "AI đề xuất", "manual_edit": "đã sửa tay"}  # S6
RULE_TYPES = {
    "HM": "Hạn mức",
    "NQ": "Người nhận quen",
    "DH": "Đổi hạn mức",
    "CH": "Thời gian chờ",
    "XT": "Xác thực lại",
}
RULE_STATUS = {"unconfirmed": "chưa xác nhận", "confirmed": "đã xác nhận", "dropped": "đã bỏ"}
RULE_ORIGINS = {
    "ai": "AI chuyển",
    "manual": "người sửa",
    "patch": "bản vá",
    "team_import": "đội nạp",
}
VERSION_ORIGINS = {
    "extract": "chuyển luật",
    "team_import": "đội nạp",
    "edit": "sửa lại",
    "patch": "bản vá",
}
SOURCES = {"catalog": "danh mục", "ai": "AI"}  # F10.3

FIELDS = {
    "amount": "Số tiền giới hạn X",
    "comparison": "So sánh",
    "scope": "Phạm vi cộng dồn (CD1)",
    "window_hours": "Độ dài cửa sổ (giờ)",
    "window_kind": "Kiểu cửa sổ (CD5)",
    "channels": "Kênh áp dụng (CD4)",
    "applies_to": "Áp cho",
    "known_def": "Định nghĩa người nhận quen (CD2)",
    "max_limit": "Mức tối đa được nâng tới",
    "mode": "Hiệu lực (CD3)",
    "delay_hours": "Độ dài khoảng trễ (giờ)",
    "trigger": "Sự kiện kích hoạt",
    "hours": "Số giờ chờ",
    "cap": "Số tiền tối đa khi chờ",
    "condition": "Điều kiện",
    "threshold": "Ngưỡng",
    "methods": "Phương thức",
}
FIELDS_BY_TYPE = {("CH", "mode"): "Trong lúc chờ"}

VALUES = {
    "unclear": "chưa rõ",
    "le": "≤ (tối đa X)",
    "lt": "< (dưới X)",
    "per_tx": "từng giao dịch",
    "per_recipient": "theo người nhận",
    "all_new": "mọi người nhận mới",
    "rolling": "trượt",
    "calendar": "ngày lịch",
    "transfer_only": "chỉ chuyển tiền",
    "all_out": "mọi kênh ra",
    "new_recipients": "người nhận mới",
    "all_recipients": "mọi người nhận",
    "any": "quen sau bất kỳ lần nhận thành công nào",
    "same_size": "quen khi đã nhận một khoản từ hạn mức người nhận mới trở lên",
    "now": "hiệu lực ngay",
    "delayed": "sau khoảng trễ",
    "block": "chặn hẳn",
    "cap": "chỉ cho tối đa một số tiền mỗi giao dịch",
    "add_device": "thêm thiết bị",
    "sim_swap": "đổi SIM",
    "new_recipient": "người nhận mới",
    "limit_change": "đổi hạn mức",
    "threshold": "giao dịch từ một ngưỡng",
    "new_device": "thiết bị mới",
    "otp": "OTP",
    "pin": "PIN",
    "biometric": "sinh trắc",
}

ALLOWED = {
    "money": "số nguyên dương, đơn vị đồng",
    "hours": "số nguyên từ {low} đến {high}",
    "choice": "một giá trị trong danh sách",
    "multi": "ít nhất một giá trị trong danh sách",
}

DIMENSIONS = {
    "CD1": "Phạm vi cộng dồn hạn mức",
    "CD2": "Định nghĩa người nhận quen",
    "CD3": "Độ trễ khi đổi hạn mức",
    "CD4": "Kênh tiền ra mà hạn mức áp vào",
    "CD5": "Cửa sổ thời gian",
}

CAPABILITIES = {
    "D5.1": "D5.1 có OTP",
    "D5.2": "D5.2 đã đổi được SIM",
    "D5.3": "D5.3 có phiên đăng nhập trên thiết bị của chủ tài khoản",
    "D5.4": "D5.4 có PIN",
    "D5.5": "D5.5 chủ tài khoản hợp tác hoàn toàn",
}

GATES = {
    "G1": "G1 thiết bị mới",
    "G2.otp": "G2 xác thực lại: OTP",
    "G2.pin": "G2 xác thực lại: PIN",
    "G2.biometric": "G2 xác thực lại: sinh trắc",
    "G3": "G3 thời gian chờ",
}

JOURNEYS = {
    1: "Viện phí: 09:00 chuyển 20.000.000 đ cho người nhận mới N1, hạn 11:00 ngày 1",
    2: "Tiền cọc và tiền nhà: 7.000.000 đ cho N1 và 4.000.000 đ cho N2, cùng ngày lịch",
    3: "Trả một người nhận mới hai lần: 6.000.000 đ lúc 09:00 và 15:00, hạn 24 giờ",
    4: "Gửi người thân từng nhận 5 triệu: 30.000.000 đ cho NT, hạn 24 giờ",
    5: "Mất điện thoại, máy mới: thêm thiết bị rồi chuyển 3.000.000 đ cho NT",
    6: "Voucher làm quà: mua voucher 12.000.000 đ, hạn 24 giờ",
}
JOURNEY_PASSED = "qua"
JOURNEY_HELD = "bị giữ {n} giờ"
JOURNEY_BLOCKED = "bị chặn ở bước {k}"

STEP_RESULTS = {"passed": "qua", "blocked": "chặn", "wait": "chờ"}
CHANNELS = {"voucher": "kênh voucher", "topup": "kênh nạp thẻ", "bill": "kênh hóa đơn"}  # S3
STEP_TEXT = {
    "transfer": "Chuyển {amount} cho người nhận {recipient}",
    "other_channel": "Tiền ra {channel}: {amount}",
    "change_limit": "Đổi hạn mức lên {new_limit}",
    "add_device": "Thêm thiết bị",
    "sim_swap": "Đổi SIM",
    "wait": "Chờ tới {until}",
}

REGRESSION = {True: "còn hở", False: "đã đóng"}  # F9.2
TRADEOFF = "đánh đổi"  # F8.6
NO_SESSION_ZERO = (
    "Năng lực D5.3 đang tắt và kẻ tấn công không thêm được thiết bị, nên không làm được hành "
    "động nào: mức mất 0 đ ở mọi tổ hợp."
)
UNLIMITED = "không giới hạn"
HOURLY_TICKS = "mỗi giờ, cộng mốc tại mỗi biên của luật"
