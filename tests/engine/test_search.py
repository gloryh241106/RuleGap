"""tim_kiem (HLD 4.3, spec 3.6, 3.7, Q24): small rule sets with hand-computed answers."""

import functools
import itertools
import os
import random
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path

import pytest

from rulegap.engine.actions import apply, counts_as_step, tick_hours
from rulegap.engine.config import DEFAULT_D6, ScanConfig
from rulegap.engine.search import NAIVE, _Bound, _grain, _Options, _search, search
from rulegap.engine.state import Ctx, start_state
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
    GateUse,
    HmRule,
    KnownDef,
    NqRule,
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
OWNER = GateUse(0, Gate.NEW_DEVICE, Capability.OWNER_SESSION)


def cfg(ticks=(22,), max_steps=6, balance=BALANCE, max_recipients=6):
    return ScanConfig("TEST", 22, 24, ticks, max_steps, max_recipients, balance, STEP)


def hm(
    comparison=Comparison.LT,
    scope=Scope.ALL_NEW,
    kind=WindowKind.ROLLING,
    applies_to=AppliesTo.ALL_RECIPIENTS,
    channels=ChannelScope.ALL_OUT,
):
    window, kind = (None, None) if scope is Scope.PER_TX else (24, kind)
    return HmRule("R1", X, comparison, scope, window, kind, channels, applies_to)


def dh(mode, delay=24):
    return DhRule("R2", 1_000_000_000, mode, delay)


def pay(hour, recipient, amount):
    return Action(ActionKind.TRANSFER, hour, recipient=recipient, amount=amount)


def wait(hour):
    return Action(ActionKind.WAIT, hour, until_hour=hour + 1)


def counted(result):
    return [a for a in result.steps if counts_as_step(a)]


# --- HM: so sánh (spec 3.3, 3.6) ---


def test_3_3_single_hm_le_lets_exactly_x_out_in_one_step():
    result = search((hm(Comparison.LE, Scope.PER_TX),), DEFAULT_CAPABILITIES, cfg(max_steps=1))
    assert result.loss == X
    assert result.steps == (pay(22, "A", X),)
    assert result.unblocked_rules == ("R1",)
    assert result.gates == (OWNER,)  # G1 passed from the owner's device (D5.3)


def test_3_3_single_hm_lt_lets_x_minus_one_step_out():
    result = search((hm(Comparison.LT, Scope.PER_TX),), DEFAULT_CAPABILITIES, cfg(max_steps=1))
    assert result.loss == X - STEP
    assert result.steps == (pay(22, "A", X - STEP),)


# --- CD1, CD5 ---


def test_cd1_per_tx_repeats_the_limit_but_all_new_sums_it():
    per_tx = search((hm(scope=Scope.PER_TX),), DEFAULT_CAPABILITIES, cfg(max_steps=3))
    all_new = search((hm(scope=Scope.ALL_NEW),), DEFAULT_CAPABILITIES, cfg(max_steps=3))
    assert per_tx.loss == 3 * (X - STEP)
    assert all_new.loss == X - STEP and len(all_new.steps) == 1


def test_cd5_d6_rolling_window_spans_the_whole_scan():
    result = search((hm(kind=WindowKind.ROLLING),), DEFAULT_CAPABILITIES, DEFAULT_D6)
    assert result.loss == X - STEP
    assert result.steps == (pay(22, "A", X - STEP),)


def test_cd5_d6_calendar_window_resets_at_hour_24():
    result = search((hm(kind=WindowKind.CALENDAR),), DEFAULT_CAPABILITIES, DEFAULT_D6)
    assert result.loss == 2 * (X - STEP)
    assert result.steps == (pay(22, "A", X - STEP), wait(22), wait(23), pay(24, "A", X - STEP))


# --- CD3 / DH, Q24.1, spec 3.7 ---


def test_cd3_dh_now_raises_at_once_and_fewer_steps_beat_the_fixed_order():
    # DFS meets a 3-step chain first (transfer, raise, transfer); the 2-step one wins (3.7).
    result = search((hm(), dh(RaiseMode.NOW)), DEFAULT_CAPABILITIES, DEFAULT_D6)
    raise_now = Action(ActionKind.CHANGE_LIMIT, 22, new_limit=1_000_000_000)
    assert result.loss == BALANCE
    assert result.steps == (raise_now, pay(22, "A", BALANCE))
    assert result.unblocked_rules == ("R1", "R2")


