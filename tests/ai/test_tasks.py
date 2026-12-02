"""Bộ kiểm sau của từng tác vụ AI (F4.2–F4.4, F8.1, F8.3; HLD 5.3, 5.4)."""

import json
from pathlib import Path

import pytest

from rulegap.ai.tasks.base import SchemaInvalid, json_schema
from rulegap.ai.tasks.extract_rules import ExtractionOutput
from rulegap.ai.tasks.find_ambiguities import AmbiguityInput, FindAmbiguities
from rulegap.ai.tasks.propose_patches import GapSummary, PatchInput, ProposePatches
from rulegap.domain.schema import AmbiguitySource, Dimension, RuleSetDoc

FIXTURE = Path(__file__).parents[1] / "fixtures" / "ruleset_50m.json"
DOC = RuleSetDoc.model_validate(json.loads(FIXTURE.read_text(encoding="utf-8")))
TEXT = DOC.source_text
AMB = AmbiguityInput(TEXT, DOC.rules)
PATCH_IN = PatchInput(TEXT, DOC.rules, (GapSummary(3, 50_000_000, (("R3", "CD2", "any"),)),))


def amb(*points) -> str:
    return json.dumps({"points": list(points)}, ensure_ascii=False)


def point(code="R1", dim="CD1", quote="trong 24 giờ", note="n") -> dict:
    return {"rule_code": code, "dimension": dim, "quote": quote, "note": note}


def test_schema_sent_to_provider_has_no_refs_and_requires_every_field():
    schema = json_schema(ExtractionOutput)
    text = json.dumps(schema)
    assert "$ref" not in text and "$defs" not in text
    rule = schema["properties"]["rules"]["items"]
    assert set(rule["required"]) == set(rule["properties"])


# --- T3b --------------------------------------------------------------------------------


def test_f4_2_valid_ai_point_gets_every_reading_selected():
    found = FindAmbiguities().parse(amb(point()), AMB)
    (p,) = found.points
    assert p.dimension == Dimension.CD1
    assert p.selected == ("per_tx", "per_recipient", "all_new")
    assert p.sources == frozenset({AmbiguitySource.AI})


def test_f4_2_point_without_source_quote_is_dropped():
    found = FindAmbiguities().parse(amb(point(quote="câu không có trong văn bản")), AMB)
    assert (found.points, found.dropped) == ((), 1)


def test_hld_5_3_dimension_not_valid_for_rule_type_is_dropped():
    found = FindAmbiguities().parse(amb(point(code="R3", dim="CD1")), AMB)
    assert (found.points, found.dropped) == ((), 1)


def test_f4_3_other_dimension_goes_to_out_of_model():
    found = FindAmbiguities().parse(amb(point(dim="other", note="giờ trong ngày")), AMB)
    assert found.points == ()
    assert [(o.quote, o.note) for o in found.out_of_model] == [("trong 24 giờ", "giờ trong ngày")]


def test_same_rule_and_dimension_is_reported_once():
    found = FindAmbiguities().parse(amb(point(), point(quote="dưới 10 triệu đồng")), AMB)
    assert len(found.points) == 1


def test_unreadable_ambiguity_output_is_schema_error():
    with pytest.raises(SchemaInvalid):
        FindAmbiguities().parse("[]", AMB)


# --- T10 --------------------------------------------------------------------------------


def nq_patch(
    code="R3", known_def="same_size", op="modify", sentence="Người nhận quen là ..."
) -> dict:
    rule = dict.fromkeys(
        [
            "amount",
            "comparison",
            "scope",
            "window_hours",
            "window_kind",
            "channels",
            "applies_to",
            "max_limit",
            "mode",
            "delay_hours",
            "trigger",
            "hours",
            "cap",
            "condition",
            "threshold",
            "methods",
        ]
    )
    rule |= {"code": code, "type": "NQ", "known_def": known_def}
    return {"sentence_vi": sentence, "targets": [3, 99], "changes": [{"op": op, "rule": rule}]}


def patches(*items) -> str:
    return json.dumps({"patches": list(items)}, ensure_ascii=False)


def test_f8_1_valid_patch_is_kept_with_known_targets_only():
    result = ProposePatches().parse(patches(nq_patch()), PATCH_IN)
    (p,) = result.patches
    assert p.targets == (3,)
    assert p.changes[0].rule.quote == "Người nhận quen là ..."
    assert p.changes[0].rule.origin == "patch"


def test_hld_5_4_patch_on_missing_rule_is_rejected():
    result = ProposePatches().parse(patches(nq_patch(code="R9")), PATCH_IN)
    assert (result.patches, result.rejected) == ((), 1)


def test_f8_3_patch_with_unclear_value_is_rejected():
    result = ProposePatches().parse(patches(nq_patch(known_def="unclear"), nq_patch()), PATCH_IN)
    assert (len(result.patches), result.rejected) == (1, 1)


def test_added_rule_gets_next_code():
    result = ProposePatches().parse(patches(nq_patch(code=None, op="add")), PATCH_IN)
    assert result.patches[0].changes[0].rule.code == "R4"


def test_f8_1_at_most_three_patches():
    result = ProposePatches().parse(patches(*[nq_patch() for _ in range(5)]), PATCH_IN)
    assert len(result.patches) == 3
