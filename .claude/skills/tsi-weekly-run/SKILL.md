---
name: tsi-weekly-run
description: Operator runbook for The Swann Index (TSI) in production. Use it whenever the user asks whether last night's run worked, why the site didn't update or shows old data, how the model or the TSI Book did this week, to re-run the nightly job or refresh the site, to deploy, roll back or check Render/Vercel/GitHub Actions, about Neon branches (production vs dev) or applying a migration to production, about rotating a secret or token, or when anything on https://the-swann-index.vercel.app looks broken. Use it even if they just say "how did we do this week?" or "is the site up to date?".
---

# TSI operator runbook

TSI runs itself: a nightly GitHub Action updates the database and refreshes the site.
This runbook covers checking that, fixing it when it doesn't, the weekly review, and
the rare manual jobs (deploys, rollbacks, migrations, secret rotation). Project rules in
`CLAUDE.md` still apply; the ones that matter most here are repeated below.

## The system

| Piece | Where | Updated by |
|---|---|---|
| Site | https://the-swann-index.vercel.app (Vercel, root `web/`) | every push to `main`; nightly cache refresh |
| API | https://tsi-api-44wx.onrender.com (Render free web service `tsi-api`, Docker) | push to `main` touching `backend/`, after CI passes |
| Database | Neon project `nameless-morning-73071395`, branch **`production`** (`br-purple-frog-b5ee7m4a`) | nightly job only |
| Local dev DB | Neon branch **`dev`** (`br-long-dust-b5phcp0e`), a copy of production | local work (`backend/.env`) |
| Nightly job | `.github/workflows/daily-refresh.yml`, started 11:00 UTC by cron-job.org (GitHub schedule 14:23 UTC = backup) | `tsi run` (ingest, rate, grade, publish), then site refresh |
| CI | `.github/workflows/ci.yml` | every push and pull request; gates Render deploys |

