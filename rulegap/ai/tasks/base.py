"""Khung chung của một tác vụ AI: câu lệnh, lược đồ đầu ra, bộ kiểm sau (HLD 2.1, 5.1)."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, Protocol

from pydantic import BaseModel

from rulegap.ai.adapter import AiRequest
from rulegap.settings import AiTaskConfig

PROMPTS = Path(__file__).parents[1] / "prompts"


class SchemaInvalid(Exception):
    """Đầu ra sai toàn bộ: không đọc được hoặc không phần tử nào đúng lược đồ (F2.6)."""


class AiTask[P, R](Protocol):
    name: str

    def request(self, payload: P, config: AiTaskConfig) -> AiRequest: ...

    def parse(self, content: str, payload: P) -> R:
        """Kiểm theo từng phần tử; SchemaInvalid khi sai toàn bộ."""
        ...


def load_prompt(name: str) -> str:
    return (PROMPTS / f"{name}.md").read_text(encoding="utf-8")


def json_schema(model: type[BaseModel]) -> dict[str, Any]:
    """Lược đồ JSON phẳng: bỏ $ref và title, để nhà cung cấp dễ tuân theo."""
    schema = model.model_json_schema()
    defs = schema.pop("$defs", {})

    def inline(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                return inline(copy.deepcopy(defs[node["$ref"].rsplit("/", 1)[-1]]))
            out = {k: inline(v) for k, v in node.items() if k not in ("title", "default")}
            if "properties" in out:
                # Chế độ strict đòi mọi trường có mặt; trường tùy chọn đã cho phép null.
                out["required"] = list(out["properties"])
            return out
        if isinstance(node, list):
            return [inline(v) for v in node]
        return node

    return inline(schema)


def load_object(content: str, key: str) -> dict[str, Any]:
    """Đọc JSON, đòi một object có danh sách `key`; sai thì SchemaInvalid."""
    try:
        data = json.loads(content)
    except ValueError as err:
        raise SchemaInvalid("không phải JSON") from err
    if not isinstance(data, dict) or not isinstance(data.get(key), list):
        raise SchemaInvalid(f"thiếu danh sách {key}")
    return data


def as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []
