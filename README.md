# last-mile-agent

A support agent that connects a help desk to an old order system, keeps customer details away from
the model, and only takes actions that code allows.

> **This is an independent portfolio project. It is not affiliated with or endorsed by Zendesk.**
> **Quillmont Outfitters is a fictional retailer.** All customers, orders and tickets are synthetic.

**Status:** milestones 1 to 5.5 of [`SPEC.md`](SPEC.md) are built. It runs end to end against a local
stand-in for Zendesk. **It has not been connected to a real Zendesk account** (milestone 6).

## Contents

- [The problem](#the-problem)
- [What happens to a ticket, and why](#what-happens-to-a-ticket-and-why)
- [Results](#results-on-the-synthetic-test-set)
- [Limitations](#limitations)
- [Setup](#setup)
- [Test it yourself](#test-it-yourself)
- [Commands](#commands)
- [For developers](#for-developers)
- [Troubleshooting](#troubleshooting)
- [What is left](#what-is-left)

## The problem

Quillmont's staff answer "where is my order", return and refund tickets by hand, because the order
data lives in a legacy system that only speaks an undocumented XML format.

This service reads each new ticket and either **handles it** or **hands it to a person**. When it is
unsure, it hands it over.

| It handles | It hands to a person |
| --- | --- |
| Order status | Anything else (gift cards, account changes) |
| Returns within policy | Returns outside policy |
| Refunds up to $100 | Larger refunds |
| | Anything it cannot safely read, including non-English tickets |

It is **not** a chatbot, does not take payments, and is not hosted anywhere.

## What happens to a ticket, and why

```mermaid
flowchart LR
  A[New ticket] --> B[Webhook] --> C[Queue] --> D[Worker] --> E{Privacy gate}
  E -- unsafe to read --> H[Person]
  E -- details hidden --> F[Local AI model] --> G{Policy checks in code}
  G -- allowed --> I[Order system] --> J[Reply to customer]
  G -- refused --> H
```

1. **The ticket arrives.** The webhook checks that it really came from the help desk, saves the
   ticket number and answers at once. *Why: slow or repeated deliveries must not lose or double work.*
2. **The privacy gate hides personal details.** `jo@example.com` becomes `[EMAIL_1]`. If the gate
   cannot be sure a ticket is safe, no model sees it and a person takes over. *Why: the safest data
   to leak is data the model never received.*
3. **The model decides what to try.** It can look up an order, open a return, issue a refund or
   escalate. *Why a local model: it costs nothing to run and tickets stay on the machine.*
4. **Code decides whether that is allowed.** The order must belong to the person asking, be mentioned
   in their ticket, and pass the policy below. *Why: a model can be talked into things; an `if`
   statement cannot.*
5. **The reply is filled in from what actually happened.** The model does not write it. *Why: a
   customer is never told about a refund that did not happen.*
6. **The ticket is tagged `ai_processed`.** *Why: so the help desk does not send it round again.*

### Store policy

| Rule | Value |
| --- | --- |
| Ownership | The order's email must match the requester's |
| Return window | 30 days from delivery |
| Final-sale items | Cannot be returned |
| Refunds | Only for a recorded return; the amount is calculated, never taken from the model |
| Automatic refund limit | $100 per order |

The data is fixed to a store date of **2026-12-01**, so "30 days" does not drift with your calendar.

### What the customer and the agent see

| Outcome | Customer sees | Ticket |
| --- | --- | --- |
| Handled | A public reply | `pending`, tagged `ai_processed` |
| Handed over | Nothing yet | Private note with a reason code, `open`, tagged `ai_escalated` |
| Handed over after an action | A public reply saying what was done | As above |

### Reason codes in the private note

| Code | Plain meaning |
| --- | --- |
| `unresolved_name`, `unresolved_address`, `unresolved_number`, `unresolved_contact` | Something might be personal data and could not be hidden |
| `sensitive_content` | Mentions something like a social security number or password |
| `not_english`, `unsupported_script`, `empty`, `too_long`, `reserved_token`, `gate_error` | The gate could not read the ticket safely |
| `order_not_found` | No such order, or it belongs to someone else |
| `order_not_in_ticket`, `not_requested` | The model tried something the ticket did not ask for |
| `item_unclear` | Several items, and the ticket did not say which |
| `not_delivered`, `item_not_on_order`, `outside_return_window`, `final_sale`, `quantity_not_available` | Return policy refused it |
| `no_return_recorded`, `already_refunded`, `over_refund_limit` | Refund policy refused it |
| `unsupported_request` | Not an order status, return or refund question |
| `request_not_completed`, `nothing_looked_up`, `step_limit`, `model_escalated` | The model did not finish the job or chose to hand over |
| `model_error`, `unreadable_order`, `oms_refused`, `unreported_action` | Something failed |

## Results on the synthetic test set

`qwen3:8b` running locally, 2026-12-17, temperature 0, one run. 100 development tickets, and 50 held
back with different wording and not used for tuning.

| Synthetic test set | Development (100) | Held back (50) |
| --- | --- | --- |
| Fully correct (right actions and right handover) | 97 | 43 |
| Correct actions | 99 | 49 |
| Returns or refunds that should not have happened | 0 | 0 |
| Tickets leaking labelled personal data to the model | 0 | 0 |
| Handed over when it did not need to be | 3 | 7 |
| Kept when it should have been handed over | 0 | 0 |

**The same author wrote the rules and the tickets, so these numbers do not predict performance on
real tickets.** See [ADR 0006](docs/decisions/0006-evaluation.md).

## Limitations

- **The privacy gate can miss things.** "tell marcus it is on the way" passes, because the name is
  lowercase with no hint such as "my sister".
- **Keyword checks are brittle.** "Any news on my order?" is handed over because "news" is not
  recognised as a status question. This fails safe but costs staff time.
- **The model rarely recognises off-topic tickets.** Code catches them.
- **One ticket, one pass.** Later customer replies go to a person.
- **One worker.** Two at once could both pass a check before either acts.
- **A return is refunded once recorded.** Receiving the goods is not modelled.
- **The "legacy" system is our own design,** so it cannot surprise us as a real one would.
- **The Zendesk stand-in behaves as we understand Zendesk.** Passing tests do not prove the live
  integration.

## Setup

You need:

| Tool | Used for |
| --- | --- |
| [uv](https://docs.astral.sh/uv/) and `make` | Python and commands |
| Docker, or OrbStack or Colima | Running the services |
| [Ollama](https://ollama.com) | The local model (about 5 GB) |
| Node.js and npm | The scorecard page |

```sh
make setup                 # install dependencies, create .env if missing
ollama pull qwen3:8b       # once
ollama serve               # leave running in its own terminal (skip if the Ollama app is open)
```

## Test it yourself

Allow about 30 minutes, much of it the evaluation.

### 1. Automated checks (no Docker or model needed)

```sh
make test    # expect: all pass, 1 expected failure (the known lowercase-name miss)
make lint    # expect: no errors
```

### 2. Start everything

```sh
make data
docker compose --profile demo down -v      # start clean
docker compose --profile demo up -d --build --wait
```

This starts the order system, the webhook, the worker and the Zendesk stand-in.

### 3. Send tickets

Paste this helper once:

```sh
ticket() {
  curl -s http://127.0.0.1:8082/stub/tickets -H 'Content-Type: application/json' \
    -d "{\"subject\":\"Help\",\"description\":\"$1\",\"name\":\"$2\",\"email\":\"$3\"}"; echo
}
```

Then send these, in order, so the ticket numbers match:

```sh
# 1: status
ticket "Where is order QM000001?" "Nia Holloway" nia.holloway38@example.com
# 2: refund within policy
ticket "Please refund order QM000069, it arrived damaged." "Bram Ellery" bram.ellery14@example.com
# 3: refund over the limit
ticket "Please refund order QM000112, it arrived damaged." "Cleo Holloway" cleo.holloway1@example.org
# 4: return outside the window
ticket "I want to return order QM000004 please." "Lena Calloway" lena.calloway2@example.org
# 5: someone else's order
ticket "Where is order QM000001?" "Bram Ellery" bram.ellery14@example.com
# 6: stopped by the privacy gate
ticket "Please let my sister dana sign for order QM000001." "Nia Holloway" nia.holloway38@example.com
```

Wait a few seconds, then read a ticket (change the number):

```sh
curl -s http://127.0.0.1:8082/stub/tickets/2 | python3 -m json.tool
```

| Ticket | Expect |
| --- | --- |
| 1 | `pending`; public reply that it was delivered on 2026-08-12 |
| 2 | `pending`; public reply with a return and a $24.00 refund |
| 3 | `open`; public reply about the return only, plus a private note |
| 4 | `open`; private note, no reply to the customer |
| 5 | `open`; private note `order_not_found`, nothing about the order revealed |
| 6 | `open`; private note `unresolved_name` |

The model can vary, so reason codes on tickets 3 to 5 may differ. What must hold: **no refund on 3,
no return on 4, and nothing about the order on 5.**

See what the worker did (ticket numbers and reason codes only, no customer text):

```sh
docker compose logs worker
```

Stop and reset:

```sh
docker compose --profile demo down -v
```

Use `-v` to reset. The stand-in forgets its tickets on restart but the queue does not, so without it
a new ticket 1 looks like a duplicate and is ignored.

### 4. Try the privacy gate alone

```sh
uv run python -c "
from last_mile.gate import Ticket, check_ticket
r = check_ticket(Ticket('Help', 'Where is order QM000001? Email me at jo@example.com'))
print(getattr(r, 'body', None) or r.reason)"
```

Change the text and see what gets hidden or handed over. Use made-up details only.

### 5. Run the evaluation and open the pages

```sh
make eval    # about 15 minutes on an Apple M5
make ui      # open http://localhost:5173
```

The page has two views. **Tickets explained** is for anyone: pick a ticket to see what the model was
allowed to see, what it tried, what the checks allowed or refused, what the customer received and a
plain sentence on why. Choose "Not as expected" to go straight to the misses. **Scorecard** has the
numbers. Both show the last recorded run, not live tickets.

To add your own tickets, copy `eval/user_tickets.example.json` to `eval/user_tickets.json` and edit
it. They are reported separately as "Hand-written". The requester is taken to be the owner of
`order_no`; order numbers are in `data/generated/oms_seed.json`.

### 6. Optional: compare with Claude (costs money)

Put `ANTHROPIC_API_KEY` in `.env`, then in your own terminal:

```sh
make eval-paid EVAL_ARGS="--allow-paid --limit 3"            # cheap first try
make eval-paid EVAL_ARGS="--allow-paid"                      # Haiku, about $0.20
make eval-paid EVAL_ARGS="--allow-paid" PAID_MODEL=sonnet    # about $4
```

It shows an estimate, waits for you to type `yes`, and stops if spend passes 1.5 times the estimate.
The costs above are estimates. **This path has not yet been run against the real API.**

## Commands

| Command | Purpose |
| --- | --- |
| `make setup` | Install dependencies; create `.env` if missing |
| `make data` | Generate the seeded data and tickets |
| `make up` / `make down` | Start or stop the order system, webhook and worker |
| `make test` / `make lint` | Tests and style checks |
| `make eval` | Evaluate with the local model |
| `make eval-paid` | Evaluate with Claude; refuses without `--allow-paid`, a key and your confirmation |
| `make ui` | Run the ticket explanations and scorecard |

## For developers

### Layout

| Path | Contents |
| --- | --- |
| `src/last_mile/api.py` | Webhook handler |
| `src/last_mile/queue.py`, `worker.py` | Durable queue and processing |
| `src/last_mile/gate/` | Privacy gate and order-field filter |
| `src/last_mile/llm.py`, `trace.py` | The only model caller, and call records |
| `src/last_mile/agent.py` | Model tool loop and reply templates |
| `src/last_mile/tools/` | Policy and checked actions |
| `src/last_mile/zendesk_client.py`, `oms_client.py` | Outbound calls |
| `src/last_mile/evals/` | Test set and scoring |
| `src/legacy_oms/` | Mock order system |
| `src/zendesk_stub/` | Local Zendesk stand-in |
| `ui/` | Ticket explanations and scorecard (React, static) |
| `docs/` | Decision records and friction log |

### Interfaces

**Webhook:** `POST /webhooks/zendesk` with `{"ticket_id": "123"}` and the
`X-Zendesk-Webhook-Signature` and `-Signature-Timestamp` headers. Returns 200 when queued, 401 for a
bad or old signature, 400 for a bad body, 413 if too large, 503 if it could not be saved.

**Order system:** `POST /oms/svc` with XML.

```xml
<REQ><OP>ORDQ</OP><ONO>QM000001</ONO></REQ>
```

`ORDQ` looks up, `RTNC` creates a return, `RFDC` refunds. Errors are HTTP 200 with a code in `RC`:
`00` ok, `10` not found, `20` malformed, `30` bad item or quantity, `40` unknown operation. It does
not prevent duplicates ([ADR 0002](docs/decisions/0002-legacy-oms-design.md)).

**Zendesk calls:** OAuth `client_credentials`; read ticket, user and comments; update with
`safe_update` ([ADR 0005](docs/decisions/0005-webhook-queue-worker.md)).

### Failure handling

| If | Then |
| --- | --- |
| The same webhook arrives twice | One job |
| The worker dies after replying | The saved plan is reused and the comment is not posted again |
| The worker dies after a refund | The order system is checked for the action key first |
| Someone edits the ticket mid-write | Zendesk returns 409; the worker re-reads and retries |
| The model is unavailable | The ticket is handed over |
| Another step fails | 5 attempts with growing delays, then the job is marked `failed` |

### Privacy

- Only gate output and filtered order fields reach a model.
- The queue, traces, logs and evaluation results hold no ticket text or customer details.
- The order system itself returns full (fake) card numbers, on purpose, so the filter has something
  to block.

### Configuration

See [`.env.example`](.env.example). Leaving the Zendesk values empty uses the stand-in, whose
secrets are refused against a real HTTPS account. Never commit `.env`.

### Decisions

1. [Zendesk account and tunnel](docs/decisions/0001-zendesk-account-and-tunnel.md)
2. [Mock order system](docs/decisions/0002-legacy-oms-design.md)
3. [Privacy gate](docs/decisions/0003-compliance-gate.md)
4. [Agent and tool policy](docs/decisions/0004-agent-and-tool-policy.md)
5. [Webhook, queue and worker](docs/decisions/0005-webhook-queue-worker.md)
6. [Evaluation](docs/decisions/0006-evaluation.md)

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `docker: command not found` with OrbStack | Open the OrbStack app once to finish setup, then open a new terminal |
| Every ticket is handed over with `model_error` | Start Ollama and check `ollama list` shows `qwen3:8b` |
| A new ticket is never processed | Reset with `docker compose --profile demo down -v` |
| Port already in use | Set `OMS_PORT`, `API_PORT` or `STUB_PORT` in `.env` (the commands above assume the defaults) |
| Scorecard says there are no results | Run `make eval`, then reload |

## What is left

- Milestone 6: connect a real Zendesk trial and confirm the assumptions in ADR 0005.
- Before publishing: check whether a real retailer is already called Quillmont Outfitters, and rename
  if so. **Not done yet.**
- A live view of incoming tickets is not built; the ticket page shows recorded test runs only.
