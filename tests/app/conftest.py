"""Use case trên SQLite tạm, nhà cung cấp AI giả qua HTTP, lõi tính toán giả (CONVENTION 3.2)."""

import asyncio
import dataclasses
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from rulegap.app.bootstrap import build_context
from rulegap.app.context import AppContext
from rulegap.app.runner import Runner
from rulegap.app.startup import startup
from rulegap.settings import EngineMode, Settings

SEED = Path(__file__).parents[1] / "fixtures" / "seed"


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


def run_app(ctx: AppContext, body):
    """Khởi động như dịch vụ web, chạy `body(ctx)` (async), chờ mọi lần chạy xong."""

    async def main():
        await ctx.runner.start()
        await startup(ctx)
        await ctx.runner.wait_idle()
        try:
            result = await body(ctx)
            await ctx.runner.wait_idle()
            return result
        finally:
            await ctx.runner.stop()

    return asyncio.run(main())
