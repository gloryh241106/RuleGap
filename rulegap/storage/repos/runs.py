"""Lần chạy, kết quả tổ hợp, kết quả hành trình, ca hồi quy."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from rulegap.storage.models import (
    ComboResultRow,
    JourneyResultRow,
    RegressionCaseRow,
    Run,
)


def by_key(session: Session, run_key: str) -> Run | None:
    return session.scalar(select(Run).where(Run.run_key == run_key))


def add(session: Session, run: Run) -> Run:
    session.add(run)
    session.flush()
    return run


def get(session: Session, run_id: int) -> Run | None:
    return session.get(Run, run_id)


def requeue(session: Session, run: Run) -> None:
    """Lần chạy failed chạy lại cùng khóa: thử lại từ đầu (N2.4)."""
    run.status = "queued"
    run.error = None
    run.started_at = None
    run.finished_at = None
    session.flush()


def mark_running(session: Session, run_id: int, now: datetime) -> None:
    session.execute(
        update(Run).where(Run.id == run_id).values(status="running", started_at=now, error=None)
    )


def mark_failed(session: Session, run_id: int, error: str, now: datetime) -> None:
    session.execute(
        update(Run).where(Run.id == run_id).values(status="failed", error=error, finished_at=now)
    )


def save_results(
    session: Session,
    run_id: int,
    combos: Sequence[ComboResultRow],
    journeys: Sequence[JourneyResultRow],
    now: datetime,
) -> None:
    """Một giao dịch ở cuối: lần chạy lỗi không để lại kết quả dở (architecture 7.5)."""
    for row in (*combos, *journeys):
        row.run_id = run_id
        session.add(row)
    session.execute(update(Run).where(Run.id == run_id).values(status="done", finished_at=now))
    session.flush()


def reset_running(session: Session) -> int:
    """Khởi động lại: running → queued (architecture 7.4)."""
    result = session.execute(update(Run).where(Run.status == "running").values(status="queued"))
    return result.rowcount or 0


def queued_ids(session: Session) -> Sequence[int]:
    return session.scalars(select(Run.id).where(Run.status == "queued").order_by(Run.id)).all()


def combo_results(session: Session, run_id: int) -> Sequence[ComboResultRow]:
    stmt = (
        select(ComboResultRow)
        .where(ComboResultRow.run_id == run_id)
        .order_by(ComboResultRow.combo_index)
    )
    return session.scalars(stmt).all()


def combo_result(session: Session, run_id: int, combo_index: int) -> ComboResultRow | None:
    stmt = select(ComboResultRow).where(
        ComboResultRow.run_id == run_id, ComboResultRow.combo_index == combo_index
    )
    return session.scalar(stmt)


def journey_results(session: Session, run_id: int) -> Sequence[JourneyResultRow]:
    stmt = (
        select(JourneyResultRow)
        .where(JourneyResultRow.run_id == run_id)
        .order_by(JourneyResultRow.combo_index, JourneyResultRow.journey_no)
    )
    return session.scalars(stmt).all()


def runs_of_version(session: Session, version_id: int) -> Sequence[Run]:
    stmt = select(Run).where(Run.version_id == version_id).order_by(Run.id.desc())
    return session.scalars(stmt).all()


def add_regression_cases(session: Session, rows: Sequence[RegressionCaseRow]) -> None:
    session.add_all(rows)
    session.flush()


def regression_cases(session: Session, ruleset_id: int) -> Sequence[RegressionCaseRow]:
    stmt = (
        select(RegressionCaseRow)
        .where(RegressionCaseRow.ruleset_id == ruleset_id)
        .order_by(RegressionCaseRow.id)
    )
    return session.scalars(stmt).all()


def has_regression_cases_from(session: Session, run_id: int) -> bool:
    stmt = select(RegressionCaseRow.id).where(RegressionCaseRow.source_run_id == run_id)
    return session.scalar(stmt.limit(1)) is not None
