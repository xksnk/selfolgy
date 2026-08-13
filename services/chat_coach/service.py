"""
Модуль: service.py
Уровень: Организм (композиция всех sub-модулей)
Ответственность: ChatCoachService -- публичный API (start_chat_session, process_message, get_conversation_history)
"""
import asyncio
import time
import json
import sys
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import asyncpg

# Project root в path для импортов Phase 2 компонентов
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from data_access.user_dao import UserDAO
from data_access.vector_dao import VectorDAO
from data_access.coach_vector_dao import CoachVectorDAO
from services.message_embedding_service import MessageEmbeddingService
from core.config import get_config
from core.logging import chat_logger, LoggerMixin
from coach.components.enhanced_ai_router import EnhancedAIRouter
from coach.components.adaptive_communication_style import AdaptiveCommunicationStyle
from coach.components.deep_question_generator import DeepQuestionGenerator
from coach.components.micro_interventions import MicroInterventions
from coach.components.confidence_calculator import ConfidenceCalculator
from coach.components.vector_storytelling import VectorStorytelling
from selfology_bot.ai.clients import ai_client_manager
from services.message_analyzer import MessageAnalyzer

from .memory import MemoryManager, UserContext
from .context_builder import ContextBuilder
from .response_handler import ResponseHandler
from .dossier_adapter import DossierAIAdapter

# Досье: AI-синтез личности (переиспользуем готовый сервис)
from selfology_bot.services.chat.user_dossier_service import UserDossierService


@dataclass
class ChatResponse:
    """Ответ чат-сервиса"""
    success: bool
    message: str
    response_text: Optional[str] = None
    ai_model_used: Optional[str] = None
    processing_time: Optional[float] = None
    insights_detected: Optional[List[str]] = None
    personality_updates: Optional[Dict[str, float]] = None


