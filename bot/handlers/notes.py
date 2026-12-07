"""Обробники команд та інтерактивних кнопок для особистих нотаток користувача."""

from __future__ import annotations

import html

from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import CallbackQuery, Message

from bot.config import Config
from bot.db import Database, Note
from bot.keyboards import BTN_NOTES, notes_inline_keyboard

router = Router(name="notes")


def _render_notes_list(notes: list[Note], config: Config) -> str:
    if not notes:
        return (
            "📝 <b>У вас поки немає збережених нотаток.</b>\n\n"
            "Додайте першу нотатку командою:\n"
            "<code>/note Купити молоко та каву</code>"
        )

    lines = ["📝 <b>Ваші нотатки:</b>\n"]
    for idx, item in enumerate(notes, start=1):
        local_dt = item.created_at.astimezone(config.tzinfo).strftime("%d.%m %H:%M")
        safe_text = html.escape(item.text)
        lines.append(f"<b>#{idx}</b> <i>({local_dt})</i> — {safe_text}")

    lines.append("\n<i>Натисніть кнопку нижче, щоб видалити відповідну нотатку:</i>")
    return "\n".join(lines)


@router.message(Command("note"))
async def cmd_add_note(message: Message, command: CommandObject, db: Database) -> None:
    """Додає нову нотатку користувача."""
    if message.from_user is None:
        return

    raw_text = (command.args or "").strip()
    if not raw_text:
        await message.answer(
            "📝 <b>Як додати нотатку:</b>\n"
            "Введіть текст після команди <code>/note</code>, наприклад:\n"
            "<code>/note Підготувати звіт до п'ятниці</code>"
        )
        return

    note = await db.add_note(message.from_user.id, raw_text)
    await message.answer(
        f"✅ <b>Нотатку збережено!</b>\n"
        f"📌 {html.escape(note.text)}\n\n"
        f"Переглянути всі нотатки: /notes"
    )


@router.message(Command("notes"))
@router.message(F.text == BTN_NOTES)
async def cmd_list_notes(message: Message, db: Database, config: Config) -> None:
    """Показує список останніх нотаток користувача з кнопками видалення."""
    if message.from_user is None:
        return

    notes = await db.list_notes(message.from_user.id)
    await message.answer(
        _render_notes_list(notes, config),
        reply_markup=notes_inline_keyboard(notes),
    )


@router.callback_query(F.data.startswith("note_del:"))
async def cb_delete_note(callback: CallbackQuery, db: Database, config: Config) -> None:
    """Видаляє обрану нотатку за її ідентифікатором."""
    if callback.data is None:
        return

    try:
        note_id = int(callback.data.split(":", 1)[1])
    except (IndexError, ValueError):
        await callback.answer("Некоректний ідентифікатор нотатки.", show_alert=True)
        return

    deleted = await db.delete_note(callback.from_user.id, note_id)
    notes = await db.list_notes(callback.from_user.id)

    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            _render_notes_list(notes, config),
            reply_markup=notes_inline_keyboard(notes),
        )

    await callback.answer("🗑 Нотатку видалено!" if deleted else "Нотатку вже було видалено.")


@router.callback_query(F.data == "notes_clear_all")
async def cb_clear_notes(callback: CallbackQuery, db: Database, config: Config) -> None:
    """Очищує всі нотатки користувача."""
    removed_count = await db.clear_notes(callback.from_user.id)
    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            _render_notes_list([], config),
            reply_markup=None,
        )
    await callback.answer(f"🧹 Видалено нотаток: {removed_count}")
