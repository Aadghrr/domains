from datetime import datetime, timedelta, timezone

import pytest

from domain_edge.models import Listing, Settings
from domain_edge.scoring import score

NOW = datetime(2026, 12, 19, 12, tzinfo=timezone.utc)


def make(**kw):
    base = dict(id="1", name="solar.com", min_bid=10.0, renew_price=12.0,
                godaddy_value=3000.0, estibot_value=3000.0, end=NOW + timedelta(hours=2))
    return Listing(**(base | kw))


def test_max_bid_is_discounted_expected_revenue_less_renewals():
    s = score(make(name="abcdefghij.com"), Settings(), now=NOW)
    # value 3000*0.3=900, q=0.015, two years
    p = 1 - 0.985 ** 2
    renew = 12 * (1 + 0.985)
    assert s.value == pytest.approx(900)
    assert s.sale_chance == pytest.approx(0.015)
    assert s.max_bid == pytest.approx(max(p * 900 * 0.85 / 1.3 - renew, 0))
    assert s.profit == pytest.approx(p * 900 * 0.85 - renew - 10)
    assert s.verdict == "Skip"


def strong(**kw):
    return make(last_sold_price=20000.0, extensions_taken=8, keyword_searches=5000, **kw)


def test_buy_when_under_max_bid_and_closing_soon():
    assert score(strong(), Settings(), now=NOW).verdict == "Buy"


def test_watch_when_under_max_bid_but_days_left():
    assert score(strong(end=NOW + timedelta(days=4)), Settings(), now=NOW).verdict == "Watch"


def test_over_budget_is_skipped():
    s = score(strong(min_bid=600.0), Settings(budget=500), now=NOW)
    assert s.verdict == "Skip" and any("budget" in r for r in s.reasons)


@pytest.mark.parametrize("kw,word", [
    (dict(godaddy_value=None, estibot_value=None), "value"),
    (dict(min_bid=None), "price"),
])
def test_missing_data_is_skipped_with_reason(kw, word):
    s = score(make(**kw), Settings(), now=NOW)
    assert s.verdict == "Skip" and any(word in r for r in s.reasons)


def test_hyphens_and_digits_lower_sale_chance():
    a = score(make(name="solar.com"), Settings(), now=NOW)
    b = score(make(name="so-l4r.com"), Settings(), now=NOW)
    assert b.sale_chance < a.sale_chance


def test_verified_offer_above_cost_flags_arbitrage():
    s = score(make(), Settings(), offer=200.0, now=NOW)
    assert s.arbitrage == pytest.approx(200 * 0.85 - 10 - 12)
    assert s.verdict == "Buy"
    assert s.max_bid == pytest.approx(200 * 0.85 / 1.3 - 12)


def test_low_offer_is_not_arbitrage():
    assert score(make(), Settings(), offer=15.0, now=NOW).arbitrage is None


def test_old_prices_are_never_a_buy():
    s = score(strong(fetched=NOW - timedelta(hours=2)), Settings(), now=NOW)
    assert s.verdict == "Watch" and any("refresh" in r for r in s.reasons)
    assert score(strong(fetched=NOW), Settings(), now=NOW).verdict == "Buy"
