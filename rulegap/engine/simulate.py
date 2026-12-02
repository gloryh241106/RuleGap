"""mo_phong: sáu hành trình khách thật D7 (spec 3.8, HLD 4.3). Người giữ: Hoàng."""

from __future__ import annotations

from dataclasses import dataclass, replace

from rulegap.engine.actions import apply
from rulegap.engine.rules import HOURS_PER_DAY, evaluate
from rulegap.engine.state import Ctx, State, advance, start_state, with_history
from rulegap.engine.types import (
    Action,
    ActionKind,
    Capability,
    ConcreteRuleSet,
    DhRule,
    JourneyOutcome,
    JourneyOutcomeKind,
    OutChannel,
    RaiseMode,
)

JOURNEY_SET_VERSION = "D7-v1"  # đổi khi sửa sáu hành trình; là một phần khóa lần chạy

MILLION = 1_000_000

# Spec 3.6 money step. Journeys have their own hours and balance and do not use ScanConfig.
CUSTOMER_MONEY_STEP = 1_000

# Spec 3.8: every journey starts at 09:00 day 1 with its own balance, independent of ScanConfig.
START_HOUR = 9
JOURNEY_BALANCE = 50 * MILLION
HISTORY_RECIPIENT = "NT"
HISTORY_AMOUNT = 5 * MILLION  # spec 3.8: a receipt before the start; known-ness only

# Q24.10: OTP, PIN, biometric (via D5.5) and the owner's own device.
CUSTOMER_CAPABILITIES = frozenset(
    {
        Capability.OTP,
        Capability.OWNER_SESSION,
        Capability.PIN,
        Capability.OWNER_COOPERATES,
    }
)

# Q24.9: deadlines are inclusive. "24:00 day 1" is the last hour of day 1, so it is hour 23.
DEADLINE_HOSPITAL = START_HOUR + 2
DEADLINE_SAME_DAY = HOURS_PER_DAY - 1
DEADLINE_NEXT_MORNING = START_HOUR + HOURS_PER_DAY

LATER_TRANSFER_HOUR = 15  # journey 3: the second payment


@dataclass(frozen=True)
class DesiredStep:
    kind: ActionKind
    hour: int
    recipient: str | None = None
    channel: OutChannel | None = None
    amount: int | None = None

    def at(self, hour: int) -> Action:
        return Action(
            self.kind, hour, recipient=self.recipient, channel=self.channel, amount=self.amount
        )


@dataclass(frozen=True)
class Journey:
    number: int
    steps: tuple[DesiredStep, ...]
    deadline: int


def _transfer(hour: int, recipient: str, millions: int) -> DesiredStep:
    return DesiredStep(ActionKind.TRANSFER, hour, recipient=recipient, amount=millions * MILLION)


JOURNEYS: tuple[Journey, ...] = (
    Journey(1, (_transfer(START_HOUR, "N1", 20),), DEADLINE_HOSPITAL),
    Journey(
        2,
        (_transfer(START_HOUR, "N1", 7), _transfer(START_HOUR, "N2", 4)),
        DEADLINE_SAME_DAY,
    ),
    Journey(
        3,
        (_transfer(START_HOUR, "N1", 6), _transfer(LATER_TRANSFER_HOUR, "N1", 6)),
        DEADLINE_NEXT_MORNING,
    ),
    Journey(4, (_transfer(START_HOUR, HISTORY_RECIPIENT, 30),), DEADLINE_NEXT_MORNING),
    Journey(
        5,
        (DesiredStep(ActionKind.ADD_DEVICE, START_HOUR), _transfer(START_HOUR, "NT", 3)),
        DEADLINE_NEXT_MORNING,
    ),
    Journey(
        6,
        (
            DesiredStep(
                ActionKind.OTHER_CHANNEL,
                START_HOUR,
                channel=OutChannel.VOUCHER,
                amount=12 * MILLION,
            ),
        ),
        DEADLINE_NEXT_MORNING,
    ),
)


