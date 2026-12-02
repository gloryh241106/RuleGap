"""Ba mẫu có sẵn (F1.1, F5.8, N9.1, HLD 8.1). Dữ liệu trong seed/ (phần của Hoàng).

Mỗi tệp seed/*.json là một SampleDoc: đầu ra AI đã lưu (luật, câu không biểu diễn được,
chỗ mơ hồ AI) và bản vá đã lưu. Nạp lúc khởi động, không gọi AI (B4).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from rulegap.ai.tasks.find_ambiguities import AmbiguityInput, FindAmbiguities
from rulegap.app import codec
from rulegap.app.context import AppContext
from rulegap.app.extract import sentence_rows
from rulegap.app.patches import apply_patch_row
from rulegap.domain.draft import PatchChange, Unrepresentable, from_rule_doc, patch_errors
from rulegap.domain.masking import mask
from rulegap.domain.schema import RuleDoc, RuleStatus
from rulegap.storage.db import Session
from rulegap.storage.models import OutOfModelPointRow, PatchProposalRow, RuleSet
from rulegap.storage.repos import ai, rulesets, versions


class SamplePoint(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    rule_code: str
    dimension: str  # CD1–CD5 hoặc "other"
    quote: str
    note: str = ""


class SamplePatch(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    sentence_vi: str
    targets: list[int] = []
    changes: list[PatchChange] = Field(min_length=1)


class SampleDoc(BaseModel):
    """Định dạng một tệp trong seed/."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    key: str = Field(pattern=r"^[a-z0-9-]+$")
    title: str
    description_vi: str = ""  # mô tả cho người đọc seed, không hiển thị
    source_text: str
    rules: tuple[RuleDoc, ...] = Field(min_length=1)
    evidence: dict[str, dict[str, str]] = {}
    unrepresentable: list[Unrepresentable] = []
    not_rule: list[str] = []
    ai_points: list[SamplePoint] = []
    patch: SamplePatch


class SampleInvalid(Exception):
    pass


def read_samples(seed_dir: str) -> list[SampleDoc]:
    folder = Path(seed_dir)
    if not folder.is_dir():
        return []
    docs = []
    for path in sorted(folder.glob("*.json")):
        doc = SampleDoc.model_validate(json.loads(path.read_text(encoding="utf-8")))
        errors = patch_errors(doc.patch.changes, [r.code for r in doc.rules])
        if errors:
            raise SampleInvalid(f"{path.name}: {errors}")
        docs.append(doc)
    return docs


def load_samples(ctx: AppContext) -> list[int]:
    """Nạp mẫu chưa có; mẫu đã có thì bỏ qua (architecture 10.2 bước 4). Trả id phiên bản gốc
    của mọi mẫu."""
    version_ids = []
    for doc in read_samples(ctx.settings.seed_dir):
        with ctx.db.session() as session:
            existing = rulesets.sample_by_key(session, doc.key)
            if existing is not None:
                first = versions.versions_of(session, existing.id)
                version_ids.append(first[0].id)
                continue
            version_ids.append(_create(ctx, session, doc))
    return version_ids


def _create(ctx: AppContext, session: Session, doc: SampleDoc) -> int:
    text = mask(doc.source_text)
    ruleset = RuleSet(
        is_sample=True,
        sample_key=doc.key,
        title=doc.title,
        origin="paste",
        source_text_masked=text,
        created_at=ctx.now(),
    )
    ruleset_id = rulesets.add_ruleset(session, ruleset).id
    rules = tuple(r.model_copy(update={"status": RuleStatus.CONFIRMED}) for r in doc.rules)
    rows = [codec.rule_row(r, doc.evidence.get(r.code)) for r in rules]
    version = versions.add_version(session, ruleset_id, None, "extract", rows, ctx.now())
    drafts = tuple(from_rule_doc(r) for r in rules)
    rulesets.replace_sentences(
        session,
        ruleset_id,
        sentence_rows(text, drafts, tuple(doc.unrepresentable), tuple(doc.not_rule)),
    )
    _store_points(ctx, session, version.id, text, rules, doc.ai_points)
    patch = PatchProposalRow(
        version_id=version.id,
        ai_call_id=None,
        changes=[c.model_dump(mode="json") for c in doc.patch.changes],
        sentence_vi=doc.patch.sentence_vi,
        targets=list(doc.patch.targets),
        status="proposed",
    )
    ai.add_patch(session, patch)
    apply_patch_row(ctx, session, patch, {})  # F5.8: phiên bản sau vá tạo sẵn
    return version.id


def _store_points(
    ctx: AppContext,
    session: Session,
    version_id: int,
    text: str,
    rules: tuple[RuleDoc, ...],
    saved: list[SamplePoint],
) -> None:
    """Chỗ AI đã lưu đi qua đúng bộ kiểm của T3b, rồi gộp với danh mục."""
    content = json.dumps({"points": [p.model_dump() for p in saved]}, ensure_ascii=False)
    found = FindAmbiguities().parse(content, AmbiguityInput(text, rules))
    merged = ctx.engine.merge_points(ctx.engine.catalog_points(rules), found.points)
    out_of_model = [OutOfModelPointRow(quote=o.quote, note=o.note) for o in found.out_of_model]
    versions.replace_points(session, version_id, [codec.point_row(p) for p in merged], out_of_model)


@dataclass(frozen=True)
class SampleSummary:
    ruleset_id: int
    version_id: int
    title: str | None


def list_samples(ctx: AppContext) -> tuple[SampleSummary, ...]:
    with ctx.db.session() as session:
        out = []
        for rs in rulesets.samples(session):
            first = versions.versions_of(session, rs.id)
            if first:
                out.append(SampleSummary(rs.id, first[0].id, rs.title))
        return tuple(out)
