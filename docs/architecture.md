# Architecture

> Full architecture details are written incrementally as the corresponding
> code lands. This file becomes the canonical design reference once all
> features ship.

## Overview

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

## Layers

1. **Ingestion** — `IngestionClient` interface; `AlpacaClient` or
   `MarketSimulator` produces a normalized `Tick` stream.
2. **Processing** — single async ingestor task: persists, caches, publishes.
3. **Storage** — TimescaleDB hypertable for ticks; standard Postgres for
   portfolios, positions, trades, risk snapshots, alerts.
4. **API** — FastAPI: REST routers for queries; WebSocket routers for
   live streams.
5. **Frontend** — React dashboard with Zustand stores fed by REST (initial
   load) + WebSocket (incremental updates).

## Design Decisions

Filled in as each module lands:

- TimescaleDB vs plain Postgres
- Redis pub/sub vs Kafka
- APScheduler vs Celery
- Lightweight Charts vs Recharts
- Zustand vs Redux
- Simulator-default ingestion
