"""Che dữ liệu định danh (F2.11, HLD 7). Người giữ: Hùng.

Chạy ngay khi nhận văn bản, trước khi lưu và trước khi gửi AI (B8). Che lần hai cho cùng
kết quả, vì MASK không chứa chữ số (architecture 7.2).
"""

from __future__ import annotations

import re
import unicodedata

MASK = "[đã che]"

# Số điện thoại: bắt đầu bằng 0 hoặc +84, 10–11 chữ số, cho phép một dấu cách, chấm, gạch
# ngang giữa các nhóm. Hai lookbehind cố định thay cho một lookbehind độ dài thay đổi: không
# bắt đầu giữa một số khác như "1.000.000.000".
_PHONE = re.compile(r"(?<![\d+])(?<!\d[ .\-])(?:\+84|0)(?:[ .\-]?\d){9,10}(?![ .\-]?\d)")

# Dãy số dài trông như số tài khoản hoặc số giấy tờ: từ 9 chữ số liền.
_LONG_DIGITS = re.compile(r"(?<!\d)\d{9,}(?!\d)")

# Danh sách ở F2.11 là đủ (HLD 7).
_MONEY_WORD_BEFORE = re.compile(
    r"(?<!\w)(?:hạn mức|tối đa|chuyển|vượt|mỗi giao dịch)\s*:?\s*$", re.IGNORECASE
)
_MONEY_UNIT_AFTER = re.compile(r"\s*(?:đồng|đ|vnd|nghìn|k|triệu|tr)(?!\w)", re.IGNORECASE)


def _is_amount(text: str, start: int, end: int) -> bool:
    return bool(_MONEY_WORD_BEFORE.search(text, 0, start) or _MONEY_UNIT_AFTER.match(text, end))


def _mask_long_digits(text: str) -> str:
    parts: list[str] = []
    last = 0
    for match in _LONG_DIGITS.finditer(text):
        if _is_amount(text, match.start(), match.end()):
            continue
        parts.append(text[last : match.start()])
        parts.append(MASK)
        last = match.end()
    parts.append(text[last:])
    return "".join(parts)


def mask(text: str) -> str:
    """Trả văn bản đã che. Văn bản được chuẩn hóa NFC để trích dẫn so khớp ổn định."""
    text = unicodedata.normalize("NFC", text)
    # Số điện thoại luôn bị che, kể cả sau từ chỉ tiền (HLD 7), nên che trước.
    text = _PHONE.sub(MASK, text)
    return _mask_long_digits(text)
