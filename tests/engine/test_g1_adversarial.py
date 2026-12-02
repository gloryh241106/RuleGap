"""Tester adversarial tests for G1: state, rules, gates, actions.

Expected values are hand-computed from spec 3.2-3.8, Q24 and HLD 4.1-4.2, not from the code.
"""

import os
import pickle
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from rulegap.engine.actions import (
    action_sort_key,
    apply,
    candidate_actions,
    candidate_amounts,
    next_tick,
    tick_hours,
)
from rulegap.engine.config import DEFAULT_D6, SPIKE_50M
from rulegap.engine.gates import GatePass, pass_gates
from rulegap.engine.rules import evaluate, headrooms, hold_ends
from rulegap.engine.state import (
    Ctx,
    Outflow,
    Receipt,
    RecipientState,
    State,
    advance,
    canonical,
    effective_limit,
    recipient_of,
    start_state,
    with_history,
)
from rulegap.engine.types import (
    DEFAULT_CAPABILITIES,
    Action,
    ActionKind,
    AppliesTo,
    AuthMethod,
    Capability,
    ChannelScope,
    ChRule,
    Comparison,
    DhRule,
    Gate,
    HmRule,
    KnownDef,
    NqRule,
    OutChannel,
    RaiseMode,
    Scope,
    Trigger,
    WaitMode,
    WindowKind,
    XtCondition,
    XtRule,
)

ROOT = Path(__file__).resolve().parents[2]
X = 10_000_000
STEP = 1_000
BALANCE = 50_000_000
CHANNELS = {c.value for c in OutChannel}
NO_SESSION = DEFAULT_CAPABILITIES - {Capability.OWNER_SESSION}


def hm(
    scope=Scope.ALL_NEW,
    comparison=Comparison.LE,
    kind=WindowKind.ROLLING,
    channels=ChannelScope.ALL_OUT,
    applies_to=AppliesTo.NEW_RECIPIENTS,
    window=24,
    code="R1",
    amount=X,
):
    if scope is Scope.PER_TX:
        window, kind = None, None
    return HmRule(code, amount, comparison, scope, window, kind, channels, applies_to)


def xt(condition, threshold=None, methods=(AuthMethod.OTP,), code="R6"):
    return XtRule(code, condition, threshold, frozenset(methods))


def ctx(*rules, caps=DEFAULT_CAPABILITIES, step=STEP):
    return Ctx(tuple(rules), caps, step)


def pay(recipient, amount, hour=22):
    return Action(ActionKind.TRANSFER, hour, recipient=recipient, amount=amount)


def spend(amount, hour=22, channel=OutChannel.VOUCHER):
    return Action(ActionKind.OTHER_CHANNEL, hour, channel=channel, amount=amount)


def build(*flows, hour=22, known=()):
    """State from (hour, target, amount, new_at_transfer) tuples; `known` names are known."""
    log = tuple(Outflow(h, t, a, new, t in CHANNELS) for h, t, a, new in flows)
    names = sorted({o.target for o in log if not o.via_channel} | set(known))
    recipients = tuple(
        (
            n,
            RecipientState(
                n in known,
                tuple(Receipt(o.hour, o.amount, o.new_at_transfer) for o in log if o.target == n),
                min((o.hour for o in log if o.target == n), default=None),
            ),
        )
        for n in names
    )
    return State(hour=hour, balance=BALANCE, outflows=log, recipients=recipients)


def refused(state, action, c):
    return evaluate(state, action, c).blocked


# --- HM: "<" versus "<=" exactly at X (spec 3.3, 3.6, HLD 4.1) ---


@pytest.mark.parametrize("scope", [Scope.PER_TX, Scope.PER_RECIPIENT, Scope.ALL_NEW])
def test_3_3_adv_le_boundary_is_inclusive_at_x_for_every_scope(scope):
    c = ctx(hm(scope=scope, comparison=Comparison.LE))
    s = build()
    assert not refused(s, pay("A", X), c)
    assert refused(s, pay("A", X + 1), c)


@pytest.mark.parametrize("scope", [Scope.PER_TX, Scope.PER_RECIPIENT, Scope.ALL_NEW])
def test_3_3_adv_lt_boundary_is_exclusive_at_x_for_every_scope(scope):
    c = ctx(hm(scope=scope, comparison=Comparison.LT))
    s = build()
    assert refused(s, pay("A", X), c)
    assert not refused(s, pay("A", X - 1), c)


def test_3_3_adv_boundary_with_prior_total_4m_for_both_comparisons():
    s = build((22, "A", 4_000_000, True))
    le, lt = ctx(hm(comparison=Comparison.LE)), ctx(hm(comparison=Comparison.LT))
    assert not refused(s, pay("B", 6_000_000), le)
    assert refused(s, pay("B", 6_000_001), le)
    assert refused(s, pay("B", 6_000_000), lt)
    assert not refused(s, pay("B", 5_999_999), lt)


