# 0010. Closed listings leave All Tenders after 30 days

Status: Accepted, 2026-10-12.

## Context

**Nothing ever left.** CIVD stops showing a listing on its closing date, and a
refresh that no longer sees a listing does nothing to it. All Tenders, the
calendar and the database would only grow.

## Decision

- **A listing leaves All Tenders 30 days after it closes.** A search still finds
  it.
- **A listing never sent to Bidding is deleted 60 days after it closes**, the
  same 60 days as Dismissed and Not relevant.
- **A card in Bidding or Fulfillment is never deleted by a rule.** It stays on
  the board until a person moves or dismisses it.
- **A listing with no closing date counts from the last refresh that saw it.**
- **If CIVD extends a listing, the next refresh moves its closing date** and the
  count starts again.

**PREMISE:** a listing past its closing date can no longer be bid on. This is
not the hiding ADR 0003 forbids: that is about relevance, and a closed listing
is out of reach whatever its relevance. If CIVD starts accepting bids after the
date it shows, this is re-read.

## Consequences

- The day counts come from `db.today()`, so the tests fix the date instead of
  depending on the calendar.

## What would show this was wrong

**Someone searching for a listing a week after it was deleted, to check what it
asked for.** Then the 60 days grow, or closed listings are kept for good.
