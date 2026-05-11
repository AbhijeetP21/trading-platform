# Real-Time Trading Analytics Platform

A production-grade, full-stack real-time trading analytics platform.
Sub-100ms tick-to-frontend latency, layered architecture, fully observable,
runnable with a single `docker compose up`.

> **Status:** Under active development. See [the implementation plan](#implementation-status).

## Quick Start

```bash
cp .env.example .env
docker compose up --build

# Frontend:        http://localhost:5173
# Backend OpenAPI: http://localhost:8000/docs
# Backend health:  http://localhost:8000/health
```

The default `.env` runs against an in-process market simulator, so no
Alpaca account is required. Drop in `ALPACA_KEY_ID` / `ALPACA_SECRET_KEY`
and set `INGESTION_MODE=alpaca` to switch to live (paper-trading) data.

## Project Structure

```
trading-platform/
├── backend/    # FastAPI app — ingestion, processing, REST + WebSocket API
├── frontend/   # React dashboard — watchlist, charts, order book, P&L, risk, alerts
├── docs/       # Architecture and API reference
└── docker-compose.yml
```

## Tech Stack

| Layer        | Choice                                                          |
| ------------ | --------------------------------------------------------------- |
| Backend      | Python 3.11, FastAPI (async), SQLAlchemy 2.0, asyncpg, Alembic  |
| Database     | PostgreSQL 16 + TimescaleDB extension (hypertables for ticks)   |
| Cache + bus  | Redis 7 (pub/sub + 5s quote cache)                              |
| Scheduler    | APScheduler (in-process, periodic risk recomputation)           |
| Ingestion    | Alpaca Markets WebSocket (live) or local market simulator       |
| Frontend     | React 18, TypeScript, Vite, Tailwind, Lightweight Charts, Zustand |
| Container    | Docker Compose (4 services)                                      |
| Logging      | Loguru, structured JSON, latency-instrumented                   |

## Architecture

See [docs/architecture.md](docs/architecture.md) for the full design rationale,
data flow, and design-decision justifications.

## Tests

```bash
cd backend
pip install -r requirements.txt
pytest                              # all tests
pytest --cov=app --cov-report=term  # with coverage
```

The unit-test suite covers the business-logic modules — risk metrics
(VaR / Sharpe / MaxDD / Beta), portfolio P&L, alert evaluators, and
the simulator — to a high coverage bar. Integration tests against the
live stack run via `docker compose up` and direct HTTP/WS calls.

## Implementation Status

This README is updated as each feature lands. See `docs/architecture.md`
for the full plan; commit history is feature-by-feature.

## License

MIT
