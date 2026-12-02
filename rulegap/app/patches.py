"""HLD: DeXuatVa (T10, F8.1–F8.3) và XacNhanVa (T11, F8.4, F8.5)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from rulegap.access.accounts import Principal
from rulegap.access.permissions import Action, Kind, NotFound, Ref, authorize
from rulegap.ai.tasks.propose_patches import GapSummary, PatchInput, ProposePatches
from rulegap.app import codec
from rulegap.app.context import AppContext
from rulegap.app.errors import NoGaps, NoValidPatch, RunNotDone
from rulegap.app.points import store_initial_points
from rulegap.app.runs import ensure_runs, inputs_of, mapped_inputs
from rulegap.domain import draft as drafting
from rulegap.domain.confirm import confirm
from rulegap.domain.draft import PatchChange
from rulegap.engine.types import RuleType
from rulegap.storage.db import Session
from rulegap.storage.models import PatchProposalRow
from rulegap.storage.repos import ai, runs, versions


@dataclass(frozen=True)
class ProposeOutcome:
    created: int
    rejected: int  # F8.3: "Một bản vá bị loại vì không đúng lược đồ."


async def propose_patches(ctx: AppContext, principal: Principal, run_id: int) -> ProposeOutcome:
    """HLD: DeXuatVa. NoGaps khi không có lỗ hổng (F8.2); NoValidPatch khi mọi bản bị loại."""
    with ctx.db.session() as session:
        ruleset = authorize(session, principal, Ref(Kind.RUN, run_id), Action.WRITE)
        run = runs.get(session, run_id)
        if run is None or run.status != "done":
            raise RunNotDone(run.status if run else None)
        outcomes = codec.outcomes_from(
            runs.combo_results(session, run_id), runs.journey_results(session, run_id)
        )
        rules = codec.rule_docs(versions.rules_of(session, run.version_id))
        version_id = run.version_id
    gaps = ctx.engine.find_gaps(outcomes)
    if not gaps:
        raise NoGaps
    summaries = tuple(
        GapSummary(g.combo_index, g.loss, tuple((c, d.value, r) for c, d, r in g.culprits))
        for g in gaps
    )
    payload = PatchInput(ruleset.source_text_masked, rules, summaries)
    result = await ctx.gateway.run(ProposePatches(), payload, principal, ruleset.id)
    proposals = result.value
    if not proposals.patches:
        raise NoValidPatch(proposals.rejected)
    with ctx.db.session() as session:
        for patch in proposals.patches:
            ai.add_patch(session, _patch_row(version_id, result.call_id, patch.sentence_vi,
                                             patch.changes, patch.targets))  # fmt: skip
    return ProposeOutcome(len(proposals.patches), proposals.rejected)


def _patch_row(
    version_id: int,
    call_id: int | None,
    sentence: str,
    changes: tuple[PatchChange, ...],
    targets: tuple[int, ...],
) -> PatchProposalRow:
    return PatchProposalRow(
        version_id=version_id,
        ai_call_id=call_id,
        changes=[c.model_dump(mode="json") for c in changes],
        sentence_vi=sentence,
        targets=list(targets),
        status="proposed",
    )


def _with_overrides(
    row: PatchProposalRow, overrides: Mapping[tuple[int, str], str]
) -> tuple[PatchChange, ...]:
    """F8.4: số tiền (và số giờ) trong bản vá sửa được trước khi xác nhận."""
    changes = []
    for index, raw in enumerate(row.changes):
        change = PatchChange.model_validate(raw)
        rule_type = RuleType(change.rule.type)
        updates = {}
        for (i, name), value in overrides.items():
            if i != index:
                continue
            spec = drafting.field_spec(rule_type, name)
            if spec.kind in (drafting.FieldKind.MONEY, drafting.FieldKind.HOURS):
                updates[name] = drafting.parse_field(spec, value)
        if updates:
            data = {**change.rule.model_dump(mode="json"), **updates}
            change = PatchChange(op=change.op, rule=drafting.RULE_ADAPTER.validate_python(data))
        changes.append(change)
    return tuple(changes)


def confirm_patch(
    ctx: AppContext,
    principal: Principal,
    patch_id: int,
    source_run_id: int,
    overrides: Mapping[tuple[int, str], str],
) -> int:
    """HLD: XacNhanVa. Phiên bản mới, mang chỗ AI sang, chạy lại cùng tổ hợp cũ (HLD 8.3).
    Trả id lần chạy sau vá. InvalidFieldValue khi số sửa không hợp lệ (F3.3)."""
    with ctx.db.session() as session:
        authorize(session, principal, Ref(Kind.PATCH, patch_id), Action.WRITE)
        patch = ai.get_patch(session, patch_id)
        source = runs.get(session, source_run_id)
        if patch is None or source is None or source.version_id != patch.version_id:
            raise NotFound(patch_id)
        child_id = apply_patch_row(ctx, session, patch, overrides)
        planned = mapped_inputs(session, inputs_of(source), child_id)
    return ensure_runs(ctx, [planned])[0]


def apply_patch_row(
    ctx: AppContext,
    session: Session,
    patch: PatchProposalRow,
    overrides: Mapping[tuple[int, str], str],
) -> int:
    if patch.status == "confirmed" and patch.result_version_id is not None:
        return patch.result_version_id
    parent = versions.get_version(session, patch.version_id)
    assert parent is not None
    changes = _with_overrides(patch, overrides)
    base_rows = versions.rules_of(session, parent.id)
    evidence = {r.rule_code: r.evidence for r in base_rows}
    base = [drafting.from_rule_doc(codec.rule_doc(r)) for r in base_rows]
    docs = confirm(drafting.apply_patch(base, changes))
    rows = [codec.rule_row(d, evidence.get(d.code) if d.origin != "patch" else {}) for d in docs]
    child = versions.add_version(session, parent.ruleset_id, parent.id, "patch", rows, ctx.now())
    store_initial_points(ctx, session, child.id, parent.id)
    patch.status = "confirmed"
    patch.result_version_id = child.id
    patch.changes = [c.model_dump(mode="json") for c in changes]
    return child.id
