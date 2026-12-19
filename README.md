# Domain Edge

**Know your maximum bid before the auction does.**

Domain Edge is a small web app that runs on your own machine. It looks at domain auctions, estimates what
each name might earn, and tells you plainly: **Buy**, **Watch** or **Skip**. Expect mostly Skips:
most domains never sell, and it would rather say so.

![Auction table with Buy, Watch and Skip verdicts, maximum bids and reasons](docs/images/auctions.png)

<sub>Screenshots show invented sample data.</sub>

## What you get

- **A maximum bid** for every auction, worked back from expected resale after fees and renewals.
- **Reasons, not just verdicts.** Every row says what helped or hurt it.
- **Arbitrage flags** when you enter a higher offer you have verified elsewhere.
- **Paper trading** to test your picks before spending anything.
- **Your settings:** budget, holding period, commission and required return.
- **No automatic bidding.** It only reads.

## Try it in two minutes

You need Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/Aadghrr/domains.git
cd domains
uv sync
uv run python -m domain_edge
```

Open <http://127.0.0.1:8765> and click **Load sample data**. No account needed.

## Use real auctions

| Source | What you need |
|---|---|
| **Pull live auctions** (Namecheap Market Auctions API) | An API token and a verified phone number on your Namecheap account |
| **Upload CSV** | An auction export from [Namecheap Market](https://www.namecheap.com/market/auctions/) |

```bash
NAMECHEAP_API_TOKEN=your-token uv run python -m domain_edge
```

A live pull fetches up to 10 pages of the auctions closing soonest.

> **Not yet proven on live data.** The API client is tested against simulated responses, and CSV upload has
> not been tried with a real export.

## Paper trade first

Press **Paper trade** on any row to record it with today's maximum bid. Later, **Check results** shows whether
that bid would have won. Results can only be checked for auctions pulled from the live API.

![Paper trades showing would have won, outbid, no sale and open](docs/images/paper-trades.png)

## How it decides

| Number | How it is worked out |
|---|---|
| **Resale value** | GoDaddy and Estibot appraisals cut to 30%, past sale price to 70%, combined by geometric mean |
| **Sale chance per year** | 1.5% to start, moved by extension, length, hyphens and digits, search volume, other extensions taken and bids |
| **Maximum bid** | Expected sale revenue after commission, divided by (1 + required return), less renewals |

| Verdict | Meaning |
|---|---|
| **Buy** | Within your budget and maximum bid, and closing within 24 hours |
| **Watch** | Within both, but there is more than 24 hours left or the price is over an hour old |
| **Skip** | Everything else |

**Arbitrage** is separate from **Expected profit**. Profit assumes you hold the name and wait for a buyer, so a row
can show a loss there and still be worth it if your verified offer is good.

## Read this before spending money

The weights above are judgement calls. They have **not** been calibrated against real sales, so treat every
figure as a rough estimate and check a name yourself before bidding. This is not financial advice.

## Development

```bash
uv run pytest
```

| File | Job |
|---|---|
| `domain_edge/sources.py` | Namecheap API and CSV reading |
| `domain_edge/scoring.py` | The money maths |
| `domain_edge/store.py` | SQLite storage |
| `domain_edge/app.py` | Web pages |

Settings via environment: `PORT` (default 8765) and `DOMAIN_EDGE_DB` (default `domain-edge.db`).
The design notes are in [`docs/superpowers`](docs/superpowers).
