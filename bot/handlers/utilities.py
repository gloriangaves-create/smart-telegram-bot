"""Обробники утиліт: курси валют НБУ, конвертер, погода, генератор паролів/UUID та калькулятор."""

from __future__ import annotations

import html

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject
from aiogram.types import CallbackQuery, Message

from bot.config import Config
from bot.keyboards import (
    BTN_CALC,
    BTN_PASSWORD,
    BTN_RATES,
    BTN_WEATHER,
    password_inline_keyboard,
    rates_inline_keyboard,
)
from bot.services.rates import (
    RatesServiceError,
    convert_currency,
    fetch_nbu_rates,
    format_tracked_rates,
)
from bot.services.tools import (
    PASSWORD_MAX_LENGTH,
    PASSWORD_MIN_LENGTH,
    CalculationError,
    generate_password,
    generate_uuid,
    safe_calculate,
)
from bot.services.weather import (
    CityNotFoundError,
    WeatherServiceError,
    fetch_weather,
    format_weather_report,
)

router = Router(name="utilities")


# -------------------------
# Валюти НБУ (/rates, /convert)
# -------------------------
@router.message(Command("rates"))
@router.message(F.text == BTN_RATES)
async def cmd_rates(message: Message) -> None:
    """Показує актуальні курси валют НБУ."""
    try:
        rates = await fetch_nbu_rates()
    except RatesServiceError as exc:
        await message.answer(f"⚠️ <b>Помилка отримання курсів:</b> {html.escape(str(exc))}")
        return

    await message.answer(
        format_tracked_rates(rates),
        reply_markup=rates_inline_keyboard(),
    )


@router.callback_query(F.data == "rates_refresh")
async def cb_rates_refresh(callback: CallbackQuery) -> None:
    """Примусово оновлює кеш курсів НБУ."""
    try:
        rates = await fetch_nbu_rates(force_refresh=True)
    except RatesServiceError as exc:
        await callback.answer(str(exc), show_alert=True)
        return

    if isinstance(callback.message, Message):
        try:
            await callback.message.edit_text(
                format_tracked_rates(rates),
                reply_markup=rates_inline_keyboard(),
            )
        except TelegramBadRequest:
            pass

    await callback.answer("🔄 Курси валют оновлено!")


@router.message(Command("convert"))
async def cmd_convert(message: Message, command: CommandObject) -> None:
    """Конвертує суму між гривнею та іноземними валютами за офіційним курсом НБУ."""
    raw = (command.args or "").strip()
    if not raw:
        await message.answer(
            "💱 <b>Як користуватися конвертером валют:</b>\n\n"
            "• <code>/convert 100 USD UAH</code>\n"
            "• <code>/convert 5000 UAH EUR</code>\n"
            "• <code>/convert 250 EUR PLN</code>"
        )
        return

    tokens = [t for t in raw.split() if t.lower() not in {"to", "in", "в", "у"}]
    if len(tokens) not in {2, 3}:
        await message.answer(
            "⚠️ Некоректний формат. Приклад: <code>/convert 100 USD UAH</code>"
        )
        return

    try:
        amount = float(tokens[0].replace(",", "."))
    except ValueError:
        await message.answer("⚠️ Першим аргументом має бути число, наприклад <code>100</code>.")
        return

    from_cc = tokens[1].upper()
    to_cc = tokens[2].upper() if len(tokens) == 3 else ("UAH" if from_cc != "UAH" else "USD")

    try:
        rates = await fetch_nbu_rates()
        converted = convert_currency(amount, from_cc, to_cc, rates)
    except (RatesServiceError, ValueError) as exc:
        await message.answer(f"⚠️ {html.escape(str(exc))}")
        return

    await message.answer(
        "💱 <b>Результат конвертації (за курсом НБУ):</b>\n\n"
        f"<code>{amount:,.2f} {html.escape(from_cc)}</code> = "
        f"<b><code>{converted:,.2f} {html.escape(to_cc)}</code></b>".replace(",", " ")
    )