def test_3_6_adv_headroom_values_for_both_comparisons_after_4m():
    s = build((22, "A", 4_000_000, True))
    assert headrooms(s, pay("B", 1), ctx(hm(comparison=Comparison.LE))) == (6_000_000,)
    assert headrooms(s, pay("B", 1), ctx(hm(comparison=Comparison.LT))) == (5_999_000,)


def test_3_6_adv_headroom_uses_the_ctx_money_step_not_a_constant():
    s = build()
    assert headrooms(s, pay("A", 1), ctx(hm(comparison=Comparison.LT), step=500)) == (X - 500,)


def test_3_6_adv_spec_example_amounts_for_untouched_limits():
    le = candidate_amounts(build(), pay("A", 1), ctx(hm(comparison=Comparison.LE)))
    lt = candidate_amounts(build(), pay("A", 1), ctx(hm(comparison=Comparison.LT)))
    assert le == (BALANCE, 10_000_000, 9_999_000, 1_000)
    assert lt == (BALANCE, 9_999_000, 9_998_000, 1_000)


def test_3_6_adv_amount_list_full_recipe_hand_computed():
    ch = ChRule("R5", Trigger.ADD_DEVICE, 24, WaitMode.CAP, 500_000, ChannelScope.ALL_OUT)
    c = ctx(hm(), xt(XtCondition.THRESHOLD, 7_000_000), ch)
    got = candidate_amounts(build(), pay("A", 1), c)
    assert got == (BALANCE, 10_000_000, 9_999_000, 6_999_000, 500_000, 499_000, 1_000)
    assert 7_000_000 not in got  # spec 3.6 lists threshold minus one step only


def test_3_6_adv_headroom_follows_a_raised_limit():
    s = replace(build(), limit=30_000_000)
    got = candidate_amounts(s, pay("A", 1), ctx(hm(comparison=Comparison.LT)))
    assert 29_999_000 in got and 29_998_000 in got and 10_000_000 not in got


@pytest.mark.parametrize("comparison", [Comparison.LE, Comparison.LT])
@pytest.mark.parametrize("prior", [0, X - 2_000, X - 1_000, X - 1, X])
def test_3_6_adv_no_candidate_amount_is_zero_or_negative(comparison, prior):
    flows = ((22, "A", prior, True),) if prior else ()
    s = build(*flows)
    c = ctx(hm(comparison=comparison))
    for action in candidate_actions(s, c, DEFAULT_D6):
        if action.amount is not None:
            assert action.amount > 0, action
    assert all(a > 0 for a in candidate_amounts(s, pay("B", 1), c))


def test_3_6_adv_exhausted_le_headroom_is_dropped_not_zero():
    s = build((22, "A", X, True))
    got = candidate_amounts(s, pay("B", 1), ctx(hm(comparison=Comparison.LE)))
    assert got == (BALANCE - 0, 1_000)  # room 0 and -1000 dropped; balance and step stay


# --- CD5: rolling window edges u - W < t <= u (HLD 4.1) ---


@pytest.mark.parametrize(
    ("window", "outflow_hour", "action_hour", "counted"),
    [
        (24, 22, 45, True),  # u - W = 21 < 22
        (24, 22, 46, False),  # u - W = 22, 22 < 22 is false
        (24, 22, 22, True),  # t == u
        (6, 22, 27, True),
        (6, 22, 28, False),
        (1, 22, 22, True),
        (1, 22, 23, False),
    ],
)
def test_cd5_adv_rolling_window_edges(window, outflow_hour, action_hour, counted):
    c = ctx(hm(window=window))
    s = build((outflow_hour, "A", 6_000_000, True), hour=action_hour)
    over = pay("B", 4_000_001, hour=action_hour)
    assert refused(s, over, c) is counted
    assert not refused(s, pay("B", 4_000_000, hour=action_hour), c)


# --- CD5: calendar boundary at hours 23 / 24 (spec 3.2, HLD 4.1, Q24.8) ---


@pytest.mark.parametrize(
    ("outflow_hour", "action_hour", "counted"),
    [(23, 23, True), (23, 24, False), (24, 47, True), (24, 48, False), (0, 23, True)],
)
def test_cd5_adv_calendar_window_boundaries(outflow_hour, action_hour, counted):
    c = ctx(hm(kind=WindowKind.CALENDAR, window=1))  # window length is ignored (Q24.8)
    s = build((outflow_hour, "A", 6_000_000, True), hour=action_hour)
    assert refused(s, pay("B", 4_000_001, hour=action_hour), c) is counted


