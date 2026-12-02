"""Chỗ mơ hồ ban đầu của một phiên bản mới: danh mục (T3a, không AI) gộp với chỗ AI mang
sang từ phiên bản cha (HLD 3.5). Tìm thêm bằng AI là use case riêng (app/ambiguities.py)."""

from __future__ import annotations

from rulegap.app import codec
from rulegap.app.carryover import carry_ai_points
from rulegap.app.context import AppContext
from rulegap.domain.schema import AmbiguityPoint
from rulegap.storage.db import Session
from rulegap.storage.repos import versions


def initial_points(
    ctx: AppContext, session: Session, version_id: int, parent_id: int | None
) -> tuple[AmbiguityPoint, ...]:
    rules = codec.rule_docs(versions.rules_of(session, version_id))
    catalog = ctx.engine.catalog_points(rules)
    carried: tuple[AmbiguityPoint, ...] = ()
    if parent_id is not None:
        parent_rules = codec.rule_docs(versions.rules_of(session, parent_id))
        parent_points = [codec.point(r) for r in versions.points_of(session, parent_id)]
        carried = carry_ai_points(parent_points, parent_rules, rules)
    merged = ctx.engine.merge_points(catalog, carried)
    return _keep_selection(merged, carried)


def _keep_selection(
    merged: tuple[AmbiguityPoint, ...], carried: tuple[AmbiguityPoint, ...]
) -> tuple[AmbiguityPoint, ...]:
    """Chỗ mang sang giữ lựa chọn của người dùng (HLD 3.5)."""
    chosen = {(p.rule_code, p.dimension): p.selected for p in carried}
    out = []
    for point in merged:
        selected = chosen.get((point.rule_code, point.dimension))
        if selected and set(selected) <= set(point.interpretations):
            point = point.model_copy(update={"selected": selected})
        out.append(point)
    return tuple(out)


def store_initial_points(
    ctx: AppContext, session: Session, version_id: int, parent_id: int | None
) -> None:
    points = initial_points(ctx, session, version_id, parent_id)
    out_of_model = versions.out_of_model_of(session, parent_id) if parent_id else []
    # Điểm ngoài mô hình là lời AI về văn bản, không phụ thuộc giá trị luật: mang sang nguyên.
    copies = [type(r)(quote=r.quote, note=r.note) for r in out_of_model]
    versions.replace_points(session, version_id, [codec.point_row(p) for p in points], copies)
