"""Tài khoản."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from rulegap.storage.models import Account


def by_username(session: Session, username: str) -> Account | None:
    return session.scalar(select(Account).where(Account.username == username))


def get(session: Session, account_id: int) -> Account | None:
    return session.get(Account, account_id)


def add(
    session: Session, username: str, password_hash: str, is_shared: bool, now: datetime
) -> Account:
    account = Account(
        username=username, password_hash=password_hash, is_shared=is_shared, created_at=now
    )
    session.add(account)
    session.flush()
    return account
