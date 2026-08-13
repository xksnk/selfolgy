"""
Onboarding Monitoring System

Компоненты:
- OnboardingPipelineMonitor — мониторинг здоровья пайплайна + метрики
- TelegramAlerter — алерты в Telegram

Usage:
    from selfology_bot.monitoring import initialize_onboarding_monitoring
    monitoring = await initialize_onboarding_monitoring(db_config, bot_token, admin_ids)
    await monitoring.start()
"""

from .onboarding_monitor import (
    OnboardingPipelineMonitor,
    OnboardingMetrics,
    PipelineAlert,
    initialize_onboarding_monitor,
    get_onboarding_monitor
)

from .telegram_alerting import (
    TelegramAlerter,
    initialize_telegram_alerter,
    get_telegram_alerter
)

import asyncio
import logging
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)


class OnboardingMonitoringSystem:
    """
    Единая система мониторинга онбординга

    Интегрирует pipeline monitor + Telegram alerter.
    """

    def __init__(
        self,
        db_config: Dict[str, Any],
        bot_token: str,
        admin_chat_ids: List[int],
        enable_alerting: bool = True,
        enable_auto_retry: bool = False  # Отключено — модуль удалён
    ):
        self.db_config = db_config
        self.bot_token = bot_token
        self.admin_chat_ids = admin_chat_ids
        self.enable_alerting = enable_alerting

        # Компоненты
        self.pipeline_monitor: Optional[OnboardingPipelineMonitor] = None
        self.telegram_alerter: Optional[TelegramAlerter] = None

        # Состояние
        self.initialized = False
        self.running = False

    async def initialize(self):
        """Инициализация компонентов"""
        if self.initialized:
            return

        logger.info("Initializing Onboarding Monitoring System")

        # 1. Pipeline monitor
        self.pipeline_monitor = initialize_onboarding_monitor(self.db_config)
        await self.pipeline_monitor.initialize()
        logger.info("✓ Pipeline monitor initialized")

        # 2. Telegram alerter
        if self.enable_alerting:
            self.telegram_alerter = initialize_telegram_alerter(
                self.bot_token,
                self.admin_chat_ids
            )
            logger.info("✓ Telegram alerter initialized")

            # Связываем алерты мониторинга с Telegram
            async def alert_callback(alert: PipelineAlert):
                if self.telegram_alerter:
                    await self.telegram_alerter.send_alert(
                        alert.alert_type,
                        alert.severity,
                        alert.message,
                        alert.details
                    )

            self.pipeline_monitor.register_alert_callback(alert_callback)

        self.initialized = True
        logger.info("📊 Onboarding Monitoring System initialized")

    async def start(self):
        """Запустить мониторинг"""
        if not self.initialized:
            await self.initialize()

        if self.running:
            return

        logger.info("📊 Starting Onboarding Monitoring System")

        self.running = True

        # Запускаем pipeline monitor
        if self.pipeline_monitor:
            await self.pipeline_monitor.start_monitoring()

    async def stop(self):
        """Остановить мониторинг"""
        if not self.running:
            return

        if self.pipeline_monitor:
            await self.pipeline_monitor.stop_monitoring()

        if self.telegram_alerter:
            await self.telegram_alerter.close()

        self.running = False
        logger.info("Monitoring System stopped")

    async def get_current_metrics(self) -> Dict[str, Any]:
        """Текущие метрики"""
        if not self.pipeline_monitor:
            return {}
        metrics = await self.pipeline_monitor.collect_current_metrics()
        return metrics.to_dict()

    async def get_pipeline_status(self, user_id: Optional[int] = None) -> Dict[str, Any]:
        """Статус pipeline"""
        if not self.pipeline_monitor:
            return {}
        return await self.pipeline_monitor.get_pipeline_status(user_id)

    async def get_recent_errors(self, hours: int = 1) -> List[Dict[str, Any]]:
        """Недавние ошибки"""
        if not self.pipeline_monitor:
            return []
        return await self.pipeline_monitor.get_recent_errors(hours)

    async def get_metrics_summary(self, hours: int = 24) -> Dict[str, Any]:
        """Сводка метрик"""
        if not self.pipeline_monitor:
            return {}
        return await self.pipeline_monitor.get_metrics_summary(hours)

    async def check_services_health(self) -> Dict[str, Any]:
        """Здоровье сервисов"""
        if not self.pipeline_monitor:
            return {}
        return await self.pipeline_monitor.check_services_health()


# Глобальная система мониторинга
_monitoring_system: Optional[OnboardingMonitoringSystem] = None


async def initialize_onboarding_monitoring(
    db_config: Dict[str, Any],
    bot_token: str,
    admin_chat_ids: List[int],
    enable_alerting: bool = True,
    enable_auto_retry: bool = False
) -> OnboardingMonitoringSystem:
    """Инициализация глобальной системы мониторинга"""
    global _monitoring_system

    _monitoring_system = OnboardingMonitoringSystem(
        db_config=db_config,
        bot_token=bot_token,
        admin_chat_ids=admin_chat_ids,
        enable_alerting=enable_alerting
    )

    await _monitoring_system.initialize()
    return _monitoring_system


def get_monitoring_system() -> Optional[OnboardingMonitoringSystem]:
    """Получить глобальную систему мониторинга"""
    return _monitoring_system


__all__ = [
    'OnboardingMonitoringSystem',
    'initialize_onboarding_monitoring',
    'get_monitoring_system',
    'OnboardingPipelineMonitor',
    'TelegramAlerter',
    'OnboardingMetrics',
    'PipelineAlert',
    'initialize_onboarding_monitor',
    'get_onboarding_monitor',
    'initialize_telegram_alerter',
    'get_telegram_alerter',
    # Beta monitoring
    'initialize_beta_recorder',
    'get_beta_recorder',
    'record_ai_call',
    'record_pipeline_step',
    'record_data_quality',
    'PIPELINE_STEPS',
]