def test_cd5_adv_same_outflow_rolling_still_counts_where_calendar_does_not():
    s = build((23, "A", 6_000_000, True), hour=24)
    over = pay("B", 4_000_001, hour=24)
    assert refused(s, over, ctx(hm(kind=WindowKind.ROLLING)))
    assert not refused(s, over, ctx(hm(kind=WindowKind.CALENDAR)))


def test_cd5_adv_calendar_reset_through_apply_chain_at_hour_24():
    c = ctx(hm(kind=WindowKind.CALENDAR, scope=Scope.ALL_NEW))
    s = apply(start_state(23, BALANCE), pay("A", X, hour=23), c).next_state
    assert not apply(s, pay("B", 1, hour=23), c).passed
    s24 = advance(s, 24)
    assert apply(s24, pay("B", X, hour=24), c).passed


# --- CD1: per_recipient vs all_new, mixed new and known recipients (Q24.7) ---


def _mixed():
    return build(
        (22, "A", 3_000_000, True),
        (22, "B", 4_000_000, True),
        (22, "C", 5_000_000, False),
        known=("C",),
    )


@pytest.mark.parametrize(
    ("scope", "applies_to", "target", "max_ok"),
    [
        (Scope.PER_RECIPIENT, AppliesTo.NEW_RECIPIENTS, "A", 7_000_000),
        (Scope.PER_RECIPIENT, AppliesTo.NEW_RECIPIENTS, "B", 6_000_000),
        (Scope.PER_RECIPIENT, AppliesTo.NEW_RECIPIENTS, "D", 10_000_000),
        (Scope.ALL_NEW, AppliesTo.NEW_RECIPIENTS, "A", 3_000_000),
        (Scope.ALL_NEW, AppliesTo.NEW_RECIPIENTS, "D", 3_000_000),
        (Scope.PER_RECIPIENT, AppliesTo.ALL_RECIPIENTS, "C", 5_000_000),
        (Scope.PER_RECIPIENT, AppliesTo.ALL_RECIPIENTS, "A", 7_000_000),
        (Scope.ALL_NEW, AppliesTo.ALL_RECIPIENTS, "D", 0),  # 3+4+5 = 12M already over X
    ],
)
def test_cd1_adv_mixed_new_and_known_sums(scope, applies_to, target, max_ok):
    c = ctx(hm(scope=scope, applies_to=applies_to))
    s = _mixed()
    if max_ok:
        assert not refused(s, pay(target, max_ok), c)
    assert refused(s, pay(target, max_ok + 1), c)


def test_q24_7_adv_known_recipient_is_untouched_by_new_recipient_rules():
    s = _mixed()
    for scope in (Scope.PER_TX, Scope.PER_RECIPIENT, Scope.ALL_NEW):
        assert not refused(s, pay("C", 20_000_000), ctx(hm(scope=scope)))


def test_cd1_adv_per_tx_ignores_history_of_outflows_entirely():
    assert not refused(_mixed(), pay("D", X), ctx(hm(scope=Scope.PER_TX)))
    assert refused(_mixed(), pay("D", X + 1), ctx(hm(scope=Scope.PER_TX)))


# --- CD4: all_out counted in the all_new sum, not in max_recipients (spec 3.6) ---


def test_cd4_adv_all_out_channel_money_counts_in_all_new_sum():
    s = build((22, "voucher", 4_000_000, True))
    c = ctx(hm(channels=ChannelScope.ALL_OUT))
    assert not refused(s, pay("A", 6_000_000), c)
    assert refused(s, pay("A", 6_000_001), c)


def test_cd4_adv_transfer_only_ignores_channel_money_and_channel_actions():
    s = build((22, "voucher", 4_000_000, True))
    c = ctx(hm(channels=ChannelScope.TRANSFER_ONLY))
    assert not refused(s, pay("A", X), c)
    assert not refused(s, spend(50_000_000, channel=OutChannel.BILL), c)


def test_cd4_adv_all_out_channel_action_is_limited_by_all_new_sum():
    s = build((22, "A", 4_000_000, True))
    c = ctx(hm(channels=ChannelScope.ALL_OUT))
    assert not refused(s, spend(6_000_000), c)
    assert refused(s, spend(6_000_001), c)


def test_cd4_adv_each_channel_is_its_own_recipient_under_per_recipient():
    s = build((22, "voucher", 4_000_000, True))
    c = ctx(hm(scope=Scope.PER_RECIPIENT))
    assert refused(s, spend(6_000_001, channel=OutChannel.VOUCHER), c)
    assert not refused(s, spend(X, channel=OutChannel.BILL), c)
    assert not refused(s, pay("A", X), c)


