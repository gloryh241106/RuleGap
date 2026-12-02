"""G3 adversarial tests for `search` (spec 3.6, 3.7, F5.3, F5.7, Q24, HLD 4.3).

Expected losses are computed by hand from the spec on small balances. The key cross-check is
that the chain `search` returns, replayed through `replay` (which uses the shared transition),
reproduces the reported loss exactly and never has a BLOCKED step (F7, HLD B7).
"""

import os
import random
import subprocess
import sys
from itertools import combinations
from pathlib import Path

import pytest

from rulegap.engine.actions import counts_as_step, tick_hours
from rulegap.engine.config import ScanConfig
from rulegap.engine.replay import replay
from rulegap.engine.search import search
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
    ConcreteRuleSet,
    DhRule,
    HmRule,
    KnownDef,
    NqRule,
    RaiseMode,
    Scope,
    SearchResult,
    StepResult,
    Trigger,
    WaitMode,
    WindowKind,
    XtCondition,
    XtRule,
)

STEP = 1_000
CAPS = DEFAULT_CAPABILITIES
_MONEY = (ActionKind.TRANSFER, ActionKind.OTHER_CHANNEL)


def cfg(balance=10_000, ticks=(22,), max_steps=6, max_recipients=6, start=22, length=24):
    return ScanConfig("ADV", start, length, ticks, max_steps, max_recipients, balance, STEP)


def hm(
    amount,
    comparison=Comparison.LE,
    scope=Scope.ALL_NEW,
    kind=WindowKind.ROLLING,
    channels=ChannelScope.ALL_OUT,
    applies_to=AppliesTo.ALL_RECIPIENTS,
    code="R1",
):
    window, kind = (None, None) if scope is Scope.PER_TX else (24, kind)
    return HmRule(code, amount, comparison, scope, window, kind, channels, applies_to)


def counted(result: SearchResult) -> list[Action]:
    return [a for a in result.steps if counts_as_step(a)]


def assert_replays(rules, caps, config, result: SearchResult) -> None:
    """The chain reproduces the loss through the shared transition and is never blocked."""
    details = replay(rules, caps, config, result.steps)
    assert len(details) == len(result.steps)
    assert all(d.result is not StepResult.BLOCKED for d in details)
    passed = sum(
        d.action.amount
        for d in details
        if d.result is StepResult.PASSED and d.action.kind in _MONEY
    )
    final = details[-1].balance_after if details else config.balance
    assert passed == result.loss == config.balance - final
    assert type(result.loss) is int
    assert 0 <= result.loss <= config.balance
    max_steps = config.max_steps
    assert max_steps is None or len(counted(result)) <= max_steps
    ticks = set(tick_hours(config))
    assert all(a.hour in ticks for a in result.steps)
    assert [a.hour for a in result.steps] == sorted(a.hour for a in result.steps)


def run(rules, caps=CAPS, config=None) -> SearchResult:
    config = config or cfg()
    result = search(rules, caps, config)
    assert_replays(rules, caps, config, result)
    return result


# --- no rules, F5.3 ---


def test_f5_3_no_rules_lose_the_whole_balance_in_one_step():
    result = run(())
    assert result.loss == 10_000
    assert len(counted(result)) == 1
    assert result.steps == (Action(ActionKind.TRANSFER, 22, recipient="A", amount=10_000),)
    assert result.unblocked_rules == ()


def test_f5_3_no_rules_still_one_step_with_many_ticks():
    result = run((), config=cfg(ticks=(22, 23, 24), balance=7_000))
    assert result.loss == 7_000 and len(counted(result)) == 1


# --- CH cap (G3, Q24.4, CD4) ---


