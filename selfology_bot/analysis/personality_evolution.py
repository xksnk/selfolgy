"""
Personality Evolution - Стратегии обновления векторов личности

Извлечено из embedding_creator.py.
Управляет дельтами личности, breakthrough моментами, стратегиями слияния.
"""

import logging
from typing import Dict, Any, Optional, List
from datetime import datetime
import numpy as np

logger = logging.getLogger(__name__)


class PersonalityEvolutionManager:
    """
    Управление эволюцией векторов личности.

    Зависимости:
    - config: AnalysisConfig (BIG_FIVE_TRAITS)
    - store_fn: async callable для сохранения в Qdrant
    """

    def __init__(self, config, store_fn):
        """
        Args:
            config: AnalysisConfig с BIG_FIVE_TRAITS
            store_fn: async fn(collection, point_id, vector, payload) -> bool
        """
        self.config = config
        self._store_vector = store_fn

    async def update_existing_vectors(
        self,
        user_id: int,
        embeddings: Dict[str, List[float]],
        analysis_result: Dict[str, Any],
        get_profile_fn
    ) -> bool:
        """
        Обновление существующих векторов с сохранением истории

        Args:
            user_id: ID пользователя
            embeddings: Созданные векторы по уровням
            analysis_result: Результаты анализа
            get_profile_fn: async fn(user_id) -> Optional[Dict] для получения текущего профиля
        """

        try:
            logger.info(f"🔄 Updating existing vectors for user {user_id}")

            # 1. Получаем текущий профиль
            current_profile = await get_profile_fn(user_id)

            # 2. Вычисляем дельту изменений
            if current_profile:
                delta = self.calculate_delta(current_profile, analysis_result)
                logger.info(f"📊 Personality delta magnitude: {delta.get('magnitude', 0):.3f}")
            else:
                delta = {"magnitude": 1.0, "significant_changes": [], "first_profile": True}

            # 3. Определяем стратегию
            if delta["magnitude"] > 0.3:
                await self._save_breakthrough(user_id, current_profile, analysis_result, embeddings)
                strategy = "breakthrough_merge"
            elif delta["magnitude"] > 0.1:
                strategy = "adaptive_merge"
            else:
                strategy = "weighted_average"

            # 4. Применяем стратегию
            return await self._apply_strategy(
                user_id, embeddings, analysis_result, current_profile, strategy, delta
            )

        except Exception as e:
            logger.error(f"❌ Error updating vectors for user {user_id}: {e}")
            return False

    def calculate_delta(self, current_profile: Dict, new_analysis: Dict) -> Dict[str, Any]:
        """Вычисление изменений в личности (евклидово расстояние Big Five)"""

        try:
            current_traits = current_profile.get("traits", {}).get("big_five", {})
            new_traits = new_analysis.get("personality_traits", {}).get("big_five", {})

            if not current_traits or not new_traits:
                return {"magnitude": 1.0, "first_profile": True}

            trait_differences = []
            significant_changes = []

            for trait in self.config.BIG_FIVE_TRAITS:
                old_raw = current_traits.get(trait, 0.5)
                new_raw = new_traits.get(trait, 0.5)

                # Извлекаем score если это dict
                old_value = old_raw.get("score", 0.5) if isinstance(old_raw, dict) else old_raw
                new_value = new_raw.get("score", 0.5) if isinstance(new_raw, dict) else new_raw

                diff = abs(new_value - old_value)
                trait_differences.append(diff)

                if diff > 0.1:
                    direction = "увеличение" if new_value > old_value else "снижение"
                    significant_changes.append({
                        "trait": trait,
                        "change": diff,
                        "direction": direction,
                        "old_value": old_value,
                        "new_value": new_value
                    })

            magnitude = float(np.sqrt(sum(d**2 for d in trait_differences)) / len(trait_differences))

            return {
                "magnitude": magnitude,
                "significant_changes": significant_changes,
                "trait_differences": [float(d) for d in trait_differences],
                "is_breakthrough": magnitude > 0.3,
                "is_evolution": 0.1 < magnitude <= 0.3,
                "is_minor_update": magnitude <= 0.1
            }

        except Exception as e:
            logger.error(f"❌ Error calculating personality delta: {e}")
            return {"magnitude": 0.0, "error": str(e)}

    async def _save_breakthrough(
        self,
        user_id: int,
        current_profile: Optional[Dict],
        analysis_result: Dict[str, Any],
        embeddings: Dict[str, List[float]]
    ) -> bool:
        """Сохранить момент прорыва в personality_evolution"""
        try:
            logger.info(f"🌟 Saving breakthrough moment for user {user_id}")

            breakthrough_id = int(datetime.now().timestamp() * 1000)
            vector_to_save = embeddings.get("standard")

            if not vector_to_save:
                logger.warning("⚠️ No standard (1536D) vector - cannot save breakthrough")
                return False

            payload = {
                "user_id": user_id,
                "created_at": datetime.now().isoformat(),
                "snapshot_id": breakthrough_id,
                "vector_type": "breakthrough_snapshot",
                "is_milestone": True,
                "breakthrough_info": {
                    "magnitude": analysis_result.get("personality_traits", {}).get("magnitude", 0.3),
                    "significant_changes": analysis_result.get("personality_traits", {}).get("significant_changes", []),
                    "trigger_question": analysis_result.get("processing_metadata", {}).get("question_number"),
                    "trigger_domain": analysis_result.get("processing_metadata", {}).get("question_domain")
                },
                "personality_snapshot": {
                    "big_five": analysis_result.get("personality_traits", {}).get("big_five", {}),
                    "dynamic_traits": analysis_result.get("personality_traits", {}).get("dynamic_traits", {}),
                    "narrative": analysis_result.get("personality_summary", {}).get("narrative", "")
                },
                "previous_state": current_profile.get("traits", {}).get("big_five", {}) if current_profile else None
            }

            success = await self._store_vector(
                collection="personality_evolution",
                point_id=breakthrough_id,
                vector=vector_to_save,
                payload=payload
            )

            if success:
                logger.info(f"✅ Breakthrough moment saved with ID {breakthrough_id}")
            return success

        except Exception as e:
            logger.error(f"❌ Error saving breakthrough for user {user_id}: {e}")
            return False

    async def _apply_strategy(
        self,
        user_id: int,
        embeddings: Dict[str, List[float]],
        analysis_result: Dict[str, Any],
        current_profile: Optional[Dict],
        strategy: str,
        delta: Dict[str, Any]
    ) -> bool:
        """Применение стратегии обновления"""

        try:
            if strategy == "weighted_average" and current_profile and "standard" in embeddings:
                old_vector = current_profile.get("vector", [])
                new_vector = embeddings["standard"]
                if len(old_vector) == len(new_vector):
                    embeddings["standard"] = [
                        0.8 * old + 0.2 * new
                        for old, new in zip(old_vector, new_vector)
                    ]
                    logger.info("🔄 Applied weighted average update")

            elif strategy == "adaptive_merge":
                confidence = analysis_result["quality_metadata"]["overall_reliability"]
                merge_weight = min(0.5, confidence * 0.6)
                logger.info(f"🎯 Applied adaptive merge with weight {merge_weight:.2f}")

            elif strategy == "breakthrough_merge":
                logger.info("🌟 Applied breakthrough merge - milestone saved")

            return await self._save_updated(
                user_id, embeddings, analysis_result,
                datetime.now().isoformat(), strategy, delta
            )

        except Exception as e:
            logger.error(f"❌ Error applying update strategy {strategy}: {e}")
            return False

    async def _save_updated(
        self,
        user_id: int,
        embeddings: Dict[str, List[float]],
        analysis_result: Dict[str, Any],
        timestamp: str,
        strategy: str,
        delta: Dict[str, Any]
    ) -> bool:
        """Сохранение обновленных векторов в Qdrant"""

        try:
            # Indexed Big Five для payload filtering
            big_five_raw = analysis_result.get("personality_traits", {}).get("big_five", {})
            indexed_big_five = {}
            for trait_name in ["openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism"]:
                val = big_five_raw.get(trait_name, 0.5)
                indexed_big_five[trait_name] = val.get("score", 0.5) if isinstance(val, dict) else val

            base_payload = {
                "user_id": user_id,
                "updated_at": timestamp,
                "update_strategy": strategy,
                "personality_delta": delta,
                "analysis_version": "2.0",
                "traits": analysis_result["personality_traits"],
                "summary": analysis_result["personality_summary"],
                "quality_score": analysis_result["quality_metadata"]["overall_reliability"],
                **indexed_big_five,  # Отдельные числовые поля для payload filtering
            }

            updates = []

            if "standard" in embeddings:
                updates.append(await self._store_vector(
                    collection="personality_profiles",
                    point_id=user_id,
                    vector=embeddings["standard"],
                    payload={**base_payload, "vector_type": "current_profile"}
                ))

            if "quick" in embeddings:
                updates.append(await self._store_vector(
                    collection="quick_match",
                    point_id=user_id,
                    vector=embeddings["quick"],
                    payload={
                        **base_payload,
                        "vector_type": "quick_search",
                        "primary_domain": analysis_result.get("processing_metadata", {}).get("question_domain", "unknown")
                    }
                ))

            if "standard" in embeddings:
                evolution_id = int(datetime.now().timestamp() * 1000)
                updates.append(await self._store_vector(
                    collection="personality_evolution",
                    point_id=evolution_id,
                    vector=embeddings["standard"],
                    payload={
                        **base_payload,
                        "user_id": user_id,
                        "snapshot_id": evolution_id,
                        "vector_type": "evolution_point",
                        "delta_magnitude": delta["magnitude"],
                        "significant_changes": delta["significant_changes"]
                    }
                ))

            return all(updates)

        except Exception as e:
            logger.error(f"❌ Error saving updated vectors: {e}")
            return False
