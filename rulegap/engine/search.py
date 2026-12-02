"""tim_kiem (HLD 4.3, 4.4). Người giữ: Hoàng.

Depth-first search over the one transition `actions.apply` (HLD B7), from
`start_state(config.start_hour, config.balance)`.

- A node's result is its best chain to the end: more loss, then fewer counted steps (Q24.2),
  then the step keys (Q24.3). A step key is `action_sort_key` with the recipient replaced by
  its position in the canonical order of the state the step starts from (HLD 4.3). The key of
  a chain is then independent of recipient names, and a node's best chain is the best chain
  of its own subproblem, so results can be reused.
- Memo (HLD 4.3): key (canonical state, steps used), or the canonical state alone when steps
  are unlimited. Chains are stored with canonical names and renamed back on reuse. A node
  whose subtree lost a branch to the incumbent cut is not stored.
- Incumbent cut (HLD 4.3 early stop and optional bound): children are skipped when no chain
  through them can beat the best root chain found so far. `_Bound` gives a true upper bound
  on the loss still reachable from a state and a true lower bound on the counted steps that
  move a given amount. With the bound off these are the balance and one step: the HLD early
  stop (a tie on loss is cut by steps and keys, for any incumbent loss). The optional
  min(balance, steps left x largest step) cut exists only with the bound on (`_Bound.loss`).
  Ties on loss and steps are only cut by
  comparing step keys, because Q24.3 ranks the action kind before the hour, so DFS order is
  not chain order.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from math import ceil, gcd

from rulegap.engine.actions import (
    action_sort_key,
    apply,
    candidate_actions,
    counts_as_step,
    tick_hours,
)
from rulegap.engine.config import ScanConfig
from rulegap.engine.gates import pass_gate
from rulegap.engine.rules import (
    MONEY_OUT,
    STATE_EVENT_HOUR,
    in_window,
    rule_code_key,
    window_total,
)
from rulegap.engine.state import Ctx, State, canonical, effective_limit, start_state
from rulegap.engine.types import (
    Action,
    AppliesTo,
    Capability,
    ChannelScope,
    ChRule,
    Comparison,
    ConcreteRuleSet,
    DhRule,
    Gate,
    GateUse,
    HmRule,
    RaiseMode,
    Scope,
    SearchResult,
    Steps,
    Trigger,
    WaitMode,
)


@dataclass(frozen=True)
class _Options:
    """Internal knobs, so tests can compare against a naive search (HLD 4.3)."""

    memo: bool = True
    symmetry: bool = True  # canonical memo key and one recipient per identical private state
    early_stop: bool = True  # incumbent cut
    bound: bool = True  # `_Bound` instead of the balance as the upper bound


NAIVE = _Options(memo=False, symmetry=False, early_stop=False, bound=False)


@dataclass(frozen=True)
class _Best:
    loss: int = 0
    keys: tuple[tuple, ...] = ()  # one step key per counted step
    chain: Steps = ()  # waits included, so replay can reproduce it

    def rank(self) -> tuple:
        return (-self.loss, len(self.keys), self.keys)


@dataclass(frozen=True)
class _Node:
    state: State
    used: int  # counted steps from the root
    moved: int  # loss from the root
    prefix: tuple[tuple, ...]  # step keys from the root


def _rename(best: _Best, names: dict[str, str]) -> _Best:
    chain = tuple(
        replace(a, recipient=names.get(a.recipient, a.recipient)) if a.recipient else a
        for a in best.chain
    )
    return replace(best, chain=chain)


def _step_key(action: Action, positions: dict[str, str]) -> tuple:
    """HLD 4.3: a recipient compares by canonical position. A new one keeps its letter, the
    smallest unused one, which comes after every used recipient's canonical letter."""
    if action.recipient is None:
        return action_sort_key(action)
    position = positions.get(action.recipient, action.recipient)
    return action_sort_key(replace(action, recipient=position))