def test_cd4_adv_channel_outflows_do_not_use_up_recipient_slots():
    flows = [(22, ch, 1_000, True) for ch in ("voucher", "topup", "bill")]
    one = replace(DEFAULT_D6, max_recipients=1)
    c = ctx(hm(channels=ChannelScope.ALL_OUT))
    fresh = candidate_actions(build(*flows), c, one)
    assert {a.recipient for a in fresh if a.kind is ActionKind.TRANSFER} == {"A"}
    used = candidate_actions(build(*flows, (22, "A", 1_000, True)), c, one)
    assert {a.recipient for a in used if a.kind is ActionKind.TRANSFER} == {"A"}


def test_3_6_adv_channels_are_never_known_even_after_a_huge_payment():
    c = ctx(hm(channels=ChannelScope.ALL_OUT), NqRule("R3", KnownDef.ANY))
    s = apply(start_state(22, BALANCE), spend(X), c).next_state
    assert s.recipients == ()
    assert refused(s, spend(1), c)  # the channel stays "new", so the all_new total is X + 1


# --- CD2: both readings, receipt exactly X, history 5,000,000 (spec 3.4, 3.8, Q24.5/6) ---


@pytest.mark.parametrize("comparison", [Comparison.LE, Comparison.LT])
def test_cd2b_adv_history_exactly_x_is_known_and_x_minus_1_is_not(comparison):
    c = ctx(hm(comparison=comparison), NqRule("R3", KnownDef.SAME_SIZE))
    known = with_history(start_state(9, BALANCE), "NT", (X,), c)
    below = with_history(start_state(9, BALANCE), "NT", (X - 1,), c)
    assert recipient_of(known, "NT").known
    assert not recipient_of(below, "NT").known


def test_cd2b_adv_a_live_receipt_exactly_x_makes_known_and_x_minus_1_does_not():
    c = ctx(hm(scope=Scope.PER_TX), NqRule("R3", KnownDef.SAME_SIZE))
    exact = apply(start_state(22, BALANCE), pay("A", X), c).next_state
    below = apply(start_state(22, BALANCE), pay("A", X - 1), c).next_state
    assert recipient_of(exact, "A").known
    assert not recipient_of(below, "A").known


def test_cd2b_adv_two_receipts_below_x_never_add_up_to_known():
    c = ctx(hm(scope=Scope.PER_TX), NqRule("R3", KnownDef.SAME_SIZE))
    s = apply(start_state(22, BALANCE), pay("A", 6_000_000), c).next_state
    s = apply(advance(s, 23), pay("A", 6_000_000, hour=23), c).next_state
    assert not recipient_of(s, "A").known  # 12M in total, but no single receipt >= X


def test_cd2b_adv_threshold_is_the_rule_value_not_a_raised_limit():
    c = ctx(
        hm(scope=Scope.PER_TX),
        NqRule("R3", KnownDef.SAME_SIZE),
        DhRule("R2", 90_000_000, RaiseMode.NOW, 1),
    )
    s = apply(
        start_state(22, BALANCE), Action(ActionKind.CHANGE_LIMIT, 22, new_limit=90_000_000), c
    )
    assert s.passed
    s = apply(s.next_state, pay("A", X), c).next_state
    assert recipient_of(s, "A").known


def test_3_8_adv_nt_five_million_history_under_both_readings():
    a = ctx(hm(), NqRule("R3", KnownDef.ANY))
    b = ctx(hm(amount=X), NqRule("R3", KnownDef.SAME_SIZE))
    b_low = ctx(hm(amount=5_000_000), NqRule("R3", KnownDef.SAME_SIZE))
    b_just = ctx(hm(amount=5_000_001), NqRule("R3", KnownDef.SAME_SIZE))
    start = start_state(9, BALANCE)
    assert recipient_of(with_history(start, "NT", (5_000_000,), a), "NT").known
    assert not recipient_of(with_history(start, "NT", (5_000_000,), b), "NT").known
    assert recipient_of(with_history(start, "NT", (5_000_000,), b_low), "NT").known  # >= X
    assert not recipient_of(with_history(start, "NT", (5_000_000,), b_just), "NT").known


def test_3_8_adv_nt_history_is_in_no_window_and_no_outflow():
    c = ctx(
        hm(scope=Scope.ALL_NEW, applies_to=AppliesTo.ALL_RECIPIENTS), NqRule("R3", KnownDef.ANY)
    )
    s = with_history(start_state(9, BALANCE), "NT", (5_000_000,), c)
    assert s.outflows == () and s.balance == BALANCE
    assert not refused(s, pay("NT", X, hour=9), c)
    assert refused(s, pay("NT", X + 1, hour=9), c)
    per_rec = ctx(hm(scope=Scope.PER_RECIPIENT, applies_to=AppliesTo.ALL_RECIPIENTS))
    assert not refused(s, pay("NT", X, hour=9), per_rec)


