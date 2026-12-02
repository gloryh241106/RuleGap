"""F5.1, F5.2: tập tổ hợp và cắt 64."""

import pytest

from rulegap.domain.catalog import catalog_points
from rulegap.domain.combos import MAX_COMBOS, build_combos
from rulegap.domain.schema import AmbiguityPoint, AmbiguitySource, Dimension
from rulegap.engine.rules import rule_code_key


def point(code, dim, readings):
    return AmbiguityPoint(
        rule_code=code,
        dimension=dim,
        interpretations=readings,
        selected=readings,
        quote="q",
        sources=frozenset({AmbiguitySource.CATALOG}),
    )


def test_f5_1_50m_points_give_48_combos_none_skipped(rules_50m):
    total, scanned, skipped = build_combos(catalog_points(rules_50m))

    assert (total, len(scanned), skipped) == (48, 48, ())
    assert len(set(scanned)) == 48


def test_f5_1_no_points_gives_one_empty_combo():
    assert build_combos(()) == (1, ((),), ())


def test_f5_1_items_follow_selected_readings_in_dimensions_order():
    p = point("R1", Dimension.CD1, ("per_tx", "all_new")).model_copy(
        update={"selected": ("all_new", "per_tx")}
    )

    _, scanned, _ = build_combos((p,))

    assert scanned == ((("R1", "scope", "per_tx"),), (("R1", "scope", "all_new"),))


def test_f5_2_over_limit_scans_first_64_and_lists_skipped_in_order():
    pts = (
        point("R1", Dimension.CD1, ("per_tx", "per_recipient", "all_new")),
        point("R1", Dimension.CD4, ("transfer_only", "all_out")),
        point("R1", Dimension.CD5, ("rolling", "calendar")),
        point("R2", Dimension.CD3, ("now", "delayed")),
        point("R3", Dimension.CD2, ("any", "same_size")),
        point("R4", Dimension.CD3, ("now", "delayed")),
    )  # 3 * 2^5 = 96

    total, scanned, skipped = build_combos(tuple(reversed(pts)))

    assert (total, len(scanned), len(skipped)) == (96, MAX_COMBOS, 32)
    assert [i[:2] for i in scanned[0]] == [
        ("R1", "scope"),
        ("R1", "channels"),
        ("R1", "window_kind"),
        ("R2", "mode"),
        ("R3", "known_def"),
        ("R4", "mode"),
    ]
    assert scanned[0][0][2] == "per_tx"
    assert scanned[-1][0][2] == "per_recipient"  # 64 tổ hợp = hai giá trị đầu của CD1
    assert skipped[0][0][2] == "all_new"
    assert scanned[1][-1][2] == "delayed"  # trục cuối đổi nhanh nhất
    assert len(set(scanned + skipped)) == 96


def test_q24_12_r2_sorts_before_r10():
    assert rule_code_key("R2") < rule_code_key("R10")
    pts = (
        point("R10", Dimension.CD3, ("now", "delayed")),
        point("R2", Dimension.CD2, ("any", "same_size")),
    )

    _, scanned, _ = build_combos(pts)

    assert [i[0] for i in scanned[0]] == ["R2", "R10"]


def test_f5_1_duplicate_rule_dimension_points_raise():
    p = point("R1", Dimension.CD1, ("per_tx", "all_new"))

    with pytest.raises(ValueError):
        build_combos((p, p))
