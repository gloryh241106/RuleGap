"""Bộ luật nháp và xác nhận (F2, F3, F8, F15; HLD 3.6, 5.2, 5.4)."""

import json
from pathlib import Path

import pytest

from rulegap.domain.confirm import NothingToRun, UnconfirmedRules, confirm
from rulegap.domain.draft import (
    NO_DEFINITION_QUOTE,
    SCHEMA_ERROR_REASON,
    DraftRule,
    ExtractedRule,
    IncompleteRule,
    InvalidFieldValue,
    Label,
    NotEditable,
    PatchChange,
    Unrepresentable,
    apply_patch,
    edit_rule,
    ensure_nq_rule,
    find_conflicts,
    from_extraction,
    from_rule_doc,
    next_code,
    patch_errors,
    set_status,
)
from rulegap.domain.schema import UNCLEAR, Origin, RuleSetDoc, RuleStatus
from rulegap.engine.types import RuleType

FIXTURE = Path(__file__).parents[1] / "fixtures" / "ruleset_50m.json"
TEXT = (
    "Chuyển tối đa 10 triệu mỗi ngày cho người nhận mới. "
    "Giao dịch tới người nhận mới phải dưới 5 triệu đồng trong 24 giờ trượt. "
    "Khách có thể nâng hạn mức tới 100 triệu sau 24 giờ."
)


def hm(**overrides) -> ExtractedRule:
    base = {
        "type": "HM",
        "quote": "Chuyển tối đa 10 triệu mỗi ngày cho người nhận mới.",
        "amount_text": "10 triệu",
        "comparison": "le",
        "comparison_quote": "tối đa",
        "scope": "all_new",
        "scope_quote": "cho người nhận mới",
        "window_hours": 24,
        "window_kind": "calendar",
        "window_kind_quote": "mỗi ngày",
        "channels": "transfer_only",
        "channels_quote": "Chuyển",
        "applies_to": "new_recipients",
    }
    return ExtractedRule.model_validate(base | overrides)


def fixture_rules() -> tuple[DraftRule, ...]:
    doc = RuleSetDoc.model_validate(json.loads(FIXTURE.read_text(encoding="utf-8")))
    return tuple(from_rule_doc(r) for r in doc.rules)


# --- T1: đầu ra AI → luật nháp -------------------------------------------------------------


def test_f2_1_valid_ai_rule_becomes_unconfirmed_ai_draft():
    rule = from_extraction(hm(), "R1", TEXT)
    assert isinstance(rule, DraftRule)
    assert rule.status == RuleStatus.UNCONFIRMED
    assert rule.label == Label.AI_SUGGESTED
    assert rule.values["amount"] == 10_000_000
    assert rule.evidence["amount"] == "10 triệu"
    assert rule.problems() == ()


def test_f2_6_invented_quote_becomes_schema_error_sentence():
    out = from_extraction(hm(quote="Chuyển tối đa 20 triệu."), "R1", TEXT)
    assert out == Unrepresentable(quote="Chuyển tối đa 20 triệu.", reason=SCHEMA_ERROR_REASON)


def test_f2_6_out_of_range_field_becomes_schema_error_sentence():
    out = from_extraction(hm(window_hours=48), "R1", TEXT)
    assert isinstance(out, Unrepresentable)


def test_f2_8_unreadable_amount_needs_input_and_blocks_confirm():
    rule = from_extraction(hm(amount_text="khoảng 10 triệu"), "R1", TEXT)
    assert rule.needs_input == ("amount",)
    assert rule.problems() == ("amount",)
    with pytest.raises(IncompleteRule):
        set_status(rule, RuleStatus.CONFIRMED)


def test_f2_12_comparison_without_its_own_quote_is_left_empty():
    rule = from_extraction(hm(comparison_quote=None), "R1", TEXT)
    assert rule.values["comparison"] is None
    assert rule.problems() == ("comparison",)


def test_hld_5_2_dimension_value_without_quote_falls_back_to_unclear():
    rule = from_extraction(hm(window_kind_quote="theo tuần"), "R1", TEXT)
    assert rule.values["window_kind"] == UNCLEAR
    assert "window_kind" not in rule.evidence


def test_per_tx_scope_clears_window_fields():
    rule = from_extraction(hm(scope="per_tx"), "R1", TEXT)
    assert rule.values["window_hours"] is None
    assert rule.values["window_kind"] is None
    assert rule.problems() == ()


# --- F3: sửa, bỏ, xác nhận ----------------------------------------------------------------


def test_f3_2_edit_marks_rule_as_manual():
    rule = from_extraction(hm(), "R1", TEXT)
    edited = edit_rule(rule, {"amount": "12.000.000", "scope": "unclear"})
    assert edited.values["amount"] == 12_000_000
    assert edited.values["scope"] == UNCLEAR
    assert edited.origin == Origin.MANUAL
    assert edited.label == Label.MANUAL_EDIT
    assert edited.ai_values == rule.ai_values


def test_f3_2_edit_with_same_values_keeps_ai_label():
    rule = from_extraction(hm(), "R1", TEXT)
    assert edit_rule(rule, {"amount": "10000000"}).label == Label.AI_SUGGESTED


