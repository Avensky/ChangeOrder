# Agent rules for ChangeOrder

These rules apply to every coding agent on this repository (Claude Code, ChatGPT, or any other), and to the people running them. Read this file first, then your task in [tasks/week-2.md](tasks/week-2.md). From Dec 1 to Dec 4, 2026 also read `tasks/demo-sprint.md` if it exists: it holds the two-day demo sprint and what must not change before the presentation.

ChangeOrder helps field workers report a change to contracted work, lets the office price it, and gets the general contractor's approval from an emailed link. The full design is in [SPECIFICATIONS-v0.2.MD](SPECIFICATIONS-v0.2.MD). `frontend/AGENTS.md` adds Expo-specific rules for anything under `frontend/`.

## Roles (confirmed Nov 11, 2026)

| Person | Role | Area they own |
| --- | --- | --- |
| Bona | Project coordinator, database lead, AI lead | `backend/db/`, `backend/ai/`, migrations, `docs/` outside the spec |
| Jalen | Backend API lead | `backend/api/`, `backend/schemas/`, `backend/services/`, `backend/tests/` |
| Uriel | Frontend lead, architecture and specification owner | `frontend/`, `SPECIFICATIONS-v0.2.MD` |

An agent works for the person who started it and edits only that person's area. If a task needs a change in someone else's area, do not make it: describe what is needed in the PR description and ask that person.

Two rules protect shared files:

- Only Bona's agents change `backend/db/models.py` and the migrations. There is one writer for the database.
- Anyone who adds a dependency (`backend/requirements.txt`, `frontend/package.json`) says so in the PR description.

## Decisions in force

- **Persistence is Supabase (PostgreSQL).** The schema is in `backend/db/models.py` and `backend/db/migrations/`. The repository layer in `backend/db/repository.py` exposes the same functions as `backend/services/store.py`, and the routes use it. The SQLite prototype in `services/store.py` stays as a fallback until the full workflow passes on Supabase. **Do not add features to `store.py`**; if a route needs new data behaviour, ask Bona so it lands in the schema and the repository first.
- **Fast track and staff sign-in are in the current scope** (see `tasks/week-1.md`). The fast-track rule is not yet confirmed by Con; call it "proposed" and do not change it.
- **The AI runs on Amazon Nova Pro for now (decided Nov 30).** Claude is not available on the project's AWS account, so `BEDROCK_MODEL_ID` is `us.amazon.nova-pro-v1:0` in a US region. Only a US inference profile (an id starting `us.`) is allowed; the worker in `backend/ai/suggest.py` refuses anything else. Do not switch models, accept new model terms or retry Claude or GPT unless Bona says they are available. Before switching back to Claude, `suggest.py` needs changes, because it sends settings current Claude models handle badly.
- **AI prices are not reliable yet.** Its scope calls matched how real jobs were billed, but its price ranges mostly missed (see `docs/ai-poc-results.md`). Present them as a rough starting point the estimator replaces, and never describe the AI as accurate.
- **Hosting is on hold** until after the meeting with Con (`docs/hosting.md`). Do not create hosting accounts or deploy.
- **Photos:** J9 is merged. With `SUPABASE_SECRET_KEY` set, photos go to the private Supabase bucket `change-photos` (`docs/photo-storage.md`); without it they stay on local disk. The key is backend-only and stays off the demo PC until the photo screen (U9) ships.
- **Until the Dec 4 presentation** the demo must keep working. Do not change the GC page, the approval routes or the database schema without Bona. J8's backend is merged, but the GC page still uses the old approval routes until U8 ships.
- Only Bona (or an agent Bona started) runs migrations or touches the Supabase project.

If your chat with your person says something that differs from this file, ask them to update this file in a PR rather than relying on the chat.

## Working on a task

1. Read your task in `tasks/week-2.md` (and `tasks/demo-sprint.md` while it applies): owner, due date, dependencies, "done when", files you may edit.
2. Create a branch from the latest `main` named `<task-id>-<short-slug>`, for example `b2-schema-v2`. One task per branch.
3. Do only that task. Stay inside the files the brief allows.
4. If the task depends on work that is not merged yet, code against the agreed contract (the repository function signatures or `docs/openapi.json`) with a fake or stub. Do not wait, and do not edit the other person's area to unblock yourself.
5. Run the checks below, then open a pull request to `main` using the PR template.

