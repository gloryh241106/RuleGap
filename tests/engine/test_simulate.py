"""mo_phong: sáu hành trình D7 (spec 3.8, F6, Q24.9, Q24.10, Q24.13, Q24.17)."""

import pytest

from rulegap.engine.gates import pass_gate
from rulegap.engine.simulate import (
    CUSTOMER_CAPABILITIES,
    JOURNEY_SET_VERSION,
    JOURNEYS,
    simulate,
)
from rulegap.engine.types import (
    AppliesTo,
    AuthMethod,
    Capability,
    ChannelScope,
    ChRule,
    Comparison,
    DhRule,
    Gate,
    HmRule,
    JourneyOutcome,
    JourneyOutcomeKind,
    KnownDef,
    NqRule,
    RaiseMode,
    Scope,
    Trigger,
    WaitMode,
    WindowKind,
    XtCondition,
    XtRule,
)

MILLION = 1_000_000
PASSED = JourneyOutcomeKind.PASSED
HELD = JourneyOutcomeKind.HELD
BLOCKED = JourneyOutcomeKind.BLOCKED


def hm(
    amount=10 * MILLION,
    scope=Scope.PER_TX,
    kind=None,
    window=None,
    channels=ChannelScope.TRANSFER_ONLY,
):
    return HmRule(
        "R1", amount, Comparison.LE, scope, window, kind, channels, AppliesTo.NEW_RECIPIENTS
    )


def daily(kind, window=24, amount=10 * MILLION):
    return hm(amount, Scope.ALL_NEW, kind, window)


def nq(known_def):
    return NqRule("R2", known_def)


def dh(mode=RaiseMode.NOW, max_limit=50 * MILLION, delay=24):
    return DhRule("R3", max_limit, mode, delay)


def ch(trigger, hours, code="R4", channels=ChannelScope.TRANSFER_ONLY):
    return ChRule(code, trigger, hours, WaitMode.BLOCK, None, channels)


def outcome(no, kind, delay=None, step=None):
    return JourneyOutcome(no, kind, delay_hours=delay, blocked_step=step)


def test_3_8_journey_set_is_six_and_versioned():
    assert [j.number for j in JOURNEYS] == [1, 2, 3, 4, 5, 6]
    assert JOURNEY_SET_VERSION == "D7-v1"


def test_3_8_unknown_journey_number_is_rejected():
    with pytest.raises(ValueError):
        simulate((), 7)


@pytest.mark.parametrize("no", [1, 2, 3, 4, 5, 6])
def test_f6_1_no_rules_all_six_journeys_pass(no):
    assert simulate((), no) == outcome(no, PASSED)


def test_f7_2_simulate_is_deterministic():
    rules = (daily(WindowKind.ROLLING), nq(KnownDef.SAME_SIZE))
    assert [simulate(rules, n) for n in range(1, 7)] == [simulate(rules, n) for n in range(1, 7)]


# --- journey 1: hospital fee, 20M to a new recipient, deadline hour 11 ---


def test_3_8_j1_per_tx_cap_without_dh_is_blocked_at_step_1():
    assert simulate((hm(),), 1) == outcome(1, BLOCKED, step=1)


def test_3_8_j1_dh_now_raises_the_limit_right_away_and_passes():
    assert simulate((hm(), dh(RaiseMode.NOW)), 1) == outcome(1, PASSED)


def test_3_8_j1_dh_delayed_past_the_deadline_is_blocked():
    # raise at 9 takes effect at 33, deadline is 11
    assert simulate((hm(), dh(RaiseMode.DELAYED, delay=24)), 1) == outcome(1, BLOCKED, step=1)


def test_3_8_j1_dh_delayed_one_hour_is_held_one_hour():
    assert simulate((hm(), dh(RaiseMode.DELAYED, delay=1)), 1) == outcome(1, HELD, delay=1)


def test_q24_1_j1_dh_too_low_for_the_amount_is_not_used():
    # 15M still blocks 20M, so the customer does not change the limit
    assert simulate((hm(), dh(max_limit=15 * MILLION)), 1) == outcome(1, BLOCKED, step=1)


def test_f6_2_j1_allowed_at_hour_10_is_held_1():
    # first attempt at 9 is held (Q24.17), hold of 1h ends at 10
    assert simulate((ch(Trigger.NEW_RECIPIENT, 1),), 1) == outcome(1, HELD, delay=1)


