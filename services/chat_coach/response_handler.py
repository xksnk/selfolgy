"""
Модуль: response_handler.py
Уровень: Организм (композиция AI client, router, question_generator, micro_interventions)
Ответственность: Вызов AI, пост-обработка ответов, deep questions, micro-interventions
Максимум строк: 300
"""

import re
from typing import Dict, List, Any, Optional

from .prompts import normalize_big_five, build_ai_system_prompt, build_conversation_messages
from .memory import UserContext


class ResponseHandler:
    """
    Обработка AI ответов: вызов модели, генерация глубоких вопросов,
    микро-интервенции, форматирование Markdown -> HTML.
    """

    def __init__(
        self,
        ai_client,
        enhanced_router,
        question_generator,
        micro_interventions,
        confidence_calc,
        logger,
    ):
        self.ai_client = ai_client
        self.enhanced_router = enhanced_router
        self.question_generator = question_generator
        self.micro_interventions = micro_interventions
        self.confidence_calc = confidence_calc
        self.logger = logger

    async def generate_ai_response(
        self,
        message: str,
        user_context: UserContext,
        message_analysis: Dict[str, Any],
        context_enrichment: str,
        dossier_context: Optional[str] = None,
    ) -> str:
        """
        Вызвать AI модель и получить персонализированный ответ.

        При ошибке AI -- fallback на шаблонный ответ.
        """
        intent = message_analysis.get("intent", "general_conversation")

        # Адаптивная temperature: эмоции → больше вариативности, советы → точнее
        temp_map = {
            "emotional_sharing": 0.8,
            "advice_request": 0.5,
            "progress_sharing": 0.7,
        }
        temperature = temp_map.get(intent, 0.65)

        try:
            # 1. Строим system prompt (mood/stage/intensity для персонализации тона)
            system_prompt = build_ai_system_prompt(
                personality_profile=user_context.personality_profile,
                context_stories=user_context.context_stories,
                intent=intent,
                context_enrichment=context_enrichment,
                digital_profile=user_context.digital_profile,
                current_mood=user_context.current_mood,
                conversation_stage=user_context.conversation_stage,
                emotional_intensity=message_analysis.get("emotional_intensity"),
                onboarding_answers=user_context.onboarding_answers,
                dossier_context=dossier_context,
            )

            # 2. Строим историю разговора
            messages = build_conversation_messages(
                recent_messages=user_context.recent_messages,
                current_message=message,
            )

            # 3. Маппинг Enhanced Router -> AIModel
            recommended_model_str = self.enhanced_router.route({
                "message": message,
                "needs_action_plan": intent == "advice_request",
                "emotional_support_needed": intent == "emotional_sharing",
            })

            # Импортируем здесь чтобы не создавать циклическую зависимость
            from selfology_bot.ai.router import AIModel

            model_mapping = {
                "claude-opus-4-6": AIModel.CLAUDE_OPUS,
                "claude-sonnet-4-6": AIModel.CLAUDE_SONNET,
                "gpt-4o": AIModel.GPT_4,
                "gpt-4o-mini": AIModel.GPT_4O_MINI,
            }
            ai_model = model_mapping.get(recommended_model_str, AIModel.CLAUDE_SONNET)

            # 4. Вызов AI с 3-уровневым fallback (Opus → Sonnet → GPT-4o)
            fallback_chain = {
                AIModel.CLAUDE_OPUS: [AIModel.CLAUDE_SONNET, AIModel.GPT_4],
                AIModel.CLAUDE_SONNET: [AIModel.GPT_4],
                AIModel.GPT_4: [],
                AIModel.GPT_4O_MINI: [],
            }
            models_to_try = [ai_model] + fallback_chain.get(ai_model, [])

            ai_response = None
            for model in models_to_try:
                try:
                    self.logger.info(f"Calling AI with model: {model.value}")
                    ai_response = await self.ai_client.generate_response(
                        model=model,
                        messages=messages,
                        system_prompt=system_prompt,
                        max_tokens=400,
                        temperature=temperature,
                    )
                    self.logger.info(f"AI response generated: {len(ai_response)} chars (model={model.value})")
                    break
                except Exception as e:
                    self.logger.warning(f"Model {model.value} failed: {e}")

            if not ai_response:
                return (
                    "К сожалению, сейчас возникла техническая сложность. "
                    "Попробуй переформулировать, пожалуйста."
                )

            # Пост-фильтр запрещённых фраз (output guardrail)
            ai_response = self._strip_forbidden_phrases(ai_response)
            return ai_response

        except Exception as e:
            self.logger.error(f"AI call failed: {e}")
            return (
                "К сожалению, сейчас возникла техническая сложность. "
                "Попробуй переформулировать, пожалуйста."
            )

    def generate_deep_questions(
        self,
        message: str,
        user_context: UserContext,
        message_analysis: Dict[str, Any],
        insights_detected: List[Dict[str, Any]],
    ) -> str:
        """
        Сгенерировать глубокие follow-up вопросы (Phase 2-3).

        Возвращает текст вопросов или пустую строку.
        """
        raw_big_five = (
            user_context.personality_profile.get("traits", {}).get("big_five", {})
            if user_context.personality_profile
            else {}
        )
        user_context_dict = {
            "big_five": normalize_big_five(raw_big_five),
            "conversation_stage": user_context.conversation_stage,
            "current_mood": user_context.current_mood,
            "personality_profile": user_context.personality_profile,
        }

        message_ctx = {
            "intent": message_analysis.get("intent"),
            "domain": message_analysis.get("domain", "general"),
            "emotional_intensity": message_analysis.get("emotional_intensity", "medium"),
            "insights_detected": len(insights_detected) > 0,
            "goal_related": message_analysis.get("intent") == "advice_request",
        }

        deep_questions = self.question_generator.generate_questions(
            user_context=user_context_dict,
            message_context=message_ctx,
            count=2,
        )

        self.logger.info(f"Generated {len(deep_questions)} deep questions")

        if deep_questions:
            return "\n\n**Давайте углубимся:**\n" + "\n".join(f"* {q}" for q in deep_questions)
        return ""

    def apply_micro_interventions(
        self,
        response_text: str,
        message: str,
        message_analysis: Dict[str, Any],
    ) -> str:
        """
        Применить микро-интервенции к финальному ответу (Phase 2-3).

        Детектирует негативные убеждения, позитивные состояния и зону комфорта.
        """
        message_lower = message.lower()

        intervention_context = {
            "negative_belief_detected": any(
                word in message_lower for word in ["не могу", "невозможно", "не получится"]
            ),
            "negative_statement": (
                message[:100]
                if any(word in message_lower for word in ["не могу", "невозможно"])
                else ""
            ),
            "positive_state_detected": any(
                word in message_lower for word in ["получилось", "удалось", "смог"]
            ),
            "positive_state": "успех" if "получилось" in message_lower else "",
            "comfort_zone_detected": message_analysis.get("intent") == "progress_sharing",
        }

        return self.micro_interventions.inject(response_text, intervention_context)

    async def process_insights_with_confidence(
        self,
        insights_detected: List[Dict[str, Any]],
        user_context: UserContext,
        user_dao,
        user_id: str,
    ) -> None:
        """Обработать инсайты: рассчитать confidence и сохранить в БД"""
        for insight in insights_detected:
            # Рассчитываем confidence для инсайта
            confidence, explanation = self.confidence_calc.calculate(
                insight=insight,
                user_context=user_context.__dict__,
            )

            insight["confidence"] = confidence
            insight["confidence_explanation"] = explanation

            # Форматируем инсайт с confidence
            formatted_insight = self.confidence_calc.format_with_confidence(
                insight["text"], confidence, explanation
            )

            self.logger.info(f"Insight confidence: {confidence:.2f} - {insight['type']}")

            await user_dao.save_user_insight(
                user_id,
                formatted_insight,
                insight["type"],
                insight.get("domain"),
                confidence,
            )

    @staticmethod
    def _strip_forbidden_phrases(text: str) -> str:
        """
        Output guardrail: удаляет запрещённые фразы из AI ответа.

        Модели иногда игнорируют ЗАПРЕЩЕНО секцию в system prompt.
        Этот фильтр стрипает филлеры и паразиты пост-фактум.
        """
        import re

        # Филлеры и паразиты (из промпта: services/chat_coach/prompts.py ЗАПРЕЩЕНО)
        patterns = [
            # "Я понимаю, что..." / "Понимаю, что..."
            r'(?:Я )?[Пп]онимаю,?\s*(?:что|как|твои?|это|тебя)?\s*',
            # "Спасибо, что поделился"
            r'Спасибо,?\s*что поделил(?:ся|ась)[.,!]?\s*',
            # "Это нормально" / "Многие через это проходят" (начало предложения)
            r'(?:Это нормально|Многие через это проходят)[.,!]?\s*',
            # Слова-паразиты в начале ответа
            r'^(?:Важно|Интересно|Замечательно|Безусловно)[,.]?\s*',
        ]

        original = text
        for pattern in patterns:
            text = re.sub(pattern, '', text, flags=re.MULTILINE).strip()

        # Защита: если стрипнули слишком много — вернуть оригинал
        if len(text) < 10:
            return original

        return text

    @staticmethod
    def markdown_to_html(text: str) -> str:
        """
        Конвертировать Markdown форматирование в HTML для Telegram.

        Конвертирует:
        - ***bold italic*** -> <b><i>bold italic</i></b>
        - **bold** -> <b>bold</b>
        - __italic__ -> <i>italic</i>
        - _italic_ -> <i>italic</i>
        """
        if not text:
            return text

        # ***bold italic*** первым (до разделения на bold и italic)
        text = re.sub(r"\*\*\*(.+?)\*\*\*", r"<b><i>\1</i></b>", text)
        # **bold**
        text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
        # __italic__
        text = re.sub(r"__(.+?)__", r"<i>\1</i>", text)
        # _italic_
        text = re.sub(r"_(.+?)_", r"<i>\1</i>", text)

        return text