class ChatCoachService(LoggerMixin):
    """
    Independent Chat Coach Service.
    Персонализированный AI-коуч с памятью, инсайтами, deep questions.
    Композиция sub-модулей: MemoryManager, ContextBuilder, ResponseHandler.
    """

    def __init__(self, db_pool: Optional[asyncpg.Pool] = None, redis_client=None):
        self.config = get_config()
        self.db_pool = db_pool
        self.user_dao = UserDAO(db_pool)

        # Qdrant graceful degradation -- бот работает без векторов
        try:
            self.vector_dao = VectorDAO()
            self.coach_vector_dao = CoachVectorDAO()
            self.logger.info("VectorDAO + CoachVectorDAO initialized")
        except Exception as e:
            self.vector_dao = None
            self.coach_vector_dao = None
            self.logger.warning(f"Qdrant unavailable, vectors disabled: {e}")

        # MessageEmbeddingService -- тоже graceful
        try:
            self.embedding_service = MessageEmbeddingService()
            self.logger.info("MessageEmbeddingService initialized (1536D OpenAI embeddings)")
        except Exception as e:
            self.embedding_service = None
            self.logger.warning(f"MessageEmbeddingService unavailable: {e}")

        # Phase 2-3 components
        self.enhanced_router = EnhancedAIRouter()
        self.adaptive_styler = AdaptiveCommunicationStyle()
        self.question_generator = DeepQuestionGenerator()
        self.micro_interventions = MicroInterventions()
        self.confidence_calc = ConfidenceCalculator()
        self.storyteller = VectorStorytelling()
        self.ai_client = ai_client_manager

        # Конфигурация сервиса
        self.chat_config = self.config.get_service_config("chat_coach")
        self.context_window = self.chat_config.get("context_window", 10)
        self.personality_weight = self.chat_config.get("personality_weight", 0.7)
        self.memory_retention_days = self.chat_config.get("memory_retention_days", 30)
        self.analyzer = MessageAnalyzer()
        self.redis_client = redis_client
        self.conversation_states = {}  # В production использовать Redis
        self._analysis_pipeline = None  # Lazy init для полного анализа чат-сообщений

        # Досье: structured personality summary (AI-генерация через Claude Sonnet)
        self.dossier_service = UserDossierService(
            db_pool=db_pool, redis_client=redis_client,
            ai_client=DossierAIAdapter(ai_client_manager),
        )

        # Композиция sub-модулей
        self.memory = MemoryManager(
            user_dao=self.user_dao, vector_dao=self.vector_dao,
            coach_vector_dao=self.coach_vector_dao, db_pool=self.db_pool,
            analyzer=self.analyzer, logger=self.logger, context_window=self.context_window,
            redis_client=self.redis_client,
        )
        self.context_builder = ContextBuilder(
            analyzer=self.analyzer, storyteller=self.storyteller,
            coach_vector_dao=self.coach_vector_dao, logger=self.logger,
        )
        self.response_handler = ResponseHandler(
            ai_client=self.ai_client, enhanced_router=self.enhanced_router,
            question_generator=self.question_generator, micro_interventions=self.micro_interventions,
            confidence_calc=self.confidence_calc, logger=self.logger,
        )
        self.logger.info("Chat Coach Service initialized")

    async def start_chat_session(self, user_id: str) -> ChatResponse:
        """Начать новую сессию чата для пользователя"""
        start_time = time.time()
        self.logger.log_service_call("start_chat_session", user_id)

        try:
            user_context = await self.memory.load_user_context(user_id)
            self.conversation_states[user_id] = {
                "session_start": datetime.now(timezone.utc), "message_count": 0,
                "current_topic": None, "conversation_energy": 0.5, "last_insight": None,
            }

            welcome_message = self.context_builder.generate_welcome_message(user_context)
            welcome_message_html = ResponseHandler.markdown_to_html(welcome_message)

            await self.user_dao.save_chat_message(
                user_id, welcome_message_html, "assistant",
                ai_model_used="personalized_template", response_time=time.time() - start_time,
            )

            processing_time = time.time() - start_time
            self.logger.log_service_result("start_chat_session", True, processing_time)

            return ChatResponse(
                success=True, message="Chat session started",
                response_text=welcome_message_html,
                ai_model_used="personalized_template", processing_time=processing_time,
            )
        except Exception as e:
            self.logger.log_error("CHAT_START_ERROR", f"Failed to start chat: {e}", user_id, e)
            return ChatResponse(success=False, message=f"Failed to start chat: {str(e)}")

    async def process_message(self, user_id: str, message: str) -> ChatResponse:
        """Обработать сообщение пользователя и сгенерировать персонализированный ответ"""
        start_time = time.time()
        self.logger.log_service_call("process_message", user_id, message_length=len(message))

        try:
            # Авто-инициализация состояния если start_chat_session не вызывался
            if user_id not in self.conversation_states:
                self.conversation_states[user_id] = {
                    "session_start": datetime.now(timezone.utc), "message_count": 0,
                    "current_topic": None, "conversation_energy": 0.5, "last_insight": None,
                }

            user_context = await self.memory.load_user_context(user_id)
            await self.user_dao.save_chat_message(user_id, message, "user")

            # Анализ сообщения
            insights_detected = self.analyzer.analyze_for_insights(message)
            message_analysis = self.analyzer.analyze_intent(message)

            # Enhanced AI Router: выбор модели
            message_context = {
                "message": message,
                "crisis_detected": any(w in message.lower() for w in ["кризис", "суицид", "не хочу жить"]),
                "existential_question": any(w in message.lower() for w in ["смысл жизни", "зачем", "кто я"]),
                "depth_level": "SHADOW" if len(message) > 200 else "CONSCIOUS",
                "breakthrough_magnitude": 0.0,
                "needs_action_plan": message_analysis.get("intent") == "advice_request",
                "emotional_support_needed": (
                    message_analysis.get("intent") == "emotional_sharing"
                    or message_analysis.get("emotional_intensity") == "high"
                ),
            }
            recommended_model = self.enhanced_router.route(message_context)

            # Построение обогащённого контекста
            context_enrichment, _ = await self.context_builder.build_context_enrichment(
                user_id, message, user_context, message_analysis,
            )

            # Загрузка досье (structured personality summary)
            dossier_context = None
            try:
                dossier = await self.dossier_service.get_dossier(int(user_id))
                if dossier and dossier.who:
                    dossier_context = dossier.to_prompt_context()
                    self.logger.info(f"Dossier loaded: who='{dossier.who[:50]}', goals={len(dossier.top_goals)}")
            except Exception as e:
                self.logger.warning(f"Dossier unavailable, using raw profile: {e}")

            # Генерация AI ответа (вопросы и интервенции — часть промпта, не пост-процессинг)
            response_text = await self.response_handler.generate_ai_response(
                message, user_context, message_analysis, context_enrichment,
                dossier_context=dossier_context,
            )
            final_response_html = ResponseHandler.markdown_to_html(response_text)

            # Сохранение инсайтов с confidence
            if insights_detected:
                await self.response_handler.process_insights_with_confidence(
                    insights_detected, user_context, self.user_dao, user_id,
                )

            # Полный анализ значимых сообщений через AnalysisPipeline (>50 символов)
            # Big Five delta сохраняется автоматически через trait_extractor в pipeline
            personality_updates = None
            if len(message) > 50 and self.db_pool:
                asyncio.create_task(self._run_full_analysis_on_chat(int(user_id), message))

            # Сохраняем ответ AI
            await self.user_dao.save_chat_message(
                user_id, final_response_html, "assistant", ai_model_used=recommended_model,
                insights={"detected_insights": len(insights_detected)},
                response_time=time.time() - start_time,
            )

            # Обновляем состояние разговора
            if user_id in self.conversation_states:
                self.conversation_states[user_id]["message_count"] += 1
                self.conversation_states[user_id]["last_interaction"] = datetime.now(timezone.utc)
                if insights_detected:
                    self.conversation_states[user_id]["last_insight"] = insights_detected[0]

            processing_time = time.time() - start_time
            self.logger.log_service_result("process_message", True, processing_time, insights_count=len(insights_detected))

            return ChatResponse(
                success=True, message="Message processed successfully",
                response_text=final_response_html, ai_model_used=recommended_model,
                processing_time=processing_time,
                insights_detected=[i["text"] for i in insights_detected],
                personality_updates=personality_updates,
            )
        except Exception as e:
            self.logger.log_error("MESSAGE_PROCESSING_ERROR", f"Failed to process message: {e}", user_id, e)
            return ChatResponse(success=False, message=f"Failed to process message: {str(e)}")

    async def _run_full_analysis_on_chat(self, user_id: int, message: str):
        """Полный AnalysisPipeline для чат-сообщений (фоновая задача).

        Тот же pipeline что и для онбординга:
        AnswerAnalyzer → PersonalityExtractor → EmbeddingCreator → cache invalidation.
        """
        try:
            from selfology_bot.services.onboarding.analysis_pipeline import AnalysisPipeline

            # Lazy init: создаём pipeline один раз
            if not self._analysis_pipeline:
                self._analysis_pipeline = AnalysisPipeline(self.db_pool)
                await self._analysis_pipeline.initialize()
                self.logger.info("AnalysisPipeline initialized for chat analysis")

            # Формируем question_data для чат-сообщения
            from datetime import datetime as dt
            chat_question_data = {
                "text": "Свободный разговор с AI-коучем",
                "id": f"chat_{user_id}_{int(dt.now().timestamp())}",
                "classification": {
                    "domain": "GENERAL",
                    "depth_level": "CONSCIOUS",
                    "energy_dynamic": "NEUTRAL",
                },
                "psychology": {
                    "complexity": 3,
                    "emotional_weight": 3,
                    "insight_potential": 4,
                    "trust_requirement": 2,
                    "safety_level": 4,
                },
                "block_metadata": {
                    "classification": {"domain": "GENERAL"},
                },
            }

            result = await self._analysis_pipeline.process_answer(
                user_id=user_id,
                question_data=chat_question_data,
                answer_text=message,
            )

            if result.success:
                self.logger.info(
                    f"Chat full analysis OK for user {user_id}: "
                    f"personality={result.personality_updated}, vectors={result.vectors_created}, "
                    f"time={result.processing_time_ms}ms"
                )
            else:
                self.logger.warning(f"Chat analysis partial for user {user_id}: {result.error}")

        except Exception as e:
            self.logger.warning(f"Chat full analysis failed: {e}")

    async def get_conversation_history(self, user_id: str, limit: int = 20) -> ChatResponse:
        """Получить историю разговора для пользователя"""
        self.logger.log_service_call("get_conversation_history", user_id, limit=limit)

        try:
            formatted_history = await self.memory.get_conversation_history(user_id, limit)
            self.logger.log_service_result("get_conversation_history", True)
            return ChatResponse(
                success=True, message="History retrieved",
                response_text=json.dumps(formatted_history, ensure_ascii=False),
            )
        except Exception as e:
            self.logger.log_error("HISTORY_RETRIEVAL_ERROR", f"Failed to get history: {e}", user_id, e)
            return ChatResponse(success=False, message=f"Failed to get history: {str(e)}")
