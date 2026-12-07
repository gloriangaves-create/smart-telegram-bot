"""Утиліти безпеки й обчислень: генератор паролів, UUID та безпечний AST-калькулятор."""

from __future__ import annotations

import ast
import math
import operator
import secrets
import string
import uuid
from typing import Callable

PASSWORD_MIN_LENGTH = 6
PASSWORD_MAX_LENGTH = 128
PASSWORD_SYMBOLS = "!@#$%^&*()-_=+[]{};:,.?"

MAX_EXPR_LENGTH = 200
MAX_AST_NODES = 64
MAX_EXPONENT = 1000
MAX_ABS_OPERAND = 10**100


class CalculationError(ValueError):
    """Помилка обчислення або недопустимий математичний вираз."""


def generate_password(length: int = 16, *, use_symbols: bool = True) -> str:
    """Генерує криптографічно стійкий пароль заданої довжини за допомогою `secrets`."""
    if not isinstance(length, int) or isinstance(length, bool):
        raise ValueError("Довжина пароля має бути цілим числом.")
    if not (PASSWORD_MIN_LENGTH <= length <= PASSWORD_MAX_LENGTH):
        raise ValueError(
            f"Довжина пароля має бути в межах від {PASSWORD_MIN_LENGTH} до {PASSWORD_MAX_LENGTH} символів."
        )

    pools = [
        string.ascii_lowercase,
        string.ascii_uppercase,
        string.digits,
    ]
    if use_symbols:
        pools.append(PASSWORD_SYMBOLS)

    alphabet = "".join(pools)

    # Гарантуємо наявність принаймні одного символу з кожної категорії
    chars = [secrets.choice(pool) for pool in pools]
    chars.extend(secrets.choice(alphabet) for _ in range(length - len(chars)))

    # Перемішуємо результат криптографічним генератором SystemRandom
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def generate_uuid() -> str:
    """Генерує випадковий UUID v4."""
    return str(uuid.uuid4())


_BINARY_OPS: dict[type[ast.operator], Callable[[float, float], float]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
}

_UNARY_OPS: dict[type[ast.unaryop], Callable[[float], float]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

_CONSTANTS: dict[str, float] = {
    "pi": math.pi,
    "e": math.e,
}


def safe_calculate(expression: str) -> int | float:
    """Безпечно обчислює математичний вираз через дерево `ast` (без `eval()`)."""
    cleaned = expression.strip()
    if not cleaned:
        raise CalculationError("Вираз не може бути порожнім.")
    if len(cleaned) > MAX_EXPR_LENGTH:
        raise CalculationError(
            f"Вираз занадто довгий (максимум {MAX_EXPR_LENGTH} символів)."
        )

    try:
        tree = ast.parse(cleaned, mode="eval")
    except SyntaxError as exc:
        raise CalculationError("Синтаксична помилка у математичному виразі.") from exc

    node_count = sum(1 for _ in ast.walk(tree))
    if node_count > MAX_AST_NODES:
        raise CalculationError("Вираз занадто складний.")

    result = _eval_node(tree.body)
    if isinstance(result, float):
        if math.isnan(result) or math.isinf(result):
            raise CalculationError("Результат виходить за межі допустимих чисел.")
        if result.is_integer() and abs(result) <= 10**15:
            return int(result)
        return round(result, 10)
    return result


def _eval_node(node: ast.AST) -> int | float:
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise CalculationError("Дозволені лише числові значення.")
        if abs(node.value) > MAX_ABS_OPERAND:
            raise CalculationError("Число занадто велике.")
        return node.value

    if isinstance(node, ast.Name):
        if node.id in _CONSTANTS:
            return _CONSTANTS[node.id]
        raise CalculationError(f"Невідома змінна або ідентифікатор: {node.id!r}.")

    if isinstance(node, ast.UnaryOp):
        unary_fn = _UNARY_OPS.get(type(node.op))
        if unary_fn is None:
            raise CalculationError("Непідтримуваний унарний оператор.")
        operand = _eval_node(node.operand)
        return unary_fn(operand)

    if isinstance(node, ast.BinOp):
        left = _eval_node(node.left)
        right = _eval_node(node.right)

        if abs(left) > MAX_ABS_OPERAND or abs(right) > MAX_ABS_OPERAND:
            raise CalculationError("Операнд виходить за допустимі числові межі.")

        if isinstance(node.op, ast.Pow):
            if abs(right) > MAX_EXPONENT:
                raise CalculationError(
                    f"Показник степеня занадто великий (максимум ±{MAX_EXPONENT})."
                )
            if left == 0 and right < 0:
                raise CalculationError("Ділення на нуль (нуль у від'ємному степені).")
            if left < 0 and isinstance(right, float) and not right.is_integer():
                raise CalculationError("Дробовий степінь від'ємного числа не підтримується.")
            try:
                value = left**right
            except OverflowError as exc:
                raise CalculationError("Переповнення під час піднесення до степеня.") from exc
            if isinstance(value, complex) or abs(value) > MAX_ABS_OPERAND:
                raise CalculationError("Результат піднесення до степеня занадто великий.")
            return value

        bin_fn = _BINARY_OPS.get(type(node.op))
        if bin_fn is None:
            raise CalculationError("Непідтримуваний оператор.")

        if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)) and right == 0:
            raise CalculationError("Ділення на нуль неможливе.")

        try:
            value = bin_fn(left, right)
        except ZeroDivisionError as exc:
            raise CalculationError("Ділення на нуль неможливе.") from exc
        except OverflowError as exc:
            raise CalculationError("Числове переповнення під час обчислення.") from exc

        if abs(value) > MAX_ABS_OPERAND:
            raise CalculationError("Результат занадто великий.")
        return value

    raise CalculationError("Недопустима конструкція у виразі (функції та виклики заборонені).")
