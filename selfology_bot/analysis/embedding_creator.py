"""
Embedding Creator - Создание и управление векторами личности в Qdrant

Архитектура (composition):
- EmbeddingApiClient — OpenAI Embeddings API + кеш + retry
- PersonalityEvolutionManager — стратегии обновления и breakthrough
- EmbeddingCreator — оркестратор + Qdrant хранение
"""

import logging
import json
import os
from typing import Dict, Any, List, Optional
from datetime import datetime

# Qdrant
try:
    from qdrant_client import QdrantClient
    from qdrant_client.http.models import Distance, VectorParams, PointStruct
    QDRANT_AVAILABLE = True
except ImportError:
    QDRANT_AVAILABLE = False

from .analysis_config import AnalysisConfig
from .embedding_api import EmbeddingApiClient
from .personality_evolution import PersonalityEvolutionManager

logger = logging.getLogger(__name__)

class EmbeddingCreator:
    """
    Создание и управление векторами личности в Qdrant

    Многоуровневая архитектура:
    - Full personality (3072D) - максимальная точность
    - Standard profile (1536D) - ежедневные операции
    - Quick match (512D) - быстрый поиск
    - Domain facets (256D × 5) - аспектные векторы
    """

    def __init__(self):
        """Инициализация creator с composition"""

        self.config = AnalysisConfig()

        # OpenAI API клиент (кеш + retry)
        self.api = EmbeddingApiClient()

        # Qdrant клиент
        self.qdrant_client = None
        if QDRANT_AVAILABLE:
            try:
                qdrant_url = os.getenv("QDRANT_URL", "http://localhost:6333")
                if "qdrant:6333" in qdrant_url:
                    qdrant_url = "http://localhost:6333"
                self.qdrant_client = QdrantClient(url=qdrant_url)
                logger.info(f"📈 Connected to Qdrant at {qdrant_url}")
            except Exception as e:
                logger.error(f"❌ Failed to connect to Qdrant: {e}")
                self.qdrant_client = None

        # Менеджер эволюции личности (стратегии обновления)
        self.evolution = PersonalityEvolutionManager(
            config=self.config,
            store_fn=self._store_vector_in_qdrant
        )

        # Статистика
        self.embedding_stats = {
            "vectors_created": 0,
            "vectors_updated": 0,
        }

        logger.info("📈 EmbeddingCreator initialized")

    async def create_personality_vector(
        self,
        user_id: int,
        analysis_result: Dict[str, Any],
        is_update: bool = False
    ) -> bool:
        """
        Создать/обновить векторы личности пользователя

        Args:
            user_id: ID пользователя
            analysis_result: Результат полного анализа ответа
            is_update: True если это обновление существующего профиля

        Returns:
            True если векторы успешно созданы/обновлены
        """

        try:
            logger.info(f"📈 Creating personality vectors for user {user_id}")

            # 1. Генерируем personality summary для vectorization
            summary_data = analysis_result.get("personality_summary", {})

            if not summary_data:
                logger.error(f"❌ No personality summary in analysis result for user {user_id}")
                logger.error(f"📋 Available keys in analysis_result: {list(analysis_result.keys())}")
                logger.error(f"🔍 analysis_result structure: {json.dumps({k: type(v).__name__ for k, v in analysis_result.items()}, indent=2)}")
                return False

            # 2. Создаем embeddings разных уровней (с context-aware prefix)
            embeddings = await self._create_multi_level_embeddings(summary_data, user_id, analysis_result)

            if not embeddings:
                logger.error(f"❌ Failed to create embeddings for user {user_id}")
                return False

            # 3. Определяем стратегию обновления
            if is_update:
                success = await self._update_existing_vectors(user_id, embeddings, analysis_result)
            else:
                success = await self._create_new_vectors(user_id, embeddings, analysis_result)

            if success:
                self.embedding_stats["vectors_created" if not is_update else "vectors_updated"] += 1
                logger.info(f"✅ Personality vectors {'updated' if is_update else 'created'} for user {user_id}")

            return success

        except Exception as e:
            logger.error(f"❌ Error creating personality vector for user {user_id}: {e}")
            return False

    async def _create_multi_level_embeddings(
        self,
        summary_data: Dict[str, str],
        user_id: int,
        analysis_result: Optional[Dict[str, Any]] = None
    ) -> Optional[Dict[str, Any]]:
        """Создание embeddings разных уровней детализации"""

        try:
            embeddings = {}

            # Context-aware prefix для эмбеддингов (RAG best practice)
            prefix = self._build_embedding_prefix(summary_data, analysis_result)

            # 1. Standard (1536D) — основной профиль
            if "narrative" in summary_data:
                text = f"{prefix}\n{summary_data['narrative']}" if prefix else summary_data["narrative"]
                emb = await self.api.create_embedding(
                    text, model="text-embedding-3-small", dimensions=1536
                )
                if emb:
                    embeddings["standard"] = emb

            # 2. Quick match (512D) — быстрый поиск
            if "nano" in summary_data:
                text = summary_data.get("embedding_prompt", summary_data["nano"])
                if prefix:
                    text = f"{prefix} {text}"
                emb = await self.api.create_embedding(
                    text, model="text-embedding-3-small", dimensions=512
                )
                if emb:
                    embeddings["quick"] = emb

            # 3. Full (3072D) — только для важных моментов
            if self._should_create_full_embedding(user_id, summary_data):
                text = summary_data["narrative"] + " " + summary_data.get("structured", "")
                if prefix:
                    text = f"{prefix}\n{text}"
                emb = await self.api.create_embedding(
                    text, model="text-embedding-3-large", dimensions=3072
                )
                if emb:
                    embeddings["full"] = emb

            logger.info(f"📊 Created {len(embeddings)} embedding levels (prefix: {'yes' if prefix else 'no'})")
            return embeddings if embeddings else None

        except Exception as e:
            logger.error(f"❌ Error creating multi-level embeddings: {e}")
            return None

    def _build_embedding_prefix(
        self,
        summary_data: Dict[str, str],
        analysis_result: Optional[Dict[str, Any]] = None
    ) -> str:
        """Структурированный префикс для context-aware эмбеддингов"""

        if not analysis_result:
            return ""

        parts = []

        # Big Five scores как компактный префикс
        traits = analysis_result.get("personality_traits", {}).get("big_five", {})
        if traits:
            scores = []
            for k, v in traits.items():
                val = v.get("score", v) if isinstance(v, dict) else v
                if isinstance(val, (int, float)):
                    scores.append(f"{k[:3].upper()}={val:.2f}")
            if scores:
                parts.append(f"[BIG5: {' '.join(scores)}]")

        # Домен вопроса
        domain = analysis_result.get("processing_metadata", {}).get("question_domain", "")
        if domain and domain != "unknown":
            parts.append(f"[DOMAIN: {domain}]")

        return " ".join(parts)

    # === OpenAI API → EmbeddingApiClient (embedding_api.py) ===

    def _should_create_full_embedding(self, user_id: int, summary_data: Dict[str, str]) -> bool:
        """Определить нужен ли full embedding (3072D)"""

        # Full embedding для:
        return any([
            "breakthrough" in summary_data.get("structured", ""),
            "deep_dive" in summary_data.get("narrative", ""),
            user_id % 10 == 0,  # Каждый 10й пользователь для тестирования
            len(summary_data.get("narrative", "")) > 500  # Длинный профиль
        ])

    async def _create_new_vectors(
        self,
        user_id: int,
        embeddings: Dict[str, List[float]],
        analysis_result: Dict[str, Any]
    ) -> bool:
        """Создание новых векторов для пользователя"""

        try:
            current_time = datetime.now().isoformat()

            # Извлекаем Big Five как отдельные числовые поля для payload filtering
            big_five_raw = analysis_result.get("personality_traits", {}).get("big_five", {})
            indexed_big_five = {}
            for trait_name in ["openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism"]:
                val = big_five_raw.get(trait_name, 0.5)
                indexed_big_five[trait_name] = val.get("score", 0.5) if isinstance(val, dict) else val

            # Метаданные для всех векторов (Big Five как indexed fields для гибридного поиска)
            base_payload = {
                "user_id": user_id,
                "created_at": current_time,
                "analysis_version": "2.0",
                "traits": analysis_result["personality_traits"],
                "processing_metadata": analysis_result["processing_metadata"],
                "quality_score": analysis_result["quality_metadata"]["overall_reliability"],
                **indexed_big_five,  # Отдельные числовые поля для payload filtering
            }

            # 1. Standard profile в основной коллекции
            if "standard" in embeddings:
                await self._store_vector_in_qdrant(
                    collection="personality_profiles",
                    point_id=user_id,
                    vector=embeddings["standard"],
                    payload={
                        **base_payload,
                        "personality_summary": analysis_result["personality_summary"],
                        "vector_type": "standard_profile",
                        "last_updated": current_time
                    }
                )

            # 2. Quick match для быстрого поиска
            if "quick" in embeddings:
                await self._store_vector_in_qdrant(
                    collection="quick_match",
                    point_id=user_id,
                    vector=embeddings["quick"],
                    payload={
                        **base_payload,
                        "nano_summary": analysis_result["personality_summary"]["nano"],
                        "vector_type": "quick_match",
                        "archetype": self._extract_archetype(analysis_result)
                    }
                )

            # 3. Full embedding для истории (если создан)
            if "full" in embeddings:
                # ID должен быть integer или UUID - используем timestamp как уникальный ID
                evolution_id = int(datetime.now().timestamp() * 1000)  # milliseconds
                await self._store_vector_in_qdrant(
                    collection="personality_evolution",
                    point_id=evolution_id,
                    vector=embeddings["full"],
                    payload={
                        **base_payload,
                        "user_id": user_id,  # Важно! ID пользователя для фильтрации
                        "snapshot_id": evolution_id,
                        "full_narrative": analysis_result["personality_summary"]["narrative"],
                        "vector_type": "evolution_snapshot",
                        "is_milestone": analysis_result["processing_metadata"].get("special_situation") == "breakthrough"
                    }
                )

            return True

        except Exception as e:
            logger.error(f"❌ Error creating new vectors for user {user_id}: {e}")
            return False

    async def _update_existing_vectors(
        self,
        user_id: int,
        embeddings: Dict[str, List[float]],
        analysis_result: Dict[str, Any]
    ) -> bool:
        """Делегирует в PersonalityEvolutionManager"""
        return await self.evolution.update_existing_vectors(
            user_id, embeddings, analysis_result,
            get_profile_fn=self._get_current_profile
        )

    # === Evolution methods → PersonalityEvolutionManager (personality_evolution.py) ===

    async def _store_vector_in_qdrant(
        self,
        collection: str,
        point_id: Any,
        vector: List[float],
        payload: Dict[str, Any]
    ) -> bool:
        """
        Сохранение вектора в Qdrant коллекции
        """

        try:
            if not self.qdrant_client:
                logger.error(f"❌ Qdrant client not available - cannot store vector")
                return False

            # Реальное сохранение в Qdrant
            self.qdrant_client.upsert(
                collection_name=collection,
                points=[
                    PointStruct(
                        id=point_id,
                        vector=vector,
                        payload=payload
                    )
                ]
            )

            logger.info(f"💾 Vector stored in {collection} (ID: {point_id}, dims: {len(vector)})")
            return True

        except Exception as e:
            logger.error(f"❌ Error storing vector in {collection}: {e}")
            return False

    async def _get_current_profile(self, user_id: int) -> Optional[Dict[str, Any]]:
        """Получение текущего профиля пользователя из Qdrant"""

        if not self.qdrant_client:
            return None

        try:
            from qdrant_client.http import models

            results = self.qdrant_client.scroll(
                collection_name="personality_profiles",
                scroll_filter=models.Filter(
                    must=[models.FieldCondition(
                        key="user_id",
                        match=models.MatchValue(value=user_id)
                    )]
                ),
                limit=1,
                with_vectors=True,
                with_payload=True
            )
            points, _ = results

            if points:
                point = points[0]
                profile = {
                    "vector": point.vector,
                    "traits": point.payload.get("traits", {}),
                    **point.payload
                }
                logger.info(f"📊 Loaded existing profile for user {user_id} from Qdrant")
                return profile

            return None

        except Exception as e:
            logger.warning(f"⚠️ Не удалось получить профиль user {user_id}: {e}")
            return None

    async def search_similar_personalities(
        self,
        user_id: int,
        limit: int = 10,
        similarity_threshold: float = 0.7
    ) -> List[Dict[str, Any]]:
        """
        Поиск похожих личностей

        Args:
            user_id: ID пользователя для поиска похожих
            limit: Максимальное количество результатов
            similarity_threshold: Минимальный порог схожести

        Returns:
            Список похожих пользователей с объяснением схожести
        """

        try:
            # Получаем профиль пользователя
            user_profile = await self._get_current_profile(user_id)

            if not user_profile:
                logger.warning(f"⚠️ No profile found for user {user_id}")
                return []

            # MOCK для разработки
            # В реальной системе поиск через Qdrant:
            # search_result = await self.qdrant_client.search(
            #     collection_name="quick_match",
            #     query_vector=user_profile["vector"],
            #     limit=limit,
            #     score_threshold=similarity_threshold
            # )

            # Симуляция результатов поиска
            mock_results = [
                {
                    "user_id": f"user_{i}",
                    "similarity_score": 0.85 - i * 0.05,
                    "archetype": "Похожий Тип",
                    "shared_traits": ["openness", "creativity"],
                    "explanation": f"Схожесть в творческом подходе и открытости новому"
                }
                for i in range(min(3, limit))  # Мок 3 результата
            ]

            logger.info(f"🔍 Found {len(mock_results)} similar personalities for user {user_id}")
            return mock_results

        except Exception as e:
            logger.error(f"❌ Error searching similar personalities: {e}")
            return []

    async def setup_qdrant_collections(self) -> bool:
        """
        Создание коллекций Qdrant для многоуровневой архитектуры
        """

        if not self.qdrant_client:
            logger.error("❌ Qdrant client not initialized - cannot create collections")
            return False

        try:
            logger.info("🏗️ Setting up Qdrant collections...")

            # Конфигурация коллекций - используем имена из embedding_configs
            collections_config = [
                {
                    "name": "quick_match",  # self.embedding_configs["quick_match"]["collection"]
                    "size": 512,
                    "distance": Distance.COSINE,
                    "description": "Quick matching and filtering"
                },
                {
                    "name": "personality_profiles",  # self.embedding_configs["standard_personality"]["collection"]
                    "size": 1536,
                    "distance": Distance.COSINE,
                    "description": "Main personality profiles"
                },
                {
                    "name": "personality_evolution",
                    "size": 1536,  # Используем standard вектор для отслеживания эволюции
                    "distance": Distance.COSINE,
                    "description": "Personality evolution tracking and breakthrough moments"
                }
            ]

            created_count = 0
            for config in collections_config:
                try:
                    # Проверяем существование коллекции
                    existing_collections = self.qdrant_client.get_collections()
                    collection_names = [c.name for c in existing_collections.collections]

                    if config["name"] in collection_names:
                        logger.info(f"✅ Collection '{config['name']}' already exists")
                        created_count += 1
                        continue

                    # Создаем новую коллекцию
                    self.qdrant_client.create_collection(
                        collection_name=config["name"],
                        vectors_config=VectorParams(
                            size=config["size"],
                            distance=config["distance"]
                        )
                    )
                    logger.info(f"✅ Created collection '{config['name']}' ({config['description']})")
                    created_count += 1

                except Exception as e:
                    logger.error(f"❌ Failed to create collection '{config['name']}': {e}")
                    # НЕ подавляем ошибку - пробрасываем дальше
                    raise

            success = created_count == len(collections_config)
            if success:
                logger.info(f"🎉 Successfully initialized {created_count} Qdrant collections")
            else:
                logger.warning(f"⚠️ Only {created_count}/{len(collections_config)} collections created")

            return success

        except Exception as e:
            logger.error(f"❌ Error setting up Qdrant collections: {e}")
            return False

    def _extract_archetype(self, analysis_result: Dict[str, Any]) -> str:
        """Извлечение архетипа личности из анализа"""

        summary = analysis_result.get("personality_summary", {})
        structured = summary.get("structured", "")

        # Ищем архетип в структурированном профиле
        if "archetype" in structured:
            try:
                structured_data = json.loads(structured)
                return structured_data.get("archetype", "Неопределенный Тип")
            except (json.JSONDecodeError, ValueError):
                pass

        # Fallback из traits
        traits = analysis_result.get("personality_traits", {}).get("big_five", {})
        if traits:
            # Простое определение архетипа
            if traits.get("openness", 0) > 0.7:
                return "Творческий Исследователь"
            elif traits.get("conscientiousness", 0) > 0.7:
                return "Организованный Деятель"
            elif traits.get("extraversion", 0) > 0.7:
                return "Социальный Коммуникатор"
            elif traits.get("agreeableness", 0) > 0.7:
                return "Эмпатичный Помощник"
            else:
                return "Сбалансированная Личность"

        return "Развивающаяся Личность"

    async def get_embedding_stats(self) -> Dict[str, Any]:
        """Получить объединенную статистику"""

        api_stats = self.api.stats
        total_calls = api_stats["api_calls_success"] + api_stats["api_calls_failed"]

        return {
            **self.embedding_stats,
            **api_stats,
            "collections_status": await self._get_collections_status(),
            "cost_per_vector": (
                api_stats["total_cost"] / max(1, self.embedding_stats["vectors_created"])
            ),
            "efficiency_metrics": {
                "success_rate": (
                    api_stats["api_calls_success"] / max(1, total_calls)
                ) * 100,
                "cache_hit_rate": (
                    api_stats["cache_hits"] /
                    max(1, api_stats["cache_hits"] + api_stats["cache_misses"])
                ) * 100,
                "total_api_calls": total_calls
            }
        }

    async def _get_collections_status(self) -> Dict[str, Any]:
        """Получить статус коллекций Qdrant"""

        if not self.qdrant_client:
            return {"error": "Qdrant client not available"}

        from qdrant_client.http import models

        status = {}
        for name in ["personality_profiles", "quick_match", "personality_evolution"]:
            try:
                # scroll с пустым фильтром для проверки доступности
                points, _ = self.qdrant_client.scroll(
                    collection_name=name, limit=0, with_payload=False
                )
                status[name] = {"status": "available"}
            except Exception:
                status[name] = {"status": "not_found"}
        return status
