"""Thứ tự khởi động dịch vụ web (architecture 10.2)."""

from __future__ import annotations

import json
import logging

from rulegap.access import accounts, usage
from rulegap.app.context import AppContext
from rulegap.app.runs import ensure_runs, version_inputs, with_patch_followups
from rulegap.app.samples import load_samples
from rulegap.engine.types import DEFAULT_CAPABILITIES
from rulegap.storage.repos import runs

log = logging.getLogger("rulegap.startup")


async def startup(ctx: AppContext) -> None:
    """Gọi sau khi bộ chạy đã khởi động (cần vòng sự kiện để gửi lần chạy)."""
    ctx.db.create_all()  # 1
    settled = usage.settle_pending_calls(ctx.db)  # 2: N9.5
    with ctx.db.session() as session:
        requeued = runs.reset_running(session)  # 3
    accounts.ensure_shared_account(ctx.db, ctx.settings, ctx.now())
    sample_versions = load_samples(ctx)  # 4
    with ctx.db.session() as session:
        queued = list(runs.queued_ids(session))
    for run_id in queued:  # 6, trước 5 để lần chạy cũ đi trước theo thứ tự id
        ctx.runner.submit(run_id)
    planned = []
    with ctx.db.session() as session:  # 5: trước và sau vá, năng lực mặc định, D6 mặc định
        for version_id in sample_versions:
            inputs = version_inputs(
                ctx, session, version_id, DEFAULT_CAPABILITIES, ctx.default_config
            )
            planned.extend(with_patch_followups(session, inputs))
    ensure_runs(ctx, planned)
    log.info(
        json.dumps(
            {
                "event": "startup",
                "settled_ai_calls": settled,
                "requeued_runs": requeued,
                "samples": len(sample_versions),
                "engine_mode": ctx.engine.mode.value,
                "engine_version": ctx.settings.engine_version,
            }
        )
    )
