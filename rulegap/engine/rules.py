"""Bộ đánh giá luật dùng chung cho kẻ tấn công và khách thật (HLD 4.2, B7).

Public API:
- `Decision(blocked, gates, wait_until, applied, blocking)`: verdict for one action;
  `allowed` is True when nothing blocks or holds (gates may still be needed).
- `evaluate(state, action, ctx) -> Decision`: every rule, combined per F2.9.
- `headrooms(state, action, ctx) -> tuple[int, ...]`: room left in each HM that applies to the
  action's target at `action.hour`, excluding the action's own amount (spec 3.6).
- `hold_ends(state, ctx) -> Iterator[int]`: end hour of every CH hold active at `state.hour`.
- `target_of(action) -> str`, `is_new_target(state, action) -> bool`.
- `in_window(rule, hour, now) -> bool`: an outflow at `hour` is in the HM window at `now`.
- `window_total(rule, state, now) -> int`: what an HM counts at `now` for a target with no
  outflow yet (search bound, HLD 4.3).
- `rule_code_key(code) -> int`: Q24.12 order, R2 before R10. Codes must be "R<n>"; any
  other code raises ValueError.
- `MONEY_OUT`: the action kinds that move money (transfer, other channel).

One evaluator per rule type, dispatched by rule class (CONVENTION 2.2 "O"); CD readings are
lookup tables or branches inside the HM/CH evaluators.
"""

from __future__ import annotations

import operator
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace

from rulegap.engine.gates import METHOD_GATE
from rulegap.engine.state import (
    Ctx,
    Outflow,
    State,
    channel_added_hour,
    effective_limit,
    recipient_of,
)
from rulegap.engine.types import (
    Action,
    ActionKind,
    AppliesTo,
    ChannelScope,
    ChRule,
    Comparison,
    ConcreteRule,
    DhRule,
    Gate,
    HmRule,
    NqRule,
    Scope,
    Trigger,
    WaitMode,
    WindowKind,
    XtCondition,
    XtRule,
)

HOURS_PER_DAY = 24  # spec 3.2: calendar day changes at 00:00

MONEY_OUT = frozenset({ActionKind.TRANSFER, ActionKind.OTHER_CHANNEL})
_ON_DEVICE = MONEY_OUT | {ActionKind.CHANGE_LIMIT}  # what XT "new device" re-authenticates

_FITS = {Comparison.LE: operator.le, Comparison.LT: operator.lt}
_SLACK_STEPS = {Comparison.LE: 0, Comparison.LT: 1}  # spec 3.6 headroom


@dataclass(frozen=True)
class Decision:
    blocked: bool = False
    gates: frozenset[Gate] = frozenset()
    wait_until: int | None = None  # G3: passable only by waiting until this hour
    applied: tuple[str, ...] = ()  # codes of rules that apply to the action
    blocking: tuple[str, ...] = ()  # codes that block or hold it

    @property
    def allowed(self) -> bool:
        return not self.blocked and self.wait_until is None


def combine(a: Decision, b: Decision) -> Decision:
    """F2.9: any block blocks; gates are united; the latest wait wins."""
    waits = [w for w in (a.wait_until, b.wait_until) if w is not None]
    return Decision(
        blocked=a.blocked or b.blocked,
        gates=a.gates | b.gates,
        wait_until=max(waits, default=None),
        applied=a.applied + b.applied,
        blocking=a.blocking + b.blocking,
    )


def rule_code_key(code: str) -> int:
    """Q24.12: R2 before R10. Codes are system-assigned "R<n>"; anything else raises
    ValueError, which is a caller bug, not a reading."""
    if code[:1] != "R":
        raise ValueError(f"rule code must be R<n>: {code!r}")
    return int(code[1:])


def _verdict(code: str, blocked: bool = False, wait_until: int | None = None) -> Decision:
    stops = blocked or wait_until is not None
    return Decision(blocked, frozenset(), wait_until, (code,), (code,) if stops else ())


def target_of(action: Action) -> str:
    if action.kind is ActionKind.OTHER_CHANNEL:
        return action.channel.value
    return action.recipient


