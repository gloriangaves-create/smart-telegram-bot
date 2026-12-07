"""Точка входу Smart Telegram Bot: ініціалізація БД, планувальника та polling."""

from __future__ import annotations

import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand

from bot.config import load_config
from bot.db import Database
from bot.handlers import setup_routers
from bot.scheduler import ReminderScheduler


async def register_bot_commands(bot: Bot) -> None:
    """Реєструє меню команд у клієнті Telegram."""
    commands = [
        BotCommand(command="start", description="Запустити бота та відкрити меню"),
        BotCommand(command="help", description="Повний список команд та прикладів"),
        BotCommand(command="note", description="Додати нову нотатку"),
        BotCommand(command="notes", description="Переглянути збережені нотатки"),
        BotCommand(command="remind", description="Створити нагадування"),
        BotCommand(command="reminders", description="Активні нагадування"),
        BotCommand(command="rates", description="Курси валют НБУ"),
        BotCommand(command="convert", description="Конвертер валют"),
        BotCommand(command="weather", description="Поточна погода у місті"),
        BotCommand(command="password", description="Згенерувати надійний пароль"),
        BotCommand(command="calc", description="Безпечний калькулятор"),
        BotCommand(command="stats", description="Ваша статистика"),
    ]
    await bot.set_my_commands(commands)


async def run_bot() -> None:
    """Асинхронний запуск Telegram-бота з коректним завершенням роботи."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        stream=sys.stdout,
    )
    logger = logging.getLogger("smart_telegram_bot")

    config = load_config(require_token=True)
    db = Database(config.db_path)
    await db.init()
    logger.info("Базу даних SQLite ініціалізовано: %s", config.db_path)

    bot = Bot(
        token=config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()
    dp["db"] = db
    dp["config"] = config
    dp.include_router(setup_routers())

    scheduler = ReminderScheduler(bot=bot, db=db)

    async def on_startup() -> None:
        await register_bot_commands(bot)
        scheduler.start()
        me = await bot.get_me()
        logger.info("Smart Telegram Bot запущено як @%s (id=%s)", me.username, me.id)

    async def on_shutdown() -> None:
        logger.info("Завершення роботи бота...")
        await scheduler.stop()
        await db.close()
        logger.info("Ресурси звільнено коректно.")

    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await bot.session.close()


def main() -> None:
    try:
        asyncio.run(run_bot())
    except (KeyboardInterrupt, SystemExit):
        pass


if __name__ == "__main__":
    main()
