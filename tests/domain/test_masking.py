"""Che dữ liệu định danh (F2.11, HLD 7)."""

import pytest

from rulegap.domain.masking import MASK, mask


def test_f2_11_phone_with_spaces_is_masked():
    assert mask("Gọi 0912 345 678 nếu cần") == "Gọi [đã che] nếu cần"


def test_f2_11_amount_after_money_word_is_kept():
    assert mask("hạn mức 500000000 mỗi ngày") == "hạn mức 500000000 mỗi ngày"


def test_f2_11_account_number_is_masked():
    assert mask("STK 1234567890123") == "STK [đã che]"


@pytest.mark.parametrize(
    "text",
    [
        "Liên hệ +84 912 345 678.",
        "Liên hệ 0912.345.678.",
        "Liên hệ 0912-345-678.",
        "Liên hệ 02838123456.",
    ],
)
def test_f2_11_phone_formats_are_masked(text):
    assert mask(text) == f"Liên hệ {MASK}."


def test_f2_11_phone_is_masked_even_after_money_word():
    assert mask("chuyển 0912345678") == f"chuyển {MASK}"


@pytest.mark.parametrize(
    "text",
    [
        "tối đa 500000000 mỗi ngày",
        "chuyển 900000000 cho người nhận",
        "vượt 123456789",
        "mỗi giao dịch 300000000",
        "Hạn mức: 500000000",
    ],
)
def test_f2_11_long_number_after_money_word_is_kept(text):
    assert mask(text) == text


@pytest.mark.parametrize(
    "text",
    [
        "500000000đ",
        "500000000 đ",
        "500000000 đồng",
        "500000000 VND",
        "500000000 nghìn",
        "500000000k",
        "500000000 triệu",
        "500000000 tr",
    ],
)
def test_f2_11_long_number_before_money_unit_is_kept(text):
    assert mask(text) == text


def test_f2_11_long_number_after_tu_is_still_masked():
    # "từ" không phải từ chỉ tiền (architecture 12).
    assert mask("từ 1234567890 trở lên") == f"từ {MASK} trở lên"


def test_f2_11_unit_prefix_inside_a_word_does_not_protect_number():
    assert mask("số 123456789 trong hồ sơ") == f"số {MASK} trong hồ sơ"


@pytest.mark.parametrize("text", ["10.000.000đ", "1.000.000.000 đồng", "dưới 10 triệu", "12345678"])
def test_f2_11_short_and_dotted_amounts_are_never_touched(text):
    assert mask(text) == text


def test_masking_twice_gives_same_text():
    text = "Gọi 0912 345 678, STK 1234567890123, hạn mức 500000000."
    once = mask(text)
    assert mask(once) == once
