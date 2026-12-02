"""T10: AI đề xuất tối đa 3 bản vá theo lược đồ (F8.1, F8.3, HLD 5.4).

Hiệu quả của bản vá do máy dò kiểm khi chạy lại (F8.5); AI không tính số mất (N3, X5).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from rulegap.ai.adapter import AiRequest
from rulegap.ai.tasks.base import as_list, json_schema, load_object, load_prompt
from rulegap.domain.draft import (
    FIELD_SPECS,
    RULE_ADAPTER,
    PatchChange,
    next_code,
    patch_errors,
)
from rulegap.domain.schema import Origin, RuleDoc, RuleStatus
from rulegap.engine.types import (
    AppliesTo,
    AuthMethod,
    ChannelScope,
    Comparison,
    KnownDef,
    RuleType,
    Scope,
    Trigger,
    WindowKind,
    XtCondition,
)
from rulegap.settings import AiTaskConfig

MAX_PATCHES = 3  # F8.1


class _PatchRule(BaseModel):
    """Luật trong bản vá: giá trị cụ thể, không có *chưa rõ* (HLD 5.4)."""

    model_config = ConfigDict(extra="forbid")
    code: str | None
    type: Literal["HM", "NQ", "DH", "CH", "XT"]
    amount: int | None
    comparison: Comparison | None
    scope: Scope | None
    window_hours: int | None
    window_kind: WindowKind | None
    channels: ChannelScope | None
    applies_to: AppliesTo | None
    known_def: KnownDef | None
    max_limit: int | None
    mode: str | None
    delay_hours: int | None
    trigger: Trigger | None
    hours: int | None
    cap: int | None
    condition: XtCondition | None
    threshold: int | None
    methods: list[AuthMethod] | None


class _Change(BaseModel):
    model_config = ConfigDict(extra="forbid")
    op: Literal["add", "modify"]
    rule: _PatchRule


class _Patch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sentence_vi: str
    targets: list[int]
    changes: list[_Change]


class PatchOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    patches: list[_Patch]


@dataclass(frozen=True)
class GapSummary:
    combo_index: int
    loss: int
    culprits: tuple[tuple[str, str, str], ...]  # (mã luật, điểm mơ hồ, cách hiểu)


@dataclass(frozen=True)
class PatchInput:
    text: str | None
    rules: tuple[RuleDoc, ...]
    gaps: tuple[GapSummary, ...]


@dataclass(frozen=True)
class ProposedPatch:
    changes: tuple[PatchChange, ...]
    sentence_vi: str
    targets: tuple[int, ...]


@dataclass(frozen=True)
class PatchProposals:
    patches: tuple[ProposedPatch, ...]
    rejected: int  # F8.3


class ProposePatches:
    name = "propose_patches"

    def request(self, payload: PatchInput, config: AiTaskConfig) -> AiRequest:
        rules = [r.model_dump(mode="json", exclude={"origin", "status"}) for r in payload.rules]
        gaps = [
            {
                "combo_index": g.combo_index,
                "loss": g.loss,
                "culprits": [list(c) for c in g.culprits],
            }
            for g in payload.gaps
        ]
        user = (
            f"VĂN BẢN LUẬT:\n{payload.text or '(không có)'}\n\n"
            f"LUẬT HIỆN TẠI (JSON):\n{json.dumps(rules, ensure_ascii=False, sort_keys=True)}\n\n"
            f"LỖ HỔNG (JSON):\n{json.dumps(gaps, ensure_ascii=False)}"
        )
        return AiRequest(
            system=load_prompt(self.name),
            user=user,
            schema_name="rulegap_patches",
            schema=json_schema(PatchOutput),
            max_tokens=config.max_tokens,
            reasoning_effort=config.reasoning_effort,
        )

    def parse(self, content: str, payload: PatchInput) -> PatchProposals:
        data = load_object(content, "patches")
        base_codes = [r.code for r in payload.rules]
        valid_targets = {g.combo_index for g in payload.gaps}
        accepted: list[ProposedPatch] = []
        rejected = 0
        for item in as_list(data["patches"]):
            patch = _convert(item, base_codes, valid_targets)
            if patch is None:
                rejected += 1
            elif len(accepted) < MAX_PATCHES:
                accepted.append(patch)
        return PatchProposals(tuple(accepted), rejected)


def _convert(item: Any, base_codes: list[str], targets: set[int]) -> ProposedPatch | None:
    try:
        patch = _Patch.model_validate(item)
    except ValidationError:
        return None
    sentence = patch.sentence_vi.strip()
    if not sentence or not patch.changes:
        return None
    codes = list(base_codes)
    changes = []
    for change in patch.changes:
        code = change.rule.code if change.op == "modify" else next_code(codes)
        doc = _rule_doc(change.rule, code, sentence)
        if doc is None:
            return None
        codes.append(doc.code)
        changes.append(PatchChange(op=change.op, rule=doc))
    if patch_errors(changes, base_codes):
        return None
    chosen = tuple(sorted({t for t in patch.targets if t in targets}))
    return ProposedPatch(tuple(changes), sentence, chosen)


def _rule_doc(rule: _PatchRule, code: str | None, sentence: str) -> RuleDoc | None:
    if code is None:
        return None
    rule_type = RuleType(rule.type)
    names = {spec.name for spec in FIELD_SPECS[rule_type]}
    values = {k: v for k, v in rule.model_dump(mode="json").items() if k in names}
    data = {
        **values,
        "code": code,
        "type": rule.type,
        "quote": sentence,  # luật do bản vá tạo: câu gốc là câu tiếng Việt của bản vá (spec 3.2)
        "origin": Origin.PATCH.value,
        "status": RuleStatus.CONFIRMED.value,
    }
    try:
        doc = RULE_ADAPTER.validate_python(data)
    except ValidationError:
        return None
    # Bản vá phải đủ trường để tạo phiên bản mới ngay sau khi người xác nhận (HLD 5.4).
    return None if doc.missing_fields() else doc
