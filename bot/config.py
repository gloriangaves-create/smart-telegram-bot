"""Конфігурація застосунку з підтримкою змінних середовища та файлу .env."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True, slots=True)
class Config:
    """Контейнер параметрів налаштування бота."""

    bot_token: str
    db_path: str = "data/bot.db"
    default_city: str = "Київ"
    timezone_offset: float = 2.0

    @property
    def tzinfo(self) -> timezone:
        """Повертає об'єкт часового поясу користувача."""
        return timezone(timedelta(hours=self.timezone_offset))

    @property
    def tz_label(self) -> str:
        """Людиночитана мітка часового поясу, наприклад UTC+2 або UTC+2.5."""
        sign = "+" if self.timezone_offset >= 0 else ""
        if float(self.timezone_offset).is_integer():
            return f"UTC{sign}{int(self.timezone_offset)}"
        return f"UTC{sign}{self.timezone_offset:g}"


def load_config(env_file: str | Path | None = None, *, require_token: bool = True) -> Config:
    """Завантажує конфігурацію зі змінних середовища та .env файлу."""
    if env_file is not None:
        load_dotenv(dotenv_path=env_file)
    else:
        load_dotenv()

    bot_token = os.getenv("BOT_TOKEN", "").strip()
    if require_token and not bot_token:
        raise ValueError(
            "Змінна середовища BOT_TOKEN не задана. "
            "Створіть файл .env на основі .env.example та вкажіть токен від @BotFather."
        )

    db_path = os.getenv("DB_PATH", "data/bot.db").strip() or "data/bot.db"
    default_city = os.getenv("DEFAULT_CITY", "Київ").strip() or "Київ"

    raw_offset = os.getenv("TIMEZONE_OFFSET", "2").strip()
    try:
        tz_offset = float(raw_offset)
    except ValueError as exc:
        raise ValueError(
            f"Некоректне значення TIMEZONE_OFFSET={raw_offset!r}. Очікується число від -12 до +14."
        ) from exc

    if not -12.0 <= tz_offset <= 14.0:
        raise ValueError(
            f"TIMEZONE_OFFSET={tz_offset} виходить за допустимі межі [-12, +14]."
        )

    return Config(
        bot_token=bot_token,
        db_path=db_path,
        default_city=default_city,
        timezone_offset=tz_offset,
    )
