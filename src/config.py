import os
from dataclasses import dataclass


@dataclass
class Config:
    kafka_bootstrap_servers: str = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
    postgres_dsn: str = os.getenv("POSTGRES_DSN", "postgresql://bank:bank_pass@localhost:5432/bank_registry")

    anomaly_rate: float = float(os.getenv("ANOMALY_RATE", "0.05"))
    emit_interval_sec: float = float(os.getenv("EMIT_INTERVAL_SEC", "1"))
    batch_size: int = int(os.getenv("BATCH_SIZE", "50"))

    # Количество сущностей в справочниках
    num_businesses: int = int(os.getenv("NUM_BUSINESSES", "200"))
    num_clients: int = int(os.getenv("NUM_CLIENTS", "500"))
    accounts_per_business: tuple = (1, 3)   # min/max счетов на бизнес

    # Доли типов событий в батче (сумма = 1.0)
    weight_transactions: float = 0.40
    weight_service_events: float = 0.30
    weight_sessions: float = 0.15
    weight_ux_events: float = 0.10
    weight_support_tickets: float = 0.05

    # Kafka топики
    topic_transactions: str = "transactions"
    topic_service_events: str = "service_events"
    topic_sessions: str = "sessions"
    topic_ux_events: str = "ux_events"
    topic_support_tickets: str = "support_tickets"


config = Config()