def _grain(rules: ConcreteRuleSet, config: ScanConfig) -> int:
    """Every amount the generator offers (spec 3.6) is a multiple of this."""
    values = [config.money_step, config.balance]
    for rule in rules:
        values += [
            getattr(rule, name, None) for name in ("amount", "max_limit", "cap", "threshold")
        ]
    return gcd(*(v for v in values if v))


def _delay(rule: DhRule) -> int:
    return rule.delay_hours if rule.mode is RaiseMode.DELAYED else 0


@dataclass(frozen=True)
class _Bound:
    """True bounds for the incumbent cut (HLD 4.3): an upper bound on the loss still
    reachable from a state, and a lower bound on the counted steps that move an amount.

    Every escape from a cap is assumed possible: a limit raised by DH in force by the last
    tick, a recipient that may become known (CD2), other channels outside a transfer-only
    HM (CD4). Gates and most CH holds are ignored (only full holds count, proof 5). Each of
    these only loosens a bound.

    Proof sketch, within the scan space (the generator's actions only):
    1. Grain. Every offered amount (spec 3.6) is the money step, the balance, an XT
       threshold or CH cap (minus a step), or a headroom X − total − k·step, where X is a
       rule amount or a DH limit. By induction every amount and every sum is a multiple of
       g = gcd(step, balance, rule values). So a sum "< X" is at most X − g.
    2. Window runs. Split the remaining hours into runs whose hours all share a window with
       the run's first hour f (rolling: h − W < f; calendar: the same day). Take the last
       money-out of a run, at u ≤ e (the run's end). Its window holds every outflow of the
       run, since u − W < f. It also holds every older outflow that is in the window at e,
       since h > e − W ≥ u − W. A rule with scope "all new" that applies to every possible
       money-out (all channels; all recipients unless none can become known) therefore lets
       through at most cap − (older total in the window at e) per run. The sum over runs
       bounds the loss.
    3. First known recipient. With no known recipient yet, a transfer to a known one first
       needs one receipt of at least the CD2 threshold to a recipient who is still new. That
       money-out moves at most `to_new`, so moving A this way takes at least
       1 + ⌈(A − to_new) / largest⌉ steps.
    4. DH costs a step. Limits above the ones in force or pending need a DH change, which is
       a counted step (Q24.2). So: steps ≥ min(steps with today's limits, 1 + steps with
       every reachable limit).
    5. Full CH holds. A full hold is a CH rule in mode block on every outgoing channel whose
       trigger is a state event (add_device, sim_swap, limit_change). It holds every money-out
       in [e, e + H) for the event hour e, and a held money-out moves no money. Hours of
       [state.hour, e + H) are dropped from the remaining hours, so the sums in 2 and 3 run
       over fewer hours and a state with no free hour has loss 0 and cannot move anything.
       This never under-estimates: add_device and sim_swap happen once, and a later limit
       change at h' >= e replaces e, and h' + H >= e + H, so the held hours only grow
       (CHANGE_LIMIT itself is never held, so h' may come after e + H; that only adds a
       later hold). A DH raise made at t >= the state's
       hour opens a full limit_change hold [t, t + H') with H' the longest one, so a
       money-out under the raised limit comes at t + max(delay, H'), and the raise counts
       only if that is at most the last free hour. A hold in mode cap, on transfers only,
       or on a new-recipient trigger is ignored, which only loosens the bound.
    """

    ctx: Ctx
    ticks: tuple[int, ...]
    grain: int
    hms: tuple[HmRule, ...] = field(init=False)
    full_holds: tuple[ChRule, ...] = field(init=False)

    def __post_init__(self) -> None:
        rules = self.ctx.rules
        object.__setattr__(self, "hms", tuple(r for r in rules if isinstance(r, HmRule)))
        object.__setattr__(self, "full_holds", tuple(r for r in rules if _is_full_hold(r)))

    def hours(self, state: State) -> tuple[int, ...]:
        """Remaining hours at which a money-out is not held (proof 5)."""
        held_until = state.hour
        for rule in self.full_holds:
            event = STATE_EVENT_HOUR[rule.trigger](state)
            if event is not None and event <= state.hour < event + rule.hours:
                held_until = max(held_until, event + rule.hours)
        free = (t for t in self.ticks if t > state.hour and t >= held_until)
        return (*(() if state.hour < held_until else (state.hour,)), *free)

    def raise_hold(self) -> int:
        """Hours a DH change holds every money-out for (proof 5)."""
        holds = (r.hours for r in self.full_holds if r.trigger is Trigger.LIMIT_CHANGE)
        return max(holds, default=0)

    def limit(self, rule: HmRule, state: State, raise_ok: bool) -> int:
        """Largest X of `rule` in force at a remaining hour (Q24.1); `raise_ok`: a new DH
        change may still be made."""
        last = self.hours(state)[-1]  # the caller has checked that a free hour remains
        current = effective_limit(state, state.hour)
        found = [rule.amount if current is None else current]
        if state.pending_hour is not None and state.pending_hour <= last:
            found.append(state.pending_limit)
        if raise_ok:
            dhs = (r for r in self.ctx.rules if isinstance(r, DhRule))
            hold = self.raise_hold()
            found += [r.max_limit for r in dhs if state.hour + max(_delay(r), hold) <= last]
        return max(found)

    def cap(self, rule: HmRule, state: State, raise_ok: bool) -> int:
        """Largest sum the rule lets through in one window ("<": X − grain, proof 1)."""
        slack = self.grain if rule.comparison is Comparison.LT else 0
        return max(0, self.limit(rule, state, raise_ok) - slack)

    def caps(self, state: State, raise_ok: bool) -> _Caps:
        balance = state.balance
        caps = [(r, self.cap(r, state, raise_ok)) for r in self.hms]
        to_new = min((c for _, c in caps), default=balance)
        channel = min((c for r, c in caps if _all_out(r)), default=balance)
        known = any(rs.known for _, rs in state.recipients)
        return _Caps(
            to_new=to_new,
            plain=max(to_new, channel),
            known=min((c for r, c in caps if _all(r)), default=balance),
            known_now=known,
            known_reachable=known or self.ctx.known_threshold <= to_new,  # CD2
        )

    def max_step(self, state: State) -> tuple[int, bool]:
        """Largest single money-out still possible, and whether a known recipient is."""
        caps = self.caps(state, True)
        largest = max(caps.plain, caps.known) if caps.known_reachable else caps.plain
        return min(largest, state.balance), caps.known_reachable

    def window_sum(self, rule: HmRule, state: State) -> int:
        """Sum the rule still lets through over the remaining hours (proof 2)."""
        cap = self.cap(rule, state, True)
        ends = _window_ends(rule, self.hours(state))
        return sum(max(0, cap - window_total(rule, state, end)) for end in ends)

    def loss(self, state: State, steps_left: int | None) -> int:
        """Upper bound on the loss still reachable from `state`."""
        if not self.hours(state):
            return 0
        step, known = self.max_step(state)
        caps = [r for r in self.hms if _caps_everything(r, known)]
        found = [state.balance, *(self.window_sum(r, state) for r in caps)]
        if steps_left is not None:
            found.append(steps_left * step)
        return min(found) if step else 0

    def steps_needed(self, state: State, amount: int) -> int | None:
        """Lower bound on the counted steps that move `amount` (proof 4), or None if no chain
        can move it."""
        if amount <= 0:
            return 0
        if not self.hours(state):
            return None
        now = self.caps(state, False).steps(amount)
        raised = self.caps(state, True).steps(amount)
        found = [n for n in (now, None if raised is None else 1 + raised) if n is not None]
        return min(found, default=None)


