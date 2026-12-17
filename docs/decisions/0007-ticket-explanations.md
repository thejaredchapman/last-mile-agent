# 0007 — Ticket explanations for non-developers

Status: accepted 2026-12-17.

## Decision

- A static view beside the scorecard, fed by a file the evaluation writes. No server.
- Explanations are fixed sentences chosen by reason code. The model does not write them, so they
  describe what the code did rather than a plausible story.
- Only gate output is shown. Gate handovers show a reason and no text. If a labelled value got
  through the gate, the text is withheld.
- Tool arguments are kept only if they passed validation.

## Alternatives considered

- **Model-written explanations:** readable, but could misstate why something happened.
- **Live view from the worker:** needs a server and stored ticket text.

## Limits

- It shows recorded test runs, not live tickets.
- A detail the gate misses and that was not labelled (possible in hand-written tickets) would appear.
- "The model chose to hand this to a person" is all that can be said for that case.
