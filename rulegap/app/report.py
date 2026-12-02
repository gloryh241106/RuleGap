"""HLD: XemBaoCao (T8, T9). Ghép báo cáo từ dữ liệu đã lưu; mức nền và lỗ hổng tính khi đọc
(HLD 3.2). Mọi số tiền ở đây do máy dò tính hoặc là giá trị luật đã xác nhận (N3, X6)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from rulegap.access.accounts import Principal
from rulegap.access.permissions import Action, Kind, NotFound, Ref, authorize
from rulegap.app import codec
from rulegap.app.carryover import map_combo
from rulegap.app.context import AppContext
from rulegap.app.errors import RunNotDone
from rulegap.app.runs import inputs_of, mapped_inputs, run_key
from rulegap.domain.draft import FIELD_SPECS
from rulegap.domain.scan import ComboOutcome
from rulegap.domain.schema import Combo
from rulegap.domain.sentences import SentenceCategory
from rulegap.engine.types import Action as EngineAction
from rulegap.engine.types import Capability, JourneyOutcome, JourneyOutcomeKind, RuleType
from rulegap.settings import EngineMode
from rulegap.storage.db import Session
from rulegap.storage.models import PatchProposalRow, Run
from rulegap.storage.repos import ai, rulesets, runs, versions


@dataclass(frozen=True)
class ConfigView:
    name: str
    start_hour: int
    length_hours: int
    ticks: str | tuple[int, ...]
    max_steps: int | None  # None: không giới hạn
    max_recipients: int
    balance: int
    money_step: int


@dataclass(frozen=True)
class CulpritView:
    rule_code: str
    dimension: str
    reading: str
    sources: tuple[str, ...]  # F10.3


@dataclass(frozen=True)
class GapView:
    combo_index: int
    loss: int
    combo: Combo
    culprits: tuple[CulpritView, ...]
    steps: tuple[EngineAction, ...]
    unblocked_rules: tuple[str, ...]


@dataclass(frozen=True)
class JourneyRow:
    combo_index: int
    combo: Combo
    cells: tuple[JourneyOutcome, ...]


@dataclass(frozen=True)
class JourneySummary:
    journey_no: int
    held: int
    blocked: int


@dataclass(frozen=True)
class CompareRow:
    combo_index: int
    combo: Combo
    loss_before: int
    loss_after: int
    journeys_before: tuple[JourneyOutcome, ...]
    journeys_after: tuple[JourneyOutcome, ...]
    tradeoff_journeys: tuple[int, ...]  # F8.6: qua → bị giữ hoặc bị chặn


@dataclass(frozen=True)
class RegressionView:
    loss: int
    combo: Combo
    still_open: bool  # F9.2: "còn hở" hoặc "đã đóng"


@dataclass(frozen=True)
class BeforeAfter:
    before_run_id: int
    after_run_id: int | None
    after_status: str | None
    after_version_id: int
    patch_sentence: str | None
    rows: tuple[CompareRow, ...]
    regression: tuple[RegressionView, ...] | None  # None: chưa phát lại được


@dataclass(frozen=True)
class PatchFieldView:
    name: str
    kind: str
    value: Any
    low: int | None
    high: int | None


@dataclass(frozen=True)
class PatchChangeView:
    op: str
    code: str
    type: str
    fields: tuple[PatchFieldView, ...]


@dataclass(frozen=True)
class PatchView:
    id: int
    sentence_vi: str
    changes: tuple[PatchChangeView, ...]
    targets: tuple[int, ...]
    status: str
    result_version_id: int | None


@dataclass(frozen=True)
class Unchecked:
    """F10.2: đúng năm mục."""

    sentences: tuple[tuple[str, str | None], ...]
    out_of_model: tuple[tuple[str, str], ...]
    disabled_capabilities: tuple[str, ...]
    config: ConfigView
    truncated: tuple[Combo, ...]


@dataclass(frozen=True)
class ReportView:
    run_id: int
    version_id: int
    version_number: int
    version_origin: str
    ruleset_id: int
    title: str | None
    is_sample: bool
    can_write: bool
    fake_engine: bool
    config: ConfigView
    enabled_capabilities: tuple[str, ...]
    disabled_capabilities: tuple[str, ...]
    total_combos: int
    scanned: int
    truncated: tuple[Combo, ...]
    gaps: tuple[GapView, ...]  # mức mất giảm dần
    baseline: int
    baseline_steps: tuple[EngineAction, ...]
    no_gaps: bool  # F5.5
    no_session_zero: bool  # F5.7
    journeys: tuple[JourneyRow, ...]
    journey_summary: tuple[JourneySummary, ...]
    patches: tuple[PatchView, ...]
    compare: BeforeAfter | None
    unchecked: Unchecked


def _config_view(run: Run) -> ConfigView:
    c = codec.config_from(run.scan_config)
    return ConfigView(
        c.name, c.start_hour, c.length_hours, c.ticks, c.max_steps,
        c.max_recipients, c.balance, c.money_step,
    )  # fmt: skip


def _outcomes(session: Session, run_id: int) -> tuple[ComboOutcome, ...]:
    return codec.outcomes_from(
        runs.combo_results(session, run_id), runs.journey_results(session, run_id)
    )


def view_report(ctx: AppContext, principal: Principal | None, run_id: int) -> ReportView:
    with ctx.db.session() as session:
        ruleset = authorize(session, principal, Ref(Kind.RUN, run_id), Action.READ)
        run = runs.get(session, run_id)
        if run is None:
            raise NotFound(run_id)
        if run.status != "done":
            raise RunNotDone(run.status)
        version = versions.get_version(session, run.version_id)
        assert version is not None
        outcomes = _outcomes(session, run_id)
        sources = {
            (p.rule_code, p.dimension): tuple(sorted(p.source.split(",")))
            for p in versions.points_of(session, version.id)
        }
        config = _config_view(run)
        caps = codec.capabilities_from(run.capabilities)
        disabled = tuple(c.value for c in Capability if c not in caps)
        gaps = _gaps(ctx, outcomes, sources)
        baseline = ctx.engine.baseline_loss(outcomes)
        unchecked = Unchecked(
            sentences=_unchecked_sentences(session, ruleset.id),
            out_of_model=tuple(
                (o.quote, o.note) for o in versions.out_of_model_of(session, version.id)
            ),
            disabled_capabilities=disabled,
            config=config,
            truncated=tuple(codec.combo_from(c) for c in run.truncated),
        )
        return ReportView(
            run_id=run.id,
            version_id=version.id,
            version_number=version.number,
            version_origin=version.origin,
            ruleset_id=ruleset.id,
            title=ruleset.title,
            is_sample=ruleset.is_sample,
            can_write=not ruleset.is_sample and principal is not None,
            fake_engine=run.engine_version.startswith("fake:")
            or ctx.engine.mode == EngineMode.FAKE,
            config=config,
            enabled_capabilities=tuple(c.value for c in Capability if c in caps),
            disabled_capabilities=disabled,
            total_combos=run.total_combos,
            scanned=len(outcomes),
            truncated=unchecked.truncated,
            gaps=gaps,
            baseline=baseline,
            baseline_steps=_baseline_steps(outcomes, baseline),
            no_gaps=not gaps,
            no_session_zero=Capability.OWNER_SESSION not in caps
            and all(o.search.loss == 0 for o in outcomes),
            journeys=tuple(JourneyRow(i, o.combo, o.journeys) for i, o in enumerate(outcomes)),
            journey_summary=_journey_summary(outcomes),
            patches=tuple(_patch_view(p) for p in ai.patches_of(session, version.id)),
            compare=_compare(ctx, session, run, outcomes),
            unchecked=unchecked,
        )


def _gaps(
    ctx: AppContext,
    outcomes: tuple[ComboOutcome, ...],
    sources: dict[tuple[str, str], tuple[str, ...]],
) -> tuple[GapView, ...]:
    views = []
    for gap in ctx.engine.find_gaps(outcomes):
        outcome = outcomes[gap.combo_index]
        culprits = tuple(
            CulpritView(code, dim.value, reading, sources.get((code, dim.value), ()))
            for code, dim, reading in gap.culprits
        )
        views.append(
            GapView(
                gap.combo_index,
                gap.loss,
                outcome.combo,
                culprits,
                outcome.search.steps,
                outcome.search.unblocked_rules,
            )  # fmt: skip
        )
    return tuple(sorted(views, key=lambda g: (-g.loss, g.combo_index)))


def _baseline_steps(outcomes: Sequence[ComboOutcome], baseline: int) -> tuple[EngineAction, ...]:
    for outcome in outcomes:
        if outcome.search.loss == baseline:
            return outcome.search.steps
    return ()


def _journey_summary(outcomes: Sequence[ComboOutcome]) -> tuple[JourneySummary, ...]:
    """F6.3: số tổ hợp mà mỗi hành trình bị giữ hoặc bị chặn."""
    out = []
    for n in range(1, 7):
        kinds = [j.outcome for o in outcomes for j in o.journeys if j.journey_no == n]
        out.append(
            JourneySummary(
                n,
                sum(k == JourneyOutcomeKind.HELD for k in kinds),
                sum(k == JourneyOutcomeKind.BLOCKED for k in kinds),
            )
        )
    return tuple(out)


def _unchecked_sentences(session: Session, ruleset_id: int) -> tuple[tuple[str, str | None], ...]:
    wanted = {SentenceCategory.UNREPRESENTABLE, SentenceCategory.UNPROCESSED}
    return tuple(
        (s.text, s.reason) for s in rulesets.sentences(session, ruleset_id) if s.category in wanted
    )


def _patch_view(row: PatchProposalRow) -> PatchView:
    changes = []
    for change in row.changes:
        rule = change["rule"]
        rule_type = RuleType(rule["type"])
        fields = tuple(
            PatchFieldView(spec.name, spec.kind.value, rule.get(spec.name), spec.low, spec.high)
            for spec in FIELD_SPECS[rule_type]
            if rule.get(spec.name) is not None
        )
        changes.append(PatchChangeView(change["op"], rule["code"], rule["type"], fields))
    return PatchView(
        row.id,
        row.sentence_vi,
        tuple(changes),
        tuple(row.targets),
        row.status,
        row.result_version_id,
    )


# --- Trước và sau vá (F5.8, F8.5, F8.6, F9.2) --------------------------------------------


def _compare(
    ctx: AppContext, session: Session, run: Run, outcomes: tuple[ComboOutcome, ...]
) -> BeforeAfter | None:
    """Báo cáo của phiên bản có bản vá đã xác nhận so với lần chạy sau vá; báo cáo của phiên
    bản sau vá so với lần chạy trước vá có cùng tổ hợp cũ, năng lực, cấu hình dò."""
    pair = _after_of(ctx, session, run) or _before_of(ctx, session, run)
    if pair is None:
        return None
    before, after, child_id, sentence = pair
    before_outcomes = outcomes if before.id == run.id else _outcomes(session, before.id)
    rows: tuple[CompareRow, ...] = ()
    regression = None
    if after is not None and after.status == "done":
        after_outcomes = outcomes if after.id == run.id else _outcomes(session, after.id)
        rows = _compare_rows(before_outcomes, after_outcomes)
        regression = _regression(ctx, session, before, after)
    return BeforeAfter(
        before_run_id=before.id,
        after_run_id=after.id if after else None,
        after_status=after.status if after else None,
        after_version_id=child_id,
        patch_sentence=sentence,
        rows=rows,
        regression=regression,
    )


def _after_of(
    ctx: AppContext, session: Session, run: Run
) -> tuple[Run, Run | None, int, str] | None:
    confirmed = [
        p for p in ai.patches_of(session, run.version_id)
        if p.status == "confirmed" and p.result_version_id is not None
    ]  # fmt: skip
    if not confirmed:
        return None
    patch = confirmed[-1]
    assert patch.result_version_id is not None
    key = run_key(
        mapped_inputs(session, inputs_of(run), patch.result_version_id), ctx.engine_version
    )
    return run, runs.by_key(session, key), patch.result_version_id, patch.sentence_vi


def _before_of(
    ctx: AppContext, session: Session, run: Run
) -> tuple[Run, Run | None, int, str] | None:
    version = versions.get_version(session, run.version_id)
    if version is None or version.origin != "patch" or version.parent_id is None:
        return None
    sentence = next(
        (
            p.sentence_vi
            for p in ai.patches_of(session, version.parent_id)
            if p.result_version_id == version.id
        ),
        None,
    )
    for candidate in runs.runs_of_version(session, version.parent_id):
        if candidate.status != "done":
            continue
        key = run_key(mapped_inputs(session, inputs_of(candidate), version.id), ctx.engine_version)
        if key == run.run_key:
            return candidate, run, version.id, sentence or ""
    return None


def _compare_rows(
    before: Sequence[ComboOutcome], after: Sequence[ComboOutcome]
) -> tuple[CompareRow, ...]:
    rows = []
    for index, (b, a) in enumerate(zip(before, after, strict=False)):
        after_by_no = {j.journey_no: j for j in a.journeys}
        tradeoff = tuple(
            j.journey_no
            for j in b.journeys
            if j.outcome == JourneyOutcomeKind.PASSED
            and after_by_no.get(j.journey_no, j).outcome != JourneyOutcomeKind.PASSED
        )
        rows.append(
            CompareRow(
                index, b.combo, b.search.loss, a.search.loss, b.journeys, a.journeys, tradeoff
            )
        )
    return tuple(rows)


def _regression(
    ctx: AppContext, session: Session, before: Run, after: Run
) -> tuple[RegressionView, ...] | None:
    """F9.2: phát lại ca hồi quy của lần chạy trước vá trên phiên bản sau vá."""
    version = versions.get_version(session, before.version_id)
    assert version is not None
    cases = [
        c
        for c in runs.regression_cases(session, version.ruleset_id)
        if c.source_run_id == before.id
    ]
    old_rules = codec.rule_docs(versions.rules_of(session, before.version_id))
    new_rules = codec.rule_docs(versions.rules_of(session, after.version_id))
    inputs = inputs_of(after)
    views = []
    for case in cases:
        combo = codec.combo_from(case.combo)
        steps = tuple(codec.action_from(a) for a in case.steps)
        try:
            detail = ctx.engine.replay(
                new_rules,
                map_combo(combo, old_rules, new_rules),
                inputs.capabilities,
                inputs.config,
                steps,
            )
        except NotImplementedError:  # máy dò thật chưa có phát lại: chưa ghép (CONVENTION 5.3)
            return None
        withdrawn = inputs.config.balance - (
            detail[-1].balance_after if detail else inputs.config.balance
        )
        views.append(RegressionView(case.loss, combo, withdrawn >= case.loss))
    return tuple(views)
