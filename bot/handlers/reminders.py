"""Обробники команд та кнопок для керування запланованими нагадуваннями."""

from __future__ import annotations

import html

from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import CallbackQuery, Message

from bot.config import Config
from bot.db import Database, Reminder
from bot.keyboards import BTN_REMINDERS, reminders_inline_keyboard
from bot.services.time_parser import TimeParseError, split_reminder_command

router = Router(name="reminders")


def _render_reminders_list(reminders: list[Reminder], config: Config) -> str:
    if not reminders:
        return (
            "⏰ <b>Активних нагадувань немає.</b>\n\n"
            "Створіть нове нагадування командою:\n"
            "• <code>/remind 15m Випити води</code>\n"
            "• <code>/remind 1год 30хв Зробити розминку</code>\n"
            "• <code>/remind 18:30 Зателефонувати батькам</code>"
        )

    lines = [f"⏰ <b>Активні нагадування ({config.tz_label}):</b>\n"]
    for idx, item in enumerate(reminders, start=1):
        local_dt = item.remind_at_utc.astimezone(config.tzinfo).strftime("%d.%m.%Y %H:%M:%S")
        safe_text = html.escape(item.text)
        lines.append(f"<b>#{idx}</b> 🕒 <code>{local_dt}</code> — {safe_text}")

    lines.append("\n<i>Натисніть кнопку нижче, щоб скасувати нагадування:</i>")
    return "\n".join(lines)


@router.message(Command("remind"))
async def cmd_add_reminder(
    message: Message,
    command: CommandObject,
    db: Database,
    config: Config,
) -> None:
    """Створює нове нагадування через заданий інтервал або о конкретній годині."""
    if message.from_user is None:
        return

    raw_args = (command.args or "").strip()
    if not raw_args:
        await message.answer(
            "⏰ <b>Як створити нагадування:</b>\n\n"
            "• <code>/remind 10s Перевірка бота</code>\n"
            "• <code>/remind 20m Перевірити духовку</code>\n"
            "• <code>/remind 1год 30хв Зробити перерву</code>\n"
            "• <code>/remind 09:00 Ранковий стендап</code>\n\n"
            "<i>Підтримуються одиниці:</i> <code>s, m, h, d</code> та <code>с, хв, год, д</code>."
        )
        return

    try:
        remind_at_utc, reminder_text = split_reminder_command(
            raw_args,
            tz_offset_hours=config.timezone_offset,
        )
    except TimeParseError as exc:
        await message.answer(f"⚠️ <b>Помилка формату часу:</b> {html.escape(str(exc))}")
        return

    reminder = await db.add_reminder(
        user_id=message.from_user.id,
        chat_id=message.chat.id,
        text=reminder_text,
        remind_at_utc=remind_at_utc,
    )

    local_str = reminder.remind_at_utc.astimezone(config.tzinfo).strftime("%d.%m.%Y о %H:%M:%S")
    await message.answer(
        "✅ <b>Нагадування заплановано!</b>\n\n"
        f"📌 {html.escape(reminder.text)}\n"
        f"🕒 Час: <code>{local_str}</code> ({config.tz_label})\n\n"
        "Переглянути активні нагадування: /reminders"
    )


@router.message(Command("reminders"))
@router.message(F.text == BTN_REMINDERS)
async def cmd_list_reminders(message: Message, db: Database, config: Config) -> None:
    """Виводить список запланованих нагадувань користувача."""
    if message.from_user is None:
        return

    reminders = await db.list_pending_reminders(message.from_user.id)
    await message.answer(
        _render_reminders_list(reminders, config),
        reply_markup=reminders_inline_keyboard(reminders),
    )


@router.callback_query(F.data.startswith("rem_cancel:"))
async def cb_cancel_reminder(callback: CallbackQuery, db: Database, config: Config) -> None:
    """Скасовує заплановане нагадування за натисканням Inline-кнопки."""
    if callback.data is None:
        return

    try:
        reminder_id = int(callback.data.split(":", 1)[1])
    except (IndexError, ValueError):
        await callback.answer("Некоректний ідентифікатор нагадування.", show_alert=True)
        return

    canceled = await db.cancel_reminder(callback.from_user.id, reminder_id)
    reminders = await db.list_pending_reminders(callback.from_user.id)

    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            _render_reminders_list(reminders, config),
            reply_markup=reminders_inline_keyboard(reminders),
        )

    await callback.answer(
        "❌ Нагадування скасовано!" if canceled else "Нагадування вже виконано або скасовано."
    )
