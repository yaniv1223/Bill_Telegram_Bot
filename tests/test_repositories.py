import re
from decimal import Decimal

from expense_bot.repositories import new_invite_code, summarize_rows


def test_invite_code_is_8_hex_chars():
    code = new_invite_code()
    assert re.fullmatch(r"[0-9a-f]{8}", code)


def test_invite_codes_are_different():
    codes = {new_invite_code() for _ in range(50)}
    assert len(codes) == 50


def test_summarize_rows_totals():
    rows = [
        ("expense", "אוכל", Decimal(100)),
        ("expense", "תחבורה", Decimal(50)),
        ("income", "הכנסה", Decimal(8000)),
    ]
    expenses, income, by_category = summarize_rows(rows)
    assert expenses == Decimal(150)
    assert income == Decimal(8000)


def test_summarize_rows_sorted_biggest_first():
    rows = [
        ("expense", "תחבורה", Decimal(50)),
        ("expense", "אוכל", Decimal(300)),
        ("expense", "קניות", Decimal(120)),
    ]
    _, _, by_category = summarize_rows(rows)
    assert [category for category, _ in by_category] == ["אוכל", "קניות", "תחבורה"]


def test_summarize_rows_income_not_in_categories():
    rows = [("income", "הכנסה", Decimal(8000))]
    expenses, income, by_category = summarize_rows(rows)
    assert expenses == Decimal(0)
    assert by_category == []


def test_summarize_rows_empty():
    assert summarize_rows([]) == (Decimal(0), Decimal(0), [])
