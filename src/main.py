"""
Generator Service — точка входа.

Порядок работы:
  1. Seed: генерируем справочники и пишем в PostgreSQL
  2. Loop: каждый emit_interval_sec генерируем батч событий
     и раскидываем по топикам Kafka пропорционально весам
"""
import logging
import math
import time

from kafka import KafkaProducer
from kafka.errors import NoBrokersAvailable

from config import config
from seed.seed import run_seed
from producers import transactions, service_events, sessions, ux_events, support_tickets
import state as _state

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("generator")


def make_producer(retries: int = 10, delay: int = 5) -> KafkaProducer:
    """Создаём продюсера с повторными попытками — Kafka может стартовать позже."""
    for attempt in range(1, retries + 1):
        try:
            producer = KafkaProducer(
                bootstrap_servers=config.kafka_bootstrap_servers,
                acks="all",
                retries=3,
                linger_ms=50,
                batch_size=16_384,
            )
            log.info("Kafka producer connected.")
            return producer
        except NoBrokersAvailable:
            log.warning("Kafka not available, attempt %d/%d, retry in %ds...", attempt, retries, delay)
            time.sleep(delay)
    raise RuntimeError("Could not connect to Kafka after %d attempts" % retries)


def emit_batch(producer: KafkaProducer) -> None:
    """Один батч — распределяем события по весам."""
    n = config.batch_size

    counts = {
        "transactions":    math.floor(n * config.weight_transactions),
        "service_events":  math.floor(n * config.weight_service_events),
        "sessions":        math.floor(n * config.weight_sessions),
        "ux_events":       math.floor(n * config.weight_ux_events),
        "support_tickets": math.floor(n * config.weight_support_tickets),
    }

    transactions.produce(producer, counts["transactions"])
    service_events.produce(producer, counts["service_events"])
    sessions.produce(producer, counts["sessions"])
    ux_events.produce(producer, counts["ux_events"])
    support_tickets.produce(producer, counts["support_tickets"])

    producer.flush()
    log.debug(
        "Batch sent: tx=%d svc=%d sess=%d ux=%d tickets=%d",
        counts["transactions"], counts["service_events"],
        counts["sessions"], counts["ux_events"], counts["support_tickets"],
    )


def main() -> None:
    log.info("=== Generator Service starting ===")
    log.info("Config: batch_size=%d, interval=%.1fs, anomaly_rate=%.2f",
             config.batch_size, config.emit_interval_sec, config.anomaly_rate)

    log.info("Running seed...")
    run_seed()
    log.info("Seed complete: %d businesses, %d clients",
             len(_state.state.businesses),
             len(_state.state.clients))

    producer = make_producer()

    log.info("Starting emit loop (interval=%.1fs)...", config.emit_interval_sec)
    batch_num = 0
    while True:
        try:
            emit_batch(producer)
            batch_num += 1
            if batch_num % 60 == 0:
                log.info("Batches sent: %d | active_sessions: %d",
                         batch_num, len(_state.state.active_sessions))
        except Exception as e:
            log.error("Error in emit loop: %s", e, exc_info=True)

        time.sleep(config.emit_interval_sec)


if __name__ == "__main__":
    main()
