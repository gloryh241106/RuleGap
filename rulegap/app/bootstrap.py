"""Dựng AppContext từ Settings: nơi duy nhất chọn đồ thật hay đồ giả."""

from __future__ import annotations

import json
import logging
import sys
import time
from datetime import UTC, datetime

from rulegap.access.ip_limit import IpRateLimiter
from rulegap.ai.adapter import OpenAiCompatProvider
from rulegap.ai.gateway import AiGateway
from rulegap.app import engine_port
from rulegap.app.context import AppContext
from rulegap.app.runner import Runner
from rulegap.settings import Settings
from rulegap.storage.db import Database


def utc_now() -> datetime:
    return datetime.now(UTC)


def build_context(settings: Settings) -> AppContext:
    db = Database(settings.database_path)
    engine = engine_port.select(settings.engine_mode)
    provider = None
    if settings.gemini_api_key:
        provider = OpenAiCompatProvider(
            settings.ai_base_url,
            settings.gemini_api_key,
            settings.ai_model,
            # httpx dừng sau gateway một chút: gateway quyết định lúc nào là quá 60 giây.
            settings.ai_timeout_seconds + 5,
        )
    return AppContext(
        settings=settings,
        db=db,
        engine=engine,
        gateway=AiGateway(provider, db, settings, utc_now),
        runner=Runner(db, settings, engine, utc_now),
        ip_limiter=IpRateLimiter(settings.ip_limit, settings.ip_window_seconds),
        now=utc_now,
        monotonic=time.monotonic,
    )


def context_from_env() -> AppContext:
    return build_context(Settings.from_env())


class JsonFormatter(logging.Formatter):
    """Nhật ký JSON một dòng (architecture 9.1). Thông điệp đã là JSON thì giữ nguyên."""

    def format(self, record: logging.LogRecord) -> str:
        message = record.getMessage()
        try:
            payload = json.loads(message)
            if not isinstance(payload, dict):
                raise ValueError
        except ValueError:
            payload = {"message": message}
        payload = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            **payload,
        }
        if record.exc_info:
            payload["error"] = self.formatException(record.exc_info).splitlines()[-1]
        return json.dumps(payload, ensure_ascii=False)


def setup_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(logging.INFO)
