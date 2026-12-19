# Domain Edge: design

## Intent
A local web UI that pulls domain auction listings and says which are likely to make
money, to help decide what to buy.

## Goals
- Ranked table of live auctions, Namecheap first; CSV upload as a fallback.
- Per domain: estimated resale value, chance of selling within a year, all-in cost,
  expected profit, maximum bid.
- Verdict Buy / Watch / Skip with reasons. Most should be Skip.
- Arbitrage flag only when a real higher price has been verified elsewhere.
- Paper trading: record picks, compare with how auctions close.

## Non-goals
No automatic bidding. No bypassing bot protection. No hosting or multi-user.

## Approaches
1. Scrape the Namecheap website: no account needed, but it serves a bot challenge
   to scripts. Rejected.
2. Official Market Auctions API (aftermarketapi.namecheap.com): structured data,
   final prices for paper trading; needs a token and a verified phone. **Chosen.**
3. CSV export uploaded by hand: no token, but manual. Kept as fallback.

## How
Python, FastAPI, server-rendered pages, SQLite, bound to 127.0.0.1.

## Builder's calls
- Budget and holding time were not stated: editable settings, default $500 and 2 years.
- Value and sale odds are a transparent heuristic, not a fitted model. It is
  uncalibrated; third-party appraisals are heavily discounted.
- Arbitrage offers are entered by hand (no second verified source is wired up).
