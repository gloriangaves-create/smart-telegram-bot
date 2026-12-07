"""Тести генератора паролів, UUID та безпечного AST-калькулятора."""

from __future__ import annotations

import string
import uuid

import pytest

from bot.services.tools import (
    PASSWORD_SYMBOLS,
    CalculationError,
    generate_password,
    generate_uuid,
    safe_calculate,
)


def test_generate_password_contains_all_character_classes() -> None:
    pwd = generate_password(length=20, use_symbols=True)
    assert len(pwd) == 20
    assert any(ch in string.ascii_lowercase for ch in pwd)
    assert any(ch in string.ascii_uppercase for ch in pwd)
    assert any(ch in string.digits for ch in pwd)
    assert any(ch in PASSWORD_SYMBOLS for ch in pwd)


def test_generate_password_without_symbols_and_bounds() -> None:
    pwd = generate_password(length=12, use_symbols=False)
    assert len(pwd) == 12
    assert pwd.isalnum()

    with pytest.raises(ValueError):
        generate_password(length=4)
    with pytest.raises(ValueError):
        generate_password(length=256)
    with pytest.raises(ValueError):
        generate_password(length=True)  # type: ignore[arg-type]


def test_generate_uuid_valid_v4() -> None:
    raw = generate_uuid()
    parsed = uuid.UUID(raw, version=4)
    assert str(parsed) == raw


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("2 + 2 * 2", 6),
        ("(2 + 2) * 2", 8),
        ("10 / 4", 2.5),
        ("10 // 3", 3),
        ("17 % 5", 2),
        ("2 ** 10", 1024),
        ("-5 + +12", 7),
        ("round_test", None),
    ],
)
def test_safe_calculate_arithmetic(expression: str, expected: int | float | None) -> None:
    if expected is None:
        with pytest.raises(CalculationError):
            safe_calculate(expression)
    else:
        assert safe_calculate(expression) == expected


def test_safe_calculate_constants() -> None:
    result = safe_calculate("2 * pi")
    assert pytest.approx(result, rel=1e-6) == 6.2831853072


@pytest.mark.parametrize(
    "unsafe_or_invalid",
    [
        "",
        "1 / 0",
        "10 // 0",
        "10 % 0",
        "0 ** -1",
        "2 ** 5000",
        "10 ** 1000",
        "__import__('os').system('id')",
        "eval('2+2')",
        "abs(-5)",
        "[1, 2, 3]",
        "'hello' + 'world'",
        "True + 1",
    ],
)
def test_safe_calculate_rejects_unsafe_and_invalid_expressions(unsafe_or_invalid: str) -> None:
    with pytest.raises(CalculationError):
        safe_calculate(unsafe_or_invalid)
