import asyncio
from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest

from expense_bot import handlers


def fake_message(text="", user_id=1):
    message = MagicMock()
    message.text = text
    message.from_user.id = user_id
    message.chat.id = user_id
    message.answer = AsyncMock(return_value=MagicMock(message_id=99))
    message.answer_photo = AsyncMock()
    message.answer_document = AsyncMock()
    return message


def fake_callback(data, user_id=1, message_id=99):
    callback = MagicMock()
    callback.data = data
    callback.from_user.id = user_id
    callback.message.chat.id = user_id
    callback.message.message_id = message_id
    callback.message.edit_text = AsyncMock()
    callback.message.edit_reply_markup = AsyncMock()
    callback.message.answer = AsyncMock()
    callback.answer = AsyncMock()
    return callback


def answer_text(message):
    return message.answer.call_args.args[0]


def run(coro):
    asyncio.run(coro)


@pytest.fixture(autouse=True)
def clear_state(monkeypatch):
    handlers.pending.clear()
    handlers.awaiting_custom.clear()
    monkeypatch.setattr(handlers, "check_budget_alert", AsyncMock(return_value=None))


def test_summary(monkeypatch):
    summary = AsyncMock(
        return_value=(Decimal(150), Decimal(8000), [("אוכל", Decimal(150))])
    )
    monkeypatch.setattr(handlers, "month_summary", summary)
    message = fake_message("סיכום")
    run(handlers.summary_handler(message))
    text = answer_text(message)
    assert "הוצאות: 150.00" in text
    assert "הכנסות: 8,000.00" in text
    assert "אוכל: 150.00" in text


def test_chart_no_expenses(monkeypatch):
    summary = AsyncMock(return_value=(Decimal(0), Decimal(0), []))
    monkeypatch.setattr(handlers, "month_summary", summary)
    message = fake_message("גרף")
    run(handlers.chart_handler(message))
    assert answer_text(message) == "אין הוצאות החודש"
    message.answer_photo.assert_not_called()


def test_chart_sends_photo(monkeypatch):
    summary = AsyncMock(
        return_value=(Decimal(150), Decimal(0), [("אוכל", Decimal(150))])
    )
    monkeypatch.setattr(handlers, "month_summary", summary)
    monkeypatch.setattr(handlers, "expenses_pie_chart", lambda rows: b"png")
    message = fake_message("גרף")
    run(handlers.chart_handler(message))
    message.answer_photo.assert_called_once()


def test_recent_empty(monkeypatch):
    monkeypatch.setattr(handlers, "recent_transactions", AsyncMock(return_value=[]))
    message = fake_message("אחרונות")
    run(handlers.recent_handler(message))
    assert answer_text(message) == "אין עדיין תנועות"


def test_recent_shows_delete_buttons(monkeypatch):
    rows = [(7, "קפה", Decimal(15), "expense"), (6, "משכורת", Decimal(8000), "income")]
    monkeypatch.setattr(handlers, "recent_transactions", AsyncMock(return_value=rows))
    message = fake_message("אחרונות")
    run(handlers.recent_handler(message))
    markup = message.answer.call_args.kwargs["reply_markup"]
    data = [row[0].callback_data for row in markup.inline_keyboard]
    assert data == ["del:7", "del:6"]


def test_delete_button(monkeypatch):
    delete = AsyncMock(return_value=True)
    monkeypatch.setattr(handlers, "delete_transaction", delete)
    monkeypatch.setattr(handlers, "recent_transactions", AsyncMock(return_value=[]))
    callback = fake_callback("del:7")
    run(handlers.delete_chosen(callback))
    delete.assert_called_once_with(1, 7)
    callback.message.edit_text.assert_called_once_with("אין עדיין תנועות")


def test_undo_nothing(monkeypatch):
    monkeypatch.setattr(handlers, "recent_transactions", AsyncMock(return_value=[]))
    message = fake_message("טעות")
    run(handlers.undo_last_handler(message))
    assert answer_text(message) == "אין מה למחוק"


def test_undo_deletes_last(monkeypatch):
    rows = [(7, "קפה", Decimal(15), "expense")]
    monkeypatch.setattr(handlers, "recent_transactions", AsyncMock(return_value=rows))
    delete = AsyncMock(return_value=True)
    monkeypatch.setattr(handlers, "delete_transaction", delete)
    message = fake_message("טעות")
    run(handlers.undo_last_handler(message))
    delete.assert_called_once_with(1, 7)


