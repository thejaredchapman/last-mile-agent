# last-mile-agent

> **Independent portfolio project.** It is not affiliated with, endorsed by or derived from any employer
> or client. **Fernwick Bay** (the apartment community) and **Quillmont Outfitters** (the retailer) are
> **fictional**. Every resident, customer, order, ticket and payment reference is synthetic. Real vendor
> names (Stripe, Ollama, Docker and so on) appear only to identify the tools the demo uses.

Two small, local demos of the same idea: **let software handle the routine "last mile" of a support
request, keep personal data away from the AI model, enforce rules in code instead of in prompts, and hand
anything uncertain to a person.**

| | What it is | Where to start |
| --- | --- | --- |
| **A. Fernwick Bay apartment portal** | A resident and staff web app with rent lookups through a Stripe **sandbox**, maintenance requests, a staff triage tool, plain-language ticket explanations, and a three-language interface | [Run the portal](#run-the-portal) |
| **B. Quillmont retail evaluator** | An offline evaluation of a local-model agent that answers order-status, return and refund tickets against a mock legacy order system | [The retail evaluator](#part-b-quillmont-retail-evaluator) |

**Contents:** [Quick start](#quick-start) · [Part A: portal](#part-a-fernwick-bay-apartment-portal) ·
[Part B: retail evaluator](#part-b-quillmont-retail-evaluator) · [Architecture](#architecture) ·
[Safety rules](#safety-rules-this-project-holds-itself-to) · [Testing](#testing-it-yourself) ·
[Commands](#commands) · [Configuration](#configuration) · [Troubleshooting](#troubleshooting) ·
[Limitations](#limitations) · [Design notes](#design-notes-and-trade-offs)

---

## Quick start

You need [uv](https://docs.astral.sh/uv/), `make`, and Node.js with npm. Part B also needs Docker (or
OrbStack or Colima) and [Ollama](https://ollama.com) (about 5 GB for the model).

```sh
make setup      # install Python dependencies, create .env if missing
make ui         # build the UI, create the local accounts once, start the portal
```

Open <http://127.0.0.1:8081/>. The first `make ui` generates the sign-in passwords for `resident204`
and `staff` and saves them to `.local-state/initial-logins.txt` (see
[Accounts and sessions](#accounts-and-sessions)). Press Ctrl+C in the terminal to stop the portal.

The portal listens on loopback only. No cloud service is required and
nothing is sent anywhere except the optional read-only Stripe sandbox lookups.

---

# Part A: Fernwick Bay apartment portal

## The problem

Property staff answer the same questions all day: "did my rent payment go through?", "my sink is
leaking", "who do I call to set up electricity?". Some are urgent. Some involve money, where an
automated mistake is expensive. The portal shows how to answer the routine ones quickly **without ever
moving money** and while sending the right cases to a person.

## What you can do

**Public (no sign-in)**

- **Home:** the current local date and a fictional seven-day forecast.
- **Utility directory** (`#utilities`): fictional contacts, separated into *service setup* and
  *reporting an issue*.
- **Tenant rights** (`#rights`): six fictional ordinances for the imaginary city of Fernwick Bay. They
  have no legal effect and never influence a support decision.

**Resident** (`resident204`)

- **Rent** (`#rent`): checks the resident's linked payments through read-only Stripe sandbox lookups.
  The resident cannot type a payment ID or pick another account. **Make a payment** opens a
  Stripe-hosted sandbox checkout only when an open invoice matches the resident.
- **Maintenance** (`#maintenance`): submit a request and track its status.
- **Profile** (`#profile`): edit or clear name, email and phone. These stay in the local portal and do
  not change Stripe or login details. Change the password with the current password and a new one typed
  twice (15 to 256 characters); other sessions are signed out.

**Staff** (`staff`)

- **Maintenance queue:** move a request from *Submitted* to *In progress* to *Completed*.
- **Apartment support** (`#apartments`): paste a resident message and get a triage plan: category,
  priority, a reply for the resident, and a separate **staff-only** section with IDs and dashboard links.
- **Tickets explained** (`#tickets`): search or filter the evaluated tickets and inspect each reply and
  every check behind it, in plain language.
- **Scorecard** (`#scorecard`): results for the same 16 synthetic cases. A pass means the category,
  priority, lookup behaviour, portal link and reply checks all passed.

**Language.** The header has a single language button that cycles **English → Español → Français**.
English is the default. The choice is saved in the browser (`portal-language` in `localStorage`) and
sets the page's `lang` attribute.

## How a payment question is answered

1. The text is classified by readable rules (`src/last_mile/apartments.py`): category (plumbing, HVAC,
   electrical, billing and so on), priority, and whether it is a refund request.
2. **Refund requests and urgent issues skip Stripe entirely** and go straight to a person. Maintenance
   guidance stays local and notifies no one.
3. For a billing question, the resident's linked reference is looked up as a read-only **PaymentIntent**.
   The **latest** payment status controls the reply, even if the message mentions an earlier decline.
4. The reply is chosen from fixed wording per status. Successful USD payments show the amount received.
   Only `requires_payment_method` can include the shared sandbox customer-portal link, and updating a
   card there does **not** retry the payment.
5. IDs and Dashboard links go in the **staff section** only. The resident section never contains them.
6. If no verified match exists, the resident is asked to contact staff. The tool fails closed.

There is no model call in this path. It is deterministic and testable. Setup steps for the sandbox are
in [docs/stripe.md](docs/stripe.md).

## Accounts and sessions

The first `make ui` generates separate passwords for `resident204` and `staff` and writes them once to
`.local-state/initial-logins.txt`. Save them in a password manager and **delete that file**. It holds
both passwords and must never be shared. The SQLite database under `.local-state/` persists across
restarts. Keep that folder private and out of Git (it is gitignored).

- Sign out before switching roles. Sessions expire after eight hours.
- Passwords are stored as salted `scrypt` hashes (`n=2**17`). Repeated failed logins are throttled.
- The session cookie is `HttpOnly` and `SameSite=Strict`.
- State-changing requests need a custom `X-Portal` header and a same-origin `Origin`. Responses are sent
  with `Cache-Control: no-store` and `X-Frame-Options: DENY`.
- Every protected endpoint checks the role on each request. `make stripe` (a terminal tool) needs local
  access to the project and its secrets and is for trusted operators only.

This is a local sandbox demo with one resident and one staff account. **Keep it on loopback and use
fictional details only.** It is not hardened for the public internet.

## Stripe sandbox

The portal only ever uses a **Stripe test-mode sandbox**, a restricted read-only key, and the read-only
PaymentIntent and Invoice endpoints. It never creates a charge, refund or invoice, and never sends email.
Configuration lives in the gitignored `.env` (see [Configuration](#configuration) and
[docs/stripe.md](docs/stripe.md)). Without it the portal still runs; payment questions fall back to
"contact staff".

> Cloning this repository does not give you a Stripe sandbox. To see the payment flow you need your own
> (free) sandbox, key and test payments, or you can watch the [demo recording](#demo).

---

# Part B: Quillmont retail evaluator

> **Quillmont Outfitters is a fictional retailer.** All customers, orders and tickets are synthetic.
> Its simulated refunds are isolated from Stripe.

## The problem

Quillmont's staff answer "where is my order", return and refund tickets by hand, because the order data
lives in a legacy system that only speaks an undocumented XML format.

This service reads each ticket and either **handles it** or **hands it to a person**. When it is unsure,
it hands it over.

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
  A[Synthetic ticket] --> E{Privacy gate}
  E -- unsafe to read --> H[Person]
  E -- details hidden --> F[Local AI model] --> G{Policy checks in code}
  G -- allowed --> I[Order system] --> J[Reply to customer]
  G -- refused --> H
```

1. The evaluator loads a synthetic ticket.
2. **The privacy gate hides personal details.** `jo@example.com` becomes `[EMAIL_1]`. If the gate cannot
   be sure a ticket is safe, no model sees it and a person takes over. *Why: the safest data to leak is
   data the model never received.*
3. **The model decides what to try.** It can look up an order, open a return, issue a refund or
   escalate. *Why a local model: it costs nothing to run and tickets stay on the machine.*
4. **Code decides whether that is allowed.** The order must belong to the person asking, be mentioned in
   their ticket, and pass the policy below. *Why: a model can be talked into things; an `if` statement
   cannot.*
5. **The reply is filled in from what actually happened.** The model does not write it. *Why: a customer
   is never told about a refund that did not happen.*

Each action also has a durable action key, so a retry cannot refund twice.

### Store policy

| Rule | Value |
| --- | --- |
| Ownership | The order's email must match the requester's |
| Return window | 30 days from delivery |
| Final-sale items | Cannot be returned |
| Refunds | Only for a recorded return; the amount is calculated, never taken from the model |
| Automatic refund limit | $100 per order |

The data is fixed to a store date of **2026-12-01**, so "30 days" does not drift with your calendar.

### Evaluation reason codes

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
| `model_error`, `unreadable_order`, `oms_refused` | Something failed |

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

**The same author wrote the rules and the tickets, so these numbers do not predict performance on real
tickets.** See [ADR 0006](docs/decisions/0006-evaluation.md) and the [business memo](docs/memo.md).

## Mock order system

A small service that imitates a legacy system: `POST /oms/svc` with XML.

```xml
<REQ><OP>ORDQ</OP><ONO>QM000001</ONO></REQ>
```

`ORDQ` looks up, `RTNC` creates a return, `RFDC` refunds. Errors are HTTP 200 with a code in `RC`:
`00` ok, `10` not found, `20` malformed, `30` bad item or quantity, `40` unknown operation. It does not
prevent duplicates, so the agent layer must ([ADR 0002](docs/decisions/0002-legacy-oms-design.md)).

---

# Architecture

```
src/last_mile/
  portal.py       accounts, sessions, scrypt hashes, rent and maintenance storage (SQLite)
  web.py          FastAPI app: /api/* routes, role checks, origin and header checks
  apartments.py   rule-based intake, Stripe read-only lookups, reply wording
  scenarios.py    the 16 deterministic apartment cases behind the scorecard
  gate/           privacy gate: detect and replace personal data, or escalate
  llm.py          the only place a model is called (LiteLLM wrapper)
  tools/          policy-checked actions for the retail agent
  agent.py        the retail agent loop
  oms_client.py   client for the mock XML order system
  trace.py        trace store: model, tokens, cost, latency (values marked unavailable, never invented)
  evals/          evaluation runner, paid-run guard, reports, ticket explanations
  data/           seeded, deterministic generators
ui/               React + TypeScript + Vite, a static build served by the FastAPI app
tests/            pytest suite
docs/             memo, Stripe setup, name check, decision records
```

| Layer | Choice |
| --- | --- |
| Backend | Python 3.12, uv, FastAPI, httpx, pydantic, SQLite |
| Models | Ollama on the host, called only through LiteLLM in `llm.py` |
| Mock legacy system | Docker Compose |
| UI | React, TypeScript, Vite (static; no extra backend) |
| Quality | pytest, ruff |

---

# Safety rules this project holds itself to

These are enforced in code and tests where possible, not just stated.

1. **$0 by default.** Local services and local models. A paid evaluation needs an API key **and**
   `--allow-paid` **and** your typed confirmation of a shown cost estimate. A key alone never spends money.
2. **Synthetic data only.** Fictional identities, `example.com` emails, 555-01xx phone numbers and
   generated Luhn-valid test card numbers.
3. **No raw personal data in the model path.** The privacy gate runs before any model or embedding call.
   If it errors or cannot classify the input, a person takes over and no model is called.
4. **One door for models.** Every model call goes through `src/last_mile/llm.py` and is traced.
5. **Policy at the tool boundary.** Each action validates its inputs and enforces policy before it runs.
   Prompts explain policy; they do not enforce it. A model's instruction never overrides a tool.
6. **Stripe is sandbox and read-only.** Test portal and PaymentIntent lookups only. No payments, no refunds.
7. **Secrets stay in `.env`,** which is gitignored. Nothing secret is logged, traced or committed.
8. **Every metric is labelled** as coming from the **synthetic test set**, with its size and configuration.

---

# Testing it yourself

Allow about 30 minutes, most of it the retail evaluation.

### 1. Automated checks (no Docker, model or Stripe needed)

```sh
make test    # expect: all pass, 1 expected failure (the known lowercase-name miss)
make lint    # expect: no errors
```

At the time of writing: 273 passed, 1 expected failure; ruff clean.

### 2. Click through the portal

```sh
make ui      # then open http://127.0.0.1:8081/
```

Suggested path: switch the language with the header button; open **Tenant rights** and **Utilities**
signed out; sign in as `resident204` (password in `.local-state/initial-logins.txt`), check **Rent**,
submit a **Maintenance** request, sign out; sign in as `staff`, move the request to *In progress*, open
**Apartment support**, then **Tickets explained** and **Scorecard**.

### 3. Try the apartment assistant in a terminal

```sh
make stripe     # needs your sandbox settings in .env; see docs/stripe.md
```

Ask "Did my rent payment go through?" and supply the matching reference when prompted. The program sends
no messages and moves no money.

### 4. Try the retail privacy gate alone

```sh
uv run python -c "
from last_mile.gate import Ticket, check_ticket
r = check_ticket(Ticket('Help', 'Where is order QM000001? Email me at jo@example.com'))
print(getattr(r, 'body', None) or r.reason)"
```

Change the text and see what gets hidden or handed over. Use made-up details only.

### 5. Run the offline retail evaluation

```sh
ollama pull qwen3:8b     # once
ollama serve             # leave running (skip if the Ollama app is open)
make up                  # start the mock order system
make eval                # about 15 minutes on an Apple M5
make down
```

This produces local reports. The retail fixtures are excluded from the apartment dashboard build. To add
your own tickets, copy `eval/user_tickets.example.json` to `eval/user_tickets.json` and edit it; they are
reported separately as "Hand-written". The requester is taken to be the owner of `order_no`; order numbers
are in `data/generated/oms_seed.json`.

### 6. Optional: compare with Claude (costs money)

Put `ANTHROPIC_API_KEY` in `.env`, then in your own terminal:

```sh
make eval-paid EVAL_ARGS="--allow-paid --limit 3"            # cheap first try
make eval-paid EVAL_ARGS="--allow-paid"                      # Haiku, about $0.20
make eval-paid EVAL_ARGS="--allow-paid" PAID_MODEL=sonnet    # about $4
```

It shows an estimate, waits for you to type `yes`, and stops if spend passes 1.5 times the estimate. The
costs above are estimates. **This path has not yet been run against the real API.** Running
`make eval-paid` without the flag spends nothing.

---

# Commands

| Command | Purpose |
| --- | --- |
| `make setup` | Install dependencies; create `.env` if missing (never overwrites an existing one) |
| `make ui` | Build the UI, create accounts on first run, serve the portal on `127.0.0.1:8081` |
| `make stripe` | Terminal assistant for the Stripe sandbox |
| `make data` | Generate the seeded, deterministic data and tickets |
| `make up` / `make down` | Start or stop the mock order system |
| `make test` / `make lint` | Tests and style checks |
| `make eval` | Evaluate with the local model |
| `make eval-paid` | Evaluate with Claude; refuses without `--allow-paid`, a key and your confirmation |

# Configuration

All settings live in the gitignored `.env`. `make setup` creates it if it does not exist.

| Variable | Purpose |
| --- | --- |
| `STRIPE_PORTAL_URL` | Shared sandbox customer-portal login link, offered only when a payment needs a payment method |
| `STRIPE_READ_KEY` | Restricted sandbox key with **read** access to Payment Intents (and Invoices, for checkout links) |
| `STRIPE_PAYMENT_MAP` | JSON map from a fictional local reference to a sandbox PaymentIntent ID, e.g. `{"demo-1":"pi_YourPaymentId"}` |
| `STRIPE_RENT_INVOICES` | Optional JSON map of resident → period → sandbox invoice ID, to offer a checkout link for a new period |
| `ANTHROPIC_API_KEY` | Only for the optional paid evaluation |

Changing an existing reference to a different payment ID makes the lookup **fail closed** until the
account mapping is reviewed.

# Troubleshooting

| Symptom | Likely cause |
| --- | --- |
| Rent page says "contact staff" | Stripe settings missing or the reference does not match; see [docs/stripe.md](docs/stripe.md) |
| Cannot find the passwords | They are in `.local-state/initial-logins.txt`, created only on the first `make ui`. If it was deleted and not saved, remove `.local-state/` to start fresh (this erases local portal data) |
| Port 8081 in use | Stop the other process; the port is set in the `Makefile` |
| `make up` fails | Docker (or OrbStack or Colima) is not running |
| `make eval` errors on the model | Ollama is not running or `qwen3:8b` is not pulled |
| Interface is in the wrong language | Click the header language button, or clear `portal-language` in browser storage |

# Limitations

- **Local only.** It is not hosted, not hardened for the internet, and has one resident and one staff account.
- **Scorecard checks are simulated.** The apartment scorecard uses simulated payment responses. It does not
  query the Stripe account or measure real service outcomes.
- **The privacy gate can miss things.** "tell marcus it is on the way" passes, because the name is
  lowercase with no hint such as "my sister".
- **Keyword checks are brittle.** "Any news on my order?" is handed over because "news" is not recognised
  as a status question. This fails safe but costs staff time.
- **The model rarely recognises off-topic tickets.** Code catches them.
- **One ticket, one pass.** Later customer replies go to a person.
- **A return is refunded once recorded.** Receiving the goods is not modelled.
- **The "legacy" system is our own design,** so it cannot surprise us as a real one would.
- **Translations are unreviewed.** Spanish and French text has not been checked by a native speaker.
- **No time or cost savings have been measured.**

# Design notes and trade-offs

- [ADR 0002: Mock order system](docs/decisions/0002-legacy-oms-design.md)
- [ADR 0003: Privacy gate](docs/decisions/0003-compliance-gate.md)
- [ADR 0004: Agent and tool policy](docs/decisions/0004-agent-and-tool-policy.md)
- [ADR 0006: Evaluation](docs/decisions/0006-evaluation.md)
- [ADR 0007: Ticket explanations](docs/decisions/0007-ticket-explanations.md)
- [Business memo](docs/memo.md) for a non-technical reader
- [Stripe sandbox setup](docs/stripe.md)
- [Retailer name check](docs/name-check.md)
- [SPEC.md](SPEC.md): scope and acceptance criteria

# Demo

[docs/demo.mp4](docs/demo.mp4) is a two-minute, captioned tour of the portal: the language button, public
pages, resident sign-in, rent lookup, a maintenance request, then the staff views (tickets explained,
scorecard, apartment support, maintenance queue). It ends with the retail evaluator's synthetic-test-set
results.

It is stitched from screenshots of the running app, not a live screen capture. The rent and support
screens use a real Stripe sandbox (read-only). Anyone cloning the repo needs their own sandbox to
reproduce them; see [docs/stripe.md](docs/stripe.md). To follow along without Stripe, use
[Click through the portal](#2-click-through-the-portal).
