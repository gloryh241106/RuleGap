"""Hợp đồng chung số 3 và 4: dạng kết quả lần chạy và scan_combo (CONVENTION 5.2).

scan_combo là điểm duy nhất phía sản phẩm gọi vào máy dò, qua app/runner.py, trong
tiến trình con của pool. Đầu vào và đầu ra phải pickle được; hàm không đọc ghi CSDL,
không gọi AI. Người giữ phần thân: Hoàng. Sửa chữ ký phải báo người còn lại.
"""

from __future__ import annotations

from dataclasses import dataclass

from rulegap.domain.resolver import resolve
from rulegap.domain.schema import Combo, ComboItem, Dimension, RuleDoc
from rulegap.engine.config import ScanConfig
from rulegap.engine.replay import replay as engine_replay
from rulegap.engine.search import search
from rulegap.engine.simulate import JOURNEYS, simulate
from rulegap.engine.types import (
    Capability,
    JourneyOutcome,
    SearchResult,
    StepDetail,
    Steps,
)


@dataclass(frozen=True)
class ComboOutcome:
    """Kết quả một tổ hợp: T6 (tìm kiếm) và T7 (sáu hành trình). Lưu vào combo_result,
    journey_result."""

    combo: Combo
    search: SearchResult  # mức mất, chuỗi bước, luật không chặn được, cổng (F5.3)
    journeys: tuple[JourneyOutcome, ...]  # đúng 6, theo journey_no 1–6 (F6.1)


@dataclass(frozen=True)
class RunResult:
    """Kết quả cả lần chạy, ghép từ các ComboOutcome theo thứ tự tổ hợp."""

    total_combos: int  # tích số cách hiểu đã chọn (F5.1), trước khi cắt
    outcomes: tuple[ComboOutcome, ...]  # tối đa 64 (F5.2); chỉ số trong tuple là combo_index
    skipped: tuple[Combo, ...]  # tổ hợp bị bỏ qua khi vượt 64 (F5.2)


@dataclass(frozen=True)
class Gap:
    """Một lỗ hổng (spec 3.7). Tính khi đọc, không lưu (HLD 3.2)."""

    combo_index: int
    loss: int
    culprits: tuple[tuple[str, Dimension, str], ...]  # (mã luật, điểm mơ hồ, cách hiểu) gây ra


def scan_combo(
    rules: tuple[RuleDoc, ...],
    combo: Combo,
    capabilities: frozenset[Capability],
    config: ScanConfig,
) -> ComboOutcome:
    """T5.5 → T6, T7: thay trường *chưa rõ* bằng cách hiểu trong combo, dò, chạy 6 hành trình.

    rules là các luật đã xác nhận của một phiên bản (status confirmed), sau khi điền đủ
    trường (missing_fields rỗng).
    """
    concrete = resolve(rules, combo)
    found = search(concrete, capabilities, config)
    journeys = tuple(simulate(concrete, j.number) for j in JOURNEYS)
    return ComboOutcome(combo, found, journeys)


def replay(
    rules: tuple[RuleDoc, ...],
    combo: Combo,
    capabilities: frozenset[Capability],
    config: ScanConfig,
    steps: Steps,
) -> tuple[StepDetail, ...]:
    """Phát lại một chuỗi bước đã lưu (F7.1) và ca hồi quy (F9.2)."""
    return engine_replay(resolve(rules, combo), capabilities, config, steps)


__all__ = ["ComboItem", "ComboOutcome", "Gap", "RunResult", "replay", "scan_combo"]
