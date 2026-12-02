"""xac_nhan: đường duy nhất từ bộ luật nháp sang phiên bản (HLD 2.1, B6). Người giữ: Hùng."""

from __future__ import annotations

from collections.abc import Sequence

from rulegap.domain.draft import DraftRule, code_number
from rulegap.domain.schema import RuleDoc, RuleStatus


class UnconfirmedRules(Exception):
    """F3.1: còn N luật chưa xác nhận."""

    def __init__(self, count: int):
        super().__init__(count)
        self.count = count


class NothingToRun(Exception):
    """Mọi luật đã bỏ: phiên bản không có luật nào cho máy dò (F2.3, F2.4)."""


def confirm(rules: Sequence[DraftRule]) -> tuple[RuleDoc, ...]:
    """Luật nháp → luật của phiên bản, sắp theo mã. Luật đã bỏ không vào phiên bản (F3.4)."""
    pending = sum(1 for r in rules if r.status == RuleStatus.UNCONFIRMED)
    if pending:
        raise UnconfirmedRules(pending)
    confirmed = [r.to_rule_doc() for r in rules if r.status == RuleStatus.CONFIRMED]
    if not confirmed:
        raise NothingToRun
    return tuple(sorted(confirmed, key=lambda d: code_number(d.code)))
