"""
Продюсер событий использования сервисов экосистемы.
Частота: 30% батча.
Аномалия: клиент резко перестаёт использовать 2+ сервиса (drop активности).
"""
import uuid
import random
import json
import logging
from datetime import datetime, timezone

from state import state, ClientInfo
from config import config

log = logging.getLogger(__name__)
rng = random.Random()

EVENT_TYPES = ["session_start", "purchase", "view", "view", "view", "cancel"]
CHANNELS = ["mobile", "mobile", "web", "api"]
CURRENCIES = ["RUB"]
STATUSES = ["успех", "успех", "успех", "ошибка", "отмена"]

# Суммы транзакций по типу сервиса
AMOUNT_RANGES = {
    "payments":     (100, 50_000),
    "lending":      (10_000, 500_000),
    "investments":  (1_000, 100_000),
    "insurance":    (500, 20_000),
    "loyalty":      (0, 5_000),
    "marketplace":  (200, 30_000),
    "b2b":          (1_000, 50_000),
}


def _make_service_event(client: ClientInfo, is_anomaly: bool = False) -> dict:
    if is_anomaly:
        # Аномалия — клиент использует только 1 сервис вместо обычных нескольких
        # или вовсе шлёт cancel/ошибку
        service_id = rng.choice(client.active_service_ids[:1])  # только первый
        event_type = rng.choice(["cancel", "view"])             # без покупок
        amount = None
        status = rng.choice(["ошибка", "отмена"])
    else:
        service_id = rng.choice(client.active_service_ids)
        event_type = rng.choice(EVENT_TYPES)
        amount = None
        if event_type == "purchase":
            lo, hi = AMOUNT_RANGES.get("payments", (100, 50_000))
            amount = round(rng.uniform(lo, hi), 2)
        status = rng.choice(STATUSES)

    return {
        "event_id": str(uuid.uuid4()),
        "client_id": client.client_id,
        "service_id": service_id,
        "event_time": datetime.now(timezone.utc).isoformat(),
        "event_type": event_type,
        "amount": amount,
        "currency": "RUB",
        "channel": rng.choice(CHANNELS),
        "session_id": str(uuid.uuid4()),
        "status": status,
        "is_anomaly": is_anomaly,
    }


def produce(producer, count: int) -> None:
    for _ in range(count):
        is_anomaly = rng.random() < config.anomaly_rate
        client = state.get_anomaly_client(rng) if is_anomaly else state.get_random_client(rng)
        if not client:
            continue

        event = _make_service_event(client, is_anomaly)
        producer.send(
            config.topic_service_events,
            key=client.client_id.encode(),
            value=json.dumps(event).encode(),
        )
