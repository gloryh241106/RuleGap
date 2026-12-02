"""HLD: ChuyenLuat. Dán văn bản → che → AI chuyển luật → bộ luật nháp (F1, F2, arch 7.2)."""

from __future__ import annotations

from rulegap.access.accounts import Principal
from rulegap.ai.tasks.extract_rules import Extraction, ExtractRules
from rulegap.app import codec
from rulegap.app.context import AppContext
from rulegap.app.errors import EmptyText, TextTooLong
from rulegap.domain.draft import DraftRule, Unrepresentable, ensure_nq_rule, from_extraction
from rulegap.domain.masking import mask
from rulegap.domain.sentences import RuleQuote, classify, split_sentences
from rulegap.domain.sentences import Unrepresentable as SentenceUnrep
from rulegap.storage.db import Session
from rulegap.storage.models import RuleSet, SentenceRow
from rulegap.storage.repos import rulesets

TITLE_CHARS = 80


def check_text(ctx: AppContext, text: str) -> str:
    """F1.2, F1.3: kiểm trước khi làm gì khác; không gọi AI, không trừ lượt."""
    if not text or not text.strip():
        raise EmptyText
    if len(text) > ctx.settings.max_text_chars:
        raise TextTooLong
    return text


def preview(ctx: AppContext, text: str) -> str:
    """Bước xem trước: không lưu gì, không gọi AI (architecture 7.2)."""
    return mask(check_text(ctx, text))


def title_of(text: str | None) -> str | None:
    if not text:
        return None
    first = next(iter(split_sentences(text)), text).strip()
    return first if len(first) <= TITLE_CHARS else first[: TITLE_CHARS - 1] + "…"


async def extract_rules(ctx: AppContext, principal: Principal, text: str) -> int:
    """HLD: ChuyenLuat. Trả id bộ luật nháp. Che lại ở máy chủ, không tin văn bản trình duyệt
    gửi lên (architecture 7.2). Lỗi hạn mức và lỗi AI đi thẳng lên tầng web."""
    masked = mask(check_text(ctx, text))
    with ctx.db.session() as session:
        ruleset = RuleSet(
            owner_id=principal.account_id,
            origin="paste",
            title=title_of(masked),
            source_text_masked=masked,
            created_at=ctx.now(),
        )
        ruleset_id = rulesets.add_ruleset(session, ruleset).id
    result = await ctx.gateway.run(ExtractRules(), masked, principal, ruleset_id)
    with ctx.db.session() as session:
        return save_extraction(ctx, session, ruleset_id, masked, result.value)


def build_draft(
    extraction: Extraction, text: str
) -> tuple[tuple[DraftRule, ...], tuple[Unrepresentable, ...]]:
    """Kiểm trích dẫn, đọc số tiền, đặt *chưa rõ* (HLD 5.2); luật sai thành câu F2.6."""
    rules: list[DraftRule] = []
    unrep = list(extraction.unrepresentable)
    for item in extraction.rules:
        out = from_extraction(item, f"R{len(rules) + 1}", text)
        if isinstance(out, DraftRule):
            rules.append(out)
        elif out.quote:
            unrep.append(out)
    if not rules:
        return (), tuple(unrep)
    return ensure_nq_rule(rules, text), tuple(unrep)


def sentence_rows(
    text: str,
    rules: tuple[DraftRule, ...],
    unrep: tuple[Unrepresentable, ...],
    not_rule: tuple[str, ...] = (),
) -> list[SentenceRow]:
    classified = classify(
        text,
        [RuleQuote(r.code, r.quote) for r in rules],
        [SentenceUnrep(u.quote, u.reason) for u in unrep],
        not_rule,
    )
    return [
        SentenceRow(
            idx=c.idx,
            text=c.text,
            category=c.category.value,
            reason=c.reason,
            rule_code=c.rule_code,
        )
        for c in classified
    ]


def save_extraction(
    ctx: AppContext, session: Session, ruleset_id: int, text: str, extraction: Extraction
) -> int:
    rules, unrep = build_draft(extraction, text)
    draft = rulesets.add_draft(
        session, ruleset_id, None, [codec.draft_row(r) for r in rules], ctx.now()
    )
    rows = sentence_rows(text, rules, unrep, extraction.not_rule)
    rulesets.replace_sentences(session, ruleset_id, rows)
    return draft.id
