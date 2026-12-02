"""Gộp chỗ mơ hồ từ danh mục và AI (F4.4). Người giữ: Hoàng."""

from rulegap.domain.schema import AmbiguityPoint


def merge_points(
    catalog: tuple[AmbiguityPoint, ...], ai: tuple[AmbiguityPoint, ...]
) -> tuple[AmbiguityPoint, ...]:
    """Cùng (mã luật, điểm mơ hồ) thì gộp làm một, nguồn {catalog, ai}."""
    raise NotImplementedError