def test_create_shared_account(monkeypatch):
    create = AsyncMock(return_value="8238c056")
    monkeypatch.setattr(handlers, "create_invite_code", create)
    message = fake_message("ליצור חשבון משותף")
    run(handlers.create_shared_account(message))
    assert "8238c056" in answer_text(message)


def test_join_without_code(monkeypatch):
    join = AsyncMock()
    monkeypatch.setattr(handlers, "join_account", join)
    message = fake_message("להצטרף")
    run(handlers.join_shared_account(message))
    join.assert_not_called()
    assert "צריך לכתוב" in answer_text(message)


def test_join_success(monkeypatch):
    monkeypatch.setattr(handlers, "join_account", AsyncMock(return_value=True))
    message = fake_message("להצטרף 8238c056")
    run(handlers.join_shared_account(message))
    assert answer_text(message) == "הצטרפת לחשבון המשותף ✅"


def test_join_wrong_code(monkeypatch):
    monkeypatch.setattr(handlers, "join_account", AsyncMock(return_value=False))
    message = fake_message("להצטרף 00000000")
    run(handlers.join_shared_account(message))
    assert "הקוד לא נמצא" in answer_text(message)


def test_missing_amount(monkeypatch):
    save = AsyncMock()
    monkeypatch.setattr(handlers, "save_with_category", save)
    message = fake_message()
    run(handlers.save_transaction(message, "קפה", "expense"))
    save.assert_not_called()
    assert "חסר שם או סכום" in answer_text(message)


def test_zero_amount(monkeypatch):
    save = AsyncMock()
    monkeypatch.setattr(handlers, "save_with_category", save)
    message = fake_message()
    run(handlers.save_transaction(message, "קפה 0", "expense"))
    save.assert_not_called()
    assert "גדול מאפס" in answer_text(message)


def test_income_saved(monkeypatch):
    save = AsyncMock()
    monkeypatch.setattr(handlers, "save_with_category", save)
    message = fake_message()
    run(handlers.save_transaction(message, "משכורת 8000", "income"))
    save.assert_called_once_with(1, "משכורת", Decimal(8000), "income", "הכנסה")


def fake_session_factory():
    session = MagicMock()
    session.commit = AsyncMock()
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=session)
    context.__aexit__ = AsyncMock(return_value=False)
    return lambda: context


def patch_category_lookup(monkeypatch, found):
    monkeypatch.setattr(handlers, "session_factory", fake_session_factory())
    account = MagicMock(user_id=5)
    monkeypatch.setattr(
        handlers, "get_or_create_account", AsyncMock(return_value=account)
    )
    monkeypatch.setattr(handlers, "find_category", AsyncMock(return_value=found))


def test_expense_known_word(monkeypatch):
    patch_category_lookup(monkeypatch, "אוכל")
    save = AsyncMock()
    monkeypatch.setattr(handlers, "save_with_category", save)
    message = fake_message()
    run(handlers.save_transaction(message, "קפה 15", "expense"))
    save.assert_called_once_with(1, "קפה", Decimal(15), "expense", "אוכל")


def test_expense_new_word_asks_category(monkeypatch):
    patch_category_lookup(monkeypatch, None)
    save = AsyncMock()
    monkeypatch.setattr(handlers, "save_with_category", save)
    message = fake_message()
    run(handlers.save_transaction(message, "קפה 15", "expense"))
    save.assert_not_called()
    assert handlers.pending[(1, 99)] == ("קפה", Decimal(15), "expense")


def test_category_button_saves_and_remembers(monkeypatch):
    save = AsyncMock()
    monkeypatch.setattr(handlers, "save_with_category", save)
    handlers.pending[(1, 99)] = ("קפה", Decimal(15), "expense")
    run(handlers.category_chosen(fake_callback("cat:אוכל")))
    save.assert_called_once_with(
        1, "קפה", Decimal(15), "expense", "אוכל", remember=True
    )


def test_category_other_waits_for_text(monkeypatch):
    save = AsyncMock()
    monkeypatch.setattr(handlers, "save_with_category", save)
    handlers.pending[(1, 99)] = ("קפה", Decimal(15), "expense")
    run(handlers.category_chosen(fake_callback("cat:אחר")))
    save.assert_not_called()
    assert handlers.awaiting_custom[1] == ("קפה", Decimal(15), "expense")


def test_custom_category_text_saved(monkeypatch):
    save = AsyncMock()
    monkeypatch.setattr(handlers, "save_with_category", save)
    handlers.awaiting_custom[1] = ("קפה", Decimal(15), "expense")
    run(handlers.custom_category_handler(fake_message("בתי קפה")))
    save.assert_called_once_with(
        1, "קפה", Decimal(15), "expense", "בתי קפה", remember=True
    )


