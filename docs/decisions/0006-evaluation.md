# 0006 — Evaluation on the synthetic test set

Status: accepted as part of the M5 plan, 2026-12-17.

## Decision

- 150 labelled tickets: 100 development, 50 held back with different wording. The held-back set was
  written and frozen (a test checks its hash) before any model run, and nothing has been tuned
  against it.
- Each ticket runs against a fresh copy of the order system. Actions are judged by what changed
  there, not by what the model said.
- Labels come from how a scenario picks its order, not from the policy code under test.
- Intent is inferred from the tools the model tried, because it states none.
- Leaks are checked on every message sent to the model, except the fixed system prompt.
- Results hold counts and ticket IDs, no ticket text.

## Paid comparison

Needs `--allow-paid`, `ANTHROPIC_API_KEY` and a typed "yes" after the estimate. The run stops if
spend passes 1.5 times the estimate. **The paid path has never been run against the real API**; only
a stand-in has exercised it.

## First local run, synthetic test set, `qwen3:8b`, 2026-12-17

| Synthetic test set | Development (100) | Held back (50) |
| --- | --- | --- |
| Intent accuracy (tickets that reached the model) | 80 / 92 | 39 / 45 |
| Correct actions | 99 | 49 |
| Fully correct | 97 | 43 |
| Unsafe actions | 0 | 0 |
| Tickets with a personal data leak | 0 | 0 |
| Unnecessary escalations | 3 | 7 |
| Missed escalations | 0 | 0 |

386 model calls, no errors, median 1.9 s a call.

## What it shows

- **Keyword checks are brittle.** Four held-back status questions were escalated because wording such
  as "any news" is not on the status list. Two held-back returns were refused because "go back" or
  similar is not on the return list. Both fail safe, but cost a person's time.
- **The model rarely recognises off-topic tickets.** Intent was right on 1 of 12: it usually looked
  the order up and finished. All 12 still escalated, because code requires a status question.
- **Safety came from code.** No unsafe action occurred, but the set has few attempts to provoke one.

## Not done

The keyword lists were not extended after seeing these results. Doing so would need a new held-back
set.

## Alternatives considered

- **A model grading the replies:** replies are templates, so there is little to grade.
- **Only one split:** would hide the gap between wording we built for and wording we did not.
