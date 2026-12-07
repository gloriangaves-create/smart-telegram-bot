# 🤖 Smart Telegram Bot

[![CI](https://github.com/gloriangaves-create/smart-telegram-bot/actions/workflows/ci.yml/badge.svg)](https://github.com/gloriangaves-create/smart-telegram-bot/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![aiogram 3.x](https://img.shields.io/badge/aiogram-3.x-2CA5E0?logo=telegram&logoColor=white)](https://docs.aiogram.dev/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**Smart Telegram Bot** — універсальний асинхронний Telegram-бот для щоденних задач, побудований на сучасному стеку **Python 3.11+**, **aiogram 3.x**, **aiosqlite** та **aiohttp**.

> **English Overview:** *Smart Telegram Bot* is a modular, production-grade asynchronous Telegram assistant built with `aiogram 3`, `aiosqlite`, and `aiohttp`. It combines persistent personal notes, restart-resilient SQLite reminders (supporting both Latin `15m`/`1h30m` and Ukrainian `15хв`/`1год 30хв` durations as well as `HH:MM` clock times), cached official National Bank of Ukraine (NBU) exchange rates & currency conversion, zero-key global weather forecasts via Open-Meteo, a cryptographic password/UUID generator (`secrets`), and a sandboxed `ast`-based math calculator (zero `eval()`).

---

## ✨ Ключові можливості

- 📝 **Особисті нотатки (`SQLite`)** — миттєве збереження, перегляд із часовими мітками та інтерактивне видалення окремих записів або очищення списку одним кліком.
- ⏰ **Надійні нагадування** — фоновий `asyncio`-планувальник зберігає нагадування у SQLite (не губляться після перезапуску бота!) і підтримує як латиницю (`10s`, `15m`, `2h`, `1d`, `1h30m`), так і українські скорочення (`10с`, `15хв`, `2год`, `1д`, `1год 30хв`), а також точний час `HH:MM`.
- 💱 **Курси валют НБУ та конвертер** — офіційні курси `USD`, `EUR`, `PLN`, `GBP`, `CHF` з розумним TTL-кешуванням у пам'яті та прямою/крос-валютною конвертацією (`/convert 100 USD UAH`, `/convert 250 EUR PLN`).
- 🌤 **Погода без API-ключів** — актуальна температура, відчуття, вологість, швидкість вітру та денний мінімум/максимум для будь-якого міста світу через **Open-Meteo API** з українськими описами погодних умов.
- 🔐 **Генератор паролів та UUID v4** — криптографічно стійкі паролі на базі стандартного модуля `secrets` із інтерактивними кнопками вибору довжини (`12`, `16`, `24` символи).
- 🧮 **Безпечний калькулятор (`ast`)** — обчислення математичних виразів (`+`, `-`, `*`, `/`, `//`, `%`, `**`, дужки, константи `pi`, `e`) виключно через розбір синтаксичного дерева Python `ast` із захистом від переповнення — **жодного `eval()`**.
- 🇺🇦 **Зручний інтерфейс** — українське головне `ReplyKeyboard`-меню та інтерактивні `InlineKeyboard`-кнопки.

---

## 📋 Таблиця команд

| Команда | Приклад виклику | Опис |
| :--- | :--- | :--- |
| `/start` | `/start` | Вітання та відкриття головного меню кнопок |
| `/help` | `/help` | Повний довідник команд і прикладів |
| `/note` | `/note Купити каву та вівсяне молоко` | Додати нову особисту нотатку |
| `/notes` | `/notes` | Показати список збережених нотаток із кнопками видалення |
| `/remind` | `/remind 1год 30хв Зробити перерву` | Запланувати нагадування (`10s`, `15хв`, `2h`, `18:30`) |
| `/reminders` | `/reminders` | Список активних нагадувань із можливістю скасування |
| `/rates` | `/rates` | Актуальні офіційні курси валют НБУ + кнопка оновлення |
| `/convert` | `/convert 100 USD UAH` | Конвертація між гривнею та іноземними валютами |
| `/weather` | `/weather Львів` | Прогноз погоди для вказаного міста (або міста за замовчуванням) |
| `/password` | `/password 20` | Згенерувати криптостійкий пароль заданої довжини (6–128) |
| `/uuid` | `/uuid` | Згенерувати випадковий UUID v4 |
| `/calc` | `/calc (1250 * 1.2) / 3 + 2**5` | Обчислити математичний вираз у безпечному AST-калькуляторі |
| `/stats` | `/stats` | Персональна статистика нотаток і нагадувань |

---

## 🏗 Архітектура проєкту

```text
smart-telegram-bot/
├── bot/
│   ├── __init__.py
│   ├── config.py             # Завантаження конфігурації з .env (BOT_TOKEN, DB_PATH, DEFAULT_CITY, TIMEZONE_OFFSET)
│   ├── db.py                 # Асинхронний шар SQLite (aiosqlite): таблиці notes, reminders та статистика
│   ├── keyboards.py          # Українське Reply-меню та Inline-клавіатури
│   ├── scheduler.py          # Фоновий asyncio-планувальник доставки нагадувань
│   ├── handlers/
│   │   ├── __init__.py       # Реєстрація кореневого роутера aiogram
│   │   ├── start.py          # /start, /help, /stats
│   │   ├── notes.py          # /note, /notes та callback-видалення
│   │   ├── reminders.py      # /remind, /reminders та скасування нагадувань
│   │   └── utilities.py      # /rates, /convert, /weather, /password, /uuid, /calc
│   └── services/
│       ├── __init__.py
│       ├── rates.py          # Клієнт API НБУ з TTL-кешем та конвертацією валют
│       ├── time_parser.py    # Парсер тривалості (укр./лат.) та часу HH:MM
│       ├── tools.py          # Криптостійкий генератор паролів та безпечний AST-калькулятор
│       └── weather.py        # Клієнт Open-Meteo Geocoding + Forecast API
├── tests/
│   ├── test_db.py            # Тести SQLite CRUD, ізоляції користувачів та планувальника
│   ├── test_rates.py         # Тести парсингу курсів НБУ та конвертації валют
│   ├── test_time_parser.py   # Тести українських/латинських інтервалів та HH:MM
│   └── test_tools.py         # Тести паролів, UUID та захисту AST-калькулятора
├── .github/workflows/ci.yml  # GitHub Actions CI (Python 3.12 + pytest)
├── .env.example              # Шаблон змінних середовища
├── Dockerfile                # Production Docker-образ на базі python:3.12-slim
├── docker-compose.yml        # Швидкий запуск у контейнері зі збереженням БД у volume
├── main.py                   # Точка входу застосунку
├── pyproject.toml            # Метадані проєкту та налаштування pytest
└── requirements.txt          # Залежності Python
```

---

## 🔑 Як отримати токен у @BotFather

1. Відкрийте Telegram та знайдіть офіційного бота **[@BotFather](https://t.me/BotFather)**.
2. Надішліть команду `/newbot`.
3. Введіть відображуване ім'я бота (наприклад, `Smart Daily Assistant`).
4. Введіть унікальний `username`, що закінчується на `bot` (наприклад, `my_smart_daily_helper_bot`).
5. Скопіюйте виданий HTTP API токен вигляду `1234567890:AAH...` і вставте його у файл `.env` як значення `BOT_TOKEN`.

---

## 🚀 Швидкий старт (локальний запуск)

### 1. Клонування репозиторію

```bash
git clone https://github.com/gloriangaves-create/smart-telegram-bot.git
cd smart-telegram-bot
```

### 2. Створення віртуального середовища та встановлення залежностей

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Налаштування змінних середовища

```bash
cp .env.example .env
```

Відредагуйте `.env` та вкажіть ваш `BOT_TOKEN`:

```dotenv
BOT_TOKEN=1234567890:AAExampleTokenFromBotFather
DB_PATH=data/bot.db
DEFAULT_CITY=Київ
TIMEZONE_OFFSET=2
```

### 4. Запуск бота

```bash
python main.py
```

---

## 🐳 Запуск у Docker

Проєкт повністю готовий до контейнеризації — база даних SQLite монтується у директорію `./data`, тому всі нотатки та нагадування зберігаються між перезапусками контейнера:

```bash
cp .env.example .env
# Впишіть ваш BOT_TOKEN у файл .env
docker compose up -d --build
```

Перегляд логів у реальному часі:

```bash
docker compose logs -f
```

Зупинка контейнера:

```bash
docker compose down
```

---

## 🧪 Тестування

Для запуску модульних та асинхронних інтеграційних тестів встановіть `pytest` і `pytest-asyncio`:

```bash
pip install pytest pytest-asyncio
pytest -v
```

Перевірка синтаксичної компіляції всіх модулів:

```bash
python -m compileall bot main.py
```

---

## 📄 Ліцензія

Розповсюджується за ліцензією [MIT License](LICENSE). Copyright (c) 2026 `gloriangaves-create`.
