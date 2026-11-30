# Expense Bot

A personal finance assistant that lives in Telegram. Type `הוצאה קפה 15` ("expense coffee 15") and the bot records it, learns which category "coffee" belongs to, and keeps a running picture of your month: summaries, charts, a monthly budget with alerts, and an Excel export. Two people can share one account with an invite code.

The whole system runs on free tiers only (no credit card anywhere): Telegram Bot API, Neon serverless Postgres, Render, GitHub Actions and UptimeRobot.

> The bot's user interface is in Hebrew. The code, tests and documentation are in English.

<!-- SCREENSHOT: add a short GIF or 2-3 screenshots here, for example docs/screenshots/demo.gif -->
<!-- ![Demo](docs/screenshots/demo.gif) -->

---

## Features

**Recording money**
- **Free-text input.** `הוצאה <name> <amount>` saves an expense and `הכנסה <name> <amount>` saves income. The amount can come first or last, and thousands separators (`1,200`) are accepted.
- **Self-learning categories.** The first time a word appears, the bot asks for a category with inline buttons (food, transport, shopping, other). Choosing "other" lets you type your own category. The choice is stored in a per-user dictionary table, so the same word is categorised automatically from then on. No LLM is involved: it is a deterministic lookup.
- **Fix mistakes.** `אחרונות` ("recent") lists the last 10 transactions with a delete button on each, and `טעות` ("mistake") removes the most recent one.

**Understanding spending**
- **Monthly summary** (`סיכום`): total expenses, total income and a breakdown by category.
- **Word summary** (`סיכום קפה`): every expense this month that matches a word, with dates, categories and a total. Long results are split to respect Telegram's 4096-character message limit.
- **Pie chart** (`גרף`) of this month's expenses by category, and a **bar chart** (`גרף חודשים`) of total expenses over the last 6 months, rendered server-side with matplotlib.
- **Excel export** (`אקסל`): an `.xlsx` file of the month's transactions, right-to-left, with typed date and number columns.

**Budgeting and sharing**
- **Monthly budget** (`תקציב 3000`): the bot shows what was spent and what is left, and sends an alert when spending crosses 80% and again at 100%. The last alert level is stored in the database, so each alert is sent once per month, even across restarts.
- **Shared accounts.** `ליצור חשבון משותף` creates an invite code; a partner joins with `להצטרף <code>` and both people write to the same account.

**Onboarding**
- A persistent reply keyboard with the main actions, and an 8-step interactive tour on `/start` (back/next buttons). `עזרה` ("help") replays it.

<!-- SCREENSHOT: docs/screenshots/categories.png (category buttons for a new word) -->
<!-- SCREENSHOT: docs/screenshots/charts.png (pie chart and 6-month bar chart) -->
<!-- SCREENSHOT: docs/screenshots/budget-alert.png (80% budget alert) -->

---

## Architecture

```
               Telegram
                  │  updates (HTTPS webhook in production, long polling locally)
                  ▼
┌──────────────────────────────────────────────────────────┐
│ bot.py         entry point: aiohttp app, /webhook, /health│
├──────────────────────────────────────────────────────────┤
│ handlers.py    aiogram routes: text commands, buttons,    │
│                keyboards, reply formatting                │
├──────────────┬──────────────┬──────────────┬─────────────┤
│ parsers.py   │ charts.py    │ exports.py   │ config.py   │
│ text→amount  │ matplotlib   │ openpyxl     │ Pydantic    │
│ (pure)       │ PNG (pure)   │ .xlsx (pure) │ Settings    │
├──────────────┴──────────────┴──────────────┴─────────────┤
│ repositories.py  all database reads and writes            │
├──────────────────────────────────────────────────────────┤
│ models.py / db.py   SQLAlchemy 2 async models + engine    │
└──────────────────────────────────────────────────────────┘
                  │  asyncpg (TLS)
                  ▼
          Neon Postgres  (schema managed by Alembic)
```

Design choices:
- **Thin handlers, isolated I/O.** Handlers only parse the request and format the reply. All SQL lives in `repositories.py`, and parsing, chart rendering and Excel generation are pure functions that take data and return bytes. This keeps most of the logic testable without Telegram or a database.
- **One codebase, two run modes.** If `WEBHOOK_BASE_URL` is set the bot starts an aiohttp server and registers a webhook protected by a secret token; otherwise it uses long polling for local development.
- **Configuration from the environment.** Settings are loaded and validated by Pydantic Settings from environment variables or a local `.env` file. No secrets are stored in the repository.
- **Resilient connections.** The async engine uses `pool_pre_ping` and `pool_recycle` because the serverless database closes idle connections.

### Data model

