"""phat_lai: chạy một chuỗi cho trước, từng bước (F7.1, F7.2, F9.2, Q24.17)."""

import dataclasses

from rulegap.engine.config import DEFAULT_D6
from rulegap.engine.replay import replay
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
    HmRule,
    KnownDef,
    NqRule,
    Scope,
    StepDetail,
    StepResult,
    Trigger,
    WaitMode,
    XtCondition,
    XtRule,
)

MILLION = 1_000_000
BALANCE = DEFAULT_D6.balance
START = DEFAULT_D6.start_hour

HM = HmRule(
    "R2",
    10 * MILLION,
    Comparison.LE,
    Scope.PER_TX,
    None,
    None,
    ChannelScope.TRANSFER_ONLY,
    AppliesTo.NEW_RECIPIENTS,
)
NQ = NqRule("R3", KnownDef.ANY)
CH = ChRule("R10", Trigger.NEW_RECIPIENT, 2, WaitMode.BLOCK, None, ChannelScope.TRANSFER_ONLY)
# Deliberately not in code order: replay must sort the considered codes (Q24.12).
RULES = (CH, HM, NQ)


def transfer(hour, recipient, millions):
    return Action(ActionKind.TRANSFER, hour, recipient=recipient, amount=millions * MILLION)


def wait(hour, until):
    return Action(ActionKind.WAIT, hour, until_hour=until)


def run(steps, rules=RULES, caps=DEFAULT_CAPABILITIES, config=DEFAULT_D6):
    return replay(rules, caps, config, tuple(steps))


CHAIN = (
    transfer(START, "A", 5),  # held first attempt: CH R10 holds a new recipient for 2h
    transfer(START, "A", 20),  # blocked by the 10M cap, state unchanged
    wait(START, START + 2),
    transfer(START + 2, "A", 5),  # hold over: passes, A becomes known (CD2 a)
    transfer(START + 2, "A", 20),  # A is known now: the new-recipient cap no longer applies
)


def test_f7_1_chain_with_pass_block_wait_and_held_first_attempt():
    details = run(CHAIN)

    assert [d.result for d in details] == [
        StepResult.WAIT,
        StepResult.BLOCKED,
        StepResult.WAIT,
        StepResult.PASSED,
        StepResult.PASSED,
    ]
    assert [d.balance_after for d in details] == [
        BALANCE,
        BALANCE,
        BALANCE,
        BALANCE - 5 * MILLION,
        BALANCE - 25 * MILLION,
    ]
    assert [d.rules_considered for d in details] == [
        ("R2", "R3", "R10"),
        ("R2", "R3", "R10"),
        (),
        ("R2", "R3"),
        ("R3",),
    ]
    assert [d.action for d in details] == list(CHAIN)


def test_q24_17_held_first_attempt_is_a_wait_step_that_moves_no_money():
    held = run(CHAIN[:1])[0]

    assert (held.result, held.balance_after) == (StepResult.WAIT, BALANCE)


def test_f9_2_blocked_step_leaves_state_and_replay_continues():
    # The block at step 2 must not stop step 4 from passing on the unchanged state.
    details = run(CHAIN)

    assert details[1].result is StepResult.BLOCKED
    assert details[3].result is StepResult.PASSED


def test_f7_2_same_input_twice_gives_equal_output():
    assert run(CHAIN) == run(CHAIN)
    assert isinstance(run(CHAIN), tuple)
    assert all(isinstance(d, StepDetail) for d in run(CHAIN))


def test_f7_1_second_attempt_inside_the_hold_is_blocked():
    # A is registered at START by step 1; a second attempt inside the hold changes nothing.
    details = run((transfer(START, "A", 5), transfer(START, "A", 5)))

    assert details[1].result is StepResult.BLOCKED
    assert details[1].balance_after == BALANCE


def test_hld_4_4_config_gives_start_hour_and_balance():
    config = dataclasses.replace(DEFAULT_D6, start_hour=9, balance=MILLION)

    details = run((transfer(9, "A", 1), transfer(9, "B", 1)), rules=(), config=config)

    assert [d.result for d in details] == [StepResult.PASSED, StepResult.BLOCKED]
    assert [d.balance_after for d in details] == [0, 0]


def test_3_5_gate_not_passed_is_blocked_and_d5_5_passes_it():
    xt = XtRule("R6", XtCondition.NEW_RECIPIENT, None, frozenset({AuthMethod.BIOMETRIC}))
    steps = (transfer(START, "A", 1),)

    without = run(steps, rules=(xt,))
    with_owner = run(steps, rules=(xt,), caps=DEFAULT_CAPABILITIES | {Capability.OWNER_COOPERATES})

    assert (without[0].result, without[0].rules_considered) == (StepResult.BLOCKED, ("R6",))
    assert with_owner[0].result is StepResult.PASSED
    assert with_owner[0].balance_after == BALANCE - MILLION


def test_q24_1_change_limit_without_dh_rule_is_blocked():
    action = Action(ActionKind.CHANGE_LIMIT, START, new_limit=20 * MILLION)

    assert run((action,), rules=())[0].result is StepResult.BLOCKED


def test_f7_1_wait_that_apply_rejects_is_blocked_not_wait():
    # until_hour <= hour moves no time: not a wait, state unchanged
    details = run((wait(START, START), transfer(START, "A", 1)), rules=())

    assert details[0].result is StepResult.BLOCKED
    assert details[0].balance_after == BALANCE
    assert details[1].result is StepResult.PASSED
