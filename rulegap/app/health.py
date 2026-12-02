"""GET /health (architecture 9.2): CSDL trả lời SELECT 1 và pool tính toán còn sống."""

from __future__ import annotations

from rulegap.app.context import AppContext


def healthy(ctx: AppContext) -> bool:
    try:
        database_ok = ctx.db.ping()
    except Exception:  # noqa: BLE001 - mọi lỗi CSDL đều là "không khỏe"; cron sẽ khởi động lại
        return False
    return database_ok and ctx.runner.healthy()
