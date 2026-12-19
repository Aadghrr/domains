import math
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode, urlsplit

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import PlainTextResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import demo
from .models import Settings
from .scoring import score
from .sources import NamecheapClient, SourceError, parse_csv
from .store import Store

templates = Jinja2Templates(directory=Path(__file__).parent / "templates")
NO_TOKEN = "Set NAMECHEAP_API_TOKEN and restart to pull live auctions, or upload a CSV export."
MAX_UPLOAD = 50 * 1024 * 1024
SHOWN = 200
ORDER = {"Buy": 0, "Watch": 1, "Skip": 2}


def env_client():
    token = os.environ.get("NAMECHEAP_API_TOKEN")
    return NamecheapClient(token) if token else None


def create_app(db_path, client_factory=env_client) -> FastAPI:
    app = FastAPI(title="Domain Edge", docs_url=None, redoc_url=None)
    store = Store(db_path)

    @app.middleware("http")
    async def same_origin_posts(request: Request, call_next):
        """A page on another site must not be able to drive this local app."""
        if request.method == "POST":
            origin = request.headers.get("origin")
            if (request.headers.get("sec-fetch-site") == "cross-site"
                    or origin and urlsplit(origin).netloc != request.headers.get("host")):
                return PlainTextResponse("Cross-site request refused.", status_code=403)
        return await call_next(request)

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

    def back(path="/", message=""):
        return RedirectResponse(path + ("?" + urlencode({"msg": message}) if message else ""), 303)

    def scored(listing, settings, offers):
        offer = offers.get(listing.name)
        return score(listing, settings, offer[0] if offer else None)

    @app.get("/")
    def index(request: Request, msg: str = "", verdict: str = ""):
        settings, offers = store.settings(), store.offers()
        rows = [(x, scored(x, settings, offers), offers.get(x.name))
                for x in store.active(datetime.now(timezone.utc))]
        counts = {v: sum(s.verdict == v for _, s, _ in rows) for v in ORDER}
        rows.sort(key=lambda r: (ORDER[r[1].verdict], r[1].arbitrage is None,
                                 -(r[1].profit if r[1].profit is not None else -math.inf)))
        if verdict in ORDER:
            rows = [r for r in rows if r[1].verdict == verdict]
        return templates.TemplateResponse(request, "index.html", {
            "rows": rows[:SHOWN], "total": len(rows), "counts": counts, "settings": settings,
            "msg": msg,
            "as_of": min((x.fetched for x, _, _ in rows if x.fetched), default=None), "sample": any(x.source == "sample" for x, _, _ in rows)})

    @app.post("/refresh")
    def refresh():
        client = client_factory()
        if client is None:
            return back(message=NO_TOKEN)
        try:
            found = client.active()
        except SourceError as error:
            return back(message=str(error))
        store.save_listings(found, replace=True)
        return back(message=f"Loaded {len(found)} auctions.")

    @app.post("/upload")
    def upload(file: UploadFile = File(...)):
        data = file.file.read(MAX_UPLOAD + 1)
        if len(data) > MAX_UPLOAD:
            return back(message="That file is over 50 MB.")
        try:
            found = parse_csv(data.decode("utf-8", errors="replace"))
        except SourceError as error:
            return back(message=str(error))
        store.save_listings(found, replace=True)
        return back(message=f"Loaded {len(found)} domains from the file.")

    @app.post("/demo")
    def load_demo():
        store.save_listings(demo.listings())
        return back(message="Loaded sample data.")

    @app.post("/settings")
    def save_settings(budget: str = Form(""), hold_years: str = Form(""),
                      commission: str = Form(""), required_return: str = Form("")):
        try:
            new = Settings(float(budget), int(hold_years), float(commission), float(required_return))
            if not (0 < new.budget < 1e9 and 1 <= new.hold_years <= 10
                    and 0 <= new.commission <= 0.9 and 0 <= new.required_return <= 10):
                raise ValueError
        except ValueError:
            return back(message="Settings not saved: budget above 0, years 1-10, "
                                "commission 0-0.9, return 0-10.")
        store.save_settings(new)
        return back(message="Settings saved.")

    @app.post("/offers")
    def add_offer(domain: str = Form(""), price: str = Form(""), venue: str = Form("")):
        try:
            amount = float(price)
            if not (0 < amount < 1e12) or not domain.strip() or not venue.strip():
                raise ValueError
        except ValueError:
            return back(message="Offer not saved: give a domain, a price above 0 and where it is.")
        store.save_offer(domain, amount, venue)
        return back(message="Offer saved.")

    @app.post("/paper")
    def add_pick(listing_id: str = Form(...)):
        now = datetime.now(timezone.utc)
        listing = store.get(listing_id, now)
        if listing is None:
            return back(message="That auction is no longer open.")
        result = scored(listing, store.settings(), store.offers())
        store.add_pick(listing.id, listing.name, result.max_bid, now)
        return back("/paper", f"Recorded {listing.name}.")

    @app.get("/paper")
    def paper(request: Request, msg: str = ""):
        picks = store.picks()
        for pick in picks:
            status, price = pick["status"], pick["final_price"]
            if status == "active":
                pick["result"] = "open"
            elif status == "sold" and price is not None:
                pick["result"] = "would have won" if price < pick["max_bid"] else "outbid"
            else:
                pick["result"] = "no sale"
        return templates.TemplateResponse(request, "paper.html", {"picks": picks, "msg": msg})

    @app.post("/paper/refresh")
    def refresh_picks():
        client = client_factory()
        if client is None:
            return back("/paper", "Checking results needs NAMECHEAP_API_TOKEN.")
        failed, error_text = 0, ""
        for pick in store.picks():
            # CSV and sample picks have no API id to look up
            if pick["status"] != "active" or ":" in pick["listing_id"]:
                continue
            try:
                listing = client.get(pick["listing_id"])
            except SourceError as error:
                failed, error_text = failed + 1, str(error)
                continue
            store.update_pick(pick["listing_id"], listing.status, listing.price)
        message = f"{failed} could not be checked. {error_text}" if failed else "Results updated."
        return back("/paper", message)

    return app
