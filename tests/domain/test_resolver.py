"""T5.5: thay trường chưa rõ và đổi sang luật cụ thể cho máy dò."""

import pytest

from rulegap.domain.resolver import UnresolvedRuleError, resolve
from rulegap.domain.schema import ChRuleDoc, XtRuleDoc
from rulegap.engine.types import (
    AppliesTo,
    AuthMethod,
    ChannelScope,
    ChRule,
    Comparison,
    DhRule,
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

COMBO = (
    ("R1", "scope", "all_new"),
    ("R1", "window_kind", "rolling"),
    ("R1", "channels", "all_out"),
    ("R2", "mode", "delayed"),
    ("R3", "known_def", "same_size"),
)


def test_t5_5_fixture_with_one_combo_gives_expected_dataclasses(rules_50m):
    assert resolve(rules_50m, COMBO) == (
        HmRule(
            "R1",
            10_000_000,
            Comparison.LT,
            Scope.ALL_NEW,
            24,
            WindowKind.ROLLING,
            ChannelScope.ALL_OUT,
            AppliesTo.NEW_RECIPIENTS,
        ),
        DhRule("R2", 1_000_000_000, RaiseMode.DELAYED, 24),
        NqRule("R3", KnownDef.SAME_SIZE),
    )


def test_t5_5_per_tx_nulls_window_even_with_cd5_reading(rules_50m):
    combo = (("R1", "scope", "per_tx"),) + COMBO[1:]

    hm = resolve(rules_50m, combo)[0]

    assert (hm.scope, hm.window_hours, hm.window_kind) == (Scope.PER_TX, None, None)


def test_t5_5_raises_when_unclear_remains(rules_50m):
    with pytest.raises(UnresolvedRuleError, match="R3"):
        resolve(rules_50m, COMBO[:-1])


def test_t5_5_raises_when_required_field_missing(rules_50m):
    hm = rules_50m[0].model_copy(update={"comparison": None})

    with pytest.raises(UnresolvedRuleError, match="comparison"):
        resolve((hm,), COMBO[:3])


def test_t5_5_dh_now_without_delay_uses_documented_default(rules_50m):
    dh = rules_50m[1].model_copy(update={"delay_hours": None})

    assert resolve((dh,), (("R2", "mode", "now"),)) == (
        DhRule("R2", 1_000_000_000, RaiseMode.NOW, 1),
    )


def test_t5_5_combo_overrides_concrete_field(rules_50m):
    hm = rules_50m[0].model_copy(update={"channels": ChannelScope.TRANSFER_ONLY})

    (rule,) = resolve((hm,), COMBO[:3])

    assert rule.channels == ChannelScope.ALL_OUT


def test_q24_12_result_sorted_by_rule_number(rules_50m):
    r10 = rules_50m[1].model_copy(update={"code": "R10"})
    combo = (("R3", "known_def", "any"), ("R10", "mode", "now"), ("R2", "mode", "now"))

    result = resolve((r10, rules_50m[2], rules_50m[1]), combo)

    assert [r.code for r in result] == ["R2", "R3", "R10"]


def test_t5_5_unknown_rule_code_in_combo_raises(rules_50m):
    with pytest.raises(UnresolvedRuleError, match="R9"):
        resolve(rules_50m, COMBO + (("R9", "scope", "per_tx"),))


def test_t5_5_field_not_on_rule_type_raises(rules_50m):
    with pytest.raises(UnresolvedRuleError, match="known_def"):
        resolve(rules_50m, COMBO + (("R1", "known_def", "any"),))


def test_t5_5_invalid_reading_value_raises_named_error(rules_50m):
    combo = (("R1", "scope", "zzz"),) + COMBO[1:]

    with pytest.raises(UnresolvedRuleError, match="R1"):
        resolve(rules_50m, combo)


def test_t5_5_combo_making_rule_invalid_raises(rules_50m):
    hm = rules_50m[0].model_copy(update={"scope": Scope.PER_TX, "window_hours": None})
    hm = hm.model_copy(update={"window_kind": None, "channels": ChannelScope.ALL_OUT})

    with pytest.raises(UnresolvedRuleError, match="R1"):
        resolve((hm,), (("R1", "scope", "all_new"),))


def test_t5_5_ch_cap_mode_converts():
    doc = ChRuleDoc(
        code="R4", quote="q", trigger="sim_swap", hours=12, mode="cap", cap=500, channels="all_out"
    )

    assert resolve((doc,), ()) == (
        ChRule("R4", Trigger.SIM_SWAP, 12, WaitMode.CAP, 500, ChannelScope.ALL_OUT),
    )


def test_t5_5_xt_threshold_and_methods_convert():
    doc = XtRuleDoc(
        code="R5", quote="q", condition="threshold", threshold=700, methods=["otp", "pin"]
    )

    assert resolve((doc,), ()) == (
        XtRule("R5", XtCondition.THRESHOLD, 700, frozenset({AuthMethod.OTP, AuthMethod.PIN})),
    )
