"""Клавіатури Telegram-бота: головне Reply-меню та інтерактивні Inline-кнопки."""

from __future__ import annotations

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from bot.db import Note, Reminder

BTN_NOTES = "📝 Нотатки"
BTN_REMINDERS = "⏰ Нагадування"
BTN_RATES = "💱 Курси валют"
BTN_WEATHER = "🌤 Погода"
BTN_PASSWORD = "🔐 Пароль"
BTN_CALC = "🧮 Калькулятор"
BTN_STATS = "📊 Статистика"
BTN_HELP = "ℹ️ Допомога"


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    """Створює постійне українське головне меню швидкого доступу."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_NOTES), KeyboardButton(text=BTN_REMINDERS)],
            [KeyboardButton(text=BTN_RATES), KeyboardButton(text=BTN_WEATHER)],
            [KeyboardButton(text=BTN_PASSWORD), KeyboardButton(text=BTN_CALC)],
            [KeyboardButton(text=BTN_STATS), KeyboardButton(text=BTN_HELP)],
        ],
        resize_keyboard=True,
        input_field_placeholder="Оберіть розділ або введіть команду…",
    )


def notes_inline_keyboard(notes: list[Note]) -> InlineKeyboardMarkup | None:
    """Створює Inline-кнопки для швидкого видалення нотаток."""
    if not notes:
        return None

    rows: list[list[InlineKeyboardButton]] = []
    current_row: list[InlineKeyboardButton] = []
    for idx, note in enumerate(notes, start=1):
        current_row.append(
            InlineKeyboardButton(
                text=f"🗑 #{idx}",
                callback_data=f"note_del:{note.id}",
            )
        )
        if len(current_row) == 4:
            rows.append(current_row)
            current_row = []
    if current_row:
        rows.append(current_row)

    if len(notes) > 1:
        rows.append(
            [
                InlineKeyboardButton(
                    text="🧹 Очистити всі нотатки",
                    callback_data="notes_clear_all",
                )
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def reminders_inline_keyboard(reminders: list[Reminder]) -> InlineKeyboardMarkup | None:
    """Створює Inline-кнопки для скасування запланованих нагадувань."""
    if not reminders:
        return None

    rows: list[list[InlineKeyboardButton]] = []
    current_row: list[InlineKeyboardButton] = []
    for idx, rem in enumerate(reminders, start=1):
        current_row.append(
            InlineKeyboardButton(
                text=f"❌ #{idx}",
                callback_data=f"rem_cancel:{rem.id}",
            )
        )
        if len(current_row) == 4:
            rows.append(current_row)
            current_row = []
    if current_row:
        rows.append(current_row)

    return InlineKeyboardMarkup(inline_keyboard=rows)


def rates_inline_keyboard() -> InlineKeyboardMarkup:
    """Інтерактивна кнопка примусового оновлення курсів валют НБУ."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔄 Оновити курси",
                    callback_data="rates_refresh",
                )
            ]
        ]
    )


def password_inline_keyboard() -> InlineKeyboardMarkup:
    """Інтерактивні кнопки генерації нового пароля різної довжини або UUID."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🔐 12 симв.", callback_data="pwd_gen:12"),
                InlineKeyboardButton(text="🔐 16 симв.", callback_data="pwd_gen:16"),
                InlineKeyboardButton(text="🔐 24 симв.", callback_data="pwd_gen:24"),
            ],
            [
                InlineKeyboardButton(text="🆔 Згенерувати UUID v4", callback_data="pwd_uuid"),
            ],
        ]
    )
