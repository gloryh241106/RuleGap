"""T5: tạo tập tổ hợp, cắt 64 (F5.1, F5.2). Người giữ: Hoàng."""

from rulegap.domain.schema import AmbiguityPoint, Combo

MAX_COMBOS = 64


def build_combos(
    points: tuple[AmbiguityPoint, ...],
) -> tuple[int, tuple[Combo, ...], tuple[Combo, ...]]:
    """Trả (tổng số tổ hợp, tổ hợp được dò, tổ hợp bị bỏ qua), theo thứ tự cố định F5.2."""
    raise NotImplementedError
