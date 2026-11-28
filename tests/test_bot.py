import asyncio

from aiogram import Bot
from aiohttp.test_utils import TestClient, TestServer

from expense_bot.bot import build_app
from expense_bot.config import Settings


def make_settings(**overrides):
    values = {
        "bot_token": "123456:TEST",
        "database_url": "postgresql+asyncpg://test:test@localhost:5432/test",
        **overrides,
    }
    return Settings(_env_file=None, **values)


def test_polling_mode_by_default():
    config = make_settings()
    assert config.use_webhook is False
    assert config.port == 8080


def test_webhook_mode_when_base_url_set():
    config = make_settings(webhook_base_url="https://my-bot.onrender.com/")
    assert config.use_webhook is True
    assert config.webhook_url == "https://my-bot.onrender.com/webhook"


def test_port_read_from_env(monkeypatch):
    monkeypatch.setenv("PORT", "10000")
    assert make_settings().port == 10000


def test_health_returns_ok():
    async def scenario():
        app = build_app(Bot(token="123456:TEST"), make_settings())
        async with TestClient(TestServer(app)) as client:
            response = await client.get("/health")
            assert response.status == 200
            assert await response.text() == "ok"

    asyncio.run(scenario())


def test_webhook_rejects_wrong_secret():
    async def scenario():
        app = build_app(
            Bot(token="123456:TEST"), make_settings(webhook_secret="right-secret")
        )
        async with TestClient(TestServer(app)) as client:
            response = await client.post(
                "/webhook",
                json={"update_id": 1},
                headers={"X-Telegram-Bot-Api-Secret-Token": "wrong"},
            )
            assert response.status == 401

    asyncio.run(scenario())
