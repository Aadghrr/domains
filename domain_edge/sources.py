"""Listing sources: the official Namecheap Market Auctions API and its CSV export."""
import csv
import io
import math
import re
from datetime import datetime, timezone

import httpx

from .models import Listing

API = "https://aftermarketapi.namecheap.com/client/api"


class SourceError(Exception):
    pass


def _number(value) -> float | None:
    try:
        number = float(str(value).replace("$", "").replace(",", "").strip())
    except ValueError:
        return None
    return number if math.isfinite(number) and number >= 0 else None


def _date(value) -> datetime | None:
    try:
        date = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return date if date.tzinfo else date.replace(tzinfo=timezone.utc)


# field -> accepted column / JSON key names, lowercased with punctuation removed
ALIASES = {
    "name": ("name", "domain", "domainname"),
    "url": ("url", "permalink", "link"),
    "price": ("price", "currentprice"),
    "min_bid": ("minbid",),
    "start_price": ("startprice",),
    "renew_price": ("renewprice", "renewalprice"),
    "bid_count": ("bidcount", "bids"),
    "end": ("enddate", "auctionenddate", "endtime"),
    "status": ("status",),
    "estibot_value": ("estibotvalue",),
    "godaddy_value": ("godaddyvalue",),
    "last_sold_price": ("lastsoldprice",),
    "extensions_taken": ("extensionstaken",),
    "keyword_searches": ("keywordsearchcount",),
}


def _listing(row: dict, sale_id: str | None = None) -> Listing | None:
    row = {re.sub(r"[^a-z0-9]", "", str(k).lower()): v for k, v in row.items()}
    raw = {}
    for field, names in ALIASES.items():
        raw[field] = next((row[n] for n in names if row.get(n) not in (None, "")), None)
    name = str(raw.pop("name") or "").strip().lower()
    if not name:
        return None
    url = str(raw.pop("url") or "")
    end, status = raw.pop("end"), raw.pop("status")
    numbers = {k: _number(v) for k, v in raw.items()}
    for key in ("bid_count", "extensions_taken", "keyword_searches"):
        numbers[key] = None if numbers[key] is None else int(numbers[key])
    return Listing(id=sale_id or f"csv:{name}", name=name, end=_date(end),
                   url=url if url.startswith("https://") else None,
                   status=str(status or "active").lower(),
                   source="namecheap" if sale_id else "csv", **numbers)


def parse_csv(text: str) -> list[Listing]:
    try:
        reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
        headers = {re.sub(r"[^a-z0-9]", "", h.lower()) for h in reader.fieldnames or []}
        if not headers & set(ALIASES["name"]):
            raise SourceError("No domain column found. Expected a header such as 'name' or 'domain'.")
        return [x for row in reader if (x := _listing(row))]
    except csv.Error as error:
        raise SourceError(f"Could not read a domain list from that file: {error}") from error


class NamecheapClient:
    """Read-only: issues GET requests only, never bids."""

    def __init__(self, token: str, http: httpx.Client | None = None):
        self.token = token
        self.http = http or httpx.Client(timeout=30)

    def _get(self, path: str, **params) -> dict:
        try:
            response = self.http.get(API + path, params=params,
                                     headers={"Authorization": f"Bearer {self.token}"})
        except (httpx.HTTPError, ValueError) as error:
            raise SourceError(f"Could not reach Namecheap ({type(error).__name__}).") from error
        if response.status_code == 401:
            raise SourceError("Namecheap rejected the API token.")
        if response.status_code == 403:
            try:
                code = str(response.json()["code"])
            except (ValueError, KeyError, TypeError):
                code = "no reason given"
            hint = (" The account needs a verified phone number: verify it at namecheap.com/market."
                    if code == "ERR_PHONE_NOT_VERIFIED" else "")
            raise SourceError(f"Namecheap refused access ({code}).{hint}")
        if response.status_code != 200:
            raise SourceError(f"Namecheap returned HTTP {response.status_code}.")
        try:
            body = response.json()
            if not isinstance(body, dict):
                raise ValueError
        except ValueError as error:
            raise SourceError("Namecheap sent an unexpected response.") from error
        return body

    def active(self, max_pages: int = 10) -> list[Listing]:
        """Auctions closing soonest."""
        found, cursor = [], None
        now = int(datetime.now(timezone.utc).timestamp())
        for _ in range(max_pages):
            params = {"orderBy": "end_time", "direction": "asc", "endDate": f"{now}_"}
            if cursor:
                params["cursor"] = cursor
            body = self._get("/sales", **params)
            items = body.get("items")
            if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
                raise SourceError("Namecheap sent an unexpected response.")
            found += [x for item in items if (x := _listing(item, item.get("id")))]
            cursor = body.get("nextCursor")
            if not body.get("hasMore") or not cursor:
                break
        return found

    def get(self, sale_id: str) -> Listing:
        listing = _listing(self._get(f"/sales/{sale_id}"), sale_id)
        if listing is None:
            raise SourceError("Namecheap sent an unexpected response.")
        return listing
