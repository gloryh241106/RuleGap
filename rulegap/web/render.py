"""Dựng template Jinja với các hàm định dạng và chuỗi dùng chung."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from rulegap.web import formatting, texts
from rulegap.web.deps import csrf_token, principal_of

TEMPLATES = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
_env = TEMPLATES.env
_env.filters.update(
    money=formatting.money,
    hour=formatting.hour,
    step=formatting.step,
    journey=formatting.journey,
    combo=formatting.combo,
    sources=formatting.sources,
    ticks=formatting.ticks,
    max_steps=formatting.max_steps,
)
_env.globals.update(
    t=texts,
    field_label=formatting.field_label,
    value_label=formatting.value_label,
    allowed=formatting.allowed,
)


def render(request: Request, name: str, status_code: int = 200, **context: Any) -> HTMLResponse:
    context.setdefault("principal", principal_of(request))
    context["csrf_token"] = csrf_token(request)
    return TEMPLATES.TemplateResponse(request, name, context, status_code=status_code)
