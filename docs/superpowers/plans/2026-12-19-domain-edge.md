# Domain Edge Implementation Plan

**Goal:** local web UI that scores domain auctions for likely profit.
**Architecture:** sources -> `Listing` -> pure scoring -> SQLite -> FastAPI pages.
**Tech Stack:** Python 3.11+, uv, FastAPI, Jinja2, httpx, SQLite, pytest.
**Spec:** docs/superpowers/specs/2026-12-19-domain-edge-design.md

## Global Constraints
- Bind 127.0.0.1 only. No bidding: the client issues GET requests only.
- Token comes from env `NAMECHEAP_API_TOKEN`; never stored or shown.
- Defaults: budget 500, hold_years 2, commission 0.15, required_return 0.3.

## Review Focus
1. Missing appraisals / blank CSV cells -> Skip with a reason, no crash.
2. Ended auctions in the store -> not listed as buyable.
3. Bad or wrong CSV (no domain column, "$1,200") -> clear message / parsed.
4. API 401/403/network failure -> readable message, stored data kept.
5. Cross-site form POST to the local app -> rejected.

## Tasks (each: failing test, implement, pass, commit)
1. `models.py`, `scoring.py`: `Listing`, `Settings`, `Score`,
   `score(listing, settings, offer=None) -> Score`. Tests `test_scoring.py`.
2. `sources.py`: `parse_csv(text) -> list[Listing]`,
   `NamecheapClient(token, http).active(max_pages)` / `.get(id)`, `SourceError`.
   Tests `test_sources.py`.
3. `store.py`: `Store(path)`: listings, settings, offers, paper picks.
   Tests `test_store.py`.
4. `app.py`, templates, `demo.py`, README: `create_app(db_path, client_factory)`.
   Tests `test_app.py`.
