# Architecture

This document describes the production-grade design of the Real-Time
Trading Analytics Platform. The five-layer architecture mirrors how
production trading systems are commonly organized.

## Layers

```
                   ┌──────────────────────────────────────────────┐
                   │  React + TS + Tailwind + Lightweight-Charts  │
                   └──────────▲────────────────────▲──────────────┘
                              │ REST (initial)     │ WebSocket (live)
                   ┌──────────┴────────────────────┴──────────────┐
                   │             FastAPI (async)                  │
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

### 1. Ingestion

`IngestionClient` is an abstract base; `AlpacaClient` (paper-trading
IEX feed) and `MarketSimulator` (per-symbol GBM) both implement it.
A factory in `services.ingestion_service` picks the right one at
startup based on `INGESTION_MODE` + key presence, with a safe fallback
to the simulator when Alpaca credentials are missing or the
`alpaca-py` package can't be imported.

The simulator is calibrated per ticker (drift and vol from
`SYMBOL_PROFILE`) so SPY and TSLA look different on the chart. The
`DT_YEARS=1e-5` constant compresses a trading year into ~7 real hours,
giving visible motion without distorting relative volatilities.

### 2. Processing

A single async task (`workers.ingestor`) drives the chosen
`IngestionClient.stream()`. For every tick:

1. **Publish first** — broadcast to Redis channel `tick:{symbol}` and
   `SET quote:{symbol}` with a 5s TTL so subscribers get the tick with
   minimum latency.
2. **Buffer and batch-write** — append to an in-memory batch; flush
   every 50 ticks or 500ms whichever comes first.
3. **Sample latency** — every 100th tick, log `(now - server_ts)` via
   Loguru's structured `extra` field.

The order-book worker (`workers.orderbook_worker`) `psubscribe`s to
`tick:*`, generates a fresh 5-level book per tick via
`orderbook_service.update_from_tick`, and re-publishes on
`ob:{symbol}`.

The alert evaluator (`workers.alert_evaluator`) also `psubscribe`s to
`tick:*`. It keeps a 1-hour rolling per-symbol buffer of
`(ts, price, volume)` for `percent_change` and `volume_spike`
conditions, refreshes its active-alerts cache every 5s, and on trigger
atomically marks the alert in the DB and publishes to `alerts:fired`.

### 3. Storage

**TimescaleDB hypertable** for `ticks` — created via raw SQL in
migration `0001_create_ticks_hypertable.py` because
`create_hypertable()` cannot be expressed via SQLAlchemy metadata.
The hypertable chunks at 1-day intervals: the 30-day risk lookback
maps cleanly to ~30 chunks, each with `(symbol, ts DESC)` indexed.

**Standard Postgres** for `portfolios`, `positions`, `trades`,
`risk_snapshots`, `alerts` — each migration is a small, reviewable
unit (one logical schema change per file).

Numeric precision: prices and quantities stored as `NUMERIC(18, 4)`
server-side; converted to/from `Decimal` in Python via `Decimal(str(x))`
to avoid the float→Decimal precision leak. JSON wire format uses
float — recomputed live every tick, the precision tradeoff favours
serialization speed at this rate.

### 4. API

**REST** routers under `app/api/rest/`:

| Path                                              | Purpose                            |
| ------------------------------------------------- | ---------------------------------- |
| `GET /api/tickers`                                | Tracked symbols + cached quotes    |
| `GET /api/tickers/{sym}/history?interval=...`     | OHLCV via `time_bucket()`          |
| `GET /api/tickers/{sym}/orderbook`                | Current in-memory snapshot         |
| `*  /api/portfolio` + `/{id}/positions`           | CRUD + live P&L                    |
| `GET /api/portfolio/{id}/risk{,/history}`         | Latest + 7d history                |
| `*  /api/alerts`                                  | CRUD                               |

**WebSocket** routers under `app/api/ws/`:

| Path                                | Stream                              |
| ----------------------------------- | ----------------------------------- |
| `/ws/ticks/{symbol}`                | Normalized ticks                    |
| `/ws/orderbook/{symbol}`            | Top-5 book snapshots                |
| `/ws/portfolio/{id}`                | Live P&L recompute on every tick    |
| `/ws/alerts`                        | Fired-alert notifications           |

The `forward_channel(websocket, channel)` helper handles the
subscribe → forward → cleanup pump shared by `/ws/ticks`,
`/ws/orderbook`, and `/ws/alerts`. The portfolio WS does its own
multi-subscribe to every symbol the portfolio holds and re-runs
`mark_to_market` on each tick.

All WS handlers `wait_for(send_text, timeout=1.0)` and drop slow
clients rather than buffering unbounded — the single biggest cause of
WS-server memory bloat in production.

### 5. Frontend

The dashboard is a 5-region grid:

```
┌──────────────────────────────────────────────┐
│              TopBar (44px)                   │
├──────────┬──────────────────────┬────────────┤
│ Watchlist│         Chart        │ OrderBook  │
├──────────┴──────────────────────┴────────────┤
│  Portfolio | Risk | Alerts  (280px tabbed)   │
└──────────────────────────────────────────────┘
```

**Tick streams** open at app scope (`useTickStream(ALL_TICKERS)`) so
sockets persist across tab navigation. Quotes flow into a Zustand
store with per-symbol slices — selectors mean an AAPL tick doesn't
re-render the NVDA row.

**Latency display** uses a module-level rolling buffer
(`api/latency.ts`); the TopBar samples it at 4Hz. Decoupling display
rate from message rate keeps React out of the 40+ msg/s hot path.

**Reconnect**: `openWS()` retries on close with exponential backoff
capped at 30s, so a backend restart silently recovers without manual
reload.

## Risk Math

Four pure functions in `services.risk_service` (top of file, no I/O,
all unit-tested):

- **VaR (historical)** — `np.percentile(returns, (1-conf)*100) * pv`,
  negated so the result is a positive dollar loss (Basel convention).
- **Sharpe** — `(μ - rf_daily) / σ × √252` with `rf_daily =
  (1+rf)^(1/252) - 1`.
- **Max Drawdown** — running peak, `(peak - trough)/peak`, max.
- **Beta** — `cov(port, bench) / var(bench)`.

`compute_risk()` is the orchestrator: pulls daily closes via
`time_bucket('1 day', ts) + last(close, ts)`, joins on common dates,
market-value-weights returns, runs the four functions, returns
`RiskMetrics` with NULL fields when history is insufficient.

`APScheduler` invokes `recompute_all_portfolios()` every 60s with
`max_instances=1` + `coalesce=True` so overruns never stack.
Snapshots are persisted; the REST endpoint reads the latest snapshot
by default and recomputes on-demand when `?fresh=1`.

## Deployment

`docker compose up --build` produces 4 services:

1. **postgres** (`timescale/timescaledb:latest-pg16`) — healthchecked
   via `pg_isready`, persistent named volume.
2. **redis** (`redis:7-alpine`) — AOF on, healthchecked via `ping`.
3. **backend** — `python:3.11-slim`, CMD runs
   `alembic upgrade head && python seed.py && uvicorn ...`. Idempotent
   seed gracefully no-ops on warm volumes.
4. **frontend** — multi-stage: `node:20-alpine` builds, `nginx:1.27-alpine`
   serves. Custom nginx.conf does SPA fallback, `/api` proxy, and `/ws`
   proxy with Upgrade headers.

`depends_on: condition: service_healthy` on the backend ensures it
doesn't race-start before postgres + redis are accepting connections.

## Observability

- **Loguru** structured logs with `extra.latency_ms` on samples.
- **Latency budget**: < 100ms tick-to-frontend (typical 5–20ms in
  the simulator path). Surfaced in the TopBar, colour-coded.
- **OpenAPI** auto-generated by FastAPI at `/docs`.
- **Healthcheck** at `/health` (no DB or Redis dependency — true
  liveness probe).

## Future Work

- Authentication & multi-tenant portfolios.
- Real broker order execution (Alpaca paper trading exposes the same
  REST surface used by live brokerage).
- Continuous aggregates (TimescaleDB CAGGs) for 1m / 5m / 1h bars when
  query volume warrants the storage overhead.
- Backtesting harness fed by the same tick stream.
