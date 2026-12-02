"""Kiểm trích dẫn nguyên văn (HLD 5.1). Người giữ: Hùng.

Trích dẫn của AI phải nằm nguyên văn trong văn bản đã che, sau khi chuẩn hóa khoảng trắng và
dấu ngoặc. Không chuẩn hóa chữ hoa, dấu câu hay dấu tiếng Việt: lệch ở đó là bịa câu.
"""

from __future__ import annotations

import re
import unicodedata

_QUOTE_CHARS = str.maketrans({"“": '"', "”": '"', "„": '"', "«": '"', "»": '"', "‘": "'", "’": "'"})
_SPACES = re.compile(r"\s+")


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text).translate(_QUOTE_CHARS)
    return _SPACES.sub(" ", text).strip()


def quote_in_text(quote: str, text: str) -> bool:
    """Trích dẫn rỗng không bao giờ hợp lệ."""
    needle = normalize(quote)
    return bool(needle) and needle in normalize(text)