def test_random_text_ignored(monkeypatch):
    save = AsyncMock()
    monkeypatch.setattr(handlers, "save_with_category", save)
    message = fake_message("שלום")
    run(handlers.custom_category_handler(message))
    save.assert_not_called()
    message.answer.assert_not_called()


def test_tour_next_step():
    callback = fake_callback("tour:1")
    run(handlers.tour_step(callback))
    callback.message.edit_text.assert_called_once()
    assert callback.message.edit_text.call_args.args[0] == handlers.TOUR_STEPS[1]


def test_tour_done_sends_keyboard():
    callback = fake_callback("tour:done")
    run(handlers.tour_step(callback))
    callback.message.edit_text.assert_called_once_with(handlers.TOUR_DONE_TEXT)
    callback.message.answer.assert_called_once()


def test_export_no_transactions(monkeypatch):
    monkeypatch.setattr(handlers, "month_transactions", AsyncMock(return_value=[]))
    message = fake_message("אקסל")
    run(handlers.export_handler(message))
    assert answer_text(message) == "אין תנועות החודש"
    message.answer_document.assert_not_called()


def test_export_sends_xlsx(monkeypatch):
    rows = [(datetime(2026, 11, 5, tzinfo=UTC), "expense", "אוכל", Decimal(15), "קפה")]
    monkeypatch.setattr(handlers, "month_transactions", AsyncMock(return_value=rows))
    monkeypatch.setattr(handlers, "transactions_workbook", lambda rows: b"xlsx")
    message = fake_message("אקסל")
    run(handlers.export_handler(message))
    message.answer_document.assert_called_once()
    document = message.answer_document.call_args.args[0]
    assert document.filename.endswith(".xlsx")


def test_word_summary_lines_list_all_rows_and_total():
    rows = [
        (datetime(2026, 11, day, tzinfo=UTC), "קפה", "אוכל", Decimal(15))
        for day in range(1, 31)
    ]
    lines = handlers.word_summary_lines("קפה", 30, Decimal(450), rows)
    assert lines[0] == "סיכום החודש עבור: קפה"
    assert sum("קפה (אוכל) 15.00" in line for line in lines) == 30
    assert lines[-1] == "30 הוצאות, סה״כ: 450.00"


def test_word_summary_lines_no_results():
    assert handlers.word_summary_lines("קפה", 0, Decimal(0), []) == [
        "אין החודש הוצאות עבור: קפה"
    ]


def test_split_message_keeps_short_text_together():
    assert handlers.split_message(["a", "b", "c"]) == ["a\nb\nc"]


def test_split_message_splits_long_text():
    lines = ["x" * 40] * 300
    messages = handlers.split_message(lines, limit=4096)
    assert len(messages) > 1
    assert all(len(text) <= 4096 for text in messages)
    assert "\n".join(messages).split("\n") == lines


def test_word_summary_handler_uses_month_and_no_limit(monkeypatch):
    search = AsyncMock(return_value=(0, Decimal(0), []))
    monkeypatch.setattr(handlers, "search_expenses", search)
    message = fake_message("סיכום קפה")
    run(handlers.word_summary_handler(message))
    args = search.call_args
    assert args.args == (1, "קפה")
    assert args.kwargs["limit"] is None
    assert args.kwargs["since"].day == 1
    assert answer_text(message) == "אין החודש הוצאות עבור: קפה"


def test_word_summary_handler_sends_several_messages(monkeypatch):
    rows = [(datetime(2026, 11, 5, tzinfo=UTC), "x" * 150, "אוכל", Decimal(1))] * 100
    search = AsyncMock(return_value=(100, Decimal(100), rows))
    monkeypatch.setattr(handlers, "search_expenses", search)
    message = fake_message("סיכום x")
    run(handlers.word_summary_handler(message))
    assert message.answer.call_count > 1
    last = message.answer.call_args.args[0]
    assert last.endswith("100 הוצאות, סה״כ: 100.00")


def test_budget_status_text_without_budget():
    assert "עוד לא הגדרת תקציב" in handlers.budget_status_text(None, Decimal(100))


def test_budget_status_text_shows_left():
    text = handlers.budget_status_text(Decimal(3000), Decimal(1200))
    assert "תקציב חודשי: 3,000.00" in text
    assert "הוצאת החודש: 1,200.00" in text
    assert "נשאר: 1,800.00" in text


def test_budget_status_text_over_budget():
    text = handlers.budget_status_text(Decimal(1000), Decimal(1250))
    assert "חרגת ב: 250.00" in text


