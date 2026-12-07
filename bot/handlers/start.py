"""Обробники команд /start, /help, /stats та відповідних кнопок головного меню."""

from __future__ import annotations

import html

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from bot.config import Config
from bot.db import Database
from bot.keyboards import BTN_HELP, BTN_STATS, main_menu_keyboard

router = Router(name="start")

HELP_TEXT = (
    "📖 <b>Довідник команд Smart Telegram Bot</b>\n\n"
    "<b>📝 Нотатки:</b>\n"
    "• <code>/note Купити каву</code> — зберегти нову нотатку\n"
    "• <code>/notes</code> — переглянути та видалити нотатки\n\n"
    "<b>⏰ Нагадування:</b>\n"
    "• <code>/remind 15m Випити води</code> — нагадати через 15 хвилин\n"
    "• <code>/remind 1год 30хв Перерва</code> — підтримуються укр. та лат. одиниці "
    "(<code>s/m/h/d</code>, <code>с/хв/год/д</code>)\n"
    "• <code>/remind 18:30 Зателефонувати</code> — нагадати о вказаній годині\n"
    "• <code>/reminders</code> — список активних нагадувань\n\n"
    "<b>💱 Валюти (НБУ):</b>\n"
    "• <code>/rates</code> — актуальний курс USD, EUR, PLN, GBP, CHF\n"
    "• <code>/convert 100 USD UAH</code> — конвертер валют\n\n"
    "<b>🌤 Погода (Open-Meteo):</b>\n"
    "• <code>/weather</code> — погода у місті за замовчуванням\n"
    "• <code>/weather Львів</code> — погода у будь-якому місті світу\n\n"
    "<b>🛠 Інструменти:</b>\n"
    "• <code>/password</code> або <code>/password 24</code> — надійний пароль\n"
    "• <code>/uuid</code> — згенерувати UUID v4\n"
    "• <code>/calc (250 * 4) / 8 + 2**5</code> — безпечний калькулятор\n"
    "• <code>/stats</code> — ваша особиста статистика"
)


@router.message(CommandStart())
async def cmd_start(message: Message, config: Config) -> None:
    """Вітальне повідомлення та відображення головного меню."""
    user_name = html.escape(message.from_user.first_name if message.from_user else "друже")
    welcome = (
        f"👋 Привіт, <b>{user_name}</b>!\n\n"
        "Я — <b>Smart Telegram Bot</b>, твій універсальний асинхронний помічник для щоденних задач:\n"
        "• 📝 Швидкі нотатки у локальній базі SQLite\n"
        "• ⏰ Надійні нагадування з гнучким часом\n"
        "• 💱 Офіційні курси валют НБУ та конвертер\n"
        f"• 🌤 Погода у будь-якому місті <i>(за замовчуванням: {html.escape(config.default_city)})</i>\n"
        "• 🔐 Генератор криптостійких паролів та безпечний калькулятор\n\n"
        "Скористайся кнопками меню нижче або натисни /help для перегляду всіх команд."
    )
    await message.answer(welcome, reply_markup=main_menu_keyboard())


@router.message(Command("help"))
@router.message(F.text == BTN_HELP)
async def cmd_help(message: Message) -> None:
    """Виводить детальну довідку по всіх можливостях бота."""
    await message.answer(HELP_TEXT, reply_markup=main_menu_keyboard())


@router.message(Command("stats"))
@router.message(F.text == BTN_STATS)
async def cmd_stats(message: Message, db: Database, config: Config) -> None:
    """Показує персональну статистику користувача."""
    if message.from_user is None:
        return

    stats = await db.get_user_stats(message.from_user.id)
    text = (
        "📊 <b>Ваша статистика</b>\n\n"
        f"📝 Збережених нотаток: <b>{stats.notes_count}</b>\n"
        f"⏳ Активних нагадувань: <b>{stats.pending_reminders_count}</b>\n"
        f"✅ Виконаних нагадувань: <b>{stats.delivered_reminders_count}</b>\n"
        f"🕒 Часовий пояс: <code>{config.tz_label}</code>"
    )
    await message.answer(text)
