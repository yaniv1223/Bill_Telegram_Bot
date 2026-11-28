"""Read and write users, accounts, rules and transactions."""

import secrets
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, select

from expense_bot.db import session_factory
from expense_bot.models import Account, AccountMember, CategoryRule, Transaction, User


def new_invite_code() -> str:
    """Return a new random invite code."""
    return secrets.token_hex(4)


def summarize_rows(
    rows: list[tuple[str, str, Decimal]],
) -> tuple[Decimal, Decimal, list[tuple[str, Decimal]]]:
    """Return expense total, income total and per-category expense sums."""
    expense_total = Decimal(0)
    income_total = Decimal(0)
    by_category = []
    for kind, category, total in rows:
        if kind == "expense":
            expense_total += total
            by_category.append((category, total))
        else:
            income_total += total
    by_category.sort(key=lambda row: row[1], reverse=True)
    return expense_total, income_total, by_category


async def get_or_create_user(session, telegram_id: int) -> User:
    """Return the user for this Telegram id, creating it if needed."""
    result = await session.scalars(select(User).where(User.telegram_id == telegram_id))
    user = result.first()
    if user is None:
        user = User(telegram_id=telegram_id)
        session.add(user)
        await session.flush()
    return user


async def get_or_create_account(session, telegram_id: int) -> Account:
    """Return the user's account, creating a personal one if needed."""
    user = await get_or_create_user(session, telegram_id)

    result = await session.scalars(
        select(Account)
        .join(AccountMember, AccountMember.account_id == Account.id)
        .where(AccountMember.user_id == user.id)
        .order_by(AccountMember.id)
    )
    account = result.first()
    if account is not None:
        return account

    result = await session.scalars(select(Account).where(Account.user_id == user.id))
    account = result.first()
    if account is None:
        account = Account(user_id=user.id, name="Main", currency="ILS")
        session.add(account)
        await session.flush()

    session.add(AccountMember(account_id=account.id, user_id=user.id))
    await session.flush()
    return account


async def create_invite_code(telegram_id: int) -> str:
    """Return the account invite code, creating it if needed."""
    async with session_factory() as session:
        account = await get_or_create_account(session, telegram_id)
        if account.invite_code is None:
            account.invite_code = new_invite_code()
        code = account.invite_code
        await session.commit()
        return code


async def join_account(telegram_id: int, code: str) -> bool:
    """Add the user to the account with this code; return False if not found."""
    async with session_factory() as session:
        result = await session.scalars(
            select(Account).where(Account.invite_code == code)
        )
        account = result.first()
        if account is None:
            return False
        user = await get_or_create_user(session, telegram_id)
        result = await session.scalars(
            select(AccountMember).where(
                AccountMember.account_id == account.id,
                AccountMember.user_id == user.id,
            )
        )
        if result.first() is None:
            session.add(AccountMember(account_id=account.id, user_id=user.id))
        await session.commit()
        return True


async def find_category(session, user_id: int, word: str) -> str | None:
    """Return the saved category for this word, or None."""
    result = await session.scalars(
        select(CategoryRule).where(
            CategoryRule.user_id == user_id, CategoryRule.word == word
        )
    )
    rule = result.first()
    if rule is None:
        return None
    return rule.category


async def save_with_category(
    telegram_id: int,
    name: str,
    price: Decimal,
    kind: str,
    category: str,
    remember: bool = False,
) -> None:
    """Save a transaction and optionally remember the word's category."""
    async with session_factory() as session:
        account = await get_or_create_account(session, telegram_id)
        if remember:
            result = await session.scalars(
                select(CategoryRule).where(
                    CategoryRule.user_id == account.user_id,
                    CategoryRule.word == name,
                )
            )
            rule = result.first()
            if rule is None:
                session.add(
                    CategoryRule(user_id=account.user_id, word=name, category=category)
                )
            else:
                category = rule.category
        session.add(
            Transaction(
                account_id=account.id,
                amount=price,
                kind=kind,
                category=category,
                note=name,
            )
        )
        await session.commit()


async def month_summary(
    telegram_id: int,
) -> tuple[Decimal, Decimal, list[tuple[str, Decimal]]]:
    """Return month totals and per-category sums."""
    start = datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    async with session_factory() as session:
        account = await get_or_create_account(session, telegram_id)
        account_id = account.id
        await session.commit()
        result = await session.execute(
            select(
                Transaction.kind,
                Transaction.category,
                func.sum(Transaction.amount),
            )
            .where(
                Transaction.account_id == account_id,
                Transaction.created_at >= start,
            )
            .group_by(Transaction.kind, Transaction.category)
        )
        rows = result.all()
    return summarize_rows(rows)


async def recent_transactions(
    telegram_id: int, limit: int = 10
) -> list[tuple[int, str | None, Decimal, str]]:
    """Return the latest transactions of the user's account."""
    async with session_factory() as session:
        account = await get_or_create_account(session, telegram_id)
        account_id = account.id
        await session.commit()
        result = await session.execute(
            select(
                Transaction.id,
                Transaction.note,
                Transaction.amount,
                Transaction.kind,
            )
            .where(Transaction.account_id == account_id)
            .order_by(Transaction.created_at.desc(), Transaction.id.desc())
            .limit(limit)
        )
        return [tuple(row) for row in result.all()]


async def delete_transaction(telegram_id: int, transaction_id: int) -> bool:
    """Delete a transaction of the user's account; return True if deleted."""
    async with session_factory() as session:
        account = await get_or_create_account(session, telegram_id)
        transaction = await session.get(Transaction, transaction_id)
        if transaction is None or transaction.account_id != account.id:
            await session.commit()
            return False
        await session.delete(transaction)
        await session.commit()
        return True