def test_budget_alert_text_levels():
    assert "80%" in handlers.budget_alert_text(80, Decimal(850), Decimal(1000))
    assert "עברת" in handlers.budget_alert_text(100, Decimal(1100), Decimal(1000))


def test_set_budget_saves_amount(monkeypatch):
    save = AsyncMock()
    monkeypatch.setattr(handlers, "set_budget", save)
    monkeypatch.setattr(
        handlers, "budget_status", AsyncMock(return_value=(Decimal(3000), Decimal(0)))
    )
    message = fake_message("תקציב 3,000")
    run(handlers.set_budget_handler(message))
    save.assert_called_once_with(1, Decimal(3000))
    assert "נשמר" in answer_text(message)


def test_set_budget_zero_removes(monkeypatch):
    save = AsyncMock()
    monkeypatch.setattr(handlers, "set_budget", save)
    message = fake_message("תקציב 0")
    run(handlers.set_budget_handler(message))
    save.assert_called_once_with(1, None)
    assert answer_text(message) == "התקציב החודשי בוטל"


def test_set_budget_invalid_amount(monkeypatch):
    save = AsyncMock()
    monkeypatch.setattr(handlers, "set_budget", save)
    message = fake_message("תקציב הרבה")
    run(handlers.set_budget_handler(message))
    save.assert_not_called()
    assert "לא הבנתי" in answer_text(message)


def test_remove_budget(monkeypatch):
    save = AsyncMock()
    monkeypatch.setattr(handlers, "set_budget", save)
    message = fake_message("בטל תקציב")
    run(handlers.remove_budget_handler(message))
    save.assert_called_once_with(1, None)


def test_budget_handler_shows_status(monkeypatch):
    monkeypatch.setattr(
        handlers,
        "budget_status",
        AsyncMock(return_value=(Decimal(2000), Decimal(500))),
    )
    message = fake_message("תקציב")
    run(handlers.budget_handler(message))
    assert "נשאר: 1,500.00" in answer_text(message)


def test_expense_sends_budget_warning(monkeypatch):
    patch_category_lookup(monkeypatch, "אוכל")
    monkeypatch.setattr(handlers, "save_with_category", AsyncMock())
    monkeypatch.setattr(
        handlers,
        "check_budget_alert",
        AsyncMock(return_value=(80, Decimal(850), Decimal(1000))),
    )
    message = fake_message()
    run(handlers.save_transaction(message, "קפה 15", "expense"))
    assert "80%" in answer_text(message)


def test_income_does_not_check_budget(monkeypatch):
    monkeypatch.setattr(handlers, "save_with_category", AsyncMock())
    check = AsyncMock(return_value=None)
    monkeypatch.setattr(handlers, "check_budget_alert", check)
    run(handlers.save_transaction(fake_message(), "משכורת 8000", "income"))
    check.assert_not_called()


def test_category_button_checks_budget(monkeypatch):
    monkeypatch.setattr(handlers, "save_with_category", AsyncMock())
    check = AsyncMock(return_value=(100, Decimal(1100), Decimal(1000)))
    monkeypatch.setattr(handlers, "check_budget_alert", check)
    handlers.pending[(1, 99)] = ("קפה", Decimal(15), "expense")
    callback = fake_callback("cat:אוכל")
    run(handlers.category_chosen(callback))
    assert "עברת" in callback.message.answer.call_args.args[0]


def test_months_chart_no_expenses(monkeypatch):
    months = [("2026-10", Decimal(0)), ("2026-11", Decimal(0))]
    monkeypatch.setattr(handlers, "monthly_expenses", AsyncMock(return_value=months))
    message = fake_message("גרף חודשים")
    run(handlers.months_chart_handler(message))
    assert "אין הוצאות" in answer_text(message)
    message.answer_photo.assert_not_called()


def test_months_chart_sends_photo(monkeypatch):
    months = [("2026-10", Decimal(0)), ("2026-11", Decimal(450))]
    monkeypatch.setattr(handlers, "monthly_expenses", AsyncMock(return_value=months))
    monkeypatch.setattr(handlers, "monthly_bar_chart", lambda rows: b"png")
    message = fake_message("גרף חודשים")
    run(handlers.months_chart_handler(message))
    message.answer_photo.assert_called_once()


