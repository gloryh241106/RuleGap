"""T3a: chỗ mơ hồ từ danh mục (F4.1). Người giữ: Hoàng."""

from rulegap.domain.combos import point_order
from rulegap.domain.schema import (
    DIMENSIONS,
    UNCLEAR,
    AmbiguityPoint,
    AmbiguitySource,
    RuleDoc,
)


def catalog_points(rules: tuple[RuleDoc, ...]) -> tuple[AmbiguityPoint, ...]:
    """Mỗi trường *chưa rõ* thành một chỗ mơ hồ, nguồn danh mục, chọn hết cách hiểu.

    Câu trích lấy từ rule.quote, nên không cần import sentences.py (CONVENTION 5.3).
    """
    points = [
        AmbiguityPoint(
            rule_code=rule.code,
            dimension=dim,
            interpretations=readings,
            selected=readings,  # F4.5: mặc định chọn hết
            quote=rule.quote,
            sources=frozenset({AmbiguitySource.CATALOG}),
        )
        for rule in rules
        for dim, (types, field, readings) in DIMENSIONS.items()
        if rule.type in types and getattr(rule, field) == UNCLEAR
    ]
    return tuple(sorted(points, key=point_order))
