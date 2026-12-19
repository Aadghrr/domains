"""Heuristic expected-value model. Uncalibrated: the weights are judgement calls."""
import math
from datetime import datetime, timedelta, timezone

from .models import Listing, Score, Settings

APPRAISAL_WEIGHT = 0.3   # automated appraisals run well above what names fetch
LAST_SALE_WEIGHT = 0.7
BASE_SALE_CHANCE = 0.015  # per year, low end of published sell-through estimates
TLD_FACTOR = {"com": 1.0, "ai": 1.0, "net": 0.6, "org": 0.6, "io": 0.6}
OTHER_TLD_FACTOR = 0.3
DEFAULT_RENEWAL = 12.0
CLOSING_SOON = timedelta(hours=24)
STALE_AFTER = timedelta(hours=1)


def _value(listing: Listing) -> float | None:
    estimates = [v * w for v, w in ((listing.godaddy_value, APPRAISAL_WEIGHT),
                                    (listing.estibot_value, APPRAISAL_WEIGHT),
                                    (listing.last_sold_price, LAST_SALE_WEIGHT))
                 if v and v > 0]
    return math.prod(estimates) ** (1 / len(estimates)) if estimates else None


def _sale_chance(listing: Listing) -> tuple[float, list[str]]:
    label, _, tld = listing.name.lower().partition(".")
    factors = [(TLD_FACTOR.get(tld, OTHER_TLD_FACTOR), f".{tld} demand")]
    if len(label) <= 8:
        factors.append((1.5, "short name"))
    elif len(label) > 15:
        factors.append((0.5, "long name"))
    if "-" in label or any(c.isdigit() for c in label):
        factors.append((0.4, "hyphen or digit"))
    if (listing.keyword_searches or 0) >= 1000:
        factors.append((1.4, "searched keyword"))
    if (listing.extensions_taken or 0) >= 5:
        factors.append((1.5, "taken in other extensions"))
    if (listing.bid_count or 0) >= 5:
        factors.append((1.3, "others are bidding"))
    chance = BASE_SALE_CHANCE * math.prod(f for f, _ in factors)
    reasons = [f"{'+' if f > 1 else '-'} {why}" for f, why in factors if f != 1]
    return min(max(chance, 0.002), 0.15), reasons


def score(listing: Listing, settings: Settings, offer: float | None = None,
          now: datetime | None = None) -> Score:
    now = now or datetime.now(timezone.utc)
    result = Score(value=_value(listing))
    result.sale_chance, result.reasons = _sale_chance(listing)
    entry = listing.entry_price
    renew = listing.renew_price
    if renew is None:
        renew = DEFAULT_RENEWAL
        result.reasons.append(f"renewal price unknown, assumed ${DEFAULT_RENEWAL:.0f}")

    unsold = 1 - result.sale_chance
    renewals = renew * sum(unsold ** year for year in range(settings.hold_years))
    net = 1 - settings.commission
    if result.value is None:
        result.reasons.append("no value data (no appraisal or past sale)")
    else:
        revenue = (1 - unsold ** settings.hold_years) * result.value * net
        result.max_bid = max(revenue / (1 + settings.required_return) - renewals, 0)
        if entry is not None:
            result.cost = entry + renewals
            result.profit = revenue - result.cost

    if offer and entry is not None:
        gain = offer * net - entry - renew
        if gain > 0:
            result.arbitrage = gain
            result.max_bid = max(result.max_bid, offer * net / (1 + settings.required_return) - renew)
            result.reasons.append("+ verified higher offer elsewhere")

    if entry is None:
        result.reasons.append("no price listed")
    elif entry > settings.budget:
        result.reasons.append("over your budget")
    elif entry > result.max_bid:
        result.reasons.append("price is above the maximum bid")
    elif listing.fetched and now - listing.fetched > STALE_AFTER:
        result.verdict = "Watch"
        result.reasons.append("price is over an hour old: refresh before bidding")
    elif listing.end and listing.end - now <= CLOSING_SOON:
        result.verdict = "Buy"
    else:
        result.verdict = "Watch"
        result.reasons.append("price may still rise before close")
    return result