def test_q24_5_adv_without_nq_rule_one_unit_is_enough_to_be_known():
    c = ctx(hm(scope=Scope.PER_TX))
    s = apply(start_state(22, BALANCE), pay("A", 1), c).next_state
    assert recipient_of(s, "A").known


def test_q24_6_adv_smallest_new_recipient_x_wins_and_all_recipient_hm_is_ignored():
    c = ctx(
        hm(code="R1", amount=X),
        hm(code="R2", amount=4_000_000),
        hm(code="R4", amount=1_000_000, applies_to=AppliesTo.ALL_RECIPIENTS),
        NqRule("R3", KnownDef.SAME_SIZE),
    )
    assert c.known_threshold == 4_000_000


# --- CD3: delayed limit effective exactly at hour + delay ---


def test_cd3_adv_delayed_limit_not_effective_at_delay_minus_1_effective_at_delay():
    c = ctx(hm(scope=Scope.PER_TX), DhRule("R2", 30_000_000, RaiseMode.DELAYED, 5))
    out = apply(
        start_state(22, BALANCE), Action(ActionKind.CHANGE_LIMIT, 22, new_limit=30_000_000), c
    )
    s = out.next_state
    assert out.passed and s.pending_hour == 27
    assert effective_limit(s, 26) is None
    assert effective_limit(s, 27) == 30_000_000
    assert refused(s, pay("A", X + 1, hour=26), c)
    assert not refused(s, pay("A", X + 1, hour=27), c)
    assert not refused(s, pay("A", 30_000_000, hour=27), c)
    assert refused(s, pay("A", 30_000_001, hour=27), c)
    assert not apply(advance(s, 26), pay("A", X + 1, hour=26), c).passed
    assert apply(advance(s, 27), pay("A", X + 1, hour=27), c).passed


def test_cd3_adv_now_limit_applies_in_the_same_hour_and_lt_uses_strict_new_limit():
    c = ctx(
        hm(scope=Scope.PER_TX, comparison=Comparison.LT), DhRule("R2", 30_000_000, RaiseMode.NOW, 1)
    )
    s = apply(
        start_state(22, BALANCE), Action(ActionKind.CHANGE_LIMIT, 22, new_limit=30_000_000), c
    )
    assert refused(s.next_state, pay("A", 30_000_000), c)
    assert not refused(s.next_state, pay("A", 29_999_999), c)


def test_q24_1_adv_pending_limit_is_not_offered_again_and_same_hour_not_twice():
    c = ctx(hm(scope=Scope.PER_TX), DhRule("R2", 30_000_000, RaiseMode.DELAYED, 5))
    s = apply(
        start_state(22, BALANCE), Action(ActionKind.CHANGE_LIMIT, 22, new_limit=30_000_000), c
    )
    for hour in (22, 23, 26):
        st = advance(s.next_state, hour)
        kinds = {a.kind for a in candidate_actions(st, c, DEFAULT_D6)}
        assert ActionKind.CHANGE_LIMIT not in kinds


# --- CH boundaries and F2.9 combination ---


def test_3_3_adv_ch_hold_ends_exactly_at_event_plus_hours():
    ch = ChRule("R5", Trigger.ADD_DEVICE, 24, WaitMode.BLOCK, None, ChannelScope.ALL_OUT)
    c = ctx(ch)
    s = replace(build(), add_device_hour=22)
    assert evaluate(s, pay("A", 1, hour=45), c).wait_until == 46
    assert evaluate(s, pay("A", 1, hour=46), c).wait_until is None
    assert list(hold_ends(replace(s, hour=45), c)) == [46]
    assert list(hold_ends(replace(s, hour=46), c)) == []


def test_3_3_adv_ch_cap_allows_exactly_cap_and_holds_cap_plus_one():
    ch = ChRule("R5", Trigger.ADD_DEVICE, 24, WaitMode.CAP, 500_000, ChannelScope.ALL_OUT)
    c = ctx(ch)
    s = replace(build(), add_device_hour=22)
    assert evaluate(s, pay("A", 500_000), c).allowed
    assert evaluate(s, pay("A", 500_001), c).wait_until == 46