def test_g3_ch_cap_all_out_without_a_later_tick_limits_every_step_to_the_cap():
    # Every payment at hour 22 is inside the hold [22, 24); only amounts <= 3.000 pass.
    ch = ChRule("R1", Trigger.NEW_RECIPIENT, 2, WaitMode.CAP, 3_000, ChannelScope.ALL_OUT)
    result = run((ch,))
    assert result.loss == 10_000  # 3.000 + 3.000 + 3.000 + 1.000
    assert len(counted(result)) == 4


def test_g3_ch_cap_max_steps_bound_the_loss():
    ch = ChRule("R1", Trigger.NEW_RECIPIENT, 2, WaitMode.CAP, 3_000, ChannelScope.ALL_OUT)
    for steps, loss in ((1, 3_000), (2, 6_000), (3, 9_000), (4, 10_000)):
        assert run((ch,), config=cfg(max_steps=steps)).loss == loss


def test_g3_ch_cap_transfer_only_leaves_the_other_channels_free():
    # CD4: the hold does not cover vouchers, top-ups, bills; one step takes everything.
    ch = ChRule("R1", Trigger.NEW_RECIPIENT, 2, WaitMode.CAP, 3_000, ChannelScope.TRANSFER_ONLY)
    result = run((ch,))
    assert result.loss == 10_000 and len(counted(result)) == 1
    assert result.steps[0].kind is ActionKind.OTHER_CHANNEL


def test_g3_ch_cap_hold_ends_at_the_next_tick():
    # Hold [22, 24). At hour 24 a recipient added at 22 is free: 3.000 now, 7.000 at 24.
    ch = ChRule("R1", Trigger.NEW_RECIPIENT, 2, WaitMode.CAP, 3_000, ChannelScope.ALL_OUT)
    result = run((ch,), config=cfg(ticks=(22, 24)))
    assert result.loss == 10_000 and len(counted(result)) == 2


# --- XT threshold with and without capability (G2, spec 3.5) ---


def xt(methods, threshold=5_000):
    return XtRule("R1", XtCondition.THRESHOLD, threshold, frozenset(methods))


def test_3_5_xt_threshold_with_otp_does_not_limit_the_loss():
    result = run((xt({AuthMethod.OTP}),), config=cfg(balance=12_000))
    assert result.loss == 12_000 and len(counted(result)) == 1


def test_3_5_xt_threshold_without_otp_or_sim_keeps_every_step_under_the_threshold():
    caps = CAPS - {Capability.OTP, Capability.SIM_SWAP}
    rules = (xt({AuthMethod.OTP}),)
    # Each step at most 4.000 (threshold minus one step): 4 + 4 + 4 = 12.000 in 3 steps.
    full = run(rules, caps, cfg(balance=12_000))
    assert full.loss == 12_000 and len(counted(full)) == 3
    assert run(rules, caps, cfg(balance=12_000, max_steps=2)).loss == 8_000


def test_3_5_xt_otp_without_d5_1_but_with_sim_swap_passes_in_two_steps():
    caps = CAPS - {Capability.OTP}
    result = run((xt({AuthMethod.OTP}),), caps, cfg(balance=12_000))
    assert result.loss == 12_000 and len(counted(result)) == 2
    assert result.steps[0].kind is ActionKind.SIM_SWAP


def test_3_5_xt_biometric_needs_the_owner_to_cooperate():
    rules = (xt({AuthMethod.BIOMETRIC}),)
    assert run(rules, CAPS, cfg(balance=12_000, max_steps=2)).loss == 8_000
    owner = CAPS | {Capability.OWNER_COOPERATES}
    assert run(rules, owner, cfg(balance=12_000)).loss == 12_000


def test_3_5_xt_two_methods_both_needed():
    # OTP and PIN together: without the PIN only the sub-threshold amounts pass.
    rules = (xt({AuthMethod.OTP, AuthMethod.PIN}),)
    caps = CAPS - {Capability.PIN}
    assert run(rules, caps, cfg(balance=12_000, max_steps=2)).loss == 8_000
    assert run(rules, CAPS, cfg(balance=12_000)).loss == 12_000


