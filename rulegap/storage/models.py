"""Mô hình SQLAlchemy theo architecture 6.1. Người giữ: Hùng.

Thêm so với sơ đồ 6.1 (ghi lại ở docs/product-plan.md):
- ruleset.title, ruleset.sample_key: tên hiển thị và khóa mẫu trong seed/.
- draft_rule.needs_input: trường *cần nhập lại* (F2.8).
- ai_call.quota_day: ngày của lượt đang giữ chỗ, để hoàn lượt khi khởi động (HLD 6.3).
- run.total_combos, run.created_at: F5.1 và thứ tự gửi lại.
- patch_proposal.result_version_id: phiên bản tạo ra khi xác nhận bản vá (F8.5).
"""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
    event,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


def dumps(value: Any) -> str:
    """Dạng JSON chuẩn hóa: khóa sắp xếp, không khoảng trắng thừa (architecture 6.2)."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


class UtcDateTime(TypeDecorator[datetime]):
    """Lưu UTC không múi giờ trong SQLite, đọc ra datetime có múi giờ UTC."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Any) -> datetime | None:
        if value is None:
            return None
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect: Any) -> datetime | None:
        return None if value is None else value.replace(tzinfo=UTC)


class Base(DeclarativeBase):
    type_annotation_map = {datetime: UtcDateTime, dict[str, Any]: JSON, list[Any]: JSON}


class Account(Base):
    __tablename__ = "account"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    is_shared: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime]


class RuleSet(Base):
    __tablename__ = "ruleset"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("account.id"))
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False)
    sample_key: Mapped[str | None] = mapped_column(String(64), unique=True)
    title: Mapped[str | None] = mapped_column(String(200))
    origin: Mapped[str] = mapped_column(String(16))  # paste | team_import
    source_text_masked: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime]


class Draft(Base):
    __tablename__ = "draft"
    id: Mapped[int] = mapped_column(primary_key=True)
    ruleset_id: Mapped[int] = mapped_column(ForeignKey("ruleset.id"), index=True)
    base_version_id: Mapped[int | None] = mapped_column(ForeignKey("version.id"))
    status: Mapped[str] = mapped_column(String(16), default="open")  # open | confirmed
    created_at: Mapped[datetime]


class DraftRuleRow(Base):
    __tablename__ = "draft_rule"
    id: Mapped[int] = mapped_column(primary_key=True)
    draft_id: Mapped[int] = mapped_column(ForeignKey("draft.id"), index=True)
    rule_code: Mapped[str] = mapped_column(String(16))
    type: Mapped[str] = mapped_column(String(4))
    fields: Mapped[dict[str, Any]]
    ai_fields: Mapped[dict[str, Any] | None]
    quote: Mapped[str] = mapped_column(Text)
    evidence: Mapped[dict[str, Any]]
    needs_input: Mapped[list[Any]]
    origin: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16))


class Version(Base):
    """Bất biến (B6): không có câu UPDATE nào, xem _forbid_update."""

    __tablename__ = "version"
    __table_args__ = (UniqueConstraint("ruleset_id", "number"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    ruleset_id: Mapped[int] = mapped_column(ForeignKey("ruleset.id"), index=True)
    number: Mapped[int] = mapped_column(Integer)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("version.id"))
    origin: Mapped[str] = mapped_column(String(16))  # extract | team_import | edit | patch
    created_at: Mapped[datetime]


class RuleRow(Base):
    """Bất biến (B6)."""

    __tablename__ = "rule"
    id: Mapped[int] = mapped_column(primary_key=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("version.id"), index=True)
    rule_code: Mapped[str] = mapped_column(String(16))
    type: Mapped[str] = mapped_column(String(4))
    fields: Mapped[dict[str, Any]]
    quote: Mapped[str] = mapped_column(Text)
    evidence: Mapped[dict[str, Any]]
    origin: Mapped[str] = mapped_column(String(16))
    label: Mapped[str | None] = mapped_column(String(16))


class SentenceRow(Base):
    __tablename__ = "sentence"
    id: Mapped[int] = mapped_column(primary_key=True)
    ruleset_id: Mapped[int] = mapped_column(ForeignKey("ruleset.id"), index=True)
    idx: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(16))
    reason: Mapped[str | None] = mapped_column(Text)
    rule_code: Mapped[str | None] = mapped_column(String(16))


class AmbiguityPointRow(Base):
    __tablename__ = "ambiguity_point"
    id: Mapped[int] = mapped_column(primary_key=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("version.id"), index=True)
    rule_code: Mapped[str] = mapped_column(String(16))
    field: Mapped[str] = mapped_column(String(32))
    dimension: Mapped[str] = mapped_column(String(4))
    interpretations: Mapped[list[Any]]
    selected: Mapped[list[Any]]
    quote: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(16))  # "catalog", "ai" hoặc "ai,catalog"