## Finishing a task

Commit in small steps and push your branch. If `gh` is not installed, write the PR description following `.github/pull_request_template.md` to `PR_DESCRIPTION.md` at your worktree root (uncommitted) and report the branch name and the compare link `https://github.com/Avensky/ChangeOrder/pull/new/<branch>`. Work only in your own worktree and never edit your person's main checkout. In your final message say what is done, what you could not verify, and any question for your person.

## Commands

Run from the repository root unless noted.

| Purpose | Command |
| --- | --- |
| Install everything | `npm run install` |
| Run backend and app | `npm run dev` |
| Backend tests (Windows) | `cd backend` then `.\.venv\Scripts\python.exe -m unittest discover -s tests` |
| Backend tests (Linux, CI) | `cd backend && python -m unittest discover -s tests` |
| Frontend types | `npm run typecheck` |
| Frontend lint | `npm run lint` |
| Refresh the API description | `cd backend && python -c "import json; from main import app; print(json.dumps(app.openapi(), indent=2))" > ../docs/openapi.json` |

## Definition of done

- The "done when" line in the task brief is true, and the PR description says how you checked it.
- Backend tests pass, `npm run typecheck` and `npm run lint` pass. The GitHub check runs the same commands; do not merge a PR whose check fails.
- If routes or schemas changed, `docs/openapi.json` is refreshed in the same PR.
- Anything you could not check automatically, such as behavior on a phone, is listed in the PR description as a manual test with its result.
- No secrets, `.env` files, or personal data in the diff.

## Pull requests and review

- Open small PRs, at least daily. Bring your branch up to date by merging `main` into it, not by rebasing: other PRs may be stacked on your commits, and a rebase gives them new identities.
- A person reviews and merges every PR. Agents never merge and never push to `main`.
- Reviewers: Jalen reviews Bona's database-facing changes and Uriel's API-facing changes. Bona reviews Jalen's schema use. Uriel reviews Jalen's API contract changes.
- An agent may do a first-pass review in a separate session, but that does not replace the human review.

## Guardrails

- Never commit or print `.env` values, Supabase keys, email keys, or tokens. Keys live in each person's local `.env` and in the host's secret settings.
- **Tad's data never enters this repository.** Not the files, excerpts, names or amounts, and not in PRs, issues, chat summaries, slides or any test sandbox. It stays in the private US bucket, and results are reported as counts, ratios and costs only. This repository is public. Anything about the NDA goes to Bona.
- Test sandboxes and public tools get invented cases only.
- Do not create cloud accounts, access keys or subscriptions, accept third-party terms, or spend money without Bona's explicit yes for that action.
- Never delete or rewrite another person's branch.
- Never run destructive database commands (drop, truncate, reset) against the shared Supabase project. Use migrations, reviewed in a PR.
- Do not edit `SPECIFICATIONS.MD` (v0.1). The current spec is `SPECIFICATIONS-v0.2.MD`; change it only through Uriel.

## Domain rules every agent must follow

- **Personas:** field, estimator, manager, GC. Do not introduce "client" or "contractor" in new code or UI text. Old names in existing code are renamed by tasks B2 and U1.
- **GC approval is external.** The GC never signs in. They act through an emailed link with a random token; only its hash is stored. Opening the link must never approve or decline; only an explicit button press does.
- **Fast track:** for a high-priority change the manager authorizes work to start before the estimate. The estimator then adds the cost, and the GC still approves or declines it. A timeout never approves anything.
- **Statuses** (one set for code and database): `submitted`, `in_review`, `authorized_to_proceed` (fast track only), `awaiting_gc`, `approved`, `declined`, `withdrawn`.
- **Photos** are context for people, not AI input. Several photos per change. Photos should not be served from a public folder in the long term.
- **AI is advisory.** It suggests scope and cost; the estimator decides. It never approves anything.
- **Money** is stored as integer cents with a currency, never floats.
- **Tenants:** every record belongs to a company, and every query filters by it.
- **Staff sign-in** uses Supabase accounts. The server derives the caller's role from the verified token and never trusts a role or company sent by the app.

## When something is unclear

Do not guess on rules that affect who can authorize work or what a GC sees. Put the question in the PR description and flag it for Bona. Open decisions are listed at the end of `SPECIFICATIONS-v0.2.MD`.
