"""Kết nối SQLite: WAL, busy_timeout 5 giây, BEGIN IMMEDIATE cho giữ chỗ (architecture 2, 6.3).

pysqlite tự mở giao dịch theo cách riêng, nên tắt nó (isolation_level=None) và tự phát
BEGIN trong sự kiện "begin". Engine mang tùy chọn sqlite_begin="IMMEDIATE" lấy khóa ghi
ngay từ đầu giao dịch.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from rulegap.storage.models import Base, dumps

__all__ = ["Database", "Session"]  # Session: kiểu cho tầng trên, không cần import SQLAlchemy


def _make_engine(path: str) -> Engine:
    engine = create_engine(
        f"sqlite:///{path}",
        json_serializer=dumps,
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _on_connect(dbapi_conn: Any, _record: Any) -> None:
        dbapi_conn.isolation_level = None
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    @event.listens_for(engine, "begin")
    def _on_begin(conn: Any) -> None:
        mode = conn.get_execution_options().get("sqlite_begin", "DEFERRED")
        conn.exec_driver_sql(f"BEGIN {mode}")

    return engine


class Database:
    def __init__(self, path: str):
        self.engine = _make_engine(path)
        self._sessions = sessionmaker(self.engine, expire_on_commit=False)
        self._immediate = sessionmaker(
            self.engine.execution_options(sqlite_begin="IMMEDIATE"), expire_on_commit=False
        )

    def create_all(self) -> None:
        Base.metadata.create_all(self.engine)

    @contextmanager
    def session(self) -> Iterator[Session]:
        """Một giao dịch: commit khi xong, rollback khi lỗi."""
        with self._sessions() as session, session.begin():
            yield session

    @contextmanager
    def immediate(self) -> Iterator[Session]:
        """Giao dịch lấy khóa ghi ngay (giữ chỗ lượt và chi phí, architecture 6.3)."""
        with self._immediate() as session, session.begin():
            yield session

    def ping(self) -> bool:
        with self._sessions() as session:
            return session.execute(text("SELECT 1")).scalar() == 1

    def dispose(self) -> None:
        self.engine.dispose()
