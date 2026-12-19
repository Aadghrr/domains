from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Listing:
    id: str
    name: str
    price: float | None = None
    min_bid: float | None = None
    start_price: float | None = None
    renew_price: float | None = None
    bid_count: int | None = None
    end: datetime | None = None
    url: str | None = None
    status: str = "active"
    estibot_value: float | None = None
    godaddy_value: float | None = None
    last_sold_price: float | None = None
    extensions_taken: int | None = None
    keyword_searches: int | None = None
    source: str = "namecheap"
    fetched: datetime | None = None  # when the price was read

    @property
    def entry_price(self) -> float | None:
        """What it takes to get in right now."""
        for value in (self.min_bid, self.price, self.start_price):
            if value is not None:
                return value
        return None


@dataclass
class Settings:
    budget: float = 500
    hold_years: int = 2
    commission: float = 0.15
    required_return: float = 0.3


@dataclass
class Score:
    verdict: str = "Skip"
    value: float | None = None
    sale_chance: float = 0.0
    cost: float | None = None
    profit: float | None = None
    max_bid: float = 0.0
    arbitrage: float | None = None
    reasons: list[str] = field(default_factory=list)
