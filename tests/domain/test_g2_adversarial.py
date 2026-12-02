"""Adversarial tests for G2 (F4.1, F4.4, F4.5, F5.1, F5.2, T5.5, spec 3.7, Q24.11, Q24.12)."""

import pickle
from concurrent.futures import ProcessPoolExecutor

from rulegap.domain.baseline import baseline_loss, find_gaps
from rulegap.domain.catalog import catalog_points
from rulegap.domain.combos import build_combos
from rulegap.domain.merge import merge_points
from rulegap.domain.resolver import resolve
from rulegap.domain.scan import ComboOutcome
from rulegap.domain.schema import (
    AmbiguityPoint,
    AmbiguitySource,
    ChRuleDoc,
    Dimension,
    HmRuleDoc,
    XtRuleDoc,
)
from rulegap.engine.types import (
    AppliesTo,
    AuthMethod,
    ChannelScope,
    ChRule,
    Comparison,
    JourneyOutcome,
    JourneyOutcomeKind,
    Scope,
    SearchResult,
    Trigger,
    WaitMode,
    WindowKind,
    XtCondition,
    XtRule,
)

CAT = AmbiguitySource.CATALOG
AI = AmbiguitySource.AI
SCOPES = ("per_tx", "per_recipient", "all_new")
JOURNEYS = tuple(JourneyOutcome(n, JourneyOutcomeKind.PASSED) for n in range(1, 7))


def pt(code, dim, interps, selected=None, source=CAT, quote="q"):
    return AmbiguityPoint(
        rule_code=code,
        dimension=dim,
        interpretations=interps,
        selected=interps if selected is None else selected,
        quote=quote,
        sources=frozenset({source}),
    )


def hm(code="R1", **kw):
    base = dict(
        code=code,
        quote="q",
        amount=1000,
        comparison=Comparison.LE,
        scope="unclear",
        window_hours=24,
        window_kind="unclear",
        channels="unclear",
        applies_to=AppliesTo.NEW_RECIPIENTS,
    )
    return HmRuleDoc(**(base | kw))


def ch(code="R4", **kw):
    base = dict(
        code=code,
        quote="q",
        trigger=Trigger.ADD_DEVICE,
        hours=24,
        mode=WaitMode.BLOCK,
        channels="unclear",
    )
    return ChRuleDoc(**(base | kw))


def xt(code="R5"):
    return XtRuleDoc(
        code=code,
        quote="q",
        condition=XtCondition.THRESHOLD,
        threshold=500,
        methods=frozenset({AuthMethod.OTP}),
    )


def outcome(loss, combo):
    return ComboOutcome(combo, SearchResult(loss, (), (), ()), JOURNEYS)


# --- combos (F5.1, F5.2, Q24.12) ---------------------------------------------------------


def test_f5_2_multi_rule_order_is_rule_number_then_dimension_last_axis_fastest():
    # Input deliberately shuffled; R10 must come after R2 (Q24.12).
    points = (
        pt("R10", Dimension.CD3, ("now", "delayed")),
        pt("R2", Dimension.CD4, ("transfer_only", "all_out")),
        pt("R2", Dimension.CD1, SCOPES),
    )
    total, scanned, skipped = build_combos(points)

    assert total == 12
    assert skipped == ()
    assert [i[:2] for i in scanned[0]] == [("R2", "scope"), ("R2", "channels"), ("R10", "mode")]
    assert [c[2][2] for c in scanned[:4]] == ["now", "delayed", "now", "delayed"]
    assert scanned[0][0][2] == "per_tx" and scanned[-1][0][2] == "all_new"


def test_f5_2_exactly_64_combos_none_skipped():
    points = tuple(pt(f"R{n}", Dimension.CD3, ("now", "delayed")) for n in range(1, 7))
    total, scanned, skipped = build_combos(points)

    assert (total, len(scanned), len(skipped)) == (64, 64, 0)


