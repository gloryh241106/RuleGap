"""F4.1: danh mục tạo chỗ mơ hồ từ trường chưa rõ."""

from rulegap.domain.catalog import catalog_points
from rulegap.domain.schema import DIMENSIONS, AmbiguitySource, Dimension


def test_f4_1_catalog_on_50m_gives_cd1_to_cd5_with_full_readings(rules_50m):
    points = catalog_points(rules_50m)

    assert {p.dimension for p in points} == set(Dimension)
    assert len(points) == 5
    for p in points:
        assert p.interpretations == DIMENSIONS[p.dimension][2]
        assert p.selected == p.interpretations  # F4.5
        assert p.sources == {AmbiguitySource.CATALOG}


def test_f4_1_catalog_order_is_rule_number_then_dimension(rules_50m):
    points = catalog_points(rules_50m)

    assert [(p.rule_code, p.dimension) for p in points] == [
        ("R1", Dimension.CD1),
        ("R1", Dimension.CD4),
        ("R1", Dimension.CD5),
        ("R2", Dimension.CD3),
        ("R3", Dimension.CD2),
    ]


def test_f4_1_quote_comes_from_rule(rules_50m):
    by_code = {r.code: r.quote for r in rules_50m}

    assert all(p.quote == by_code[p.rule_code] for p in catalog_points(rules_50m))


def test_f4_1_concrete_fields_make_no_point(rules_50m):
    r3 = next(r for r in rules_50m if r.code == "R3").model_copy(update={"known_def": "any"})

    assert catalog_points((r3,)) == ()
