# 0003 — Rule-based compliance gate

Status: accepted as part of the M2 plan, 2026-12-17.

## Context

Personal data must be removed before any model or embedding call, so a model cannot do the
detection. Rule 4 also says to escalate when a safe input cannot be produced.

## Decision

1. Normalise the text, so look-alike and invisible characters cannot split a value.
2. Replace emails, Luhn-valid cards, phone numbers, addresses and the requester's name with
   placeholders. The mapping stays in memory.
3. Escalate if anything left could still be personal data: a long number, `@`, a street or ZIP hint,
   a word such as "sister" not followed by a placeholder, or a capitalised word not on a fixed list.
4. Escalate empty, oversized or apparently non-English text, sensitive identifiers, text that
   already contains placeholders, and any error.

Order responses are rebuilt from an approved list of fields. Customer and payment data are never read.

## Alternatives considered

- **Presidio with spaCy:** better at unseen names, but large dependencies and still not complete.
- **Local model as detector:** breaks rule 4.
- **Redact unknown words instead of escalating:** fewer escalations, but the agent would act on text
  with holes in it.

## Measured on the synthetic test set, 2026-12-17

| Set | Tickets | Labelled values leaked | Escalated |
| --- | --- | --- | --- |
| Generated from 8 templates, seed 20261216 | 120 | 0 | 15 |
| Hand-written hard cases | 18 | 0 | 10 |

All escalations were expected. The same author wrote the rules, the word list and both sets, so this
is **not an independent test** and says little about real tickets.

## Known limits

- A lowercase name with no cue word passes ("tell marcus it is on the way"). There is a test marked
  as an expected failure.
- A name that is also a word on the list ("May", "Will") passes unless it is the requester's.
- The word list is small, so real tickets will escalate more often than the templates do. M5 should
  report the escalation rate on a more varied set.
- Only English is handled, and the language check is a rough word count.