@dataclass(frozen=True)
class _Caps:
    """Largest single money-outs under one limit regime (`_Bound.caps`)."""

    to_new: int  # a transfer to a new recipient
    plain: int  # any money-out but one to a known recipient
    known: int  # a transfer to a known recipient
    known_now: bool
    known_reachable: bool

    def steps(self, amount: int) -> int | None:
        """Lower bound on the money-outs that move `amount` (proof 3), or None."""
        found = [ceil(amount / self.plain)] if self.plain else []
        both = max(self.plain, self.known)
        if self.known_now and both:
            found.append(ceil(amount / both))
        elif self.known_reachable and both:
            found.append(1 + ceil(max(0, amount - self.to_new) / both))
        return min(found, default=None)


def _is_full_hold(rule: object) -> bool:
    """A CH rule that holds every money-out for a while after a state event (proof 5)."""
    return (
        isinstance(rule, ChRule)
        and rule.mode is WaitMode.BLOCK
        and rule.channels is ChannelScope.ALL_OUT
        and rule.trigger in STATE_EVENT_HOUR
    )


def _all_out(rule: HmRule) -> bool:
    return rule.channels is ChannelScope.ALL_OUT


def _all(rule: HmRule) -> bool:
    return rule.applies_to is AppliesTo.ALL_RECIPIENTS


