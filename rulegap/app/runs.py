"""HLD: ChayDo. Tạo lần chạy theo khóa, dùng lại kết quả (HLD 3.3, architecture 6.2, 7.1)."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass

from rulegap.access.accounts import Principal
from rulegap.access.permissions import Action, Kind, NotFound, Ref, authorize
from rulegap.app import codec
from rulegap.app.carryover import map_combo
from rulegap.app.context import AppContext
from rulegap.domain.schema import Combo
from rulegap.engine.config import SPIKE_50M, ScanConfig
from rulegap.engine.types import DEFAULT_CAPABILITIES, Capability
from rulegap.storage.db import Session
from rulegap.storage.models import RuleSet, Run, dumps
from rulegap.storage.repos import ai, runs, versions

JOURNEY_SET = "D7-1"  # phiên bản bộ sáu hành trình (spec 3.8); đổi hành trình thì tăng số


@dataclass(frozen=True)
class RunInputs:
    version_id: int
    combos: tuple[Combo, ...]
    total: int  # F5.1: tích số cách hiểu đã chọn, trước khi cắt
    skipped: tuple[Combo, ...]  # F5.2
    capabilities: frozenset[Capability]
    config: ScanConfig


def run_key(inputs: RunInputs, engine_version: str) -> str:
    """SHA-256 của bốn đầu vào, bộ hành trình và phiên bản máy dò, JSON chuẩn hóa (HLD 3.3)."""
    data = {
        "version_id": inputs.version_id,
        "combos": [codec.combo_json(c) for c in inputs.combos],
        "capabilities": codec.capabilities_json(inputs.capabilities),
        "scan_config": codec.config_json(inputs.config),
        "journey_set": JOURNEY_SET,
        "engine_version": engine_version,
    }
    return hashlib.sha256(dumps(data).encode()).hexdigest()


def version_inputs(
    ctx: AppContext,
    session: Session,
    version_id: int,
    capabilities: frozenset[Capability],
    config: ScanConfig,
) -> RunInputs:
    """T5: tổ hợp từ chỗ mơ hồ và cách hiểu đã chọn của phiên bản."""
    points = tuple(codec.point(r) for r in versions.points_of(session, version_id))
    total, combos, skipped = ctx.engine.build_combos(points)
    if not combos:  # không có chỗ mơ hồ: một tổ hợp rỗng
        total, combos = 1, ((),)
    return RunInputs(version_id, combos, total, skipped, capabilities, config)


def mapped_inputs(session: Session, parent: RunInputs, child_version_id: int) -> RunInputs:
    """HLD 3.4: chạy lại phiên bản sau vá với tổ hợp cũ, so sánh theo từng tổ hợp cũ."""
    old_rules = codec.rule_docs(versions.rules_of(session, parent.version_id))
    new_rules = codec.rule_docs(versions.rules_of(session, child_version_id))
    return RunInputs(
        version_id=child_version_id,
        combos=tuple(map_combo(c, old_rules, new_rules) for c in parent.combos),
        total=parent.total,
        skipped=tuple(map_combo(c, old_rules, new_rules) for c in parent.skipped),
        capabilities=parent.capabilities,
        config=parent.config,
    )


def inputs_of(run: Run) -> RunInputs:
    return RunInputs(
        version_id=run.version_id,
        combos=tuple(codec.combo_from(c) for c in run.combos),
        total=run.total_combos,
        skipped=tuple(codec.combo_from(c) for c in run.truncated),
        capabilities=codec.capabilities_from(run.capabilities),
        config=codec.config_from(run.scan_config),
    )


def _find_or_add(ctx: AppContext, session: Session, inputs: RunInputs) -> tuple[int, bool]:
    """Trả (run_id, cần gửi cho bộ chạy). done/queued/running: dùng lại; failed: thử lại."""
    key = run_key(inputs, ctx.engine_version)
    existing = runs.by_key(session, key)
    if existing is not None:
        if existing.status != "failed":
            return existing.id, False
        runs.requeue(session, existing)  # N2.4: không dùng lại lần chạy lỗi
        return existing.id, True
    run = Run(
        version_id=inputs.version_id,
        run_key=key,
        combos=[codec.combo_json(c) for c in inputs.combos],
        capabilities=codec.capabilities_json(inputs.capabilities),
        scan_config=codec.config_json(inputs.config),
        journey_set=JOURNEY_SET,
        engine_version=ctx.engine_version,
        total_combos=inputs.total,
        truncated=[codec.combo_json(c) for c in inputs.skipped],
        status="queued",
        created_at=ctx.now(),
    )
    return runs.add(session, run).id, True


def ensure_runs(ctx: AppContext, inputs: Iterable[RunInputs]) -> list[int]:
    """Tạo hoặc dùng lại các lần chạy trong một giao dịch, rồi gửi bộ chạy sau khi commit."""
    with ctx.db.immediate() as session:
        found = [_find_or_add(ctx, session, i) for i in inputs]
    for run_id, submit in found:
        if submit:
            ctx.runner.submit(run_id)
    return [run_id for run_id, _ in found]


def with_patch_followups(session: Session, inputs: RunInputs) -> list[RunInputs]:
    """Lần chạy trên phiên bản đã có bản vá được xác nhận kéo theo lần chạy sau vá với cùng
    tổ hợp, năng lực, cấu hình dò, để báo cáo luôn có trước và sau (F5.8, F5.9, F8.5)."""
    out = [inputs]
    for patch in ai.patches_of(session, inputs.version_id):
        if patch.status == "confirmed" and patch.result_version_id is not None:
            out.append(mapped_inputs(session, inputs, patch.result_version_id))
    return out


def scan_config_for(
    ctx: AppContext, principal: Principal | None, ruleset: RuleSet, name: str | None
) -> ScanConfig:
    """SPIKE_50M chỉ cho tài khoản đội trên bộ luật đội nạp (F15.3, architecture 8.4)."""
    team_import = ruleset.origin == "team_import"
    if name == SPIKE_50M.name and team_import and principal is not None and principal.is_team:
        return SPIKE_50M
    return ctx.default_config


def start_run(
    ctx: AppContext,
    principal: Principal | None,
    version_id: int,
    capabilities: frozenset[Capability] = DEFAULT_CAPABILITIES,
    config_name: str | None = None,
) -> int:
    """HLD: ChayDo. Trả id lần chạy của phiên bản này (lần chạy sau vá đi kèm nếu có)."""
    with ctx.db.session() as session:
        ruleset = authorize(session, principal, Ref(Kind.VERSION, version_id), Action.RUN)
        config = scan_config_for(ctx, principal, ruleset, config_name)
        inputs = version_inputs(ctx, session, version_id, capabilities, config)
        planned = with_patch_followups(session, inputs)
    return ensure_runs(ctx, planned)[0]


@dataclass(frozen=True)
class RunStatusView:
    run_id: int
    status: str  # queued | running | done | failed
    version_id: int
    ruleset_id: int
    is_sample: bool
    capabilities: tuple[str, ...]
    config_name: str
    error: str | None


def run_status(ctx: AppContext, principal: Principal | None, run_id: int) -> RunStatusView:
    with ctx.db.session() as session:
        ruleset = authorize(session, principal, Ref(Kind.RUN, run_id), Action.READ)
        run = runs.get(session, run_id)
        if run is None:
            raise NotFound(run_id)
        return RunStatusView(
            run_id=run.id,
            status=run.status,
            version_id=run.version_id,
            ruleset_id=ruleset.id,
            is_sample=ruleset.is_sample,
            capabilities=tuple(run.capabilities),
            config_name=run.scan_config["name"],
            error=run.error,
        )


def start_sample_run(ctx: AppContext, ruleset_id: int, capabilities: frozenset[Capability]) -> int:
    """F1.1, F5.9: chạy mẫu không cần đăng nhập, trên phiên bản gốc, cấu hình D6 mặc định."""
    with ctx.db.session() as session:
        ruleset = authorize(session, None, Ref(Kind.RULESET, ruleset_id), Action.RUN)
        first = versions.versions_of(session, ruleset.id)
        if not ruleset.is_sample or not first:
            raise NotFound(ruleset_id)
        version_id = first[0].id
    return start_run(ctx, None, version_id, capabilities)
