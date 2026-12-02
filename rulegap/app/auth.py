"""Đăng ký, đăng nhập (F11) và giới hạn IP cho thao tác bị giới hạn (N9.3, architecture 8.3)."""

from __future__ import annotations

from rulegap.access import accounts
from rulegap.access.accounts import Principal
from rulegap.app.context import AppContext


def check_rate(ctx: AppContext, ip: str) -> None:
    """RateLimited khi IP vượt 20 thao tác bị giới hạn trong 60 giây."""
    ctx.ip_limiter.check(ip, ctx.monotonic())


def register(ctx: AppContext, username: str, password: str) -> Principal:
    return accounts.register(ctx.db, ctx.settings, username, password, ctx.now())


def login(ctx: AppContext, username: str, password: str) -> Principal:
    return accounts.authenticate(ctx.db, ctx.settings, username, password)


def current(ctx: AppContext, account_id: int | None) -> Principal | None:
    if account_id is None:
        return None
    return accounts.load_principal(ctx.db, ctx.settings, account_id)
