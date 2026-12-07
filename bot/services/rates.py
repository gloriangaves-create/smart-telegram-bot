"""Отримання, кешування та конвертація офіційних курсів валют НБУ."""

from __future__ import annotations

import time
from dataclasses import dataclass

import aiohttp

NBU_RATES_URL = "https://bank.gov.ua/NBUStatService/v1/statdirectory/exchange?json"
TRACKED_CURRENCIES: tuple[str, ...] = ("USD", "EUR", "PLN", "GBP", "CHF")

CURRENCY_FLAGS: dict[str, str] = {
    "UAH": "🇺🇦",
    "USD": "🇺🇸",
    "EUR": "🇪🇺",
    "PLN": "🇵🇱",
    "GBP": "🇬🇧",
    "CHF": "🇨🇭",
}


class RatesServiceError(RuntimeError):
    """Помилка отримання даних від API НБУ."""


@dataclass(frozen=True, slots=True)
class ExchangeRate:
    """Курс іноземної валюти щодо гривні (UAH) за даними НБУ."""

    cc: str
    name: str
    rate: float
    exchange_date: str


@dataclass(slots=True)
class _RatesCache:
    rates: dict[str, ExchangeRate] | None = None
    fetched_at_monotonic: float = 0.0


_CACHE = _RatesCache()
DEFAULT_CACHE_TTL_SECONDS = 1800.0  # 30 хвилин


def parse_nbu_payload(payload: list[dict[str, object]]) -> dict[str, ExchangeRate]:
    """Виділяє та валідує курси валют із JSON-відповіді НБУ."""
    result: dict[str, ExchangeRate] = {}
    for item in payload:
        if not isinstance(item, dict):
            continue
        raw_cc = str(item.get("cc", "")).upper().strip()
        if not raw_cc:
            continue
        try:
            rate_val = float(item["rate"])  # type: ignore[arg-type]
        except (KeyError, TypeError, ValueError):
            continue
        if rate_val <= 0:
            continue

        result[raw_cc] = ExchangeRate(
            cc=raw_cc,
            name=str(item.get("txt", raw_cc)).strip(),
            rate=rate_val,
            exchange_date=str(item.get("exchangedate", "")).strip(),
        )
    return result


async def fetch_nbu_rates(
    *,
    force_refresh: bool = False,
    cache_ttl: float = DEFAULT_CACHE_TTL_SECONDS,
    session: aiohttp.ClientSession | None = None,
) -> dict[str, ExchangeRate]:
    """Завантажує офіційні курси валют НБУ з кешуванням у пам'яті."""
    now_mono = time.monotonic()
    if (
        not force_refresh
        and _CACHE.rates is not None
        and (now_mono - _CACHE.fetched_at_monotonic) < cache_ttl
    ):
        return dict(_CACHE.rates)

    timeout = aiohttp.ClientTimeout(total=10)
    owns_session = session is None
    client = session or aiohttp.ClientSession(timeout=timeout)
    try:
        async with client.get(NBU_RATES_URL) as response:
            if response.status != 200:
                raise RatesServiceError(
                    f"Сервіс НБУ повернув неочікуваний статус HTTP {response.status}."
                )
            payload = await response.json(content_type=None)
    except aiohttp.ClientError as exc:
        if _CACHE.rates is not None:
            return dict(_CACHE.rates)
        raise RatesServiceError("Не вдалося з'єднатися з сервісом курсів НБУ.") from exc
    finally:
        if owns_session:
            await client.close()

    if not isinstance(payload, list):
        raise RatesServiceError("Некоректний формат відповіді від API НБУ.")

    parsed = parse_nbu_payload(payload)
    if not parsed:
        raise RatesServiceError("Відповідь API НБУ не містить жодного курсу валют.")

    _CACHE.rates = parsed
    _CACHE.fetched_at_monotonic = now_mono
    return dict(parsed)


def convert_currency(
    amount: float,
    from_cc: str,
    to_cc: str,
    rates: dict[str, ExchangeRate],
) -> float:
    """Конвертує суму між UAH та будь-якими валютами зі словника курсів НБУ."""
    if amount < 0:
        raise ValueError("Сума для конвертації не може бути від'ємною.")

    src = from_cc.strip().upper()
    dst = to_cc.strip().upper()

    if not src or not dst:
        raise ValueError("Необхідно вказати коди вихідної та цільової валют.")

    def _rate_to_uah(code: str) -> float:
        if code == "UAH":
            return 1.0
        entry = rates.get(code)
        if entry is None:
            raise ValueError(f"Невідома або непідтримувана валюта: {code}.")
        if entry.rate <= 0:
            raise ValueError(f"Некоректний курс для валюти: {code}.")
        return entry.rate

    src_uah = _rate_to_uah(src)
    dst_uah = _rate_to_uah(dst)

    if src == dst:
        return round(float(amount), 4)

    amount_in_uah = amount * src_uah
    return round(amount_in_uah / dst_uah, 4)


def format_tracked_rates(rates: dict[str, ExchangeRate]) -> str:
    """Форматує основні курси валют (USD, EUR, PLN, GBP, CHF) для виводу в Telegram (HTML)."""
    date_label = ""
    lines: list[str] = []
    for code in TRACKED_CURRENCIES:
        entry = rates.get(code)
        if entry is None:
            continue
        if not date_label and entry.exchange_date:
            date_label = entry.exchange_date
        flag = CURRENCY_FLAGS.get(code, "💱")
        lines.append(f"{flag} <b>{entry.cc}</b> ({entry.name}): <code>{entry.rate:.4f}</code> ₴")

    header = "🏦 <b>Офіційний курс валют НБУ</b>"
    if date_label:
        header += f" <i>(станом на {date_label})</i>"

    body = "\n".join(lines) if lines else "Дані тимчасово недоступні."
    hint = (
        "\n\n💡 <i>Конвертація:</i> <code>/convert 100 USD UAH</code> "
        "або <code>/convert 2500 UAH EUR</code>"
    )
    return f"{header}\n\n{body}{hint}"
