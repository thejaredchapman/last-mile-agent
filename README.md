# last-mile-agent

An independent portfolio project. It is **not affiliated with or endorsed by Zendesk**.
**Quillmont Outfitters is a fictional retailer**, and all data here is synthetic.

## Status

Milestones 1 to 3 of `SPEC.md`: synthetic data, a mock legacy order system, the compliance gate and
the agent. It is not yet connected to Zendesk.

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
