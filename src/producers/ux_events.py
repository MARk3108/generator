"""
Продюсер UX-событий затруднений.
Частота: 10% батча (всегда внутри сессий).
Аномалия: всплеск rage_click / idle на конкретном экране.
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

# Нормальное распределение типов событий
NORMAL_EVENT_WEIGHTS = {
    "rage_click":           0.10,
    "repeated_action":      0.15,
    "idle":                 0.20,
    "exit_without_action":  0.35,
    "ui_error":             0.20,
}

# При аномалии — перекос в сторону rage_click и idle
ANOMALY_EVENT_WEIGHTS = {
    "rage_click":           0.40,
    "repeated_action":      0.20,
    "idle":                 0.25,
    "exit_without_action":  0.10,
    "ui_error":             0.05,
}

SCREENS = [
    "/transfers", "/payments/new", "/credits/apply",
    "/deposits/open", "/investments/buy", "/profile/edit",
    "/support/ticket", "/marketplace/checkout",
]


def _weighted_choice(weights: dict) -> str:
    keys = list(weights.keys())
    values = list(weights.values())
    return rng.choices(keys, weights=values, k=1)[0]


def _make_ux_event(session_id: str, client_id: str, is_anomaly: bool = False) -> dict:
    weights = ANOMALY_EVENT_WEIGHTS if is_anomaly else NORMAL_EVENT_WEIGHTS
    event_type = _weighted_choice(weights)
    funnel_id = rng.choice(state.funnel_ids) if state.funnel_ids and rng.random() < 0.5 else None

    details_map = {
        "rage_click":          f"Клики по кнопке: {rng.randint(3, 15)}x за 2 сек",
        "repeated_action":     f"Повтор действия: {rng.randint(2, 8)} раз",
        "idle":                f"Простой {rng.randint(30, 300)} сек на экране",
        "exit_without_action": "Выход без целевого действия",
        "ui_error":            f"Код ошибки: {rng.choice(['ERR_400', 'ERR_500', 'ERR_TIMEOUT', 'ERR_VALIDATE'])}",
    }

    return {
        "event_id": str(uuid.uuid4()),
        "session_id": session_id,
        "client_id": client_id,
        "event_time": datetime.now(timezone.utc).isoformat(),
        "event_type": event_type,
        "screen": rng.choice(SCREENS),
        "details": details_map[event_type],
        "funnel_id": funnel_id,
        "funnel_step": rng.choice(["step_1", "step_2", "step_3", None]),
        "is_anomaly": is_anomaly,
    }


def produce(producer, count: int) -> None:
    if not state.active_sessions:
        return   # нет активных сессий — нечего генерировать

    sessions_list = list(state.active_sessions.items())

    for _ in range(count):
        is_anomaly = rng.random() < config.anomaly_rate
        session_id, client_id = rng.choice(sessions_list)

        event = _make_ux_event(session_id, client_id, is_anomaly)
        producer.send(
            config.topic_ux_events,
            key=client_id.encode(),
            value=json.dumps(event).encode(),
        )
