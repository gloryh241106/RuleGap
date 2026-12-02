"""Trang phiên bản. HLD: TimChoMoHo (F4), ChonCachHieu (F4.5, HLD 5.5)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from rulegap.access import usage
from rulegap.access.accounts import Principal
from rulegap.access.permissions import Action, Kind, NotFound, Ref, authorize
from rulegap.ai.gateway import AiBusy, AiFailed, AiSchemaError, AiTimeout
from rulegap.ai.tasks.find_ambiguities import AmbiguityInput, FindAmbiguities
from rulegap.app import codec
from rulegap.app.context import AppContext
from rulegap.app.errors import EmptySelection
from rulegap.domain.schema import UNCLEAR, AmbiguityPoint
from rulegap.engine.types import DEFAULT_CAPABILITIES, Capability
from rulegap.storage.models import OutOfModelPointRow
from rulegap.storage.repos import rulesets, runs, versions


@dataclass(frozen=True)
class RuleView:
    code: str
    type: str
    quote: str
    origin: str
    label: str | None
    fields: tuple[tuple[str, Any], ...]
    evidence: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class PointView:
    id: int
    rule_code: str
    field: str
    dimension: str
    interpretations: tuple[str, ...]
    selected: tuple[str, ...]
    quote: str
    sources: tuple[str, ...]  # F10.3
    current_value: Any  # giá trị cụ thể khi chỗ AI trỏ vào trường đã có giá trị (HLD 5.3)


@dataclass(frozen=True)
class RunSummary:
    id: int
    status: str
    capabilities: tuple[str, ...]
    config_name: str
    created_at: datetime


@dataclass(frozen=True)
class VersionView:
    version_id: int
    number: int
    origin: str
    parent_id: int | None
    ruleset_id: int
    title: str | None
    is_sample: bool
    team_import: bool
    can_write: bool  # chủ sở hữu, không phải mẫu
    can_find_ai: bool  # bộ luật đội nạp chỉ dùng danh mục (F15.3)
    can_choose_config: bool  # F15.3: đội chọn SPIKE_50M
    rules: tuple[RuleView, ...]
    points: tuple[PointView, ...]
    out_of_model: tuple[tuple[str, str], ...]  # F4.3
    combo_total: int  # F5.1 với lựa chọn hiện tại
    default_capabilities: tuple[str, ...]
    all_capabilities: tuple[str, ...]
    runs: tuple[RunSummary, ...]
    versions: tuple[tuple[int, int, str], ...]  # (id, số, nguồn) của cả bộ luật


def _rule_view(row: Any) -> RuleView:
    return RuleView(
        code=row.rule_code,
        type=row.type,
        quote=row.quote,
        origin=row.origin,
        label=row.label,
        fields=tuple(sorted(row.fields.items())),
        evidence=tuple(sorted(row.evidence.items())),
    )


def view_version(ctx: AppContext, principal: Principal | None, version_id: int) -> VersionView:
    with ctx.db.session() as session:
        ruleset = authorize(session, principal, Ref(Kind.VERSION, version_id), Action.READ)
        version = versions.get_version(session, version_id)
        if version is None:
            raise NotFound(version_id)
        rule_rows = versions.rules_of(session, version_id)
        point_rows = versions.points_of(session, version_id)
        values = {(r.rule_code, k): v for r in rule_rows for k, v in r.fields.items()}
        points = tuple(
            PointView(
                id=p.id,
                rule_code=p.rule_code,
                field=p.field,
                dimension=p.dimension,
                interpretations=tuple(p.interpretations),
                selected=tuple(p.selected),
                quote=p.quote,
                sources=tuple(sorted(p.source.split(","))),
                current_value=_concrete(values.get((p.rule_code, p.field))),
            )
            for p in point_rows
        )
        total, _, _ = ctx.engine.build_combos(tuple(codec.point(p) for p in point_rows))
        can_write = not ruleset.is_sample and principal is not None
        team_import = ruleset.origin == "team_import"
        return VersionView(
            version_id=version.id,
            number=version.number,
            origin=version.origin,
            parent_id=version.parent_id,
            ruleset_id=ruleset.id,
            title=ruleset.title,
            is_sample=ruleset.is_sample,
            team_import=team_import,
            can_write=can_write,
            can_find_ai=can_write and not team_import,
            can_choose_config=team_import and bool(principal and principal.is_team),
            rules=tuple(_rule_view(r) for r in rule_rows),
            points=points,
            out_of_model=tuple(
                (o.quote, o.note) for o in versions.out_of_model_of(session, version_id)
            ),
            combo_total=max(total, 1),
            default_capabilities=codec.capabilities_json(DEFAULT_CAPABILITIES),
            all_capabilities=tuple(c.value for c in Capability),
            runs=tuple(
                RunSummary(
                    r.id, r.status, tuple(r.capabilities), r.scan_config["name"], r.created_at
                )
                for r in runs.runs_of_version(session, version_id)
            ),
            versions=tuple(
                (v.id, v.number, v.origin) for v in versions.versions_of(session, ruleset.id)
            ),
        )


def _concrete(value: Any) -> Any:
    return None if value in (None, UNCLEAR) else value


@dataclass(frozen=True)
class FindOutcome:
    """Trạng thái phần AI của lần tìm (F4.6, N9.4); phần danh mục luôn có."""

    ai: str  # ok | failed | busy | quota | spend | skipped
    quota_limit: int | None = None
    dropped: int = 0


async def find_ambiguities(ctx: AppContext, principal: Principal, version_id: int) -> FindOutcome:
    """HLD: TimChoMoHo. Danh mục chạy không AI (F4.1); AI chạy thêm (F4.2). AI lỗi thì vẫn
    giữ kết quả danh mục (F4.6). Bộ luật đội nạp chỉ dùng danh mục (architecture 7.3)."""
    with ctx.db.session() as session:
        ruleset = authorize(session, principal, Ref(Kind.VERSION, version_id), Action.WRITE)
        rules = codec.rule_docs(versions.rules_of(session, version_id))
        old = {
            (p.rule_code, p.dimension): p.selected for p in versions.points_of(session, version_id)
        }
        text = ruleset.source_text_masked or ""
        use_ai = ruleset.origin != "team_import"
    catalog = ctx.engine.catalog_points(rules)
    found: tuple[AmbiguityPoint, ...] = ()
    out_of_model: list[OutOfModelPointRow] = []
    outcome = FindOutcome("skipped")
    if use_ai:
        found, out_of_model, outcome = await _ask_ai(ctx, principal, ruleset.id, text, rules)
    merged = _restore_selection(ctx.engine.merge_points(catalog, found), old)
    with ctx.db.session() as session:
        if not use_ai or outcome.ai != "ok":
            # AI không chạy được: giữ điểm ngoài mô hình của lần trước, không xóa mất.
            out_of_model = [
                OutOfModelPointRow(quote=o.quote, note=o.note)
                for o in versions.out_of_model_of(session, version_id)
            ]
        versions.replace_points(
            session, version_id, [codec.point_row(p) for p in merged], out_of_model
        )
    return outcome


async def _ask_ai(
    ctx: AppContext, principal: Principal, ruleset_id: int, text: str, rules: tuple[Any, ...]
) -> tuple[tuple[AmbiguityPoint, ...], list[OutOfModelPointRow], FindOutcome]:
    try:
        result = await ctx.gateway.run(
            FindAmbiguities(), AmbiguityInput(text, rules), principal, ruleset_id
        )
    except usage.QuotaExceeded as err:
        return (), [], FindOutcome("quota", quota_limit=err.limit)
    except usage.SpendCapReached:
        return (), [], FindOutcome("spend")
    except AiBusy:
        return (), [], FindOutcome("busy")
    except (AiTimeout, AiSchemaError, AiFailed):
        return (), [], FindOutcome("failed")
    found = result.value
    rows = [OutOfModelPointRow(quote=o.quote, note=o.note) for o in found.out_of_model]
    return found.points, rows, FindOutcome("ok", dropped=found.dropped)


def _restore_selection(
    points: tuple[AmbiguityPoint, ...], old: Mapping[tuple[str, str], Sequence[str]]
) -> tuple[AmbiguityPoint, ...]:
    """Tìm lại không làm mất lựa chọn người dùng đã làm cho cùng chỗ."""
    out = []
    for point in points:
        previous = old.get((point.rule_code, point.dimension.value))
        if previous and set(previous) <= set(point.interpretations):
            point = point.model_copy(update={"selected": tuple(previous)})
        out.append(point)
    return tuple(out)


def choose_readings(
    ctx: AppContext,
    principal: Principal,
    version_id: int,
    selections: Mapping[int, Sequence[str]],
) -> None:
    """HLD: ChonCachHieu. Mỗi chỗ giữ ít nhất một cách hiểu (F4.5); EmptySelection nếu không."""
    with ctx.db.session() as session:
        authorize(session, principal, Ref(Kind.VERSION, version_id), Action.WRITE)
        rows = versions.points_of(session, version_id)
        for row in rows:
            chosen = [r for r in row.interpretations if r in set(selections.get(row.id, ()))]
            if not chosen:
                raise EmptySelection(row.id)
            row.selected = chosen


def ruleset_entry(ctx: AppContext, principal: Principal | None, ruleset_id: int) -> str:
    """Điểm vào của một bộ luật: nháp đang mở, hoặc phiên bản mới nhất. Trả "draft:id" hoặc
    "version:id" để web chuyển hướng."""
    with ctx.db.session() as session:
        authorize(session, principal, Ref(Kind.RULESET, ruleset_id), Action.READ)
        draft = rulesets.open_draft_of(session, ruleset_id)
        if draft is not None:
            return f"draft:{draft.id}"
        version = versions.latest_version(session, ruleset_id)
        if version is not None:
            return f"version:{version.id}"
    raise NotFound(ruleset_id)


@dataclass(frozen=True)
class RulesetSummary:
    id: int
    title: str | None
    origin: str
    created_at: datetime


def my_rulesets(ctx: AppContext, principal: Principal) -> tuple[RulesetSummary, ...]:
    with ctx.db.session() as session:
        out = []
        for rs in rulesets.owned_by(session, principal.account_id):
            has_content = rulesets.open_draft_of(session, rs.id) or versions.latest_version(
                session, rs.id
            )
            if has_content:  # bộ luật mà AI chưa chuyển được thì không có gì để mở
                out.append(RulesetSummary(rs.id, rs.title, rs.origin, rs.created_at))
        return tuple(out)
