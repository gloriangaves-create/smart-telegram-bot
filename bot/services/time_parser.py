"""Парсер тривалості та часу для нагадувань (латиниця + українські скорочення)."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone


class TimeParseError(ValueError):
    """Помилка розбору часового виразу нагадування."""


_UNIT_SECONDS: dict[str, int] = {
    # Секунди
    "s": 1,
    "sec": 1,
    "secs": 1,
    "с": 1,
    "сек": 1,
    # Хвилини
    "m": 60,
    "min": 60,
    "mins": 60,
    "х": 60,
    "хв": 60,
    # Години
    "h": 3600,
    "hr": 3600,
    "hrs": 3600,
    "г": 3600,
    "год": 3600,
    # Дні
    "d": 86400,
    "day": 86400,
    "days": 86400,
    "д": 86400,
    "дн": 86400,
}

_MAX_DURATION_SECONDS = 365 * 86400  # максимум 365 днів

_DURATION_PART_RE = re.compile(
    r"(\d+)\s*(secs?|mins?|hrs?|days?|сек|год|хв|дн|[smhdсхгд])",
    re.IGNORECASE,
)
_FULL_DURATION_RE = re.compile(
    r"^\s*(?:(\d+)\s*(secs?|mins?|hrs?|days?|сек|год|хв|дн|[smhdсхгд])\s*)+\s*$",
    re.IGNORECASE,
)
_CLOCK_TIME_RE = re.compile(r"^\s*(\d{1,2}):(\d{2})\s*$")


def parse_duration(spec: str) -> timedelta:
    """Парсить відносну тривалість (`10s`, `15m`, `2h`, `1d`, `1h30m`, `1год 30хв`) у timedelta."""
    cleaned = spec.strip().lower()
    if not cleaned or not _FULL_DURATION_RE.match(cleaned):
        raise TimeParseError(
            f"Не вдалося розпізнати тривалість: {spec!r}. "
            "Приклади: 10s, 15m, 2h, 1d, 1h30m, 15хв, 2год."
        )

    total_seconds = 0
    for match in _DURATION_PART_RE.finditer(cleaned):
        amount = int(match.group(1))
        unit = match.group(2).lower()
        multiplier = _UNIT_SECONDS.get(unit)
        if multiplier is None:
            raise TimeParseError(f"Невідома одиниця часу: {unit!r}.")
        total_seconds += amount * multiplier

    if total_seconds <= 0:
        raise TimeParseError("Тривалість нагадування має бути більшою за 0 секунд.")

    if total_seconds > _MAX_DURATION_SECONDS:
        raise TimeParseError("Максимальна тривалість нагадування — 365 днів.")

    return timedelta(seconds=total_seconds)


def parse_reminder_time(
    spec: str,
    *,
    now_utc: datetime | None = None,
    tz_offset_hours: float = 2.0,
) -> datetime:
    """Перетворює рядок тривалості (`15m`, `1год30хв`) або часу (`HH:MM`) у UTC datetime."""
    if now_utc is None:
        base_utc = datetime.now(timezone.utc)
    elif now_utc.tzinfo is None:
        base_utc = now_utc.replace(tzinfo=timezone.utc)
    else:
        base_utc = now_utc.astimezone(timezone.utc)

    cleaned = spec.strip()
    if not cleaned:
        raise TimeParseError("Не вказано час нагадування.")

    clock_match = _CLOCK_TIME_RE.match(cleaned)
    if clock_match:
        hour = int(clock_match.group(1))
        minute = int(clock_match.group(2))
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise TimeParseError(
                f"Некоректний час {cleaned!r}. Години мають бути 00..23, хвилини 00..59."
            )

        user_tz = timezone(timedelta(hours=tz_offset_hours))
        local_now = base_utc.astimezone(user_tz)
        candidate_local = local_now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if candidate_local <= local_now:
            candidate_local += timedelta(days=1)
        return candidate_local.astimezone(timezone.utc)

    delta = parse_duration(cleaned)
    return base_utc + delta


def split_reminder_command(
    raw_args: str,
    *,
    now_utc: datetime | None = None,
    tz_offset_hours: float = 2.0,
) -> tuple[datetime, str]:
    """Розділяє аргументи `/remind <час> <текст>` на UTC-час та текст повідомлення.

    Підтримує як однослівний час (`15m Полити квіти`, `18:30 Дзвінок`),
    так і складену тривалість через пробіл (`1год 30хв Перерва`, `1h 15m Standup`).
    """
    stripped = raw_args.strip()
    if not stripped:
        raise TimeParseError(
            "Вкажіть час і текст нагадування, наприклад: /remind 15m Випити води"
        )

    tokens = stripped.split()
    if len(tokens) < 2:
        raise TimeParseError(
            "Після часу обов'язково вкажіть текст нагадування, наприклад: /remind 15m Випити води"
        )

    # Спочатку пробуємо поєднати кілька початкових токенів, якщо вони всі є частинами тривалості
    consumed = 0
    duration_tokens: list[str] = []
    for token in tokens[:-1]:
        if _FULL_DURATION_RE.match(token):
            duration_tokens.append(token)
            consumed += 1
        else:
            break

    if duration_tokens:
        time_spec = " ".join(duration_tokens)
        reminder_text = " ".join(tokens[consumed:]).strip()
    else:
        time_spec = tokens[0]
        reminder_text = " ".join(tokens[1:]).strip()

    if not reminder_text:
        raise TimeParseError("Текст нагадування не може бути порожнім.")

    remind_at_utc = parse_reminder_time(
        time_spec,
        now_utc=now_utc,
        tz_offset_hours=tz_offset_hours,
    )
    return remind_at_utc, reminder_text
