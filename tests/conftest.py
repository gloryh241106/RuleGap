"""Đồ dùng chung cho mọi thư mục test (CONVENTION 3.2)."""

import dataclasses
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import pytest

from rulegap.app.bootstrap import build_context
from rulegap.app.context import AppContext
from rulegap.app.runner import Runner
from rulegap.settings import EngineMode, Settings
from rulegap.storage.db import Database

NOW = datetime(2026, 12, 2, 8, 0, tzinfo=UTC)


@pytest.fixture
def db(tmp_path):
    """SQLite tạm, mỗi test một tệp riêng."""
    database = Database(str(tmp_path / "test.db"))
    database.create_all()
    yield database
    database.dispose()


@pytest.fixture
def fake_ai():
    """Nhà cung cấp AI giả chạy trên cổng ngẫu nhiên (architecture 12)."""
    from tests.fakes.ai_server import FakeAiServer

    server = FakeAiServer().start()
    yield server
    server.stop()


SEED = Path(__file__).parent / "fixtures" / "seed"


def thread_pool(workers: int) -> ThreadPoolExecutor:
    return ThreadPoolExecutor(workers)


@pytest.fixture
def make_ctx(tmp_path, fake_ai):
    def make(engine=None, **overrides) -> AppContext:
        values = {
            "database_path": str(tmp_path / "app.db"),
            "seed_dir": str(SEED),
            "engine_mode": EngineMode.FAKE,
            "gemini_api_key": "test-key",
            "ai_base_url": fake_ai.base_url,
            "ai_timeout_seconds": 0.5,
            "team_usernames": frozenset({"doi"}),
            "shared_username": "giamkhao",
            "shared_password": "matkhau-chung",
        }
        settings = Settings(**(values | overrides))
        ctx = build_context(settings)
        engine = engine or ctx.engine
        runner = Runner(ctx.db, settings, engine, ctx.now, thread_pool)
        return dataclasses.replace(ctx, engine=engine, runner=runner)

    return make


@pytest.fixture
def ctx(make_ctx):
    return make_ctx()
