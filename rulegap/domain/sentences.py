"""Tách câu và phân loại câu (HLD 3.1 "Câu đã phân loại", 5.2). Người giữ: Hùng.

Mọi câu của văn bản thuộc đúng một nhóm, để câu bị AI bỏ sót hiện ở bước xác nhận và trong
phần chưa kiểm của báo cáo (F10.2 mục 1).
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

from rulegap.domain.quote_check import normalize


class SentenceCategory(StrEnum):
    QUOTED = "quoted"  # được luật trích dẫn
    UNREPRESENTABLE = "unrepresentable"  # không biểu diễn được, kèm lý do (F2.2)
    NOT_RULE = "not_rule"  # không phải câu luật
    UNPROCESSED = "unprocessed"  # chưa được xử lý


@dataclass(frozen=True)
class Unrepresentable:
    quote: str
    reason: str


@dataclass(frozen=True)
class RuleQuote:
    rule_code: str
    quote: str


@dataclass(frozen=True)
class ClassifiedSentence:
    idx: int
    text: str
    category: SentenceCategory
    reason: str | None = None
    rule_code: str | None = None


_LIST_MARKER = re.compile(r"^\s*(?:[-•*+]|\d+[.)])\s+")
_SENTENCE_END = re.compile(r"(?<=[.!?;])\s+")


def split_sentences(text: str) -> tuple[str, ...]:
    """Tách theo dòng rồi theo dấu kết câu. Dấu chấm trong "10.000.000" không theo sau bởi
    khoảng trắng nên không tách."""
    out: list[str] = []
    for line in text.splitlines():
        line = _LIST_MARKER.sub("", line)
        out.extend(s.strip() for s in _SENTENCE_END.split(line) if s.strip())
    return tuple(out)


def _overlaps(sentence: str, quote: str) -> bool:
    a, b = normalize(sentence), normalize(quote)
    return bool(a and b) and (b in a or a in b)


def classify(
    text: str,
    rule_quotes: Iterable[RuleQuote],
    unrepresentable: Iterable[Unrepresentable],
    not_rule: Iterable[str] = (),
) -> tuple[ClassifiedSentence, ...]:
    """Ưu tiên: được trích dẫn > không biểu diễn được > không phải câu luật > chưa xử lý."""
    quotes, unrep, others = list(rule_quotes), list(unrepresentable), list(not_rule)
    return tuple(
        _classify_one(idx, sentence, quotes, unrep, others)
        for idx, sentence in enumerate(split_sentences(text))
    )


def _classify_one(
    idx: int,
    sentence: str,
    rule_quotes: list[RuleQuote],
    unrepresentable: list[Unrepresentable],
    not_rule: list[str],
) -> ClassifiedSentence:
    for rq in rule_quotes:
        if _overlaps(sentence, rq.quote):
            return ClassifiedSentence(
                idx, sentence, SentenceCategory.QUOTED, rule_code=rq.rule_code
            )
    for item in unrepresentable:
        if _overlaps(sentence, item.quote):
            return ClassifiedSentence(
                idx, sentence, SentenceCategory.UNREPRESENTABLE, reason=item.reason
            )
    if any(_overlaps(sentence, q) for q in not_rule):
        return ClassifiedSentence(idx, sentence, SentenceCategory.NOT_RULE)
    return ClassifiedSentence(idx, sentence, SentenceCategory.UNPROCESSED)
