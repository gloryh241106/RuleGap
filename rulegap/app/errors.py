"""Lỗi nghiệp vụ tầng web cần bắt. web chỉ import app (architecture 5.2), nên app gom các
lớp lỗi của access, ai, domain về đây và thêm lỗi của chính use case."""

from __future__ import annotations

from rulegap.access.accounts import (
    InvalidCredentials,
    InvalidUsername,
    UsernameTaken,
    WeakPassword,
)
from rulegap.access.ip_limit import RateLimited
from rulegap.access.permissions import NotFound
from rulegap.access.usage import QuotaExceeded, SpendCapReached
from rulegap.ai.gateway import AiBusy, AiFailed, AiSchemaError, AiTimeout
from rulegap.domain.confirm import NothingToRun, UnconfirmedRules
from rulegap.domain.draft import IncompleteRule, InvalidFieldValue, NotEditable


class EmptyText(Exception):
    """F1.2."""


class TextTooLong(Exception):
    """F1.3."""


class EmptySelection(Exception):
    """F4.5: mỗi chỗ mơ hồ còn ít nhất một cách hiểu."""


class NoGaps(Exception):
    """F8.2: không có lỗ hổng thì không đề xuất vá."""


class RunNotDone(Exception):
    """Báo cáo, chi tiết, đề xuất vá chỉ có khi lần chạy đã xong (N2.4)."""


class NoValidPatch(Exception):
    """F8.3: AI không đưa ra được bản vá hợp lệ nào."""

    def __init__(self, rejected: int):
        super().__init__(rejected)
        self.rejected = rejected


class ImportInvalid(Exception):
    """F15.2: bộ luật nạp sai lược đồ; mang danh sách (luật, trường, lý do)."""

    def __init__(self, problems: list[tuple[str, str, str]]):
        super().__init__(problems)
        self.problems = problems


__all__ = [
    "AiBusy",
    "AiFailed",
    "AiSchemaError",
    "AiTimeout",
    "EmptySelection",
    "EmptyText",
    "ImportInvalid",
    "IncompleteRule",
    "InvalidCredentials",
    "InvalidFieldValue",
    "InvalidUsername",
    "NoGaps",
    "NoValidPatch",
    "NotEditable",
    "NotFound",
    "NothingToRun",
    "QuotaExceeded",
    "RateLimited",
    "RunNotDone",
    "SpendCapReached",
    "TextTooLong",
    "UnconfirmedRules",
    "UsernameTaken",
    "WeakPassword",
]
