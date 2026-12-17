# SPEC — last-mile-agent

Status: **approved** 2026-12-16. `CLAUDE.md` holds the operating rules.

## Problem

Quillmont Outfitters (fictional) answers order-status, return and refund tickets by hand, because the order data sits in a legacy system that only speaks an undocumented XML API. This demo shows those requests being handled end to end, with customer PII kept out of model inputs and policy enforced in code.

## Scope

In: order status, return requests, refund requests, escalation to a human, and an evaluation scorecard.

Out: other ticket types (escalated), attachments, voice and chat channels, non-English tickets (escalated), real payments, production hosting, multi-tenant support.

## Flow

Zendesk trigger → webhook handler → SQLite queue → worker → compliance gate → agent → policy-checked tools → legacy OMS → Zendesk update.

## Design points

- **PII and tools:** the model sees placeholders such as `[EMAIL_1]`. The tool layer resolves them. The mapping never reaches prompts, logs or traces.
- **Crash after a Zendesk write:** before writing, the worker reads the ticket and checks for its own earlier update. It writes with `safe_update` and `updated_stamp`, and on 409 re-reads before retrying.
- **Tags:** add `ai_processed` without replacing other tags.
- **Refunds:** each action has a durable action key, so a retry cannot refund twice.

## Milestones

### M0. Account and reachability check
Scope: confirm which Zendesk account and tunnel the demo will use. No product code.
Accept when: both are chosen and recorded in an ADR with cost, expiry and limits, and both are approved under `CLAUDE.md`.

### M1. Synthetic data and legacy OMS
Scope: seeded generator; mock XML API for order lookup, return and refund.
Accept when: two runs of `make data` produce identical output; the XML API has tests for success, not-found and malformed requests; `make up` starts it.

### M2. Compliance gate
Scope: detect and replace emails, phone numbers, card numbers, names and addresses.
Accept when: no seeded PII value in the fixture set appears in gate output; gate errors and unclassifiable input escalate with zero model calls.

### M3. Tools and agent
Scope: `llm.py`, policy-checked tools, agent loop, trace store.
Accept when: out-of-policy refunds and returns are refused by the tool even when the model asks; repeated calls do not repeat the action; every model call has a trace record.

### M4. Webhook, queue and worker
Scope: signature verification, durable queue, idempotent worker, against a local Zendesk stub.
Accept when: invalid signatures are rejected; a failed enqueue does not return 200; duplicate deliveries and a crash after the write produce one comment and one action.

### M5. Evaluations and scorecard
Scope: labelled synthetic tickets, `make eval`, guarded `make eval-paid`, static UI.
Accept when: the report shows intent accuracy, correct-action rate, unsafe-action count, PII leak count and escalation rate, each labelled "synthetic test set" with size and model; `make eval-paid` alone spends nothing.

### M5.5. Ticket explanations for non-developers
Scope: a static page showing, for each evaluated ticket, what the model saw, each check, the reply and why. Added 2026-12-17.
Accept when: every reason code has a plain sentence; no raw personal data is in the page's data; text is withheld for gate handovers.

### M6. Live integration and written materials
Scope: real trigger and webhook; README, memo, friction log, field feedback.
Accept when: one ticket of each type is handled live; a processed ticket does not re-trigger; the README carries the disclaimers in `CLAUDE.md` rule 3 and the retailer name check is recorded.

## Known limits

- **M2 gate:** rule-based. A lowercase name with no cue word passes (ADR 0003).
- **M4:** tested against a local stand-in only; ADR 0005 lists the assumptions to check at M6.

## Zendesk findings to confirm

From web search summaries on 2026-12-16, not yet checked against the pages themselves. Confirm in ADRs before relying on them.

| Finding | Source |
| --- | --- |
| Signature is base64(HMAC-SHA256(timestamp + raw body)) | <https://developer.zendesk.com/documentation/webhooks/verifying/> |
| Webhooks time out after 12 seconds and may be delivered more than once | <https://developer.zendesk.com/documentation/webhooks/> |
| `additional_tags` (Update Many) adds tags without overwriting | <https://developer.zendesk.com/documentation/ticketing/managing-tickets/adding-tags-to-tickets-without-overwriting-existing-tags/> |
| `Idempotency-Key` is documented for ticket creation only | <https://developer.zendesk.com/api-reference/ticketing/introduction/> |
| Sponsored test accounts are aimed at Marketplace developers, so assume this project has only a trial (about 14 days) | <https://developer.zendesk.com/documentation/api-basics/getting-started/getting-a-trial-or-sponsored-account-for-development/> |

## Decisions

- **Tavily:** approved 2026-12-16 for development use only, with no runtime dependency. Never send ticket content or customer data; keep pay-as-you-go off; key in `.env`.
- **Zendesk account, authentication and tunnel:** approved 2026-12-16, see `docs/decisions/0001-zendesk-account-and-tunnel.md`.
- **Models:** local Ollama models stay the default. Paid models are for M5 comparisons only, under `CLAUDE.md` rule 1.
