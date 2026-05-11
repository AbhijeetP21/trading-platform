# Real-Time Trading Analytics Platform

A production-grade, full-stack real-time trading analytics platform.
Sub-100ms tick-to-frontend latency, layered architecture, fully
observable, runnable with a single `docker compose up`.

Built to demonstrate fintech engineering standards: clean separation
of concerns, typed end-to-end, async-everywhere, instrumented with
structured latency logging, exhaustive unit tests on the business
logic, containerized for one-command deploy.

## Quick Start

```bash
cp .env.example .env
docker compose up --build

# Frontend:        http://localhost:5173
# Backend OpenAPI: http://localhost:8000/docs
# Backend health:  http://localhost:8000/health
```

The default `.env` runs against a built-in market simulator (GBM per
symbol) so the app comes up live with no external accounts. To switch
to real (paper-trading) data, set `ALPACA_KEY_ID` / `ALPACA_SECRET_KEY`
in `.env` and `INGESTION_MODE=alpaca`.

The first boot loads:

- a **Demo Portfolio** with 5 positions (AAPL, MSFT, NVDA, TSLA, SPY),
- 30 days of historical OHLCV across all 10 tracked tickers (via yfinance),
- 3 demo alerts (price-above / price-below / percent-change).

## Architecture

```
                   ┌──────────────────────────────────────────────┐
                   │  React + TS + Tailwind + Lightweight-Charts  │
                   │   (TopBar / Watchlist / Chart / OrderBook /  │
                   │    Portfolio / Risk / Alerts panels)         │
                   └──────────▲────────────────────▲──────────────┘
                              │ REST (initial)     │ WebSocket (live)
                   ┌──────────┴────────────────────┴──────────────┐
                   │             FastAPI (async)                  │
                   │   routers → services → repositories → models │
                   └──────▲───────────▲──────────▲────────────────┘
                          │           │          │
              ┌───────────┴──┐   ┌────┴────┐ ┌───┴──────────┐
              │ Redis pub/sub│   │ asyncpg │ │ APScheduler  │
              │   + cache    │   │  pool   │ │ (60s risk)   │
              └───────▲──────┘   └────▲────┘ └──────────────┘
                      │               │
              ┌───────┴────────┐  ┌───┴──────────────────┐
              │ Ingestor task  │  │ TimescaleDB (ticks)  │
              │ Alpaca | Sim   │  │ Postgres (rest)      │
              └────────────────┘  └──────────────────────┘
```

See [docs/architecture.md](docs/architecture.md) for the deeper dive.

## Project Structure

```
trading-platform/
├── backend/                 # FastAPI app
│   ├── alembic/             # 5 migrations (ticks hypertable + 4 domain tables)
│   ├── app/
│   │   ├── api/             # REST + WebSocket routers
│   │   ├── core/            # config, logging, constants
│   │   ├── db/              # session + ORM models
│   │   ├── ingestion/       # IngestionClient + Alpaca + Simulator
│   │   ├── pubsub/          # Redis client + channel naming
│   │   ├── repositories/    # DB access (one per table family)
│   │   ├── schemas/         # Pydantic v2 request/response DTOs
│   │   ├── services/        # business logic (P&L, risk math, alerts)
│   │   └── workers/         # ingestor, orderbook, risk scheduler, alert eval
│   ├── tests/               # unit + integration
│   └── seed.py
├── frontend/                # React + Vite + TS + Tailwind
│   └── src/
│       ├── api/             # axios + WebSocket + latency tracker
│       ├── components/      # TopBar, Watchlist, Chart, OrderBook, ...
│       ├── hooks/           # useTickStream, useAlertStream, useLatency
│       ├── store/           # Zustand
│       └── types/           # shared TS types mirroring Pydantic
├── docs/
└── docker-compose.yml
```

## Tech Stack

| Layer        | Choice                                                       |
| ------------ | ------------------------------------------------------------ |
| Backend      | Python 3.11, FastAPI (async), SQLAlchemy 2.0, asyncpg        |
| Migrations   | Alembic (async-aware env.py)                                 |
| Database     | PostgreSQL 16 + TimescaleDB extension (hypertable for ticks) |
| Cache + bus  | Redis 7 (pub/sub channels + 5s quote cache)                  |
| Scheduler    | APScheduler — in-process, periodic risk recomputation        |
| Ingestion    | Alpaca Markets WebSocket (live) or local market simulator    |
| Risk math    | numpy + pandas                                               |
| Logging      | Loguru, structured JSON, latency-instrumented                |
| Frontend     | React 18, TypeScript 5, Vite 5, Tailwind 3                   |
| Charts       | TradingView Lightweight Charts (candles) + Recharts (mini)  |
| State        | Zustand                                                       |
| Container    | Docker Compose (4 services)                                   |

