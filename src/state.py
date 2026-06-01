"""
Глобальное состояние генератора.
Заполняется один раз при seed, используется всеми продюсерами.
"""
from dataclasses import dataclass, field
from typing import Optional

@dataclass
class BusinessInfo:
    business_id: str
    segment: str                # малый / средний
    account_ids: list[str]
    baseline_inflow: float      # нормальный дневной приток
    baseline_outflow: float     # нормальное дневное списание
    is_anomaly_target: bool = False   # помечаем ~5% для аномалий


@dataclass
class ClientInfo:
    client_id: str
    segment: str                # физ. лицо / МСБ / корп.
    active_service_ids: list[str]    # сервисы которыми пользуется
    baseline_sessions_per_day: float
    is_anomaly_target: bool = False


@dataclass
class GeneratorState:
    businesses: list[BusinessInfo] = field(default_factory=list)
    clients: list[ClientInfo] = field(default_factory=list)
    service_ids: list[str] = field(default_factory=list)
    funnel_ids: list[str] = field(default_factory=list)

    active_sessions: dict[str, str] = field(default_factory=dict)

    def get_random_business(self, rng) -> Optional[BusinessInfo]:
        if not self.businesses:
            return None
        return rng.choice(self.businesses)

    def get_random_client(self, rng) -> Optional[ClientInfo]:
        if not self.clients:
            return None
        return rng.choice(self.clients)

    def get_anomaly_business(self, rng) -> Optional[BusinessInfo]:
        targets = [b for b in self.businesses if b.is_anomaly_target]
        return rng.choice(targets) if targets else self.get_random_business(rng)

    def get_anomaly_client(self, rng) -> Optional[ClientInfo]:
        targets = [c for c in self.clients if c.is_anomaly_target]
        return rng.choice(targets) if targets else self.get_random_client(rng)


state = GeneratorState()
