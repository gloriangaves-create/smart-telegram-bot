"""Фоновий планувальник доставки нагадувань з бази даних SQLite."""

from __future__ import annotations

import asyncio
import html
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter

from bot.db import Database, Reminder

logger = logging.getLogger(__name__)


class ReminderScheduler:
    """Асинхронний фоновий цикл перевірки та відправки запланованих нагадувань."""

    def __init__(
        self,
        bot: Bot,
        db: Database,
        *,
        poll_interval: float = 2.0,
    ) -> None:
        self.bot = bot
        self.db = db
        self.poll_interval = poll_interval
        self._task: asyncio.Task[None] | None = None
        self._stop_event = asyncio.Event()

    def start(self) -> None:
        """Запускає фонову задачу опитування бази даних."""
        if self._task is not None and not self._task.done():
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(self._run_loop(), name="reminder-scheduler")
        logger.info("Фоновий планувальник нагадувань запущено (інтервал %.1f с).", self.poll_interval)

    async def stop(self) -> None:
        """Зупиняє фонову задачу та очікує її завершення."""
        self._stop_event.set()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        logger.info("Фоновий планувальник нагадувань зупинено.")

    async def process_due_once(self) -> int:
        """Перевіряє та відправляє всі прострочені/актуальні нагадування за один прохід."""
        due_items = await self.db.get_due_reminders()
        delivered_count = 0
        for item in due_items:
            if await self._deliver_single(item):
                delivered_count += 1
        return delivered_count

    async def _deliver_single(self, reminder: Reminder) -> bool:
        safe_text = html.escape(reminder.text)
        message_html = (
            "⏰ <b>Нагадування!</b>\n\n"
            f"📌 {safe_text}"
        )
        try:
            await self.bot.send_message(chat_id=reminder.chat_id, text=message_html)
            await self.db.mark_reminder_delivered(reminder.id)
            logger.info("Доставлено нагадування #%s для chat_id=%s", reminder.id, reminder.chat_id)
            return True
        except TelegramRetryAfter as exc:
            logger.warning(
                "Перевищено ліміт запитів Telegram при доставці #%s, пауза %s с.",
                reminder.id,
                exc.retry_after,
            )
            await asyncio.sleep(float(exc.retry_after))
            return False
        except (TelegramForbiddenError, TelegramBadRequest) as exc:
            # Якщо користувач заблокував бота або чат більше не існує — позначаємо як оброблене
            logger.warning(
                "Неможливо доставити нагадування #%s у chat_id=%s (%s). Позначаємо як завершене.",
                reminder.id,
                reminder.chat_id,
                exc,
            )
            await self.db.mark_reminder_delivered(reminder.id)
            return False
        except Exception:
            logger.exception("Тимчасова помилка під час доставки нагадування #%s", reminder.id)
            return False

    async def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                await self.process_due_once()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Неочікувана помилка у циклі планувальника нагадувань")

            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=self.poll_interval)
            except asyncio.TimeoutError:
                continue