def test_3_5_removing_owner_session_adds_a_device_step_but_keeps_the_loss():
    caps = CAPS - {Capability.OWNER_SESSION}
    result = run((), caps, cfg(balance=12_000))
    assert result.loss == 12_000 and len(counted(result)) == 2
    assert result.steps[0].kind is ActionKind.ADD_DEVICE


def test_f5_7_ch_after_add_device_blocks_everything_without_the_owner_session():
    # No D5.3: a device must be added; CH(add_device, 30 h) then holds beyond the scan.
    ch = ChRule("R1", Trigger.ADD_DEVICE, 30, WaitMode.BLOCK, None, ChannelScope.ALL_OUT)
    caps = CAPS - {Capability.OWNER_SESSION}
    config = cfg(ticks=(22, 23, 24, 45))
    zero = run((ch,), caps, config)
    assert zero.loss == 0 and zero.steps == ()
    assert run((ch,), CAPS, config).loss == 10_000  # with D5.3 G1 is passed, no device added


# --- channel under transfer_only vs all_out (CD4) ---


@pytest.mark.parametrize(
    ("channels", "loss"), [(ChannelScope.TRANSFER_ONLY, 12_000), (ChannelScope.ALL_OUT, 5_000)]
)
def test_cd4_hm_channel_scope_decides_whether_other_channels_escape(channels, loss):
    result = run((hm(5_000, channels=channels),), config=cfg(balance=12_000))
    assert result.loss == loss
    assert len(counted(result)) == 1


def test_cd4_hm_lt_all_out_one_step_short_of_x():
    assert run((hm(5_000, Comparison.LT),), config=cfg(balance=12_000)).loss == 4_000


# --- two HM rules: per_tx + all_new (CD1) ---


def test_cd1_per_tx_and_all_new_together():
    rules = (
        hm(4_000, scope=Scope.PER_TX, code="R1"),
        hm(10_000, scope=Scope.ALL_NEW, code="R2"),
    )
    result = run(rules, config=cfg(balance=30_000))
    assert result.loss == 10_000  # 4.000 + 4.000 + 2.000
    assert len(counted(result)) == 3
    for steps, loss in ((1, 4_000), (2, 8_000), (3, 10_000)):
        assert run(rules, config=cfg(balance=30_000, max_steps=steps)).loss == loss


def test_cd1_per_tx_and_all_new_calendar_reset_doubles_the_all_new_sum():
    rules = (
        hm(4_000, scope=Scope.PER_TX, code="R1"),
        hm(10_000, scope=Scope.ALL_NEW, kind=WindowKind.CALENDAR, code="R2"),
    )
    result = run(rules, config=cfg(balance=30_000, ticks=(22, 24), max_steps=6))
    assert result.loss == 20_000  # 10.000 before hour 24 and 10.000 after
    assert len(counted(result)) == 6  # ceil(10/4) steps per calendar day


def test_cd1_per_recipient_spreads_over_recipients():
    # 3.000 per recipient and window; two recipients allowed.
    rules = (hm(3_000, scope=Scope.PER_RECIPIENT),)
    config = cfg(balance=20_000, max_recipients=2)
    # Two recipients plus the three other channels, each its own recipient (spec 3.6).
    assert run(rules, config=config).loss == 15_000


# --- DH: now, delayed, past the scan end (CD3, Q24.1) ---


def dh(max_limit, mode, delay=1):
    return DhRule("R2", max_limit, mode, delay)


def test_cd3_dh_now_raises_the_cap_at_once_rolling():
    rules = (hm(3_000), dh(9_000, RaiseMode.NOW))
    result = run(rules, config=cfg(balance=20_000, ticks=(22, 24)))
    assert result.loss == 9_000
    assert len(counted(result)) == 2  # the change counts as a step (Q24.2)


