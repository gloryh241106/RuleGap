"""Tài khoản, quyền, lượt AI, trần chi, giới hạn IP (F11, N9.2, N9.3, N9.5; HLD 6)."""

from datetime import timedelta

import pytest

from rulegap.access import accounts, usage
from rulegap.access.ip_limit import IpRateLimiter, RateLimited
from rulegap.access.permissions import Action, Kind, NotFound, Ref, authorize
from rulegap.settings import Settings
from rulegap.storage.models import RuleSet
from rulegap.storage.repos import ai, rulesets
from tests.conftest import NOW

SETTINGS = Settings(
    team_usernames=frozenset({"hoang", "giamkhao"}),
    shared_username="giamkhao",
    shared_password="matkhau-chung",
    spend_cap_micro_usd=1_000,
)


def _request(account_id: int, limit: int | None = 20, cost: int = 10) -> usage.CallRequest:
    return usage.CallRequest(account_id, None, "extract_rules", "m", cost, limit)


def _ok(counted: bool = True, cost: int = 3) -> usage.CallOutcome:
    return usage.CallOutcome("ok", "{}", cost, counted, 5)


@pytest.fixture
def alice(db):
    return accounts.register(db, SETTINGS, "alice", "matkhau-alice", NOW)


# --- F11 --------------------------------------------------------------------------------


def test_f11_2_register_then_login(db, alice):
    assert accounts.authenticate(db, SETTINGS, "alice", "matkhau-alice") == alice


def test_wrong_password_is_rejected(db, alice):
    with pytest.raises(accounts.InvalidCredentials):
        accounts.authenticate(db, SETTINGS, "alice", "sai-mat-khau")


def test_duplicate_username_is_rejected(db, alice):
    with pytest.raises(accounts.UsernameTaken):
        accounts.register(db, SETTINGS, "alice", "matkhau-khac", NOW)


@pytest.mark.parametrize("name", ["ab", "có dấu", "a" * 33, "x y"])
def test_invalid_username_is_rejected(db, name):
    with pytest.raises(accounts.InvalidUsername):
        accounts.register(db, SETTINGS, name, "matkhau-dai", NOW)


def test_short_password_is_rejected(db):
    with pytest.raises(accounts.WeakPassword):
        accounts.register(db, SETTINGS, "bob", "ngan", NOW)


def test_f11_1_shared_account_is_created_and_is_never_team(db):
    accounts.ensure_shared_account(db, SETTINGS, NOW)
    judge = accounts.authenticate(db, SETTINGS, "giamkhao", "matkhau-chung")
    assert judge.is_shared and not judge.is_team


def test_team_username_marks_principal_as_team(db):
    hoang = accounts.register(db, SETTINGS, "hoang", "matkhau-hoang", NOW)
    assert hoang.is_team


# --- Quyền theo bộ luật (F11.3, architecture 8.4) ---------------------------------------


def _owned(db, owner_id: int | None, is_sample: bool = False) -> int:
    with db.session() as s:
        rs = RuleSet(owner_id=owner_id, is_sample=is_sample, origin="paste", created_at=NOW)
        return rulesets.add_ruleset(s, rs).id


def test_f11_3_other_account_cannot_see_ruleset(db, alice):
    bob = accounts.register(db, SETTINGS, "bob", "matkhau-bob", NOW)
    rs = _owned(db, alice.account_id)
    with db.session() as s:
        assert authorize(s, alice, Ref(Kind.RULESET, rs), Action.WRITE).id == rs
        with pytest.raises(NotFound):
            authorize(s, bob, Ref(Kind.RULESET, rs), Action.READ)
        with pytest.raises(NotFound):
            authorize(s, None, Ref(Kind.RULESET, rs), Action.READ)


def test_sample_can_be_read_and_run_without_login_but_never_written(db):
    rs = _owned(db, None, is_sample=True)
    with db.session() as s:
        authorize(s, None, Ref(Kind.RULESET, rs), Action.RUN)
        with pytest.raises(NotFound):
            authorize(s, None, Ref(Kind.RULESET, rs), Action.WRITE)


def test_missing_entity_is_not_found(db, alice):
    with db.session() as s, pytest.raises(NotFound):
        authorize(s, alice, Ref(Kind.RUN, 999), Action.READ)


# --- Lượt AI (N9.2) ---------------------------------------------------------------------


def test_n9_2_normal_account_is_refused_at_call_21(db, alice):
    for _ in range(20):
        call = usage.reserve_call(db, SETTINGS, _request(alice.account_id, cost=1), NOW)
        usage.settle_call(db, call, _ok(cost=0))
    with pytest.raises(usage.QuotaExceeded) as err:
        usage.reserve_call(db, SETTINGS, _request(alice.account_id, cost=1), NOW)
    assert err.value.limit == 20