def is_new_target(state: State, action: Action) -> bool:
    if action.kind is ActionKind.OTHER_CHANNEL:
        return True  # spec 3.6: a channel never becomes a known recipient
    recipient = recipient_of(state, action.recipient)
    return recipient is None or not recipient.known


# --- HM (CD1, CD4, CD5, Q24.1, Q24.7) ---


def _hm_applies(rule: HmRule, state: State, action: Action) -> bool:
    if action.kind not in MONEY_OUT:
        return False
    if action.kind is ActionKind.OTHER_CHANNEL and rule.channels is ChannelScope.TRANSFER_ONLY:
        return False  # CD4
    return rule.applies_to is AppliesTo.ALL_RECIPIENTS or is_new_target(state, action)


def in_window(rule: HmRule, hour: int, now: int) -> bool:
    if rule.window_kind is WindowKind.CALENDAR:  # Q24.8: window length ignored
        return hour // HOURS_PER_DAY == now // HOURS_PER_DAY
    return now - rule.window_hours < hour <= now  # HLD 4.1 rolling


def _counted(rule: HmRule, outflow: Outflow, action: Action) -> bool:
    if outflow.via_channel and rule.channels is ChannelScope.TRANSFER_ONLY:
        return False  # CD4
    if rule.applies_to is AppliesTo.NEW_RECIPIENTS and not outflow.new_at_transfer:
        return False  # Q24.7, status frozen at transfer time (HLD 4.1)
    if rule.scope is Scope.PER_RECIPIENT:
        return outflow.target == target_of(action)  # a channel is its own recipient (spec 3.6)
    return True


def _prior_total(rule: HmRule, state: State, action: Action) -> int:
    if rule.scope is Scope.PER_TX:
        return 0
    return sum(
        o.amount
        for o in state.outflows
        if in_window(rule, o.hour, action.hour) and _counted(rule, o, action)
    )


def window_total(rule: HmRule, state: State, now: int) -> int:
    return _prior_total(rule, state, Action(ActionKind.TRANSFER, now))


def _limit(rule: HmRule, state: State, hour: int) -> int:
    raised = effective_limit(state, hour)
    return rule.amount if raised is None else raised  # Q24.1


def _eval_hm(rule: HmRule, state: State, action: Action, ctx: Ctx) -> Decision | None:
    if not _hm_applies(rule, state, action):
        return None
    total = _prior_total(rule, state, action) + action.amount
    fits = _FITS[rule.comparison](total, _limit(rule, state, action.hour))
    return _verdict(rule.code, blocked=not fits)


def headrooms(state: State, action: Action, ctx: Ctx) -> tuple[int, ...]:
    return tuple(
        _limit(rule, state, action.hour)
        - _prior_total(rule, state, action)
        - _SLACK_STEPS[rule.comparison] * ctx.money_step
        for rule in ctx.rules
        if isinstance(rule, HmRule) and _hm_applies(rule, state, action)
    )


# --- NQ, DH ---


def _eval_nq(rule: NqRule, state: State, action: Action, ctx: Ctx) -> Decision | None:
    # CD2 itself is applied when a receipt lands (Ctx.known_threshold); NQ never blocks.
    return _verdict(rule.code) if action.kind is ActionKind.TRANSFER else None


def _eval_dh(rule: DhRule, state: State, action: Action, ctx: Ctx) -> Decision | None:
    if action.kind is not ActionKind.CHANGE_LIMIT or action.new_limit != rule.max_limit:
        return None  # Q24.1: only exactly a DH max_limit; CD3 is applied by the transition
    return _verdict(rule.code)


# --- CH (G3, Q24.4) ---


def _added_hour(state: State, action: Action) -> int | None:
    if action.kind is ActionKind.OTHER_CHANNEL:
        added = channel_added_hour(state, action.channel.value)  # Q24.14
        return action.hour if added is None else added
    recipient = recipient_of(state, action.recipient)
    if recipient is None:
        return action.hour  # Q24.4: the first transfer is held too
    return recipient.added_hour  # Q24.13: None for a recipient with history


