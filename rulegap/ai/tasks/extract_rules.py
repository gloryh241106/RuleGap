"""T1: chuyển văn bản luật đã che thành luật theo lược đồ (F2, HLD 5.2).

Tác vụ này chỉ kiểm lược đồ từng phần tử. Kiểm trích dẫn, đọc số tiền và đặt *chưa rõ* là
việc của domain.draft.from_extraction, do use case gọi (architecture 7.2).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError

from rulegap.ai.adapter import AiRequest
from rulegap.ai.tasks.base import SchemaInvalid, as_list, json_schema, load_object, load_prompt
from rulegap.domain.draft import SCHEMA_ERROR_REASON, ExtractedRule, Unrepresentable
from rulegap.settings import AiTaskConfig


class _Unrepresentable(BaseModel):
    model_config = ConfigDict(extra="forbid")
    quote: str
    reason: str


class ExtractionOutput(BaseModel):
    """Lược đồ gửi cho nhà cung cấp."""

    model_config = ConfigDict(extra="forbid")
    rules: list[ExtractedRule]
    unrepresentable: list[_Unrepresentable]
    not_rule: list[str]


@dataclass(frozen=True)
class Extraction:
    rules: tuple[ExtractedRule, ...]
    unrepresentable: tuple[Unrepresentable, ...]  # câu ngoài lược đồ (F2.2) và luật sai (F2.6)
    not_rule: tuple[str, ...]


class ExtractRules:
    name = "extract_rules"

    def request(self, payload: str, config: AiTaskConfig) -> AiRequest:
        return AiRequest(
            system=load_prompt(self.name),
            user=payload,
            schema_name="rulegap_extraction",
            schema=json_schema(ExtractionOutput),
            max_tokens=config.max_tokens,
            reasoning_effort=config.reasoning_effort,
        )

    def parse(self, content: str, payload: str) -> Extraction:
        data = load_object(content, "rules")
        raw_rules = data["rules"]
        rules, broken = [], []
        for item in raw_rules:
            try:
                rules.append(ExtractedRule.model_validate(item))
            except ValidationError:
                quote = item.get("quote") if isinstance(item, dict) else None
                broken.append(Unrepresentable(quote=str(quote or ""), reason=SCHEMA_ERROR_REASON))
        unrep = _items(data.get("unrepresentable"))
        if raw_rules and not rules and not unrep:
            raise SchemaInvalid("mọi luật đều sai lược đồ")
        not_rule = tuple(s for s in as_list(data.get("not_rule")) if isinstance(s, str))
        kept = tuple(b for b in broken if b.quote)
        return Extraction(tuple(rules), (*unrep, *kept), not_rule)


def _items(raw: Any) -> tuple[Unrepresentable, ...]:
    out = []
    for item in as_list(raw):
        try:
            parsed = _Unrepresentable.model_validate(item)
        except ValidationError:
            continue
        out.append(Unrepresentable(quote=parsed.quote, reason=parsed.reason))
    return tuple(out)
