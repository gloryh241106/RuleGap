"""Lượt gọi AI, đề xuất vá, bộ đếm lượt và sổ chi phí."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from rulegap.storage.models import AiCall, PatchProposalRow, QuotaCounter, SpendLedger


def add_call(session: Session, call: AiCall) -> AiCall:
    session.add(call)
    session.flush()
    return call


def get_call(session: Session, call_id: int) -> AiCall | None:
    return session.get(AiCall, call_id)


def pending_calls(session: Session) -> Sequence[AiCall]:
    return session.scalars(select(AiCall).where(AiCall.status == "pending")).all()


def quota_row(session: Session, account_id: int, day: date) -> QuotaCounter:
    row = session.get(QuotaCounter, (account_id, day))
    if row is None:
        row = QuotaCounter(account_id=account_id, day=day, reserved=0, used=0)
        session.add(row)
        session.flush()
    return row


def ledger(session: Session) -> SpendLedger:
    row = session.get(SpendLedger, 1)
    if row is None:
        row = SpendLedger(id=1, reserved=0, actual=0)
        session.add(row)
        session.flush()
    return row


def add_patch(session: Session, row: PatchProposalRow) -> PatchProposalRow:
    session.add(row)
    session.flush()
    return row


def get_patch(session: Session, patch_id: int) -> PatchProposalRow | None:
    return session.get(PatchProposalRow, patch_id)


def patches_of(session: Session, version_id: int) -> Sequence[PatchProposalRow]:
    stmt = (
        select(PatchProposalRow)
        .where(PatchProposalRow.version_id == version_id)
        .order_by(PatchProposalRow.id)
    )
    return session.scalars(stmt).all()
