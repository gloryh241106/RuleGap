"""Bộ đọc số tiền tiếng Việt (F2.7, F2.8)."""

import pytest

from rulegap.domain.money_parser import parse_money


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("10.000.000đ", 10_000_000),
        ("10.000.000 đồng", 10_000_000),
        ("10,000,000 VND", 10_000_000),
        ("10 triệu", 10_000_000),
        ("10tr", 10_000_000),
        ("1,5 triệu", 1_500_000),
        ("500 nghìn", 500_000),
        ("500k", 500_000),
        ("500000000", 500_000_000),
        ("1 tỷ", 1_000_000_000),
        ("1.000.000.000 đ", 1_000_000_000),
        ("dưới 10 triệu đồng", 10_000_000),
        ("tối đa 2,5tr", 2_500_000),
        ("10 Triệu", 10_000_000),
        ("1.5 triệu", 1_500_000),
        ("hơn 5 triệu", 5_000_000),  # so sánh, không mơ hồ
        ("dưới 10 triệu đồng trong 24 giờ", 10_000_000),
        ("10.000.000.", 10_000_000),
    ],
)
def test_f2_7_parses_vietnamese_amounts(text, value):
    assert parse_money(text) == value


@pytest.mark.parametrize(
    "text",
    [
        "1.000,50 đ",  # phần lẻ dưới 1 đồng
        "0,5 đ",
        "khoảng 10 triệu",
        "vài triệu",
        "gần 5 triệu",
        "tầm 5 triệu",
        "[đã che]",  # số tiền bị che nhầm (F2.11)
        "hạn mức [đã che] đồng",
        "0 đồng",
        "",
        "mười triệu",
        "5 triệu hoặc 10 triệu",  # hai số: không đoán
    ],
)
def test_f2_8_unclear_or_fractional_amount_needs_input(text):
    assert parse_money(text) is None