def test_f6_2_j1_earliest_hour_12_is_blocked_at_step_1():
    assert simulate((ch(Trigger.NEW_RECIPIENT, 3),), 1) == outcome(1, BLOCKED, step=1)


def test_q24_9_j1_deadline_hour_11_is_inclusive():
    assert simulate((ch(Trigger.NEW_RECIPIENT, 2),), 1) == outcome(1, HELD, delay=2)


# --- journey 2: same calendar day, deadline hour 23 ---


def test_3_8_j2_rolling_6h_limit_frees_up_at_hour_15_held_6():
    # 7M at 9 leaves the window at 15; 4M to N2 then fits
    assert simulate((daily(WindowKind.ROLLING, window=6),), 2) == outcome(2, HELD, delay=6)


def test_q24_8_j2_calendar_window_ignores_length_and_is_blocked_before_midnight():
    # frees up only at hour 24, after the deadline 23
    assert simulate((daily(WindowKind.CALENDAR, window=6),), 2) == outcome(2, BLOCKED, step=2)


def test_3_8_j2_rolling_24h_frees_up_at_33_after_the_deadline():
    assert simulate((daily(WindowKind.ROLLING),), 2) == outcome(2, BLOCKED, step=2)


# --- journey 3: two payments to N1, second at hour 15, deadline hour 33 ---


def test_3_8_j3_rolling_24h_second_transfer_allowed_at_33_held_18():
    # CD2 (b) X=10M: 6M does not make N1 known, so 12M counts against the 10M limit.
    rules = (daily(WindowKind.ROLLING), nq(KnownDef.SAME_SIZE))
    assert simulate(rules, 3) == outcome(3, HELD, delay=18)


def test_3_8_j3_calendar_second_transfer_allowed_at_24_held_9():
    rules = (daily(WindowKind.CALENDAR), nq(KnownDef.SAME_SIZE))
    assert simulate(rules, 3) == outcome(3, HELD, delay=9)


@pytest.mark.parametrize("kind", [WindowKind.ROLLING, WindowKind.CALENDAR])
def test_cd2a_j3_n1_known_after_first_transfer_so_second_is_not_new_and_passes(kind):
    assert simulate((daily(kind), nq(KnownDef.ANY)), 3) == outcome(3, PASSED)


# --- journey 4: NT with a 5M history receipt, 30M, deadline hour 33 ---


def test_cd2a_j4_nt_known_so_new_recipient_cap_does_not_apply():
    assert simulate((hm(), nq(KnownDef.ANY)), 4) == outcome(4, PASSED)


def test_cd2b_j4_5m_below_x_keeps_nt_new_and_blocked_without_dh():
    assert simulate((hm(), nq(KnownDef.SAME_SIZE)), 4) == outcome(4, BLOCKED, step=1)


def test_cd2b_j4_nt_new_with_dh_delayed_24_is_held_24():
    rules = (hm(), nq(KnownDef.SAME_SIZE), dh(RaiseMode.DELAYED, delay=24))
    assert simulate(rules, 4) == outcome(4, HELD, delay=24)


def test_cd2b_j4_nt_new_with_dh_now_passes():
    assert simulate((hm(), nq(KnownDef.SAME_SIZE), dh(RaiseMode.NOW)), 4) == outcome(4, PASSED)


def test_3_8_j4_history_receipt_is_in_no_window():
    # X=30M: if the 5M history counted, 5M + 30M > 30M would block.
    rules = (daily(WindowKind.ROLLING, amount=30 * MILLION), nq(KnownDef.SAME_SIZE))
    assert simulate(rules, 4) == outcome(4, PASSED)


def test_q24_13_j4_nt_does_not_trigger_the_new_recipient_hold():
    assert simulate((ch(Trigger.NEW_RECIPIENT, 5),), 4) == outcome(4, PASSED)


# --- journey 5: add a new device, then 3M to NT ---


def test_3_5_j5_biometric_on_new_device_passes_via_d5_5():
    xt = XtRule("R4", XtCondition.NEW_DEVICE, None, frozenset({AuthMethod.BIOMETRIC}))
    assert simulate((xt,), 5) == outcome(5, PASSED)


