"""
Beta Error Classifier — категоризация ошибок для бета-мониторинга.
Уровень: Атом (0 зависимостей, только stdlib).
Максимум строк: 80
"""

import asyncio

# Единая точка правды: все категории ошибок
ERROR_CATEGORIES = {
    "ai_timeout",
    "ai_rate_limit",
    "ai_api_error",
    "db_error",
    "qdrant_unavailable",
    "validation_error",
    "handler_crash",
    "unknown",
}


def classify_error(exc: Exception) -> tuple:
    """
    Маппинг Exception → (error_category, error_message).
    Чистая функция, 0 зависимостей.

    Returns:
        tuple: (category: str, message: str)
    """
    msg = str(exc)[:1000]  # Ограничение длины

    # AI Timeout
    if isinstance(exc, (asyncio.TimeoutError,)):
        return "ai_timeout", msg

    # AI Rate Limit (OpenAI + Anthropic)
    exc_type = type(exc).__name__
    exc_module = type(exc).__module__ or ""

    if "RateLimitError" in exc_type or "rate_limit" in msg.lower():
        return "ai_rate_limit", msg

    # AI API ошибки (OpenAI, Anthropic, httpx)
    if any(k in exc_module for k in ("openai", "anthropic", "httpx")):
        return "ai_api_error", msg
    if any(k in exc_type for k in ("APIError", "APIConnectionError", "APIStatusError")):
        return "ai_api_error", msg

    # Database ошибки (asyncpg)
    if "asyncpg" in exc_module or "Postgres" in exc_type:
        return "db_error", msg

    # Qdrant ошибки
    if "qdrant" in exc_module.lower() or "qdrant" in exc_type.lower():
        return "qdrant_unavailable", msg
    if "grpc" in exc_module.lower() or "UnexpectedResponse" in exc_type:
        return "qdrant_unavailable", msg

    # Валидация данных
    if isinstance(exc, (ValueError, KeyError, TypeError)):
        return "validation_error", msg

    # Всё остальное — crash хендлера
    return "handler_crash", msg
