"""G4 adversarial (Tester): journeys D7 and replay against spec 3.8, F6, F7, Q24.9/10/13/17."""

import inspect
import os
import pickle
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from rulegap.engine.config import DEFAULT_D6
from rulegap.engine.replay import replay
from rulegap.engine.simulate import JOURNEYS, simulate
from rulegap.engine.types import (
    Action,
    ActionKind,
    AppliesTo,
    AuthMethod,
    Capability,
    ChannelScope,
    ChRule,
    Comparison,
    DhRule,
    HmRule,
    JourneyOutcomeKind,
    KnownDef,
    NqRule,
    RaiseMode,
    Scope,
    StepResult,
    Trigger,
    WaitMode,
    WindowKind,
    XtCondition,
    XtRule,
)

M = 1_000_000
P, H, B = JourneyOutcomeKind.PASSED, JourneyOutcomeKind.HELD, JourneyOutcomeKind.BLOCKED
ROOT = Path(__file__).resolve().parents[2]
TO = ChannelScope.TRANSFER_ONLY
CAPS = frozenset({Capability.OTP, Capability.PIN, Capability.OWNER_SESSION})


def sec9(scope, kind, channels, dh_mode, known):
    """Spec 9 rule set: R1 HM new recipients "<" X=10M 24h, R2 DH 1B 24h, R3 NQ."""
    window = None if scope is Scope.PER_TX else 24
    wk = None if scope is Scope.PER_TX else kind
    return (
        HmRule("R1", 10 * M, Comparison.LT, scope, window, wk, channels, AppliesTo.NEW_RECIPIENTS),
        DhRule("R2", 1000 * M, dh_mode, 24),
        NqRule("R3", known),
    )


def hm_rule(cap, cmp, scope, window, kind, applies, channels=TO):
    return HmRule("R1", cap, cmp, scope, window, kind, channels, applies)


def run_all(rules):
    return [simulate(rules, n) for n in range(1, 7)]


def triple(o):
    return (o.outcome, o.delay_hours, o.blocked_step)


PASS = (P, None, None)
ROLL, CAL = WindowKind.ROLLING, WindowKind.CALENDAR

# (rules, expected for J1..J6), hand-computed from spec 3.8 / 3.4 / Q24.x.
COMBOS = {
    "per_tx_now_any": (
        sec9(Scope.PER_TX, None, TO, RaiseMode.NOW, KnownDef.ANY),
        [PASS] * 6,
    ),
    # J1 raise lands 33 > 11; J4 NT new (5M < X), raise lands exactly 33 = deadline (Q24.9).
    "per_tx_delayed_same_size": (
        sec9(Scope.PER_TX, None, TO, RaiseMode.DELAYED, KnownDef.SAME_SIZE),
        [(B, None, 1), PASS, PASS, (H, 24, None), PASS, PASS],
    ),
    "all_new_rolling_all_out_delayed_any": (
        sec9(Scope.ALL_NEW, ROLL, ChannelScope.ALL_OUT, RaiseMode.DELAYED, KnownDef.ANY),
        [(B, None, 1), (B, None, 2), PASS, PASS, PASS, (H, 24, None)],
    ),
    "all_new_calendar_all_out_now_same_size": (
        sec9(Scope.ALL_NEW, CAL, ChannelScope.ALL_OUT, RaiseMode.NOW, KnownDef.SAME_SIZE),
        [PASS] * 6,
    ),
    "all_new_rolling_all_out_delayed_same_size": (
        sec9(Scope.ALL_NEW, ROLL, ChannelScope.ALL_OUT, RaiseMode.DELAYED, KnownDef.SAME_SIZE),
        [(B, None, 1), (B, None, 2), (H, 18, None), (H, 24, None), PASS, (H, 24, None)],
    ),
}


@pytest.mark.parametrize("name", sorted(COMBOS))
def test_3_8_f6_1_spec9_ruleset_hand_computed_outcomes(name):
    rules, expected = COMBOS[name]
    assert [triple(o) for o in run_all(rules)] == expected


