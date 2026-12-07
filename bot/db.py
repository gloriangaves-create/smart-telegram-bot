"""Асинхронний шар збереження даних на базі SQLite (aiosqlite)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import aiosqlite


@dataclass(frozen=True, slots=True)
class Note:
    """Модель особистої нотатки користувача."""

    id: int
    user_id: int
    text: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class Reminder:
    """Модель запланованого нагадування."""

    id: int
    user_id: int
    chat_id: int
    text: str
    remind_at_utc: datetime
    delivered: bool
    created_at: datetime


@dataclass(frozen=True, slots=True)
class UserStats:
    """Агрегована статистика активності користувача."""

    notes_count: int
    pending_reminders_count: int
    delivered_reminders_count: int


def _to_utc_iso(dt: datetime) -> str:
    """Нормалізує datetime у UTC ISO-8601 рядок для збереження та сортування в SQLite."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _from_utc_iso(raw: str) -> datetime:
    """Парсить UTC ISO-8601 рядок із SQLite у timezone-aware datetime."""
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    parsed = datetime.fromisoformat(raw)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


class Database:
    """Асинхронний менеджер бази даних SQLite для нотаток, нагадувань та статистики."""

    def __init__(self, db_path: str | Path = "data/bot.db") -> None:
        self.db_path = str(db_path)
        self._conn: aiosqlite.Connection | None = None

    async def init(self) -> None:
        """Відкриває з'єднання та створює необхідні таблиці й індекси."""
        if self.db_path != ":memory:":
            Path(self.db_path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)

        self._conn = await aiosqlite.connect(self.db_path)
        self._conn.row_factory = aiosqlite.Row

        await self._conn.execute("PRAGMA journal_mode=WAL;")
        await self._conn.execute("PRAGMA foreign_keys=ON;")

        await self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_notes_user_id
                ON notes(user_id, id DESC);

            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                chat_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                remind_at_utc TEXT NOT NULL,
                delivered INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_reminders_due
                ON reminders(delivered, remind_at_utc);

            CREATE INDEX IF NOT EXISTS idx_reminders_user
                ON reminders(user_id, delivered, remind_at_utc);
            """
        )
        await self._conn.commit()

    async def close(self) -> None:
        """Коректно закриває підключення до бази даних."""
        if self._conn is not None:
            await self._conn.close()
            self._conn = None

    @property
    def conn(self) -> aiosqlite.Connection:
        if self._conn is None:
            raise RuntimeError("Database is not initialized. Call `await db.init()` first.")
        return self._conn

    # -------------------------
    # Нотатки (Notes)
    # -------------------------
    async def add_note(self, user_id: int, text: str) -> Note:
        """Додає нову нотатку користувача та повертає створений запис."""
        cleaned = text.strip()
        if not cleaned:
            raise ValueError("Текст нотатки не може бути порожнім.")

        now = datetime.now(timezone.utc)
        created_iso = _to_utc_iso(now)
        cursor = await self.conn.execute(
            "INSERT INTO notes (user_id, text, created_at) VALUES (?, ?, ?)",
            (user_id, cleaned, created_iso),
        )
        await self.conn.commit()
        note_id = int(cursor.lastrowid)
        return Note(
            id=note_id,
            user_id=user_id,
            text=cleaned,
            created_at=_from_utc_iso(created_iso),
        )

    async def list_notes(self, user_id: int, limit: int = 20) -> list[Note]:
        """Повертає останні нотатки користувача (від найновіших до старіших)."""
        cursor = await self.conn.execute(
            """
            SELECT id, user_id, text, created_at
            FROM notes
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (user_id, limit),
        )
        rows = await cursor.fetchall()
        return [
            Note(
                id=int(row["id"]),
                user_id=int(row["user_id"]),
                text=str(row["text"]),
                created_at=_from_utc_iso(str(row["created_at"])),
            )
            for row in rows
        ]

    async def delete_note(self, user_id: int, note_id: int) -> bool:
        """Видаляє нотатку користувача за ID. Повертає True, якщо нотатку знайдено і видалено."""
        cursor = await self.conn.execute(
            "DELETE FROM notes WHERE id = ? AND user_id = ?",
            (note_id, user_id),
        )
        await self.conn.commit()
        return (cursor.rowcount or 0) > 0

    async def clear_notes(self, user_id: int) -> int:
        """Видаляє всі нотатки користувача та повертає кількість видалених записів."""
        cursor = await self.conn.execute(
            "DELETE FROM notes WHERE user_id = ?",
            (user_id,),
        )
        await self.conn.commit()
        return int(cursor.rowcount or 0)

    # -------------------------
    # Нагадування (Reminders)
    # -------------------------
    async def add_reminder(
        self,
        user_id: int,
        chat_id: int,
        text: str,
        remind_at_utc: datetime,
    ) -> Reminder:
        """Створює нове нагадування та повертає збережений об'єкт."""
        cleaned = text.strip()
        if not cleaned:
            raise ValueError("Текст нагадування не може бути порожнім.")

        now = datetime.now(timezone.utc)
        remind_iso = _to_utc_iso(remind_at_utc)
        created_iso = _to_utc_iso(now)

        cursor = await self.conn.execute(
            """
            INSERT INTO reminders (user_id, chat_id, text, remind_at_utc, delivered, created_at)
            VALUES (?, ?, ?, ?, 0, ?)
            """,
            (user_id, chat_id, cleaned, remind_iso, created_iso),
        )
        await self.conn.commit()
        reminder_id = int(cursor.lastrowid)
        return Reminder(
            id=reminder_id,
            user_id=user_id,
            chat_id=chat_id,
            text=cleaned,
            remind_at_utc=_from_utc_iso(remind_iso),
            delivered=False,
            created_at=_from_utc_iso(created_iso),
        )

    async def list_pending_reminders(self, user_id: int, limit: int = 20) -> list[Reminder]:
        """Повертає активні (ще не доставлені) нагадування користувача у хронологічному порядку."""
        cursor = await self.conn.execute(
            """
            SELECT id, user_id, chat_id, text, remind_at_utc, delivered, created_at
            FROM reminders
            WHERE user_id = ? AND delivered = 0
            ORDER BY remind_at_utc ASC, id ASC
            LIMIT ?
            """,
            (user_id, limit),
        )
        rows = await cursor.fetchall()
        return [self._row_to_reminder(row) for row in rows]

    async def cancel_reminder(self, user_id: int, reminder_id: int) -> bool:
        """Скасовує (видаляє) активне нагадування користувача."""
        cursor = await self.conn.execute(
            "DELETE FROM reminders WHERE id = ? AND user_id = ? AND delivered = 0",
            (reminder_id, user_id),
        )
        await self.conn.commit()
        return (cursor.rowcount or 0) > 0

    async def get_due_reminders(
        self,
        now_utc: datetime | None = None,
        limit: int = 50,
    ) -> list[Reminder]:
        """Повертає всі недоставлені нагадування, час яких уже настав."""
        reference = now_utc if now_utc is not None else datetime.now(timezone.utc)
        now_iso = _to_utc_iso(reference)
        cursor = await self.conn.execute(
            """
            SELECT id, user_id, chat_id, text, remind_at_utc, delivered, created_at
            FROM reminders
            WHERE delivered = 0 AND remind_at_utc <= ?
            ORDER BY remind_at_utc ASC, id ASC
            LIMIT ?
            """,
            (now_iso, limit),
        )
        rows = await cursor.fetchall()
        return [self._row_to_reminder(row) for row in rows]

    async def mark_reminder_delivered(self, reminder_id: int) -> bool:
        """Позначає нагадування як успішно доставлене."""
        cursor = await self.conn.execute(
            "UPDATE reminders SET delivered = 1 WHERE id = ? AND delivered = 0",
            (reminder_id,),
        )
        await self.conn.commit()
        return (cursor.rowcount or 0) > 0

    # -------------------------
    # Статистика (User Stats)
    # -------------------------
    async def get_user_stats(self, user_id: int) -> UserStats:
        """Повертає кількість нотаток, активних і виконаних нагадувань користувача."""
        notes_cur = await self.conn.execute(
            "SELECT COUNT(*) AS cnt FROM notes WHERE user_id = ?",
            (user_id,),
        )
        notes_row = await notes_cur.fetchone()
        notes_count = int(notes_row["cnt"]) if notes_row else 0

        rem_cur = await self.conn.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN delivered = 0 THEN 1 ELSE 0 END), 0) AS pending_cnt,
                COALESCE(SUM(CASE WHEN delivered = 1 THEN 1 ELSE 0 END), 0) AS delivered_cnt
            FROM reminders
            WHERE user_id = ?
            """,
            (user_id,),
        )
        rem_row = await rem_cur.fetchone()
        pending_cnt = int(rem_row["pending_cnt"]) if rem_row else 0
        delivered_cnt = int(rem_row["delivered_cnt"]) if rem_row else 0

        return UserStats(
            notes_count=notes_count,
            pending_reminders_count=pending_cnt,
            delivered_reminders_count=delivered_cnt,
        )

    @staticmethod
    def _row_to_reminder(row: aiosqlite.Row) -> Reminder:
        return Reminder(
            id=int(row["id"]),
            user_id=int(row["user_id"]),
            chat_id=int(row["chat_id"]),
            text=str(row["text"]),
            remind_at_utc=_from_utc_iso(str(row["remind_at_utc"])),
            delivered=bool(row["delivered"]),
            created_at=_from_utc_iso(str(row["created_at"])),
        )