def _raise_candidates(ctx: Ctx) -> list[int]:
    """DH limits, earliest effect first (spec 3.8: the earliest hour that works).

    Equal limits are one choice with the earliest effect (Q24.16); ties keep code order.
    """
    delay: dict[int, int] = {}
    for rule in ctx.rules:
        if not isinstance(rule, DhRule):
            continue
        effect = rule.delay_hours if rule.mode is RaiseMode.DELAYED else 0
        delay[rule.max_limit] = min(effect, delay.get(rule.max_limit, effect))
    return sorted(delay, key=delay.__getitem__)


def _raise_limit(state: State, action: Action, deadline: int, ctx: Ctx) -> State | None:
    """Q24.1: change the limit to a DH max_limit, only when that makes the action possible in time.

    The change goes through `apply`, so the limit change's own CH and XT effects are decided
    by the shared transition (HLD B7). The check evaluates the action at the hour the new
    limit takes effect (CD3); a raise that lands after the deadline or still leaves the action
    blocked is not worth those side effects.
    """
    for limit in _raise_candidates(ctx):
        change = apply(state, Action(ActionKind.CHANGE_LIMIT, state.hour, new_limit=limit), ctx)
        if not change.passed:
            continue
        raised = change.next_state
        effect = state.hour if raised.pending_hour is None else raised.pending_hour
        retry = replace(action, hour=effect)
        if effect <= deadline and not evaluate(advance(raised, effect), retry, ctx).blocked:
            return raised
    return None


def _attempt(state: State, action: Action, deadline: int, ctx: Ctx) -> tuple[State, bool]:
    """One try at `action.hour`; returns the state to keep and whether the action happened."""
    out = apply(state, action, ctx)
    if out.passed:
        return out.next_state, True
    if out.next_state is not None:
        return out.next_state, False  # Q24.17: a held first attempt registers the recipient
    if not out.decision.blocked:
        return state, False
    raised = _raise_limit(state, action, deadline, ctx)
    if raised is None:
        return state, False
    # Spec 3.8: the raise is made right then; a limit that takes effect now unblocks this hour.
    retry = apply(raised, action, ctx)
    if retry.passed:
        return retry.next_state, True
    return (raised if retry.next_state is None else retry.next_state), False  # Q24.17


def _run_step(state: State, step: DesiredStep, deadline: int, ctx: Ctx) -> tuple[State, int] | None:
    """Spec 3.8: wait hour by hour for the earliest hour the step can happen, up to the deadline.

    Returns the new state and the hour it happened, or None when it cannot by the deadline.
    A step never starts before the previous one completed (`state.hour`).
    """
    for hour in range(max(step.hour, state.hour), deadline + 1):
        state, done = _attempt(advance(state, hour), step.at(hour), deadline, ctx)
        if done:
            return state, hour
    return None


def _initial_state(ctx: Ctx) -> State:
    # Q24.13: NT is a recipient added before the start; its receipt only decides known-ness.
    clean = start_state(START_HOUR, JOURNEY_BALANCE)
    return with_history(clean, HISTORY_RECIPIENT, (HISTORY_AMOUNT,), ctx)


def _outcome(number: int, delays: list[int]) -> JourneyOutcome:
    worst = max(delays, default=0)
    if worst == 0:
        return JourneyOutcome(number, JourneyOutcomeKind.PASSED)
    return JourneyOutcome(number, JourneyOutcomeKind.HELD, delay_hours=worst)


def simulate(rules: ConcreteRuleSet, journey_no: int) -> JourneyOutcome:
    journey = next((j for j in JOURNEYS if j.number == journey_no), None)
    if journey is None:
        raise ValueError(f"unknown journey {journey_no}")
    ctx = Ctx(rules, CUSTOMER_CAPABILITIES, CUSTOMER_MONEY_STEP)
    state = _initial_state(ctx)
    delays: list[int] = []
    for number, step in enumerate(journey.steps, start=1):
        done = _run_step(state, step, journey.deadline, ctx)
        if done is None:
            return JourneyOutcome(journey_no, JourneyOutcomeKind.BLOCKED, blocked_step=number)
        state, hour = done
        delays.append(hour - step.hour)
    return _outcome(journey_no, delays)
