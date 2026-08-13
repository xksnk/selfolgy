"""
SSOT для строк моделей Anthropic — единственное место правды для Selfology-bot.

Уровень: Атом (0 зависимостей кроме stdlib)

Используем АЛИАСЫ Anthropic (без даты), чтобы автоматически получать обновления
при выходе новых snapshot версий. Для конкретного pinned snapshot — env var.
"""
import os

DEFAULT_SONNET = os.getenv("ANTHROPIC_MODEL_SONNET", "claude-sonnet-4-6")
DEFAULT_OPUS = os.getenv("ANTHROPIC_MODEL_OPUS", "claude-opus-4-7")
DEFAULT_HAIKU = os.getenv("ANTHROPIC_MODEL_HAIKU", "claude-haiku-4-5")