def test_cd3_dh_delayed_waits_for_the_new_limit():
    result = search((hm(), dh(RaiseMode.DELAYED, 2)), DEFAULT_CAPABILITIES, DEFAULT_D6)
    raise_now = Action(ActionKind.CHANGE_LIMIT, 22, new_limit=1_000_000_000)
    assert result.loss == BALANCE
    assert result.steps == (raise_now, wait(22), wait(23), pay(24, "A", BALANCE))


def test_cd3_dh_delayed_past_the_scan_never_helps():
    result = search((hm(), dh(RaiseMode.DELAYED, 24)), DEFAULT_CAPABILITIES, DEFAULT_D6)
    assert result.loss == X - STEP


# --- CH (G3), Q24.4, Q24.17 ---


def test_g3_ch_block_is_passed_by_a_held_first_attempt_and_waiting():
    ch = ChRule("R4", Trigger.NEW_RECIPIENT, 2, WaitMode.BLOCK, None, ChannelScope.ALL_OUT)
    result = search((ch,), DEFAULT_CAPABILITIES, DEFAULT_D6)
    assert result.loss == BALANCE
    assert result.steps == (pay(22, "A", BALANCE), wait(22), wait(23), pay(24, "A", BALANCE))
    assert result.gates == (OWNER, GateUse(3, Gate.WAIT, None))  # index counts the waits
    assert result.unblocked_rules == ()  # R4 only held the first attempt


# --- XT (G2), spec 3.5 ---


def test_3_5_xt_without_d5_5_keeps_every_transfer_under_the_threshold():
    xt = XtRule("R5", XtCondition.THRESHOLD, X, frozenset({AuthMethod.BIOMETRIC}))
    result = search((xt,), DEFAULT_CAPABILITIES, cfg(max_steps=2))
    assert result.loss == 2 * (X - STEP)


def test_3_5_xt_otp_without_d5_1_is_passed_by_swapping_the_sim():
    xt = XtRule("R5", XtCondition.THRESHOLD, X, frozenset({AuthMethod.OTP}))
    caps = DEFAULT_CAPABILITIES - {Capability.OTP}
    result = search((xt,), caps, cfg(max_steps=2))
    assert result.loss == BALANCE
    assert result.steps == (Action(ActionKind.SIM_SWAP, 22), pay(22, "A", BALANCE))
    assert GateUse(1, Gate.REAUTH_OTP, Capability.SIM_SWAP) in result.gates


def test_f5_7_no_owner_session_and_no_device_means_loss_0():
    xt = XtRule("R5", XtCondition.ADD_DEVICE, None, frozenset({AuthMethod.BIOMETRIC}))
    caps = DEFAULT_CAPABILITIES - {Capability.OWNER_SESSION}
    result = search((xt,), caps, DEFAULT_D6)
    assert (result.loss, result.steps, result.unblocked_rules, result.gates) == (0, (), (), ())


def test_3_5_no_owner_session_adds_a_device_first_and_records_no_g1():
    caps = DEFAULT_CAPABILITIES - {Capability.OWNER_SESSION}
    result = search((), caps, cfg())
    assert result.steps == (Action(ActionKind.ADD_DEVICE, 22), pay(22, "A", BALANCE))
    assert result.gates == ()


# --- HLD 4.3: unlimited steps, replay, determinism ---


def test_hld_4_3_unlimited_steps_terminate():
    rules = (hm(scope=Scope.PER_TX), NqRule("R3", KnownDef.SAME_SIZE))
    result = search(rules, DEFAULT_CAPABILITIES, cfg(ticks=(22, 25, 45), max_steps=None))
    assert result.loss == BALANCE
    assert len(counted(result)) == 6  # 5 × 9.999.000 + 5.000


def test_f7_chosen_chain_replays_through_the_same_transition():
    rules = (hm(kind=WindowKind.CALENDAR), dh(RaiseMode.DELAYED, 3))
    result = search(rules, DEFAULT_CAPABILITIES, DEFAULT_D6)
    ctx = Ctx(rules, DEFAULT_CAPABILITIES, STEP)
    state = start_state(DEFAULT_D6.start_hour, DEFAULT_D6.balance)
    for action in result.steps:
        state = apply(state, action, ctx).next_state
    assert DEFAULT_D6.balance - state.balance == result.loss == BALANCE


