# The demo

**A run through the app on the saved CIVD pages, about 90 seconds.** It is the
working example in our presentation video, and anyone can repeat it.

## Before you start

- [ ] **Start from an empty board** on its own database: delete `data/demo.db`
      if it exists, then start the app with
      `TENDER_DB=data/demo.db python src/app.py` and open
      http://127.0.0.1:5050.
- [ ] **For the model step,** set `OPENROUTER_API_KEY` in the shell that starts
      the app, check the account has credit, and set the mode and model in
      Settings.
- [ ] **Time one refresh first.** Every listing the keywords miss is one model
      call.

## The run

| | Screen | Show | Say, in a line |
|---|---|---|---|
| 0:00 | All Tenders, empty | Press Refresh sources | It reads two saved pages of CIVD's public invitations. |
| 0:15 | Bidding | Spotted: plain cards and cards with a dashed MODEL box | Keywords catch the obvious ones; the model decides on what they missed. |
| 0:35 | A model card | "Why the model sent it", then "From the source" | It judges what is bought, goods or services, not who is buying. |
| 0:50 | All Tenders | The shaded cards already in Bidding; a search | Nothing is hidden: every listing is here. |
| 1:10 | Bidding, then Settings | Drag a card to Submitted; the new dashed keywords | It learns from what we bid on. |
| 1:25 | Back to the board | | Close on the research question. |

## If something goes wrong

- **No dashed boxes:** the model did not answer in time, or the key is missing
  or out of credit. Check the key and the account, then refresh again.
- **A second Refresh finds nothing new.** That is right: the saved pages do not
  change. Delete `data/demo.db` to start again.

## Rules

- **Only a real model on camera.** Never a stand-in, and never a reason typed
  in by hand.
- **Numbers in the video come from `evaluation/`**, not from what the demo
  showed on the day.
