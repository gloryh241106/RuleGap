"""Ứng dụng chạy mẫu thật trong seed/ qua máy dò thật (CONVENTION 5.3, DoD 3, F5.8, §9)."""

from pathlib import Path

from rulegap.app import report, runs, samples
from rulegap.app.engine_port import REAL
from rulegap.storage.repos import rulesets
from tests.app.conftest import run_app

SEED_DIR = Path(__file__).parents[2] / "seed"


def test_dod3_f5_8_real_engine_runs_seed_before_and_after_patch(make_ctx):
    """Mẫu 1 qua use case: ≥1 lỗ hổng, mức mất tối đa 50 triệu, sau vá 7,999 triệu (spec §9)."""
    ctx = make_ctx(engine=REAL, seed_dir=str(SEED_DIR), engine_mode=REAL.mode)
    assert ctx.engine is REAL

    async def body(ctx):
        summaries = samples.list_samples(ctx)
        with ctx.db.session() as session:
            ruleset = rulesets.sample_by_key(session, "sample-1")
            assert ruleset is not None
            sample = next(s for s in summaries if s.ruleset_id == ruleset.id)
        run_id = runs.start_run(ctx, None, sample.version_id)
        await ctx.runner.wait_idle()
        return len(summaries), report.view_report(ctx, None, run_id)

    count, view = run_app(ctx, body)
    assert count == 3
    assert not view.fake_engine and view.is_sample
    assert view.gaps and view.gaps[0].loss == 50_000_000
    assert view.scanned == view.total_combos and view.truncated == ()
    assert [p.status for p in view.patches] == ["confirmed"]
    assert view.compare is not None and view.compare.after_status == "done"
    assert max(row.loss_after for row in view.compare.rows) == 7_999_000
    assert any(row.tradeoff_journeys for row in view.compare.rows)  # F8.6
