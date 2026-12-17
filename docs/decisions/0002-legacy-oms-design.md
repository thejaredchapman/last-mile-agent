# 0002 — Mock legacy order system

Status: accepted as part of the M1 plan, 2026-12-16.

## Context

The demo needs a legacy system with an undocumented XML API that is awkward in realistic ways.

## Decision

One endpoint, `POST /oms/svc`, with operations `ORDQ` (lookup), `RTNC` (return) and `RFDC` (refund).

| Behaviour | What it forces on the integration |
| --- | --- |
| Errors are HTTP 200 with a code in `RC` | Check the body, not the status |
| Terse tags, `YYYYMMDD` dates, integer cents | A translation layer at the tool boundary |
| No duplicate protection; refunds are not capped | Idempotency and policy live in our tools |
| Optional `CREF` is echoed by lookup | A worker can check what happened after a crash |
| Lookup returns the full card number and contact details | Tool results must pass the compliance gate |

Codes: `00` ok, `10` not found, `20` malformed, `30` item not on order or quantity too high,
`40` unknown operation.

Storage is SQLite in a Docker volume, reloaded when the seed file changes.

## Alternatives considered

- **A clean REST API:** would remove the integration problem the demo is about.
- **Idempotency in the mock:** would hide the hardest part of the worker.
- **Faker for data:** more variety, but another dependency and output we control less.

## Limitation

We designed this API ourselves, so it cannot surprise us the way a real legacy system would.
