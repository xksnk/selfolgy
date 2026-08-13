"""
Onboarding System v2 - Кластерная архитектура

Компоненты:
- ClusterRouter: Навигация по кластерам из JSON
- OnboardingOrchestratorV2: Управление 3 режимами (авто/программа/закончить)
- AnalysisPipeline: AI анализ ответов + personality + векторы
"""

from .cluster_router import ClusterRouter
from .orchestrator_v2 import OnboardingOrchestratorV2

__all__ = ['ClusterRouter', 'OnboardingOrchestratorV2']