def _caps_everything(rule: HmRule, known: bool) -> bool:
    """One sum per window over every money-out that can still happen."""
    return rule.scope is Scope.ALL_NEW and _all_out(rule) and (_all(rule) or not known)


def _window_ends(rule: HmRule, hours: tuple[int, ...]) -> list[int]:
    """End hour of each run of hours that share a window with the run's first hour
    (`_Bound` proof 2)."""
    ends, first = [], hours[0]
    for previous, hour in zip(hours, hours[1:], strict=False):
        if not in_window(rule, first, hour):
            ends.append(previous)
            first = hour
    return [*ends, hours[-1]]


class _Search:
    """One search call. Its memo and incumbent live and die with it (no module state)."""

    def __init__(self, ctx: Ctx, config: ScanConfig, options: _Options) -> None:
        self.ctx = ctx
        self.config = config
        self.options = options
        self.bound = _Bound(ctx, tick_hours(config), _grain(ctx.rules, config))
        self.memo: dict[tuple, _Best] = {}
        self.incumbent: _Best | None = None  # best root chain so far; only loss and keys

    def solve(self, node: _Node) -> tuple[_Best, bool]:
        """Best chain from `node`, and whether it is exact (no branch lost to the cut)."""
        key_state, pairs = canonical(node.state)
        positions = {real: canon for canon, real in pairs}
        # Without symmetry the memo key is the state itself, so chains keep their real names.
        to_canon, to_real = (positions, dict(pairs)) if self.options.symmetry else ({}, {})
        memo_key = self._memo_key(node, key_state)
        if memo_key in self.memo:
            best = _rename(self.memo[memo_key], to_real)
            self._record(node, best)
            return best, True
        best, exact = self._expand(node, positions)
        if exact and self.options.memo:
            self.memo[memo_key] = _rename(best, to_canon)
        self._record(node, best)
        return best, exact

    def _memo_key(self, node: _Node, key_state: State) -> tuple | None:
        if not self.options.memo:
            return None
        used = None if self.config.max_steps is None else node.used
        return (key_state if self.options.symmetry else node.state, used)

    def _expand(self, node: _Node, positions: dict[str, str]) -> tuple[_Best, bool]:
        reach = self._reach(node)
        if reach == 0:
            return _Best(), True  # nothing can leave: the empty chain is best
        best, exact = _Best(), True
        actions = candidate_actions(node.state, self.ctx, self.config, self.options.symmetry)
        for action in actions:
            if self._hopeless(node, reach):
                return best, False
            child = self._child(node, action, positions)
            if child is None:
                continue
            sub, sub_exact = self.solve(child)
            exact = exact and sub_exact
            option = _Best(
                child.moved - node.moved + sub.loss,
                child.prefix[len(node.prefix) :] + sub.keys,
                (action, *sub.chain),
            )
            best = min(best, option, key=_Best.rank)
        return best, exact

    def _reach(self, node: _Node) -> int:
        if not self.options.bound:
            return node.state.balance
        max_steps = self.config.max_steps
        steps_left = None if max_steps is None else max_steps - node.used
        return self.bound.loss(node.state, steps_left)

    def _needed(self, node: _Node, amount: int) -> int | None:
        if not self.options.bound:
            return 1 if amount > 0 else 0  # one step can move the whole balance
        return self.bound.steps_needed(node.state, amount)

    def _child(self, node: _Node, action: Action, positions: dict[str, str]) -> _Node | None:
        outcome = apply(node.state, action, self.ctx)
        if outcome.next_state is None:
            return None  # blocked, or a held retry that changes nothing
        counted = counts_as_step(action)
        used = node.used + counted
        if self.config.max_steps is not None and used > self.config.max_steps:
            return None
        moved = action.amount if outcome.passed and action.kind in MONEY_OUT else 0
        keys = (_step_key(action, positions),) if counted else ()
        return _Node(outcome.next_state, used, node.moved + moved, node.prefix + keys)

    def _record(self, node: _Node, best: _Best) -> None:
        total = _Best(node.moved + best.loss, node.prefix + best.keys)
        if self.incumbent is None or total.rank() < self.incumbent.rank():
            self.incumbent = total

    def _hopeless(self, node: _Node, reach: int) -> bool:
        """No chain through a child of `node` can beat the incumbent (HLD 4.3 early stop)."""
        top = self.incumbent
        if not self.options.early_stop or top is None or node.moved + reach > top.loss:
            return False
        if node.moved + reach < top.loss:
            return True
        # Same loss at best: it needs at least this many counted steps in all.
        needed = self._needed(node, top.loss - node.moved)
        if needed is None:
            return True  # nothing can move the rest, so the loss cannot even tie
        steps = node.used + max(1, needed)
        if steps != len(top.keys):
            return steps > len(top.keys)
        return node.prefix > top.keys[: node.used]


