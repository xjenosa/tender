# 0008. No comments and no docstrings

Status: Accepted, 2026-10-11.

## Context

**The owner writes no comments in course code**, and holds every course
repository to that. A comment that narrates what the code does goes stale the
first time the code changes and nobody notices.

## Decision

**No comment and no docstring in any code file, in `.gitignore` or in
`requirements.txt`.** Names carry the meaning. A number that needs explaining
becomes a named constant. Anything a reader truly needs goes in README.md or an
ADR, where it is read on purpose.

The fixtures are exempt, since they are saved exactly as CIVD sent them.

**PREMISE:** names and the docs folder can carry what a reader needs. If a
member keeps reaching for a comment to make something safe to change, that is a
sign the name or the design is wrong, and this is re-read.

## Consequences

- `tools/no_leak.py` fails on a comment or docstring in `src/`, `tests/` or
  `tools/`.
