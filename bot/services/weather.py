"""Сервіс прогнозу погоди через безкоштовний Open-Meteo Geocoding + Forecast API."""

from __future__ import annotations

from dataclasses import dataclass

import aiohttp

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


class WeatherServiceError(RuntimeError):
    """Помилка отримання погодних даних."""


class CityNotFoundError(WeatherServiceError):
    """Місто не знайдено в геокодері."""


@dataclass(frozen=True, slots=True)
class WeatherReport:
    """Зведення поточної погоди та денного діапазону температур."""

    city: str
    country: str
    temperature_c: float
    feels_like_c: float
    humidity_pct: int
    wind_kmh: float
    weather_code: int
    condition_uk: str
    daily_min_c: float | None = None
    daily_max_c: float | None = None


WMO_CONDITIONS_UK: dict[int, str] = {
    0: "☀️ Ясно",
    1: "🌤 Переважно ясно",
    2: "⛅️ Мінлива хмарність",
    3: "☁️ Похмуро",
    45: "🌫 Туман",
    48: "🌫 Паморозь і туман",
    51: "🌦 Легка мряка",
    53: "🌦 Помірна мряка",
    55: "🌧 Густа мряка",
    56: "🌨 Крижана мряка",
    57: "🌨 Сильна крижана мряка",
    61: "🌧 Невеликий дощ",
    63: "🌧 Помірний дощ",
    65: "🌧 Сильний дощ",
    66: "🌨 Крижаний дощ",
    67: "🌨 Сильний крижаний дощ",
    71: "❄️ Невеликий сніг",
    73: "❄️ Помірний сніг",
    75: "❄️ Сильний сніг",
    77: "❄️ Снігова крупа",
    80: "🌦 Невелика злива",
    81: "🌧 Помірна злива",
    82: "⛈ Сильна злива",
    85: "🌨 Невеликий снігопад",
    86: "🌨 Сильний снігопад",
    95: "⛈ Гроза",
    96: "⛈ Гроза з невеликим градом",
    99: "⛈ Гроза з сильним градом",
}


def describe_wmo_code(code: int) -> str:
    """Повертає український опис погодного коду WMO разом з емодзі."""
    return WMO_CONDITIONS_UK.get(code, "🌡 Невідомі погодні умови")


async def fetch_weather(
    city: str,
    *,
    session: aiohttp.ClientSession | None = None,
) -> WeatherReport:
    """Визначає координати міста та завантажує актуальну погоду з Open-Meteo."""
    query = city.strip()
    if not query:
        raise ValueError("Назва міста не може бути порожньою.")

    timeout = aiohttp.ClientTimeout(total=10)
    owns_session = session is None
    client = session or aiohttp.ClientSession(timeout=timeout)
    try:
        # 1. Геокодування назви міста
        geo_params = {
            "name": query,
            "count": "1",
            "language": "uk",
            "format": "json",
        }
        async with client.get(GEOCODING_URL, params=geo_params) as geo_resp:
            if geo_resp.status != 200:
                raise WeatherServiceError(
                    f"Сервіс геокодування повернув помилку HTTP {geo_resp.status}."
                )
            geo_data = await geo_resp.json(content_type=None)

        results = geo_data.get("results") if isinstance(geo_data, dict) else None
        if not results:
            raise CityNotFoundError(f"Місто «{query}» не знайдено.")

        place = results[0]
        lat = float(place["latitude"])
        lon = float(place["longitude"])
        resolved_city = str(place.get("name") or query)
        country = str(place.get("country") or "")

        # 2. Прогноз та поточна погода
        forecast_params = {
            "latitude": f"{lat:.4f}",
            "longitude": f"{lon:.4f}",
            "current": (
                "temperature_2m,apparent_temperature,relative_humidity_2m,"
                "weather_code,wind_speed_10m"
            ),
            "daily": "temperature_2m_max,temperature_2m_min",
            "timezone": "auto",
            "forecast_days": "1",
        }
        async with client.get(FORECAST_URL, params=forecast_params) as wx_resp:
            if wx_resp.status != 200:
                raise WeatherServiceError(
                    f"Сервіс погоди повернув помилку HTTP {wx_resp.status}."
                )
            wx_data = await wx_resp.json(content_type=None)
    except aiohttp.ClientError as exc:
        raise WeatherServiceError("Не вдалося підключитися до сервісу погоди Open-Meteo.") from exc
    finally:
        if owns_session:
            await client.close()

    current = wx_data.get("current") if isinstance(wx_data, dict) else None
    if not isinstance(current, dict):
        raise WeatherServiceError("Некоректна відповідь від API погоди.")

    daily = wx_data.get("daily") if isinstance(wx_data, dict) else None
    daily_min: float | None = None
    daily_max: float | None = None
    if isinstance(daily, dict):
        mins = daily.get("temperature_2m_min")
        maxs = daily.get("temperature_2m_max")
        if isinstance(mins, list) and mins and mins[0] is not None:
            daily_min = float(mins[0])
        if isinstance(maxs, list) and maxs and maxs[0] is not None:
            daily_max = float(maxs[0])

    code = int(current.get("weather_code", 0))
    return WeatherReport(
        city=resolved_city,
        country=country,
        temperature_c=float(current.get("temperature_2m", 0.0)),
        feels_like_c=float(current.get("apparent_temperature", 0.0)),
        humidity_pct=int(current.get("relative_humidity_2m", 0)),
        wind_kmh=float(current.get("wind_speed_10m", 0.0)),
        weather_code=code,
        condition_uk=describe_wmo_code(code),
        daily_min_c=daily_min,
        daily_max_c=daily_max,
    )


def format_weather_report(report: WeatherReport) -> str:
    """Форматує погодне зведення для повідомлення в Telegram (HTML)."""
    import html

    location = html.escape(
        f"{report.city}, {report.country}" if report.country else report.city
    )
    lines = [
        f"🌍 <b>Погода: {location}</b>",
        "",
        f"{report.condition_uk}",
        f"🌡 Температура: <b>{report.temperature_c:+.1f}°C</b> "
        f"<i>(відчувається як {report.feels_like_c:+.1f}°C)</i>",
    ]
    if report.daily_min_c is not None and report.daily_max_c is not None:
        lines.append(
            f"📊 Денний діапазон: <b>{report.daily_min_c:+.1f}°C … {report.daily_max_c:+.1f}°C</b>"
        )
    lines.extend(
        [
            f"💧 Вологість: <b>{report.humidity_pct}%</b>",
            f"💨 Вітер: <b>{report.wind_kmh:.1f} км/год</b>",
        ]
    )
    return "\n".join(lines)
