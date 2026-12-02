"""Đổi qua lại giữa hàng lưu trữ, kiểu domain và kết quả máy dò. Dạng JSON ở đây là dạng
lưu trong CSDL và là đầu vào khóa lần chạy (architecture 6.2)."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import asdict
from typing import Any

from rulegap.domain.draft import RULE_ADAPTER, DraftRule, label_for
from rulegap.domain.scan import ComboOutcome
from rulegap.domain.schema import (
    AmbiguityPoint,
    AmbiguitySource,
    Combo,
    Dimension,
    Origin,
    RuleDoc,
    RuleStatus,
)
from rulegap.engine.config import HOURLY, ScanConfig
from rulegap.engine.types import (
    Action,
    ActionKind,
    Capability,
    Gate,
    GateUse,
    JourneyOutcome,
    JourneyOutcomeKind,
    OutChannel,
    RuleType,
    SearchResult,
)
from rulegap.storage.models import (
    AmbiguityPointRow,
    ComboResultRow,
    DraftRuleRow,
    JourneyResultRow,
    RuleRow,
)

_COMMON = {"code", "type", "quote", "origin", "status"}

# --- Luật ----------------------------------------------------------------------------------


def rule_row(doc: RuleDoc, evidence: dict[str, str] | None = None) -> RuleRow:
    fields = doc.model_dump(mode="json", exclude=_COMMON)
    if "methods" in fields:
        fields["methods"] = sorted(fields["methods"])
    label = label_for(doc.origin)
    return RuleRow(
        rule_code=doc.code,
        type=doc.type,
        fields=fields,
        quote=doc.quote,
        evidence=evidence or {},
        origin=doc.origin.value,
        label=label.value if label else None,
    )


def rule_doc(row: RuleRow) -> RuleDoc:
    data = {
        **row.fields,
        "code": row.rule_code,
        "type": row.type,
        "quote": row.quote,
        "origin": row.origin,
        "status": RuleStatus.CONFIRMED.value,
    }
    return RULE_ADAPTER.validate_python(data)


def rule_docs(rows: Iterable[RuleRow]) -> tuple[RuleDoc, ...]:
    return tuple(sorted((rule_doc(r) for r in rows), key=lambda d: int(d.code[1:])))


def draft_row(rule: DraftRule) -> DraftRuleRow:
    return DraftRuleRow(
        rule_code=rule.code,
        type=rule.type.value,
        fields=dict(rule.values),
        ai_fields=dict(rule.ai_values) if rule.ai_values is not None else None,
        quote=rule.quote,
        evidence=dict(rule.evidence),
        needs_input=list(rule.needs_input),
        origin=rule.origin.value,
        status=rule.status.value,
    )


def draft_rule(row: DraftRuleRow) -> DraftRule:
    return DraftRule(
        code=row.rule_code,
        type=RuleType(row.type),
        quote=row.quote,
        origin=Origin(row.origin),
        status=RuleStatus(row.status),
        values=dict(row.fields),
        ai_values=dict(row.ai_fields) if row.ai_fields is not None else None,
        evidence=dict(row.evidence),
        needs_input=tuple(row.needs_input),
    )


def update_draft_row(row: DraftRuleRow, rule: DraftRule) -> None:
    """Nháp sửa được; phiên bản thì không (B6)."""
    fresh = draft_row(rule)
    for name in ("fields", "needs_input", "origin", "status"):
        setattr(row, name, getattr(fresh, name))


# --- Chỗ mơ hồ ------------------------------------------------------------------------------


def point_row(point: AmbiguityPoint) -> AmbiguityPointRow:
    return AmbiguityPointRow(
        rule_code=point.rule_code,
        field=point.field,
        dimension=point.dimension.value,
        interpretations=list(point.interpretations),
        selected=list(point.selected),
        quote=point.quote,
        source=",".join(sorted(s.value for s in point.sources)),
    )


def point(row: AmbiguityPointRow) -> AmbiguityPoint:
    return AmbiguityPoint(
        rule_code=row.rule_code,
        dimension=Dimension(row.dimension),
        interpretations=tuple(row.interpretations),
        selected=tuple(row.selected),
        quote=row.quote,
        sources=frozenset(AmbiguitySource(s) for s in row.source.split(",")),
    )


# --- Tổ hợp, năng lực, cấu hình dò ----------------------------------------------------------


def combo_json(combo: Combo) -> list[list[str]]:
    return [list(item) for item in combo]


def combo_from(data: Sequence[Sequence[str]]) -> Combo:
    return tuple((str(a), str(b), str(c)) for a, b, c in data)


def capabilities_json(capabilities: Iterable[Capability]) -> list[str]:
    return sorted(c.value for c in capabilities)


def capabilities_from(data: Iterable[str]) -> frozenset[Capability]:
    return frozenset(Capability(c) for c in data)


def config_json(config: ScanConfig) -> dict[str, Any]:
    data = asdict(config)
    if data["ticks"] != HOURLY:
        data["ticks"] = list(data["ticks"])
    return data


def config_from(data: dict[str, Any]) -> ScanConfig:
    ticks = data["ticks"]
    return ScanConfig(**{**data, "ticks": ticks if ticks == HOURLY else tuple(ticks)})


# --- Kết quả máy dò ------------------------------------------------------------------------


def action_json(action: Action) -> dict[str, Any]:
    return {k: v for k, v in asdict(action).items() if v is not None}


def action_from(data: dict[str, Any]) -> Action:
    return Action(
        kind=ActionKind(data["kind"]),
        hour=data["hour"],
        recipient=data.get("recipient"),
        channel=OutChannel(data["channel"]) if data.get("channel") else None,
        amount=data.get("amount"),
        new_limit=data.get("new_limit"),
        until_hour=data.get("until_hour"),
    )


def gate_json(use: GateUse) -> dict[str, Any]:
    return {
        "step_index": use.step_index,
        "gate": use.gate.value,
        "capability": use.capability.value if use.capability else None,
    }


def gate_from(data: dict[str, Any]) -> GateUse:
    cap = data.get("capability")
    return GateUse(data["step_index"], Gate(data["gate"]), Capability(cap) if cap else None)


def result_rows(
    outcomes: Sequence[ComboOutcome],
) -> tuple[list[ComboResultRow], list[JourneyResultRow]]:
    combos, journeys = [], []
    for index, outcome in enumerate(outcomes):
        search = outcome.search
        combos.append(
            ComboResultRow(
                combo_index=index,
                combo=combo_json(outcome.combo),
                loss=search.loss,
                steps=[action_json(a) for a in search.steps],
                unblocked_rules=list(search.unblocked_rules),
                gates=[gate_json(g) for g in search.gates],
            )
        )
        for j in outcome.journeys:
            journeys.append(
                JourneyResultRow(
                    combo_index=index,
                    journey_no=j.journey_no,
                    outcome=j.outcome.value,
                    delay_hours=j.delay_hours,
                    blocked_step=j.blocked_step,
                )
            )
    return combos, journeys


def outcomes_from(
    combos: Sequence[ComboResultRow], journeys: Sequence[JourneyResultRow]
) -> tuple[ComboOutcome, ...]:
    by_combo: dict[int, list[JourneyOutcome]] = {}
    for row in journeys:
        by_combo.setdefault(row.combo_index, []).append(
            JourneyOutcome(
                row.journey_no, JourneyOutcomeKind(row.outcome), row.delay_hours, row.blocked_step
            )
        )
    out = []
    for row in sorted(combos, key=lambda r: r.combo_index):
        search = SearchResult(
            loss=row.loss,
            steps=tuple(action_from(a) for a in row.steps),
            unblocked_rules=tuple(row.unblocked_rules),
            gates=tuple(gate_from(g) for g in row.gates),
        )
        journeys_of = tuple(sorted(by_combo.get(row.combo_index, []), key=lambda j: j.journey_no))
        out.append(ComboOutcome(combo_from(row.combo), search, journeys_of))
    return tuple(out)
