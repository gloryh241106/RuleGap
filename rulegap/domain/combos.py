"""T5: tạo tập tổ hợp, cắt 64 (F5.1, F5.2). Người giữ: Hoàng."""

from itertools import islice, product
from math import prod

from rulegap.domain.schema import DIMENSIONS, AmbiguityPoint, Combo, ComboItem
from rulegap.engine.rules import rule_code_key

MAX_COMBOS = 64


def point_order(point: AmbiguityPoint) -> tuple[int, str]:
    """Thứ tự cố định F5.2: mã luật, rồi mã điểm mơ hồ (CD1..CD5 xếp đúng theo chuỗi)."""
    return rule_code_key(point.rule_code), point.dimension.value


def _readings(point: AmbiguityPoint) -> list[ComboItem]:
    # Thứ tự cách hiểu lấy từ DIMENSIONS (spec 3.4), không theo thứ tự người chọn.
    order = DIMENSIONS[point.dimension][2]
    return [(point.rule_code, point.field, r) for r in order if r in point.selected]


def build_combos(
    points: tuple[AmbiguityPoint, ...],
) -> tuple[int, tuple[Combo, ...], tuple[Combo, ...]]:
    """Trả (tổng số tổ hợp, tổ hợp được dò, tổ hợp bị bỏ qua), theo thứ tự cố định F5.2."""
    keys = [(p.rule_code, p.dimension) for p in points]
    if len(keys) != len(set(keys)):
        raise ValueError("có hai chỗ mơ hồ trùng (mã luật, điểm mơ hồ); phải gộp trước")
    axes = [_readings(p) for p in sorted(points, key=point_order)]
    total = prod(len(a) for a in axes)  # F5.1; không có chỗ mơ hồ thì 1 tổ hợp rỗng
    everything = product(*axes)  # thứ tự từ điển theo thứ tự cố định
    scanned = tuple(islice(everything, MAX_COMBOS))
    # shortcut: skipped list is fully materialized; huge products (e.g. 5 unclear HM rules)
    # would exhaust memory — cap or stream when needed
    skipped = tuple(everything)  # F5.2: báo cáo liệt kê tổ hợp bị bỏ qua
    return total, scanned, skipped
