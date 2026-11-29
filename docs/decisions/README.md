# Decisions

**One file per decision, numbered, newest last.** A decision that lives only in
a pull-request comment is one the next person re-argues.

**Read this index first.** It says what each decision was in a line or two, so a
session can tell whether it needs the file without opening all of them.

**Adding one:** copy the shape of any file here. Next number, kebab-case name,
under a page. Context, Decision, Consequences, and what would show it was
wrong, with **the premise stated inside the decision**.

Numbers 0001 and 0018 are not part of this copy.

---

- **0002 CIVD's public listings are the only source, read from saved pages.**
  Two pages saved on 11 October 2026, no network, list type 1 only. The
  attachment id is the reference and the date a card stops showing is the
  deadline.
- **0003 The model promotes and never hides.** A keyword match wins without
  asking the model; the model only lifts what the keywords missed; a broken
  model changes nothing. Local Ollama first, until ADR 0012.
- **0004 Keywords are learned from submitted bids.** Moving a card into Submitted
  adds its title's words, add only, with a five-business-day wait after a
  removal.
- **0005 The look follows wardrobe.** Off-white, near-black, square, Inter, light
  only. The source stripe is the one colour that means something.
- **0006 The rules are in AGENTS.md, and CLAUDE.md reads them.** One copy for
  every member's agent.
- **0007 The build splits by surface, four ways.** The frame, the source, the
  filter, the model. Names are in README.md.
- **0008 No comments and no docstrings.** Names and the docs folder carry the
  meaning; the fixtures are exempt.
- **0009 All Tenders shows every listing.** The ones already in Bidding stay,
  shaded, tagged with their stage, and say how they got there.
- **0010 Closed listings leave All Tenders after 30 days.** Search still finds
  them; one never sent to Bidding is deleted at 60 days; cards in Bidding stay.
- **0011 The research is topic 4.** The keyword gate, Jev and a general LLM,
  compared on triaging CIVD listings: recall first, then precision, speed,
  cost and reliability.
- **0012 Models run through OpenRouter, not Ollama.** One API and one key, from
  `OPENROUTER_API_KEY`, never stored; what is sent is already public.
- **0013 The model's id picks how it is called.** Jev goes to the decisions
  endpoint and promotes at a probability of 0.5; any other id is a chat model.
- **0014 The evaluation also runs local models.** `ollama:<tag>` specs are scored
  on the same labelled listings, warm, with tokens per second and memory.
- **0015 The keyword list in this copy is a short example.** The research's
  longer list stays out; ten generic terms stand in, and `tools/gate_terms.py`
  scores any list against your own labels.
- **0016 A listing is identified by its first attachment id.** The last
  attachment is a declaration form and changes when a file is added; list types
  2 and 3 were read by hand and stay out of the app.
- **0017 A revised listing keeps its card.** An unknown id with the same title
  and buyer as one earlier listing, not seen in the last 10 minutes, updates that
  listing instead of adding one.
- **0019 Dates run from the day the pages were saved.** 11 October 2026 is the
  day every closing date, window, reminder and the calendar counts from; when
  something happened stays the real time.
