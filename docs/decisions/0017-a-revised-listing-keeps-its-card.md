# 0017. A revised listing keeps its card

Status: Accepted, 2026-10-17. Track A. Follows ADR 0016.

## Context

**A listing's reference is its first attachment id (ADR 0016), and that id can
change.** A buyer who revises an invitation uploads a new file, and every
database filled before ADR 0016 holds the last attachment's id for listings
with two. Matched on the id alone, each of these came back as a new listing,
and a card someone had already moved into Bidding got a twin in All Tenders.

## Decision

- **When a listing's id is unknown, look for the same listing by its title and
  buyer.** Exactly one earlier listing from the same source, with the same title
  and buyer and another id, is that listing: its id is updated and its card,
  stage and notes stay. All Tenders marks it Updated, showing the old and new
  reference.
- **Only a listing not seen in the last 10 minutes counts.** Two listings with
  the same title and buyer read in one refresh stay two listings.
- **No guessing.** If more than one earlier listing fits, the new id becomes a
  new listing.

**PREMISE:** an exact title and buyer pair names one tender at a time. ADR 0016
found no repeated pair in the fixtures or the live reads. If two different
tenders with the same title and buyer turn up at different times, this is
re-read.

## Consequences

- The first refresh after ADR 0016 updates the two-attachment listings in
  place, once, instead of adding them again. A dry run on the fixtures: 12
  listings before and after, 4 updated.

## What would show this was wrong

**Two different tenders merged into one card**, seen as a card whose title and
buyer match but whose details belong to another listing.
