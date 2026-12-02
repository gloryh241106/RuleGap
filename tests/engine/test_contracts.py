"""Hợp đồng kiểu của máy dò (CONVENTION 5.2)."""

import dataclasses
import pickle

import pytest

from rulegap.engine.config import DEFAULT_D6, SPIKE_50M
from rulegap.engine.types import (
    DEFAULT_CAPABILITIES,
    Action,
    ActionKind,
    Capability,
    JourneyOutcome,
    JourneyOutcomeKind,
    SearchResult,
)


def test_d6_default_preset():
    cfg = DEFAULT_D6
    assert (cfg.start_hour, cfg.length_hours, cfg.max_steps, cfg.max_recipients) == (22, 24, 6, 6)
    assert (cfg.balance, cfg.money_step) == (50_000_000, 1_000)


def test_spike_50m_preset_matches_spike_ticks():
    # spike: TIMES = (0, 3, 23) tính từ 22:00 ngày 1
    assert SPIKE_50M.ticks == (22, 25, 45)
    assert SPIKE_50M.max_steps is None
    assert all(22 <= t < 22 + 24 for t in SPIKE_50M.ticks)


def test_max_recipients_fallback_keeps_other_fields():
    five = dataclasses.replace(DEFAULT_D6, max_recipients=5)
    assert five.max_recipients == 5
    assert five.ticks == DEFAULT_D6.ticks


def test_d5_defaults_exclude_owner_cooperation():
    assert Capability.OWNER_COOPERATES not in DEFAULT_CAPABILITIES
    assert len(DEFAULT_CAPABILITIES) == 4


def test_results_are_frozen_and_picklable():
    result = SearchResult(
        loss=9_999_000,
        steps=(Action(ActionKind.TRANSFER, 22, recipient="A", amount=9_999_000),),
        unblocked_rules=("R1",),
        gates=(),
    )
    assert pickle.loads(pickle.dumps(result)) == result
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.loss = 0  # type: ignore[misc]
    held = JourneyOutcome(1, JourneyOutcomeKind.HELD, delay_hours=1)
    assert pickle.loads(pickle.dumps(held)) == held