def test_3_8_j1_20m_per_tx_lt10m_dh_delayed_24_blocked_and_dh_now_passes():
    delayed = sec9(Scope.PER_TX, None, TO, RaiseMode.DELAYED, KnownDef.ANY)
    now = sec9(Scope.PER_TX, None, TO, RaiseMode.NOW, KnownDef.ANY)
    assert triple(simulate(delayed, 1)) == (B, None, 1)
    assert triple(simulate(now, 1)) == PASS


def test_3_8_j4_cd2a_vs_cd2b_under_per_tx_cap_no_dh():
    # NT history 5M: (a) known, cap on new recipients does not apply; (b) 5M < X, new, blocked.
    base = (hm_rule(10 * M, Comparison.LE, Scope.PER_TX, None, None, AppliesTo.NEW_RECIPIENTS),)
    assert triple(simulate((*base, NqRule("R2", KnownDef.ANY)), 4)) == PASS
    assert triple(simulate((*base, NqRule("R2", KnownDef.SAME_SIZE)), 4)) == (B, None, 1)


@pytest.mark.parametrize("cap", [32 * M, 30 * M])
@pytest.mark.parametrize("scope", [Scope.ALL_NEW, Scope.PER_RECIPIENT])
def test_3_8_j4_history_5m_is_in_no_window_all_recipients_rolling(cap, scope):
    rule = hm_rule(cap, Comparison.LE, scope, 24, ROLL, AppliesTo.ALL_RECIPIENTS)
    # 5M history + 30M would be 35M > 32M if counted; it must not be.
    assert triple(simulate((rule,), 4)) == PASS


def test_3_8_j4_all_recipients_cap_29m_blocks_step_1():
    rule = hm_rule(29 * M, Comparison.LE, Scope.ALL_NEW, 24, ROLL, AppliesTo.ALL_RECIPIENTS)
    assert triple(simulate((rule,), 4)) == (B, None, 1)


def test_3_8_j2_step_numbering_is_one_based_second_step():
    rule = hm_rule(10 * M, Comparison.LE, Scope.ALL_NEW, 24, ROLL, AppliesTo.NEW_RECIPIENTS)
    assert triple(simulate((rule,), 2)) == (B, None, 2)


def test_q24_9_j2_deadline_is_hour_23_calendar_day_not_24():
    # Calendar window frees at hour 24 (day 2), one hour past the same-day deadline.
    rule = hm_rule(10 * M, Comparison.LE, Scope.ALL_NEW, 24, CAL, AppliesTo.NEW_RECIPIENTS)
    assert triple(simulate((rule,), 2)) == (B, None, 2)


def test_3_8_j5_ch_add_device_24h_held_24_and_25h_blocks_step_2():
    def rules(h):
        return (ChRule("R1", Trigger.ADD_DEVICE, h, WaitMode.BLOCK, None, TO),)

    assert triple(simulate(rules(24), 5)) == (H, 24, None)
    assert triple(simulate(rules(25), 5)) == (B, None, 2)


def test_q24_13_q24_17_new_recipient_hold_on_j4_nt_j3_and_j1():
    ch5 = (ChRule("R1", Trigger.NEW_RECIPIENT, 5, WaitMode.BLOCK, None, TO),)
    assert triple(simulate(ch5, 4)) == PASS  # NT pre-added (Q24.13)
    assert triple(simulate(ch5, 3)) == (H, 5, None)  # first leg held 5h, second at 15 is free
    assert triple(simulate(ch5, 1)) == (B, None, 1)  # held until 14 > deadline 11


def test_q24_10_customer_with_all_methods_passes_xt():
    xt = (XtRule("R1", XtCondition.THRESHOLD, 1 * M, frozenset(AuthMethod)),)
    assert run_all(xt) == run_all(())


def test_3_8_journeys_independent_of_scan_config_start_hour():
    assert DEFAULT_D6.start_hour == 22
    assert list(inspect.signature(simulate).parameters) == ["rules", "journey_no"]
    # DH delayed 24 landing at 9 + 24 = 33 (not 22 + 24) is exactly on the J4 deadline.
    rules, expected = COMBOS["per_tx_delayed_same_size"]
    assert triple(simulate(rules, 4)) == expected[3]


@pytest.mark.parametrize("name", sorted(COMBOS))
def test_3_8_outcome_fields_consistent_and_picklable(name):
    for no, o in enumerate(run_all(COMBOS[name][0]), start=1):
        assert o.journey_no == no
        assert (o.delay_hours is not None) == (o.outcome is H)
        assert (o.blocked_step is not None) == (o.outcome is B)
        if o.delay_hours is not None:
            assert o.delay_hours > 0
        if o.blocked_step is not None:
            assert 1 <= o.blocked_step <= len(JOURNEYS[no - 1].steps)
        assert pickle.loads(pickle.dumps(o)) == o


def _steps():
    t = ActionKind.TRANSFER
    return (
        Action(t, 22, recipient="A", amount=10 * M),
        Action(t, 22, recipient="B", amount=5 * M),
        Action(ActionKind.WAIT, 23, until_hour=30),
        Action(t, 30, recipient="A", amount=45 * M),
        Action(t, 30, recipient="C", amount=1 * M),
        Action(t, 31, recipient="D", amount=500 * M),
    )


@pytest.mark.parametrize("cap", [None, 8 * M])
def test_f7_1_replay_balance_never_negative_and_equals_initial_minus_passed(cap):
    rules = ()
    if cap:
        rules = (hm_rule(cap, Comparison.LE, Scope.PER_TX, None, None, AppliesTo.ALL_RECIPIENTS),)
    details = replay(rules, CAPS, DEFAULT_D6, _steps())
    assert len(details) == len(_steps())
    paid = sum(
        d.action.amount
        for d in details
        if d.result is StepResult.PASSED and d.action.amount is not None
    )
    assert all(d.balance_after >= 0 for d in details)
    assert details[-1].balance_after == DEFAULT_D6.balance - paid
    for d in details:
        if d.action.kind is ActionKind.WAIT:
            assert d.result is StepResult.WAIT


def test_f7_1_replay_over_balance_transfer_is_not_passed():
    step = Action(ActionKind.TRANSFER, 22, recipient="A", amount=500 * M)
    out = replay((), CAPS, DEFAULT_D6, (step,))
    assert out[0].result is not StepResult.PASSED
    assert out[0].balance_after == DEFAULT_D6.balance


def test_f7_2_outputs_picklable_and_config_balance_respected():
    a = replay((), CAPS, DEFAULT_D6, _steps())
    assert pickle.loads(pickle.dumps(a)) == a
    cfg = replace(DEFAULT_D6, balance=20 * M)
    assert replay((), CAPS, cfg, _steps())[0].balance_after == 10 * M


_SCRIPT = """
import sys
sys.path.insert(0, sys.argv[1])
from rulegap.engine.simulate import simulate
from rulegap.engine.replay import replay
from rulegap.engine.config import DEFAULT_D6
from rulegap.engine.types import *
out = []
for scope in Scope:
    for kd in KnownDef:
        for mode in RaiseMode:
            w = None if scope is Scope.PER_TX else 24
            k = None if scope is Scope.PER_TX else WindowKind.ROLLING
            rules = (
                HmRule("R1", 10_000_000, Comparison.LT, scope, w, k,
                       ChannelScope.ALL_OUT, AppliesTo.NEW_RECIPIENTS),
                DhRule("R2", 1_000_000_000, mode, 24),
                NqRule("R3", kd),
            )
            out.append([simulate(rules, n) for n in range(1, 7)])
            caps = frozenset({Capability.OTP, Capability.PIN, Capability.OWNER_SESSION})
            steps = (
                Action(ActionKind.TRANSFER, 22, recipient="A", amount=9_000_000),
                Action(ActionKind.TRANSFER, 23, recipient="B", amount=9_000_000),
            )
            out.append(replay(rules, caps, DEFAULT_D6, steps))
print(repr(out))
"""


def test_f7_2_deterministic_across_pythonhashseed():
    res = []
    for seed in ("0", "1"):
        env = {**os.environ, "PYTHONHASHSEED": seed}
        r = subprocess.run(
            [sys.executable, "-c", _SCRIPT, str(ROOT)],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        res.append(r.stdout)
    assert res[0] == res[1]
    assert len(res[0]) > 100
