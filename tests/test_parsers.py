from decimal import Decimal

import pytest

from expense_bot.parsers import parse_amount_text, split_name_and_amount


def test_plain_number():
    assert parse_amount_text("15") == Decimal(15)


def test_comma_remove():
    assert parse_amount_text("80,000,000") == Decimal(80000000)


def test_decimal_number():
    assert parse_amount_text("12.5") == Decimal("12.5")


def test_invalid_returns_none():
    assert parse_amount_text("abc") is None


@pytest.mark.parametrize(
    "text, expected",
    [
        ("קפה 15", ("קפה", Decimal(15))),
        ("15 קפה", ("קפה", Decimal(15))),
        ("ארוחת ערב במסעדה 230", ("ארוחת ערב במסעדה", Decimal(230))),
        ("230 ארוחת ערב", ("ארוחת ערב", Decimal(230))),
        ("שכירות 1,200", ("שכירות", Decimal(1200))),
        ("קפה 12.5", ("קפה", Decimal("12.5"))),
    ],
)
def test_split_name_and_amount(text, expected):
    assert split_name_and_amount(text) == expected


@pytest.mark.parametrize("text", ["קפה", "15", "", "קפה טעים"])
def test_split_name_and_amount_returns_none(text):
    assert split_name_and_amount(text) is None
