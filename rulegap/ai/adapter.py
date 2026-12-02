"""Bộ chuyển đổi nhà cung cấp AI (HLD 2.1, N5.1).

Chỉ tệp này biết giao thức chat completions tương thích OpenAI mà điểm cuối Gemini dùng
(architecture 2). Đổi mô hình hay nhà cung cấp: sửa cấu hình và tệp này.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Protocol

import httpx


@dataclass(frozen=True)
class AiRequest:
    system: str
    user: str
    schema_name: str
    schema: dict[str, Any]
    max_tokens: int  # kể cả token suy luận
    reasoning_effort: str


@dataclass(frozen=True)
class AiResponse:
    content: str
    input_tokens: int
    output_tokens: int  # kể cả token suy luận


class ProviderTimeout(Exception):
    pass


class ProviderBusy(Exception):
    """HTTP 429: không thử lại liên tục (T4)."""


class ProviderError(Exception):
    pass


class AiProvider(Protocol):
    model: str

    async def complete(self, request: AiRequest) -> AiResponse: ...


class OpenAiCompatProvider:
    def __init__(self, base_url: str, api_key: str, model: str, timeout_seconds: float):
        self.model = model
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._headers = {"Authorization": f"Bearer {api_key}"}
        self._timeout = timeout_seconds

    def _body(self, request: AiRequest) -> dict[str, Any]:
        return {
            "model": self.model,
            "messages": [
                {"role": "system", "content": request.system},
                {"role": "user", "content": request.user},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": request.schema_name,
                    "schema": request.schema,
                    "strict": True,
                },
            },
            "max_tokens": request.max_tokens,
            "reasoning_effort": request.reasoning_effort,
        }

    async def complete(self, request: AiRequest) -> AiResponse:
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(
                    self._url, json=self._body(request), headers=self._headers
                )
        except httpx.TimeoutException as err:
            raise ProviderTimeout from err
        except httpx.HTTPError as err:
            raise ProviderError(type(err).__name__) from err
        if response.status_code == 429:
            raise ProviderBusy
        if response.status_code != 200:
            raise ProviderError(f"HTTP {response.status_code}")
        return _parse(response.text)


def _parse(body: str) -> AiResponse:
    try:
        data = json.loads(body)
        content = data["choices"][0]["message"]["content"] or ""
        usage = data.get("usage") or {}
    except (ValueError, KeyError, IndexError, TypeError) as err:
        raise ProviderError("phản hồi không đúng dạng chat completions") from err
    prompt = int(usage.get("prompt_tokens") or 0)
    completion = int(usage.get("completion_tokens") or 0)
    total = int(usage.get("total_tokens") or 0)
    # Token suy luận có thể không nằm trong completion_tokens; total − prompt thì có.
    return AiResponse(content, prompt, max(completion, total - prompt))
