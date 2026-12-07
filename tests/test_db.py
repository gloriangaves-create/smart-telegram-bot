"""Тести асинхронного SQLite-сховища (нотатки, нагадування, статистика та планувальник)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from bot.db import Database
from bot.scheduler import ReminderScheduler


@pytest.fixture
async def db(tmp_path: Path) -> Database:
    database = Database(tmp_path / "test_bot.db")
    await database.init()
    yield database
    await database.close()


async def test_notes_crud_and_user_isolation(db: Database) -> None:
    note1 = await db.add_note(user_id=101, text="  Купити каву  ")
    note2 = await db.add_note(user_id=101, text="Прочитати документацію aiogram")
    await db.add_note(user_id=202, text="Нотатка іншого користувача")

    assert note1.text == "Купити каву"
    user_notes = await db.list_notes(user_id=101)
    assert [n.id for n in user_notes] == [note2.id, note1.id]

    # Користувач 202 не може видалити нотатку користувача 101
    assert await db.delete_note(user_id=202, note_id=note1.id) is False
    assert await db.delete_note(user_id=101, note_id=note1.id) is True

    remaining = await db.list_notes(user_id=101)
    assert len(remaining) == 1
    assert remaining[0].id == note2.id

    cleared = await db.clear_notes(user_id=101)
    assert cleared == 1
    assert await db.list_notes(user_id=101) == []


async def test_empty_note_rejected(db: Database) -> None:
    with pytest.raises(ValueError):
        await db.add_note(user_id=101, text="   ")


async def test_reminders_lifecycle_and_stats(db: Database) -> None:
    now = datetime(2026, 5, 10, 12, 0, 0, tzinfo=timezone.utc)
    past_due = now - timedelta(minutes=1)
    future_due = now + timedelta(hours=2)

    rem_due = await db.add_reminder(
        user_id=555,
        chat_id=555,
        text="Випити води",
        remind_at_utc=past_due,
    )
    rem_future = await db.add_reminder(
        user_id=555,
        chat_id=555,
        text="Вечірнє тренування",
        remind_at_utc=future_due,
    )
    await db.add_note(user_id=555, text="Тестова нотатка")

    pending = await db.list_pending_reminders(user_id=555)
    assert [r.id for r in pending] == [rem_due.id, rem_future.id]

    due_now = await db.get_due_reminders(now_utc=now)
    assert [r.id for r in due_now] == [rem_due.id]

    assert await db.mark_reminder_delivered(rem_due.id) is True
    assert await db.get_due_reminders(now_utc=now) == []

    stats = await db.get_user_stats(user_id=555)
    assert stats.notes_count == 1
    assert stats.pending_reminders_count == 1
    assert stats.delivered_reminders_count == 1

    # Скасування майбутнього нагадування
    assert await db.cancel_reminder(user_id=555, reminder_id=rem_future.id) is True
    assert await db.list_pending_reminders(user_id=555) == []


async def test_scheduler_delivers_due_reminders(db: Database) -> None:
    past = datetime.now(timezone.utc) - timedelta(seconds=5)
    rem = await db.add_reminder(
        user_id=777,
        chat_id=999111,
        text="Перевірити пошту <urgent>",
        remind_at_utc=past,
    )

    fake_bot = AsyncMock()
    scheduler = ReminderScheduler(bot=fake_bot, db=db)

    delivered = await scheduler.process_due_once()
    assert delivered == 1
    fake_bot.send_message.assert_awaited_once()
    call_kwargs = fake_bot.send_message.await_args.kwargs
    assert call_kwargs["chat_id"] == 999111
    assert "&lt;urgent&gt;" in call_kwargs["text"]

    # Повторний запуск не відправляє вже доставлене нагадування
    assert await scheduler.process_due_once() == 0
    stats = await db.get_user_stats(user_id=777)
    assert stats.delivered_reminders_count == 1
    assert rem.id > 0
