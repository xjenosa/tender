# 0005. The look follows wardrobe

Status: Accepted, 2026-10-11.

## Context

**A group project needs one look that nobody has to design from scratch.** The
owner's other public projects, wardrobe and wishlist, already have one, and it
is plain enough to stay out of the way of the listings.

## Decision

**tender looks like wardrobe and wishlist:** minimal and quiet.

- Wardrobe's palette: a quiet off-white page, white cards, near-black type, one
  deep red kept for actions that remove something.
- Inter, with the system sans-serif behind it. Square corners. Small uppercase
  labels.
- Light only. One palette, one set of screens to check.
- **The source stripe on a card is the one colour that carries meaning.** It is
  set per source in Settings.

**PREMISE:** wardrobe's style follows Thijs Simonian's open-source Wardrobe app,
which is MIT-licensed and credited in README.md. If that credit or licence
changes, this is re-read.

## Consequences

- Every colour is a token in `src/static/style.css`.
- The font is not shipped in the repository; a machine without Inter falls back
  to its system font.

## What would show this was wrong

**A colour that means something without saying what,** or a screen that is
hard to read because of the palette.
