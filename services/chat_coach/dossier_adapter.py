"""
Модуль: dossier_adapter.py
Уровень: Атом (0 зависимостей кроме AIClientManager)
Ответственность: Адаптирует AIClientManager → простой generate(prompt) интерфейс для DossierBuilder
"""


class DossierAIAdapter:
    """Адаптер: AIClientManager.generate_response() → generate(prompt) -> str"""

    def __init__(self, client_manager):
        self.client = client_manager

    async def generate(self, prompt: str) -> str:
        """Интерфейс, ожидаемый DossierBuilderMixin._generate_via_ai() (dossier_builder.py:179)"""
        from selfology_bot.ai.router import AIModel
        return await self.client.generate_response(
            model=AIModel.CLAUDE_SONNET,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1500,
            temperature=0.3,
        )