def test_f3_2_filling_needed_amount_clears_needs_input():
    rule = from_extraction(hm(amount_text="vài triệu"), "R1", TEXT)
    assert edit_rule(rule, {"amount": "8000000"}).problems() == ()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("amount", "-5"),
        ("amount", "0"),
        ("amount", "1.000,5"),
        ("window_hours", "25"),
        ("window_hours", "0"),
        ("window_hours", "1.5"),
        ("scope", "weekly"),
    ],
)
def test_f3_3_invalid_value_is_rejected_with_field(field, value):
    rule = from_extraction(hm(), "R1", TEXT)
    with pytest.raises(InvalidFieldValue) as err:
        edit_rule(rule, {field: value})
    assert err.value.spec.name == field


def test_f3_2_confirmed_rule_cannot_be_edited():
    rule = set_status(from_extraction(hm(), "R1", TEXT), RuleStatus.CONFIRMED)
    with pytest.raises(NotEditable):
        edit_rule(rule, {"amount": "1"})


def test_f3_1_confirm_refuses_while_rules_unconfirmed():
    rules = fixture_rules()
    with pytest.raises(UnconfirmedRules) as err:
        confirm(rules)
    assert err.value.count == 3


def test_f3_4_dropped_rule_does_not_enter_version():
    r1, r2, r3 = fixture_rules()
    docs = confirm(
        [
            set_status(r1, RuleStatus.CONFIRMED),
            set_status(r2, RuleStatus.DROPPED),
            set_status(r3, RuleStatus.CONFIRMED),
        ]
    )
    assert [d.code for d in docs] == ["R1", "R3"]
    assert all(d.status == RuleStatus.CONFIRMED for d in docs)


def test_confirm_with_every_rule_dropped_has_nothing_to_run():
    with pytest.raises(NothingToRun):
        confirm([set_status(r, RuleStatus.DROPPED) for r in fixture_rules()])


def test_f15_1_imported_rules_have_no_ai_label():
    assert all(r.label is None for r in fixture_rules())


def test_f15_round_trip_keeps_every_field():
    doc = RuleSetDoc.model_validate(json.loads(FIXTURE.read_text(encoding="utf-8")))
    rules = [set_status(from_rule_doc(r), RuleStatus.CONFIRMED) for r in doc.rules]
    again = confirm(rules)
    assert [d.model_dump(exclude={"status"}) for d in again] == [
        d.model_dump(exclude={"status"}) for d in doc.rules
    ]


# --- F2.9, spec 3.3 -----------------------------------------------------------------------


def test_f2_9_same_scope_different_amount_is_reported():
    a = from_extraction(hm(), "R1", TEXT)
    b = edit_rule(from_extraction(hm(), "R2", TEXT), {"amount": "5000000"})
    assert find_conflicts([a, b]) == (("R1", "R2"),)


def test_f2_9_different_scope_is_not_a_conflict():
    a = from_extraction(hm(), "R1", TEXT)
    b = edit_rule(from_extraction(hm(), "R2", TEXT), {"amount": "5000000", "scope": "per_tx"})
    assert find_conflicts([a, b]) == ()


def test_spec_3_3_nq_rule_added_when_new_recipients_are_mentioned():
    rules = ensure_nq_rule([from_extraction(hm(), "R1", TEXT)], TEXT)
    nq = rules[-1]
    assert (nq.code, nq.type, nq.quote) == ("R2", RuleType.NQ, NO_DEFINITION_QUOTE)
    assert nq.values == {"known_def": UNCLEAR}


def test_spec_3_3_existing_nq_rule_is_kept():
    rules = fixture_rules()
    assert ensure_nq_rule(rules, "người nhận mới") == rules


def test_next_code_follows_highest_number():
    assert next_code(["R1", "R10", "R2"]) == "R11"
    assert next_code([]) == "R1"


# --- F8: bản vá -------------------------------------------------------------------------


def _patch_rule(code: str, **fields) -> dict:
    return {"code": code, "type": "NQ", "quote": "Câu vá.", "known_def": "same_size"} | fields


def test_hld_5_4_patch_must_modify_existing_rule_without_unclear():
    ok = PatchChange(op="modify", rule=_patch_rule("R3"))
    missing = PatchChange(op="modify", rule=_patch_rule("R9"))
    unclear = PatchChange(op="add", rule=_patch_rule("R4", known_def="unclear"))
    assert patch_errors([ok], ["R1", "R2", "R3"]) == ()
    assert patch_errors([missing], ["R1"]) != ()
    assert patch_errors([unclear], ["R1"]) != ()


def test_f8_5_applied_patch_replaces_rule_and_marks_origin():
    base = [set_status(r, RuleStatus.CONFIRMED) for r in fixture_rules()]
    rules = apply_patch(base, [PatchChange(op="modify", rule=_patch_rule("R3"))])
    docs = confirm(rules)
    assert [d.code for d in docs] == ["R1", "R2", "R3"]
    assert docs[2].known_def == "same_size"
    assert docs[2].origin == Origin.PATCH
    assert docs[2].quote == "Câu vá."
    assert docs[0].origin == Origin.TEAM_IMPORT
