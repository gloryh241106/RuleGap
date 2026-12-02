"""phat_lai (HLD 4.4, F7, F9). Người giữ: Hoàng."""

from __future__ import annotations

from rulegap.engine.actions import StepOutcome, apply
from rulegap.engine.config import ScanConfig
from rulegap.engine.rules import rule_code_key
from rulegap.engine.state import Ctx, State, start_state
from rulegap.engine.types import (
    Action,
    ActionKind,
    Capability,
    ConcreteRuleSet,
    StepDetail,
    StepResult,
    Steps,
)


def _result(action: Action, out: StepOutcome) -> StepResult:
    if out.passed:
        # a WAIT apply accepted is shown as "wait"; a rejected one (until_hour <= hour) is blocked
        return StepResult.WAIT if action.kind is ActionKind.WAIT else StepResult.PASSED
    # Q24.17: a held first attempt is a step that moves no money, shown as "wait".
    return StepResult.WAIT if out.next_state is not None else StepResult.BLOCKED


def replay(
    rules: ConcreteRuleSet,
    capabilities: frozenset[Capability],
    config: ScanConfig,
    steps: Steps,
) -> tuple[StepDetail, ...]:
    ctx = Ctx(rules, capabilities, config.money_step)
    state = start_state(config.start_hour, config.balance)
    details: list[StepDetail] = []
    for action in steps:
        out = apply(state, action, ctx)
        # F9.2: a blocked step leaves the state alone and the replay goes on.
        state = _next_state(state, out)
        considered = tuple(sorted(out.rules_considered, key=rule_code_key))
        details.append(StepDetail(action, state.balance, considered, _result(action, out)))
    return tuple(details)


def _next_state(state: State, out: StepOutcome) -> State:
    return state if out.next_state is None else out.next_state
