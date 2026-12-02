"""F4.4: gộp chỗ mơ hồ danh mục và AI."""

from rulegap.domain.merge import merge_points
from rulegap.domain.schema import AmbiguityPoint, AmbiguitySource, Dimension

CAT = AmbiguitySource.CATALOG
AI = AmbiguitySource.AI


def point(code, dim, interps, selected, source, quote="q"):
    return AmbiguityPoint(
        rule_code=code,
        dimension=dim,
        interpretations=interps,
        selected=selected,
        quote=quote,
        sources=frozenset({source}),
    )


def test_f4_4_same_rule_and_dimension_gives_one_point_with_both_sources():
    cat = point("R1", Dimension.CD4, ("transfer_only", "all_out"), ("all_out",), CAT, "gốc")
    ai = point("R1", Dimension.CD4, ("transfer_only",), ("transfer_only",), AI, "ai")

    (merged,) = merge_points((cat,), (ai,))

    assert merged.sources == {CAT, AI}
    assert merged.interpretations == ("transfer_only", "all_out")
    assert merged.selected == ("transfer_only", "all_out")  # hợp, theo thứ tự DIMENSIONS
    assert merged.quote == "gốc"


def test_f4_4_points_in_one_input_pass_through_in_order():
    cat = point("R10", Dimension.CD3, ("now", "delayed"), ("now", "delayed"), CAT)
    ai = point("R2", Dimension.CD2, ("any", "same_size"), ("any",), AI)

    merged = merge_points((cat,), (ai,))

    assert [(p.rule_code, p.sources) for p in merged] == [("R2", {AI}), ("R10", {CAT})]


def test_f4_4_empty_inputs_give_empty():
    assert merge_points((), ()) == ()