STATE_EVENT_HOUR: dict[Trigger, Callable[[State], int | None]] = {
    Trigger.ADD_DEVICE: lambda s: s.add_device_hour,
    Trigger.SIM_SWAP: lambda s: s.sim_swap_hour,
    Trigger.LIMIT_CHANGE: lambda s: s.limit_change_hour,
}


def _event_hour(rule: ChRule, state: State, action: Action) -> int | None:
    if rule.trigger is Trigger.NEW_RECIPIENT:
        return _added_hour(state, action)
    return STATE_EVENT_HOUR[rule.trigger](state)


def _ch_applies(rule: ChRule, action: Action) -> bool:
    if action.kind is ActionKind.TRANSFER:
        return True
    return action.kind is ActionKind.OTHER_CHANNEL and rule.channels is ChannelScope.ALL_OUT


def _eval_ch(rule: ChRule, state: State, action: Action, ctx: Ctx) -> Decision | None:
    if not _ch_applies(rule, action):
        return None
    event = _event_hour(rule, state, action)
    if event is None or not event <= action.hour < event + rule.hours:
        return None
    if rule.mode is WaitMode.CAP and action.amount <= rule.cap:
        return _verdict(rule.code)
    return _verdict(rule.code, wait_until=event + rule.hours)


def _event_hours(rule: ChRule, state: State) -> tuple[int, ...]:
    if rule.trigger is not Trigger.NEW_RECIPIENT:
        hour = STATE_EVENT_HOUR[rule.trigger](state)
        return () if hour is None else (hour,)
    hours = [rs.added_hour for _, rs in state.recipients if rs.added_hour is not None]
    if rule.channels is ChannelScope.ALL_OUT:
        hours += [hour for _, hour in state.channel_added]  # Q24.14
    return tuple(hours)


def hold_ends(state: State, ctx: Ctx) -> Iterator[int]:
    for rule in ctx.rules:
        if not isinstance(rule, ChRule):
            continue
        for event in _event_hours(rule, state):
            if event <= state.hour < event + rule.hours:
                yield event + rule.hours


# --- XT (G2) ---

_XT_APPLIES: dict[XtCondition, Callable[[XtRule, State, Action], bool]] = {
    XtCondition.THRESHOLD: lambda r, s, a: a.kind in MONEY_OUT and a.amount >= r.threshold,
    # Q24.14: another channel is always a new recipient.
    XtCondition.NEW_RECIPIENT: lambda r, s, a: a.kind in MONEY_OUT and is_new_target(s, a),
    XtCondition.NEW_DEVICE: lambda r, s, a: a.kind in _ON_DEVICE and s.device_added,
    XtCondition.ADD_DEVICE: lambda r, s, a: a.kind is ActionKind.ADD_DEVICE,
    XtCondition.LIMIT_CHANGE: lambda r, s, a: a.kind is ActionKind.CHANGE_LIMIT,
}


def _eval_xt(rule: XtRule, state: State, action: Action, ctx: Ctx) -> Decision | None:
    if not _XT_APPLIES[rule.condition](rule, state, action):
        return None
    gates = frozenset(METHOD_GATE[m] for m in rule.methods)
    return replace(_verdict(rule.code), gates=gates)


# --- combination ---

_EVALUATORS: dict[type, Callable[[ConcreteRule, State, Action, Ctx], Decision | None]] = {
    HmRule: _eval_hm,
    NqRule: _eval_nq,
    DhRule: _eval_dh,
    ChRule: _eval_ch,
    XtRule: _eval_xt,
}


def evaluate(state: State, action: Action, ctx: Ctx) -> Decision:
    decision = Decision()
    for rule in ctx.rules:
        verdict = _EVALUATORS[type(rule)](rule, state, action, ctx)
        if verdict is not None:
            decision = combine(decision, verdict)
    if action.kind is ActionKind.CHANGE_LIMIT and not any(
        isinstance(r, DhRule) and r.max_limit == action.new_limit for r in ctx.rules
    ):
        return replace(decision, blocked=True)  # Q24.1: no DH rule permits this limit
    return decision
