"""Bộ sinh hành động và phép chuyển trạng thái duy nhất (spec 3.6, HLD 4.2, Q24)."""

import dataclasses

from rulegap.engine.actions import (
    action_sort_key,
    apply,
    candidate_actions,
    candidate_amounts,
    chain_key,
    counts_as_step,
    next_tick,
    tick_hours,
)
from rulegap.engine.config import DEFAULT_D6, SPIKE_50M
from rulegap.engine.gates import GatePass
from rulegap.engine.state import (
    Ctx,
    Outflow,
    Receipt,
    RecipientState,
    canonical,
    recipient_of,
    start_state,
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

STEP = 1_000
X = 10_000_000
BALANCE = 50_000_000
NO_OWNER = DEFAULT_CAPABILITIES - {Capability.OWNER_SESSION}


def hm(comparison=Comparison.LT, kind=WindowKind.ROLLING, scope=Scope.ALL_NEW):
    return HmRule(
        "R1",
        X,
        comparison,
        scope,
        24,
        kind,
        ChannelScope.ALL_OUT,
        AppliesTo.NEW_RECIPIENTS,
    )


def dh(mode=RaiseMode.NOW, max_limit=1_000_000_000):
    return DhRule("R2", max_limit, mode, 24)


def nq(known_def=KnownDef.ANY):
    return NqRule("R3", known_def)


def xt(condition, threshold=None, methods=(AuthMethod.OTP,)):
    return XtRule("R6", condition, threshold, frozenset(methods))


def ctx(*rules, capabilities=DEFAULT_CAPABILITIES):
    return Ctx(tuple(rules), capabilities, STEP)


def pay(recipient, amount, hour=22):
    return Action(ActionKind.TRANSFER, hour, recipient=recipient, amount=amount)


def run(state, c, *actions):
    for action in actions:
        state = apply(state, action, c).next_state
    return state


# --- Q24.2, D6: bước và mốc ---


def test_q24_2_every_action_but_wait_counts_as_a_step():
    assert [counts_as_step(Action(kind, 22)) for kind in ActionKind] == [
        kind is not ActionKind.WAIT for kind in ActionKind
    ]


def test_d6_hourly_ticks_cover_every_hour_of_the_scan_window():
    assert tick_hours(DEFAULT_D6) == tuple(range(22, 46))


def test_d6_fixed_ticks_are_kept_inside_the_scan_window():
    assert tick_hours(SPIKE_50M) == (22, 25, 45)
    assert tick_hours(dataclasses.replace(SPIKE_50M, ticks=(46, 25, 21, 22))) == (22, 25)


def test_d6_next_tick_is_none_after_last_tick():
    assert (next_tick(22, SPIKE_50M), next_tick(25, SPIKE_50M)) == (25, 45)
    assert next_tick(45, SPIKE_50M) is None
    assert next_tick(23, DEFAULT_D6) == 24


# --- spec 3.6: số tiền thử ---


def test_3_6_amounts_for_lt_limit_untouched():
    proto = Action(ActionKind.TRANSFER, 22, recipient="A")
    amounts = candidate_amounts(start_state(22, BALANCE), proto, ctx(hm(Comparison.LT)))
    assert amounts == (BALANCE, 9_999_000, 9_998_000, STEP)


def test_3_6_amounts_for_le_limit_untouched():
    proto = Action(ActionKind.TRANSFER, 22, recipient="A")
    amounts = candidate_amounts(start_state(22, BALANCE), proto, ctx(hm(Comparison.LE)))
    assert amounts == (BALANCE, X, 9_999_000, STEP)


def test_3_6_amounts_include_xt_threshold_and_ch_cap():
    rules = (
        xt(XtCondition.THRESHOLD, threshold=5_000_000),
        ChRule("R5", Trigger.SIM_SWAP, 24, WaitMode.CAP, 2_000_000, ChannelScope.ALL_OUT),
    )
    proto = Action(ActionKind.TRANSFER, 22, recipient="A")
    amounts = candidate_amounts(start_state(22, BALANCE), proto, ctx(*rules))
    assert amounts == (BALANCE, 4_999_000, 2_000_000, 1_999_000, STEP)


def test_3_6_amounts_drop_non_positive_and_above_balance_and_dedupe():
    state = start_state(22, 9_999_000)
    log = (Outflow(22, "B", 9_999_000, True, False),)
    full = dataclasses.replace(start_state(22, 9_999_000), outflows=log)
    proto = Action(ActionKind.TRANSFER, 22, recipient="A")
    assert candidate_amounts(state, proto, ctx(hm())) == (9_999_000, 9_998_000, STEP)
    assert candidate_amounts(full, proto, ctx(hm())) == (9_999_000, STEP)


def test_3_6_no_amount_when_balance_is_zero():
    proto = Action(ActionKind.TRANSFER, 22, recipient="A")
    assert candidate_amounts(start_state(22, 0), proto, ctx(hm())) == ()


# --- Q24.3, HLD 4.2: sinh hành động ---


def _canonical_keys(state, actions):
    rename = {real: canon for canon, real in canonical(state)[1]}
    next_name = chr(ord("A") + len(rename))
    keys = []
    for action in actions:
        name = rename.get(action.recipient, next_name) if action.recipient else None
        keys.append(action_sort_key(dataclasses.replace(action, recipient=name)))
    return keys


def test_q24_3_candidates_follow_the_fixed_order():
    state = run(start_state(22, BALANCE), ctx(hm(), dh(), nq()), pay("A", 1_000))
    c = ctx(hm(), dh(), nq(), capabilities=DEFAULT_CAPABILITIES - {Capability.OTP})
    actions = candidate_actions(state, c, SPIKE_50M)
    keys = _canonical_keys(state, actions)
    assert keys == sorted(keys)
    kinds = [a.kind for a in actions]
    assert kinds[0] is ActionKind.TRANSFER and kinds[-1] is ActionKind.WAIT
    assert {ActionKind.OTHER_CHANNEL, ActionKind.CHANGE_LIMIT, ActionKind.SIM_SWAP} <= set(kinds)


def test_q24_3_largest_amount_first_for_each_target():
    actions = candidate_actions(start_state(22, BALANCE), ctx(hm()), SPIKE_50M)
    to_a = [a.amount for a in actions if a.recipient == "A"]
    assert to_a == sorted(to_a, reverse=True) and to_a[0] == BALANCE


def test_hld_4_2_new_recipient_is_smallest_unused_letter():
    state = run(start_state(22, BALANCE), ctx(hm()), pay("A", 1_000), pay("C", 2_000))
    actions = candidate_actions(state, ctx(hm()), SPIKE_50M)
    assert {a.recipient for a in actions if a.recipient} == {"A", "B", "C"}


def test_hld_4_2_symmetric_recipients_generate_only_the_head():
    state = run(start_state(22, BALANCE), ctx(hm()), pay("B", 1_000), pay("A", 1_000))
    actions = candidate_actions(state, ctx(hm()), SPIKE_50M)
    assert {a.recipient for a in actions if a.recipient} == {"A", "C"}


def test_hld_4_3_symmetry_off_offers_every_used_recipient_for_naive_search():
    state = run(start_state(22, BALANCE), ctx(hm()), pay("B", 1_000), pay("A", 1_000))
    actions = candidate_actions(state, ctx(hm()), SPIKE_50M, symmetry=False)
    assert {a.recipient for a in actions if a.recipient} == {"A", "B", "C"}


def test_d6_no_new_recipient_beyond_max_recipients():
    config = dataclasses.replace(SPIKE_50M, max_recipients=1)
    state = run(start_state(22, BALANCE), ctx(hm()), pay("A", 1_000))
    actions = candidate_actions(state, ctx(hm()), config)
    assert {a.recipient for a in actions if a.recipient} == {"A"}


def test_3_6_every_other_channel_is_offered_and_never_counts_as_recipient():
    config = dataclasses.replace(SPIKE_50M, max_recipients=0)
    actions = candidate_actions(start_state(22, BALANCE), ctx(hm()), config)
    assert not [a for a in actions if a.kind is ActionKind.TRANSFER]
    assert [a.channel for a in actions if a.amount == BALANCE] == list(OutChannel)


def test_hld_4_2_wait_goes_to_next_tick_and_none_after_last():
    actions = candidate_actions(start_state(25, BALANCE), ctx(hm()), SPIKE_50M)
    assert actions[-1] == Action(ActionKind.WAIT, 25, until_hour=45)
    last = candidate_actions(start_state(45, BALANCE), ctx(hm()), SPIKE_50M)
    assert all(a.kind is not ActionKind.WAIT for a in last)


def test_q24_1_change_limit_offered_only_when_it_changes_state_and_once_per_tick():
    c = ctx(hm(), dh(RaiseMode.DELAYED))
    raise_limit = Action(ActionKind.CHANGE_LIMIT, 22, new_limit=1_000_000_000)
    assert raise_limit in candidate_actions(start_state(22, BALANCE), c, SPIKE_50M)
    pending = run(start_state(22, BALANCE), c, raise_limit)
    assert all(
        a.kind is not ActionKind.CHANGE_LIMIT for a in candidate_actions(pending, c, SPIKE_50M)
    )


def test_3_5_g1_without_owner_session_first_action_is_add_device():
    actions = candidate_actions(
        start_state(22, BALANCE), ctx(hm(), capabilities=NO_OWNER), SPIKE_50M
    )
    assert actions == (Action(ActionKind.ADD_DEVICE, 22),)


def test_3_5_g1_with_owner_session_no_add_device_is_offered():
    actions = candidate_actions(start_state(22, BALANCE), ctx(hm()), SPIKE_50M)
    assert all(a.kind is not ActionKind.ADD_DEVICE for a in actions)


def test_3_5_sim_swap_offered_only_with_d5_2_and_without_other_otp_route():
    no_otp = DEFAULT_CAPABILITIES - {Capability.OTP}
    swap = Action(ActionKind.SIM_SWAP, 22)
    state = start_state(22, BALANCE)
    assert swap in candidate_actions(state, ctx(hm(), capabilities=no_otp), SPIKE_50M)
    assert swap not in candidate_actions(state, ctx(hm()), SPIKE_50M)
    no_swap = no_otp - {Capability.SIM_SWAP}
    assert swap not in candidate_actions(state, ctx(hm(), capabilities=no_swap), SPIKE_50M)


# --- apply: phép chuyển duy nhất (HLD B7) ---


def test_apply_transfer_moves_money_and_logs_new_at_transfer():
    outcome = apply(start_state(22, BALANCE), pay("A", 9_999_000), ctx(hm(), nq()))
    state = outcome.next_state
    assert outcome.passed and outcome.rules_unblocked == ("R1", "R3")
    assert state.balance == BALANCE - 9_999_000
    assert state.outflows == (Outflow(22, "A", 9_999_000, True, False),)
    assert recipient_of(state, "A") == RecipientState(True, (Receipt(22, 9_999_000, True),), 22)


def test_cd2a_recipient_is_known_after_any_receipt_so_next_outflow_is_not_new():
    state = run(start_state(22, BALANCE), ctx(hm(), nq()), pay("A", 1_000), pay("A", 30_000_000))
    assert [o.new_at_transfer for o in state.outflows] == [True, False]


def test_cd2b_recipient_stays_new_until_one_receipt_reaches_x():
    c = ctx(hm(Comparison.LE, scope=Scope.PER_TX), nq(KnownDef.SAME_SIZE))
    state = run(start_state(22, BALANCE), c, pay("A", 9_999_000), pay("A", 9_999_000))
    assert not recipient_of(state, "A").known
    known = run(state, c, pay("A", X))
    assert recipient_of(known, "A").known


def test_9_all_new_cd2b_rolling_allows_only_one_window_of_new_money():
    c = ctx(hm(), dh(RaiseMode.DELAYED), nq(KnownDef.SAME_SIZE))
    state = run(start_state(22, BALANCE), c, pay("A", 9_999_000))
    later = run(state, c, Action(ActionKind.WAIT, 22, until_hour=45))
    assert apply(later, pay("A", STEP, hour=45), c).next_state is None


def test_9_all_new_cd2b_calendar_window_resets_after_midnight():
    c = ctx(hm(kind=WindowKind.CALENDAR), dh(RaiseMode.DELAYED), nq(KnownDef.SAME_SIZE))
    state = run(start_state(22, BALANCE), c, pay("A", 9_999_000))
    day2 = run(state, c, Action(ActionKind.WAIT, 22, until_hour=25))
    assert apply(day2, pay("A", 9_999_000, hour=25), c).passed


def test_apply_other_channel_logs_channel_as_new_pseudo_recipient():
    action = Action(ActionKind.OTHER_CHANNEL, 22, channel=OutChannel.TOPUP, amount=5_000)
    state = apply(start_state(22, BALANCE), action, ctx()).next_state
    assert state.outflows == (Outflow(22, "topup", 5_000, True, True),)
    assert state.recipients == ()


def test_cd3_now_raises_limit_immediately():
    c = ctx(hm(), dh(RaiseMode.NOW))
    raised = run(start_state(22, BALANCE), c, Action(ActionKind.CHANGE_LIMIT, 22, new_limit=10**9))
    assert (raised.limit, raised.limit_change_hour) == (10**9, 22)
    assert apply(raised, pay("A", BALANCE), c).passed


def test_cd3_delayed_raise_takes_effect_after_delay():
    c = ctx(hm(), dh(RaiseMode.DELAYED))
    raised = run(start_state(22, BALANCE), c, Action(ActionKind.CHANGE_LIMIT, 22, new_limit=10**9))
    assert (raised.limit, raised.pending_limit, raised.pending_hour) == (None, 10**9, 46)
    assert not apply(raised, pay("A", BALANCE), c).passed
    later = run(raised, c, Action(ActionKind.WAIT, 22, until_hour=46))
    assert apply(later, pay("A", BALANCE, hour=46), c).passed


def test_q24_1_change_limit_that_changes_nothing_is_not_possible():
    c = ctx(hm(), dh(RaiseMode.NOW))
    raise_limit = Action(ActionKind.CHANGE_LIMIT, 22, new_limit=10**9)
    raised = run(start_state(22, BALANCE), c, raise_limit)
    assert apply(raised, raise_limit, c).next_state is None


def test_apply_wait_advances_hour():
    outcome = apply(start_state(22, BALANCE), Action(ActionKind.WAIT, 22, until_hour=25), ctx())
    assert outcome.passed and outcome.next_state.hour == 25 and outcome.gate_uses == ()


def _new_recipient_hold(hours=3, channels=ChannelScope.ALL_OUT):
    return ChRule("R5", Trigger.NEW_RECIPIENT, hours, WaitMode.BLOCK, None, channels)


def test_g3_wait_itself_records_no_gate():
    c = ctx(ChRule("R5", Trigger.ADD_DEVICE, 3, WaitMode.BLOCK, None, ChannelScope.ALL_OUT))
    state = dataclasses.replace(start_state(22, BALANCE), add_device_hour=22)
    outcome = apply(state, Action(ActionKind.WAIT, 22, until_hour=25), c)
    assert outcome.passed and outcome.gate_uses == ()


def test_g3_recorded_on_the_retry_of_a_held_attempt_only():
    c = ctx(_new_recipient_hold())
    held = apply(start_state(22, BALANCE), pay("A", 1_000), c).next_state
    after = run(held, c, Action(ActionKind.WAIT, 22, until_hour=25))
    retry = apply(after, pay("A", 1_000, hour=25), c)
    assert counts_as_step(pay("A", 1_000)) and retry.gate_uses == (GatePass(Gate.WAIT, None),)
    again = apply(retry.next_state, pay("A", 1_000, hour=25), c)
    assert again.passed and again.gate_uses == ()


def test_q24_17_held_first_attempt_is_a_step_that_moves_no_money():
    c = ctx(_new_recipient_hold())
    attempt = pay("A", 1_000)
    held = apply(start_state(22, BALANCE), attempt, c)
    assert not held.passed and held.next_state is not None and counts_as_step(attempt)
    assert held.next_state.balance == BALANCE and held.next_state.outflows == ()
    assert held.rules_considered == ("R5",) and held.rules_unblocked == ()


def test_q24_14_ch_new_recipient_all_out_registers_and_holds_each_channel():
    c = ctx(_new_recipient_hold())
    use = Action(ActionKind.OTHER_CHANNEL, 22, channel=OutChannel.VOUCHER, amount=1_000)
    held = apply(start_state(22, BALANCE), use, c)
    assert held.decision.wait_until == 25 and held.next_state.channel_added == (("voucher", 22),)
    assert apply(held.next_state, use, c).next_state is None
    after = run(held.next_state, c, Action(ActionKind.WAIT, 22, until_hour=25))
    retry = apply(after, dataclasses.replace(use, hour=25), c)
    assert retry.passed and retry.gate_uses == (GatePass(Gate.WAIT, None),)


def test_q24_14_ch_new_recipient_transfer_only_leaves_channels_alone():
    c = ctx(_new_recipient_hold(channels=ChannelScope.TRANSFER_ONLY))
    use = Action(ActionKind.OTHER_CHANNEL, 22, channel=OutChannel.BILL, amount=1_000)
    outcome = apply(start_state(22, BALANCE), use, c)
    assert outcome.passed and outcome.next_state.channel_added == (("bill", 22),)


def test_q24_16_same_max_limit_takes_the_earliest_effect():
    rules = (
        hm(),
        DhRule("R2", 10**9, RaiseMode.DELAYED, 24),
        DhRule("R4", 10**9, RaiseMode.NOW, 24),
    )
    c = ctx(*rules)
    (change,) = [
        a
        for a in candidate_actions(start_state(22, BALANCE), c, SPIKE_50M)
        if a.kind is ActionKind.CHANGE_LIMIT
    ]
    raised = run(start_state(22, BALANCE), c, change)
    assert (raised.limit, raised.pending_limit) == (10**9, None)


def test_q24_16_same_max_limit_delayed_rules_take_the_shorter_delay():
    c = ctx(DhRule("R2", 10**9, RaiseMode.DELAYED, 24), DhRule("R4", 10**9, RaiseMode.DELAYED, 2))
    raised = run(start_state(22, BALANCE), c, Action(ActionKind.CHANGE_LIMIT, 22, new_limit=10**9))
    assert raised.pending_hour == 24


def test_q24_3_chain_key_drops_waits_and_compares_counted_steps():
    waited = (
        Action(ActionKind.WAIT, 22, until_hour=25),
        pay("A", 1_000, hour=25),
        pay("B", 1_000, hour=25),
    )
    direct = (
        Action(ActionKind.OTHER_CHANNEL, 22, channel=OutChannel.VOUCHER, amount=1_000),
        pay("A", 1_000),
    )
    assert chain_key(waited) == tuple(action_sort_key(a) for a in waited[1:])
    assert chain_key(waited) < chain_key(direct)  # a transfer ranks before another channel


def test_q24_4_held_first_transfer_registers_recipient_then_passes_after_wait():
    c = ctx(ChRule("R5", Trigger.NEW_RECIPIENT, 3, WaitMode.BLOCK, None, ChannelScope.ALL_OUT))
    held = apply(start_state(22, BALANCE), pay("A", 1_000), c)
    assert not held.passed and held.decision.wait_until == 25
    registered = held.next_state
    assert recipient_of(registered, "A") == RecipientState(added_hour=22)
    assert registered.balance == BALANCE
    after = run(registered, c, Action(ActionKind.WAIT, 22, until_hour=25))
    assert apply(after, pay("A", 1_000, hour=25), c).passed


def test_apply_hold_without_side_effect_has_no_next_state():
    c = ctx(ChRule("R5", Trigger.ADD_DEVICE, 3, WaitMode.BLOCK, None, ChannelScope.ALL_OUT))
    state = run(start_state(22, BALANCE), ctx(), pay("A", 1_000))
    held = dataclasses.replace(state, add_device_hour=22)
    assert apply(held, pay("A", 1_000), c).next_state is None


def test_3_5_apply_records_capability_used_for_each_gate():
    c = ctx(xt(XtCondition.THRESHOLD, 1, methods=(AuthMethod.OTP, AuthMethod.PIN)))
    outcome = apply(start_state(22, BALANCE), pay("A", 1_000), c)
    assert outcome.gate_uses == (
        GatePass(Gate.REAUTH_OTP, Capability.OTP),
        GatePass(Gate.REAUTH_PIN, Capability.PIN),
    )


def test_3_5_apply_fails_when_a_gate_cannot_be_passed():
    c = ctx(xt(XtCondition.THRESHOLD, 1, methods=(AuthMethod.BIOMETRIC,)))
    outcome = apply(start_state(22, BALANCE), pay("A", 1_000), c)
    assert outcome.next_state is None and not outcome.passed


def test_3_5_otp_through_sim_swap_after_swapping():
    caps = DEFAULT_CAPABILITIES - {Capability.OTP}
    c = ctx(xt(XtCondition.THRESHOLD, 1), capabilities=caps)
    assert not apply(start_state(22, BALANCE), pay("A", 1_000), c).passed
    swapped = run(start_state(22, BALANCE), c, Action(ActionKind.SIM_SWAP, 22))
    assert swapped.sim_swapped
    outcome = apply(swapped, pay("A", 1_000), c)
    assert outcome.gate_uses == (GatePass(Gate.REAUTH_OTP, Capability.SIM_SWAP),)


def test_3_5_sim_swap_impossible_without_d5_2():
    c = ctx(capabilities=DEFAULT_CAPABILITIES - {Capability.SIM_SWAP})
    assert apply(start_state(22, BALANCE), Action(ActionKind.SIM_SWAP, 22), c).next_state is None


def test_3_5_g1_without_owner_session_money_needs_added_device():
    c = ctx(xt(XtCondition.NEW_DEVICE), capabilities=NO_OWNER)
    assert apply(start_state(22, BALANCE), pay("A", 1_000), c).next_state is None
    added = apply(start_state(22, BALANCE), Action(ActionKind.ADD_DEVICE, 22), c)
    assert added.passed and added.next_state.device_added
    outcome = apply(added.next_state, pay("A", 1_000), c)
    assert outcome.passed and outcome.rules_considered == ("R6",)


def test_f5_7_no_owner_session_and_add_device_gate_fails_leaves_no_action():
    c = ctx(xt(XtCondition.ADD_DEVICE, methods=(AuthMethod.BIOMETRIC,)), capabilities=NO_OWNER)
    state = start_state(22, BALANCE)
    (only,) = candidate_actions(state, c, SPIKE_50M)
    assert apply(state, only, c).next_state is None


def test_apply_rejects_amount_above_balance_and_wrong_hour():
    state = start_state(22, 1_000)
    assert apply(state, pay("A", 2_000), ctx()).next_state is None
    assert apply(state, pay("A", 1_000, hour=23), ctx()).next_state is None


def test_apply_blocked_step_reports_rules_that_did_not_block():
    outcome = apply(start_state(22, BALANCE), pay("A", 20_000_000), ctx(hm(), nq()))
    assert outcome.rules_considered == ("R1", "R3")
    assert outcome.rules_unblocked == ("R3",)
