"""Cổng AI: thành phần duy nhất gửi yêu cầu tới nhà cung cấp (HLD 2.1, 5.1, 6.2, 6.3).

Mỗi thao tác: giữ chỗ lượt và chi phí → gửi, dừng sau 60 giây → kiểm lược đồ → sai toàn bộ
thì thử lại một lần, lần thử lại không tính lượt (F2.6) → lưu đầu ra thô và chốt chi phí.
Gateway bắt timeout và 429 tại đây (CONVENTION 4.4) và đổi thành lỗi nghiệp vụ.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from rulegap.access import usage
from rulegap.access.accounts import Principal
from rulegap.ai.adapter import (
    AiProvider,
    AiRequest,
    AiResponse,
    ProviderBusy,
    ProviderError,
    ProviderTimeout,
)
from rulegap.ai.tasks.base import AiTask, SchemaInvalid
from rulegap.settings import Settings
from rulegap.storage.db import Database


class AiTimeout(Exception):
    """F2.5: quá 60 giây, lượt được hoàn."""


class AiBusy(Exception):
    """T4: nhà cung cấp trả 429."""


class AiFailed(Exception):
    """Lỗi khác của nhà cung cấp, hoặc chưa cấu hình khóa."""


class AiSchemaError(Exception):
    """F2.6: sai lược đồ cả hai lần."""


@dataclass(frozen=True)
class GatewayResult[R]:
    value: R
    call_id: int  # lượt gọi cuối, có đầu ra thô đã lưu


class AiGateway:
    def __init__(
        self,
        provider: AiProvider | None,
        db: Database,
        settings: Settings,
        now: Callable[[], datetime],
    ):
        self._provider = provider
        self._db = db
        self._settings = settings
        self._now = now

    @property
    def model(self) -> str:
        return self._provider.model if self._provider else self._settings.ai_model

    async def run[P, R](
        self, task: AiTask[P, R], payload: P, principal: Principal, ruleset_id: int | None
    ) -> GatewayResult[R]:
        """Ném QuotaExceeded, SpendCapReached, AiTimeout, AiBusy, AiFailed, AiSchemaError."""
        if self._provider is None:
            raise AiFailed("chưa cấu hình khóa AI")
        request = task.request(payload, self._settings.ai_tasks[task.name])
        limit = usage.quota_limit(self._settings, principal.is_shared)
        first = await self._attempt(task, request, principal, ruleset_id, limit)
        try:
            return GatewayResult(task.parse(first[0], payload), first[1])
        except SchemaInvalid:
            pass
        retry = await self._attempt(task, request, principal, ruleset_id, None)
        try:
            return GatewayResult(task.parse(retry[0], payload), retry[1])
        except SchemaInvalid as err:
            raise AiSchemaError from err

    async def _attempt[P, R](
        self,
        task: AiTask[P, R],
        request: AiRequest,
        principal: Principal,
        ruleset_id: int | None,
        quota_limit: int | None,
    ) -> tuple[str, int]:
        cost = usage.max_cost(self._settings, _estimate_tokens(request), request.max_tokens)
        call = usage.CallRequest(
            principal.account_id, ruleset_id, task.name, self.model, cost, quota_limit
        )
        call_id = usage.reserve_call(self._db, self._settings, call, self._now())
        started = time.monotonic()
        try:
            response = await self._send(request)
        except (ProviderTimeout, ProviderBusy, ProviderError) as err:
            self._settle_failure(call_id, cost, started, err)
            raise _business_error(err) from err
        except BaseException as err:  # kể cả hủy tác vụ: không để khoản giữ chỗ treo
            self._settle_failure(call_id, cost, started, err)
            raise
        actual = usage.actual_cost(self._settings, response.input_tokens, response.output_tokens)
        # Có phản hồi thì thao tác tính lượt, kể cả khi 0 luật (F2.3) hay sai lược đồ.
        outcome = usage.CallOutcome(
            "ok", response.content, actual, quota_limit is not None, _ms_since(started)
        )
        usage.settle_call(self._db, call_id, outcome)
        return response.content, call_id

    async def _send(self, request: AiRequest) -> AiResponse:
        assert self._provider is not None
        try:
            return await asyncio.wait_for(
                self._provider.complete(request), timeout=self._settings.ai_timeout_seconds
            )
        except TimeoutError as err:
            raise ProviderTimeout from err

    def _settle_failure(self, call_id: int, cost: int, started: float, err: BaseException) -> None:
        if isinstance(err, ProviderTimeout):
            # Hết giờ: chốt chi phí theo khoản đã giữ chỗ, hoàn lượt (architecture 7.2).
            outcome = usage.CallOutcome("timeout", None, cost, False, _ms_since(started))
        else:
            outcome = usage.CallOutcome("error", repr(err)[:500], 0, False, _ms_since(started))
        usage.settle_call(self._db, call_id, outcome)


def _business_error(err: Exception) -> Exception:
    if isinstance(err, ProviderTimeout):
        return AiTimeout()
    if isinstance(err, ProviderBusy):
        return AiBusy()
    return AiFailed(str(err))


def _estimate_tokens(request: AiRequest) -> int:
    # shortcut: chưa có bộ đếm token; số ký tự là cận trên an toàn cho văn bản tiếng Việt.
    return len(request.system) + len(request.user) + len(str(request.schema))


def _ms_since(started: float) -> int:
    return int((time.monotonic() - started) * 1000)
