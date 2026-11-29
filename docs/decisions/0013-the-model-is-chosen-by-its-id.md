# 0013. The model's id picks how it is called, and Jev promotes at 0.5

Status: Accepted, 2026-10-13. Builds the `api` mode ADR 0012 asked for.

## Context

**Jev and a general LLM are called differently.** A general LLM takes a prompt
and returns text. Jev takes a state and a typed question and returns a
probability, with no reason. Settings has one model field, so the app needs one
rule for telling them apart.

## Decision

- **A model id that contains `typesafe/jev` is sent to the decisions endpoint.**
  Any other id is sent to chat completions. An empty id means
  `google/gemini-3.5-flash-lite`.
- **Jev is asked one yes or no question** and promotes a listing when its
  probability is 0.5 or more. The card shows the probability, such as "Jev 0.84",
  because Jev gives no sentence.
- **A missing key turns the model off.** The keyword result stands and nothing
  else changes, as in ADR 0003.
- **Every call can report its own cost.** The client returns the answer, the
  time taken, the tokens, the cost, whether the reply was malformed and any
  error, so the evaluation measures what the app does.

**PREMISE:** 0.5 is a starting line and not a finding. Of the 41 listings read
on 2026-10-13, Jev's promotions that were clearly services sat at 0.52 to 0.54.
The evaluation picks the line from recall and precision on the labelled set,
and this is re-read when it does.

## Consequences

- The endpoint for Jev is OpenRouter's alpha decisions API, so its path or
  reply may change. A reply without the expected answer counts as malformed.
- A model failure and a model "no" both come back as "not relevant" to the app.
  The evaluation reads the fuller result, so it can tell them apart.

## What would show this was wrong

**A line that has to differ for every model or every week.** Then the choice
belongs in Settings and not in a constant.
