"""Use case trên SQLite tạm, nhà cung cấp AI giả qua HTTP, lõi tính toán giả (CONVENTION 3.2)."""

import asyncio

from rulegap.app.context import AppContext
from rulegap.app.startup import startup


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
