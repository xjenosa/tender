# 0011. The research is topic 4: a decision model against general LLMs

Status: Accepted, 2026-10-13.

## Context

**The course offers topic 3, local and on-device models, and topic 4, decision
models against LLMs.** The group calls its models through OpenRouter (ADR
0012), which rules out a study of running them locally. The app's model step
is already a bounded decision: could a supplier of rotating equipment and spare
parts bid on this listing, yes or no.

## Decision

**Topic 4.** The research question, narrowed to this app: *for triaging CIVD
tender listings, does a decision model such as Jev beat a general-purpose LLM on
accuracy, speed, cost or reliability, and when is the LLM the better choice?*

- **Compared:** the keyword gate alone as the baseline, Jev, and at least one
  general LLM asked for JSON, all on the same labelled set.
- **Measured:** recall first, because a missed tender is the costly error
  (ADR 0003), then precision, latency, cost per 1,000 listings, how often an
  answer comes back malformed, and whether Jev's probabilities can be trusted.
- **The hybrid is already built:** keywords first, the model only for what they
  missed, and a model that can only promote. Escalating Jev's unsure answers to
  an LLM is the natural next step to test.

**PREMISE:** Jev stays available on OpenRouter until the report is due, and the
labelled set holds enough borderline listings to tell the systems apart. If
Jev goes away, the study compares general LLMs of different sizes instead.

## Consequences

- Track D runs the evaluation, and track C the keyword baseline.
- The demo shows the same triage the report measures (docs/Demo.md).

## What would show this was wrong

**Every system scoring near perfect.** Then the task is too easy to say
anything, and the labelled set needs harder cases.