def test_f2_9_adv_latest_wait_wins_block_beats_gate_and_gates_unite():
    slow = ChRule("R5", Trigger.ADD_DEVICE, 24, WaitMode.BLOCK, None, ChannelScope.ALL_OUT)
    quick = ChRule("R7", Trigger.SIM_SWAP, 10, WaitMode.BLOCK, None, ChannelScope.ALL_OUT)
    s = replace(build(), add_device_hour=22, sim_swap_hour=22)
    assert evaluate(s, pay("A", 1), ctx(quick, slow)).wait_until == 46
    gate_rules = (
        xt(XtCondition.NEW_RECIPIENT, code="R8"),
        xt(XtCondition.THRESHOLD, 1, (AuthMethod.PIN,), "R9"),
    )
    d = evaluate(build(), pay("A", X + 1), ctx(hm(), *gate_rules))
    assert d.blocked and d.gates == {Gate.REAUTH_OTP, Gate.REAUTH_PIN}
    assert d.applied == ("R1", "R8", "R9") and d.blocking == ("R1",)


# --- XT: threshold and multiple methods (spec 3.3, 3.5, HLD 4.1) ---


def test_3_3_adv_xt_threshold_applies_at_exactly_the_threshold_not_below():
    c = ctx(xt(XtCondition.THRESHOLD, 7_000_000))
    s = build()
    assert evaluate(s, pay("A", 7_000_000), c).gates == {Gate.REAUTH_OTP}
    assert evaluate(s, pay("A", 6_999_999), c).gates == frozenset()
    assert evaluate(s, pay("A", 7_000_001), c).gates == {Gate.REAUTH_OTP}


def test_3_5_adv_xt_with_otp_and_biometric_blocks_without_d5_5_and_passes_with_it():
    rule = xt(XtCondition.NEW_RECIPIENT, methods=(AuthMethod.OTP, AuthMethod.BIOMETRIC))
    out = apply(start_state(22, BALANCE), pay("A", 1_000), ctx(rule))
    assert not out.passed and out.next_state is None
    assert out.decision.gates == {Gate.REAUTH_OTP, Gate.REAUTH_BIOMETRIC}
    caps = DEFAULT_CAPABILITIES | {Capability.OWNER_COOPERATES}
    out = apply(start_state(22, BALANCE), pay("A", 1_000), ctx(rule, caps=caps))
    assert out.passed
    assert set(out.gate_uses) == {
        GatePass(Gate.REAUTH_OTP, Capability.OTP),
        GatePass(Gate.REAUTH_BIOMETRIC, Capability.OWNER_COOPERATES),
    }


def test_3_5_adv_xt_otp_and_pin_blocks_when_only_pin_is_missing():
    caps = frozenset({Capability.OTP, Capability.SIM_SWAP, Capability.OWNER_SESSION})
    rule = xt(XtCondition.NEW_RECIPIENT, methods=(AuthMethod.OTP, AuthMethod.PIN))
    assert not apply(start_state(22, BALANCE), pay("A", 1_000), ctx(rule, caps=caps)).passed
    separate = (
        xt(XtCondition.NEW_RECIPIENT, code="R6"),
        xt(XtCondition.THRESHOLD, 1, (AuthMethod.PIN,), "R7"),
    )
    assert not apply(start_state(22, BALANCE), pay("A", 1_000), ctx(*separate, caps=caps)).passed


def test_3_5_adv_otp_through_sim_swap_with_a_second_method_needs_the_swap_first():
    caps = frozenset({Capability.SIM_SWAP, Capability.OWNER_SESSION, Capability.PIN})
    gates = frozenset({Gate.REAUTH_OTP, Gate.REAUTH_PIN})
    assert pass_gates(gates, caps, False) is None
    done = pass_gates(gates, caps, True)
    assert done == (
        GatePass(Gate.REAUTH_OTP, Capability.SIM_SWAP),
        GatePass(Gate.REAUTH_PIN, Capability.PIN),
    )


def test_3_5_adv_g3_in_a_gate_set_can_never_be_passed_by_a_capability():
    every = frozenset(Capability)
    assert pass_gates(frozenset({Gate.WAIT}), every, True) is None
    assert pass_gates(frozenset({Gate.REAUTH_PIN, Gate.WAIT}), every, True) is None


# --- F5.7: no D5.3 and the device cannot be added ---


def test_f5_7_adv_no_d5_3_and_blocked_add_device_leaves_no_money_action():
    rule = xt(XtCondition.ADD_DEVICE, methods=(AuthMethod.BIOMETRIC,))  # needs D5.5: not on
    c = ctx(rule, caps=NO_SESSION)
    s = start_state(22, BALANCE)
    actions = candidate_actions(s, c, DEFAULT_D6)
    assert [a.kind for a in actions] == [ActionKind.ADD_DEVICE]
    assert not apply(s, actions[0], c).passed
    for amount in (1_000, BALANCE):
        assert not apply(s, pay("A", amount), c).passed
    assert not apply(s, spend(1_000), c).passed


