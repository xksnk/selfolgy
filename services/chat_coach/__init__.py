"""
Chat Coach Package - разбиение монолитного chat_coach.py на атомарные модули.

Re-exports ChatCoachService для обратной совместимости:
  from services.chat_coach import ChatCoachService  # работает как раньше
"""

from .service import ChatCoachService
from .service import ChatResponse, UserContext

__all__ = [
    "ChatCoachService",
    "ChatResponse",
    "UserContext",
]
