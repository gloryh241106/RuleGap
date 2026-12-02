"""Áp tổ hợp cũ (HLD 3.4), mang chỗ AI sang (HLD 3.5), pool tiến trình thật (arch 4.3)."""

import asyncio
import json
from pathlib import Path

from rulegap.app import runs, samples
from rulegap.app.bootstrap import build_context
from rulegap.app.carryover import carry_ai_points, map_combo
from rulegap.app.startup import startup
from rulegap.domain.schema import (
    DIMENSIONS,
    AmbiguityPoint,
    AmbiguitySource,
    Dimension,
    RuleSetDoc,
)
from rulegap.settings import EngineMode, Settings
from tests.app.conftest import SEED

FIXTURE = Path(__file__).parents[1] / "fixtures" / "ruleset_50m.json"
OLD = RuleSetDoc.model_validate(json.loads(FIXTURE.read_text(encoding="utf-8"))).rules
R1, R2, R3 = OLD
NEW = (R1.model_copy(update={"scope": "all_new"}), R2, R3)
COMBO = (("R1", "scope", "per_tx"), ("R1", "window_kind", "rolling"), ("R3", "known_def", "any"))


def ai_point(code: str, dim: Dimension) -> AmbiguityPoint:
    readings = DIMENSIONS[dim][2]
    return AmbiguityPoint(
        rule_code=code,
        dimension=dim,
        interpretations=readings,
        selected=readings[:1],
        quote="q",
        sources=frozenset({AmbiguitySource.AI, AmbiguitySource.CATALOG}),
    )


def test_hld_3_4_changed_field_takes_new_value_unchanged_keeps_reading():
    assert map_combo(COMBO, OLD, NEW) == (
        ("R1", "window_kind", "rolling"),
        ("R3", "known_def", "any"),
    )


def test_hld_3_5_ai_point_carried_only_when_its_field_is_unchanged():
    points = [ai_point("R1", Dimension.CD1), ai_point("R3", Dimension.CD2)]
    carried = carry_ai_points(points, OLD, NEW)
    assert [(p.rule_code, p.dimension) for p in carried] == [("R3", Dimension.CD2)]
    assert carried[0].selected == ("any",)  # giữ lựa chọn của người dùng
    assert carried[0].sources == frozenset({AmbiguitySource.AI})


def test_catalog_only_points_are_not_carried():
    point = ai_point("R3", Dimension.CD2).model_copy(
        update={"sources": frozenset({AmbiguitySource.CATALOG})}
    )
    assert carry_ai_points([point], OLD, NEW) == ()


def test_real_process_pool_runs_sample_and_reports_healthy(tmp_path):
    settings = Settings(
        database_path=str(tmp_path / "pool.db"),
        seed_dir=str(SEED),
        engine_mode=EngineMode.FAKE,
        pool_workers=2,
    )
    ctx = build_context(settings)

    async def main():
        await ctx.runner.start()
        try:
            await startup(ctx)
            await ctx.runner.wait_idle()
            (sample,) = samples.list_samples(ctx)
            run_id = runs.start_run(ctx, None, sample.version_id)
            return runs.run_status(ctx, None, run_id).status, ctx.runner.healthy()
        finally:
            await ctx.runner.stop()

    assert asyncio.run(main()) == ("done", True)
