# 0012. Models run through OpenRouter, not Ollama

Status: Accepted, 2026-10-13. Supersedes the "Local first" bullet of ADR 0003.

## Context

**ADR 0003 made a local Ollama model the default.** That needs an install, a
model download of several gigabytes and a capable GPU on every member's
machine. OpenRouter reaches many models, Jev included, through one API with a
key.

## Decision

- **The model step calls OpenRouter**, through the mode Settings reserved as
  `api`. Track D builds it in `src/ai_relevance.py`.
- **The key comes from the `OPENROUTER_API_KEY` environment variable.** It is
  never stored in the database, shown on a page or committed.
- **The Ollama mode stays** for anyone who wants it, but nothing depends on it.
- **Everything else in ADR 0003 stands:** keyword matches never reach the model,
  the model only promotes, and a model that fails changes nothing.

**PREMISE:** what is sent is public. The model sees a listing's title, its
goods-or-services type and the supplier profile built from the keyword list,
all of which are in this repository or on CIVD already. If anything private,
such as notes or prices, is ever sent, this is re-read.

## Consequences

- Each call costs money; track D reports the cost per 1,000 listings.
- Track A shows in Settings whether a key is set, once track D's client lands.

## What would show this was wrong

**The bill, or OpenRouter's limits, getting in the way of the evaluation.**
Then the evaluation runs on a sample, or a local model comes back.