@pytest.mark.parametrize(
    ("words", "text"),
    [
        (handlers.SUMMARY_WORDS, "итог"),
        (handlers.SUMMARY_WORDS, "Итог"),
        (handlers.SUMMARY_WORDS, "סיכום"),
        (handlers.CHART_WORDS, "ГРАФИК"),
        (handlers.RECENT_WORDS, "Последние"),
        (handlers.UNDO_WORDS, "ошибка"),
        (handlers.MONTHS_CHART_WORDS, "График месяцы"),
        (handlers.MONTHS_CHART_WORDS, "גרף חודשים"),
        (handlers.BUDGET_WORDS, "Бюджет"),
        (handlers.EXPORT_WORDS, "Эксель"),
        (handlers.EXPORT_WORDS, "אקסל"),
    ],
)
def test_text_is_matches_hebrew_and_russian(words, text):
    assert handlers.text_is(words).resolve(fake_message(text))


@pytest.mark.parametrize(
    ("words", "text"),
    [
        (handlers.SUMMARY_WORDS, "итоги"),
        (handlers.SUMMARY_WORDS, "итог кофе"),
        (handlers.CHART_WORDS, "график месяцы"),
        (handlers.BUDGET_WORDS, "бюджет 3000"),
    ],
)
def test_text_is_rejects_other_text(words, text):
    assert not handlers.text_is(words).resolve(fake_message(text))


def test_text_is_rejects_message_without_text():
    message = fake_message()
    message.text = None
    assert not handlers.text_is(handlers.SUMMARY_WORDS).resolve(message)


@pytest.mark.parametrize(
    ("words", "text", "rest"),
    [
        (handlers.EXPENSE_WORDS, "расход кофе 15", "кофе 15"),
        (handlers.EXPENSE_WORDS, "Расход Кофе 15", "Кофе 15"),
        (handlers.EXPENSE_WORDS, "הוצאה קפה 15", "קפה 15"),
        (handlers.INCOME_WORDS, "доход зарплата 8000", "зарплата 8000"),
        (handlers.INCOME_WORDS, "הכנסה משכורת 8000", "משכורת 8000"),
        (handlers.SUMMARY_WORDS, "ИТОГ кофе", "кофе"),
        (handlers.BUDGET_WORDS, "бюджет 3000", "3000"),
    ],
)
def test_command_rest_returns_text_after_word(words, text, rest):
    assert handlers.command_rest(text, words) == rest
    assert handlers.text_starts(words).resolve(fake_message(text))


@pytest.mark.parametrize("text", ["расход", "расходы кофе 15", "кофе 15", None])
def test_command_rest_none_without_word(text):
    assert handlers.command_rest(text, handlers.EXPENSE_WORDS) is None


def test_russian_expense_saved(monkeypatch):
    patch_category_lookup(monkeypatch, "אוכל")
    save = AsyncMock()
    monkeypatch.setattr(handlers, "save_with_category", save)
    message = fake_message("Расход кофе 15")
    run(handlers.expense_text_handler(message))
    save.assert_called_once_with(1, "кофе", Decimal(15), "expense", "אוכל")


def test_russian_income_saved(monkeypatch):
    save = AsyncMock()
    monkeypatch.setattr(handlers, "save_with_category", save)
    message = fake_message("доход зарплата 8000")
    run(handlers.income_text_handler(message))
    save.assert_called_once_with(1, "зарплата", Decimal(8000), "income", "הכנסה")


def test_hebrew_expense_still_saved(monkeypatch):
    patch_category_lookup(monkeypatch, "אוכל")
    save = AsyncMock()
    monkeypatch.setattr(handlers, "save_with_category", save)
    message = fake_message("הוצאה קפה 15")
    run(handlers.expense_text_handler(message))
    save.assert_called_once_with(1, "קפה", Decimal(15), "expense", "אוכל")


def test_russian_word_summary(monkeypatch):
    search = AsyncMock(return_value=(0, Decimal(0), []))
    monkeypatch.setattr(handlers, "search_expenses", search)
    message = fake_message("итог кофе")
    run(handlers.word_summary_handler(message))
    assert search.call_args.args == (1, "кофе")


def test_russian_set_budget(monkeypatch):
    save = AsyncMock()
    monkeypatch.setattr(handlers, "set_budget", save)
    monkeypatch.setattr(
        handlers, "budget_status", AsyncMock(return_value=(Decimal(3000), Decimal(0)))
    )
    message = fake_message("Бюджет 3000")
    run(handlers.set_budget_handler(message))
    save.assert_called_once_with(1, Decimal(3000))


def test_russian_set_budget_zero_removes(monkeypatch):
    save = AsyncMock()
    monkeypatch.setattr(handlers, "set_budget", save)
    message = fake_message("бюджет 0")
    run(handlers.set_budget_handler(message))
    save.assert_called_once_with(1, None)
