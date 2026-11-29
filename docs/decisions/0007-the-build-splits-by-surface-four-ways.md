# 0007. The build splits by surface, four ways

Status: Accepted, 2026-10-11.

## Context

**Four of us work in one repository on one research project.** Split by layer,
everybody would edit the same files every day.

## Decision

**Split by SURFACE. Each track owns whole files and the tests beside them.**

- **A, the frame:** the app, the database, the pages and their tests.
- **B, the source:** the CIVD reader and the saved pages.
- **C, the filter:** the keyword gate, the learning helpers, the keyword list.
- **D, the model:** the model client and the evaluation that answers the
  research question.

**A session works out which of us it is from `git config user.name`.** The table
is in README.md, and members may swap tracks by editing it.

**PREMISE:** four people, four surfaces of similar size. If a track runs dry
while another falls behind, re-read this.

## Consequences

- Changing a file outside your track is a pull request its owner reviews.
- The keyword seed list sits in `src/db.py`, beside the database code, so a
  change to it is reviewed by tracks A and C.

## What would show this was wrong

**One track idle for a week while another falls behind.**
