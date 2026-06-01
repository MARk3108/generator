"""
Генерация справочников при старте:
  - business_clients + business_accounts → PostgreSQL
  - clients → PostgreSQL
Заполняет state.businesses и state.clients для продюсеров.
"""
import uuid
import random
import logging
from datetime import date, timedelta

import psycopg2
from faker import Faker

from config import config
from state import state, BusinessInfo, ClientInfo

log = logging.getLogger(__name__)
fake = Faker("ru_RU")
rng = random.Random()

# ── Справочники ────────────────────────────────────────────────

INDUSTRIES = [
    "Розничная торговля", "Общепит", "IT-услуги", "Строительство",
    "Логистика", "Медицина", "Образование", "Производство",
    "Сельское хозяйство", "Туризм",
]
TAX_REGIMES = ["УСН доходы", "УСН доходы-расходы", "ОСНО", "ПСН", "НПД"]
TARIFFS = ["Старт", "Бизнес", "Премиум", "Корпоративный"]
REGIONS = [
    "Москва", "Санкт-Петербург", "Новосибирск", "Екатеринбург",
    "Казань", "Краснодар", "Нижний Новгород", "Челябинск",
]
SEGMENTS_BUSINESS = ["маленький", "средний"]
SEGMENTS_CLIENT = ["физ. лицо", "МСБ", "корп."]
CHANNELS = ["mobile", "web", "api", "branch"]
PRODUCTS = ["дебетовая карта", "кредитная карта", "вклад", "расчётный счёт"]
PLANS = ["базовый", "стандарт", "премиум"]

# Базовые диапазоны оборотов по сегменту (в рублях/день)
BASELINE_RANGES = {
    "маленький": (50_000,  500_000),
    "средний":   (500_000, 5_000_000),
}


def _random_date(start_year: int = 2020, end_year: int = 2023) -> date:
    start = date(start_year, 1, 1)
    end = date(end_year, 12, 31)
    return start + timedelta(days=rng.randint(0, (end - start).days))


def seed_businesses(conn) -> None:
    """Генерируем business_clients + business_accounts, пишем в PG."""
    log.info("Seeding %d businesses...", config.num_businesses)
    cur = conn.cursor()

    # Проверяем — может уже засеяно
    cur.execute("SELECT COUNT(*) FROM business_clients")
    if cur.fetchone()[0] >= config.num_businesses:
        log.info("Businesses already seeded, loading from DB...")
        _load_businesses(cur)
        return

    anomaly_count = max(1, int(config.num_businesses * config.anomaly_rate * 2))
    anomaly_indices = set(rng.sample(range(config.num_businesses), anomaly_count))

    for i in range(config.num_businesses):
        business_id = str(uuid.uuid4())
        segment = rng.choice(SEGMENTS_BUSINESS)
        lo, hi = BASELINE_RANGES[segment]
        baseline_inflow = rng.uniform(lo, hi)
        baseline_outflow = baseline_inflow * rng.uniform(0.7, 0.95)

        cur.execute("""
            INSERT INTO business_clients
              (business_id, company_name, inn, industry, segment,
               registration_date, region, tax_regime,
               annual_revenue_estimate, current_tariff, is_active)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT DO NOTHING
        """, (
            business_id,
            fake.company(),
            str(rng.randint(1000000000, 9999999999)),
            rng.choice(INDUSTRIES),
            segment,
            _random_date(),
            rng.choice(REGIONS),
            rng.choice(TAX_REGIMES),
            round(baseline_inflow * 365, 2),
            rng.choice(TARIFFS),
            True,
        ))

        # Счета
        num_accounts = rng.randint(*config.accounts_per_business)
        account_ids = []
        for _ in range(num_accounts):
            account_id = str(uuid.uuid4())
            cur.execute("""
                INSERT INTO business_accounts
                  (account_id, business_id, account_number, account_type,
                   currency, status, open_date, current_balance, average_monthly_balance)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT DO NOTHING
            """, (
                account_id,
                business_id,
                f"40702810{rng.randint(10**12, 10**13 - 1)}",
                "checking",
                "RUB",
                "активный",
                _random_date(),
                round(rng.uniform(10_000, baseline_inflow * 2), 2),
                round(baseline_inflow * 0.5, 2),
            ))
            account_ids.append(account_id)

        state.businesses.append(BusinessInfo(
            business_id=business_id,
            segment=segment,
            account_ids=account_ids,
            baseline_inflow=baseline_inflow,
            baseline_outflow=baseline_outflow,
            is_anomaly_target=(i in anomaly_indices),
        ))

    conn.commit()
    log.info("Seeded %d businesses.", len(state.businesses))