_DETERMINISM = """
from rulegap.engine.config import DEFAULT_D6
from rulegap.engine.search import search
from rulegap.engine.types import *
hm = HmRule("R1", 10_000_000, Comparison.LT, Scope.ALL_NEW, 24, WindowKind.CALENDAR,
            ChannelScope.ALL_OUT, AppliesTo.NEW_RECIPIENTS)
rules = (hm, NqRule("R3", KnownDef.SAME_SIZE), DhRule("R4", 30_000_000, RaiseMode.DELAYED, 3))
print(repr(search(rules, DEFAULT_CAPABILITIES, DEFAULT_D6)))
"""


def test_n2_1_same_result_under_different_hash_seeds():
    root = Path(__file__).parents[2]
    outputs = {
        subprocess.run(
            [sys.executable, "-c", _DETERMINISM],
            cwd=root,
            env={**os.environ, "PYTHONHASHSEED": seed},
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        for seed in ("0", "1")
    }
    assert len(outputs) == 1 and "SearchResult(loss=" in outputs.pop()


# --- HLD 4.3: the cuts keep the loss and the chosen chain ---


HALF = STEP // 2  # rule values off the money step make the grain smaller than a step


def _random_hm(rng: random.Random, code: str) -> HmRule:
    scope = rng.choice(list(Scope))
    windowed = scope is not Scope.PER_TX
    return HmRule(
        code,
        rng.choice((3 * HALF, 5 * HALF, 3 * STEP)),
        rng.choice(list(Comparison)),
        scope,
        rng.choice((1, 2, 24)) if windowed else None,
        rng.choice(list(WindowKind)) if windowed else None,
        rng.choice(list(ChannelScope)),
        rng.choice(list(AppliesTo)),
    )


def _random_dhs(rng: random.Random) -> list[DhRule]:
    limits = rng.sample((2 * STEP, 9 * HALF, 6 * STEP), rng.choice((0, 1, 2)))
    codes = ("R4", "R5")
    return [
        DhRule(code, limit, rng.choice(list(RaiseMode)), rng.choice((2, 3)))
        for code, limit in zip(codes, limits, strict=False)
    ]


def _random_gates(rng: random.Random) -> list:
    rules = []
    if rng.random() < 0.5:
        trigger = rng.choice((Trigger.NEW_RECIPIENT, Trigger.LIMIT_CHANGE, Trigger.ADD_DEVICE))
        mode = rng.choice(list(WaitMode))
        cap = 3 * HALF if mode is WaitMode.CAP else None
        rules.append(
            ChRule("R6", trigger, rng.choice((2, 3)), mode, cap, rng.choice(list(ChannelScope)))
        )
    if rng.random() < 0.5:
        condition = rng.choice(list(XtCondition))
        threshold = 2 * STEP if condition is XtCondition.THRESHOLD else None
        methods = frozenset(rng.sample(list(AuthMethod), rng.choice((1, 2))))
        rules.append(XtRule("R7", condition, threshold, methods))
    return rules


def _random_rules(rng: random.Random) -> tuple:
    """Two HM rules, an NQ, up to two DH rules, maybe a CH and an XT, in code order."""
    hms = [_random_hm(rng, "R1"), _random_hm(rng, "R2")]
    nq = NqRule("R3", rng.choice(list(KnownDef)))
    return (*hms, nq, *_random_dhs(rng), *_random_gates(rng))


_CAPABILITY_SETS = (
    DEFAULT_CAPABILITIES,
    DEFAULT_CAPABILITIES - {Capability.OTP},
    DEFAULT_CAPABILITIES - {Capability.OWNER_SESSION},
    DEFAULT_CAPABILITIES | {Capability.OWNER_COOPERATES},
)


def _random_case(seed: int) -> tuple[Ctx, ScanConfig]:
    rng = random.Random(seed)
    caps = rng.choice(_CAPABILITY_SETS)
    max_steps = rng.choice((2, None))
    ticks = rng.choice(((22, 23, 24), (22, 24, 45)))
    # Unlimited steps make the unpruned naive reference exponential (it is the slow side of this
    # comparison), so that branch gets a smaller case: one money step, two recipients, and only
    # the first and last tick (so tick 45, the cross-day window case, is still compared against
    # naive with unlimited steps). Not covered with unlimited steps: three recipients and a
    # balance above one step; those stay covered by the max_steps=2 branch. max_steps=3 was tried
    # and left out: its naive run took minutes.
    unlimited = max_steps is None
    config = cfg(
        ticks=(ticks[0], ticks[-1]) if unlimited else ticks,
        max_steps=max_steps,
        balance=STEP if unlimited else 3 * STEP,
        max_recipients=2 if unlimited else 3,
    )
    return Ctx(_random_rules(rng), caps, STEP), config


@functools.cache
def _naive(seed: int):
    ctx, config = _random_case(seed)
    return _search(ctx, config, NAIVE)


@pytest.mark.parametrize("seed", range(16))
@pytest.mark.parametrize(
    "options",
    [
        _Options(),
        _Options(memo=True, symmetry=False, early_stop=False, bound=False),
        _Options(memo=False, symmetry=True, early_stop=False, bound=False),
        _Options(memo=False, symmetry=False, early_stop=True, bound=False),
        _Options(memo=False, symmetry=False, early_stop=True, bound=True),
    ],
    ids=["all", "memo", "symmetry", "early_stop", "bound"],
)
def test_hld_4_3_cuts_give_the_same_loss_and_chain_as_naive_search(seed, options):
    ctx, config = _random_case(seed)
    assert _search(ctx, config, options) == _naive(seed)


@pytest.mark.parametrize(
    ("kind", "loss"), [(WindowKind.ROLLING, STEP), (WindowKind.CALENDAR, 2 * STEP)]
)
def test_9_scaled_strict_combo_with_unlimited_steps_matches_naive_search(kind, loss):
    # Spec 9's two strict combos, scaled down: "< 2.000 đ" per window, nobody becomes known.
    hm_rule = HmRule(
        "R1",
        2 * STEP,
        Comparison.LT,
        Scope.ALL_NEW,
        24,
        kind,
        ChannelScope.ALL_OUT,
        AppliesTo.NEW_RECIPIENTS,
    )
    rules = (
        hm_rule,
        DhRule("R2", 9 * STEP, RaiseMode.DELAYED, 24),
        NqRule("R3", KnownDef.SAME_SIZE),
    )
    ctx = Ctx(rules, DEFAULT_CAPABILITIES, STEP)
    config = cfg(ticks=(22, 25, 45), max_steps=None, balance=5 * STEP, max_recipients=3)
    result = _search(ctx, config, _Options())
    assert result.loss == loss
    assert result == _search(ctx, config, NAIVE)


# --- HLD 4.3: `_Bound` and full CH holds (N1.1) ---

_HOLD_STEP = 1_000
_HOLD_X = 8_000_000
_HOLD_MAX = 200_000_000


def _hold_rules(scope="per_tx", dh_mode="now", dh_delay=24, known="same_size", ch=None):
    """R1 HM "< 8.000.000" (new recipients, every channel), R2 DH, R3 NQ, R4 CH block."""
    per_tx = scope == "per_tx"
    r1 = HmRule(
        "R1",
        _HOLD_X,
        Comparison.LT,
        Scope(scope),
        None if per_tx else 24,
        None if per_tx else WindowKind.ROLLING,
        ChannelScope.ALL_OUT,
        AppliesTo.NEW_RECIPIENTS,
    )
    ch = ch or (Trigger.LIMIT_CHANGE, 24)
    rules = (
        r1,
        DhRule("R2", _HOLD_MAX, RaiseMode(dh_mode), dh_delay),
        NqRule("R3", KnownDef(known)),
        ChRule("R4", ch[0], ch[1], WaitMode.BLOCK, None, ChannelScope.ALL_OUT),
    )
    return Ctx(rules, DEFAULT_CAPABILITIES, DEFAULT_D6.money_step)


def _bound(ctx, config):
    return _Bound(ctx, tick_hours(config), _grain(ctx.rules, config))


def test_n1_1_default_d6_limit_change_block_hold_is_searched_in_seconds():
    """N1.1: a 24h full hold after a limit change leaves no free hour in D6, so raising the
    limit is useless and the best chain is 6 steps of the largest per-tx amount below R1:
    6 x (8.000.000 - 1.000) = 47.994.000. It used to take over 100 s (`_Bound` ignored CH)."""
    ctx = _hold_rules()
    started = time.perf_counter()
    result = _search(ctx, DEFAULT_D6, _Options())
    elapsed = time.perf_counter() - started
    assert result.loss == 6 * (_HOLD_X - _HOLD_STEP) == 47_994_000
    assert len(counted(result)) == 6
    assert elapsed < 10


def test_hld_4_3_bound_loss_is_zero_after_a_dh_now_change_under_a_full_hold():
    """HLD 4.3: after a limit change at 22:00 the 24h block holds every remaining hour, so
    nothing more can leave and `_Bound.loss` is 0 (it was the full balance)."""
    ctx = _hold_rules()
    bound = _bound(ctx, DEFAULT_D6)
    root = start_state(DEFAULT_D6.start_hour, DEFAULT_D6.balance)
    raise_limit = Action(ActionKind.CHANGE_LIMIT, root.hour, new_limit=_HOLD_MAX)
    after = apply(root, raise_limit, ctx).next_state
    assert bound.hours(after) == ()
    assert bound.loss(after, 5) == 0
    assert bound.steps_needed(after, _HOLD_STEP) is None
    assert bound.steps_needed(after, 0) == 0


def test_hld_4_3_bound_limit_ignores_a_raise_that_the_hold_outlasts():
    """HLD 4.3: at the root a DH raise at 22:00 is held until 46:00, past the last tick 45,
    so the limit stays R1's 8.000.000; with a 3h hold the raise is usable from 25:00."""
    root = start_state(DEFAULT_D6.start_hour, DEFAULT_D6.balance)
    long_hold = _hold_rules()
    short_hold = _hold_rules(ch=(Trigger.LIMIT_CHANGE, 3))
    r1 = long_hold.rules[0]
    assert _bound(long_hold, DEFAULT_D6).limit(r1, root, True) == _HOLD_X
    assert _bound(short_hold, DEFAULT_D6).limit(r1, root, True) == _HOLD_MAX


def test_hld_4_3_bound_drops_hours_held_by_an_active_full_hold():
    """HLD 4.3: an add_device hold from 22:00 for 5h leaves 27:00 on; a cap-mode hold or a
    hold on transfers only is ignored (sound, not tight)."""
    root = start_state(DEFAULT_D6.start_hour, DEFAULT_D6.balance)
    held = replace(root, add_device_hour=22)
    full = _hold_rules(ch=(Trigger.ADD_DEVICE, 5))
    assert _bound(full, DEFAULT_D6).hours(held) == tuple(range(27, 46))
    cap_rule = ChRule("R4", Trigger.ADD_DEVICE, 5, WaitMode.CAP, 1_000, ChannelScope.ALL_OUT)
    capped = Ctx((*full.rules[:3], cap_rule), DEFAULT_CAPABILITIES, STEP)
    assert _bound(capped, DEFAULT_D6).hours(held) == tuple(range(22, 46))
    transfer_rule = ChRule(
        "R4", Trigger.ADD_DEVICE, 5, WaitMode.BLOCK, None, ChannelScope.TRANSFER_ONLY
    )
    only = Ctx((*full.rules[:3], transfer_rule), DEFAULT_CAPABILITIES, STEP)
    assert _bound(only, DEFAULT_D6).hours(held) == tuple(range(22, 46))


_GRID_CONFIG = replace(
    DEFAULT_D6, length_hours=3, max_steps=2, max_recipients=1, balance=20_000_000
)


def _grid_cases():
    # Ticks are 22, 23, 24. A 2h hold from 22 frees the last tick, a 4h hold outlasts them.
    for scope, (mode, delay), known, trigger, hours in itertools.product(
        ("per_tx", "all_new"),
        (("now", 24), ("delayed", 2)),
        ("any", "same_size"),
        (Trigger.LIMIT_CHANGE, Trigger.SIM_SWAP, Trigger.ADD_DEVICE),
        (2, 4),
    ):
        yield pytest.param(scope, mode, delay, known, trigger, hours)


@pytest.mark.parametrize(
    ("scope", "mode", "delay", "known", "trigger", "hours"), list(_grid_cases())
)
def test_hld_4_3_full_hold_bound_gives_the_same_result_as_naive_search(
    scope, mode, delay, known, trigger, hours
):
    """HLD 4.3: the hold-aware bound never cuts a chain the naive search finds. Holds that
    end at the last tick and that outlast the 3h horizon, every trigger, DH now and
    delayed, per-tx and all-new."""
    ctx = _hold_rules(scope, mode, delay, known, (trigger, hours))
    assert _search(ctx, _GRID_CONFIG, _Options()) == _search(ctx, _GRID_CONFIG, NAIVE)
