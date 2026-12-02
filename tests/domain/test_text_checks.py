"""Kiểm trích dẫn (HLD 5.1) và phân loại câu (HLD 3.1, 5.2)."""

from rulegap.domain.quote_check import quote_in_text
from rulegap.domain.sentences import (
    RuleQuote,
    SentenceCategory,
    Unrepresentable,
    classify,
    split_sentences,
)

TEXT = (
    "Giao dịch tới người nhận mới phải dưới 10.000.000 đ trong 24 giờ.  Khách có thể "
    "nâng hạn mức.\nKhông giao dịch ở nước ngoài. Cảm ơn quý khách!"
)


def test_quote_found_after_whitespace_and_quote_mark_normalization():
    text = "Luật “tối đa   10 triệu”\nmỗi ngày."
    assert quote_in_text('Luật "tối đa 10 triệu" mỗi ngày', text)


def test_invented_quote_is_rejected():
    assert not quote_in_text("Chuyển tối đa 20 triệu mỗi ngày", TEXT)


def test_empty_quote_is_rejected():
    assert not quote_in_text("   ", TEXT)


def test_quote_check_does_not_ignore_case():
    assert not quote_in_text("khách có thể nâng hạn mức", TEXT)


def test_split_keeps_dotted_amounts_together():
    assert split_sentences(TEXT) == (
        "Giao dịch tới người nhận mới phải dưới 10.000.000 đ trong 24 giờ.",
        "Khách có thể nâng hạn mức.",
        "Không giao dịch ở nước ngoài.",
        "Cảm ơn quý khách!",
    )


def test_split_strips_list_markers():
    assert split_sentences("1. Tối đa 10 triệu.\n- Chờ 24 giờ.") == (
        "Tối đa 10 triệu.",
        "Chờ 24 giờ.",
    )


def test_every_sentence_gets_exactly_one_category():
    result = classify(
        TEXT,
        rule_quotes=[RuleQuote("R1", "phải dưới 10.000.000 đ trong 24 giờ")],
        unrepresentable=[Unrepresentable("Không giao dịch ở nước ngoài.", "vị trí")],
        not_rule=["Cảm ơn quý khách!"],
    )
    assert [(s.category, s.rule_code, s.reason) for s in result] == [
        (SentenceCategory.QUOTED, "R1", None),
        (SentenceCategory.UNPROCESSED, None, None),
        (SentenceCategory.UNREPRESENTABLE, None, "vị trí"),
        (SentenceCategory.NOT_RULE, None, None),
    ]
