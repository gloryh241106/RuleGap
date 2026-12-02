"""T3b: AI tìm chỗ mơ hồ trên một phiên bản đã xác nhận (F4.2, F4.3, HLD 5.3)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from rulegap.ai.adapter import AiRequest
from rulegap.ai.tasks.base import as_list, json_schema, load_object, load_prompt
from rulegap.domain.quote_check import normalize, quote_in_text
from rulegap.domain.schema import (
    DIMENSIONS,
    AmbiguityPoint,
    AmbiguitySource,
    Dimension,
    RuleDoc,
)
from rulegap.settings import AiTaskConfig

OTHER = "other"


class _Point(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rule_code: str
    dimension: Literal["CD1", "CD2", "CD3", "CD4", "CD5", "other"]
    quote: str
    note: str


class AmbiguityOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    points: list[_Point]


@dataclass(frozen=True)
class AmbiguityInput:
    text: str  # văn bản đã che
    rules: tuple[RuleDoc, ...]


@dataclass(frozen=True)
class OutOfModel:
    """F4.3: điểm mơ hồ chưa được mô hình hóa, vào phần chưa kiểm."""

    quote: str
    note: str


@dataclass(frozen=True)
class AmbiguityFindings:
    points: tuple[AmbiguityPoint, ...]
    out_of_model: tuple[OutOfModel, ...]
    dropped: int  # chỗ bị loại vì không trỏ được tới câu gốc hoặc sai loại luật


class FindAmbiguities:
    name = "find_ambiguities"

    def request(self, payload: AmbiguityInput, config: AiTaskConfig) -> AiRequest:
        rules = [r.model_dump(mode="json", exclude={"origin", "status"}) for r in payload.rules]
        user = (
            "VĂN BẢN LUẬT:\n"
            f"{payload.text}\n\n"
            "LUẬT ĐÃ XÁC NHẬN (JSON):\n"
            f"{json.dumps(rules, ensure_ascii=False, sort_keys=True)}"
        )
        return AiRequest(
            system=load_prompt(self.name),
            user=user,
            schema_name="rulegap_ambiguities",
            schema=json_schema(AmbiguityOutput),
            max_tokens=config.max_tokens,
            reasoning_effort=config.reasoning_effort,
        )

    def parse(self, content: str, payload: AmbiguityInput) -> AmbiguityFindings:
        data = load_object(content, "points")
        types = {r.code: r.type for r in payload.rules}
        points: dict[tuple[str, Dimension], AmbiguityPoint] = {}
        out_of_model: list[OutOfModel] = []
        dropped = 0
        for item in as_list(data["points"]):
            try:
                point = _Point.model_validate(item)
            except ValidationError:
                dropped += 1
                continue
            # F4.2: không trỏ được tới câu gốc thì loại.
            if not quote_in_text(point.quote, payload.text):
                dropped += 1
                continue
            if point.dimension == OTHER:
                out_of_model.append(OutOfModel(normalize(point.quote), point.note))
                continue
            built = _build(point, types)
            if built is None:
                dropped += 1
            else:
                points.setdefault((built.rule_code, built.dimension), built)
        return AmbiguityFindings(tuple(points.values()), tuple(out_of_model), dropped)


def _build(point: _Point, types: dict[str, str]) -> AmbiguityPoint | None:
    """HLD 5.3: điểm mơ hồ phải hợp lệ với loại luật. Mọi cách hiểu, mặc định chọn hết."""
    dimension = Dimension(point.dimension)
    allowed_types, _, readings = DIMENSIONS[dimension]
    if types.get(point.rule_code) not in allowed_types:
        return None
    return AmbiguityPoint(
        rule_code=point.rule_code,
        dimension=dimension,
        interpretations=readings,
        selected=readings,
        quote=normalize(point.quote),
        sources=frozenset({AmbiguitySource.AI}),
    )