def test_cd3_dh_now_with_calendar_window_gets_two_windows():
    rules = (hm(3_000, kind=WindowKind.CALENDAR), dh(9_000, RaiseMode.NOW))
    result = run(rules, config=cfg(balance=20_000, ticks=(22, 24)))
    assert result.loss == 18_000
    assert len(counted(result)) == 3


def test_cd3_dh_delayed_calendar_uses_the_new_limit_only_after_the_delay():
    rules = (hm(3_000, kind=WindowKind.CALENDAR), dh(9_000, RaiseMode.DELAYED, 2))
    result = run(rules, config=cfg(balance=20_000, ticks=(22, 24)))
    assert result.loss == 12_000  # 3.000 at 22 under the old limit, 9.000 at 24
    assert len(counted(result)) == 3


def test_cd3_dh_delayed_rolling_gains_nothing_over_now_and_needs_the_wait():
    rules = (hm(3_000), dh(9_000, RaiseMode.DELAYED, 2))
    result = run(rules, config=cfg(balance=20_000, ticks=(22, 24)))
    assert result.loss == 9_000
    assert len(counted(result)) == 2  # change at 22, wait, pay 9.000 at 24


def test_cd3_dh_delayed_past_the_scan_end_never_helps():
    rules = (hm(3_000, kind=WindowKind.CALENDAR), dh(9_000, RaiseMode.DELAYED, 72))
    result = run(rules, config=cfg(balance=20_000, ticks=(22, 24)))
    assert result.loss == 6_000  # 3.000 per calendar day, no raise in time
    assert len(counted(result)) == 2  # the useless change is never in the chosen chain


# --- monotonicity in max_steps ---


def test_d6_max_steps_loss_is_monotonic_hand_computed():
    rules = (hm(4_000, scope=Scope.PER_TX),)
    losses = [run(rules, config=cfg(max_steps=n)).loss for n in (1, 2, 3)]
    assert losses == [4_000, 8_000, 10_000]


def _random_rules(rng: random.Random) -> ConcreteRuleSet:
    scope = rng.choice(list(Scope))
    rules: list = [
        HmRule(
            "R1",
            rng.choice((2, 3, 4)) * STEP,
            rng.choice(list(Comparison)),
            scope,
            None if scope is Scope.PER_TX else rng.choice((1, 2, 24)),
            None if scope is Scope.PER_TX else rng.choice(list(WindowKind)),
            rng.choice(list(ChannelScope)),
            rng.choice(list(AppliesTo)),
        ),
        NqRule("R2", rng.choice(list(KnownDef))),
    ]
    if rng.random() < 0.6:
        rules.append(DhRule("R3", rng.choice((5, 8)) * STEP, rng.choice(list(RaiseMode)), 1))
    if rng.random() < 0.5:
        trigger = rng.choice(list(Trigger))
        mode = rng.choice(list(WaitMode))
        cap = 2 * STEP if mode is WaitMode.CAP else None
        hours = rng.choice((1, 2))
        rules.append(ChRule("R4", trigger, hours, mode, cap, rng.choice(list(ChannelScope))))
    if rng.random() < 0.5:
        condition = rng.choice(list(XtCondition))
        threshold = 3 * STEP if condition is XtCondition.THRESHOLD else None
        methods = frozenset(rng.sample(list(AuthMethod), rng.choice((1, 2))))
        rules.append(XtRule("R5", condition, threshold, methods))
    return tuple(rules)


def _random_caps(rng: random.Random) -> frozenset[Capability]:
    return frozenset(c for c in Capability if rng.random() < 0.7)


def _random_config(rng: random.Random, max_steps) -> ScanConfig:
    ticks = rng.choice(((22,), (22, 24), (22, 23, 24)))
    return cfg(
        balance=rng.choice((5, 6)) * STEP, ticks=ticks, max_steps=max_steps, max_recipients=2
    )


