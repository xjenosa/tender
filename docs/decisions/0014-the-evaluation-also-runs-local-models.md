# 0014. The evaluation also runs local models

Status: Accepted, 2026-10-14. Adds to ADR 0011 and ADR 0012. Context corrected
on 2026-10-17: the topic-4 brief does not ask for local models, so whether the
report keeps them is for the group to decide.

## Context

**Track D's brief once asked for local models.** Before topic 4 was chosen it
named local models of different sizes and quantization levels, a cloud model,
and tokens per second and memory. Since ADR 0011 the brief asks for the keyword
gate, Jev and at least one general LLM, so local models are an addition and not
a requirement: they stand in as small general LLMs. ADR 0012 left Ollama in
place without depending on it, which left nothing in the evaluation to run one.

## Decision

- **The evaluation runs a local model when its spec starts with `ollama:`**, for
  example `ollama:qwen2.5:3b-instruct-q4_K_M`. Any other spec is an OpenRouter
  model id, as before.
- **Local models are measured warm.** One throwaway call loads the model before
  the timed calls, so load time is not counted as latency.
- **Speed and memory come from Ollama itself.** Tokens per second is the tokens
  produced over the time Ollama spent producing them. Memory is the size Ollama
  reports for the loaded model, read after the last call. The model is then
  unloaded so the next one is measured alone.
- **The app is unchanged.** Local models stay a Settings option. Only the
  evaluation compares them.

**PREMISE:** the group wants a size and a quantization comparison on this
machine, a laptop with 16 GB of memory. If a model that size does not fit, the
comparison stops at the largest one that does and says so.

## Consequences

- Cloud and local models are scored on the same labelled listings and reported
  in the same table, so the research question can name where a small local model
  is enough.
- A local run needs Ollama installed and each tag pulled first. Nothing in the
  tests needs either.

## What would show this was wrong

**Local results that vary more between runs than between models.** Then the
sample is too small to rank them, and the report says so.
