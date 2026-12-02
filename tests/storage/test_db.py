"""Lưu trữ: SQLite WAL, JSON chuẩn hóa, phiên bản bất biến (architecture 6)."""

import pytest
from sqlalchemy import text

from rulegap.storage.models import ImmutableRowError, RuleRow, RuleSet, dumps
from rulegap.storage.repos import rulesets, versions
from tests.conftest import NOW


def _ruleset(db) -> int:
    with db.session() as s:
        return rulesets.add_ruleset(s, RuleSet(origin="paste", created_at=NOW)).id


def _rule(code: str) -> RuleRow:
    return RuleRow(
        rule_code=code,
        type="NQ",
        fields={"known_def": "any"},
        quote="q",
        evidence={},
        origin="ai",
        label="ai_suggested",
    )


def test_database_uses_wal_and_busy_timeout(db):
    with db.engine.connect() as conn:
        assert conn.exec_driver_sql("PRAGMA journal_mode").scalar() == "wal"
        assert conn.exec_driver_sql("PRAGMA busy_timeout").scalar() == 5000


def test_json_is_canonical_sorted_compact():
    assert dumps({"b": 1, "a": [1, 2], "c": "đ"}) == '{"a":[1,2],"b":1,"c":"đ"}'


def test_version_numbers_increase_per_ruleset(db):
    rs = _ruleset(db)
    with db.session() as s:
        v1 = versions.add_version(s, rs, None, "extract", [_rule("R1")], NOW)
        v2 = versions.add_version(s, rs, v1.id, "patch", [_rule("R1")], NOW)
    assert (v1.number, v2.number) == (1, 2)


def test_b6_version_and_rule_rows_cannot_be_updated(db):
    rs = _ruleset(db)
    with db.session() as s:
        version = versions.add_version(s, rs, None, "extract", [_rule("R1")], NOW)
    with pytest.raises(ImmutableRowError), db.session() as s:
        row = versions.rules_of(s, version.id)[0]
        row.quote = "đổi"
        s.flush()


def test_failed_transaction_leaves_nothing(db):
    with pytest.raises(RuntimeError), db.session() as s:
        rulesets.add_ruleset(s, RuleSet(origin="paste", created_at=NOW))
        raise RuntimeError
    with db.session() as s:
        assert s.execute(text("SELECT count(*) FROM ruleset")).scalar() == 0


def test_immediate_transaction_commits(db):
    with db.immediate() as s:
        rulesets.add_ruleset(s, RuleSet(origin="paste", created_at=NOW))
    with db.session() as s:
        assert s.execute(text("SELECT count(*) FROM ruleset")).scalar() == 1


def test_datetimes_come_back_in_utc(db):
    rs = _ruleset(db)
    with db.session() as s:
        assert rulesets.get_ruleset(s, rs).created_at == NOW
