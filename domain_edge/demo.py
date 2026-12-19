"""Invented listings so the UI can be explored without a token. Not real domains for sale."""
from datetime import datetime, timedelta, timezone

from .models import Listing

# name, min bid, appraisal, last sale, hours left, bids, extensions taken, searches
ROWS = [
    ("tidelamp.com", 12, 2400, 9000, 5, 7, 6, 1900),
    ("brightkiln.com", 45, 3100, None, 30, 4, 3, 800),
    ("quartzfern.net", 9, 700, None, 3, 0, 1, 0),
    ("best-loan-4u-online.info", 3, 150, None, 8, 1, 0, 100),
    ("mossgate.com", 900, 5200, 4000, 12, 14, 7, 2500),
    ("paperotter.org", 15, None, None, 50, 0, 0, 0),
]


def listings() -> list[Listing]:
    now = datetime.now(timezone.utc)
    return [Listing(id=f"sample:{name}", name=name, min_bid=bid, renew_price=13.0,
                    godaddy_value=value, last_sold_price=sold, end=now + timedelta(hours=hours),
                    bid_count=bids, extensions_taken=ext, keyword_searches=searches,
                    source="sample")
            for name, bid, value, sold, hours, bids, ext, searches in ROWS]
