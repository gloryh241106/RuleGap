"""Đồ dùng chung cho mọi thư mục test (CONVENTION 3.2)."""

from datetime import UTC, datetime

import pytest

from rulegap.storage.db import Database

NOW = datetime(2026, 12, 2, 8, 0, tzinfo=UTC)


@pytest.fixture
def db(tmp_path):
    """SQLite tạm, mỗi test một tệp riêng."""
    database = Database(str(tmp_path / "test.db"))
    database.create_all()
    yield database
    database.dispose()
