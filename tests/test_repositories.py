import re
from decimal import Decimal

from sqlalchemy.dialects import postgresql

from expense_bot.repositories import (
    like_pattern,
    month_start,
    new_invite_code,
    search_condition,
    summarize_rows,
)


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


def compile_condition(condition):
    return condition.compile(dialect=postgresql.dialect())


def test_like_pattern_wraps_term():
    assert like_pattern("קפה") == "%קפה%"


def test_like_pattern_escapes_wildcards():
    assert like_pattern("50%_off") == "%50\\%\\_off%"


def test_search_condition_uses_ilike_on_note_and_category():
    sql = str(compile_condition(search_condition(7, "קפה")))
    assert "transactions.note ILIKE" in sql
    assert "transactions.category ILIKE" in sql
    assert " OR " in sql


def test_search_condition_filters_account_and_expenses():
    params = compile_condition(search_condition(7, "קפה")).params
    values = set(params.values())
    assert 7 in values
    assert "expense" in values
    assert "%קפה%" in values


def test_month_start_is_first_day_midnight():
    start = month_start()
    assert (start.day, start.hour, start.minute, start.second) == (1, 0, 0, 0)


def test_search_condition_without_since_has_no_date_filter():
    sql = str(compile_condition(search_condition(7, "קפה")))
    assert "created_at" not in sql


def test_search_condition_with_since_filters_date():
    start = month_start()
    compiled = compile_condition(search_condition(7, "קפה", since=start))
    assert "transactions.created_at >=" in str(compiled)
    assert start in compiled.params.values()