def test_n9_2_shared_account_is_refused_at_call_101(db):
    accounts.ensure_shared_account(db, SETTINGS, NOW)
    judge = accounts.authenticate(db, SETTINGS, "giamkhao", "matkhau-chung")
    limit = usage.quota_limit(SETTINGS, judge.is_shared)
    for _ in range(100):
        call = usage.reserve_call(db, SETTINGS, _request(judge.account_id, limit, 0), NOW)
        usage.settle_call(db, call, _ok(cost=0))
    with pytest.raises(usage.QuotaExceeded) as err:
        usage.reserve_call(db, SETTINGS, _request(judge.account_id, limit, 0), NOW)
    assert err.value.limit == 100


def test_n9_2_quota_resets_at_midnight_vietnam_time(db, alice):
    # 16:59 UTC là 23:59 giờ Việt Nam; 17:00 UTC là 00:00 ngày hôm sau.
    late = NOW.replace(hour=16, minute=59)
    assert usage.vn_day(late) != usage.vn_day(late + timedelta(minutes=1))


def test_f2_5_refunded_call_does_not_use_quota(db, alice):
    call = usage.reserve_call(db, SETTINGS, _request(alice.account_id), NOW)
    usage.settle_call(db, call, usage.CallOutcome("timeout", None, 10, False, 60_000))
    with db.session() as s:
        row = ai.quota_row(s, alice.account_id, usage.vn_day(NOW))
        assert (row.reserved, row.used) == (0, 0)


def test_f2_6_retry_without_quota_does_not_count(db, alice):
    call = usage.reserve_call(db, SETTINGS, _request(alice.account_id, limit=None), NOW)
    usage.settle_call(db, call, _ok(counted=False))
    with db.session() as s:
        assert ai.quota_row(s, alice.account_id, usage.vn_day(NOW)).used == 0


# --- Trần chi (N9.5) --------------------------------------------------------------------


def test_n9_5_reservation_over_cap_sends_nothing(db, alice):
    with pytest.raises(usage.SpendCapReached):
        usage.reserve_call(db, SETTINGS, _request(alice.account_id, cost=1_001), NOW)
    with db.session() as s:
        assert ai.pending_calls(s) == []


def test_n9_5_cap_accumulates_across_days(db, alice):
    for day in range(3):
        call = usage.reserve_call(
            db, SETTINGS, _request(alice.account_id, cost=300), NOW + timedelta(days=day)
        )
        usage.settle_call(db, call, _ok(cost=300))
    with pytest.raises(usage.SpendCapReached):
        usage.reserve_call(db, SETTINGS, _request(alice.account_id, cost=200), NOW)


def test_settle_replaces_reservation_with_actual_cost(db, alice):
    call = usage.reserve_call(db, SETTINGS, _request(alice.account_id, cost=500), NOW)
    usage.settle_call(db, call, _ok(cost=40))
    with db.session() as s:
        ledger = ai.ledger(s)
        assert (ledger.reserved, ledger.actual) == (0, 40)


def test_n9_5_pending_call_is_settled_at_startup_and_ai_usable_again(db, alice):
    usage.reserve_call(db, SETTINGS, _request(alice.account_id, cost=900), NOW)
    assert usage.settle_pending_calls(db) == 1
    with db.session() as s:
        ledger = ai.ledger(s)
        assert (ledger.reserved, ledger.actual) == (0, 900)
        assert ai.quota_row(s, alice.account_id, usage.vn_day(NOW)).used == 0
    usage.reserve_call(db, SETTINGS, _request(alice.account_id, cost=100), NOW)


def test_reservation_cost_rounds_up_from_list_prices():
    # 1000 token vào × 0,75 + 100 token ra × 3,75 = 1125 micro-USD
    assert usage.max_cost(Settings(), 1000, 100) == 1125
    assert usage.max_cost(Settings(), 1, 0) == 1


# --- Giới hạn IP (N9.3) -----------------------------------------------------------------


def test_n9_3_twentieth_action_passes_twenty_first_is_refused():
    limiter = IpRateLimiter(20, 60)
    for i in range(20):
        limiter.check("1.2.3.4", now=float(i))
    with pytest.raises(RateLimited):
        limiter.check("1.2.3.4", now=30.0)
    limiter.check("5.6.7.8", now=30.0)


def test_n9_3_window_slides():
    limiter = IpRateLimiter(20, 60)
    for _ in range(20):
        limiter.check("ip", now=0.0)
    limiter.check("ip", now=60.0)
