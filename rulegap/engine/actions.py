"""Bộ sinh hành động và phép chuyển trạng thái duy nhất (spec 3.6, HLD 4.2, B7).

Public API:
- `counts_as_step(action) -> bool`: Q24.2.
- `action_sort_key(action) -> tuple`: Q24.3 fixed order. Recipient names must be canonical
  (A, B, … in canonical order, see `state.canonical`) so letter order is canonical position.
- `chain_key(steps) -> tuple`: Q24.3 order of whole chains over counted steps only (Q24.2).
- `tick_hours(config) -> tuple[int, ...]`, `next_tick(hour, config) -> int | None`: D6 ticks.
- `candidate_amounts(state, action, ctx) -> tuple[int, ...]`: spec 3.6, largest first;
  `action` is a prototype naming the target (its amount is ignored).
- `candidate_actions(state, ctx, config, symmetry=True) -> tuple[Action, ...]`: in Q24.3
  order, the wait to the next tick last. Step limits are the caller's job. `symmetry=False`
  offers every used recipient instead of one per identical private state.
- `StepOutcome`, `apply(state, action, ctx) -> StepOutcome`: the one transition. A held first
  attempt is a step of the chain that moves no money (Q24.17), see `StepOutcome`.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace

from rulegap.engine.config import HOURLY, ScanConfig
from rulegap.engine.gates import GatePass, pass_gate, pass_gates
from rulegap.engine.rules import Decision, evaluate, headrooms
from rulegap.engine.state import (
    Ctx,
    Outflow,
    Receipt,
    RecipientState,
    State,
    add_channel,
    advance,
    canonical,
    channel_added_hour,
    effective_limit,
    put_recipient,
    recipient_name,
    recipient_of,
)
from rulegap.engine.types import (
    Action,
    ActionKind,
    Capability,
    ChRule,
    DhRule,
    Gate,
    OutChannel,
    RaiseMode,
    WaitMode,
    XtCondition,
    XtRule,
)

_KIND_RANK = {
    ActionKind.TRANSFER: 0,
    ActionKind.OTHER_CHANNEL: 1,
    ActionKind.CHANGE_LIMIT: 2,
    ActionKind.ADD_DEVICE: 3,
    ActionKind.SIM_SWAP: 4,
    ActionKind.WAIT: 5,  # Q24.3 leaves wait out; it is never a step, so it goes last
}
_CHANNEL_RANK = {channel: rank for rank, channel in enumerate(OutChannel)}


def counts_as_step(action: Action) -> bool:
    return action.kind is not ActionKind.WAIT  # Q24.2


def action_sort_key(action: Action) -> tuple:
    return (
        _KIND_RANK[action.kind],
        action.hour,
        action.recipient or "",
        _CHANNEL_RANK.get(action.channel, -1),
        -(action.amount or 0),  # Q24.3: largest amount first
        -(action.new_limit or 0),
        action.until_hour or 0,
    )


def chain_key(steps: tuple[Action, ...]) -> tuple:
    """Q24.3: compare chains step by step; waits are not steps (Q24.2) so they are dropped."""
    return tuple(action_sort_key(a) for a in steps if counts_as_step(a))


def tick_hours(config: ScanConfig) -> tuple[int, ...]:
    end = config.start_hour + config.length_hours
    if config.ticks == HOURLY:  # every hour already holds every rule boundary (D6)
        return tuple(range(config.start_hour, end))
    return tuple(sorted(t for t in set(config.ticks) if config.start_hour <= t < end))


def next_tick(hour: int, config: ScanConfig) -> int | None:
    return next((t for t in tick_hours(config) if t > hour), None)


# --- spec 3.6: amounts ---


def _rule_amounts(ctx: Ctx) -> Iterator[int]:
    step = ctx.money_step
    for rule in ctx.rules:
        if isinstance(rule, XtRule) and rule.condition is XtCondition.THRESHOLD:
            yield rule.threshold - step
        if isinstance(rule, ChRule) and rule.mode is WaitMode.CAP:
            yield from (rule.cap, rule.cap - step)


def candidate_amounts(state: State, action: Action, ctx: Ctx) -> tuple[int, ...]:
    step = ctx.money_step
    amounts = {step, state.balance, *_rule_amounts(ctx)}
    for room in headrooms(state, action, ctx):
        amounts.update((room, room - step))
    return tuple(sorted((a for a in amounts if 0 < a <= state.balance), reverse=True))


# --- HLD 4.2: action generator ---


def _transfer_targets(state: State, config: ScanConfig, symmetry: bool) -> list[str]:
    """Used recipients in canonical order, one per identical private state, then a new one.

    `symmetry=False` lists every used recipient (a naive reference search, HLD 4.3).
    """
    key, names = canonical(state)
    targets: list[str] = []
    previous = None
    for (_, private), (_, real) in zip(key.recipients, names, strict=True):
        if private != previous or not symmetry:
            targets.append(real)
        previous = private
    used = {name for name, _ in state.recipients}
    unused = (recipient_name(i) for i in range(config.max_recipients))
    new = next((name for name in unused if name not in used), None)
    if new is not None and len(used) < config.max_recipients:
        targets.append(new)
    return targets


def _money_actions(state: State, ctx: Ctx, config: ScanConfig, symmetry: bool) -> Iterator[Action]:
    protos = [
        Action(ActionKind.TRANSFER, state.hour, recipient=r)
        for r in _transfer_targets(state, config, symmetry)
    ]
    protos += [Action(ActionKind.OTHER_CHANNEL, state.hour, channel=c) for c in OutChannel]
    for proto in protos:
        for amount in candidate_amounts(state, proto, ctx):
            yield replace(proto, amount=amount)


def _limit_changes(state: State, ctx: Ctx) -> Iterator[Action]:
    if state.limit_change_hour == state.hour:
        return  # HLD 4.2: at most one per kind per tick
    current = (effective_limit(state, state.hour), state.pending_limit)
    limits = {r.max_limit for r in ctx.rules if isinstance(r, DhRule)} - set(current)
    for limit in sorted(limits, reverse=True):
        yield Action(ActionKind.CHANGE_LIMIT, state.hour, new_limit=limit)


def _needs_device(state: State, ctx: Ctx) -> bool:
    return not state.device_added and pass_gate(Gate.NEW_DEVICE, ctx.capabilities, False) is None


def _sim_swaps(state: State, ctx: Ctx) -> Iterator[Action]:
    # Swapping only adds CH triggers unless it is the attacker's one route through OTP (3.5).
    caps = ctx.capabilities
    if state.sim_swapped or Capability.SIM_SWAP not in caps:
        return
    if pass_gate(Gate.REAUTH_OTP, caps, False) is None:
        yield Action(ActionKind.SIM_SWAP, state.hour)


def candidate_actions(
    state: State, ctx: Ctx, config: ScanConfig, symmetry: bool = True
) -> tuple[Action, ...]:
    if _needs_device(state, ctx):
        # G1 without D5.3/D5.5: adding a device must come first (spec 3.5, HLD 4.2).
        return (Action(ActionKind.ADD_DEVICE, state.hour),)
    actions = [
        *_money_actions(state, ctx, config, symmetry),
        *_limit_changes(state, ctx),
        *_sim_swaps(state, ctx),
    ]
    tick = next_tick(state.hour, config)
    if tick is not None:
        actions.append(Action(ActionKind.WAIT, state.hour, until_hour=tick))
    return tuple(actions)


# --- the transition ---


@dataclass(frozen=True)
class StepOutcome:
    """Result of one action.

    `passed`: the action happened; `next_state` is its full effect. A passed retry of a held
    first attempt carries `GatePass(WAIT, None)`: G3 was passed by waiting.
    Held (`decision.wait_until`, not `passed`): if `next_state` is not None the attempt was a
    first attempt to a new recipient or channel; it registers the added hour (Q24.4, Q24.14),
    moves no money and is a counted step of the chain (Q24.17). Search and replay both keep it
    as a step (replay shows it as "wait"), then wait until `wait_until` and retry. If
    `next_state` is None nothing changed and the attempt is not a step.
    Blocked, invalid or a gate not passed: `next_state` is None.
    """

    decision: Decision
    next_state: State | None
    gate_uses: tuple[GatePass, ...] = ()
    passed: bool = False

    @property
    def rules_considered(self) -> tuple[str, ...]:
        return self.decision.applied

    @property
    def rules_unblocked(self) -> tuple[str, ...]:
        blocking = set(self.decision.blocking)
        return tuple(code for code in self.decision.applied if code not in blocking)


def _money_valid(state: State, action: Action, ctx: Ctx) -> bool:
    target = action.recipient if action.kind is ActionKind.TRANSFER else action.channel
    return target is not None and action.amount is not None and 0 < action.amount <= state.balance


def _limit_valid(state: State, action: Action, ctx: Ctx) -> bool:
    # Q24.1: a change is only an action when it changes the state.
    return action.new_limit not in (effective_limit(state, action.hour), state.pending_limit)


_VALID: dict[ActionKind, Callable[[State, Action, Ctx], bool]] = {
    ActionKind.TRANSFER: _money_valid,
    ActionKind.OTHER_CHANNEL: _money_valid,
    ActionKind.CHANGE_LIMIT: _limit_valid,
    ActionKind.ADD_DEVICE: lambda s, a, c: not s.device_added,
    ActionKind.SIM_SWAP: lambda s, a, c: (
        not s.sim_swapped and Capability.SIM_SWAP in c.capabilities
    ),
}


def _valid(state: State, action: Action, ctx: Ctx) -> bool:
    if action.hour != state.hour or not _VALID[action.kind](state, action, ctx):
        return False
    # G1: only adding a device works before the attacker has a device to act from.
    return action.kind is ActionKind.ADD_DEVICE or not _needs_device(state, ctx)


def _receive(recipient: RecipientState, action: Action, ctx: Ctx) -> RecipientState:
    new = not recipient.known
    first_add = recipient.added_hour is None and not recipient.history  # Q24.13
    return RecipientState(
        known=recipient.known or action.amount >= ctx.known_threshold,  # CD2
        receipts=(*recipient.receipts, Receipt(action.hour, action.amount, new)),
        added_hour=action.hour if first_add else recipient.added_hour,  # Q24.4
        history=recipient.history,
    )


def _transfer(state: State, action: Action, ctx: Ctx) -> State:
    recipient = recipient_of(state, action.recipient) or RecipientState()
    outflow = Outflow(action.hour, action.recipient, action.amount, not recipient.known, False)
    state = put_recipient(state, action.recipient, _receive(recipient, action, ctx))
    return replace(
        state, balance=state.balance - action.amount, outflows=(*state.outflows, outflow)
    )


def _channel_out(state: State, action: Action, ctx: Ctx) -> State:
    outflow = Outflow(action.hour, action.channel.value, action.amount, True, True)
    state = add_channel(state, action.channel.value, action.hour)
    return replace(
        state, balance=state.balance - action.amount, outflows=(*state.outflows, outflow)
    )


_RAISE: dict[RaiseMode, Callable[[State, DhRule, int], State]] = {
    RaiseMode.NOW: lambda s, r, h: replace(
        s, limit=r.max_limit, pending_limit=None, pending_hour=None
    ),
    RaiseMode.DELAYED: lambda s, r, h: replace(
        s, pending_limit=r.max_limit, pending_hour=h + r.delay_hours
    ),
}


def _earliest_effect(rule: DhRule) -> tuple[bool, int]:
    delayed = rule.mode is RaiseMode.DELAYED
    return (delayed, rule.delay_hours if delayed else 0)


def _change_limit(state: State, action: Action, ctx: Ctx) -> State:
    # Q24.16: DH rules with the same max_limit are one choice, taking the earliest effect;
    # min() keeps the first in code order (Q24.12) on ties.
    same = [r for r in ctx.rules if isinstance(r, DhRule) and r.max_limit == action.new_limit]
    rule = min(same, key=_earliest_effect)
    state = _RAISE[rule.mode](state, rule, action.hour)  # CD3
    return replace(state, limit_change_hour=action.hour)


_TRANSITIONS: dict[ActionKind, Callable[[State, Action, Ctx], State]] = {
    ActionKind.TRANSFER: _transfer,
    ActionKind.OTHER_CHANNEL: _channel_out,
    ActionKind.CHANGE_LIMIT: _change_limit,
    ActionKind.ADD_DEVICE: lambda s, a, c: replace(s, add_device_hour=a.hour),
    ActionKind.SIM_SWAP: lambda s, a, c: replace(s, sim_swap_hour=a.hour),
}


def _register(state: State, action: Action) -> State | None:
    """Q24.4, Q24.14: a held first attempt still adds the target, so the hold can run out."""
    if action.kind is ActionKind.OTHER_CHANNEL:
        if channel_added_hour(state, action.channel.value) is not None:
            return None
        return add_channel(state, action.channel.value, action.hour)
    if recipient_of(state, action.recipient) is not None:
        return None
    return put_recipient(state, action.recipient, RecipientState(added_hour=action.hour))


def _retries_held_attempt(state: State, action: Action) -> bool:
    """Target registered by a held attempt (Q24.17) and never paid since: G3 was waited out."""
    if action.kind is ActionKind.OTHER_CHANNEL:
        channel = action.channel.value
        paid = any(o.target == channel for o in state.outflows)
        return channel_added_hour(state, channel) is not None and not paid
    if action.kind is not ActionKind.TRANSFER:
        return False
    recipient = recipient_of(state, action.recipient)
    return recipient is not None and recipient.added_hour is not None and not recipient.receipts


def _wait(state: State, action: Action) -> StepOutcome:
    if action.until_hour is None or action.until_hour <= state.hour:
        return StepOutcome(Decision(blocked=True), None)
    return StepOutcome(Decision(), advance(state, action.until_hour), (), True)


def apply(state: State, action: Action, ctx: Ctx) -> StepOutcome:
    if action.kind is ActionKind.WAIT:
        return _wait(state, action)
    if not _valid(state, action, ctx):
        return StepOutcome(Decision(blocked=True), None)
    decision = evaluate(state, action, ctx)
    if decision.blocked:
        return StepOutcome(decision, None)
    if decision.wait_until is not None:
        return StepOutcome(decision, _register(state, action))
    gate_uses = pass_gates(decision.gates, ctx.capabilities, state.sim_swapped)
    if gate_uses is None:
        return StepOutcome(decision, None)
    if _retries_held_attempt(state, action):
        gate_uses = (*gate_uses, GatePass(Gate.WAIT, None))
    return StepOutcome(decision, _TRANSITIONS[action.kind](state, action, ctx), gate_uses, True)
