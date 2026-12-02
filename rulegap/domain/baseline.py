"""T8: mức mất nền và lỗ hổng (spec 3.7). Tính khi đọc. Người giữ: Hoàng."""

from rulegap.domain.scan import ComboOutcome, Gap


def baseline_loss(outcomes: tuple[ComboOutcome, ...]) -> int:
    raise NotImplementedError


def find_gaps(outcomes: tuple[ComboOutcome, ...]) -> tuple[Gap, ...]:
    raise NotImplementedError
