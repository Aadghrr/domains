# Domain Edge

A local web UI that scores domain auctions for likely profit.

```
uv sync
NAMECHEAP_API_TOKEN=... uv run python -m domain_edge   # http://127.0.0.1:8765
uv run pytest
```

Data sources:
- **Namecheap Market Auctions API** (needs a token and a verified phone on the account).
  Loads up to 10 pages of the auctions closing soonest. The app only reads; it never bids.
- **CSV upload**, e.g. Namecheap's "Export all current domain auctions to CSV".
- **Sample data**, invented, to explore the UI.

## How the score works
- Resale value: discounted GoDaddy/Estibot appraisals and past sale price (geometric mean).
- Sale chance per year: 1.5% base, adjusted for extension, length, hyphens/digits, search volume,
  other extensions taken and bids.
- Max bid: expected sale revenue after commission, divided by (1 + required return), less renewals.
- Buy: price is within the max bid and the auction closes within 24h. Watch: within max bid, more time left or the price is over an hour old.
- Arbitrage: only from offers you have verified and typed in.

These weights are judgement calls and have **not** been calibrated against real sales.
Not financial advice.
