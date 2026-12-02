"""Phiên bản, luật (chỉ thêm và đọc, B6), chỗ mơ hồ và điểm ngoài mô hình."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from rulegap.storage.models import AmbiguityPointRow, OutOfModelPointRow, RuleRow, Version


def add_version(
    session: Session,
    ruleset_id: int,
    parent_id: int | None,
    origin: str,
    rules: Sequence[RuleRow],
    now: datetime,
) -> Version:
    """Số phiên bản kế tiếp trong bộ luật; luật thêm cùng giao dịch."""
    current = session.scalar(
        select(func.max(Version.number)).where(Version.ruleset_id == ruleset_id)
    )
    version = Version(
        ruleset_id=ruleset_id,
        number=(current or 0) + 1,
        parent_id=parent_id,
        origin=origin,
        created_at=now,
    )
    session.add(version)
    session.flush()
    for row in rules:
        row.version_id = version.id
        session.add(row)
    session.flush()
    return version


def get_version(session: Session, version_id: int) -> Version | None:
    return session.get(Version, version_id)


def versions_of(session: Session, ruleset_id: int) -> Sequence[Version]:
    stmt = select(Version).where(Version.ruleset_id == ruleset_id).order_by(Version.number)
    return session.scalars(stmt).all()


def latest_version(session: Session, ruleset_id: int) -> Version | None:
    stmt = select(Version).where(Version.ruleset_id == ruleset_id).order_by(Version.number.desc())
    return session.scalars(stmt).first()


def rules_of(session: Session, version_id: int) -> Sequence[RuleRow]:
    stmt = select(RuleRow).where(RuleRow.version_id == version_id).order_by(RuleRow.id)
    return session.scalars(stmt).all()


def replace_points(
    session: Session,
    version_id: int,
    points: Sequence[AmbiguityPointRow],
    out_of_model: Sequence[OutOfModelPointRow],
) -> None:
    """Chỗ mơ hồ là dữ liệu của bước T3, không phải của phiên bản: tìm lại thì thay."""
    session.execute(delete(AmbiguityPointRow).where(AmbiguityPointRow.version_id == version_id))
    session.execute(delete(OutOfModelPointRow).where(OutOfModelPointRow.version_id == version_id))
    for row in (*points, *out_of_model):
        row.version_id = version_id
        session.add(row)
    session.flush()


def points_of(session: Session, version_id: int) -> Sequence[AmbiguityPointRow]:
    stmt = (
        select(AmbiguityPointRow)
        .where(AmbiguityPointRow.version_id == version_id)
        .order_by(AmbiguityPointRow.id)
    )
    return session.scalars(stmt).all()


def out_of_model_of(session: Session, version_id: int) -> Sequence[OutOfModelPointRow]:
    stmt = (
        select(OutOfModelPointRow)
        .where(OutOfModelPointRow.version_id == version_id)
        .order_by(OutOfModelPointRow.id)
    )
    return session.scalars(stmt).all()


def get_point(session: Session, point_id: int) -> AmbiguityPointRow | None:
    return session.get(AmbiguityPointRow, point_id)