| Table | Purpose |
|---|---|
| `users` | One row per Telegram user |
| `accounts` | A wallet with currency, optional invite code, monthly budget and last budget alert sent |
| `account_members` | Users who joined a shared account |
| `transactions` | Expenses and income: amount (`NUMERIC(12,2)`), kind, category, note, timestamp |
| `category_rules` | Per-user dictionary from word to category (unique per user and word) |

Money is handled as `Decimal` end to end, never as float, except when values are passed to the chart library.

---

## Tech stack

| Area | Tools |
|---|---|
| Language | Python 3.12 |
| Bot framework | aiogram 3 (async), aiohttp |
| Database | Neon serverless PostgreSQL, SQLAlchemy 2 (async) + asyncpg, Alembic migrations |
| Config | Pydantic Settings |
| Charts / files | matplotlib, openpyxl |
| Tooling | uv (dependencies and lockfile), ruff (lint), pytest |
| Delivery | Docker, Render (free web service), GitHub Actions, UptimeRobot |

---

## Running locally

Prerequisites: Python 3.12, [uv](https://docs.astral.sh/uv/), a Telegram bot token from [@BotFather](https://t.me/BotFather), and a PostgreSQL database (a free [Neon](https://neon.tech) project works).

```bash
git clone https://github.com/yaniv1223/Bill_Telegram_Bot.git
cd Bill_Telegram_Bot
uv sync
cp .env.example .env        # then fill in the values
uv run alembic upgrade head # create the tables
uv run python -m expense_bot.bot
```

With `WEBHOOK_BASE_URL` left empty, the bot runs in polling mode. Only one instance can receive updates for a given token, so starting it locally removes any production webhook until that service restarts.

### Environment variables

| Variable | Required | Description |
|---|---|---|
| `BOT_TOKEN` | yes | Telegram bot token from BotFather |
| `DATABASE_URL` | yes | Async SQLAlchemy URL, e.g. `postgresql+asyncpg://USER:PASSWORD@HOST/DB?ssl=require` |
| `WEBHOOK_BASE_URL` | no | Public base URL of the service. When set, webhook mode is used |
| `WEBHOOK_SECRET` | with webhook | Secret token Telegram sends in each webhook request |
| `WEBHOOK_PATH` | no | Webhook path, default `/webhook` |
| `PORT` | no | HTTP port in webhook mode, default `8080` |

---

## Tests and code quality

```bash
uv run pytest
uv run ruff check .
```

The suite has 100+ unit tests covering the parsers, charts, Excel export, keyboards, the webhook app, handler flows (Telegram objects and repository calls are mocked with `AsyncMock`) and repository helpers such as month boundaries, budget alert levels and the generated SQL for searches. Tests do not need a real database or bot token.

GitHub Actions runs ruff and pytest on every push.

<!-- BADGE: once the workflow file is in the repo, add its status badge here, for example:
![CI](https://github.com/yaniv1223/Bill_Telegram_Bot/actions/workflows/<workflow-file>.yml/badge.svg) -->

---

## Deployment

- **Image.** A slim `python:3.12-slim` Docker image installs locked dependencies with `uv sync --frozen --no-dev` and runs as a non-root user. Tests, migrations and local files are excluded through `.dockerignore`.
- **Hosting.** Render free web service built from the Dockerfile, with the environment variables above set in the Render dashboard. On startup the bot registers its webhook with Telegram.
- **Health and keep-alive.** `GET /health` returns `ok`. UptimeRobot pings it so the free instance does not sleep after inactivity.
- **Migrations.** Render does not run migrations. Any change that adds an Alembic revision is applied with `uv run alembic upgrade head` before pushing, so the deployed code never runs against an older schema.

---

## Roadmap

- [ ] **Receipt scanning:** send a photo of a receipt and record store, date and total as one expense, categorised through the existing word dictionary.
- [ ] **Own receipt model:** fine-tune a document-understanding model (Donut or LayoutLMv3) on collected receipts and benchmark it against a general-purpose OCR/LLM baseline.
- [ ] Recurring expenses (rent, subscriptions).
- [ ] Automatic weekly summary.
- [ ] Persist the "waiting for a category" state in the database so it survives a restart of the free instance.

---

## Project structure

```
src/expense_bot/
  bot.py            entry point (webhook or polling)
  handlers.py       Telegram handlers and keyboards
  repositories.py   database access
  models.py         SQLAlchemy models
  db.py             async engine and session factory
  config.py         settings from environment
  parsers.py        free-text amount parsing
  charts.py         pie and bar charts
  exports.py        Excel export
migrations/         Alembic revisions
tests/              pytest suite
Dockerfile
```

---

## Author

Built by Yaniv as a personal project and portfolio piece.
<!-- Add your LinkedIn URL here -->
