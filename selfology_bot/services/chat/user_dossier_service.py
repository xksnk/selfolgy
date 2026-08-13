"""
UserDossierService - AI-генерация резюме личности пользователя.

Принцип: Вместо загрузки ВСЕХ 72 целей и 62 барьеров в каждый промпт,
создаём AI-резюме (досье) которое обновляется после новых ответов.

Архитектура из исследований:
- Досье: 500-1000 токенов вместо 10K+
- Кэшируется в Redis (1 час TTL)
- Обновляется после 5 новых ответов

Структура модуля (mixins):
- DossierBuilderMixin (dossier_builder.py) - генерация досье из данных
- DossierCacheMixin (dossier_cache.py) - кэширование Redis + memory
- UserDossierService - композиция + публичный API
"""

import logging
from typing import Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime

from .dossier_builder import DossierBuilderMixin
from .dossier_cache import DossierCacheMixin

logger = logging.getLogger(__name__)


@dataclass
class UserDossier:
    """
    AI-сгенерированное досье пользователя.

    Содержит:
    - who: Кто пользователь (2 предложения)
    - top_goals: Топ-3 цели с объяснением
    - top_barriers: Топ-3 барьера с гипотезой причин
    - patterns: Паттерны из ответов
    - contradictions: Противоречия (цели vs барьеры)
    - hypothesis: Психологическая динамика
    - style_hints: Как общаться (на основе Big Five)
    """
    user_id: int

    # Основное резюме
    who: str = ""                           # Кто: "Журналист 30+, ведёт блоги..."
    top_goals: List[str] = field(default_factory=list)      # Топ-3 цели
    top_barriers: List[str] = field(default_factory=list)   # Топ-3 барьера
    patterns: List[str] = field(default_factory=list)       # Паттерны
    contradictions: List[str] = field(default_factory=list) # Противоречия
    hypothesis: str = ""                    # Психологическая гипотеза

    # Стиль общения (из Big Five)
    style_hints: Dict[str, str] = field(default_factory=dict)

    # Метаданные
    generated_at: Optional[datetime] = None
    answers_count_at_generation: int = 0
    raw_data_hash: str = ""                 # Хэш данных для инвалидации

    def to_prompt_context(self) -> str:
        """
        Сформировать контекст для AI промпта.

        ~500-700 токенов вместо 10K+ при загрузке всех данных.
        """
        sections = []

        # 1. Кто
        if self.who:
            sections.append(f"КТО: {self.who}")

        # 2. Цели
        if self.top_goals:
            goals_text = "\n".join([f"\u2022 {g}" for g in self.top_goals[:3]])
            sections.append(f"ГЛАВНЫЕ ЦЕЛИ:\n{goals_text}")

        # 3. Барьеры
        if self.top_barriers:
            barriers_text = "\n".join([f"\u2022 {b}" for b in self.top_barriers[:3]])
            sections.append(f"ГЛАВНЫЕ БАРЬЕРЫ:\n{barriers_text}")

        # 4. Паттерны
        if self.patterns:
            patterns_text = "\n".join([f"\u2022 {p}" for p in self.patterns[:3]])
            sections.append(f"ПАТТЕРНЫ:\n{patterns_text}")

        # 5. Противоречия
        if self.contradictions:
            contradictions_text = "\n".join([f"\u2022 {c}" for c in self.contradictions[:2]])
            sections.append(f"ПРОТИВОРЕЧИЯ:\n{contradictions_text}")

        # 6. Гипотеза
        if self.hypothesis:
            sections.append(f"ПСИХОЛОГИЧЕСКАЯ ДИНАМИКА:\n{self.hypothesis}")

        # 7. Стиль общения
        if self.style_hints:
            style_text = ", ".join([f"{k}: {v}" for k, v in self.style_hints.items()])
            sections.append(f"КАК ОБЩАТЬСЯ: {style_text}")

        return "\n\n".join(sections) if sections else "Досье ещё не сгенерировано."


class UserDossierService(DossierBuilderMixin, DossierCacheMixin):
    """
    Сервис генерации и управления досье пользователей.

    Принципы:
    1. Генерируем AI-резюме вместо загрузки всех данных
    2. Кэшируем в Redis (1 час)
    3. Обновляем после 5 новых ответов
    4. Инвалидируем при изменении данных (по хэшу)
    """

    # Промпт для генерации досье
    DOSSIER_PROMPT = """Проанализируй данные о пользователе и создай психологическое досье.

ДАННЫЕ О ПОЛЬЗОВАТЕЛЕ:

ЦЕЛИ ({goals_count} всего):
{goals}

БАРЬЕРЫ ({barriers_count} всего):
{barriers}

ЦЕННОСТИ ({values_count} всего):
{values}

ИДЕНТИЧНОСТЬ:
{identity}

ТЕКУЩЕЕ СОСТОЯНИЕ:
{current_state}

ПОСЛЕДНИЕ ОТВЕТЫ:
{recent_answers}

BIG FIVE ПРОФИЛЬ:
{big_five}

---

ФОРМАТ ДОСЬЕ (строго соблюдай!):

WHO: [Кто этот человек: профессия, возраст, ситуация - 2 предложения]

TOP_GOALS:
1. [Главная цель с объяснением почему важна]
2. [Вторая цель]
3. [Третья цель]

TOP_BARRIERS:
1. [Главный барьер с гипотезой о причине]
2. [Второй барьер]
3. [Третий барьер]

PATTERNS:
1. [Паттерн который повторяется в ответах]
2. [Ещё паттерн]
3. [Ещё паттерн]

CONTRADICTIONS:
1. [Противоречие: цель X vs барьер Y]
2. [Ещё противоречие]

HYPOTHESIS: [Психологическая динамика одним абзацем - что движет этим человеком, какой внутренний конфликт]

---

ПРАВИЛА:
- Используй КОНКРЕТИКУ из данных (цитаты!)
- НЕ выдумывай то, чего нет в данных
- Будь кратким и точным
- Фокусируйся на психологически значимом"""

    def __init__(self, db_pool=None, redis_client=None, ai_client=None):
        """
        Args:
            db_pool: AsyncPG pool для загрузки данных
            redis_client: Redis для кэширования досье
            ai_client: AI клиент для генерации (Claude/GPT-4o)
        """
        self.db_pool = db_pool
        self.redis_client = redis_client
        self.ai_client = ai_client

        # In-memory cache (fallback если нет Redis)
        self._cache: Dict[int, UserDossier] = {}

        # Настройки
        self.cache_ttl = 3600  # 1 час
        self.update_threshold = 1  # Обновлять после каждого нового ответа

        logger.info("UserDossierService initialized")

    async def get_dossier(self, user_id: int, force_regenerate: bool = False) -> UserDossier:
        """
        Получить досье пользователя.

        1. Проверяем кэш (Redis/memory)
        2. Проверяем нужно ли обновить (по хэшу данных)
        3. Генерируем если нужно

        Args:
            user_id: ID пользователя
            force_regenerate: Принудительно перегенерировать

        Returns:
            UserDossier с AI-резюме
        """
        # 1. Пробуем из кэша
        if not force_regenerate:
            cached = await self._get_cached_dossier(user_id)
            if cached:
                # Проверяем актуальность
                if await self._is_dossier_valid(user_id, cached):
                    logger.debug(f"Using cached dossier for user {user_id}")
                    return cached
                else:
                    logger.info(f"Dossier outdated for user {user_id}, regenerating...")

        # 2. Генерируем новое досье
        dossier = await self._generate_dossier(user_id)

        # 3. Кэшируем
        await self._cache_dossier(user_id, dossier)

        return dossier
