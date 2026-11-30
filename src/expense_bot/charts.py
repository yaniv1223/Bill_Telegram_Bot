"""Build chart images for the bot."""

from decimal import Decimal
from io import BytesIO

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt


def expenses_pie_chart(by_category: list[tuple[str, Decimal]]) -> bytes:
    """Return a PNG pie chart of expenses by category."""
    labels = [category for category, _ in by_category]
    values = [float(total) for _, total in by_category]

    fig, ax = plt.subplots(figsize=(6, 6))
    ax.pie(values, labels=labels, autopct="%1.0f%%", startangle=90)
    ax.set_title("הוצאות החודש לפי קטגוריה")
    ax.axis("equal")

    buffer = BytesIO()
    fig.savefig(buffer, format="png", bbox_inches="tight")
    plt.close(fig)
    return buffer.getvalue()


def month_label(key: str) -> str:
    """Return a YYYY-MM month key as MM/YYYY."""
    year, month = key.split("-")
    return f"{month}/{year}"


def monthly_bar_chart(months: list[tuple[str, Decimal]]) -> bytes:
    """Return a PNG bar chart of total expenses per month."""
    labels = [month_label(key) for key, _ in months]
    values = [float(total) for _, total in months]

    fig, ax = plt.subplots(figsize=(8, 5))
    bars = ax.bar(labels, values, color="#1f77b4")
    ax.bar_label(bars, labels=[f"{value:,.0f}" for value in values], padding=3)
    ax.set_title("הוצאות לפי חודש")
    ax.set_ylim(0, max(values + [1]) * 1.15)
    ax.spines[["top", "right"]].set_visible(False)

    buffer = BytesIO()
    fig.savefig(buffer, format="png", bbox_inches="tight")
    plt.close(fig)
    return buffer.getvalue()
