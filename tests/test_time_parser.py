"""Тести парсера тривалості та часу нагадувань (латиниця + українська мова)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from bot.services.time_parser import (
    TimeParseError,
    parse_duration,
    parse_reminder_time,
    split_reminder_command,
)


@pytest.mark.parametrize(
    ("raw", "expected_seconds"),
    [
        ("10s", 10),
        ("15m", 15 * 60),
        ("2h", 2 * 3600),
        ("1d", 86400),
        ("1h30m", 5400),
        ("1h 30m 15s", 5415),
        ("10с", 10),
        ("25хв", 25 * 60),
        ("2год", 2 * 3600),
        ("1д", 86400),
        ("1год 30хв", 5400),
        ("2дн 4год", 2 * 86400 + 4 * 3600),
    ],
)
def test_parse_duration_latin_and_ukrainian(raw: str, expected_seconds: int) -> None:
    assert parse_duration(raw) == timedelta(seconds=expected_seconds)


@pytest.mark.parametrize(
    "invalid",
    [
        "",
        "   ",
        "0s",
        "0хв",
        "-5m",
        "400d",
        "abc",
        "15 lightyears",
    ],
)
def test_parse_duration_rejects_invalid_inputs(invalid: str) -> None:
    with pytest.raises(TimeParseError):
        parse_duration(invalid)


def test_parse_clock_time_today_and_tomorrow() -> None:
    # 10:00 UTC == 12:00 за Києвом (UTC+2)
    base_utc = datetime(2026, 5, 10, 10, 0, 0, tzinfo=timezone.utc)

    # 14:30 за Києвом ще попереду сьогодні -> 12:30 UTC того ж дня
    same_day = parse_reminder_time("14:30", now_utc=base_utc, tz_offset_hours=2.0)
    assert same_day == datetime(2026, 5, 10, 12, 30, 0, tzinfo=timezone.utc)

    # 09:15 за Києвом вже минуло сьогодні -> переноситься на завтра (07:15 UTC 11 травня)
    next_day = parse_reminder_time("09:15", now_utc=base_utc, tz_offset_hours=2.0)
    assert next_day == datetime(2026, 5, 11, 7, 15, 0, tzinfo=timezone.utc)


def test_parse_clock_time_rejects_out_of_range() -> None:
    with pytest.raises(TimeParseError):
        parse_reminder_time("25:00")
    with pytest.raises(TimeParseError):
        parse_reminder_time("12:60")


def test_split_reminder_command_compound_and_clock() -> None:
    base_utc = datetime(2026, 5, 10, 10, 0, 0, tzinfo=timezone.utc)

    dt1, text1 = split_reminder_command(
        "1год 30хв Зробити перерву на чай",
        now_utc=base_utc,
        tz_offset_hours=2.0,
    )
    assert dt1 == base_utc + timedelta(hours=1, minutes=30)
    assert text1 == "Зробити перерву на чай"

    dt2, text2 = split_reminder_command(
        "18:45 Подзвонити кур'єру",
        now_utc=base_utc,
        tz_offset_hours=2.0,
    )
    assert dt2 == datetime(2026, 5, 10, 16, 45, 0, tzinfo=timezone.utc)
    assert text2 == "Подзвонити кур'єру"

    with pytest.raises(TimeParseError):
        split_reminder_command("15m")
