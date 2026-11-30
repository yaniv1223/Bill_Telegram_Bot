from decimal import Decimal

from expense_bot.charts import expenses_pie_chart, month_label, monthly_bar_chart

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def test_chart_is_png():
    image = expenses_pie_chart([("אוכל", Decimal(450)), ("תחבורה", Decimal(120))])
    assert image.startswith(PNG_SIGNATURE)


def test_chart_with_one_category():
    image = expenses_pie_chart([("קניות", Decimal("99.90"))])
    assert image.startswith(PNG_SIGNATURE)
    assert len(image) > 1000


def test_month_label():
    assert month_label("2026-11") == "11/2026"


def test_monthly_bar_chart_is_png():
    months = [("2026-06", Decimal(0)), ("2026-07", Decimal("1200.50"))]
    image = monthly_bar_chart(months)
    assert image.startswith(PNG_SIGNATURE)
    assert len(image) > 1000


def test_monthly_bar_chart_all_zero():
    image = monthly_bar_chart([("2026-11", Decimal(0))])
    assert image.startswith(PNG_SIGNATURE)
