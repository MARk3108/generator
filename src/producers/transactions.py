"""
Продюсер транзакций МСБ.
Частота: 40% батча.
Аномалия: резкий drop (объём падает в 5-10 раз) или spike (рост в 3-5 раз).
"""
import uuid
import random
import json
import logging
from datetime import datetime, timezone

from state import state, BusinessInfo
from config import config

log = logging.getLogger(__name__)
rng = random.Random()

TRANSACTION_TYPES = [
    "Платёж поставщику", "Зарплата", "Аренда", "Налоги",
    "Возврат от клиента", "Поступление от покупателя",
    "Комиссия банка", "Перевод между счетами",
]
CATEGORIES = [
    "поставщики", "персонал", "аренда", "налоги",
    "выручка", "прочее", "внутренние",
]
COUNTERPARTY_BANKS = [
    "Сбербанк", "ВТБ", "Альфа-Банк", "Тинькофф",
    "Газпромбанк", "Россельхозбанк", "Открытие",
]
CHANNELS = ["mobile", "web", "api", "branch"]
STATUSES = ["успех", "успех", "успех", "успех", "успех", "ошибка", "отмена"]


def _make_transaction(business: BusinessInfo, is_anomaly: bool = False) -> dict:
    direction = rng.choice(["приток", "приток", "отток"])  # чуть больше притока

    if direction == "приток":
        base = business.baseline_inflow / 20   # ~20 транзакций в день
    else:
        base = business.baseline_outflow / 15

    if is_anomaly:
        anomaly_type = rng.choice(["drop", "spike"])
        if anomaly_type == "drop":
            amount = round(base * rng.uniform(0.05, 0.15), 2)   # падение до 5-15%
        else:
            amount = round(base * rng.uniform(3.0, 5.0), 2)     # рост в 3-5 раз
    else:
        # Нормальный шум ±30%
        amount = round(base * rng.uniform(0.7, 1.3), 2)

    amount = max(100.0, amount)
    account_id = rng.choice(business.account_ids) if business.account_ids else str(uuid.uuid4())
    balance_before = round(rng.uniform(10_000, business.baseline_inflow * 2), 2)
    balance_after = balance_before + amount if direction == "приток" else balance_before - amount

    return {
        "transaction_id": str(uuid.uuid4()),
        "business_id": business.business_id,
        "account_id": account_id,
        "operation_time": datetime.now(timezone.utc).isoformat(),
        "amount": amount,
        "currency": "RUB",
        "direction": direction,
        "transaction_type": rng.choice(TRANSACTION_TYPES),
        "category": rng.choice(CATEGORIES),
        "counterparty_id": str(uuid.uuid4()),
        "counterparty_name": f"ООО {rng.randint(1000, 9999)}",
        "counterparty_bank": rng.choice(COUNTERPARTY_BANKS),
        "payment_purpose": "Оплата по договору",
        "channel": rng.choice(CHANNELS),
        "status": rng.choice(STATUSES),
        "balance_before": balance_before,
        "balance_after": round(balance_after, 2),
        "is_cash_withdrawal": int(rng.random() < 0.05),
        "is_internal_transfer": int(rng.random() < 0.1),
        "is_anomaly": is_anomaly,
    }


def produce(producer, count: int) -> None:
    """Генерируем count транзакций и отправляем в Kafka."""
    for _ in range(count):
        is_anomaly = rng.random() < config.anomaly_rate
        if is_anomaly:
            business = state.get_anomaly_business(rng)
        else:
            business = state.get_random_business(rng)

        if not business:
            continue

        event = _make_transaction(business, is_anomaly)
        producer.send(
            config.topic_transactions,
            key=business.business_id.encode(),
            value=json.dumps(event).encode(),
        )
