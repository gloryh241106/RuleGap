"""Bộ luật, bộ luật nháp, luật nháp và câu đã phân loại."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from rulegap.storage.models import Draft, DraftRuleRow, RuleSet, SentenceRow


def add_ruleset(session: Session, ruleset: RuleSet) -> RuleSet:
    session.add(ruleset)
    session.flush()
    return ruleset


def get_ruleset(session: Session, ruleset_id: int) -> RuleSet | None:
    return session.get(RuleSet, ruleset_id)


def owned_by(session: Session, owner_id: int) -> Sequence[RuleSet]:
    stmt = select(RuleSet).where(RuleSet.owner_id == owner_id).order_by(RuleSet.id.desc())
    return session.scalars(stmt).all()


def samples(session: Session) -> Sequence[RuleSet]:
    stmt = select(RuleSet).where(RuleSet.is_sample.is_(True)).order_by(RuleSet.id)
    return session.scalars(stmt).all()


def sample_by_key(session: Session, key: str) -> RuleSet | None:
    return session.scalar(select(RuleSet).where(RuleSet.sample_key == key))


def add_draft(
    session: Session,
    ruleset_id: int,
    base_version_id: int | None,
    rules: Sequence[DraftRuleRow],
    now: datetime,
) -> Draft:
    draft = Draft(ruleset_id=ruleset_id, base_version_id=base_version_id, created_at=now)
    session.add(draft)
    session.flush()
    for row in rules:
        row.draft_id = draft.id
        session.add(row)
    session.flush()
    return draft


def get_draft(session: Session, draft_id: int) -> Draft | None:
    return session.get(Draft, draft_id)


def open_draft_of(session: Session, ruleset_id: int) -> Draft | None:
    stmt = (
        select(Draft)
        .where(Draft.ruleset_id == ruleset_id, Draft.status == "open")
        .order_by(Draft.id.desc())
    )
    return session.scalars(stmt).first()


def draft_rules(session: Session, draft_id: int) -> Sequence[DraftRuleRow]:
    stmt = select(DraftRuleRow).where(DraftRuleRow.draft_id == draft_id).order_by(DraftRuleRow.id)
    return session.scalars(stmt).all()


def draft_rule(session: Session, draft_id: int, code: str) -> DraftRuleRow | None:
    stmt = select(DraftRuleRow).where(
        DraftRuleRow.draft_id == draft_id, DraftRuleRow.rule_code == code
    )
    return session.scalar(stmt)


def replace_sentences(session: Session, ruleset_id: int, rows: Sequence[SentenceRow]) -> None:
    session.execute(delete(SentenceRow).where(SentenceRow.ruleset_id == ruleset_id))
    for row in rows:
        row.ruleset_id = ruleset_id
        session.add(row)
    session.flush()


def sentences(session: Session, ruleset_id: int) -> Sequence[SentenceRow]:
    stmt = select(SentenceRow).where(SentenceRow.ruleset_id == ruleset_id).order_by(SentenceRow.idx)
    return session.scalars(stmt).all()