def seed_clients(conn) -> None:
    """Генерируем clients, пишем в PG."""
    log.info("Seeding %d clients...", config.num_clients)
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM clients")
    if cur.fetchone()[0] >= config.num_clients:
        log.info("Clients already seeded, loading from DB...")
        _load_clients(cur)
        return

    # Загружаем service_ids из PG
    cur.execute("SELECT service_id FROM ecosystem_services WHERE is_active = TRUE")
    all_service_ids = [str(r[0]) for r in cur.fetchall()]
    state.service_ids = all_service_ids

    cur.execute("SELECT funnel_id FROM funnel_definitions WHERE is_active = TRUE")
    state.funnel_ids = [str(r[0]) for r in cur.fetchall()]

    anomaly_count = max(1, int(config.num_clients * config.anomaly_rate * 2))
    anomaly_indices = set(rng.sample(range(config.num_clients), anomaly_count))

    for i in range(config.num_clients):
        client_id = str(uuid.uuid4())
        # Каждый клиент активно использует от 2 до 6 сервисов
        num_services = rng.randint(2, min(6, len(all_service_ids)))
        active_services = rng.sample(all_service_ids, num_services)

        cur.execute("""
            INSERT INTO clients
              (client_id, full_name, segment, region, registration_date,
               primary_product, subscription_plan, is_active)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT DO NOTHING
        """, (
            client_id,
            fake.name(),
            rng.choice(SEGMENTS_CLIENT),
            rng.choice(REGIONS),
            _random_date(),
            rng.choice(PRODUCTS),
            rng.choice(PLANS),
            True,
        ))

        state.clients.append(ClientInfo(
            client_id=client_id,
            segment=rng.choice(SEGMENTS_CLIENT),
            active_service_ids=active_services,
            baseline_sessions_per_day=rng.uniform(0.5, 5.0),
            is_anomaly_target=(i in anomaly_indices),
        ))

    conn.commit()
    log.info("Seeded %d clients.", len(state.clients))


def _load_businesses(cur) -> None:
    """Загружаем уже существующие бизнесы из PG в state."""
    cur.execute("SELECT business_id, segment FROM business_clients WHERE is_active = TRUE")
    businesses = cur.fetchall()
    for business_id, segment in businesses:
        cur.execute(
            "SELECT account_id FROM business_accounts WHERE business_id = %s AND status = 'активный'",
            (str(business_id),)
        )
        account_ids = [str(r[0]) for r in cur.fetchall()]
        lo, hi = BASELINE_RANGES.get(segment, (100_000, 1_000_000))
        state.businesses.append(BusinessInfo(
            business_id=str(business_id),
            segment=segment,
            account_ids=account_ids,
            baseline_inflow=rng.uniform(lo, hi),
            baseline_outflow=rng.uniform(lo * 0.7, hi * 0.95),
            is_anomaly_target=rng.random() < config.anomaly_rate * 2,
        ))


def _load_clients(cur) -> None:
    """Загружаем уже существующих клиентов из PG в state."""
    cur.execute("SELECT service_id FROM ecosystem_services WHERE is_active = TRUE")
    all_service_ids = [str(r[0]) for r in cur.fetchall()]
    state.service_ids = all_service_ids

    cur.execute("SELECT funnel_id FROM funnel_definitions WHERE is_active = TRUE")
    state.funnel_ids = [str(r[0]) for r in cur.fetchall()]

    cur.execute("SELECT client_id FROM clients WHERE is_active = TRUE")
    for (client_id,) in cur.fetchall():
        num_services = rng.randint(2, min(6, len(all_service_ids)))
        state.clients.append(ClientInfo(
            client_id=str(client_id),
            segment=rng.choice(SEGMENTS_CLIENT),
            active_service_ids=rng.sample(all_service_ids, num_services),
            baseline_sessions_per_day=rng.uniform(0.5, 5.0),
            is_anomaly_target=rng.random() < config.anomaly_rate * 2,
        ))


def run_seed() -> None:
    """Точка входа — вызывается из main.py один раз при старте."""
    conn = psycopg2.connect(config.postgres_dsn)
    try:
        seed_businesses(conn)
        seed_clients(conn)
    finally:
        conn.close()