def test_f5_2_above_64_skips_remainder_in_order():
    # 65 is not a product of 1/2/3-reading axes; 96 = 3 * 2**5 is the nearest overflow case.
    points = (pt("R1", Dimension.CD1, SCOPES),) + tuple(
        pt(f"R{n}", Dimension.CD3, ("now", "delayed")) for n in range(2, 7)
    )
    total, scanned, skipped = build_combos(points)

    assert (total, len(scanned), len(skipped)) == (96, 64, 32)
    assert len(set(scanned) | set(skipped)) == 96
    assert scanned[-1][0][2] == "per_recipient" and skipped[0][0][2] == "all_new"


def test_f5_1_total_is_product_of_selected_not_interpretations():
    points = (
        pt("R1", Dimension.CD1, SCOPES, selected=("all_new",)),
        pt("R2", Dimension.CD3, ("now", "delayed")),
    )
    total, scanned, _ = build_combos(points)

    assert total == 2 and len(scanned) == 2


def test_f4_5_selection_order_does_not_change_combo_order():
    p = pt("R1", Dimension.CD1, SCOPES, selected=("all_new", "per_tx"))
    _, scanned, _ = build_combos((p,))

    assert [c[0][2] for c in scanned] == ["per_tx", "all_new"]


# --- catalog / merge (F4.1, F4.4) --------------------------------------------------------


def test_f4_1_catalog_orders_r2_before_r10_regardless_of_input_order():
    pts = catalog_points((hm("R10"), hm("R2")))

    codes = [p.rule_code for p in pts]
    assert codes == ["R2"] * 3 + ["R10"] * 3
    assert [p.dimension for p in pts[:3]] == [Dimension.CD1, Dimension.CD4, Dimension.CD5]


def test_f4_4_merge_ai_subset_selection_keeps_catalog_readings_and_both_sources():
    cat = (pt("R1", Dimension.CD1, SCOPES, quote="catalog quote"),)
    ai = (pt("R1", Dimension.CD1, ("all_new", "per_tx"), source=AI, quote="ai quote"),)
    (m,) = merge_points(cat, ai)

    assert m.sources == {CAT, AI}
    assert m.quote == "catalog quote"
    assert m.interpretations == SCOPES  # spec 3.4 order, no loss
    assert set(m.selected) <= set(m.interpretations)
    assert set(m.selected) >= {"per_tx", "all_new"}


def test_f4_4_merge_ai_only_point_added_and_sorted_among_catalog_r2_r10():
    cat = (pt("R10", Dimension.CD3, ("now", "delayed")),)
    ai = (pt("R2", Dimension.CD4, ("transfer_only", "all_out"), source=AI),)
    merged = merge_points(cat, ai)

    assert [p.rule_code for p in merged] == ["R2", "R10"]
    assert merged[0].sources == {AI} and merged[1].sources == {CAT}


def test_f4_4_different_dimension_same_rule_stay_separate():
    cat = (pt("R1", Dimension.CD1, SCOPES),)
    ai = (pt("R1", Dimension.CD4, ("transfer_only", "all_out"), source=AI),)

    assert len(merge_points(cat, ai)) == 2


# --- resolver (T5.5, HLD 5.3) ------------------------------------------------------------


def test_t5_5_ch_xt_rules_resolve_and_ai_combo_overrides_concrete_ch_channels():
    rules = (xt("R5"), ch("R4", channels=ChannelScope.TRANSFER_ONLY))
    combo = (("R4", "channels", "all_out"),)
    out = resolve(rules, combo)

    assert out == (
        ChRule("R4", Trigger.ADD_DEVICE, 24, WaitMode.BLOCK, None, ChannelScope.ALL_OUT),
        XtRule("R5", XtCondition.THRESHOLD, 500, frozenset({AuthMethod.OTP})),
    )


def test_t5_5_ai_combo_overrides_concrete_hm_channels():
    rule = hm(scope=Scope.ALL_NEW, window_kind=WindowKind.ROLLING, channels="transfer_only")
    (out,) = resolve((rule,), (("R1", "channels", "all_out"),))

    assert out.channels == ChannelScope.ALL_OUT
    assert out.window_hours == 24


