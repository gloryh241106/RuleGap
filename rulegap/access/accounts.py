"""Tài khoản, đăng ký, đăng nhập (F11, HLD 6.1). Mật khẩu băm bằng Argon2."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from rulegap.settings import Settings
from rulegap.storage.db import Database
from rulegap.storage.repos import accounts

_HASHER = PasswordHasher()
_USERNAME = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")
MIN_PASSWORD = 8


class InvalidUsername(Exception):
    pass


class WeakPassword(Exception):
    pass


class UsernameTaken(Exception):
    pass


class InvalidCredentials(Exception):
    pass


@dataclass(frozen=True)
class Principal:
    """Người đang đăng nhập, như các tầng trên nhìn thấy."""

    account_id: int
    username: str
    is_shared: bool
    is_team: bool


def _principal(account_id: int, username: str, is_shared: bool, settings: Settings) -> Principal:
    # Tài khoản chung không bao giờ là tài khoản đội (architecture 8.1).
    is_team = settings.is_team(username) and not is_shared
    return Principal(account_id, username, is_shared, is_team)


def register(
    db: Database, settings: Settings, username: str, password: str, now: datetime
) -> Principal:
    """F11.2: dùng được ngay, không xác minh email."""
    username = username.strip()
    if not _USERNAME.match(username):
        raise InvalidUsername(username)
    if len(password) < MIN_PASSWORD:
        raise WeakPassword
    with db.immediate() as session:
        if accounts.by_username(session, username) is not None:
            raise UsernameTaken(username)
        account = accounts.add(session, username, _HASHER.hash(password), False, now)
        return _principal(account.id, account.username, account.is_shared, settings)


def authenticate(db: Database, settings: Settings, username: str, password: str) -> Principal:
    with db.session() as session:
        account = accounts.by_username(session, username.strip())
        if account is None:
            _HASHER.hash(password)  # cùng thời gian xử lý khi tên không tồn tại
            raise InvalidCredentials
        try:
            _HASHER.verify(account.password_hash, password)
        except (VerificationError, InvalidHashError) as err:
            raise InvalidCredentials from err
        if _HASHER.check_needs_rehash(account.password_hash):
            account.password_hash = _HASHER.hash(password)
        return _principal(account.id, account.username, account.is_shared, settings)


def load_principal(db: Database, settings: Settings, account_id: int) -> Principal | None:
    with db.session() as session:
        account = accounts.get(session, account_id)
        if account is None:
            return None
        return _principal(account.id, account.username, account.is_shared, settings)


def ensure_shared_account(db: Database, settings: Settings, now: datetime) -> None:
    """Tài khoản giám khảo chung từ SHARED_USERNAME, SHARED_PASSWORD (F11.1)."""
    if not (settings.shared_username and settings.shared_password):
        return
    with db.immediate() as session:
        account = accounts.by_username(session, settings.shared_username)
        if account is None:
            hashed = _HASHER.hash(settings.shared_password)
            accounts.add(session, settings.shared_username, hashed, True, now)
            return
        account.is_shared = True
        try:
            _HASHER.verify(account.password_hash, settings.shared_password)
        except (VerificationError, InvalidHashError):
            account.password_hash = _HASHER.hash(settings.shared_password)
