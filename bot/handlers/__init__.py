"""Реєстрація модульних роутерів обробників повідомлень та callback-запитів."""

from __future__ import annotations

from aiogram import Router

from bot.handlers.notes import router as notes_router
from bot.handlers.reminders import router as reminders_router
from bot.handlers.start import router as start_router
from bot.handlers.utilities import router as utilities_router


def setup_routers() -> Router:
    """Об'єднує всі тематичні роутери в єдиний кореневий роутер."""
    root = Router(name="root")
    root.include_router(start_router)
    root.include_router(notes_router)
    root.include_router(reminders_router)
    root.include_router(utilities_router)
    return root