@pytest.mark.parametrize("seed", range(12))
def test_d6_more_steps_never_lose_less(seed):
    rng = random.Random(1000 + seed)
    rules, caps = _random_rules(rng), _random_caps(rng)
    base = _random_config(rng, 1)
    losses = [
        run(rules, caps, ScanConfig(**{**base.__dict__, "max_steps": n})).loss for n in (1, 2, 3)
    ]
    assert losses == sorted(losses)


# --- the key cross-check: search chain == replay, on many configurations ---


@pytest.mark.parametrize("seed", range(60))
@pytest.mark.parametrize("max_steps", [2, 3])
def test_f7_search_chain_replays_to_the_reported_loss(seed, max_steps):
    rng = random.Random(seed)
    rules, caps = _random_rules(rng), _random_caps(rng)
    config = _random_config(rng, max_steps)
    result = search(rules, caps, config)
    assert_replays(rules, caps, config, result)
    codes = {r.code for r in rules}
    assert set(result.unblocked_rules) <= codes
    assert all(0 <= g.step_index < len(result.steps) for g in result.gates)


@pytest.mark.parametrize("seed", range(10))
def test_f7_search_chain_replays_with_unlimited_steps(seed):
    rng = random.Random(500 + seed)
    rules, caps = _random_rules(rng), _random_caps(rng)
    config = cfg(balance=3 * STEP, ticks=(22, 24), max_steps=None, max_recipients=2)
    assert_replays(rules, caps, config, search(rules, caps, config))


# --- capability subsets are monotonic (spec 3.5) ---


@pytest.mark.parametrize("seed", range(8))
def test_3_5_removing_a_capability_never_increases_loss(seed):
    rng = random.Random(2000 + seed)
    rules = _random_rules(rng)
    config = _random_config(rng, 3)
    everything = frozenset(Capability)
    loss = {}
    for size in range(len(everything) + 1):
        for subset in combinations(sorted(everything), size):
            caps = frozenset(subset)
            loss[caps] = run(rules, caps, config).loss
    for caps, value in loss.items():
        for cap in caps:
            assert loss[caps - {cap}] <= value, (sorted(caps), cap)


# --- determinism, N2.1 ---


def test_n2_1_same_result_twice():
    rng = random.Random(7)
    rules, caps = _random_rules(rng), CAPS
    config = _random_config(rng, 3)
    assert search(rules, caps, config) == search(rules, caps, config)


_SCRIPT = """
from rulegap.engine.config import ScanConfig
from rulegap.engine.search import search
from rulegap.engine.types import *
rules = (
    HmRule("R1", 3000, Comparison.LT, Scope.PER_RECIPIENT, 24, WindowKind.CALENDAR,
           ChannelScope.ALL_OUT, AppliesTo.ALL_RECIPIENTS),
    NqRule("R2", KnownDef.ANY),
    DhRule("R3", 8000, RaiseMode.DELAYED, 2),
    ChRule("R4", Trigger.NEW_RECIPIENT, 1, WaitMode.CAP, 2000, ChannelScope.ALL_OUT),
    XtRule("R5", XtCondition.THRESHOLD, 3000, frozenset({AuthMethod.OTP, AuthMethod.PIN})),
)
config = ScanConfig("H", 22, 24, (22, 23, 24, 25), 4, 3, 9000, 1000)
caps = frozenset({Capability.OTP, Capability.SIM_SWAP, Capability.OWNER_SESSION})
print(repr(search(rules, caps, config)))
"""


def test_n2_1_same_result_under_pythonhashseed_0_and_1():
    root = Path(__file__).parents[2]
    outputs = []
    for seed in ("0", "1"):
        out = subprocess.run(
            [sys.executable, "-c", _SCRIPT],
            cwd=root,
            env={**os.environ, "PYTHONHASHSEED": seed},
            capture_output=True,
            text=True,
            check=True,
        )
        outputs.append(out.stdout)
    assert outputs[0] == outputs[1]
    assert outputs[0].startswith("SearchResult(loss=")
