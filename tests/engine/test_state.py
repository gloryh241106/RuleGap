"""Trạng thái máy dò (HLD 4.2), người nhận quen (CD2, spec 3.8), dạng chuẩn hóa (D6)."""

import dataclasses
import pickle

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
    AppliesTo,
    ChannelScope,
    Comparison,
    HmRule,
    KnownDef,
    NqRule,
    Scope,
    WindowKind,
)

STEP = 1_000


def hm(code="R1", amount=10_000_000, applies_to=AppliesTo.NEW_RECIPIENTS):
    return HmRule(
        code,
        amount,
        Comparison.LE,
        Scope.ALL_NEW,
        24,
        WindowKind.ROLLING,
        ChannelScope.TRANSFER_ONLY,
        applies_to,
    )


def ctx(*rules):
    return Ctx(tuple(rules), DEFAULT_CAPABILITIES, STEP)


def test_start_state_holds_balance_and_nothing_else():
    state = start_state(22, 50_000_000)
    assert (state.hour, state.balance, state.outflows, state.recipients) == (22, 50_000_000, (), ())
    assert not state.device_added and not state.sim_swapped


def test_3_8_history_makes_known_under_cd2a_and_stays_out_of_windows():
    c = ctx(hm(), NqRule("R3", KnownDef.ANY))
    state = with_history(start_state(9, 50_000_000), "NT", (5_000_000,), c)
    nt = recipient_of(state, "NT")
    assert nt.known
    assert nt.receipts == () and state.outflows == ()


def test_3_8_cd2b_history_below_new_recipient_limit_is_not_known():
    c = ctx(hm(amount=10_000_000), NqRule("R3", KnownDef.SAME_SIZE))
    state = with_history(start_state(9, 50_000_000), "NT", (5_000_000,), c)
    assert not recipient_of(state, "NT").known


def test_3_8_cd2b_history_at_new_recipient_limit_is_known():
    c = ctx(hm(amount=5_000_000), NqRule("R3", KnownDef.SAME_SIZE))
    state = with_history(start_state(9, 50_000_000), "NT", (5_000_000,), c)
    assert recipient_of(state, "NT").known


def test_q24_5_no_nq_rule_reads_as_cd2a():
    assert ctx(hm()).known_threshold == ctx(hm(), NqRule("R3", KnownDef.ANY)).known_threshold


def test_q24_6_cd2b_uses_smallest_new_recipient_limit_value():
    c = ctx(
        hm("R1", 10_000_000),
        hm("R2", 7_000_000),
        hm("R4", 1_000_000, AppliesTo.ALL_RECIPIENTS),
        NqRule("R3", KnownDef.SAME_SIZE),
    )
    assert c.known_threshold == 7_000_000


def test_q24_6_cd2b_without_new_recipient_limit_reads_as_cd2a():
    c = ctx(hm(applies_to=AppliesTo.ALL_RECIPIENTS), NqRule("R3", KnownDef.SAME_SIZE))
    assert c.known_threshold == ctx().known_threshold


def test_q24_15_several_nq_rules_use_the_strictest_definition():
    lenient_first = ctx(hm(), NqRule("R3", KnownDef.ANY), NqRule("R4", KnownDef.SAME_SIZE))
    assert lenient_first.known_threshold == 10_000_000
    state = with_history(start_state(9, 50_000_000), "NT", (5_000_000,), lenient_first)
    assert not recipient_of(state, "NT").known


def test_cd3_pending_limit_takes_effect_at_its_hour():
    state = dataclasses.replace(start_state(22, 1), pending_limit=50_000_000, pending_hour=46)
    assert effective_limit(state, 45) is None
    assert effective_limit(state, 46) == 50_000_000


def test_cd3_advance_promotes_due_pending_limit():
    state = dataclasses.replace(start_state(22, 1), pending_limit=50_000_000, pending_hour=46)
    later = advance(state, 46)
    assert (later.hour, later.limit, later.pending_limit, later.pending_hour) == (
        46,
        50_000_000,
        None,
        None,
    )
    assert advance(state, 45).pending_limit == 50_000_000


def _two_recipients(first: str, second: str) -> State:
    """first got 9.999.000 at 22, second got 1.000 at 23."""
    big = RecipientState(False, (Receipt(22, 9_999_000, True),), 22)
    small = RecipientState(True, (Receipt(23, 1_000, True),), 23)
    return State(
        hour=23,
        balance=40_000_000,
        outflows=(
            Outflow(22, first, 9_999_000, True, False),
            Outflow(23, second, 1_000, True, False),
            Outflow(23, "voucher", 2_000, True, True),
        ),
        recipients=tuple(sorted(((first, big), (second, small)))),
    )


def test_hld_4_2_canonical_renames_by_private_state_in_recipients_and_log():
    key, names = canonical(_two_recipients("C", "A"))
    # known=False sorts before known=True, so the 9.999.000 recipient becomes A.
    assert names == (("A", "C"), ("B", "A"))
    assert recipient_of(key, "A").receipts == (Receipt(22, 9_999_000, True),)
    assert {o.target for o in key.outflows} == {"A", "B", "voucher"}


def test_hld_4_2_states_differing_only_in_names_share_canonical_key():
    key1, _ = canonical(_two_recipients("C", "A"))
    key2, _ = canonical(_two_recipients("A", "F"))
    assert key1 == key2
    assert hash(key1) == hash(key2)


def test_hld_4_2_canonical_never_renames_other_channels():
    key, names = canonical(_two_recipients("B", "A"))
    assert "voucher" not in dict(names).values()
    assert Outflow(23, "voucher", 2_000, True, True) in key.outflows


def test_hld_4_2_same_hour_log_order_does_not_change_canonical_key():
    state = _two_recipients("A", "B")
    swapped = dataclasses.replace(state, outflows=tuple(reversed(state.outflows)))
    assert canonical(state)[0] == canonical(swapped)[0]


def test_engine_state_and_ctx_are_frozen_and_picklable():
    c = ctx(hm(), NqRule("R3", KnownDef.SAME_SIZE))
    state = _two_recipients("A", "B")
    assert pickle.loads(pickle.dumps(c)) == c
    assert pickle.loads(pickle.dumps(state)) == state