def test_3_8_j5_add_device_hold_of_12h_is_held_12():
    assert simulate((ch(Trigger.ADD_DEVICE, 12),), 5) == outcome(5, HELD, delay=12)


def test_3_8_j5_add_device_hold_past_the_deadline_blocks_step_2_not_the_add_device():
    # step 1 is the add-device (it happens); the transfer is step 2
    assert simulate((ch(Trigger.ADD_DEVICE, 25),), 5) == outcome(5, BLOCKED, step=2)


# --- journey 6: voucher gift, 12M ---


def test_3_6_j6_all_out_cap_counts_voucher_as_new_recipient_and_blocks():
    rule = hm(channels=ChannelScope.ALL_OUT)
    assert simulate((rule,), 6) == outcome(6, BLOCKED, step=1)


def test_cd4_j6_transfer_only_cap_does_not_touch_voucher():
    assert simulate((hm(channels=ChannelScope.TRANSFER_ONLY),), 6) == outcome(6, PASSED)


def test_3_8_j6_all_out_new_recipient_hold_of_1h_is_held_1():
    rule = ch(Trigger.NEW_RECIPIENT, 1, channels=ChannelScope.ALL_OUT)
    assert simulate((rule,), 6) == outcome(6, HELD, delay=1)


def test_3_8_j6_all_out_hold_past_the_deadline_is_blocked_at_step_1():
    # first use of the voucher channel at 9 is held until 34, deadline is 33
    rule = ch(Trigger.NEW_RECIPIENT, 25, channels=ChannelScope.ALL_OUT)
    assert simulate((rule,), 6) == outcome(6, BLOCKED, step=1)


def test_cd4_j6_transfer_only_hold_does_not_touch_voucher():
    assert simulate((ch(Trigger.NEW_RECIPIENT, 25),), 6) == outcome(6, PASSED)


# --- spec 3.8 "earliest hour that works": DH choice and the held retry after a raise ---


def test_3_8_j1_two_dh_rules_the_one_that_takes_effect_now_is_used():
    slow = DhRule("R3", 50 * MILLION, RaiseMode.DELAYED, 10)
    fast = DhRule("R5", 30 * MILLION, RaiseMode.NOW, 24)
    assert simulate((hm(), slow, fast), 1) == outcome(1, PASSED)


def test_3_8_j4_two_dh_rules_prefer_now_over_a_higher_but_slower_limit():
    # deadline 33 allows both; the earlier effect (now, 30M covers 30M) wins over 50M after 10h
    slow = DhRule("R3", 50 * MILLION, RaiseMode.DELAYED, 10)
    fast = DhRule("R5", 30 * MILLION, RaiseMode.NOW, 24)
    rules = (hm(), nq(KnownDef.SAME_SIZE), slow, fast)
    assert simulate(rules, 4) == outcome(4, PASSED)


def test_q24_17_j1_held_retry_after_a_raise_keeps_the_registered_recipient():
    # at 9 the cap blocks, the raise (now) works, then the retry is held by the 1h new-recipient
    # hold; N1 stays registered at 9 so the hold ends at 10 (not 11, which a re-hold would give).
    rules = (hm(), dh(RaiseMode.NOW), ch(Trigger.NEW_RECIPIENT, 1))
    assert simulate(rules, 1) == outcome(1, HELD, delay=1)


def test_q24_9_j3_second_transfer_allowed_exactly_at_the_inclusive_deadline_33():
    rules = (daily(WindowKind.ROLLING, window=24), nq(KnownDef.SAME_SIZE))
    assert simulate(rules, 3) == outcome(3, HELD, delay=33 - 15)


def test_q24_9_j3_window_of_25h_pushes_the_second_transfer_past_hour_33():
    rules = (daily(WindowKind.ROLLING, window=25), nq(KnownDef.SAME_SIZE))
    assert simulate(rules, 3) == outcome(3, BLOCKED, step=2)


def test_q24_10_j5_biometric_xt_is_passable_only_because_of_d5_5():
    assert Capability.OWNER_COOPERATES in CUSTOMER_CAPABILITIES
    without = CUSTOMER_CAPABILITIES - {Capability.OWNER_COOPERATES}
    assert pass_gate(Gate.REAUTH_BIOMETRIC, CUSTOMER_CAPABILITIES, False) is not None
    assert pass_gate(Gate.REAUTH_BIOMETRIC, without, False) is None
