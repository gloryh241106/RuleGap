"""Bộ đọc số tiền tiếng Việt (F2.7, F2.8; HLD 5.2). Người giữ: Hùng.

AI chỉ ra đoạn chữ chứa số tiền; hàm này đổi đoạn đó thành số nguyên đồng. Không đọc được
chắc chắn thì trả None, nghĩa là *cần nhập lại* (F2.8). AI không bao giờ tự tính số (N3).
"""

from __future__ import annotations

import re
import unicodedata
from fractions import Fraction

from rulegap.domain.masking import MASK

# Đơn vị → hệ số. Thêm đơn vị mới bằng cách thêm vào bảng (CONVENTION 2.2, chữ O).
UNITS: dict[str, int] = {
    "tỷ": 1_000_000_000,
    "tỉ": 1_000_000_000,
    "triệu": 1_000_000,
    "tr": 1_000_000,
    "nghìn": 1_000,
    "ngàn": 1_000,
    "k": 1_000,
    "đồng": 1,
    "đ": 1,
    "vnd": 1,
}

# Số đi kèm đơn vị này không phải số tiền, ví dụ "trong 24 giờ".
NON_MONEY_UNITS = ("giờ", "tiếng", "ngày", "phút", "lần", "%")

# Từ làm số tiền mơ hồ (F2.8).
VAGUE_WORDS = ("khoảng", "vài", "gần", "tầm", "chừng", "xấp xỉ", "cỡ", "ước")

_UNIT_ALT = "|".join(sorted(map(re.escape, UNITS), key=len, reverse=True))
_SKIP_ALT = "|".join(map(re.escape, NON_MONEY_UNITS))
_AMOUNT = re.compile(rf"(?<![\w.,])(\d[\d.,]*)\s*(?:({_UNIT_ALT})(?!\w)|({_SKIP_ALT}))?")
_VAGUE = re.compile(rf"(?<!\w)(?:{'|'.join(VAGUE_WORDS)})(?!\w)|~")


def _parse_number(token: str) -> Fraction | None:
    token = token.rstrip(".,")
    if token.isdigit():
        return Fraction(int(token))
    if "." in token and "," in token:
        # Dấu xuất hiện cuối là dấu thập phân, dấu kia là dấu nghìn: "1.000,50".
        decimal = "," if token.rfind(",") > token.rfind(".") else "."
        thousands = "." if decimal == "," else ","
        whole, _, frac = token.rpartition(decimal)
        integer = _parse_grouped(whole, thousands)
        if integer is None or not frac.isdigit():
            return None
        return integer + Fraction(int(frac), 10 ** len(frac))
    sep = "." if "." in token else ","
    grouped = _parse_grouped(token, sep)
    if grouped is not None:
        return grouped
    head, _, frac = token.partition(sep)
    if head.isdigit() and frac.isdigit():  # "1,5 triệu", "1.5 triệu"
        return Fraction(int(head)) + Fraction(int(frac), 10 ** len(frac))
    return None


def _parse_grouped(token: str, sep: str) -> Fraction | None:
    """Số có dấu nghìn: nhóm đầu 1–3 chữ số, các nhóm sau đúng 3 chữ số."""
    groups = token.split(sep)
    if not all(g.isdigit() for g in groups) or not 1 <= len(groups[0]) <= 3:
        return None
    if len(groups) < 2 or any(len(g) != 3 for g in groups[1:]):
        return None
    return Fraction(int("".join(groups)))


def parse_money(text: str) -> int | None:
    """Đoạn chữ → số nguyên đồng > 0, hoặc None (*cần nhập lại*)."""
    text = unicodedata.normalize("NFC", text).casefold()
    if MASK in text or _VAGUE.search(text):
        return None
    amounts = [m for m in _AMOUNT.finditer(text) if not m.group(3)]
    if len(amounts) != 1:
        return None
    number = _parse_number(amounts[0].group(1))
    if number is None:
        return None
    value = number * UNITS.get(amounts[0].group(2) or "đ", 1)
    if value.denominator != 1 or value <= 0:
        return None
    return int(value)
