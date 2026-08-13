"""
Embedding API Client - OpenAI embedding API с кешированием и retry

Извлечено из embedding_creator.py.
Чистая обёртка над OpenAI Embeddings API.
"""

import logging
import hashlib
import asyncio
import os
from typing import Dict, Any, List, Optional
from datetime import datetime
import numpy as np

# OpenAI
try:
    from openai import AsyncOpenAI
    from openai import RateLimitError, APIError, APITimeoutError, APIConnectionError
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False

# Retry
try:
    from tenacity import (
        retry, stop_after_attempt, wait_exponential,
        retry_if_exception_type, before_sleep_log
    )
    TENACITY_AVAILABLE = True
except ImportError:
    TENACITY_AVAILABLE = False

logger = logging.getLogger(__name__)


class EmbeddingApiClient:
    """
    OpenAI Embedding API клиент с кешированием и retry.

    Ответственности:
    - Вызов OpenAI Embeddings API
    - Semantic кэш для идентичных текстов
    - Retry с exponential backoff
    - Mock embeddings при недоступности API
    - Статистика вызовов
    """

    def __init__(self):
        """Инициализация API клиента"""

        # Semantic cache
        self._cache = {}  # {text_hash: {"embedding": [...], "created_at": datetime}}
        self._cache_ttl_hours = 24

        # Статистика
        self.stats = {
            "api_calls_success": 0,
            "api_calls_failed": 0,
            "total_cost": 0.0,
            "total_tokens_used": 0,
            "avg_creation_time_ms": 0,
            "cache_hits": 0,
            "cache_misses": 0
        }

        # Конфигурация стоимости
        self._cost_config = {
            "text-embedding-3-small": 0.00002,
            "text-embedding-3-large": 0.00013,
        }

        # OpenAI client
        self.client = None
        if OPENAI_AVAILABLE:
            try:
                api_key = os.getenv("OPENAI_API_KEY")
                if not api_key:
                    logger.error("❌ OPENAI_API_KEY not found in environment")
                    raise ValueError("OPENAI_API_KEY is required for embeddings")

                self.client = AsyncOpenAI(
                    api_key=api_key,
                    timeout=30.0,
                    max_retries=0  # Retry через tenacity
                )
                logger.info("✅ OpenAI AsyncClient initialized for embeddings")
            except Exception as e:
                logger.error(f"❌ Failed to initialize OpenAI client: {e}")
                self.client = None
        else:
            logger.warning("⚠️ OpenAI client not available - embeddings will use mock")

    async def create_embedding(
        self,
        text: str,
        model: str = "text-embedding-3-small",
        dimensions: int = 1536
    ) -> Optional[List[float]]:
        """
        Создание embedding через OpenAI API с кешем и retry

        Args:
            text: Текст для векторизации
            model: Модель OpenAI
            dimensions: Размерность вектора

        Returns:
            List[float] или None при ошибке
        """
        # Валидация
        if not text or not text.strip():
            logger.warning("⚠️ Empty text provided for embedding, skipping")
            return None

        # Ограничение длины (OpenAI limit: ~32K characters)
        if len(text) > 30000:
            logger.warning(f"⚠️ Text too long ({len(text)} chars), truncating to 30000")
            text = text[:30000]

        # Проверяем кэш
        cached = self._get_cached(text, dimensions)
        if cached:
            return cached

        # Если OpenAI недоступен — mock
        if not self.client:
            logger.warning("⚠️ OpenAI client not available, using mock embedding")
            return await self._create_mock(text, dimensions)

        # Вызываем API с retry
        try:
            embedding = await self._call_with_retry(text, model, dimensions)
            if embedding:
                self._save_to_cache(text, embedding, dimensions)
            return embedding

        except Exception as e:
            logger.error(f"❌ Failed to create embedding after all retries: {e}")
            self.stats["api_calls_failed"] += 1
            logger.warning("⚠️ Falling back to mock embedding due to API failure")
            return await self._create_mock(text, dimensions)

    # === Cache ===

    def _get_cache_key(self, text: str, dimensions: int) -> str:
        """Ключ кэша учитывает dimensions (один текст может иметь разные векторы)"""
        combined = f"{text}_{dimensions}"
        return hashlib.sha256(combined.encode('utf-8')).hexdigest()

    def _get_cached(self, text: str, dimensions: int) -> Optional[List[float]]:
        """Получить embedding из кэша если есть и не протух"""
        cache_key = self._get_cache_key(text, dimensions)

        if cache_key in self._cache:
            cached = self._cache[cache_key]
            hours_passed = (datetime.now() - cached["created_at"]).total_seconds() / 3600
            if hours_passed < self._cache_ttl_hours:
                self.stats["cache_hits"] += 1
                logger.debug(f"✅ Cache hit (dimensions={dimensions}, hash: {cache_key[:8]}...)")
                return cached["embedding"]
            else:
                del self._cache[cache_key]

        self.stats["cache_misses"] += 1
        return None

    def _save_to_cache(self, text: str, embedding: List[float], dimensions: int):
        """Сохранить embedding в кэш"""
        cache_key = self._get_cache_key(text, dimensions)
        self._cache[cache_key] = {
            "embedding": embedding,
            "created_at": datetime.now()
        }

    # === API calls ===

    async def _call_with_retry(
        self, text: str, model: str, dimensions: int
    ) -> Optional[List[float]]:
        """Вызов API с retry через tenacity"""

        if not TENACITY_AVAILABLE:
            return await self._call_api(text, model, dimensions)

        @retry(
            stop=stop_after_attempt(3),
            wait=wait_exponential(multiplier=1, min=1, max=10),
            retry=retry_if_exception_type((RateLimitError, APIError, APITimeoutError, APIConnectionError)),
            before_sleep=before_sleep_log(logger, logging.WARNING),
            reraise=True
        )
        async def _retry_wrapper():
            return await self._call_api(text, model, dimensions)

        try:
            return await _retry_wrapper()
        except Exception as e:
            logger.error(f"❌ All retry attempts exhausted: {e}")
            return None

    async def _call_api(
        self, text: str, model: str, dimensions: int
    ) -> Optional[List[float]]:
        """Прямой вызов OpenAI Embeddings API"""

        start_time = datetime.now()

        try:
            response = await self.client.embeddings.create(
                model=model, input=text, dimensions=dimensions
            )
            embedding = response.data[0].embedding

            # Метрики
            elapsed_ms = (datetime.now() - start_time).total_seconds() * 1000
            estimated_tokens = len(text) // 4
            cost_per_1k = self._cost_config.get(model, 0.00002)
            cost = (estimated_tokens / 1000) * cost_per_1k

            self.stats["api_calls_success"] += 1
            self.stats["total_cost"] += cost
            self.stats["total_tokens_used"] += estimated_tokens

            total_calls = self.stats["api_calls_success"]
            current_avg = self.stats["avg_creation_time_ms"]
            self.stats["avg_creation_time_ms"] = (
                (current_avg * (total_calls - 1) + elapsed_ms) / total_calls
            )

            logger.info(
                f"✅ OpenAI embedding: {dimensions}D, "
                f"{elapsed_ms:.0f}ms, ~{estimated_tokens} tokens, ${cost:.6f}"
            )
            return embedding

        except (RateLimitError, APITimeoutError, APIConnectionError, APIError):
            raise  # Для retry

        except Exception as e:
            logger.error(f"❌ Unexpected error calling OpenAI API: {e}")
            self.stats["api_calls_failed"] += 1
            return None

    async def _create_mock(self, text: str, dimensions: int) -> List[float]:
        """Mock embedding (детерминированный, для fallback)"""
        await asyncio.sleep(0.05)
        seed = hash(text) % (2**32)
        np.random.seed(seed)
        return np.random.random(dimensions).tolist()
