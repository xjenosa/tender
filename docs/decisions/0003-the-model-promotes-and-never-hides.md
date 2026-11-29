# 0003. The model promotes and never hides

Status: Accepted, 2026-10-11. The "Local first" bullet is superseded by ADR 0012.

## Context

**Missing a tender costs a bid; seeing an extra one costs a click.** The two
errors are not worth the same, so the filter is built around the expensive one.

## Decision

- **A keyword match always goes to Bidding** and never asks the model.
- **The model only judges what the keywords missed**, and can only move a
  listing from the feed to Bidding.
- **Nothing is ever hidden by a rule or a model.** An unmatched listing waits in
  All Tenders until a person sends it on or marks it not relevant.
- **A model that is off, slow, wrong or unreachable changes nothing.** Its
  verdict is dropped and the keyword result stands.
- **The model is shown the title and the goods-or-services type**, never the
  attachment id, which is noise to it.
- **Local first.** Ollama with a Qwen model is the default backend, so listing
  data stays on the machine. The `api` mode is reserved and does nothing yet.

**PREMISE:** a missed tender is the costly error. If the feed grows so large
that nobody reads it, the cost of noise changes and this is re-read.

## Consequences

- The model's prompt leans towards yes when unsure.
- The interesting measurement is recall on relevant listings, then precision,
  speed and memory. Track D does that work.

## What would show this was wrong

**A relevant listing that only ever appears because a person found it in the
feed**, again and again. Then the keywords or the model need work, not the rule.
