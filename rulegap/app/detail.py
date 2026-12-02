"""HLD: XemChiTiet. Phát lại chuỗi bước đã lưu của một tổ hợp (F7, architecture 7.5).

Chạy ngay trong tiến trình web: phát lại một chuỗi bước chỉ mất vài mili giây.
"""

from __future__ import annotations

from dataclasses import dataclass

from rulegap.access.accounts import Principal
from rulegap.access.permissions import Action, Kind, NotFound, Ref, authorize
from rulegap.app import codec
from rulegap.app.context import AppContext
from rulegap.app.errors import RunNotDone
from rulegap.domain.schema import Combo
from rulegap.engine.types import GateUse, StepDetail
from rulegap.storage.repos import runs, versions


@dataclass(frozen=True)
class DetailView:
    run_id: int
    combo_index: int
    combo: Combo
    loss: int
    balance: int
    start_hour: int
    steps: tuple[StepDetail, ...]
    gates: tuple[GateUse, ...]
    unblocked_rules: tuple[str, ...]


def view_detail(
    ctx: AppContext, principal: Principal | None, run_id: int, combo_index: int
) -> DetailView:
    with ctx.db.session() as session:
        authorize(session, principal, Ref(Kind.RUN, run_id), Action.READ)
        run = runs.get(session, run_id)
        row = runs.combo_result(session, run_id, combo_index)
        if run is None or row is None:
            raise NotFound((run_id, combo_index))
        if run.status != "done":
            raise RunNotDone(run.status)
        rules = codec.rule_docs(versions.rules_of(session, run.version_id))
    combo = codec.combo_from(row.combo)
    config = codec.config_from(run.scan_config)
    steps = tuple(codec.action_from(a) for a in row.steps)
    detail = ctx.engine.replay(
        rules, combo, codec.capabilities_from(run.capabilities), config, steps
    )
    return DetailView(
        run_id=run_id,
        combo_index=combo_index,
        combo=combo,
        loss=row.loss,
        balance=config.balance,
        start_hour=config.start_hour,
        steps=detail,
        gates=tuple(codec.gate_from(g) for g in row.gates),
        unblocked_rules=tuple(row.unblocked_rules),
    )
