# Memo: automating first responses for Quillmont Outfitters

*Quillmont Outfitters is fictional. This is an independent project. All figures come from a synthetic test set.*

**To:** Chief Technology Officer

## Problem

Order-status, return and refund tickets need someone to read the ticket, look the order up in the old
order system and reply. The system only speaks an undocumented XML format, so the help desk cannot
use it directly.

## What was built

A service that answers these three requests and hands everything else to a person. Customer details
are hidden before any AI model sees a ticket. Policy (who owns the order, the return window, a $100
refund limit) is enforced in code. Replies state only what was actually done.

## What the test showed

On the synthetic test set of 150 tickets (100 development, 50 held back), with a local model:

| | Development | Held back |
| --- | --- | --- |
| Right actions and right handover | 97 of 100 | 43 of 50 |
| Actions that should not have happened | 0 | 0 |
| Labelled personal data sent to the model | 0 | 0 |

## What this does and does not mean

- It shows the design works on tickets like the ones we wrote. **It does not predict a success rate
  on real tickets**, because the same person wrote the rules and the tests.
- Most failures were unnecessary handovers: safe, but they cost staff time.
- The privacy filter is rule-based and can miss a name typed in lowercase.
- No time or cost saving has been measured.

## Recommendation

Do not send automatic replies to real customers yet. First run it on a sample of real tickets with
replies held for a person to approve. That would measure how often it is right, how often it hands
over, and what the filter misses. It needs your privacy team's agreement, one worker's worth of
hosting and someone to review the drafts.

Before production: a stronger privacy filter, more than one worker, handling of follow-up messages,
and confirmation that returned goods arrived before refunding.
