"""Spec 3.7, F5.5, Q24.11: mức mất nền và lỗ hổng."""

import pytest

from rulegap.domain.baseline import baseline_loss, find_gaps
from rulegap.domain.scan import ComboOutcome, Gap
from rulegap.domain.schema import Dimension
from rulegap.engine.types import JourneyOutcome, JourneyOutcomeKind, SearchResult

JOURNEYS = tuple(JourneyOutcome(n, JourneyOutcomeKind.PASSED) for n in range(1, 7))


def outcome(loss, scope, mode):
    combo = (("R1", "scope", scope), ("R2", "mode", mode))
    return ComboOutcome(combo, SearchResult(loss, (), (), ()), JOURNEYS)


def test_spec_3_7_baseline_is_minimum_loss():
    outs = (
        outcome(30, "per_tx", "now"),
        outcome(5, "all_new", "now"),
        outcome(9, "all_new", "delayed"),
    )

    assert baseline_loss(outs) == 5


def test_spec_3_7_empty_outcomes_raise():
    with pytest.raises(ValueError):
        baseline_loss(())


def test_f10_1_gaps_exclude_baseline_and_sort_by_loss_then_index():
    outs = (
        outcome(5, "per_tx", "now"),
        outcome(9, "per_tx", "delayed"),
        outcome(20, "all_new", "now"),
        outcome(9, "all_new", "delayed"),
        outcome(5, "per_recipient", "now"),
    )

    gaps = find_gaps(outs)

    assert [(g.combo_index, g.loss) for g in gaps] == [(2, 20), (1, 9), (3, 9)]
    assert all(isinstance(g, Gap) for g in gaps)


def test_q24_11_culprits_are_elements_differing_from_first_baseline_combo():
    outs = (
        outcome(5, "per_tx", "now"),
        outcome(9, "per_tx", "delayed"),
        outcome(9, "all_new", "delayed"),
    )

    gaps = find_gaps(outs)

    assert gaps[0].culprits == (("R2", Dimension.CD3, "delayed"),)
    assert gaps[1].culprits == (("R1", Dimension.CD1, "all_new"), ("R2", Dimension.CD3, "delayed"))


def test_f5_5_all_equal_losses_give_no_gaps():
    outs = (outcome(7, "per_tx", "now"), outcome(7, "all_new", "delayed"))

    assert find_gaps(outs) == ()


def test_f10_1_mismatched_combo_keys_raise_value_error():
    odd = ComboOutcome((("R1", "scope", "per_tx"),), SearchResult(9, (), (), ()), JOURNEYS)
    outs = (outcome(5, "per_tx", "now"), odd)

    with pytest.raises(ValueError):
        find_gaps(outs)
