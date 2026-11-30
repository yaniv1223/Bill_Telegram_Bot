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
def clear_state():
    handlers.pending.clear()
    handlers.awaiting_custom.clear()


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


def test_search_reply_no_results():
    assert handlers.search_reply_text("קפה", 0, Decimal(0), []) == (
        "לא נמצאו הוצאות עבור: קפה"
    )


def test_search_reply_shows_total_and_rows():
    rows = [(datetime(2026, 11, 30, tzinfo=UTC), "קפה", "אוכל", Decimal(15))]
    text = handlers.search_reply_text("קפה", 1, Decimal(15), rows)
    assert "נמצאו 1 הוצאות" in text
    assert "סה״כ: 15.00" in text
    assert "30.11.26 קפה (אוכל) 15.00" in text
    assert "מוצגות" not in text


def test_search_reply_says_when_rows_are_cut():
    rows = [(datetime(2026, 11, 30, tzinfo=UTC), "קפה", "אוכל", Decimal(15))] * 20
    text = handlers.search_reply_text("קפה", 25, Decimal(375), rows)
    assert "נמצאו 25 הוצאות" in text
    assert "סה״כ: 375.00" in text
    assert "מוצגות 20 האחרונות" in text


def test_search_handler_calls_repository(monkeypatch):
    search = AsyncMock(return_value=(0, Decimal(0), []))
    monkeypatch.setattr(handlers, "search_expenses", search)
    message = fake_message("מצא קפה")
    run(handlers.search_handler(message))
    search.assert_called_once_with(1, "קפה", limit=handlers.SEARCH_LIMIT)
    assert answer_text(message) == "לא נמצאו הוצאות עבור: קפה"


def test_search_button_explains(monkeypatch):
    message = fake_message("חיפוש")
    run(handlers.search_help_handler(message))
    assert answer_text(message) == handlers.SEARCH_HELP_TEXT


def test_export_no_transactions(monkeypatch):
    monkeypatch.setattr(handlers, "month_transactions", AsyncMock(return_value=[]))
    message = fake_message("ייצוא")
    run(handlers.export_handler(message))
    assert answer_text(message) == "אין תנועות החודש"
    message.answer_document.assert_not_called()


def test_export_sends_xlsx(monkeypatch):
    rows = [(datetime(2026, 11, 5, tzinfo=UTC), "expense", "אוכל", Decimal(15), "קפה")]
    monkeypatch.setattr(handlers, "month_transactions", AsyncMock(return_value=rows))
    monkeypatch.setattr(handlers, "transactions_workbook", lambda rows: b"xlsx")
    message = fake_message("ייצוא")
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
