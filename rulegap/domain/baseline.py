"""T8: mức mất nền và lỗ hổng (spec 3.7). Tính khi đọc. Người giữ: Hoàng."""

from rulegap.domain.scan import ComboOutcome, Gap
from rulegap.domain.schema import DIMENSIONS, Combo, Dimension

_FIELD_TO_DIMENSION = {field: dim for dim, (_, field, _) in DIMENSIONS.items()}


def baseline_loss(outcomes: tuple[ComboOutcome, ...]) -> int:
    """Mức mất nền = mức mất nhỏ nhất qua các tổ hợp (spec 3.7)."""
    if not outcomes:
        raise ValueError("không có kết quả tổ hợp nào để tính mức mất nền")
    return min(o.search.loss for o in outcomes)


def _culprits(combo: Combo, baseline: Combo) -> tuple[tuple[str, Dimension, str], ...]:
    # Q24.11: phần tử có cách hiểu khác tổ hợp nền. Hai tổ hợp cùng khóa (mã luật, trường).
    base = {(code, field): reading for code, field, reading in baseline}
    if {(c, f) for c, f, _ in combo} != base.keys():
        raise ValueError("các tổ hợp không cùng tập (mã luật, trường)")
    return tuple(
        (code, _FIELD_TO_DIMENSION[field], reading)
        for code, field, reading in combo
        if base[(code, field)] != reading
    )


def find_gaps(outcomes: tuple[ComboOutcome, ...]) -> tuple[Gap, ...]:
    """Tổ hợp có mức mất > mức nền, sắp theo mức mất giảm dần rồi chỉ số tổ hợp (F10.1)."""
    floor = baseline_loss(outcomes)
    first = next(o for o in outcomes if o.search.loss == floor)  # Q24.11: chỉ số nhỏ nhất
    gaps = [
        Gap(i, o.search.loss, _culprits(o.combo, first.combo))
        for i, o in enumerate(outcomes)
        if o.search.loss > floor
    ]
    return tuple(sorted(gaps, key=lambda g: (-g.loss, g.combo_index)))
