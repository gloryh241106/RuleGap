"""Bộ đánh giá luật (HLD 4.2): HM/NQ/DH/CH/XT, cách hiểu CD1–CD5, ghép luật F2.9."""

import dataclasses

import pytest

from rulegap.engine.rules import (
    Decision,
    evaluate,
    headrooms,
    hold_ends,
    in_window,
    rule_code_key,
    window_total,
)
from rulegap.engine.state import (
    Ctx,
    Outflow,
    Receipt,
    RecipientState,
    State,
    start_state,
    with_history,
)
from rulegap.engine.types import (
    DEFAULT_CAPABILITIES,
    Action,
    ActionKind,
    AppliesTo,
    AuthMethod,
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

STEP = 1_000
X = 10_000_000


def hm(
    scope=Scope.ALL_NEW,
    comparison=Comparison.LE,
    kind=WindowKind.ROLLING,
    channels=ChannelScope.TRANSFER_ONLY,
    applies_to=AppliesTo.NEW_RECIPIENTS,
    window=24,
    code="R1",
):
    if scope is Scope.PER_TX:
        window, kind = None, None
    return HmRule(code, X, comparison, scope, window, kind, channels, applies_to)


def ch(trigger=Trigger.ADD_DEVICE, mode=WaitMode.BLOCK, cap=None, channels=ChannelScope.ALL_OUT):
    return ChRule("R5", trigger, 24, mode, cap, channels)


def xt(condition, threshold=None, methods=(AuthMethod.OTP,), code="R6"):
    return XtRule(code, condition, threshold, frozenset(methods))


def ctx(*rules):
    return Ctx(tuple(rules), DEFAULT_CAPABILITIES, STEP)


def pay(recipient, amount, hour=22):
    return Action(ActionKind.TRANSFER, hour, recipient=recipient, amount=amount)


def spend(amount, hour=22, channel=OutChannel.VOUCHER):
    return Action(ActionKind.OTHER_CHANNEL, hour, channel=channel, amount=amount)


def sent(*outflows, hour=22, known=()):
    """State at `hour` after transfers (hour, target, amount, new_at_transfer)."""
    log = tuple(
        Outflow(h, t, a, new, t in {c.value for c in OutChannel}) for h, t, a, new in outflows
    )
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
    return State(hour=hour, balance=50_000_000, outflows=log, recipients=recipients)


def blocked(state, action, c):
    return evaluate(state, action, c).blocked


# --- HM: so sánh và phần còn trống (spec 3.3, 3.6, HLD 4.1) ---


def test_3_3_hm_le_allows_total_equal_to_x():
    assert not blocked(start_state(22, X), pay("A", X), ctx(hm(comparison=Comparison.LE)))
    assert blocked(start_state(22, X + 1), pay("A", X + 1), ctx(hm(comparison=Comparison.LE)))


def test_3_3_hm_lt_blocks_total_equal_to_x():
    c = ctx(hm(comparison=Comparison.LT))
    assert blocked(start_state(22, X), pay("A", X), c)
    assert not blocked(start_state(22, X), pay("A", X - 1), c)


def test_hld_4_1_hm_total_includes_current_transaction():
    state = sent((22, "A", 6_000_000, True))
    assert blocked(state, pay("B", 5_000_000), ctx(hm()))
    assert not blocked(state, pay("B", 4_000_000), ctx(hm()))


def test_3_6_headroom_le_is_x_minus_total():
    state = sent((22, "A", 6_000_000, True))
    proto = Action(ActionKind.TRANSFER, 22, recipient="B")
    assert headrooms(state, proto, ctx(hm())) == (4_000_000,)


def test_3_6_headroom_lt_is_x_minus_total_minus_step():
    proto = Action(ActionKind.TRANSFER, 22, recipient="A")
    assert headrooms(start_state(22, X), proto, ctx(hm(comparison=Comparison.LT))) == (9_999_000,)


def test_3_6_headroom_lists_only_hm_rules_that_apply_to_target():
    rules = (hm(), hm(applies_to=AppliesTo.ALL_RECIPIENTS, scope=Scope.PER_TX, code="R2"))
    state = sent(known=("K",))
    proto = Action(ActionKind.TRANSFER, 22, recipient="K")
    assert headrooms(state, proto, ctx(*rules)) == (X,)


# --- CD1: phạm vi cộng dồn, Q24.7 ---


def test_cd1_per_tx_ignores_earlier_outflows():
    state = sent((22, "A", 9_000_000, True))
    assert not blocked(state, pay("A", 9_000_000), ctx(hm(scope=Scope.PER_TX)))


def test_cd1_per_recipient_sums_only_that_recipient():
    state = sent((22, "A", 9_000_000, True))
    c = ctx(hm(scope=Scope.PER_RECIPIENT))
    assert blocked(state, pay("A", 2_000_000), c)
    assert not blocked(state, pay("B", 9_000_000), c)


def test_cd1_all_new_sums_every_new_recipient():
    state = sent((22, "A", 6_000_000, True), (22, "B", 3_000_000, True))
    assert blocked(state, pay("C", 2_000_000), ctx(hm(scope=Scope.ALL_NEW)))


def test_q24_7_new_recipients_rule_skips_known_recipient():
    state = sent((22, "A", 9_000_000, True), known=("A",))
    assert not blocked(state, pay("A", 9_000_000), ctx(hm(scope=Scope.PER_RECIPIENT)))


def test_q24_7_new_recipients_rule_sums_only_outflows_new_at_transfer():
    state = sent((22, "A", 9_000_000, False), known=("A",))
    assert not blocked(state, pay("B", 9_000_000), ctx(hm(scope=Scope.ALL_NEW)))


def test_q24_7_all_new_with_all_recipients_sums_every_outflow():
    state = sent((22, "A", 9_000_000, False), known=("A",))
    c = ctx(hm(scope=Scope.ALL_NEW, applies_to=AppliesTo.ALL_RECIPIENTS))
    assert blocked(state, pay("B", 2_000_000), c)


def test_hld_4_1_new_at_transfer_status_is_frozen_after_recipient_becomes_known():
    # A was new when paid, became known later: the old outflow still counts as new.
    state = sent((22, "A", 9_000_000, True), known=("A",))
    assert blocked(state, pay("B", 2_000_000), ctx(hm(scope=Scope.ALL_NEW)))


# --- CD5: cửa sổ (HLD 4.1, Q24.8) ---


def test_cd5_rolling_window_excludes_entry_exactly_w_hours_old():
    state = sent((22, "A", 9_000_000, True), hour=46)
    c = ctx(hm(kind=WindowKind.ROLLING))
    assert not blocked(state, pay("B", 9_000_000, hour=46), c)
    assert blocked(dataclasses.replace(state, hour=45), pay("B", 9_000_000, hour=45), c)


def test_cd5_calendar_window_resets_at_hour_24():
    state = sent((22, "A", 9_000_000, True), hour=24)
    c = ctx(hm(kind=WindowKind.CALENDAR))
    assert blocked(dataclasses.replace(state, hour=23), pay("B", 9_000_000, hour=23), c)
    assert not blocked(state, pay("B", 9_000_000, hour=24), c)


def test_q24_8_calendar_window_ignores_window_hours():
    state = sent((1, "A", 9_000_000, True), hour=23)
    c = ctx(hm(kind=WindowKind.CALENDAR, window=1))
    assert blocked(state, pay("B", 9_000_000, hour=23), c)


# --- CD4: kênh ra khác (spec 3.6) ---


def test_cd4_transfer_only_does_not_limit_other_channels():
    c = ctx(hm(channels=ChannelScope.TRANSFER_ONLY))
    assert not blocked(start_state(22, 50_000_000), spend(50_000_000), c)


def test_cd4_transfer_only_does_not_sum_other_channel_outflows():
    state = sent((22, "voucher", 9_000_000, True))
    assert not blocked(state, pay("A", 9_000_000), ctx(hm(channels=ChannelScope.TRANSFER_ONLY)))


def test_cd4_all_out_counts_channel_as_its_own_new_recipient():
    state = sent((22, "A", 9_000_000, True))
    per_recipient = ctx(hm(scope=Scope.PER_RECIPIENT, channels=ChannelScope.ALL_OUT))
    all_new = ctx(hm(scope=Scope.ALL_NEW, channels=ChannelScope.ALL_OUT))
    assert not blocked(state, spend(9_000_000), per_recipient)
    assert blocked(state, spend(2_000_000), all_new)


def test_cd4_all_out_channel_is_never_known():
    c = ctx(hm(scope=Scope.PER_RECIPIENT, channels=ChannelScope.ALL_OUT))
    state = sent((22, "voucher", 9_000_000, True))
    assert blocked(state, spend(2_000_000), c)


# --- CD2: người nhận quen trong đánh giá ---


def test_cd2_known_recipient_by_history_is_not_limited_by_new_recipient_hm():
    c = ctx(hm(), NqRule("R3", KnownDef.ANY))
    state = with_history(start_state(9, 50_000_000), "NT", (5_000_000,), c)
    assert not blocked(state, pay("NT", 30_000_000, hour=9), c)


def test_cd2b_history_below_x_leaves_recipient_new_for_hm():
    c = ctx(hm(), NqRule("R3", KnownDef.SAME_SIZE))
    state = with_history(start_state(9, 50_000_000), "NT", (5_000_000,), c)
    assert blocked(state, pay("NT", 30_000_000, hour=9), c)


def test_3_3_nq_applies_to_transfers_and_never_blocks():
    decision = evaluate(start_state(22, 1_000), pay("A", 1_000), ctx(NqRule("R3", KnownDef.ANY)))
    assert decision == Decision(applied=("R3",))


# --- CD3 / DH, Q24.1 ---


def test_q24_1_raised_limit_replaces_x_of_every_hm():
    state = dataclasses.replace(start_state(22, 50_000_000), limit=50_000_000)
    c = ctx(hm(), hm(scope=Scope.PER_TX, code="R2"))
    assert not blocked(state, pay("A", 50_000_000), c)


def test_cd3_delayed_limit_is_not_used_before_its_hour():
    state = dataclasses.replace(
        start_state(22, 50_000_000), pending_limit=50_000_000, pending_hour=46
    )
    assert blocked(state, pay("A", 20_000_000), ctx(hm()))
    later = dataclasses.replace(state, hour=46)
    assert not blocked(later, pay("A", 20_000_000, hour=46), ctx(hm()))


def test_q24_1_change_limit_is_allowed_only_to_a_dh_max_limit():
    c = ctx(DhRule("R2", 1_000_000_000, RaiseMode.NOW, 24))
    ok = Action(ActionKind.CHANGE_LIMIT, 22, new_limit=1_000_000_000)
    other = Action(ActionKind.CHANGE_LIMIT, 22, new_limit=20_000_000)
    assert evaluate(start_state(22, 1), ok, c) == Decision(applied=("R2",))
    assert evaluate(start_state(22, 1), other, c).blocked


def test_q24_1_change_limit_without_dh_rule_is_blocked():
    action = Action(ActionKind.CHANGE_LIMIT, 22, new_limit=20_000_000)
    assert evaluate(start_state(22, 1), action, ctx(hm())).blocked


# --- CH: thời gian chờ (G3), Q24.4 ---


def test_3_3_ch_block_after_add_device_waits_until_event_plus_hours():
    state = dataclasses.replace(start_state(22, 50_000_000), add_device_hour=22)
    decision = evaluate(state, pay("A", 1_000), ctx(ch()))
    assert (decision.blocked, decision.wait_until, decision.blocking) == (False, 46, ("R5",))


def test_3_3_ch_does_not_apply_after_its_hours():
    state = dataclasses.replace(start_state(46, 50_000_000), add_device_hour=22)
    assert evaluate(state, pay("A", 1_000, hour=46), ctx(ch())) == Decision()


def test_3_3_ch_cap_allows_amount_up_to_cap():
    state = dataclasses.replace(start_state(22, 50_000_000), sim_swap_hour=22)
    c = ctx(ch(Trigger.SIM_SWAP, WaitMode.CAP, cap=2_000_000))
    assert evaluate(state, pay("A", 2_000_000), c) == Decision(applied=("R5",))
    assert evaluate(state, pay("A", 2_001_000), c).wait_until == 46


def test_cd4_ch_transfer_only_does_not_hold_other_channels():
    state = dataclasses.replace(start_state(22, 50_000_000), add_device_hour=22)
    c = ctx(ch(channels=ChannelScope.TRANSFER_ONLY))
    assert evaluate(state, spend(1_000), c) == Decision()
    assert evaluate(state, spend(1_000), ctx(ch(channels=ChannelScope.ALL_OUT))).wait_until == 46


def test_q24_4_ch_new_recipient_holds_the_first_transfer():
    decision = evaluate(
        start_state(22, 50_000_000), pay("A", 1_000), ctx(ch(Trigger.NEW_RECIPIENT))
    )
    assert decision.wait_until == 46


def test_q24_4_ch_new_recipient_counts_from_added_hour_even_if_known():
    state = sent((22, "A", 1_000, True), hour=30, known=("A",))
    c = ctx(ch(Trigger.NEW_RECIPIENT))
    assert evaluate(state, pay("A", 1_000, hour=30), c).wait_until == 46
    assert evaluate(dataclasses.replace(state, hour=46), pay("A", 1, hour=46), c) == Decision()


def test_3_3_ch_limit_change_trigger():
    state = dataclasses.replace(start_state(23, 50_000_000), limit_change_hour=22)
    assert evaluate(state, pay("A", 1_000, hour=23), ctx(ch(Trigger.LIMIT_CHANGE))).wait_until == 46


def test_g3_hold_ends_lists_active_holds_only():
    state = dataclasses.replace(sent((20, "A", 1, True), hour=30), add_device_hour=2)
    c = ctx(ch(Trigger.NEW_RECIPIENT), ch(Trigger.ADD_DEVICE))
    assert tuple(hold_ends(state, c)) == (44,)


# --- XT: xác thực lại (G2) ---


def test_3_3_xt_threshold_applies_from_threshold_inclusive():
    c = ctx(xt(XtCondition.THRESHOLD, threshold=5_000_000))
    state = start_state(22, 50_000_000)
    assert evaluate(state, pay("A", 5_000_000), c).gates == {Gate.REAUTH_OTP}
    assert evaluate(state, pay("A", 4_999_000), c) == Decision()


def test_3_3_xt_new_recipient_applies_to_new_but_not_known():
    c = ctx(xt(XtCondition.NEW_RECIPIENT, methods=(AuthMethod.PIN,)))
    state = sent(known=("K",))
    assert evaluate(state, pay("A", 1_000), c).gates == {Gate.REAUTH_PIN}
    assert evaluate(state, pay("K", 1_000), c) == Decision()


def test_q24_14_xt_new_recipient_applies_to_other_channels():
    c = ctx(xt(XtCondition.NEW_RECIPIENT))
    assert evaluate(start_state(22, 50_000_000), spend(1_000), c).gates == {Gate.REAUTH_OTP}


def test_q24_13_history_recipient_never_triggers_ch_new_recipient():
    c = ctx(ch(Trigger.NEW_RECIPIENT), NqRule("R3", KnownDef.SAME_SIZE), hm())
    state = with_history(start_state(9, 50_000_000), "NT", (5_000_000,), c)
    assert "R5" not in evaluate(state, pay("NT", 1_000, hour=9), c).applied


def test_3_3_xt_new_device_applies_only_on_added_device():
    c = ctx(xt(XtCondition.NEW_DEVICE))
    state = start_state(22, 50_000_000)
    assert evaluate(state, pay("A", 1_000), c) == Decision()
    added = dataclasses.replace(state, add_device_hour=22)
    assert evaluate(added, pay("A", 1_000), c).gates == {Gate.REAUTH_OTP}


def test_3_3_xt_add_device_and_limit_change_conditions_gate_those_actions():
    c = ctx(xt(XtCondition.ADD_DEVICE), xt(XtCondition.LIMIT_CHANGE, code="R7"))
    state = start_state(22, 1)
    add = evaluate(state, Action(ActionKind.ADD_DEVICE, 22), c)
    assert (add.gates, add.applied) == ({Gate.REAUTH_OTP}, ("R6",))
    assert evaluate(state, pay("A", 1), c) == Decision()


def test_3_5_xt_several_methods_need_each_gate():
    c = ctx(xt(XtCondition.THRESHOLD, 1, methods=(AuthMethod.OTP, AuthMethod.BIOMETRIC)))
    gates = evaluate(start_state(22, 1_000), pay("A", 1_000), c).gates
    assert gates == {Gate.REAUTH_OTP, Gate.REAUTH_BIOMETRIC}


# --- F2.9: ghép nhiều luật ---


def test_f2_9_one_blocking_rule_blocks_and_codes_are_reported():
    state = dataclasses.replace(start_state(22, 50_000_000), add_device_hour=22)
    c = ctx(hm(), ch(), xt(XtCondition.THRESHOLD, 1))
    decision = evaluate(state, pay("A", 20_000_000), c)
    assert decision.blocked and not decision.allowed
    assert decision.applied == ("R1", "R5", "R6")
    assert decision.blocking == ("R1", "R5")


def test_f2_9_gates_are_united_across_rules():
    c = ctx(
        xt(XtCondition.THRESHOLD, 1, code="R6"),
        xt(XtCondition.NEW_RECIPIENT, methods=(AuthMethod.PIN,), code="R7"),
    )
    decision = evaluate(start_state(22, 1_000), pay("A", 1_000), c)
    assert decision.allowed
    assert decision.gates == {Gate.REAUTH_OTP, Gate.REAUTH_PIN}


def test_f2_9_latest_wait_wins():
    state = dataclasses.replace(start_state(30, 50_000_000), add_device_hour=22, sim_swap_hour=29)
    c = ctx(ch(Trigger.ADD_DEVICE), dataclasses.replace(ch(Trigger.SIM_SWAP), code="R8"))
    decision = evaluate(state, pay("A", 1_000, hour=30), c)
    assert decision.wait_until == 53
    assert decision.blocking == ("R5", "R8")


def test_f2_9_wait_action_meets_no_rule():
    c = ctx(hm(), ch(), xt(XtCondition.THRESHOLD, 1))
    wait = Action(ActionKind.WAIT, 22, until_hour=25)
    assert evaluate(start_state(22, 1), wait, c) == Decision()


# --- helpers for the search bound (HLD 4.3) and Q24.12 ---


def test_hld_4_1_in_window_rolling_and_calendar_at_midnight():
    assert in_window(hm(), 22, 45) and not in_window(hm(), 21, 45)
    assert not in_window(hm(kind=WindowKind.CALENDAR), 23, 24)
    assert in_window(hm(kind=WindowKind.CALENDAR), 24, 47)


def test_hld_4_3_window_total_counts_new_outflows_in_window_for_a_fresh_target():
    state = sent((22, "A", 3_000_000, True), (23, "B", 2_000_000, False), hour=23)
    assert window_total(hm(), state, 45) == 3_000_000
    assert window_total(hm(), state, 46) == 0
    assert window_total(hm(applies_to=AppliesTo.ALL_RECIPIENTS), state, 23) == 5_000_000


def test_q24_12_rule_code_key_orders_numerically():
    assert sorted(["R10", "R2", "R1"], key=rule_code_key) == ["R1", "R2", "R10"]


def test_q24_12_rule_code_key_rejects_non_r_codes():
    """Q24.12: codes are "R<n>"; any other prefix is a caller bug."""
    for bad in ("X5", "A12", "", "5"):
        with pytest.raises(ValueError):
            rule_code_key(bad)
