"""
Onboarding Pipeline Monitor — мониторинг здоровья пайплайна

Лёгкая версия без сломанных SQL к несуществующим колонкам.
Функции:
- DB pool init
- Health check loop (PostgreSQL, Qdrant)
- Базовые метрики из существующих таблиц
- Система алертов (через callbacks)
"""

import asyncio
import asyncpg
import httpx
import logging
import os
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum
from collections import deque

logger = logging.getLogger(__name__)


class OnboardingStage(Enum):
    """Этапы обработки ответа пользователя"""
    TELEGRAM_RECEIVED = "telegram_received"
    SQL_SAVED = "sql_saved"
    AI_ANALYZING = "ai_analyzing"
    AI_COMPLETED = "ai_completed"
    VECTORIZATION_COMPLETED = "vectorization_completed"
    DP_UPDATE_COMPLETED = "dp_update_completed"
    FULLY_PROCESSED = "fully_processed"


class ProcessingStatus(Enum):
    """Статусы обработки"""
    PENDING = "pending"
    PROCESSING = "processing"
    SUCCESS = "success"
    FAILED = "failed"


@dataclass
class OnboardingMetrics:
    """Метрики производительности онбординга"""
    total_answers: int = 0
    total_analyses: int = 0
    total_users: int = 0
    ai_success_rate: float = 100.0
    vectorization_success_rate: float = 100.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            'totals': {
                'answers': self.total_answers,
                'analyses': self.total_analyses,
                'users': self.total_users
            },
            'success_rates': {
                'ai_analysis': f"{self.ai_success_rate:.1f}%",
                'vectorization': f"{self.vectorization_success_rate:.1f}%"
            }
        }


@dataclass
class PipelineAlert:
    """Алерт о проблеме в pipeline"""
    alert_type: str
    severity: str
    message: str
    details: Dict[str, Any]
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    user_id: Optional[int] = None
    answer_id: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            'alert_type': self.alert_type,
            'severity': self.severity,
            'message': self.message,
            'details': self.details,
            'timestamp': self.timestamp.isoformat(),
            'user_id': self.user_id,
            'answer_id': self.answer_id
        }


