# 0009. All Tenders shows every listing

Status: Accepted, 2026-10-12.

## Context

**All Tenders used to list only what no keyword matched.** A listing that went
to Bidding, by keyword, by the model or by hand, left the page. To the person
reading it, a listing seemed to vanish, and there was no one place to see
everything CIVD had published.

## Decision

- **All Tenders lists every captured listing** that has not been deleted.
- **A listing already in Bidding looks settled:** a shaded card with no shadow,
  a solid tag naming where it sits (for example, Bidding: Spotted), and Open
  card in place of Send to Bidding and Not relevant.
- **Its detail says how it got there:** the keyword that matched, the model and
  its reason, or a person.
- **What a person marked not relevant stays hidden** until a search asks for it,
  as before.

**PREMISE:** the page is short enough to read whole. The saved pages hold 12
listings; a read of the live site in October 2026 brought in about 40.

## Consequences

- The Bidding board is still where work happens; All Tenders is where a person
  sees everything and catches what the filter missed.
- The search covers listings in Bidding too.

## What would show this was wrong

**Settled cards crowding out the ones still waiting for a person.** Then the
listings in Bidding are hidden by default behind a toggle, and this is re-read.
