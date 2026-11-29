# 0006. The rules are in AGENTS.md, and CLAUDE.md reads them

Status: Accepted, 2026-10-11.

## Context

**Members do not all use the same coding agent.** Claude reads CLAUDE.md and
follows an `@` import. Other agents read AGENTS.md and follow no import.

## Decision

**The rules live in AGENTS.md. CLAUDE.md holds the import and one line saying
why.** One copy, read through two files.

**PREMISE:** every agent a member uses reads CLAUDE.md or AGENTS.md. If one
reads neither, this is re-read.

## Consequences

- A rule is added to AGENTS.md. One added to CLAUDE.md is seen by Claude alone.

## Rejected

**A copy of the rules in each file.** Two copies drift, and each member reads
whichever one their agent opens.
