# Demo sprint: Tue Dec 1 and Wed Dec 2, 2026

Goal: add three small things that make the Fri Dec 4 presentation more convincing, without risking the flow that already works. Everything else goes on the "next MVP" slide at the end of this page.

**Status: proposed by Bona on Tue Dec 1. Jalen and Uriel confirm or change their tasks today, before they start.**

Read [AGENTS.md](../AGENTS.md) first. This sprint sits beside the week 2 plan in [week-2.md](week-2.md) and does not replace it.

## Rules for the sprint

- **Nothing here may break the working demo.** If a task is not reviewed and passing by **Thu 10 am**, it is cut and not merged. Nobody is blamed; the slide says "next".
- **Do not touch the GC page, the approval routes or the database schema.** J8's backend is merged, but the GC page still uses the old routes until U8 ships. The email link keeps the same address format.
- **Tad's data never enters the repository**, the slides or the demo. Use invented data only.
- **AI is advisory.** It never approves anything, and we do not present its prices as reliable.
- **Fast track is a proposed rule**, not confirmed by Con. Say "proposed" on stage.
- Keep branches small, one task each. Reviewers are named in each task.

## Timeline

| When | What |
| --- | --- |
| Tue Dec 1 (today), by midday | Everyone reads their task and says what could go wrong. Uriel checks what S3 needs from the data. Build starts. |
| Wed Dec 2, noon | Pull requests open for S1, S2 and S3 |
| Wed Dec 2, evening | Reviewed and merged, or still in review |
| Thu Dec 3, 10 am | Last chance to merge; anything not merged is cut. `main` frozen after that, with fixes only. |
| Thu Dec 3, afternoon and evening | Full rehearsal on the demo PC and phone (S4) |
| Fri Dec 4 | Presentation |

## S1 Styled approval email

- **Owner:** Jalen. **Due:** Wed Dec 2, noon. **Reviewer:** Bona.
- **Task:** The GC's email is plain text today. Send an HTML version that looks like a change order request: project and change title, scope, cost, extra calendar days and one clear **Review** button. Keep a plain-text version in the same message for mail apps that block HTML.
- **Done when:** A test email arrives, looks right in Gmail on a phone, shows the scope, cost and days correctly, and its button opens the existing review page. Opening the link still decides nothing. The fast-track heads-up email keeps its "wording to be agreed" note. A test covers both versions of the message.
- **May edit:** `backend/services/email.py`, `backend/tests/`.
- **Do not change:** the link address, routes or schemas.

## S2 The AI quotes the sentence it relied on

- **Owner:** Bona. **Due:** Wed Dec 2, noon. **Reviewer:** Jalen.
- **Task:** Ask the model to quote the exact sentence of the original proposal that decided its scope call. The code checks that the sentence really appears in the proposal text, ignoring spacing. If it does, the reason shown to the estimator ends with `Proposal says: "…"`. If it does not, the quote is dropped and nothing else changes. No new database column is needed. Bump the prompt version so stored suggestions stay comparable.
- **Done when:** On the invented test cases, excluded work shows a verified quote, included work quotes the line that covers it, and no invented quote is ever shown. The scope calls on the invented cases match the Nov 29 results (Nova Pro 21 of 21). Tests cover a verified quote, an invented quote and a missing quote. Nothing from real records is used to tune this.
- **May edit:** `backend/ai/`, `backend/tests/`, `docs/ai-poc-results.md` (one line noting the new prompt version).

## S3 Money waiting on the GC

- **Owner:** Uriel. **Due:** Wed Dec 2, noon. **Reviewer:** Bona.
- **Task:** On the manager's and estimator's overview, next to the existing "with the GC" count, show the **total dollars** of changes awaiting a decision, and how long the oldest has waited if the data has a sent date. Sum whole cents, not floating point dollars. Show a plain empty state when nothing is waiting.
- **Done when:** The total matches the changes in the awaiting list, updates when a change is sent or decided, and handles zero, one and many changes. The field user's screen is unchanged. Uses the data the app already loads; no new route. If the list does not carry what is needed, say so today rather than changing the backend.
- **May edit:** `frontend/`.

## S4 Demo story and rehearsal

- **Owner:** Bona, with all three. **Due:** Thu Dec 3 evening.
- **Task:** Update [demo-script.md](../docs/demo-script.md) to open with the finding that, as of Nov 19, only three of nine of the partner's change orders had written approval, then follow one invented change from report to a dated GC decision. Add the three new things where they fit. Prepare 4 or 5 invented changes at different stages so the S3 total has numbers. Check Supabase is awake and the demo PC clock is synced. Rehearse once start to finish on the demo PC and phone, including the fallback.
- **Done when:** The rehearsal runs end to end with S1 to S3 on `main`, or with any cut task removed from the script, and everyone knows their part.
- **May edit:** `docs/demo-script.md`, `docs/`.

## If something slips

| If this is not merged by Thu 10 am | We do this |
| --- | --- |
| S1 email | Keep the plain-text email and show the styled email as a mock-up on a slide |
| S2 quotes | Keep the current AI reason and mention quoting as next |
| S3 summary | Keep the existing counts |
| U8 GC page work | The demo uses the current GC page, which already works |

## Next MVP: for the slides

These are real, but not for Friday. Group them on one slide as the roadmap.

| Area | Next |
| --- | --- |
| **Better estimates** | More past change orders; a price list from the partner; the AI listing quantities while code does the pricing; the most similar past jobs for each request; testing Claude and GPT models; fine-tuning once there are enough records |
| **GC experience** | Reminders when a GC hasn't responded; a one-time code on the link; text-message links; a printable approval record |
| **Field experience** | Voice notes turned into a clear description; the AI cleaning up a rough description; offline photo upload |
| **Platform** | Hosting over HTTPS; private photo storage; the safer GC link session; staying signed in |
| **Business** | Integrations with accounting and GC portals; onboarding several companies; billing; the fast-track rule confirmed with Con |
