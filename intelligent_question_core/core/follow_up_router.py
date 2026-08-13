"""
Модуль: FollowUpRouter
Уровень: Атом (чистая логика маршрутизации)
Зависимости: 0 (получает engine через параметр)
Максимум строк: 150

Правила выбора следующего вопроса на основе энергетики,
глубины и качества ответа пользователя.
"""

from typing import Optional, Dict, Any, TYPE_CHECKING

if TYPE_CHECKING:
    pass


# Пороги качества ответа по длине текста
ANSWER_QUALITY_THRESHOLDS = {
    "poor": 20,     # < 20 символов - слишком короткий
    "good": 200,    # 20-200 символов - нормальный ответ
    "deep": 200,    # > 200 символов - глубокий ответ
}

# Энергетика, подходящая для восстановления после тяжелых вопросов
HEALING_ENERGIES = {"HEALING", "OPENING"}

# Порядок углубления
DEPTH_ORDER = ["SURFACE", "CONSCIOUS", "EDGE", "SHADOW"]


def get_follow_up(
    question_id: str,
    answer_quality: str = "good",
    engine: Any = None,
) -> Optional[str]:
    """
    Главная точка входа: выбирает следующий вопрос.

    Логика:
    - poor  -> переформулировать (вернуть тот же вопрос)
    - good  -> следующий в кластере
    - deep  -> более глубокий вопрос из того же домена

    Дополнительно проверяет энергетику: после HEAVY идет HEALING.
    После Integration блока -> None (предложить меню).
    """
    if engine is None:
        return None

    current = engine.get_question(question_id)
    if current is None:
        return None

    # Некачественный ответ -> переспросить тот же вопрос
    if answer_quality == "poor":
        return question_id

    energy = current.get("classification", {}).get("energy_dynamic", "NEUTRAL")

    # После HEAVY вопроса -> обязательно HEALING/OPENING
    if energy == "HEAVY":
        healing_id = _find_healing_question(current, engine)
        if healing_id:
            return healing_id

    # Проверяем, не является ли это последним вопросом Integration-блока
    cluster_id = current.get("cluster_id")
    if cluster_id and "integra" in cluster_id.lower():
        # Конец интеграционного блока -> вернуть None (меню)
        connections = engine.get_connections(question_id)
        if connections.get("next_in_cluster") is None:
            return None

    # Глубокий ответ -> найти более глубокий вопрос
    if answer_quality == "deep":
        deeper_id = _find_deeper_question(current, engine)
        if deeper_id:
            return deeper_id

    # Стандартный путь: следующий в кластере
    connections = engine.get_connections(question_id)
    next_in_cluster = connections.get("next_in_cluster")
    if next_in_cluster:
        return next_in_cluster

    # Если кластер закончился -> ищем связанные вопросы
    related = connections.get("related", [])
    if related:
        return related[0].get("target")

    return None


def _find_healing_question(
    current_question: Dict, engine: Any
) -> Optional[str]:
    """
    Находит HEALING/OPENING вопрос для восстановления после HEAVY.

    Приоритет:
    1. Следующий в кластере, если он HEALING/OPENING
    2. Любой HEALING из того же домена
    3. Любой HEALING из базы
    """
    question_id = _extract_id(current_question)
    domain = current_question.get("classification", {}).get("domain")

    # Сначала проверяем следующий в кластере
    connections = engine.get_connections(question_id)
    next_id = connections.get("next_in_cluster")
    if next_id:
        next_q = engine.get_question(next_id)
        if next_q:
            next_energy = next_q.get("classification", {}).get("energy_dynamic")
            if next_energy in HEALING_ENERGIES:
                return next_id

    # Ищем HEALING в том же домене
    healing_candidates = engine.search(domain=domain, energy="HEALING", limit=5)
    for candidate in healing_candidates:
        cid = _extract_id(candidate)
        if cid != question_id:
            return cid

    # Fallback: любой HEALING вопрос
    all_healing = engine.search(energy="HEALING", limit=3)
    for candidate in all_healing:
        cid = _extract_id(candidate)
        if cid != question_id:
            return cid

    return None


def _find_deeper_question(
    current_question: Dict, engine: Any
) -> Optional[str]:
    """
    Находит более глубокий вопрос из того же домена.

    SURFACE -> CONSCIOUS -> EDGE -> SHADOW
    """
    question_id = _extract_id(current_question)
    domain = current_question.get("classification", {}).get("domain")
    current_depth = current_question.get("classification", {}).get("depth_level", "SURFACE")

    # Определяем следующий уровень глубины
    if current_depth in DEPTH_ORDER:
        idx = DEPTH_ORDER.index(current_depth)
        if idx + 1 < len(DEPTH_ORDER):
            target_depth = DEPTH_ORDER[idx + 1]
        else:
            return None  # Уже на максимальной глубине
    else:
        return None

    # Ищем вопрос нужной глубины в том же домене
    candidates = engine.search(domain=domain, depth=target_depth, limit=10)
    for candidate in candidates:
        cid = _extract_id(candidate)
        if cid != question_id:
            return cid

    return None


def _extract_id(question: Dict) -> str:
    """Извлекает ID вопроса из dict (может быть 'id' или ключ в индексе)."""
    return question.get("id", question.get("question_id", ""))
