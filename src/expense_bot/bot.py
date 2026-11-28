import asyncio

from aiogram import Bot
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from aiohttp import web

from expense_bot.config import Settings, settings
from expense_bot.handlers import dp


async def health(request: web.Request) -> web.Response:
    return web.Response(text="ok")


def build_app(bot: Bot, config: Settings) -> web.Application:
    app = web.Application()
    app.router.add_get("/health", health)
    SimpleRequestHandler(
        dispatcher=dp,
        bot=bot,
        secret_token=config.webhook_secret,
    ).register(app, path=config.webhook_path)
    setup_application(app, dp, bot=bot)
    return app


async def on_startup(bot: Bot) -> None:
    await bot.delete_my_commands()
    await bot.set_webhook(
        url=settings.webhook_url,
        secret_token=settings.webhook_secret,
    )


def run_webhook() -> None:
    bot = Bot(token=settings.bot_token)
    dp.startup.register(on_startup)
    app = build_app(bot, settings)
    web.run_app(app, host="0.0.0.0", port=settings.port)


async def run_polling() -> None:
    bot = Bot(token=settings.bot_token)
    await bot.delete_my_commands()
    await bot.delete_webhook()
    await dp.start_polling(bot)


if __name__ == "__main__":
    if settings.use_webhook:
        run_webhook()
    else:
        asyncio.run(run_polling())