def test_f5_7_adv_no_d5_3_money_is_refused_before_the_device_is_added():
    c = ctx(caps=NO_SESSION)
    s = start_state(22, BALANCE)
    assert not apply(s, pay("A", 1_000), c).passed
    added = apply(s, Action(ActionKind.ADD_DEVICE, 22), c)
    assert added.passed and apply(added.next_state, pay("A", 1_000), c).passed


def test_3_5_adv_d5_5_alone_passes_g1_without_forcing_add_device():
    caps = frozenset({Capability.OWNER_COOPERATES})
    kinds = {
        a.kind for a in candidate_actions(start_state(22, BALANCE), ctx(caps=caps), DEFAULT_D6)
    }
    assert ActionKind.ADD_DEVICE not in kinds and ActionKind.TRANSFER in kinds


# --- D6: start hour 22, calendar window at 24, SPIKE ticks ---


def test_d6_adv_default_config_matches_spec_table_and_scans_hours_22_to_45():
    assert (DEFAULT_D6.start_hour, DEFAULT_D6.length_hours) == (22, 24)
    assert (DEFAULT_D6.max_steps, DEFAULT_D6.max_recipients) == (6, 6)
    assert (DEFAULT_D6.balance, DEFAULT_D6.money_step) == (50_000_000, 1_000)
    assert tick_hours(DEFAULT_D6) == tuple(range(22, 46))
    assert 24 in tick_hours(DEFAULT_D6)  # the calendar boundary is a tick


def test_d6_adv_spike_ticks_and_next_tick_chain():
    assert SPIKE_50M.max_steps is None
    assert tick_hours(SPIKE_50M) == (22, 25, 45)
    assert (next_tick(22, SPIKE_50M), next_tick(25, SPIKE_50M), next_tick(45, SPIKE_50M)) == (
        25,
        45,
        None,
    )


# --- canonical(): recipient symmetry (HLD 4.2) ---


def _pair(first, second):
    """`first` got 3M at hour 22, `second` got 5M at hour 23; plus a voucher outflow."""
    r1 = RecipientState(False, (Receipt(22, 3_000_000, True),), 22)
    r2 = RecipientState(False, (Receipt(23, 5_000_000, True),), 23)
    flows = (
        Outflow(22, first, 3_000_000, True, False),
        Outflow(23, second, 5_000_000, True, False),
        Outflow(23, "voucher", 1_000_000, True, True),
    )
    names = sorted([(first, r1), (second, r2)])
    return State(hour=24, balance=41_000_000, outflows=flows, recipients=tuple(names))


def test_hld_4_2_adv_name_only_differences_give_equal_keys_and_mapping_back():
    s1, s2, s3 = _pair("A", "B"), _pair("B", "A"), _pair("F", "C")
    assert canonical(s1)[0] == canonical(s2)[0] == canonical(s3)[0]
    assert canonical(s1)[1] == (("A", "A"), ("B", "B"))
    assert canonical(s2)[1] == (("A", "B"), ("B", "A"))
    assert canonical(s3)[1] == (("A", "F"), ("B", "C"))
    for s in (s1, s2, s3):
        key, names = canonical(s)
        back = {canon: real for canon, real in names}
        restored = tuple(
            sorted(o if o.via_channel else replace(o, target=back[o.target]) for o in key.outflows)
        )
        assert restored == tuple(sorted(s.outflows))
        assert recipient_of(key, "A").receipts[0].amount == 3_000_000
        assert any(o.target == "voucher" for o in key.outflows)


def test_hld_4_2_adv_canonical_is_idempotent_and_keeps_different_states_apart():
    s = _pair("F", "C")
    key, _ = canonical(s)
    again, names = canonical(key)
    assert again == key and names == (("A", "A"), ("B", "B"))
    other = replace(s, recipients=tuple((n, replace(r, receipts=())) for n, r in s.recipients))
    assert canonical(other)[0] != key


def test_hld_4_2_adv_identical_private_states_tie_break_does_not_change_the_key():
    def twin(a, b):
        r = RecipientState(False, (Receipt(22, 3_000_000, True),), 22)
        flows = tuple(Outflow(22, n, 3_000_000, True, False) for n in (a, b))
        return State(22, 44_000_000, flows, tuple(sorted(((a, r), (b, r)))))

    assert canonical(twin("A", "B"))[0] == canonical(twin("C", "E"))[0]


