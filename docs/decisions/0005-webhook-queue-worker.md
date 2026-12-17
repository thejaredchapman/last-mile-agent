# 0005 — Webhook, queue and worker

Status: accepted as part of the M4 plan, 2026-12-17.

## Decision

- The webhook carries only a ticket ID, so no customer data sits in the request or queue.
- SQLite queue with one job per ticket. One worker.
- The worker saves what it will write before writing. A retry reuses it without calling the model.
- Before each comment it reads the ticket, then the comments, and writes with `safe_update`.
  If the same comment exists it does not post it again.
- 5 attempts with growing delays (10 s to 80 s between them), then the job is marked `failed`.
- Resolved: public reply, `pending`, `ai_processed`. Escalated: private note, `open`,
  `ai_processed` and `ai_escalated`, plus a public reply only if an action was taken.

## Verified on developer.zendesk.com, 2026-12-17

- A safe update collision returns 409 `UpdateConflict`
  ([source](https://developer.zendesk.com/documentation/ticketing/managing-tickets/creating-and-updating-tickets/)).
- Setting `tags` replaces existing tags
  ([Tickets](https://developer.zendesk.com/api-reference/ticketing/tickets/tickets/)).
- Comments are added through the ticket update; `public: false` is an internal note
  ([Ticket comments](https://developer.zendesk.com/api-reference/ticketing/tickets/ticket_comments/)).
- The signature is `base64(HMACSHA256(TIMESTAMP + BODY))`
  ([source](https://developer.zendesk.com/documentation/webhooks/verifying/)).

## Assumptions to confirm at M6

- The signature timestamp is ISO 8601, and retries arrive within 5 minutes of it.
- `GET /api/v2/tickets/{id}` and `GET /api/v2/users/{id}` return the fields used.
- A posted comment reads back with the same text, ignoring whitespace. If Zendesk reformats it,
  the duplicate check would miss it.
- OAuth scope `read write` is enough.
- The trigger can send `{"ticket_id": "{{ticket.id}}"}` and exclude the `ai_processed` tag.

## Limits

- A ticket is handled once. Later customer replies go to a person.
- A job that fails for good leaves the ticket untouched and visible only in the queue and logs.
- The stand-in behaves as we understand Zendesk, so its tests cannot prove the live integration.