class OnboardingPipelineMonitor:
    """
    Мониторинг пайплайна онбординга

    Проверяет здоровье сервисов (PostgreSQL, Qdrant) и собирает
    базовые метрики из существующих таблиц без обращения к
    несуществующим колонкам.
    """

    def __init__(self, db_config: Dict[str, Any]):
        self.db_config = db_config
        self.db_pool: Optional[asyncpg.Pool] = None
        self.http_client = httpx.AsyncClient(timeout=10.0)

        # Хранилище метрик и алертов
        self.current_metrics = OnboardingMetrics()
        self.alerts: deque = deque(maxlen=500)
        self.alert_callbacks: List[Callable] = []

        # Состояние мониторинга
        self.monitoring_active = False
        self.monitoring_tasks: List[asyncio.Task] = []

        # Конфигурация
        self.qdrant_url = os.getenv('QDRANT_URL', 'http://localhost:6333')

        logger.info("Onboarding Pipeline Monitor initialized")

    async def initialize(self):
        """Инициализация — создание пула подключений к БД"""
        try:
            self.db_pool = await asyncpg.create_pool(
                **self.db_config,
                min_size=1,
                max_size=5,
                command_timeout=30
            )
            logger.info("✓ Monitoring DB pool initialized")
        except Exception as e:
            logger.error(f"Failed to initialize monitoring DB pool: {e}")
            raise

    async def start_monitoring(self):
        """Запустить циклы мониторинга"""
        if self.monitoring_active:
            logger.warning("Monitoring already active")
            return

        self.monitoring_active = True
        logger.info("📊 Starting onboarding pipeline monitoring")

        self.monitoring_tasks = [
            asyncio.create_task(self._health_check_loop()),
            asyncio.create_task(self._collect_metrics_loop()),
        ]

        await asyncio.gather(*self.monitoring_tasks, return_exceptions=True)

    async def stop_monitoring(self):
        """Остановить мониторинг"""
        self.monitoring_active = False

        for task in self.monitoring_tasks:
            task.cancel()

        if self.monitoring_tasks:
            await asyncio.gather(*self.monitoring_tasks, return_exceptions=True)

        if self.db_pool:
            await self.db_pool.close()

        await self.http_client.aclose()
        logger.info("Monitoring stopped")

    # --- Циклы мониторинга ---

    async def _health_check_loop(self):
        """Проверка здоровья сервисов — каждую минуту"""
        while self.monitoring_active:
            try:
                health = await self.check_services_health()

                for service, status in health.items():
                    if status['status'] != 'healthy':
                        alert = PipelineAlert(
                            alert_type="service_unhealthy",
                            severity="critical",
                            message=f"Service {service} is {status['status']}",
                            details=status
                        )
                        await self._trigger_alert(alert)

                await asyncio.sleep(60)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in health check loop: {e}")
                await asyncio.sleep(120)

    async def _collect_metrics_loop(self):
        """Сбор базовых метрик — каждые 60 секунд"""
        while self.monitoring_active:
            try:
                self.current_metrics = await self.collect_current_metrics()
                await asyncio.sleep(60)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error collecting metrics: {e}")
                await asyncio.sleep(120)

    # --- Публичные методы (API для OnboardingMonitoringSystem) ---

    async def collect_current_metrics(self) -> OnboardingMetrics:
        """Собрать текущие метрики из БД (только существующие колонки)"""
        metrics = OnboardingMetrics()
        if not self.db_pool:
            return metrics

        try:
            async with self.db_pool.acquire() as conn:
                # Считаем ответы и анализы — безопасные колонки
                metrics.total_answers = await conn.fetchval(
                    "SELECT COUNT(*) FROM selfology.user_answers_new"
                ) or 0

                metrics.total_analyses = await conn.fetchval(
                    "SELECT COUNT(*) FROM selfology.answer_analysis"
                ) or 0

                metrics.total_users = await conn.fetchval(
                    "SELECT COUNT(*) FROM selfology.users"
                ) or 0

        except Exception as e:
            logger.warning(f"Could not collect metrics: {e}")

        return metrics

    async def check_services_health(self) -> Dict[str, Any]:
        """Проверить здоровье PostgreSQL и Qdrant"""
        health = {}

        # PostgreSQL
        try:
            if self.db_pool:
                async with self.db_pool.acquire() as conn:
                    await conn.fetchval("SELECT 1")
                health['postgresql'] = {'status': 'healthy'}
            else:
                health['postgresql'] = {'status': 'no_pool'}
        except Exception as e:
            health['postgresql'] = {'status': 'unhealthy', 'error': str(e)}

        # Qdrant
        try:
            resp = await self.http_client.get(f"{self.qdrant_url}/healthz")
            if resp.status_code == 200:
                health['qdrant'] = {'status': 'healthy'}
            else:
                health['qdrant'] = {'status': 'unhealthy', 'http_code': resp.status_code}
        except Exception as e:
            health['qdrant'] = {'status': 'unhealthy', 'error': str(e)}

        return health

    async def get_pipeline_status(self, user_id: Optional[int] = None) -> Dict[str, Any]:
        """Базовый статус пайплайна"""
        return {
            'monitoring_active': self.monitoring_active,
            'metrics': self.current_metrics.to_dict(),
            'alerts_count': len(self.alerts)
        }

    async def get_recent_errors(self, hours: int = 1) -> List[Dict[str, Any]]:
        """Недавние алерты из памяти"""
        cutoff = datetime.now(timezone.utc).timestamp() - hours * 3600
        return [
            a.to_dict() for a in self.alerts
            if a.timestamp.timestamp() > cutoff
        ]

    async def get_metrics_summary(self, hours: int = 24) -> Dict[str, Any]:
        """Сводка метрик"""
        return {
            'current': self.current_metrics.to_dict(),
            'health': await self.check_services_health(),
            'recent_alerts': len(await self.get_recent_errors(hours))
        }

    # --- Система алертов ---

    async def _trigger_alert(self, alert: PipelineAlert):
        """Логирование + callbacks"""
        self.alerts.append(alert)

        log_fn = {
            'warning': logger.warning,
            'error': logger.error,
            'critical': logger.critical
        }.get(alert.severity, logger.info)

        log_fn(f"[{alert.alert_type.upper()}] {alert.message}")

        for callback in self.alert_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(alert)
                else:
                    callback(alert)
            except Exception as e:
                logger.error(f"Error in alert callback: {e}")

    def register_alert_callback(self, callback: Callable):
        """Регистрация callback для алертов"""
        self.alert_callbacks.append(callback)


# Глобальный экземпляр
_pipeline_monitor: Optional[OnboardingPipelineMonitor] = None


def initialize_onboarding_monitor(db_config: Dict[str, Any]) -> OnboardingPipelineMonitor:
    """Инициализация глобального монитора"""
    global _pipeline_monitor
    _pipeline_monitor = OnboardingPipelineMonitor(db_config)
    return _pipeline_monitor


def get_onboarding_monitor() -> Optional[OnboardingPipelineMonitor]:
    """Получить глобальный экземпляр монитора"""
    return _pipeline_monitor
