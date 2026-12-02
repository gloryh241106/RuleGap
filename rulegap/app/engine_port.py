"""Điểm nối với lõi tính toán của Hoàng (CONVENTION 5.2, 5.3).

Phía sản phẩm chỉ gọi máy dò và các hàm domain của Hoàng qua EnginePort. Bước ghép là
đặt ENGINE_MODE=real: mọi hàm trỏ vào mã thật, không sửa gì khác.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from rulegap.domain import baseline, catalog, combos, merge, scan
from rulegap.domain.scan import ComboOutcome, Gap
from rulegap.domain.schema import AmbiguityPoint, Combo, RuleDoc
from rulegap.engine.config import ScanConfig
from rulegap.engine.types import Capability, StepDetail, Steps
from rulegap.settings import EngineMode

ScanFn = Callable[[tuple[RuleDoc, ...], Combo, frozenset[Capability], ScanConfig], ComboOutcome]
ReplayFn = Callable[
    [tuple[RuleDoc, ...], Combo, frozenset[Capability], ScanConfig, Steps],
    tuple[StepDetail, ...],
]


@dataclass(frozen=True)
class EnginePort:
    mode: EngineMode
    # scan_combo chạy trong tiến trình con: phải là hàm cấp mô-đun để pickle được.
    scan_combo: ScanFn
    replay: ReplayFn
    catalog_points: Callable[[tuple[RuleDoc, ...]], tuple[AmbiguityPoint, ...]]
    merge_points: Callable[
        [tuple[AmbiguityPoint, ...], tuple[AmbiguityPoint, ...]], tuple[AmbiguityPoint, ...]
    ]
    build_combos: Callable[
        [tuple[AmbiguityPoint, ...]], tuple[int, tuple[Combo, ...], tuple[Combo, ...]]
    ]
    baseline_loss: Callable[[tuple[ComboOutcome, ...]], int]
    find_gaps: Callable[[tuple[ComboOutcome, ...]], tuple[Gap, ...]]


REAL = EnginePort(
    mode=EngineMode.REAL,
    scan_combo=scan.scan_combo,
    replay=scan.replay,
    catalog_points=catalog.catalog_points,
    merge_points=merge.merge_points,
    build_combos=combos.build_combos,
    baseline_loss=baseline.baseline_loss,
    find_gaps=baseline.find_gaps,
)


def select(mode: EngineMode) -> EnginePort:
    if mode == EngineMode.REAL:
        return REAL
    from rulegap.app import fake_engine

    return fake_engine.PORT
