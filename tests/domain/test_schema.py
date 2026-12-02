"""Hợp đồng lược đồ bộ luật và chỗ mơ hồ (CONVENTION 5.2)."""

import json
import pickle
from pathlib import Path

import pytest
from pydantic import TypeAdapter, ValidationError

from rulegap.domain.schema import (
    DIMENSIONS,
    UNCLEAR,
    AmbiguityPoint,
    AmbiguitySource,
    Dimension,
    RuleDoc,
    RuleSetDoc,
)

FIXTURE = Path(__file__).parents[1] / "fixtures" / "ruleset_50m.json"
rule_adapter = TypeAdapter(RuleDoc)

HM_BASE = {
    "code": "R1",
    "type": "HM",
    "quote": "q",
    "amount": 5,
    "channels": "transfer_only",
    "applies_to": "new_recipients",
}


def load_fixture() -> RuleSetDoc:
    return RuleSetDoc.model_validate(json.loads(FIXTURE.read_text(encoding="utf-8")))


def test_spec9_fixture_matches_schema():
    ruleset = load_fixture()
    assert [r.code for r in ruleset.rules] == ["R1", "R2", "R3"]
    assert all(r.missing_fields() == () for r in ruleset.rules)


def test_spec9_fixture_has_one_unclear_field_per_dimension():
    ruleset = load_fixture()
    unclear = sorted(
        dim
        for rule in ruleset.rules
        for dim, (types, field, _) in DIMENSIONS.items()
        if rule.type in types and getattr(rule, field) == UNCLEAR
    )
    assert unclear == list(Dimension)


def test_ruleset_survives_pickle_for_process_pool():
    ruleset = load_fixture()
    assert pickle.loads(pickle.dumps(ruleset)) == ruleset


@pytest.mark.parametrize(
    "bad",
    [
        HM_BASE | {"amount": 0, "scope": "per_tx"},
        HM_BASE | {"scope": "per_tx", "window_hours": 24, "window_kind": "rolling"},
        HM_BASE | {"scope": "all_new"},
        HM_BASE | {"scope": "all_new", "window_kind": "rolling", "window_hours": 25},
        {
            "code": "R1",
            "type": "CH",
            "quote": "q",
            "trigger": "add_device",
            "hours": 24,
            "mode": "block",
            "cap": 1000,
            "channels": "all_out",
        },
        {
            "code": "R1",
            "type": "XT",
            "quote": "q",
            "condition": "new_device",
            "threshold": 5,
            "methods": ["otp"],
        },
        {"code": "R1", "type": "XT", "quote": "q", "condition": "new_device", "methods": []},
        {"code": "R1", "type": "NQ", "quote": "q", "known_def": "any", "name": "x"},
        {"code": "X1", "type": "NQ", "quote": "q", "known_def": "any"},
    ],
)
def test_f15_2_invalid_rule_is_rejected(bad):
    with pytest.raises(ValidationError):
        rule_adapter.validate_python(bad)


def test_duplicate_rule_codes_rejected():
    nq = {"code": "R1", "type": "NQ", "quote": "q", "known_def": "any"}
    with pytest.raises(ValidationError):
        RuleSetDoc.model_validate({"rules": [nq, nq]})


def test_missing_fields_reported_before_confirm():
    hm = rule_adapter.validate_python(HM_BASE | {"scope": "all_new", "window_kind": "rolling"})
    assert hm.missing_fields() == ("comparison", "window_hours")
    dh = rule_adapter.validate_python(
        {"code": "R2", "type": "DH", "quote": "q", "max_limit": 5, "mode": "unclear"}
    )
    assert dh.missing_fields() == ("delay_hours",)


def test_ambiguity_point_rejects_reading_of_other_dimension():
    with pytest.raises(ValidationError):
        AmbiguityPoint(
            rule_code="R1",
            dimension=Dimension.CD1,
            interpretations=("rolling",),
            selected=("rolling",),
            quote="q",
            sources=frozenset({AmbiguitySource.CATALOG}),
        )


def test_ambiguity_point_selected_must_be_subset():
    with pytest.raises(ValidationError):
        AmbiguityPoint(
            rule_code="R3",
            dimension=Dimension.CD2,
            interpretations=("any",),
            selected=("same_size",),
            quote="q",
            sources=frozenset({AmbiguitySource.AI}),
        )


def test_ambiguity_point_field_follows_dimension():
    point = AmbiguityPoint(
        rule_code="R1",
        dimension=Dimension.CD5,
        interpretations=("rolling", "calendar"),
        selected=("rolling", "calendar"),
        quote="q",
        sources=frozenset({AmbiguitySource.CATALOG, AmbiguitySource.AI}),
    )
    assert point.field == "window_kind"


def test_reading_counts_give_48_combos_for_spec9():
    assert [len(DIMENSIONS[d][2]) for d in Dimension] == [3, 2, 2, 2, 2]
