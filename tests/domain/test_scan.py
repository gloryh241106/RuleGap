"""scan_combo và replay (F6.1, F7.1, F7.2; architecture 4.2, 7.5)."""

import pickle
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from rulegap.domain.baseline import baseline_loss, find_gaps
from rulegap.domain.catalog import catalog_points
from rulegap.domain.combos import build_combos
from rulegap.domain.scan import replay, scan_combo
from rulegap.engine.config import SPIKE_50M
from rulegap.engine.simulate import JOURNEYS
from rulegap.engine.types import DEFAULT_CAPABILITIES, StepResult


def _scan_all(rules):
    _, combos, _ = build_combos(catalog_points(rules))
    return tuple(scan_combo(rules, c, DEFAULT_CAPABILITIES, SPIKE_50M) for c in combos)


def test_n8_1_f6_1_scan_combo_reproduces_spec_9_distribution(rules_50m):
    outcomes = _scan_all(rules_50m)
    assert len(outcomes) == 48
    assert Counter(o.search.loss for o in outcomes) == {
        50_000_000: 46,
        19_998_000: 1,
        9_999_000: 1,
    }
    assert baseline_loss(outcomes) == 9_999_000
    assert len(find_gaps(outcomes)) == 47
    for o in outcomes:
        assert [j.journey_no for j in o.journeys] == [1, 2, 3, 4, 5, 6]


def test_arch_4_2_scan_combo_result_is_picklable(rules_50m):
    outcomes = _scan_all(rules_50m)
    assert pickle.loads(pickle.dumps(outcomes)) == outcomes


def test_arch_7_5_scan_combo_in_process_pool_equals_in_process(rules_50m):
    _, combos, _ = build_combos(catalog_points(rules_50m))
    picked = combos[:2]
    local = tuple(scan_combo(rules_50m, c, DEFAULT_CAPABILITIES, SPIKE_50M) for c in picked)
    with ProcessPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(scan_combo, rules_50m, c, DEFAULT_CAPABILITIES, SPIKE_50M) for c in picked
        ]
        remote = tuple(f.result() for f in futures)
    assert remote == local


def test_f7_1_replay_of_search_steps_reproduces_loss_without_blocked_step(rules_50m):
    _, combos, _ = build_combos(catalog_points(rules_50m))
    for combo in combos:
        outcome = scan_combo(rules_50m, combo, DEFAULT_CAPABILITIES, SPIKE_50M)
        details = replay(rules_50m, combo, DEFAULT_CAPABILITIES, SPIKE_50M, outcome.search.steps)
        assert all(d.result is not StepResult.BLOCKED for d in details)
        passed = sum(d.action.amount or 0 for d in details if d.result is StepResult.PASSED)
        assert passed == outcome.search.loss


def test_f7_2_two_scan_combo_runs_are_equal(rules_50m):
    assert _scan_all(rules_50m) == _scan_all(rules_50m)


def test_f6_1_scan_combo_journeys_follow_journey_table_order(rules_50m):
    """F6.1: journeys của scan_combo khớp bảng JOURNEYS, đúng thứ tự số hành trình."""
    _, combos, _ = build_combos(catalog_points(rules_50m))
    outcome = scan_combo(rules_50m, combos[0], DEFAULT_CAPABILITIES, SPIKE_50M)
    numbers = [j.number for j in JOURNEYS]
    assert numbers == [1, 2, 3, 4, 5, 6]
    assert [j.journey_no for j in outcome.journeys] == numbers
