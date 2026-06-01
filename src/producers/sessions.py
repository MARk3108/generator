"""
Продюсер сессий клиентов.
Частота: 15% батча.
Аномалия: высокая доля незавершённых сессий (is_completed=False).
Побочный эффект: активные сессии добавляются в state.active_sessions
для последующей генерации ux_events.
"""
import uuid
import random
import json
import logging
from datetime import datetime, timezone, timedelta

from state import state, ClientInfo
from config import config

log = logging.getLogger(__name__)
rng = random.Random()

CHANNELS = ["mobile", "mobile", "mobile", "web", "web", "api", "branch"]
PAGES = [
    "/dashboard", "/transfers", "/payments", "/deposits",
    "/credits", "/investments", "/profile", "/support",
    "/marketplace", "/loyalty",
]


def _make_session(client: ClientInfo, is_anomaly: bool = False) -> dict:
    session_id = str(uuid.uuid4())
    start_time = datetime.now(timezone.utc)
    channel = rng.choice(CHANNELS)
    entry_page = rng.choice(PAGES)
    funnel_id = rng.choice(state.funnel_ids) if state.funnel_ids and rng.random() < 0.6 else None

    if is_anomaly:
        # Аномалия — сессия не завершена, короткая (клиент ушёл)
        duration_sec = rng.randint(3, 30)
        is_completed = False
        exit_page = entry_page   # вышел откуда зашёл
    else:
        duration_sec = rng.randint(30, 600)
        is_completed = rng.random() < 0.82   # 82% завершаются успешно
        exit_page = rng.choice(PAGES)

    end_time = start_time + timedelta(seconds=duration_sec)

    # Регистрируем активную сессию чтобы ux_events мог на неё ссылаться
    if not is_completed or rng.random() < 0.3:
        state.active_sessions[session_id] = client.client_id
        # Не копим слишком много — чистим старые
        if len(state.active_sessions) > 500:
            oldest = list(state.active_sessions.keys())[:100]
            for k in oldest:
                del state.active_sessions[k]

    return {
        "session_id": session_id,
        "client_id": client.client_id,
        "start_time": start_time.isoformat(),
        "end_time": end_time.isoformat(),
        "duration_sec": duration_sec,
        "channel": channel,
        "entry_page": entry_page,
        "exit_page": exit_page,
        "funnel_id": funnel_id,
        "is_completed": int(is_completed),
        "is_anomaly": is_anomaly,
    }


def produce(producer, count: int) -> None:
    for _ in range(count):
        is_anomaly = rng.random() < config.anomaly_rate
        client = state.get_anomaly_client(rng) if is_anomaly else state.get_random_client(rng)
        if not client:
            continue

        event = _make_session(client, is_anomaly)
        producer.send(
            config.topic_sessions,
            key=client.client_id.encode(),
            value=json.dumps(event).encode(),
        )
