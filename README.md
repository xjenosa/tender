# Tender

**A Flask app that sorts tender listings from CIVD, the procurement portal of
SKK Migas, Indonesia's upstream oil and gas regulator.** A keyword list decides
first. A language model looks only at what the keywords missed, and can promote
a listing but never hide one. The app then tracks the listings worth bidding on,
from first sight to a submitted bid.

![The Bidding board after a refresh: one card the keyword list caught, and three the model added, each with its reason in a dashed box](docs/screenshot.jpg)

It is also the code behind an AIP444 group research project: on this one
triage task, how do a keyword list, a decision model (Jev) and a general LLM
(Gemini 3.5 Flash-Lite) compare?

**This copy runs on two saved CIVD pages, never the live site.**

## Run it

```
pip install -r requirements.txt
python src/app.py
```

Then open http://127.0.0.1:5050 and press Refresh sources. The keyword list is
a short example; put your own in Settings. For the model step, set
`OPENROUTER_API_KEY` and choose a mode and model in Settings.

- **Check everything:** `python -m unittest` and `python tools/no_leak.py`.
- **The demo** in our video follows `docs/Demo.md`.
- **Every decision** behind the code is in `docs/decisions/`, one file each.

## Who builds what

The code arrives one track at a time. Each track's owner moves it in, adds
their name below and writes their own section of this file.

| Track | Owns |
| --- | --- |
| A, the frame | the app, its pages and this repository's rules: Max (`xjenosa`) |
| B, the source | reading the saved CIVD pages: Ken (`Kenneth88880`) |
| C, the filter | the keyword list and how it is scored: Vansh (`vanshbarot08`) |
| D, the model | the model step and the evaluation: Paul (`minsikpaul92`) |

The rules every contributor follows, person or agent, are in `AGENTS.md`, and
what "done" means is in `docs/Acceptance.md`.

## A, the frame

`src/app.py` is the Flask app: All Tenders, the Bidding board, the Calendar,
Dismissed and Settings, with its pages in `src/templates/` and `src/static/`.
Each Refresh runs the keyword gate, then the model on what the keywords missed.
All Tenders shows every listing, the ones in Bidding shaded (ADR 0009); a
revised listing keeps its card (ADR 0017); closed listings leave after 30 days
(ADR 0010).

- **Check it:** `python -m unittest tests.test_app`.

## B, the source

`src/scraper.py` reads the two CIVD listing pages saved in `fixtures/`: each
card's title, buyer, closing date, goods or services, and its first attachment
id, which identifies the listing (ADR 0016). Refresh reads both pages, and
nothing reaches the live site (ADR 0002).

- **Check it:** `python -m unittest tests.test_scraper`.
- **List types 2 and 3** were read by hand for two weeks in October 2026. Type 2
  was empty and type 3 held only the yearly procurement-list letter, so the app
  reads type 1 alone (ADR 0016).

## C, the filter

`src/tender_filter.py` is the keyword gate: a listing whose title matches a
keyword goes straight to Bidding, and the model never sees it (ADR 0003).
`src/db.py` keeps the keywords, learns new ones when a card moves to Submitted
(ADR 0004), and holds the listings.

- **The keyword list here is a short generic example** (ADR 0015). Put your own
  in Settings.
- **Score a list:** `python tools/gate_terms.py --labels your_labels.csv` prints
  what each term caught and let through. The labels file stays on your machine.
- **Dates run from 11 October 2026,** the day the two pages were saved, so a
  listing closes on the same day whenever the app runs (ADR 0019).
- **Check it:** `python -m unittest tests.test_filter`.
- **What we found:** on our 214 labelled listings, the longer list the research
  used caught 2 of the 4 relevant ones and let through 14 others.

## D, the model

`src/ai_relevance.py` asks a model about each listing the keywords missed,
through OpenRouter with your own key in `OPENROUTER_API_KEY`. A general LLM
answers yes or no with a short reason; Jev answers one yes-or-no question with a
probability, and a listing is promoted at 0.5 or above (ADR 0012, ADR 0013). A
model can only promote a listing, never hide one (ADR 0003).

`evaluation/` scores the keyword gate, each model, and each model behind the
gate, against a labels file you write by `evaluation/labelling_rule.md`:

```
python evaluation/run.py --labels your_labels.csv --models google/gemini-3.5-flash-lite,typesafe/jev-1.14
```

- **What we found,** on 214 listings with 4 relevant
  (`evaluation/results/2026-10-29/report.txt`, charts in `docs/charts/`):
  Gemini 3.5 Flash-Lite caught 3 of the 4 with 29 false alarms, at 0.77 s a
  call and $0.18 per 1,000 listings. Jev 1.14 caught all 4 with 105 false
  alarms, at 0.17 s and $0.03, but its probabilities were poorly calibrated:
  Brier 0.31, against 0.02 for always guessing the base rate. No model returned
  a malformed reply.
- **The research used a longer keyword list and a fuller supplier profile**
  than this copy's short examples, so a run here gives different numbers.
- **Check it:** `python -m unittest tests.test_ai_relevance tests.test_evaluation
  tests.test_merge_labels`.