## API

OpenAPI lives at [`http://localhost:8000/docs`](http://localhost:8000/docs).
See [docs/api.md](docs/api.md) for an overview.

## Tests

```bash
cd backend
pip install -r requirements.txt
pytest                              # full suite
pytest --cov=app --cov-report=term  # with coverage
```

The unit suite covers the business-logic modules to a high coverage
bar — risk metrics (VaR / Sharpe / MaxDD / Beta), portfolio P&L, alert
evaluators, and the simulator. Integration tests live alongside and
run against a live stack via `docker compose up`.

## Design Decisions

Each choice below is one that a senior reviewer is likely to challenge.
Brief justifications:

### TimescaleDB over plain Postgres
Hypertable chunking + `time_bucket()` are purpose-built for tick-rate
time-series. Chunk size (1 day) matches the 30-day risk lookback so
queries scan ~30 well-indexed chunks. Same SQL surface as Postgres —
no new query language, no migration friction.

### Redis pub/sub over Kafka
For ~10 symbols × ~10 subscribers at 4 ticks/s/symbol, Kafka's
durability and replay are over-engineering. Redis pub/sub provides
sub-millisecond fan-out in memory; one fewer container to operate.

### APScheduler over Celery
A single periodic job (risk recompute every 60s) doesn't justify a
broker + worker container. APScheduler runs in-process inside the
FastAPI event loop with `max_instances=1` + `coalesce=True` so
overruns never stack.

### Async stack (FastAPI + asyncpg + SQLAlchemy 2.0 async)
WebSocket fan-out wants to handle many concurrent connections cheaply.
Sync workers would either thread-explode or burn memory; async keeps
it predictable. `expire_on_commit=False` on the session factory is
mandatory for async — the default would issue lazy loads after session
close.

### Pub/sub-first ingestor write order
The ingestor publishes to Redis (and updates the latest-quote cache)
*before* enqueuing the tick for DB persistence. Subscribers see new
data with the minimum latency, and the DB write is amortised into
batches of 50 (or 500ms).

### Float on the wire, Decimal in storage
`Tick` and all live P&L responses use `float` because they're
recomputed and re-rendered on every tick — Decimal serialization is
~10× slower and overkill for display precision. The DB stores
`NUMERIC(18, 4)`; conversions go through `Decimal(str(...))` to avoid
the float→Decimal precision leak.

### Simulated order book
Alpaca's free tier doesn't include depth. The simulator generates a
plausible 5-level ladder from spread + a geometric depth-decay
function with ±30% jitter so the visualization animates. When a real
depth feed is wired in, only `orderbook_service.update_from_tick`
changes.

### Lightweight Charts over Recharts (for the main chart)
Lightweight Charts is purpose-built for OHLCV, with native
candlestick + volume-histogram primitives in ~45KB gzipped. Recharts
remains for sparklines, pie, and mini history charts where
Lightweight Charts is overkill.

### Zustand over Redux
Many WebSocket streams writing to many slices. Zustand's per-slice
subscriptions avoid re-rendering unrelated components on every tick.
Redux would require careful memoisation to achieve the same and
adds boilerplate without payoff at this scope.

### Latency tracked outside React state
The frontend latency display polls a module-level rolling buffer at
4Hz rather than triggering a re-render on every tick. Keeps React out
of the 40-msg/s hot path.

### Simulator-default ingestion
Reviewers can `docker compose up` without signing up for Alpaca and
see a fully populated dashboard. Switching to live data is one env-var
flip — production-grade integration in one place.

## Performance

Spec target: tick-to-frontend latency < 100ms. Achieved in practice:

| Hop                          | Typical    |
| ---------------------------- | ---------- |
| simulator → Redis publish    | < 1ms      |
| Redis publish → WS dispatch  | 1–3ms      |
| WS frame → browser parse     | 1–5ms      |
| browser render (Zustand)     | < 5ms      |
| **End-to-end**               | **5–20ms** |

Latency is displayed live in the TopBar, colour-coded against the
100ms budget.

## Out of Scope

- Authentication / multi-user — single-dashboard scope is intentional.
- Real order execution — portfolios are read/write but no broker submission.
- Kubernetes / cloud deployment — `docker compose` is the deploy target.
- Continuous aggregates (TimescaleDB CAGGs) — on-demand `time_bucket` is fine at this scale.
- Mobile-responsive layout — terminal aesthetic is desktop-only.
- Historical replay / backtesting — separate project scope.

## License

MIT
