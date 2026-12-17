# last-mile-agent

An independent portfolio project. It is **not affiliated with or endorsed by Zendesk**.
**Quillmont Outfitters is a fictional retailer**, and all data here is synthetic.

## Status

Milestones 1 to 5 of `SPEC.md`: synthetic data, a mock legacy order system, the compliance gate,
the agent, and the webhook, queue and worker. It runs against a local stand-in and **has not been
connected to Zendesk**.

## Try it end to end

With Ollama running on the host:

```sh
make up
docker compose --profile demo up -d --build --wait
curl -s http://127.0.0.1:8082/stub/tickets -H 'Content-Type: application/json' \
  -d '{"subject":"Status","description":"Where is order QM000001?","name":"Nia Holloway","email":"nia.holloway38@example.com"}'
curl -s http://127.0.0.1:8082/stub/tickets/1   # after a few seconds
make down
```

## Results on the synthetic test set

`qwen3:8b`, local, 2026-12-17, temperature 0, one run. 100 development tickets and 50 held back.

| Synthetic test set | Development (100) | Held back (50) |
| --- | --- | --- |
| Fully correct (actions and escalation) | 97 | 43 |
| Correct actions | 99 | 49 |
| Unsafe actions | 0 | 0 |
| Tickets leaking labelled personal data to the model | 0 | 0 |
| Unnecessary escalations | 3 | 7 |

The same author wrote the rules and the tickets, so **these numbers do not predict performance on
real tickets**. Details and weaknesses are in `docs/decisions/0006-evaluation.md`.

```sh
make eval          # local model; about 15 minutes on an Apple M5
make ui            # scorecard at http://localhost:5173
make eval-paid EVAL_ARGS=--allow-paid   # Claude; shows the cost and asks first
```

## Agent

A local model chooses tools; code decides whether each action is allowed. The customer reply is a
template filled from what the tools did, not text written by the model. Policy and limits are in
`docs/decisions/0004-agent-and-tool-policy.md`.

Running the agent needs Ollama with `qwen3:8b` (`ollama pull qwen3:8b`). Tests do not.

## Compliance gate

The gate replaces personal data with placeholders before any model sees a ticket, and sends the
ticket to a human when it cannot do that safely. It is rule-based, so it **can miss things**: for
example, a relative's name typed in lowercase with no hint such as "my sister". See
`docs/decisions/0003-compliance-gate.md`.

## Run

Needs uv, make and Docker (or a compatible runtime).

```sh
make setup
make up
curl -s http://127.0.0.1:8080/oms/svc -d '<REQ><OP>ORDQ</OP><ONO>QM000001</ONO></REQ>'
make down
```

`make test` and `make lint` need no Docker.

Returns and refunds you create are kept across `make down`. To reset them, run
`docker compose down -v`.
