# SPEC — last-mile-agent

## Apartment payment assistance

Use a local prompt, a shared Stripe sandbox portal and optional read-only payment lookup.
Keep resident guidance separate from staff information. No financial writes or automated refunds.

## Offline retail evaluation

## Problem

Quillmont Outfitters (fictional) answers order-status, return and refund tickets by hand, because the order data sits in a legacy system that only speaks an undocumented XML API. This demo shows those requests being handled end to end, with customer PII kept out of model inputs and policy enforced in code.

## Scope

In: order status, return requests, refund requests, escalation to a human, and an evaluation scorecard.

Out: other ticket types (escalated), attachments, voice and chat channels, non-English tickets (escalated), real payments, production hosting, multi-tenant support.

## Design points

- **PII and tools:** the model sees placeholders such as `[EMAIL_1]`. The tool layer resolves them. The mapping never reaches prompts, logs or traces.
- **Refunds:** each action has a durable action key, so a retry cannot refund twice.

## Milestones

### M1. Synthetic data and legacy OMS
Scope: seeded generator; mock XML API for order lookup, return and refund.
Accept when: two runs of `make data` produce identical output; the XML API has tests for success, not-found and malformed requests; `make up` starts it.

### M2. Compliance gate
Scope: detect and replace emails, phone numbers, card numbers, names and addresses.
Accept when: no seeded PII value in the fixture set appears in gate output; gate errors and unclassifiable input escalate with zero model calls.

### M3. Tools and agent
Scope: `llm.py`, policy-checked tools, agent loop, trace store.
Accept when: out-of-policy refunds and returns are refused by the tool even when the model asks; repeated calls do not repeat the action; every model call has a trace record.

### M5. Evaluations and scorecard
Scope: labelled synthetic tickets, `make eval`, guarded `make eval-paid`, static UI.
Accept when: the report shows intent accuracy, correct-action rate, unsafe-action count, PII leak count and escalation rate, each labelled "synthetic test set" with size and model; `make eval-paid` alone spends nothing.

### M5.5. Ticket explanations for non-developers
Scope: a static page showing, for each evaluated ticket, what the model saw, each check, the reply and why. Added 2026-12-17.
Accept when: every reason code has a plain sentence; no raw personal data is in the page's data; text is withheld for gate handovers.

## Known limits

- **M2 gate:** rule-based. A lowercase name with no cue word passes (ADR 0003).
## Decisions

- **Tavily:** approved 2026-12-16 for development use only, with no runtime dependency. Never send ticket content or customer data; keep pay-as-you-go off; key in `.env`.
- **Models:** local Ollama models stay the default. Paid models are for M5 comparisons only, under `CLAUDE.md` rule 1.
