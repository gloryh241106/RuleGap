"""Gộp chỗ mơ hồ từ danh mục và AI (F4.4). Người giữ: Hoàng."""

from rulegap.domain.combos import point_order
from rulegap.domain.schema import DIMENSIONS, AmbiguityPoint


def _union(order: tuple[str, ...], a: tuple[str, ...], b: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(r for r in order if r in a or r in b)


def _merge_pair(base: AmbiguityPoint, other: AmbiguityPoint) -> AmbiguityPoint:
    # Gộp chạy trước khi người dùng chọn (F4.5 mặc định chọn hết), nên selected là hợp.
    order = DIMENSIONS[base.dimension][2]  # F4.4: thứ tự cách hiểu theo spec 3.4
    return AmbiguityPoint(
        rule_code=base.rule_code,
        dimension=base.dimension,
        interpretations=_union(order, base.interpretations, other.interpretations),
        selected=_union(order, base.selected, other.selected),
        quote=base.quote,  # câu trích lấy từ danh mục
        sources=base.sources | other.sources,
    )


def merge_points(
    catalog: tuple[AmbiguityPoint, ...], ai: tuple[AmbiguityPoint, ...]
) -> tuple[AmbiguityPoint, ...]:
    """Cùng (mã luật, điểm mơ hồ) thì gộp làm một, nguồn {catalog, ai}."""
    merged = {(p.rule_code, p.dimension): p for p in catalog}
    for point in ai:
        key = (point.rule_code, point.dimension)
        merged[key] = _merge_pair(merged[key], point) if key in merged else point
    return tuple(sorted(merged.values(), key=point_order))