Pages are served from Vercel's cache. The API is only called when the cache refreshes
(nightly, daily at most otherwise (#145), or on first visit to an uncached page). The free Render API
sleeps after ~15 idle minutes and takes up to a minute to wake, so a slow first API
call is normal, not an outage.

## Ground rules

- **Production is the Neon `production` branch.** Local tools (`backend/.env`) point at
  `dev`. Never put the production connection string in `backend/.env`; to touch
  production on purpose, use a temporary shell variable (see "Migrations").
- **Published predictions are immutable** (CLAUDE.md rule 2). Never edit or delete
  snapshots or picks in the database to "fix" a result; a DB trigger rejects updates
  anyway. Corrections happen by publishing new snapshots before kickoff.
- **Secrets never pass through the chat.** The owner pastes them into dashboards and
  GitHub themselves. When a check needs one, print booleans or lengths only.
- **Ask the owner before** running the nightly job by hand (it writes to production and
  spends CFBD calls), applying a migration, changing a workflow, or rolling back.

## 1. Daily check: did last night's run work?

```bash
gh run list --workflow daily-refresh.yml --limit 5
gh run view <run-id> --log | grep -E "ingest |rate |grade |board |publish |revalidated\"|Z [0-9]{3} /"
curl -s https://tsi-api-44wx.onrender.com/cfb/meta/current
curl -s https://the-swann-index.vercel.app/ | grep -oE "Model updated [^<]{0,40}" | head -1
```

cron-job.org starts the run at 11:00 UTC (6 AM EST / 7 AM EDT) through GitHub's
`workflow_dispatch` API (event `workflow_dispatch` in `gh run list`; #126). GitHub's own
schedule (14:23 UTC, often hours late) is only a backup: its `gate` job skips the run
when one refreshed in the last 20 hours (#191; GitHub has started it after midnight UTC). No run by ~12:00 UTC means cron-job.org didn't
fire: check its execution history (a 401/403 there = the GitHub token expired or lost
its Actions permission; a new fine-grained token goes into the cron-job.org job's
Authorization header, never into the repo).

What a healthy log says:

| Line | Meaning |
|---|---|
| `ingest 2026: N games, N stat rows, N new line snapshots` | CFBD refresh (~4 calls); line snapshots are stored only when numbers change |
| `rate 138 FBS teams, #1 ... -> model_runs.id=N` | new daily ratings + rankings |
| `grade N picks W-L-P, +X units` | locked picks of finished games graded; 0 on days without finished games |
| `board N games, N TSI Plays` / `publish N new snapshots (N unchanged), N picks` | predictions for every remaining game of the season (#226; was 8 days); a snapshot is inserted only when something changed, so expect a few hundred a night mid-season |
| `{"revalidated":"tsi",...}` then `200 0.4s /cfb`, `200 1.2s /cfb/teams/...`, ... | the site's cache was expired (`expire: 0`, Phase 12.2) and ~60 pages rebuilt one by one: 11 main pages plus the FBS and FCS Power Top 25 team pages (each with its full schedule since #223; the separate schedule pages are gone, #224); ~1-2 s each when fresh |

The last job (`transfer`, #179) puts Neon's transfer for the period on the run's summary page (`gh run view <run-id>` shows annotations): a warning means over 80 MB a day on average; an open issue "Neon transfer: on pace to go over" means find the cause (doc 10 §1) before the period runs out. "Skipped" means the `NEON_API_KEY` secret or `NEON_PROJECT_ID` variable is missing.

Then confirm `ratings_updated_at` from `/cfb/meta/current` matches the run, and the site's
"Model updated" time (US Eastern) matches it too. If the API is newer than the site,
the refresh step failed: see Troubleshooting.

## 2. Re-running the nightly job (owner's OK first)

```bash
gh workflow run daily-refresh.yml
sleep 10; gh run watch $(gh run list --workflow daily-refresh.yml --limit 1 --json databaseId --jq '.[0].databaseId') --exit-status
```

Re-running is safe: ingest reuses its cache and only spends calls on the in-progress
season, rating adds a new run, grading skips already graded picks, and publishing
inserts only what changed. It does spend ~4 CFBD calls.

To refresh only the site (no pipeline), the owner runs this in their own PowerShell
with the token from their password manager. Never ask for the token.

```powershell
$t = Read-Host "REVALIDATE_TOKEN" -AsSecureString
$plain = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($t))
Invoke-RestMethod -Method Post -Uri https://the-swann-index.vercel.app/api/revalidate -Headers @{ Authorization = "Bearer $plain" }
```

The response is `{"revalidated":"tsi",...}`. The next visit to each page gets the old
page once while the new one builds, so load the main pages once afterwards.

## 3. Weekly review

Run after the Sunday-morning nightly run has graded Saturday's games:

```bash
python .claude/skills/tsi-weekly-run/scripts/weekly_review.py            # last completed week, production API
python .claude/skills/tsi-weekly-run/scripts/weekly_review.py --week 9   # a specific week
python .claude/skills/tsi-weekly-run/scripts/weekly_review.py --api http://127.0.0.1:8000  # local dev API
```

It reads the public API plus the owner-only `/cfb/book/ledger` (decision #139), with the key
from `OWNER_API_KEY` (environment or `backend/.env`; never printed). Without the key it
skips the Book sections and says so. It prints Markdown: data freshness, the TSI
Book (season and the week's graded picks with CLV), the week's prediction accuracy vs.
the closing line, Power rankings with weekly movement, and next week's ranked games,
plays and biggest disagreements with Vegas.

How to read it, so one week isn't over-interpreted:

- **CLV is the signal; the W-L record is mostly noise** over 5–10 picks a week. Positive
  average CLV (lines moving toward TSI after it bets) is what the backtest showed every
  season. A run of negative-CLV weeks is the real warning sign.
- **Margin error:** the backtest gap to the closing line is ~0.4 points. Single weeks
  swing (week 8 was 1.0); look at the season-to-date row of `/model/report` (owner-only: `curl -H "Authorization: Bearer $OWNER_API_KEY" …/model/report`).
- **TSI's side vs. the closing spread** hovers near 50% by design (no spread edge), which
  is why the Book almost never bets spreads. Far below 50% for several weeks would be
  worth investigating; one bad week is not.
- Summarize for the owner in plain language with the main numbers. If the review shows
  something that changes how the model or Book should work, propose it as a scratchpad
  experiment (CLAUDE.md "Experiment before adopting"); don't change the model directly.

### Selection Sunday (each November): enter the FCS bracket

The NCAA announces the 24-team FCS field on the Sunday before Thanksgiving week, after
that morning's nightly run. CFBD then lists the first-round games but has **no seeds or
second-round pairings**, so the bracket is entered by hand (#157):

1. Add the season to `backend/src/tsi/sim/fcs_brackets.py`: 24 team slugs by position
   (seeds 1–16, then the unseeded team that visits seed 16 at position 17, …, the one at
   seed 9 at position 24). Confirm the quarterfinal pairings (1/8 v 4/5, 2/7 v 3/6 in 2026).
2. Run the tests, commit and push before the next 11:00 UTC run (backend only: no site build).
3. The next run checks the first round against CFBD's games (a mismatch is logged and
   leaves FCS odds empty), plays the bracket, and may swap the FCS game of the week for a
   playoff game. Check `/cfb/playoffs/fcs` on the site afterwards (API:
   `/cfb/playoff?division=fcs`, `official: true`).

### Selection Sunday (each December): enter the CFP field

The committee announces the 12-team field on a Sunday (2026: Dec 6), after that morning's
nightly run. CFBD lists the games but no seeds, so the field is entered by hand (#213):

1. Get the 12 seeds from the official announcement and have the owner confirm them. Check
   the format in `backend/src/tsi/sim/cfp_format.py` too (it changes most years),
   especially the quarterfinal pairings (2026, no re-seeding: 1 meets the 8/9 winner,
   2 the 7/10, 3 the 6/11, 4 the 5/12).
2. Add the season to `CFP_BRACKETS` in `backend/src/tsi/sim/cfp_brackets.py`: the 12 team
   slugs by seed and the announcement time in UTC (import `UTC` from `datetime`). A run
   before that time ignores the field. Also enter `quarterfinal_bowls` (the bowl of seeds
   1-4's quarterfinals, in that order; 2026: Peach, Fiesta, Cotton, Rose): the bye teams'
   Next Game cards name them (#227).
3. Run the tests, commit and push before the next 11:00 UTC run (backend only: no site
   build). Check that CI passed and Render deployed.
4. After that run, check that `/cfb/playoffs` says "Bracket" with the 12 seeds, and that
   `/cfb/playoff?division=fbs` has `official: true`. A bracket with an unknown or repeated
   team, or one that contradicts a first-round game CFBD lists, is logged and ignored, and
   the projected field stays. Games CFBD hasn't listed yet are fine. Then check a bye
   team: `GET /cfb/teams/{seed-1 slug}` has `playoff_next` (the quarterfinal, its bowl, the
   two candidates and the deciding first-round game) and its team page shows the playoff
   card. CFBD lists the quarterfinals only once their teams are known (#227).

If it is missed, the page keeps TSI's projected field until the postseason starts (2026:
Dec 14), when its odds stop. Entering it later works from the next run.

**How it was done in 2026 (#220; entered two days late, on Dec 8):**
- The field is newer than Claude's training data: search the web, and accept the seeds only
  when two major outlets agree on the seeds, the first round and the quarterfinal bowls
  (2026: NBC Sports' and Yahoo Sports' bracket pages). Ignore older pieces that show a
  committee ranking's projected bracket. The owner asked Claude to pull the field and push it.
- Slugs: check all 12 against `teams` on the local copy (`select slug from teams where slug
  = any(:s)`). Grepping the code isn't enough: `wake-forest` appears nowhere in it.
- Production's first-round pairs, without a database read: `GET /cfb/weeks/{season}/1/games
  ?season_type=postseason&division=all` on the live API (~100 KB; notes "College Football
  Playoff First Round Game"; fields `kickoff`, `notes`, `home.slug`, `away.slug`). Each
  pair must be seeds 5/12, 6/11, 7/10 or 8/9 of the entered field, or the run rejects it.
- Local check before pushing: `project_season(session, now, load_artifact(), sims=2000)`
  (`tsi.services.season_sim`; engine from `make_engine(get_settings())`) gives
  `cfp_official = True`, the 12 teams with `playoff.make` 1 at their seeds, no other FBS
  team above 0. `tsi run --no-ingest --dry-run` doesn't print the playoff path.
- **Live the same day:** the owner may ask for the site now rather than at 11:00 UTC. Then
  `gh workflow run daily-refresh.yml` (a manual run skips the gate; ~4–7 min, ~3 MB of
  Neon, ~4 CFBD calls; the day's 14:23 backup then skips). Wait with a bounded
  `gh run watch` in the background, then check `/cfb/playoff?division=fbs` (`official:
  true`, `as_of` = the manual run) and the live `/cfb/playoffs` page ("Bracket"). A
  bracket-only push doesn't need Render: the run checks out `main` itself.

### Bowl games (each December)

Nothing to enter: the games loader brings regular-season and postseason games in the
nightly ingest, so bowls appear once CFBD lists them (2026: by Dec 8 production held all 36
announced bowls, the Celebration Bowl and the CFP first round, 41 games). To check, compare
`/cfb/weeks/{season}/1/games?season_type=postseason&division=all` with a published list of
pairings (kickoffs are UTC, so night games show the next day). The CFP quarterfinals and
later rounds appear only once CFBD knows their teams. The FCS quarterfinals and later rounds
are filed as **regular season**, week 15 (`/cfb/weeks/{season}/15/games?division=fcs`, notes
"FCS Championship - Quarterfinals"), never on the Bowl Season page; check that they follow
the bracket's pairings and that `/cfb/playoff?division=fcs` has exactly the eight teams with
`quarterfinal_prob` 1.

## 4. Deploys and rollbacks

How a change ships:

1. Push to `main` (the normal workflow; CLAUDE.md "How we work").
2. CI runs (`gh run list --workflow ci.yml --limit 1`): backend tests and the site's checks,
   no site build (#191). Vercel builds the site at the same time, from `web/`; that is the
   only build, so a failed Vercel deployment is how a broken site build shows up.
3. If the push touched `backend/` and CI passed, Render deploys the API
   (`autoDeployTrigger: checksPass`). Changes outside `backend/` (including `render.yaml`)
   don't deploy the API: after editing `render.yaml`, the owner clicks **Manual Sync** on
   the Blueprint, then **Manual Deploy** on `tsi-api`.

Verify after a deploy: `curl -s https://tsi-api-44wx.onrender.com/health` (200) and the
pages you changed. For the web, an audit at phone width catches layout breaks that only
real data shows (a long team name caused a live-only overflow once).

**Rollback**, preferred first:

- `git revert <sha>` and push: the history stays honest and both hosts redeploy.
- Site, immediately: Vercel → project → **Deployments** → the last good one → **Instant Rollback**.
- API, immediately: Render → `tsi-api` → **Events** → the last good deploy → **Rollback**.

A dashboard rollback is temporary: the next push deploys `main` again, so follow it with
a revert.

## 5. Neon branches and migrations

Which branch a connection reaches (no secrets printed):

```bash
cd backend && uv run python -c "import tsi; from sqlalchemy import text; from tsi.config import get_settings; from tsi.db.engine import make_engine; c = make_engine(get_settings()).connect(); print(c.execute(text(\"select current_setting('neon.branch_id', true)\")).scalar())"
```

`br-long-dust-…` = `dev` (expected locally); `br-purple-frog-…` = `production` (wrong for
local work: fix `backend/.env`).

**Transfer limit (#140):** every read from any branch counts toward the project's 5 GB a month. Run backtests and experiments on a local copy, not `dev`.

**Refresh `dev` from production:** Neon console → Branches → `dev` → ⋯ → **Reset from
parent**. The endpoint and connection string stay the same. Restart a running local API
afterwards.

**Migrations:** apply and test on `dev` first (`uv run alembic upgrade head`, then
`uv run pytest`, `tsi backtest run --no-save`). For production, with the owner's OK:

1. Deploy order (doc 10 §8): a migration that drops or renames a column goes to
   production **before** the code that depends on it is pushed; additive migrations can
   follow the code.
2. The owner opens a fresh PowerShell in `backend/`, sets the production **direct**
   (non-pooled) string for that session only, applies, and closes the window:

   ```powershell
   $env:DATABASE_URL_DIRECT = Read-Host "production direct URL"
   $env:DATABASE_URL = $env:DATABASE_URL_DIRECT
   uv run alembic upgrade head
   exit
   ```

   Environment variables win over `backend/.env`, so nothing local changes.

   Usually simpler, and the connection string never leaves GitHub: the **Migrate production** workflow (`gh workflow run migrate.yml`). It checks out a ref, so to migrate before the code reaches `main`, push a temporary branch from `origin/main` with only the migration file, run `gh workflow run migrate.yml --ref <branch>`, check the log for `Running upgrade …`, delete the branch, then push `main` (#145).
3. Check the live API afterwards (`/cfb/meta/current`, `/cfb/rankings`; college football's API is under `/cfb`, #183).

## 6. Rotating secrets

Generate tokens with the system's secure generator (PowerShell):

```powershell
$b = New-Object byte[] 32; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b); ($b | % { $_.ToString('x2') }) -join ''
```

| Secret | Lives in | To rotate |
|---|---|---|
| `REVALIDATE_TOKEN` | Vercel env; GitHub secret | new token → Vercel → Settings → Environment Variables → edit → **redeploy** (env changes apply to new deployments only); GitHub secret → update. Until both match, the nightly refresh step fails with 401 |
| `DATABASE_URL` (production) | Render env; GitHub secret | Neon → Roles → reset `neondb_owner` password (this changes **every** branch's string, `dev` too) → copy new pooled strings → Render (Save, rebuild, and deploy), GitHub secret, and the owner's `backend/.env` for `dev` |
| `CFBD_API_KEY` | GitHub secret; `backend/.env` | new key at collegefootballdata.com → update both |
| `OWNER_API_KEY` | Render env; the owner's `backend/.env` on **each** PC (one key, the same value everywhere) | new key (≥ 32 random characters, e.g. the generator above) → Render → Environment → edit → Save, rebuild, and deploy → `backend/.env`. Until both match, `/book/*` and `/model/report` answer 404 and the weekly review skips the Book |

After any rotation, run the daily check (section 1) after the next nightly run, or re-run
it with the owner's OK.

## 7. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| API returns 500, Render log shows `relation "…" does not exist` | `DATABASE_URL` points at an empty branch | Render env must be the `production` branch's pooled string (host `ep-soft-firefly-…-pooler`) |
| Site shows yesterday's "Model updated" time, API is newer | refresh step failed or was skipped | check the run log for the refresh step; 401 = token mismatch between Vercel and GitHub (rotate both); skipped = `SITE_URL` / `TSI_API_URL` repo variables missing (`gh variable list`); then refresh only the site (section 2) |
| Nightly job fails at 11:00 UTC with `CFBD /stats/game/advanced … ReadTimeout` or `HTTP 429`, the 14:23 backup succeeds | CFBD slow at the top of the hour | fixed in #144 (60 s timeout, 429 retried with `Retry-After`, one request per endpoint at a time); if it returns, move the cron-job.org start off the hour (e.g. 11:17 UTC) |
| Neon transfer climbing faster than ~15–20 MB a day with no pushes | something re-reading the API (a cache setting, a new reader) | measure with `scripts/transfer_meter/` on a local copy (README there has the baseline per run and endpoint); the `tsi` cache profile in `web/next.config.ts` must stay daily (#145) |
| Nightly job: `run the live pipeline` failed | ingest failed (CFBD down, quota) or DB unreachable | the rest of `tsi run` still runs on stored data and exits 1; read the log; CFBD outages resolve themselves; check the call budget below |
| First page load or API call takes ~60 s | Render free tier woke from sleep | normal; the nightly refresh step wakes it before refreshing the site |
| Vercel build fails at "Generating static pages" | API down or too slow during prerendering | check `/health`; the build allows 180 s per page (`staticPageGenerationTimeout`); redeploy once the API is up |
| Render build fails immediately ("Exited with status 1") | Dockerfile path or a dependency problem | paths in `render.yaml` are relative to `rootDir` (`backend/`); read the build log's last lines |
| CI fails on `npm run check` with type errors after an API change | generated types out of date | `uv run tsi openapi`, then `npm run api:types` in `web/`, commit both (doc 10 §8 "API changes") |
| API 500s under load (`QueuePool limit … reached`) | many cold-cache requests at once | in-process caches must be single-flight (doc 10 §4); one loader behind a lock |
| Neon email "used N% of its 5 GB monthly public network transfer", or API 500s with "exceeded the data transfer quota" | reads out of Neon (any branch) near or over the free allowance (#140) | stop all heavy reads (backtests, experiments, backtest/migrate workflows, backfills); keep the nightly job; check the daily growth on the project's **Overview** page in the Neon console (the Billing page shows network transfer only after an overage); per branch: `data_transfer_bytes` from the branch details API (Free plan included, needs a Neon API key). Over the limit, the compute stays suspended until the next period or an upgrade |
| **Neon suspended** (seen 2026-11-09): connections fail with `ERROR: Your account or project has exceeded the quota`; the API's `/health` answers 200 but every data endpoint 500; the site still loads (cached pages) | over the monthly transfer quota (#140) | the site keeps serving its cached pages **until something expires them**: pause the nightly job (`gh workflow disable daily-refresh.yml`) or its refresh step (runs even when `tsi run` fails) expires every page and they rebuild against a failing API. While suspended: CI's web job fails (it builds against the live API), so Render deploys nothing; a web push starts a Vercel build that fails and keeps the old site (harmless). Work on a local copy. Reset day: roadmap "Now" |
| Rankings arrows missing | no run from the previous week's Sunday yet (the season's first week) | expected: arrows compare with the Sunday before the latest one, all week (#156) |
| A pushed change doesn't show on the site | it changes **stored** results (sim, games of the week, forecasts) | those appear only after the next nightly run writes them; a rebuild alone can't show them. Wait for 11:00 UTC, or run the job by hand with the owner's OK (doc 10 §5) |
| `/cfb/playoffs/fcs` empty or not the real bracket in late November | the field was announced but this season's bracket isn't entered, or it doesn't match CFBD's first round | enter it (§3 "Selection Sunday (each November)"); the run's log names a mismatch |
| `/cfb/playoffs` still shows a projected field after the CFP selection show (or no odds in bowl season) | this season's field isn't entered, was pushed after the run, has a wrong announcement time, or was rejected | enter or fix it (§3 "Selection Sunday (each December)"); the run's log names the reason if it was rejected |

**CFBD call budget:** the free tier is ~1,000 calls a month; the client refuses past 980
(`CFBD_MONTHLY_CALL_BUDGET`). The nightly job uses ~4 a day. Calls are logged in the
`ingest_log` table of whichever branch made them, and CFBD reports what's left in each
response (`calls remaining` in the ingest log lines). Backfills (`tsi ingest season`)
cost ~9 calls per uncached season: avoid them near the end of a month.
