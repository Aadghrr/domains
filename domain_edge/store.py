import json
import sqlite3
from contextlib import closing
from dataclasses import asdict
from datetime import datetime, timezone

from .models import Listing, Settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS listings (id TEXT PRIMARY KEY, name TEXT, data TEXT);
CREATE INDEX IF NOT EXISTS listings_name ON listings (name);
CREATE TABLE IF NOT EXISTS settings (id INTEGER PRIMARY KEY, data TEXT);
CREATE TABLE IF NOT EXISTS offers (domain TEXT PRIMARY KEY, price REAL, venue TEXT);
CREATE TABLE IF NOT EXISTS picks (listing_id TEXT PRIMARY KEY, name TEXT, max_bid REAL,
    added TEXT, status TEXT DEFAULT 'active', final_price REAL);
"""


class Store:
    def __init__(self, path):
        self.path = path
        with closing(sqlite3.connect(path)) as db:
            db.executescript(SCHEMA)

    def _run(self, sql, rows=((),)):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.row_factory = sqlite3.Row
            if len(rows) == 1:
                return db.execute(sql, rows[0]).fetchall()
            db.executemany(sql, rows)
            return []

    def save_listings(self, listings: list[Listing], replace: bool = False):
        """replace: this is a fresh pull, so drop its source's rows that are not in it."""
        fetched = datetime.now(timezone.utc).isoformat()
        with closing(sqlite3.connect(self.path)) as db, db:
            if replace:
                for source in {x.source for x in listings} or {"namecheap"}:
                    db.execute("DELETE FROM listings WHERE json_extract(data, '$.source') = ?", (source,))
            for x in listings:
                data = asdict(x) | {"end": x.end.isoformat() if x.end else None, "fetched": fetched}
                db.execute("DELETE FROM listings WHERE name = ?", (x.name,))
                db.execute("INSERT OR REPLACE INTO listings VALUES (?, ?, ?)",
                           (x.id, x.name, json.dumps(data)))

    def active(self, now: datetime) -> list[Listing]:
        found = []
        for row in self._run("SELECT data FROM listings"):
            data = json.loads(row["data"])
            data["end"] = data["end"] and datetime.fromisoformat(data["end"])
            data["fetched"] = data.get("fetched") and datetime.fromisoformat(data["fetched"])
            x = Listing(**data)
            if x.status == "active" and (x.end is None or x.end > now):
                found.append(x)
        return found

    def get(self, listing_id: str, now: datetime) -> Listing | None:
        return next((x for x in self.active(now) if x.id == listing_id), None)

    def settings(self) -> Settings:
        rows = self._run("SELECT data FROM settings WHERE id = 1")
        return Settings(**json.loads(rows[0]["data"])) if rows else Settings()

    def save_settings(self, settings: Settings):
        self._run("INSERT OR REPLACE INTO settings VALUES (1, ?)", [(json.dumps(asdict(settings)),)])

    def offers(self) -> dict[str, tuple[float, str]]:
        return {r["domain"]: (r["price"], r["venue"]) for r in self._run("SELECT * FROM offers")}

    def save_offer(self, domain: str, price: float, venue: str):
        self._run("INSERT OR REPLACE INTO offers VALUES (?, ?, ?)",
                  [(domain.strip().lower(), price, venue.strip())])

    def add_pick(self, listing_id: str, name: str, max_bid: float, now: datetime):
        self._run("INSERT OR IGNORE INTO picks (listing_id, name, max_bid, added) VALUES (?, ?, ?, ?)",
                  [(listing_id, name, max_bid, now.isoformat())])

    def picks(self) -> list[dict]:
        return [dict(r) for r in self._run("SELECT * FROM picks ORDER BY added DESC")]

    def update_pick(self, listing_id: str, status: str, final_price: float | None):
        self._run("UPDATE picks SET status = ?, final_price = ? WHERE listing_id = ?",
                  [(status, final_price, listing_id)])