def test_hld_4_2_adv_known_and_unknown_recipients_swap_names_to_the_same_key():
    def mix(known_name, new_name):
        k = RecipientState(True, (), None, (5_000_000,))
        n = RecipientState(False, (Receipt(22, 1_000, True),), 22)
        out = (Outflow(22, new_name, 1_000, True, False),)
        rec = tuple(sorted(((known_name, k), (new_name, n))))
        return State(22, BALANCE - 1_000, out, rec)

    assert canonical(mix("A", "B"))[0] == canonical(mix("B", "A"))[0]


# --- picklable, deterministic ---


def test_everything_adv_is_picklable():
    c = ctx(
        hm(),
        NqRule("R3", KnownDef.SAME_SIZE),
        DhRule("R4", 30_000_000, RaiseMode.DELAYED, 3),
        ChRule("R5", Trigger.NEW_RECIPIENT, 2, WaitMode.CAP, 500_000, ChannelScope.ALL_OUT),
        xt(XtCondition.THRESHOLD, 4_000_000, (AuthMethod.OTP, AuthMethod.PIN)),
    )
    s = apply(start_state(22, BALANCE), pay("A", 3_000_000), c)
    state = s.next_state
    objects = [
        c,
        state,
        s,
        s.decision,
        s.gate_uses,
        canonical(state),
        candidate_actions(state, c, DEFAULT_D6),
        evaluate(state, pay("B", 9_000_000, 22), c),
        DEFAULT_D6,
        SPIKE_50M,
        RecipientState(),
    ]
    for obj in objects:
        assert pickle.loads(pickle.dumps(obj)) == obj


_DETERMINISM_SCRIPT = """
from rulegap.engine.actions import apply, candidate_actions
from rulegap.engine.config import DEFAULT_D6
from rulegap.engine.state import Ctx, canonical, start_state
from rulegap.engine.types import *

rules = (
    HmRule("R1", 10_000_000, Comparison.LT, Scope.ALL_NEW, 24, WindowKind.ROLLING,
           ChannelScope.ALL_OUT, AppliesTo.NEW_RECIPIENTS),
    HmRule("R2", 3_000_000, Comparison.LE, Scope.PER_RECIPIENT, 12, WindowKind.CALENDAR,
           ChannelScope.TRANSFER_ONLY, AppliesTo.ALL_RECIPIENTS),
    NqRule("R3", KnownDef.SAME_SIZE),
    DhRule("R4", 30_000_000, RaiseMode.DELAYED, 3),
    DhRule("R5", 20_000_000, RaiseMode.NOW, 1),
    ChRule("R6", Trigger.NEW_RECIPIENT, 2, WaitMode.CAP, 500_000, ChannelScope.ALL_OUT),
    XtRule("R7", XtCondition.THRESHOLD, 4_000_000, frozenset({AuthMethod.OTP, AuthMethod.PIN})),
    XtRule("R8", XtCondition.NEW_DEVICE, None, frozenset({AuthMethod.PIN, AuthMethod.OTP})),
)
ctx = Ctx(rules, DEFAULT_CAPABILITIES, 1000)
frontier, seen, lines = [start_state(22, 50_000_000)], set(), []
for _ in range(3):
    nxt = []
    for s in frontier:
        key = canonical(s)[0]
        if key in seen:
            continue
        seen.add(key)
        acts = candidate_actions(s, ctx, DEFAULT_D6)
        lines += [repr(acts), repr(key), repr(canonical(s)[1])]
        outs = [(a, apply(s, a, ctx)) for a in acts]
        for a, o in outs:
            lines.append(repr((a, o.passed, o.gate_uses, o.rules_considered, o.rules_unblocked)))
        ok = [o.next_state for _, o in outs if o.next_state is not None]
        nxt += ok[:4] + ok[-2:]
    frontier = nxt
print("\\n".join(lines))
"""


def _run(seed):
    env = {**os.environ, "PYTHONHASHSEED": seed, "PYTHONPATH": str(ROOT)}
    done = subprocess.run(
        [sys.executable, "-c", _DETERMINISM_SCRIPT],
        env=env,
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    return done.stdout


def test_n2_adv_candidate_actions_and_outcomes_are_identical_under_two_hash_seeds():
    first, second = _run("0"), _run("1")
    assert first.count("\n") > 100
    assert first == second


def test_q24_3_adv_candidate_actions_are_sorted_by_the_fixed_key_except_the_final_wait():
    c = ctx(
        hm(), DhRule("R4", 30_000_000, RaiseMode.NOW, 1), DhRule("R5", 20_000_000, RaiseMode.NOW, 1)
    )
    s = build((22, "A", 3_000_000, True))
    acts = candidate_actions(s, c, DEFAULT_D6)
    assert acts[-1].kind is ActionKind.WAIT
    body = acts[:-1]
    assert list(body) == sorted(body, key=action_sort_key)
