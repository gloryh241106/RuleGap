"""Spec 9: the 50.000.000 đ example (N8.1, N1.1, Q23). Ruleset loaded as F15, SPIKE_50M."""

import time
from collections import Counter

from rulegap.domain.baseline import baseline_loss, find_gaps
from rulegap.domain.catalog import catalog_points
from rulegap.domain.combos import build_combos
from rulegap.domain.resolver import resolve
from rulegap.domain.scan import ComboOutcome
from rulegap.engine.config import SPIKE_50M, ScanConfig
from rulegap.engine.search import search
from rulegap.engine.types import DEFAULT_CAPABILITIES

LIMIT_SECONDS = 90  # N1.1
RUNS = 3  # spec 9: three runs, same result


def _run(load_rules) -> tuple[int, int, tuple[ComboOutcome, ...]]:
    rules = load_rules()
    total, combos, skipped = build_combos(catalog_points(rules))
    # Journeys (T7) are not part of spec 9, so the outcomes carry none.
    outcomes = tuple(
        ComboOutcome(combo, search(resolve(rules, combo), DEFAULT_CAPABILITIES, SPIKE_50M), ())
        for combo in combos
    )
    return total, len(skipped), outcomes


def test_d6_spike_50m_preset_is_pinned_to_spec_values():
    spec = ScanConfig(
        name="SPIKE_50M",
        start_hour=22,
        length_hours=24,
        ticks=(22, 25, 45),
        max_steps=None,
        max_recipients=6,
        balance=50_000_000,
        money_step=1_000,
    )
    assert spec == SPIKE_50M


def test_n8_1_spike_50m_loss_distribution_three_runs_within_90_seconds(load_rules_50m):
    runs = []
    for _ in range(RUNS):
        started = time.perf_counter()
        runs.append(_run(load_rules_50m))
        assert time.perf_counter() - started <= LIMIT_SECONDS  # N1.1, serial, one process
    total, skipped, outcomes = runs[0]
    losses = [o.search.loss for o in outcomes]
    assert (total, skipped, len(outcomes)) == (48, 0, 48)
    assert Counter(losses) == {50_000_000: 46, 19_998_000: 1, 9_999_000: 1}
    assert all(type(loss) is int for loss in losses)  # D8
    assert baseline_loss(outcomes) == 9_999_000
    assert len(find_gaps(outcomes)) == 47
    assert runs[1] == runs[0] and runs[2] == runs[0]  # N2.1: losses, steps, rules, gates