# -------------------------
# Погода (/weather)
# -------------------------
@router.message(Command("weather"))
@router.message(F.text == BTN_WEATHER)
async def cmd_weather(message: Message, command: CommandObject | None = None, config: Config | None = None) -> None:
    """Завантажує поточну погоду для вказаного міста або міста за замовчуванням."""
    default_city = config.default_city if config is not None else "Київ"
    city = (command.args.strip() if command and command.args else "") or default_city

    try:
        report = await fetch_weather(city)
    except CityNotFoundError as exc:
        await message.answer(
            f"🔍 {html.escape(str(exc))}\n"
            "Спробуйте іншу назву міста, наприклад: <code>/weather Львів</code>"
        )
        return
    except (WeatherServiceError, ValueError) as exc:
        await message.answer(f"⚠️ <b>Помилка сервісу погоди:</b> {html.escape(str(exc))}")
        return

    await message.answer(format_weather_report(report))


# -------------------------
# Паролі та UUID (/password, /uuid)
# -------------------------
@router.message(Command("password"))
@router.message(F.text == BTN_PASSWORD)
async def cmd_password(message: Message, command: CommandObject | None = None) -> None:
    """Генерує криптографічно стійкий пароль."""
    length = 16
    if command and command.args and command.args.strip():
        try:
            length = int(command.args.strip())
        except ValueError:
            await message.answer(
                f"⚠️ Довжина має бути цілим числом від {PASSWORD_MIN_LENGTH} до {PASSWORD_MAX_LENGTH}."
            )
            return

    try:
        pwd = generate_password(length=length)
    except ValueError as exc:
        await message.answer(f"⚠️ {html.escape(str(exc))}")
        return

    await message.answer(
        f"🔐 <b>Згенерований пароль ({length} символів):</b>\n\n"
        f"<code>{html.escape(pwd)}</code>\n\n"
        "<i>Натисніть на пароль, щоб скопіювати його в буфер обміну.</i>",
        reply_markup=password_inline_keyboard(),
    )


@router.message(Command("uuid"))
async def cmd_uuid(message: Message) -> None:
    """Генерує випадковий UUID v4."""
    uid = generate_uuid()
    await message.answer(
        "🆔 <b>Згенерований UUID v4:</b>\n\n"
        f"<code>{uid}</code>",
        reply_markup=password_inline_keyboard(),
    )


@router.callback_query(F.data.startswith("pwd_gen:"))
async def cb_generate_password(callback: CallbackQuery) -> None:
    """Генерує новий пароль за натисканням Inline-кнопки."""
    if callback.data is None:
        return

    try:
        length = int(callback.data.split(":", 1)[1])
        pwd = generate_password(length=length)
    except ValueError as exc:
        await callback.answer(str(exc), show_alert=True)
        return

    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            f"🔐 <b>Згенерований пароль ({length} символів):</b>\n\n"
            f"<code>{html.escape(pwd)}</code>\n\n"
            "<i>Натисніть на пароль, щоб скопіювати його в буфер обміну.</i>",
            reply_markup=password_inline_keyboard(),
        )
    await callback.answer("🔐 Новий пароль згенеровано!")


@router.callback_query(F.data == "pwd_uuid")
async def cb_generate_uuid(callback: CallbackQuery) -> None:
    """Генерує новий UUID v4 за натисканням Inline-кнопки."""
    uid = generate_uuid()
    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            "🆔 <b>Згенерований UUID v4:</b>\n\n"
            f"<code>{uid}</code>",
            reply_markup=password_inline_keyboard(),
        )
    await callback.answer("🆔 UUID згенеровано!")


# -------------------------
# Безпечний калькулятор (/calc)
# -------------------------
@router.message(Command("calc"))
@router.message(F.text == BTN_CALC)
async def cmd_calc(message: Message, command: CommandObject | None = None) -> None:
    """Обчислює математичний вираз без використання eval()."""
    expr = (command.args or "").strip() if command else ""
    if not expr:
        await message.answer(
            "🧮 <b>Безпечний AST-калькулятор</b>\n\n"
            "Введіть математичний вираз після команди <code>/calc</code>:\n"
            "• <code>/calc (1250 * 1.2) / 3</code>\n"
            "• <code>/calc 2**10 + 15 % 4</code>\n"
            "• <code>/calc 2 * pi * 10</code>\n\n"
            "<i>Підтримуються оператори:</i> <code>+ - * / // % **</code>, дужки та константи <code>pi, e</code>."
        )
        return

    try:
        result = safe_calculate(expr)
    except CalculationError as exc:
        await message.answer(f"⚠️ <b>Помилка обчислення:</b> {html.escape(str(exc))}")
        return

    await message.answer(
        "🧮 <b>Результат:</b>\n"
        f"<code>{html.escape(expr)} = {result}</code>"
    )
