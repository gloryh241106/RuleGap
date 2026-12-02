"""Cổng AI với nhà cung cấp giả (F2.5, F2.6, N1.2, N9.2, N9.5, T4; architecture 12)."""

import asyncio

import pytest

from rulegap.access import accounts, usage
from rulegap.ai.adapter import OpenAiCompatProvider
from rulegap.ai.gateway import AiBusy, AiFailed, AiGateway, AiSchemaError, AiTimeout
from rulegap.ai.tasks.extract_rules import ExtractRules
from rulegap.domain.draft import SCHEMA_ERROR_REASON
from rulegap.settings import Settings
from rulegap.storage.repos import ai
from tests.conftest import NOW
from tests.fakes.ai_server import Reply

TEXT = "Chuyển tối đa 10 triệu mỗi ngày. Không giao dịch ở nước ngoài."
GOOD_RULE = {
    "type": "HM",
    "quote": "Chuyển tối đa 10 triệu mỗi ngày.",
    "amount_text": "10 triệu",
    "comparison": "le",
    "comparison_quote": "tối đa",
    "scope": "unclear",
    "window_hours": 24,
    "window_kind": "calendar",
    "window_kind_quote": "mỗi ngày",
    "channels": "unclear",
    "applies_to": "all_recipients",
}
GOOD = {"rules": [GOOD_RULE], "unrepresentable": [], "not_rule": []}


@pytest.fixture
def settings(fake_ai):
    return Settings(
        ai_base_url=fake_ai.base_url,
        gemini_api_key="test-key",
        ai_timeout_seconds=0.5,
    )


@pytest.fixture
def principal(db, settings):
    return accounts.register(db, settings, "alice", "matkhau-alice", NOW)


@pytest.fixture
def gateway(db, settings):
    provider = OpenAiCompatProvider(
        settings.ai_base_url, "test-key", settings.ai_model, settings.ai_timeout_seconds + 5
    )
    return AiGateway(provider, db, settings, lambda: NOW)


def run(gateway, principal):
    return asyncio.run(gateway.run(ExtractRules(), TEXT, principal, None))


def quota(db, principal):
    with db.session() as s:
        row = ai.quota_row(s, principal.account_id, usage.vn_day(NOW))
        return row.reserved, row.used


def test_valid_output_counts_one_quota_and_keeps_raw_output(db, fake_ai, gateway, principal):
    fake_ai.push(Reply.json(GOOD))
    result = run(gateway, principal)
    assert [r.quote for r in result.value.rules] == [GOOD_RULE["quote"]]
    assert quota(db, principal) == (0, 1)
    with db.session() as s:
        call = ai.get_call(s, result.call_id)
        assert (call.status, call.counted, call.task) == ("ok", True, "extract_rules")
        assert '"amount_text"' in call.raw_output


def test_request_uses_openai_compatible_json_schema(fake_ai, gateway, principal):
    fake_ai.push(Reply.json(GOOD))
    run(gateway, principal)
    request = fake_ai.requests[0]
    assert request["path"] == "/v1beta/openai/chat/completions"
    body = request["body"]
    assert body["model"] == "gemini-3.8-flash"
    assert body["response_format"]["type"] == "json_schema"
    assert body["reasoning_effort"] == "low"
    assert body["max_tokens"] == 8192
    assert TEXT in body["messages"][1]["content"]


def test_f2_5_timeout_refunds_quota_and_settles_reserved_cost(db, fake_ai, gateway, principal):
    fake_ai.push(Reply.json(GOOD, delay=1.5))
    with pytest.raises(AiTimeout):
        run(gateway, principal)
    assert quota(db, principal) == (0, 0)
    with db.session() as s:
        ledger = ai.ledger(s)
        assert ledger.reserved == 0 and ledger.actual > 0
        assert [c.status for c in ai.pending_calls(s)] == []


def test_t4_rate_limit_is_reported_busy_without_retry(db, fake_ai, gateway, principal):
    fake_ai.push(Reply(status=429), Reply.json(GOOD))
    with pytest.raises(AiBusy):
        run(gateway, principal)
    assert len(fake_ai.requests) == 1
    assert quota(db, principal) == (0, 0)


def test_provider_error_is_reported(db, fake_ai, gateway, principal):
    fake_ai.push(Reply(status=500))
    with pytest.raises(AiFailed):
        run(gateway, principal)


def test_f2_6_wrong_then_right_retries_once_without_extra_quota(db, fake_ai, gateway, principal):
    fake_ai.push(Reply(content="không phải JSON"), Reply.json(GOOD))
    result = run(gateway, principal)
    assert len(result.value.rules) == 1
    assert len(fake_ai.requests) == 2
    assert quota(db, principal) == (0, 1)


def test_f2_6_wrong_twice_fails(db, fake_ai, gateway, principal):
    bad = {"rules": [{"type": "HM"}], "unrepresentable": [], "not_rule": []}
    fake_ai.push(Reply.json(bad), Reply.json(bad))
    with pytest.raises(AiSchemaError):
        run(gateway, principal)
    assert quota(db, principal) == (0, 1)


def test_f2_6_partly_wrong_keeps_good_rules(fake_ai, gateway, principal):
    broken = {"type": "HM", "quote": "Không giao dịch ở nước ngoài.", "amount_text": 5}
    fake_ai.push(Reply.json(GOOD | {"rules": [GOOD_RULE, broken]}))
    result = run(gateway, principal).value
    assert len(result.rules) == 1
    assert [(u.quote, u.reason) for u in result.unrepresentable] == [
        ("Không giao dịch ở nước ngoài.", SCHEMA_ERROR_REASON)
    ]


def test_n9_4_quota_exhausted_sends_nothing(db, fake_ai, gateway, principal, settings):
    for _ in range(settings.quota_normal):
        call = usage.reserve_call(
            db, settings, usage.CallRequest(principal.account_id, None, "t", "m", 0, 20), NOW
        )
        usage.settle_call(db, call, usage.CallOutcome("ok", "", 0, True, 0))
    with pytest.raises(usage.QuotaExceeded):
        run(gateway, principal)
    assert fake_ai.requests == []


def test_n9_5_spend_cap_sends_nothing(db, fake_ai, principal, settings):
    capped = settings.model_copy(update={"spend_cap_micro_usd": 10})
    provider = OpenAiCompatProvider(capped.ai_base_url, "k", capped.ai_model, 5)
    gateway = AiGateway(provider, db, capped, lambda: NOW)
    with pytest.raises(usage.SpendCapReached):
        run(gateway, principal)
    assert fake_ai.requests == []


def test_reservation_uses_max_tokens_at_output_price(db, fake_ai, gateway, principal, settings):
    fake_ai.push(Reply.json(GOOD))
    result = run(gateway, principal)
    with db.session() as s:
        call = ai.get_call(s, result.call_id)
    assert call.cost_reserved >= usage.max_cost(settings, 0, 8192)
    assert call.cost_actual == usage.actual_cost(settings, 100, 50)


def test_missing_key_fails_before_reserving(db, settings, principal):
    gateway = AiGateway(None, db, settings, lambda: NOW)
    with pytest.raises(AiFailed):
        run(gateway, principal)
    assert quota(db, principal) == (0, 0)
