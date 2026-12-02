"""Lượt AI (N9.2) và trần chi (N9.5): giữ chỗ, chốt, hoàn (HLD 6.2, 6.3).

Giữ chỗ lượt, giữ chỗ chi phí và thêm hàng ai_call `pending` nằm trong cùng một giao dịch
BEGIN IMMEDIATE. Nhờ vậy mọi khoản giữ chỗ luôn có một hàng ai_call để chốt, kể cả khi
máy chủ khởi động lại giữa lời gọi.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from rulegap.settings import Settings
from rulegap.storage.db import Database
from rulegap.storage.models import AiCall
from rulegap.storage.repos import ai

# Việt Nam không có giờ mùa hè, nên UTC+7 cố định đúng với Asia/Ho_Chi_Minh mà không cần
# dữ liệu múi giờ trong ảnh Docker.
_VN_OFFSET = timedelta(hours=7)


class QuotaExceeded(Exception):
    def __init__(self, limit: int):
        super().__init__(limit)
        self.limit = limit


class SpendCapReached(Exception):
    pass


def vn_day(now: datetime) -> date:
    """Ngày của bộ đếm lượt: đặt lại 00:00 giờ Việt Nam (N9.2)."""
    return (now + _VN_OFFSET).date()


def quota_limit(settings: Settings, is_shared: bool) -> int:
    return settings.quota_shared if is_shared else settings.quota_normal


def max_cost(settings: Settings, input_tokens: int, max_output_tokens: int) -> int:
    """Chi phí tối đa một lời gọi, micro-USD, làm tròn lên (architecture 2)."""
    total = input_tokens * settings.price_input_per_mtok
    total += max_output_tokens * settings.price_output_per_mtok
    return -(-total // 1_000_000)


def actual_cost(settings: Settings, input_tokens: int, output_tokens: int) -> int:
    return max_cost(settings, input_tokens, output_tokens)


@dataclass(frozen=True)
class CallRequest:
    account_id: int
    ruleset_id: int | None
    task: str
    model: str
    cost: int  # khoản giữ chỗ, micro-USD
    quota_limit: int | None  # None: không giữ lượt (lần thử lại F2.6)


def reserve_call(db: Database, settings: Settings, request: CallRequest, now: datetime) -> int:
    """Giữ chỗ và tạo ai_call pending. Trả id; QuotaExceeded hoặc SpendCapReached thì không
    có gì được ghi và không lời gọi nào được gửi đi."""
    day = vn_day(now) if request.quota_limit is not None else None
    with db.immediate() as session:
        ledger = ai.ledger(session)
        if ledger.actual + ledger.reserved + request.cost > settings.spend_cap_micro_usd:
            raise SpendCapReached
        if day is not None and request.quota_limit is not None:
            counter = ai.quota_row(session, request.account_id, day)
            if counter.used + counter.reserved + 1 > request.quota_limit:
                raise QuotaExceeded(request.quota_limit)
            counter.reserved += 1
        ledger.reserved += request.cost
        call = AiCall(
            account_id=request.account_id,
            ruleset_id=request.ruleset_id,
            task=request.task,
            model=request.model,
            status="pending",
            cost_reserved=request.cost,
            counted=False,
            quota_day=day,
            created_at=now,
        )
        return ai.add_call(session, call).id


@dataclass(frozen=True)
class CallOutcome:
    status: str  # ok | timeout | error
    raw_output: str | None
    cost_actual: int
    counted: bool  # lượt có bị tính không (F2.3, F2.5, F2.6)
    duration_ms: int | None


def settle_call(db: Database, call_id: int, outcome: CallOutcome) -> None:
    """Thay khoản giữ chỗ bằng chi phí thực; chốt hoặc hoàn lượt."""
    with db.immediate() as session:
        call = ai.get_call(session, call_id)
        if call is None or call.status != "pending":
            return
        ledger = ai.ledger(session)
        ledger.reserved -= call.cost_reserved
        ledger.actual += outcome.cost_actual
        if call.quota_day is not None:
            counter = ai.quota_row(session, call.account_id, call.quota_day)
            counter.reserved -= 1
            counter.used += 1 if outcome.counted else 0
        call.status = outcome.status
        call.raw_output = outcome.raw_output
        call.cost_actual = outcome.cost_actual
        call.counted = outcome.counted
        call.duration_ms = outcome.duration_ms


def settle_pending_calls(db: Database) -> int:
    """Khởi động: lời gọi dở được chốt bằng khoản đã giữ chỗ, lượt được hoàn (HLD 6.3)."""
    with db.session() as session:
        pending = [(c.id, c.cost_reserved) for c in ai.pending_calls(session)]
    for call_id, reserved in pending:
        outcome = CallOutcome("error", None, reserved, counted=False, duration_ms=None)
        settle_call(db, call_id, outcome)
    return len(pending)