class OutOfModelPointRow(Base):
    __tablename__ = "out_of_model_point"
    id: Mapped[int] = mapped_column(primary_key=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("version.id"), index=True)
    quote: Mapped[str] = mapped_column(Text)
    note: Mapped[str] = mapped_column(Text)


class AiCall(Base):
    __tablename__ = "ai_call"
    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("account.id"))
    ruleset_id: Mapped[int | None] = mapped_column(ForeignKey("ruleset.id"))
    task: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16))  # pending | ok | timeout | error
    raw_output: Mapped[str | None] = mapped_column(Text)
    cost_reserved: Mapped[int] = mapped_column(Integer)
    cost_actual: Mapped[int | None] = mapped_column(Integer)
    counted: Mapped[bool] = mapped_column(Boolean)
    quota_day: Mapped[date | None] = mapped_column(Date)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime]


class Run(Base):
    __tablename__ = "run"
    id: Mapped[int] = mapped_column(primary_key=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("version.id"), index=True)
    run_key: Mapped[str] = mapped_column(String(64), unique=True)
    combos: Mapped[list[Any]]
    capabilities: Mapped[list[Any]]
    scan_config: Mapped[dict[str, Any]]
    journey_set: Mapped[str] = mapped_column(String(32))
    engine_version: Mapped[str] = mapped_column(String(64))
    total_combos: Mapped[int] = mapped_column(Integer)
    truncated: Mapped[list[Any]]
    status: Mapped[str] = mapped_column(String(16))  # queued | running | done | failed
    created_at: Mapped[datetime]
    started_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]
    error: Mapped[str | None] = mapped_column(Text)


class ComboResultRow(Base):
    __tablename__ = "combo_result"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("run.id"), index=True)
    combo_index: Mapped[int] = mapped_column(Integer)
    combo: Mapped[list[Any]]
    loss: Mapped[int] = mapped_column(Integer)
    steps: Mapped[list[Any]]
    unblocked_rules: Mapped[list[Any]]
    gates: Mapped[list[Any]]


class JourneyResultRow(Base):
    __tablename__ = "journey_result"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("run.id"), index=True)
    combo_index: Mapped[int] = mapped_column(Integer)
    journey_no: Mapped[int] = mapped_column(Integer)
    outcome: Mapped[str] = mapped_column(String(16))
    delay_hours: Mapped[int | None] = mapped_column(Integer)
    blocked_step: Mapped[int | None] = mapped_column(Integer)


class PatchProposalRow(Base):
    __tablename__ = "patch_proposal"
    id: Mapped[int] = mapped_column(primary_key=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("version.id"), index=True)
    ai_call_id: Mapped[int | None] = mapped_column(ForeignKey("ai_call.id"))
    changes: Mapped[list[Any]]
    sentence_vi: Mapped[str] = mapped_column(Text)
    targets: Mapped[list[Any]]
    status: Mapped[str] = mapped_column(String(16))  # proposed | confirmed
    result_version_id: Mapped[int | None] = mapped_column(ForeignKey("version.id"))


class RegressionCaseRow(Base):
    __tablename__ = "regression_case"
    id: Mapped[int] = mapped_column(primary_key=True)
    ruleset_id: Mapped[int] = mapped_column(ForeignKey("ruleset.id"), index=True)
    source_run_id: Mapped[int] = mapped_column(ForeignKey("run.id"))
    combo: Mapped[list[Any]]
    steps: Mapped[list[Any]]
    loss: Mapped[int] = mapped_column(Integer)


class QuotaCounter(Base):
    __tablename__ = "quota_counter"
    account_id: Mapped[int] = mapped_column(ForeignKey("account.id"), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    reserved: Mapped[int] = mapped_column(Integer, default=0)
    used: Mapped[int] = mapped_column(Integer, default=0)


class SpendLedger(Base):
    __tablename__ = "spend_ledger"
    id: Mapped[int] = mapped_column(primary_key=True)  # đúng một hàng, id = 1
    reserved: Mapped[int] = mapped_column(Integer, default=0)
    actual: Mapped[int] = mapped_column(Integer, default=0)


class ImmutableRowError(Exception):
    """B6: phiên bản và luật không bao giờ được sửa."""


@event.listens_for(Session, "before_flush")
def _forbid_update(session: Session, flush_context: Any, instances: Any) -> None:
    for obj in session.dirty:
        if isinstance(obj, Version | RuleRow) and session.is_modified(obj):
            raise ImmutableRowError(type(obj).__name__)
