"""Khởi động, mẫu, lần chạy, báo cáo (F1.1, F5, F5.8, F5.9, F10, N2.3, N2.4; arch 10.2)."""

import dataclasses
import time

import pytest

from rulegap.app import report, runs, samples
from rulegap.app.engine_port import EnginePort
from rulegap.app.errors import RunNotDone
from rulegap.app.fake_engine import PORT
from rulegap.engine.types import DEFAULT_CAPABILITIES, Capability
from rulegap.storage.repos import runs as run_repo
from tests.app.conftest import run_app


def _sample_version(ctx) -> int:
    (sample,) = samples.list_samples(ctx)
    return sample.version_id


def test_f1_1_startup_loads_sample_with_saved_patch_and_runs_both_versions(ctx):
    async def body(ctx):
        version_id = _sample_version(ctx)
        run_id = runs.start_run(ctx, None, version_id)
        return report.view_report(ctx, None, run_id)

    view = run_app(ctx, body)
    assert view.is_sample and view.fake_engine
    assert view.total_combos == 48 and view.scanned == 48 and view.truncated == ()
    assert view.gaps and view.gaps[0].loss >= view.gaps[-1].loss  # F10.1: giảm dần
    assert view.compare is not None and view.compare.after_status == "done"  # F5.8
    assert len(view.compare.rows) == 48
    assert [p.status for p in view.patches] == ["confirmed"]


def test_startup_twice_reuses_samples_and_runs(make_ctx):
    first = make_ctx()
    run_app(first, lambda ctx: _noop())
    second = make_ctx()

    async def body(ctx):
        with ctx.db.session() as s:
            return len(run_repo.queued_ids(s)), len(samples.list_samples(ctx))

    assert run_app(second, body) == (0, 1)


async def _noop():
    return None


def test_f5_9_non_default_capabilities_run_before_and_after_patch(ctx):
    caps = DEFAULT_CAPABILITIES - {Capability.OWNER_SESSION}

    async def body(ctx):
        run_id = runs.start_run(ctx, None, _sample_version(ctx), caps)
        await ctx.runner.wait_idle()
        return report.view_report(ctx, None, run_id)

    view = run_app(ctx, body)
    assert "D5.3" in view.disabled_capabilities and "D5.5" in view.disabled_capabilities
    assert view.no_session_zero  # F5.7
    assert view.compare is not None and view.compare.after_status == "done"


def test_f10_2_unchecked_section_has_all_five_parts(ctx):
    async def body(ctx):
        run_id = runs.start_run(ctx, None, _sample_version(ctx))
        return report.view_report(ctx, None, run_id)

    unchecked = run_app(ctx, body).unchecked
    assert unchecked.sentences == (
        ("Ví không cho giao dịch từ nước ngoài.", "Luật về vị trí nằm ngoài lược đồ."),
    )
    assert unchecked.disabled_capabilities == ("D5.5",)
    assert unchecked.config.name == "DEFAULT_D6"
    assert unchecked.truncated == () and unchecked.out_of_model == ()


def test_f5_4_report_shows_scan_config_fields(ctx):
    async def body(ctx):
        return report.view_report(ctx, None, runs.start_run(ctx, None, _sample_version(ctx)))

    config = run_app(ctx, body).config
    assert (config.start_hour, config.length_hours, config.max_steps) == (22, 24, 6)
    assert (config.max_recipients, config.balance, config.money_step) == (6, 50_000_000, 1_000)


def test_f5_4_lowered_recipient_cap_is_reported(make_ctx):
    ctx = make_ctx(d6_max_recipients=5)

    async def body(ctx):
        return report.view_report(ctx, None, runs.start_run(ctx, None, _sample_version(ctx)))

    assert run_app(ctx, body).config.max_recipients == 5


def test_f6_3_journey_table_and_summary(ctx):
    async def body(ctx):
        return report.view_report(ctx, None, runs.start_run(ctx, None, _sample_version(ctx)))

    view = run_app(ctx, body)
    assert all(len(row.cells) == 6 for row in view.journeys)
    assert [s.journey_no for s in view.journey_summary] == [1, 2, 3, 4, 5, 6]
    assert view.journey_summary[2].held > 0  # đồ giả: cửa sổ ngày lịch giữ hành trình 3


def test_n2_3_engine_version_change_gives_new_run(make_ctx):
    def start(ctx):
        async def body(ctx):
            return runs.start_run(ctx, None, _sample_version(ctx))

        return run_app(ctx, body)

    first = start(make_ctx(engine_version="v1"))
    again = start(make_ctx(engine_version="v1"))
    other = start(make_ctx(engine_version="v2"))
    assert first == again != other


def _slow_scan(rules, combo, capabilities, config):
    time.sleep(0.3)
    return PORT.scan_combo(rules, combo, capabilities, config)


def test_n2_4_timed_out_run_fails_and_shows_no_report_then_retries(make_ctx):
    slow_engine = dataclasses.replace(PORT, scan_combo=_slow_scan)
    slow = make_ctx(engine=slow_engine, run_timeout_seconds=0.05)

    async def first(ctx):
        with ctx.db.session() as s:  # lần chạy mẫu do khởi động tạo, đã quá giờ
            run_id = run_repo.runs_of_version(s, _sample_version(ctx))[0].id
        status = runs.run_status(ctx, None, run_id).status
        with pytest.raises(RunNotDone):
            report.view_report(ctx, None, run_id)
        with ctx.db.session() as s:
            assert run_repo.combo_results(s, run_id) == []  # không để lại kết quả dở
        return run_id, status

    run_id, status = run_app(slow, first)
    assert status == "failed"

    async def retry(ctx):
        again = runs.start_run(ctx, None, _sample_version(ctx))
        await ctx.runner.wait_idle()
        return again, runs.run_status(ctx, None, again).status

    assert run_app(make_ctx(), retry) == (run_id, "done")


def test_report_of_unfinished_run_is_refused(ctx):
    async def body(ctx):
        version_id = _sample_version(ctx)
        with ctx.db.session() as s:
            run = run_repo.runs_of_version(s, version_id)[0]
            run.status = "failed"
        with pytest.raises(RunNotDone):
            report.view_report(ctx, None, run.id)

    run_app(ctx, body)


def test_engine_port_has_same_shape_for_real_and_fake():
    fields = {f.name for f in dataclasses.fields(EnginePort)}
    assert fields == {f.name for f in dataclasses.fields(PORT)}
