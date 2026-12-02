"""Trạng thái chung của kẻ tấn công và khách thật (HLD 4.2, B7).

Public API:
- `Receipt(hour, amount, new_at_transfer)`, `Outflow(hour, target, amount, new_at_transfer,
  via_channel)`: one money-out entry. `target` is a recipient name or an `OutChannel` value.
- `RecipientState(known, receipts, added_hour, history)`: private state of one recipient.
- `State`: hour, balance, outflow log, recipients, limits (DH), trigger event hours,
  `channel_added` (first use of each other channel, Q24.14).
- `Ctx(rules, capabilities, money_step)`: what the evaluator needs; `known_threshold` derived.
- `start_state(hour, balance) -> State`
- `with_history(state, name, amounts, ctx) -> State`: spec 3.8 history receipts.
- `recipient_of(state, name) -> RecipientState | None`
- `put_recipient(state, name, recipient) -> State`
- `channel_added_hour(state, channel) -> int | None`, `add_channel(state, channel, hour) -> State`
- `effective_limit(state, hour) -> int | None`: DH limit in force (None = rule values).
- `advance(state, hour) -> State`: move the clock, promote a due pending limit.
- `recipient_name(index) -> str`: "A", "B", … (HLD 4.1).
- `canonical(state) -> (State, names)`: recipient-symmetry form (HLD 4.2); `names` pairs
  (canonical name, real name) in canonical order.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from rulegap.engine.types import (
    AppliesTo,
    Capability,
    ConcreteRuleSet,
    HmRule,
    KnownDef,
    NqRule,
)

# CD2 (a): every successful receipt (amount > 0, spec 3.2) makes the recipient known.
ANY_RECEIPT = 1


@dataclass(frozen=True, order=True)
class Receipt:
    hour: int
    amount: int
    new_at_transfer: bool


@dataclass(frozen=True, order=True)
class Outflow:
    hour: int
    target: str
    amount: int
    new_at_transfer: bool  # frozen at transfer time (HLD 4.1)
    via_channel: bool  # voucher / topup / bill: always new, never known (spec 3.6)


@dataclass(frozen=True)
class RecipientState:
    known: bool = False
    receipts: tuple[Receipt, ...] = ()
    added_hour: int | None = None  # Q24.4; None for a recipient added before the start
    history: tuple[int, ...] = ()  # spec 3.8: amounts received before start, in no window

    def sort_key(self) -> tuple:
        added = -1 if self.added_hour is None else self.added_hour
        return (self.known, self.history, self.receipts, added)


@dataclass(frozen=True)
class State:
    hour: int
    balance: int
    outflows: tuple[Outflow, ...] = ()
    recipients: tuple[tuple[str, RecipientState], ...] = ()  # sorted by name
    limit: int | None = None  # None: every HM uses its own X (Q24.1)
    pending_limit: int | None = None  # CD3 delayed
    pending_hour: int | None = None
    add_device_hour: int | None = None
    sim_swap_hour: int | None = None
    limit_change_hour: int | None = None
    channel_added: tuple[tuple[str, int], ...] = ()  # Q24.14, sorted by channel

    @property
    def device_added(self) -> bool:
        """The device in use is the added one (G1), not the owner's."""
        return self.add_device_hour is not None

    @property
    def sim_swapped(self) -> bool:
        return self.sim_swap_hour is not None


@dataclass(frozen=True)
class Ctx:
    rules: ConcreteRuleSet
    capabilities: frozenset[Capability]
    money_step: int
    known_threshold: int = field(init=False)  # smallest single receipt that makes known

    def __post_init__(self) -> None:
        object.__setattr__(self, "known_threshold", _known_threshold(self.rules))


def _known_threshold(rules: ConcreteRuleSet) -> int:
    # CD2 (b), Q24.6: smallest rule value X of HM for new recipients, not a raised limit.
    new_limits = [
        r.amount
        for r in rules
        if isinstance(r, HmRule) and r.applies_to is AppliesTo.NEW_RECIPIENTS
    ]
    by_def = {KnownDef.ANY: ANY_RECEIPT, KnownDef.SAME_SIZE: min(new_limits, default=ANY_RECEIPT)}
    # Q24.5: no NQ rule reads as CD2 (a). Q24.15: known only if known under every NQ rule.
    return max((by_def[r.known_def] for r in rules if isinstance(r, NqRule)), default=ANY_RECEIPT)


def start_state(hour: int, balance: int) -> State:
    return State(hour=hour, balance=balance)


def with_history(state: State, name: str, amounts: tuple[int, ...], ctx: Ctx) -> State:
    """Spec 3.8: past receipts decide known-ness only and are in no window."""
    known = any(a >= ctx.known_threshold for a in amounts)
    return put_recipient(state, name, RecipientState(known=known, history=amounts))


def recipient_of(state: State, name: str | None) -> RecipientState | None:
    return next((rs for n, rs in state.recipients if n == name), None)


def put_recipient(state: State, name: str, recipient: RecipientState) -> State:
    others = tuple(item for item in state.recipients if item[0] != name)
    return replace(state, recipients=tuple(sorted((*others, (name, recipient)))))


def channel_added_hour(state: State, channel: str) -> int | None:
    return next((hour for name, hour in state.channel_added if name == channel), None)


def add_channel(state: State, channel: str, hour: int) -> State:
    """Q24.14: the first use of a channel is its added hour; later uses keep it."""
    if channel_added_hour(state, channel) is not None:
        return state
    return replace(state, channel_added=tuple(sorted((*state.channel_added, (channel, hour)))))


def effective_limit(state: State, hour: int) -> int | None:
    if state.pending_hour is not None and state.pending_hour <= hour:
        return state.pending_limit
    return state.limit


def advance(state: State, hour: int) -> State:
    if state.pending_hour is not None and state.pending_hour <= hour:
        # CD3 delayed: promoting keeps equal situations equal for memoization (HLD 4.3).
        state = replace(state, limit=state.pending_limit, pending_limit=None, pending_hour=None)
    return replace(state, hour=hour)


def recipient_name(index: int) -> str:
    return chr(ord("A") + index)


def canonical(state: State) -> tuple[State, tuple[tuple[str, str], ...]]:
    """HLD 4.2: rename used recipients A, B, … by private state; channels keep their names.

    Same-hour entries are sorted too: no rule depends on their order, so more states
    share a key.
    """
    normal = [
        (name, replace(rs, receipts=tuple(sorted(rs.receipts)))) for name, rs in state.recipients
    ]
    normal.sort(key=lambda item: (item[1].sort_key(), item[0]))
    names = tuple((recipient_name(i), real) for i, (real, _) in enumerate(normal))
    rename = {real: canon for canon, real in names}
    recipients = tuple((rename[real], rs) for real, rs in normal)
    outflows = tuple(
        sorted(o if o.via_channel else replace(o, target=rename[o.target]) for o in state.outflows)
    )
    return replace(state, recipients=recipients, outflows=outflows), names