def test_t5_5_per_tx_chosen_by_combo_drops_window_whatever_item_order():
    rule = hm()
    scope = ("R1", "scope", "per_tx")
    kind = ("R1", "window_kind", "rolling")
    chan = ("R1", "channels", "all_out")
    for combo in ((scope, kind, chan), (kind, chan, scope)):
        (out,) = resolve((rule,), combo)
        assert out.scope == Scope.PER_TX
        assert out.window_hours is None and out.window_kind is None


def test_t5_5_combo_overrides_concrete_all_new_with_per_tx_drops_window():
    rule = hm(scope=Scope.ALL_NEW, window_kind=WindowKind.CALENDAR, channels="all_out")
    (out,) = resolve((rule,), (("R1", "scope", "per_tx"),))

    assert (out.scope, out.window_hours, out.window_kind) == (Scope.PER_TX, None, None)


def test_t5_5_combo_item_for_other_rule_does_not_leak():
    rules = (
        hm("R1", scope=Scope.ALL_NEW, window_kind=WindowKind.ROLLING, channels="all_out"),
        hm("R2", scope=Scope.ALL_NEW, window_kind=WindowKind.ROLLING, channels="all_out"),
    )
    a, b = resolve(rules, (("R2", "scope", "per_tx"),))

    assert a.scope == Scope.ALL_NEW and b.scope == Scope.PER_TX


# --- baseline (spec 3.7, Q24.11, F5.5) ---------------------------------------------------


def test_q24_11_ties_at_floor_use_first_index_as_reference():
    a = (("R1", "scope", "per_tx"), ("R2", "mode", "now"))
    b = (("R1", "scope", "all_new"), ("R2", "mode", "now"))
    c = (("R1", "scope", "all_new"), ("R2", "mode", "delayed"))
    outs = (outcome(7, a), outcome(7, b), outcome(20, c))
    gaps = find_gaps(outs)

    assert baseline_loss(outs) == 7
    assert len(gaps) == 1 and gaps[0].combo_index == 2
    # reference is index 0 (a), not index 1 (b)
    assert gaps[0].culprits == (
        ("R1", Dimension.CD1, "all_new"),
        ("R2", Dimension.CD3, "delayed"),
    )


def test_f10_1_duplicate_gap_losses_sorted_by_index():
    base = (("R1", "scope", "per_tx"),)
    outs = (
        outcome(1, base),
        outcome(9, (("R1", "scope", "per_recipient"),)),
        outcome(9, (("R1", "scope", "all_new"),)),
        outcome(50, (("R1", "scope", "all_new"),)),
    )

    assert [(g.combo_index, g.loss) for g in find_gaps(outs)] == [(3, 50), (1, 9), (2, 9)]


def test_q24_11_cd4_on_ch_rule_culprit_uses_channels_field():
    a = (("R4", "channels", "transfer_only"),)
    b = (("R4", "channels", "all_out"),)
    (gap,) = find_gaps((outcome(0, a), outcome(100, b)))

    assert gap.culprits == (("R4", Dimension.CD4, "all_out"),)


def test_spec_3_7_positive_baseline_is_not_a_gap():
    c = (("R1", "scope", "per_tx"),)
    outs = (outcome(5, c), outcome(5, c))

    assert baseline_loss(outs) == 5 and find_gaps(outs) == ()


# --- pickling (process pool, CONVENTION 5.2) ---------------------------------------------


def _roundtrip(x):
    return pickle.loads(pickle.dumps(x))


def test_g2_outputs_pickle_roundtrip(rules_50m):
    points = catalog_points(rules_50m)
    total, scanned, skipped = build_combos(points)
    concrete = resolve(rules_50m, scanned[0])
    gaps = find_gaps((outcome(0, scanned[0]), outcome(9, scanned[1])))

    for obj in (points, (total, scanned, skipped), concrete, gaps, merge_points(points, ())):
        assert _roundtrip(obj) == obj


def test_g2_resolve_runs_in_process_pool(rules_50m):
    _, scanned, _ = build_combos(catalog_points(rules_50m))
    with ProcessPoolExecutor(max_workers=1) as pool:
        got = pool.submit(resolve, rules_50m, scanned[0]).result()

    assert got == resolve(rules_50m, scanned[0])