def _trace(
    best: _Best, ctx: Ctx, config: ScanConfig
) -> tuple[tuple[str, ...], tuple[GateUse, ...]]:
    """Replay the chosen chain for its unblocked rules and gate uses (spec 3.7, F5.3).

    Gate uses come from `StepOutcome.gate_uses`, with `step_index` counting waits too. G1 has
    no step of its own when the attacker acts from the owner's device (D5.3 or D5.5). It is
    recorded once, at the first counted step, the first action that device makes. This
    choice is open for the user: it could also go on every step, or be left out.
    """
    state = start_state(config.start_hour, config.balance)
    unblocked: set[str] = set()
    gates: list[GateUse] = []
    for index, action in enumerate(best.chain):
        outcome = apply(state, action, ctx)
        if outcome.passed:
            unblocked.update(outcome.rules_unblocked)
        gates += [GateUse(index, p.gate, p.capability) for p in outcome.gate_uses]
        state = outcome.next_state
    gates += _owner_device(best.chain, ctx)
    ordered = tuple(sorted(gates, key=lambda g: (g.step_index, g.gate)))
    return tuple(sorted(unblocked, key=rule_code_key)), ordered


def _owner_device(chain: Steps, ctx: Ctx) -> list[GateUse]:
    """G1 passed by acting from the owner's device (D5.3 or D5.5), at the first counted step."""
    counted = [i for i, a in enumerate(chain) if counts_as_step(a)]
    owner = pass_gate(Gate.NEW_DEVICE, ctx.capabilities, False)
    if not counted or owner is None:
        return []
    return [GateUse(counted[0], owner.gate, owner.capability)]


def _search(ctx: Ctx, config: ScanConfig, options: _Options) -> SearchResult:
    root = _Node(start_state(config.start_hour, config.balance), 0, 0, ())
    best, _ = _Search(ctx, config, options).solve(root)
    unblocked, gates = _trace(best, ctx, config)
    return SearchResult(best.loss, best.chain, unblocked, gates)


def search(
    rules: ConcreteRuleSet, capabilities: frozenset[Capability], config: ScanConfig
) -> SearchResult:
    return _search(Ctx(rules, capabilities, config.money_step), config, _Options())
