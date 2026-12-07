"""Тести парсингу курсів валют НБУ та логіки конвертації."""

from __future__ import annotations

import pytest

from bot.services.rates import (
    ExchangeRate,
    convert_currency,
    format_tracked_rates,
    parse_nbu_payload,
)


@pytest.fixture
def sample_rates() -> dict[str, ExchangeRate]:
    payload = [
        {"r030": 840, "txt": "Долар США", "rate": 41.50, "cc": "USD", "exchangedate": "07.12.2026"},
        {"r030": 978, "txt": "Євро", "rate": 43.99, "cc": "EUR", "exchangedate": "07.12.2026"},
        {"r030": 985, "txt": "Злотий", "rate": 10.35, "cc": "PLN", "exchangedate": "07.12.2026"},
        {"r030": 826, "txt": "Фунт стерлінгів", "rate": 52.80, "cc": "GBP", "exchangedate": "07.12.2026"},
    ]
    return parse_nbu_payload(payload)


def test_parse_nbu_payload_extracts_valid_entries(sample_rates: dict[str, ExchangeRate]) -> None:
    assert set(sample_rates.keys()) == {"USD", "EUR", "PLN", "GBP"}
    assert sample_rates["USD"].rate == 41.50
    assert sample_rates["EUR"].name == "Євро"


def test_convert_currency_uah_and_cross_rates(sample_rates: dict[str, ExchangeRate]) -> None:
    # 100 USD -> UAH
    assert convert_currency(100, "USD", "UAH", sample_rates) == 4150.0
    # 4150 UAH -> USD
    assert convert_currency(4150, "uah", "usd", sample_rates) == 100.0
    # Cross rate: 100 USD -> PLN (4150 / 10.35 = 400.9662)
    assert convert_currency(100, "USD", "PLN", sample_rates) == pytest.approx(400.9662, rel=1e-4)
    # Same currency
    assert convert_currency(250, "EUR", "EUR", sample_rates) == 250.0


def test_convert_currency_validation_errors(sample_rates: dict[str, ExchangeRate]) -> None:
    with pytest.raises(ValueError):
        convert_currency(-10, "USD", "UAH", sample_rates)
    with pytest.raises(ValueError):
        convert_currency(100, "XYZ", "UAH", sample_rates)
    with pytest.raises(ValueError):
        convert_currency(100, "", "UAH", sample_rates)


def test_format_tracked_rates_output(sample_rates: dict[str, ExchangeRate]) -> None:
    rendered = format_tracked_rates(sample_rates)
    assert "Офіційний курс валют НБУ" in rendered
    assert "07.12.2026" in rendered
    assert "USD" in rendered
    assert "41.5000" in rendered
