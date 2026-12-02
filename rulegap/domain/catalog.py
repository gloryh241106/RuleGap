"""T3a: chỗ mơ hồ từ danh mục (F4.1). Người giữ: Hoàng."""

from rulegap.domain.schema import AmbiguityPoint, RuleDoc


def catalog_points(rules: tuple[RuleDoc, ...]) -> tuple[AmbiguityPoint, ...]:
    """Mỗi trường *chưa rõ* thành một chỗ mơ hồ, nguồn danh mục, chọn hết cách hiểu.

    Câu trích lấy từ rule.quote, nên không cần import sentences.py (CONVENTION 5.3).
    """
    raise NotImplementedError
