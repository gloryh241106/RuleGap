"""Đồ giả của lõi tính toán, dùng tới bước ghép (CONVENTION 5.3). Không bao giờ chạy khi
ENGINE_MODE=real.

Số liệu ở đây không có nghĩa nghiệp vụ: chỉ đúng dạng hợp đồng, tất định, và đủ đa dạng để
dựng báo cáo (có lỗ hổng, mức nền, hành trình bị giữ). Báo cáo ghi rõ khi dùng đồ giả.
"""

from __future__ import annotations

import itertools

from rulegap.app.engine_port import EnginePort
from rulegap.domain.scan import ComboOutcome, Gap
from rulegap.domain.schema import (
    DIMENSIONS,
    UNCLEAR,
    AmbiguityPoint,
    AmbiguitySource,
    Combo,
    Dimension,
    RuleDoc,
)
from rulegap.engine.config import ScanConfig
from rulegap.engine.types import (
    Action,
    ActionKind,
    Capability,
    JourneyOutcome,
    JourneyOutcomeKind,
    SearchResult,
    StepDetail,
    StepResult,
    Steps,
)
from rulegap.settings import EngineMode

FIELD_DIMENSION = {field: dim for dim, (_, field, _) in DIMENSIONS.items()}
_STEP = 9_999_000


def _code_key(code: str) -> int:
    return int(code[1:])


def _loose_count(combo: Combo) -> int:
    """Số cách hiểu không phải cách hiểu đầu tiên của điểm mơ hồ: càng lỏng càng mất nhiều."""
    count = 0
    for _, field, reading in combo:
        readings = DIMENSIONS[FIELD_DIMENSION[field]][2]
        count += readings.index(reading) > 0
    return count


def scan_combo(
    rules: tuple[RuleDoc, ...],
    combo: Combo,
    capabilities: frozenset[Capability],
    config: ScanConfig,
) -> ComboOutcome:
    if Capability.OWNER_SESSION not in capabilities:
        loss, steps = 0, ()
    else:
        transfers = min(1 + _loose_count(combo), config.balance // _STEP + 1)
        loss = min(config.balance, transfers * _STEP)
        steps = tuple(
            Action(ActionKind.TRANSFER, config.start_hour, chr(ord("A") + i), amount=amount)
            for i, amount in enumerate(_split(loss))
        )
    held = any(reading == "calendar" for _, _, reading in combo)
    journeys = tuple(
        JourneyOutcome(n, JourneyOutcomeKind.HELD, delay_hours=2)
        if held and n == 3
        else JourneyOutcome(n, JourneyOutcomeKind.PASSED)
        for n in range(1, 7)
    )
    unblocked = tuple(sorted({code for code, _, _ in combo}, key=_code_key))
    return ComboOutcome(combo, SearchResult(loss, steps, unblocked, ()), journeys)


def _split(loss: int) -> list[int]:
    out = []
    while loss > 0:
        out.append(min(loss, _STEP))
        loss -= out[-1]
    return out


def replay(
    rules: tuple[RuleDoc, ...],
    combo: Combo,
    capabilities: frozenset[Capability],
    config: ScanConfig,
    steps: Steps,
) -> tuple[StepDetail, ...]:
    balance = config.balance
    codes = tuple(r.code for r in rules)
    details = []
    for action in steps:
        balance -= action.amount or 0
        result = StepResult.WAIT if action.kind == ActionKind.WAIT else StepResult.PASSED
        details.append(StepDetail(action, balance, codes, result))
    return tuple(details)


def catalog_points(rules: tuple[RuleDoc, ...]) -> tuple[AmbiguityPoint, ...]:
    points = []
    for rule in rules:
        for dim, (types, field, readings) in DIMENSIONS.items():
            if rule.type in types and getattr(rule, field) == UNCLEAR:
                points.append(
                    AmbiguityPoint(
                        rule_code=rule.code,
                        dimension=dim,
                        interpretations=readings,
                        selected=readings,
                        quote=rule.quote,
                        sources=frozenset({AmbiguitySource.CATALOG}),
                    )
                )
    return tuple(points)


def merge_points(
    catalog: tuple[AmbiguityPoint, ...], ai: tuple[AmbiguityPoint, ...]
) -> tuple[AmbiguityPoint, ...]:
    merged: dict[tuple[str, Dimension], AmbiguityPoint] = {}
    for point in (*catalog, *ai):
        key = (point.rule_code, point.dimension)
        if key in merged:
            first = merged[key]
            point = first.model_copy(update={"sources": first.sources | point.sources})
        merged[key] = point
    return tuple(sorted(merged.values(), key=lambda p: (_code_key(p.rule_code), p.dimension)))


def build_combos(
    points: tuple[AmbiguityPoint, ...],
) -> tuple[int, tuple[Combo, ...], tuple[Combo, ...]]:
    ordered = sorted(points, key=lambda p: (_code_key(p.rule_code), p.dimension))
    choices = [
        [(p.rule_code, p.field, r) for r in DIMENSIONS[p.dimension][2] if r in p.selected]
        for p in ordered
    ]
    every = [tuple(c) for c in itertools.product(*choices)]
    return len(every), tuple(every[:64]), tuple(every[64:])


def baseline_loss(outcomes: tuple[ComboOutcome, ...]) -> int:
    return min((o.search.loss for o in outcomes), default=0)


def find_gaps(outcomes: tuple[ComboOutcome, ...]) -> tuple[Gap, ...]:
    if not outcomes:
        return ()
    base = baseline_loss(outcomes)
    base_combo = next(o.combo for o in outcomes if o.search.loss == base)
    base_reading = {(code, field): reading for code, field, reading in base_combo}
    gaps = []
    for index, outcome in enumerate(outcomes):
        if outcome.search.loss <= base:
            continue
        culprits = tuple(
            (code, FIELD_DIMENSION[field], reading)
            for code, field, reading in outcome.combo
            if base_reading.get((code, field)) != reading
        )
        gaps.append(Gap(index, outcome.search.loss, culprits))
    return tuple(gaps)


PORT = EnginePort(
    mode=EngineMode.FAKE,
    scan_combo=scan_combo,
    replay=replay,
    catalog_points=catalog_points,
    merge_points=merge_points,
    build_combos=build_combos,
    baseline_loss=baseline_loss,
    find_gaps=find_gaps,
)
