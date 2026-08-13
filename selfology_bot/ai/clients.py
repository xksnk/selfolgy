from typing import Dict, Any, Optional
from abc import ABC, abstractmethod
import asyncio
import logging
import time
import httpx

logger = logging.getLogger(__name__)
from anthropic import AsyncAnthropic
from openai import AsyncOpenAI

from ..core.config import settings
from .router import AIModel


class BaseAIClient(ABC):
    """Base class for AI clients"""
    
    @abstractmethod
    async def chat_completion(
        self, 
        messages: list, 
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> str:
        pass


class AnthropicClient(BaseAIClient):
    """Claude/Anthropic API client"""
    
    def __init__(self):
        self.client = AsyncAnthropic(api_key=settings.anthropic_api_key)
    
    async def chat_completion(
        self,
        messages: list,
        system_prompt=None,
        model: str = "claude-sonnet-4-6",
        max_tokens: int = 1024,
        **kwargs
    ) -> str:
        _start = time.monotonic()
        try:
            # Convert OpenAI format to Anthropic format
            anthropic_messages = []
            for msg in messages:
                if msg["role"] != "system":  # System handled separately
                    anthropic_messages.append({
                        "role": msg["role"],
                        "content": msg["content"]
                    })

            # Prompt caching: dict → list of content blocks с cache_control
            if isinstance(system_prompt, dict) and "static" in system_prompt:
                system = [
                    {
                        "type": "text",
                        "text": system_prompt["static"],
                        "cache_control": {"type": "ephemeral"},
                    },
                    {
                        "type": "text",
                        "text": system_prompt["dynamic"],
                    },
                ]
            else:
                system = system_prompt if system_prompt else ""

            response = await self.client.messages.create(
                model=model,
                max_tokens=max_tokens,
                system=system,
                messages=anthropic_messages,
                **kwargs
            )

            # Мониторинг prompt caching
            cache_read = 0
            if hasattr(response, 'usage') and response.usage:
                cache_read = getattr(response.usage, 'cache_read_input_tokens', 0) or 0
                cache_create = getattr(response.usage, 'cache_creation_input_tokens', 0) or 0
                if cache_read or cache_create:
                    logger.info(
                        f"Anthropic cache: read={cache_read}, write={cache_create}, "
                        f"input={response.usage.input_tokens}"
                    )

            # Beta мониторинг AI вызова
            from selfology_bot.monitoring.beta_events import record_ai_call
            _dur = (time.monotonic() - _start) * 1000
            _usage = response.usage if hasattr(response, 'usage') and response.usage else None
            record_ai_call(
                "chat_coach_anthropic", model,
                tokens_in=getattr(_usage, 'input_tokens', 0) or 0,
                tokens_out=getattr(_usage, 'output_tokens', 0) or 0,
                cached=cache_read, duration_ms=_dur,
            )

            return response.content[0].text

        except Exception as e:
            from selfology_bot.monitoring.beta_events import record_ai_call
            record_ai_call("chat_coach_anthropic", model, success=False,
                           duration_ms=(time.monotonic() - _start) * 1000, error=str(e)[:500])
            raise Exception(f"Anthropic API error: {str(e)}")


class OpenAIClient(BaseAIClient):
    """OpenAI GPT client"""
    
    def __init__(self):
        self.client = AsyncOpenAI(api_key=settings.openai_api_key)
    
    async def chat_completion(
        self,
        messages: list,
        system_prompt=None,
        model: str = "gpt-4",
        max_tokens: int = 1024,
        **kwargs
    ) -> str:
        _start = time.monotonic()
        try:
            # Prompt caching: dict → два system messages (статика первой для авто-кеша)
            if isinstance(system_prompt, dict) and "static" in system_prompt:
                if not messages or messages[0]["role"] != "system":
                    messages.insert(0, {"role": "system", "content": system_prompt["dynamic"]})
                    messages.insert(0, {"role": "system", "content": system_prompt["static"]})
            elif system_prompt and (not messages or messages[0]["role"] != "system"):
                messages.insert(0, {"role": "system", "content": system_prompt})

            # Anti-repetition: снижает повторение фраз в OpenAI моделях
            kwargs.setdefault("frequency_penalty", 0.3)
            kwargs.setdefault("presence_penalty", 0.2)

            response = await self.client.chat.completions.create(
                model=model,
                messages=messages,
                max_tokens=max_tokens,
                **kwargs
            )

            # Мониторинг OpenAI prefix caching
            usage = response.usage
            cached = 0
            if usage and hasattr(usage, 'prompt_tokens_details') and usage.prompt_tokens_details:
                cached = getattr(usage.prompt_tokens_details, 'cached_tokens', 0) or 0
                if cached:
                    logger.info(
                        f"OpenAI cache: {cached}/{usage.prompt_tokens} tokens cached"
                    )

            # Beta мониторинг AI вызова
            from selfology_bot.monitoring.beta_events import record_ai_call
            _dur = (time.monotonic() - _start) * 1000
            record_ai_call(
                "chat_coach_openai", model,
                tokens_in=getattr(usage, 'prompt_tokens', 0) or 0,
                tokens_out=getattr(usage, 'completion_tokens', 0) or 0,
                cached=cached, duration_ms=_dur,
            )

            return response.choices[0].message.content

        except Exception as e:
            from selfology_bot.monitoring.beta_events import record_ai_call
            record_ai_call("chat_coach_openai", model, success=False,
                           duration_ms=(time.monotonic() - _start) * 1000, error=str(e)[:500])
            raise Exception(f"OpenAI API error: {str(e)}")


class AIClientManager:
    """
    Manages AI clients and handles routing to appropriate models.
    """
    
    def __init__(self):
        self.anthropic_client = AnthropicClient()
        self.openai_client = OpenAIClient()
        
        self.model_mapping = {
            AIModel.CLAUDE_OPUS: self.anthropic_client,
            AIModel.CLAUDE_SONNET: self.anthropic_client,
            AIModel.GPT_4: self.openai_client,
            AIModel.GPT_4O_MINI: self.openai_client
        }
    
    async def generate_response(
        self,
        model: AIModel,
        messages: list,
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> str:
        """Generate response using specified model"""
        
        client = self.model_mapping[model]
        
        # Model ID из AIModel enum — единая точка правды
        kwargs.setdefault("model", model.value)
        
        return await client.chat_completion(
            messages=messages,
            system_prompt=system_prompt,
            **kwargs
        )
    
    async def health_check(self) -> Dict[str, bool]:
        """Check if AI services are available"""
        
        status = {}
        
        # Test OpenAI
        try:
            await self.openai_client.chat_completion(
                messages=[{"role": "user", "content": "test"}],
                max_tokens=1
            )
            status["openai"] = True
        except Exception as e:
            logger.debug(f"OpenAI health check failed: {e}")
            status["openai"] = False

        # Test Anthropic
        try:
            await self.anthropic_client.chat_completion(
                messages=[{"role": "user", "content": "test"}],
                max_tokens=1
            )
            status["anthropic"] = True
        except Exception as e:
            logger.debug(f"Anthropic health check failed: {e}")
            status["anthropic"] = False
        
        return status


# Global instance
ai_client_manager = AIClientManager()