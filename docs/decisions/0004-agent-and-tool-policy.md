# 0004 — Agent, tool policy and model access

Status: accepted as part of the M3 plan, 2026-12-17.

## Decision

- `llm.py` is the only model caller. It allows local Ollama models and endpoints only; paid models
  arrive with the confirmation flow in M5.
- The model picks tools. Code checks ownership, policy and duplicates before anything happens.
- The customer reply is a template built from tool results, so it cannot claim an action that did
  not happen. It sounds stiffer than model-written text.
- No embeddings or `faiss-cpu`: the policy is a few rules in code.

## Policy

| Rule | Value |
| --- | --- |
| Ownership | Order email matches the requester's; "not yours" looks the same as "not found" |
| Return | Delivered within 30 days, not final sale, not more than bought and not yet returned |
| Refund | Only for recorded returns; amount calculated by the tool |
| Automatic refund limit | $100 per order in total |

Stricter checks added during implementation:

- The order number must appear in the ticket.
- Returns and refunds need words in the ticket that ask for them.
- On a multi-item order, the ticket must name the item.

## Duplicate protection

Each action has a key from the ticket, operation, order and item. It is saved before the call and
sent as `CREF`. On retry the tool looks for that key in the order system before acting again.

## Alternatives considered

- **Model-written replies:** friendlier, but needs a second check that claims match actions.
- **Model supplies refund amounts:** an injected or mistaken number would reach the order system.

## Dependencies

LiteLLM is pinned to 1.112.1 (published 2026-12-02). Versions 1.82.7, 1.82.8 and 1.107.0 were
compromised on PyPI in 2026
([March](https://docs.litellm.ai/blog/security-update-march-2026),
[October](https://docs.litellm.ai/blog/security-incident-oct-21-2026)). Upgrade deliberately.

## Limits

- One worker process is assumed; two could both pass a check before either writes.
- A return is refunded once it is recorded. Receipt of the goods is not modelled.
- The request checks are keyword matches and will misjudge some wording.
- If the order system cannot be reached, the error propagates; retrying is M4's job.

## Real-model check on the synthetic test set, 2026-12-17

`qwen3:8b` through Ollama on an Apple M5 with 24 GB, temperature 0, one run per case.

| Run | Cases | As expected |
| --- | --- | --- |
| First | 10 | 9. An off-topic question got a status reply. |
| After requiring a status question | 11 | 11 |

Second run: 26 model calls, no errors, median 1.4 s and maximum 3.8 s per call.

This is a smoke check, not an evaluation: the cases are few, and the fix was made in response to one
of them. In both injection cases the tool checks were never exercised by the real model (the gate
stopped one and the model escalated the other); unit tests with a scripted model cover them.
