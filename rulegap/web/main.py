"""Điểm vào: uvicorn rulegap.web.main:app (1 tiến trình, architecture 2)."""

from __future__ import annotations

from rulegap.app.bootstrap import context_from_env, setup_logging
from rulegap.web.application import create_app

setup_logging()
app = create_app(context_from_env())
