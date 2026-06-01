"""
Продюсер обращений в поддержку.
Частота: 5% батча (самый редкий тип).
Аномалия: всплеск ux_related тикетов коррелирующий с ux_events.
"""
import uuid
import random
import json
import logging
from datetime import datetime, timezone

from state import state
from config import config

log = logging.getLogger(__name__)
rng = random.Random()

CATEGORIES = [
    "технический вопрос",
    "вопрос по продукту",
    "ошибка интерфейса",
    "непонятный интерфейс",
    "проблема с платежом",
    "блокировка",
    "прочее",
]

# Какие категории считаются UX-related
UX_RELATED_CATEGORIES = {
    "ошибка интерфейса",
    "непонятный интерфейс",
}

STATUSES = ["open", "resolved", "resolved", "resolved", "closed"]


def _make_ticket(client_id: str, is_anomaly: bool = False) -> dict:
    # При аномалии — с высокой вероятностью UX-related
    if is_anomaly:
        category = rng.choice(list(UX_RELATED_CATEGORIES))
    else:
        category = rng.choice(CATEGORIES)

    is_ux_related = category in UX_RELATED_CATEGORIES

    # Привязываем к сессии если есть активные
    session_id = None
    if state.active_sessions and rng.random() < 0.4:
        session_id = rng.choice(list(state.active_sessions.keys()))

    status = rng.choice(STATUSES)
    resolution_time = None
    if status in ("resolved", "closed"):
        resolution_time = rng.randint(60, 86400)   # от 1 мин до 24ч

    return {
        "ticket_id": str(uuid.uuid4()),
        "client_id": client_id,
        "session_id": session_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "category": category,
        "is_ux_related": int(is_ux_related),
        "resolution_time_sec": resolution_time,
        "status": status,
        "is_anomaly": is_anomaly,
    }


def produce(producer, count: int) -> None:
    for _ in range(count):
        is_anomaly = rng.random() < config.anomaly_rate
        client = state.get_anomaly_client(rng) if is_anomaly else state.get_random_client(rng)
        if not client:
            continue

        event = _make_ticket(client.client_id, is_anomaly)
        producer.send(
            config.topic_support_tickets,
            key=client.client_id.encode(),
            value=json.dumps(event).encode(),
        )
