"""HLD: XacNhanLuat. Xem, sửa, xác nhận, bỏ từng luật; tạo phiên bản (F2.2–F2.4, F2.9, F3)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from rulegap.access.accounts import Principal
from rulegap.access.permissions import Action, Kind, NotFound, Ref, authorize
from rulegap.app import codec
from rulegap.app.context import AppContext
from rulegap.app.points import store_initial_points
from rulegap.domain import draft as drafting
from rulegap.domain.confirm import confirm
from rulegap.domain.schema import RuleStatus
from rulegap.domain.sentences import SentenceCategory
from rulegap.storage.db import Session
from rulegap.storage.models import Draft
from rulegap.storage.repos import rulesets, versions


@dataclass(frozen=True)
class FieldView:
    name: str
    kind: str  # money | hours | choice | multi
    options: tuple[str, ...]
    low: int | None
    high: int | None
    value: Any
    ai_value: Any
    evidence: str | None  # đoạn chữ gốc để so (F2.7, F2.12)
    blocking: bool  # còn chặn xác nhận


@dataclass(frozen=True)
class DraftRuleView:
    code: str
    type: str
    quote: str
    origin: str
    status: str
    label: str | None
    fields: tuple[FieldView, ...]
    problems: tuple[str, ...]


@dataclass(frozen=True)
class SentenceView:
    text: str
    reason: str | None


@dataclass(frozen=True)
class DraftView:
    draft_id: int
    ruleset_id: int
    title: str | None
    status: str  # open | confirmed
    rules: tuple[DraftRuleView, ...]
    conflicts: tuple[tuple[str, str], ...]  # F2.9
    unrepresentable: tuple[SentenceView, ...]  # F2.2
    unprocessed: tuple[SentenceView, ...]  # HLD 5.2: câu chưa được xử lý
    unconfirmed: int  # F3.1
    can_confirm: bool
    no_rules: bool  # F2.3 hoặc F2.4
    all_unrepresentable: bool  # F2.4
    version_id: int | None  # khi đã xác nhận


def _rule_view(rule: drafting.DraftRule) -> DraftRuleView:
    problems = rule.problems()
    fields = tuple(
        FieldView(
            name=spec.name,
            kind=spec.kind.value,
            options=spec.options,
            low=spec.low,
            high=spec.high,
            value=rule.values.get(spec.name),
            ai_value=(rule.ai_values or {}).get(spec.name),
            evidence=rule.evidence.get(spec.name),
            blocking=spec.name in problems,
        )
        for spec in drafting.FIELD_SPECS[rule.type]
    )
    label = rule.label
    return DraftRuleView(
        code=rule.code,
        type=rule.type.value,
        quote=rule.quote,
        origin=rule.origin.value,
        status=rule.status.value,
        label=label.value if label else None,
        fields=fields,
        problems=problems,
    )


def _load(
    ctx: AppContext, session: Session, principal: Principal | None, draft_id: int, action: Action
) -> tuple[Draft, list[drafting.DraftRule]]:
    authorize(session, principal, Ref(Kind.DRAFT, draft_id), action)
    draft = rulesets.get_draft(session, draft_id)
    if draft is None:
        raise NotFound(draft_id)
    return draft, [codec.draft_rule(r) for r in rulesets.draft_rules(session, draft_id)]


def view_draft(ctx: AppContext, principal: Principal | None, draft_id: int) -> DraftView:
    with ctx.db.session() as session:
        draft, rules = _load(ctx, session, principal, draft_id, Action.READ)
        ruleset = rulesets.get_ruleset(session, draft.ruleset_id)
        assert ruleset is not None
        sentences = rulesets.sentences(session, draft.ruleset_id)
        version = versions.latest_version(session, draft.ruleset_id)
    unrep = tuple(
        SentenceView(s.text, s.reason)
        for s in sentences
        if s.category == SentenceCategory.UNREPRESENTABLE
    )
    unprocessed = tuple(
        SentenceView(s.text, None) for s in sentences if s.category == SentenceCategory.UNPROCESSED
    )
    unconfirmed = sum(1 for r in rules if r.status == RuleStatus.UNCONFIRMED)
    live = [r for r in rules if r.status != RuleStatus.DROPPED]
    return DraftView(
        draft_id=draft.id,
        ruleset_id=draft.ruleset_id,
        title=ruleset.title,
        status=draft.status,
        rules=tuple(_rule_view(r) for r in rules),
        conflicts=drafting.find_conflicts(rules),
        unrepresentable=unrep,
        unprocessed=unprocessed,
        unconfirmed=unconfirmed,
        can_confirm=draft.status == "open" and unconfirmed == 0 and bool(live),
        no_rules=not rules,
        all_unrepresentable=not rules and bool(unrep),
        version_id=version.id if draft.status == "confirmed" and version else None,
    )


def _update_rule(
    ctx: AppContext,
    principal: Principal,
    draft_id: int,
    code: str,
    change: Any,
) -> None:
    with ctx.db.session() as session:
        draft, _ = _load(ctx, session, principal, draft_id, Action.WRITE)
        row = rulesets.draft_rule(session, draft_id, code)
        if row is None or draft.status != "open":
            raise NotFound(code)
        codec.update_draft_row(row, change(codec.draft_rule(row)))


def edit_rule(
    ctx: AppContext,
    principal: Principal,
    draft_id: int,
    code: str,
    changes: Mapping[str, str | Sequence[str]],
) -> None:
    """F3.2, F3.3: InvalidFieldValue mang bảng trường để web dựng câu thông báo."""

    def apply(rule: drafting.DraftRule) -> drafting.DraftRule:
        known = {s.name for s in drafting.FIELD_SPECS[rule.type]}
        return drafting.edit_rule(rule, {k: v for k, v in changes.items() if k in known})

    _update_rule(ctx, principal, draft_id, code, apply)


def set_rule_status(
    ctx: AppContext, principal: Principal, draft_id: int, code: str, status: RuleStatus
) -> None:
    """Xác nhận (IncompleteRule nếu thiếu trường), bỏ (F3.4), hoặc đưa về chưa xác nhận."""
    _update_rule(ctx, principal, draft_id, code, lambda r: drafting.set_status(r, status))


def set_rule_status_by_name(
    ctx: AppContext, principal: Principal, draft_id: int, code: str, status: str
) -> None:
    """Cho tầng web, vốn không import domain: trạng thái dạng chuỗi lưu trữ."""
    set_rule_status(ctx, principal, draft_id, code, RuleStatus(status))


def confirm_rules(ctx: AppContext, principal: Principal, draft_id: int) -> int:
    """HLD: XacNhanLuat. `xac_nhan` → phiên bản mới; chỗ mơ hồ danh mục tính ngay (T3a).

    UnconfirmedRules (F3.1), NothingToRun (mọi luật đã bỏ).
    """
    with ctx.db.session() as session:
        draft, rules = _load(ctx, session, principal, draft_id, Action.WRITE)
        ruleset = rulesets.get_ruleset(session, draft.ruleset_id)
        if ruleset is None or draft.status != "open":
            raise NotFound(draft_id)
        docs = confirm(rules)
        evidence = {r.code: r.evidence for r in rules}
        origin = _version_origin(draft, ruleset.origin)
        rows = [codec.rule_row(d, evidence.get(d.code)) for d in docs]
        version = versions.add_version(
            session, ruleset.id, draft.base_version_id, origin, rows, ctx.now()
        )
        draft.status = "confirmed"
        store_initial_points(ctx, session, version.id, draft.base_version_id)
        return version.id


def _version_origin(draft: Draft, ruleset_origin: str) -> str:
    if draft.base_version_id is not None:
        return "edit"
    return "team_import" if ruleset_origin == "team_import" else "extract"


def reopen(ctx: AppContext, principal: Principal, version_id: int) -> int:
    """HLD 3.6: mở bộ luật nháp mới từ phiên bản hiện tại; xác nhận tạo phiên bản "sửa lại"."""
    with ctx.db.session() as session:
        ruleset = authorize(session, principal, Ref(Kind.VERSION, version_id), Action.WRITE)
        existing = rulesets.open_draft_of(session, ruleset.id)
        if existing is not None and existing.base_version_id == version_id:
            return existing.id
        rows = versions.rules_of(session, version_id)
        drafts = []
        for row in rows:
            rule = drafting.from_rule_doc(codec.rule_doc(row))
            rule = rule.model_copy(
                update={"status": RuleStatus.UNCONFIRMED, "evidence": dict(row.evidence)}
            )
            drafts.append(codec.draft_row(rule))
        return rulesets.add_draft(session, ruleset.id, version_id, drafts, ctx.now()).id
