# 02 – Architecture

## System overview

```
CollegeFootballData API ──► Ingest (Python) ──► PostgreSQL (Neon)
                                                   │
                     Model run (Python): ratings ──┤
                     Prediction engine / book ─────┤
                     Backtests ────────────────────┘
                                                   │
                                              FastAPI (read-only JSON)
                                                   │
                                     Next.js (Vercel, ISR-cached pages)
                                                   │
                                               Public viewers

GitHub Actions (11:00 UTC, started by cron-job.org) ── `tsi run`: ingest → rate → grade → publish ── then POST /api/revalidate (bearer token) refreshes the site's cached pages
```

The Python side owns **all** data and math. The frontend never calculates odds or ratings; it only renders what the API returns.

## Repo layout (monorepo)

```
the-swann-index/
├── backend/
│   ├── pyproject.toml          # uv-managed
│   ├── alembic/                # DB migrations
│   ├── .env.example            # variable names only (real .env is gitignored)
│   ├── src/tsi/
│   │   ├── config.py           # pydantic-settings; the ONLY place env is read
│   │   ├── db/                 # SQLAlchemy models, session, repositories
│   │   ├── ingest/             # CFBD client wrappers, loaders, cache
│   │   ├── model/              # ratings components, prior, Elo, margin/totals stacks, score distribution, artifact
│   │   ├── book/               # odds, pricing, consensus, shrunk edges, picks, grading (pure)
│   │   ├── sim/                # season / playoff Monte Carlo (rating uncertainty, game sims)
│   │   ├── backtest/           # walk-forward picks, stacking, splits, calibration, Book simulation
│   │   ├── api/                # FastAPI app + routers + schemas
│   │   ├── services/           # orchestration: live inputs, board, publish, grade, `tsi run`, backtests, reports
│   │   └── cli/                # `tsi ingest`, `tsi run`, `tsi backtest`... (one file per command group)
│   └── tests/                  # mirrors src/tsi; fixtures/ holds saved CFBD JSON
├── web/
│   ├── .env.example
│   ├── app/                    # Next.js App Router routes (thin)
│   ├── components/<area>/      # one component per file
│   ├── lib/api/                # typed API client + generated types
│   └── ...
├── docs/
├── .github/workflows/
├── CLAUDE.md
└── README.md
```

Module size and layering rules are in [09-conventions.md](09-conventions.md) §2.

## Tech choices

| Concern | Choice | Notes |
|---|---|---|
| Python env | `uv` | Fast installs, lockfile |
| Data | pandas + NumPy + SciPy + scikit-learn | Ridge regression, distributions |
| DB access | SQLAlchemy 2.x + Alembic + psycopg | Migrations from day one |
| API | FastAPI + Pydantic | OpenAPI schema → generate TS types |
| Lint/test (py) | ruff, pytest | |
| Frontend | Next.js 16.4 (App Router, Turbopack, Cache Components on by default), TypeScript strict, npm | Server Components fetch API; version-matched docs in `web/node_modules/next/dist/docs/` |
| Styling | Tailwind CSS 4, lucide icons, `cn` helper; small own components (`components/ui/`); shadcn/ui scaffolding removed as unused (#77) | |
| Charts | Recharts | visx if something needs more control |
| Tables | TanStack Table | Sortable/filterable rankings |
| Lint (web) | ESLint + Prettier | |
| DB host | Neon Postgres (free tier) | `production` (Neon's default) and `dev` branches, no local Docker needed |
| Web host | Vercel (Hobby), project `the-swann-index`, root directory `web`, auto-deploys every push to `main` | https://the-swann-index.vercel.app (#83) |
| API host | Render, free web service, Ohio (= Neon's AWS us-east-2), Docker image from `backend/Dockerfile`, Blueprint `render.yaml` (#78) | Sleeps after ~15 idle min; cold starts are hidden by the site's cached pages. Health check `/health` (no DB). Needs only `DATABASE_URL` + `TSI_CORS_ORIGINS` |
| Scheduling | GitHub Actions cron | |

## Database schema (initial)

All tables include `created_at`. Seasons/weeks follow CFBD conventions (`season_type`: regular/postseason).

| Table | Key columns |
|---|---|
| `teams` | id (CFBD id), school, slug, mascot, abbreviation, color, alt_color, logo_url, venue_id (stable identity only) |
| `team_seasons` | team_id, season, conference, **division** (fbs/fcs/…), conference_division (e.g. Sun Belt East/West; #96). Membership changes by year (realignment, FCS→FBS moves), so it never lives on `teams` |
| `venues` | id, name, city, state, latitude, longitude, elevation_m, dome |
| `games` | id, season, week, season_type, start_time (UTC), home_id, away_id, venue_id, neutral_site, conference_game, home_points, away_points, completed |
| `team_game_stats` | game_id, team_id, points, plays, drives (full game), epa_per_play, rush/pass epa_per_play, success_rate, explosiveness (garbage time excluded), garbage_time_filtered. **Offense only:** a team's defense for a game is its opponent's row |
| `market_lines` | game_id, provider, spread, spread_open, total, total_open, home_ml, away_ml, fetched_at, is_closing |
| `ingest_log` | endpoint, params (jsonb), season, week, fetched_at, row_count, status. One row per **real** CFBD request (cache hits aren't logged); powers the monthly call budget |
| `priors` | season, team_id, returning_ppa (CFBD `percentPPA`: share 0–1 of last season's PPA returning), returning_passing_ppa, talent (247 composite), recruiting_points, portal_net, new_head_coach. Preseason *inputs* only: the prior rating itself is computed on the fly from these and last season's ratings. Inputs are loaded independently; each fills only its own column |
| `model_runs` | id, **kind** (`live`/`backtest`), season, week, season_type, run_at, model_version, params (jsonb), git_sha |
| `team_ratings` | run_id, team_id, **variant** (`raw`/`adjusted`), rating, off_rating, def_rating, pace, rank_power, sor, rank_resume. **Phase 2 adds `basis`** (`season`/`predictive`, decision #23) to the key, plus `games_played` / `provisional` |
| `predictions` | id, run_id, game_id, **variant** (`raw`/`adjusted`), published_at, proj_home, proj_away, spread, total, home_win_prob, sigma_margin, sigma_total, rho, fair/book ML, book spread/total odds. **Insert-only, enforced by a DB trigger** (no UPDATE; DELETE only for backtest runs). The "locked" snapshot is derived (latest `published_at` < `start_time`) |
| `picks` | prediction_id, market (spread/total/ml), side, line_taken, odds_taken, edge, tier (1–3), stake_units, kelly_units, closing_line, closing_odds, result, units_won, graded_at |
| `adjustments` | id, season, team_id, off_points, def_points, reason, starts_at, ends_at (null = rest of season), expired_at, created_at. Covers the team's games kicking off in [starts_at, ends_at); never deleted (decision #103) |
| `sim_results` | run_id (the nightly rating run whose inputs it used), team_id, expected_wins, win_dist (double[]), win_out_prob, title_game_prob, conference_title_prob (null for independents), playoff_prob, bye_prob, seed_dist (double[12]), quarterfinal/semifinal/final/champion_prob (null outside the regular season, #101). Settings in that run's `params.sim` (#98) |
| `games_of_week` | poll_date (the poll week's Sunday, Eastern), division, ranking_type (unique together), season, game_id, picked_at, score with its parts (quality, closeness, stakes), both teams' ranks and playoff/title swings; written once per poll week by the nightly run, never updated (#141) |
| `rebuilt_forecasts` | game_id + variant (PK), run_id (the rebuilt day's rating run, nullable), as_of (the replayed 11:00 UTC cutoff), the same forecast and price columns as `predictions`, adjustment_ids. What TSI would have said before a game it never published (13.8, #152): never a published snapshot, never picks; the API shows it, marked `rebuilt`, only for games with no published snapshot |

## API (read-only, v1)

**Sport prefix (#183):** college football's endpoints are served under `/cfb` (`/cfb/rankings`, `/cfb/teams/{slug}`, `/cfb/book/ledger`, ...); another sport gets its own prefix. `/health` stays at the root. The old unprefixed paths were dropped once the site had switched (#185); the table lists the paths without the prefix.

| Method | Path | Returns |
|---|---|---|
| GET | `/meta/current` | current season, week (`season_type`, #212), the season's `last_regular_week`, last model run time |
| GET | `/rankings?season&week&type=power\|resume&division=fbs\|fcs\|all` | ranked team list (ranks within a division; `all` = Power on one scale, #113) |
| GET | `/rankings/top?division=fbs\|fcs&n=25` | a division's Power and Résumé top `n` with movement and records, from the latest run: the home page's rails at ~11 KB of reads instead of two full rankings (#155) |
| GET | `/teams?division=fbs\|fcs\|all` | teams of a division (slug, name, colors, logo) |
| GET | `/teams/{slug}?season` | team profile: ratings, rating history (the game center's chart) (no Résumé breakdown or projection since #218; no schedule since #224: the team page reads `/teams/{slug}/games`); `conf_record` and `next_game` (the next game not yet final, else the last one played, as a Game of the Week card: the game, both teams' records and conference records, TSI's lines with fair odds, the `venue` (name, city, state, #209) and the game's `title` (CFBD's note, else our rivalry list, #211); `services/read/game_card.py`, shared with `/games-of-week`, #199); `standings` (#221): the team's conference as groups (one, or one per division) of rows with the place, the team, overall and conference records (title games excluded), ordered by conference record with the conference's tiebreakers (`tsi/standings/`: the Big Ten, SEC, Big 12, ACC, Pac-12 and Mountain West from their 2026 policies, a shared ladder for the rest; TSI's ratings stand in for outside rankings; once the title game is scheduled its teams come first); null for independents (`services/read/standings.py`); `playoff_next` (#227): for a team still alive in the season's official CFP or FCS bracket whose games are all final (a bye, or a winner waiting on another game; CFBD lists a playoff game only once both teams are known), the next round's title (and a CFP quarterfinal's bowl), the team's seed, the opponent once decided or the candidates whose game decides it, and that game (`services/read/playoff_next.py`, `sim/playoff_path.py`); null otherwise |
| GET | `/teams/{slug}/games?season` | the team page's full schedule (#223; was its own page, #217): every game as a week-board `GameSummary` (TSI's prediction, the market, the result) with the game's `title` and, for unplayed games TSI hasn't published, the season sim's `forecast` (#144); the record and conference record (`services/read/team_games.py`) |
| GET | `/weeks/{season}/{week}/games?division=fbs\|fcs\|all` | matchup board with TSI vs. market (games with a team of that division) |
| GET | `/games/{id}` | full game center payload (TSI's chances and fair prices, distribution, comparison, result) |
| GET | `/book/ledger?season` | picks + running record, ROI, CLV; **owner-only** (#139): answers only `Authorization: Bearer <OWNER_API_KEY>`, else the same 404 as an unknown path; left out of the public spec; `Cache-Control: no-store` |
| GET | `/model/report?season` | latest saved backtest (headline metrics + report tables: accuracy by season/period, calibration, ATS, totals, Book record/calibration/units), model version history, live accuracy (#76); owner-only like the ledger |
| GET | `/games-of-week` | this poll week's FBS and FCS games of the week for Power and Résumé, each with the week board's game entry, the score's parts, both teams' swings, `lines` (TSI's spread and total as shown, with TSI's fair odds for both sides at that line, priced like the game center, #188) and `home_conf_record` / `away_conf_record` (conference games, title games excluded; null for independents, #190); empty before the first pick (#141) |
| GET | `/playoff?season&division` | playoff odds per team (field, bye, rounds, title, fair odds), projected bracket, the format's pairings (#101; 404 when the run has no odds). A division once its field is set (FCS #157, CFP #213): `official: true`, the real field in `projected`, the real games in `games` (score, TSI's shown win chance) (#157) |

Responses are Pydantic-validated **frozen dataclasses** defined once in `services/read/` (one module per resource); FastAPI builds the OpenAPI schema from them, and the spec generates TypeScript types for the site's API client (`web/lib/api/`: `schema.d.ts` generated by `npm run api:types`, re-exported by name in `types.ts`). Routers (`api/routers/`) are thin. Run locally with `tsi serve` (docs at `/docs`). The spec is committed at `docs/api/openapi.json` (`tsi openapi`; a test fails if it's stale); operation ids are the router function names (`get_rankings`, `get_week_games`, ...; the same ids under `/cfb`, #183).

Behavior (decision #60):
- **Snapshot shown:** the latest one before kickoff; once a game has kicked off, the **locked** one (latest `published_at` < kickoff), flagged `locked: true`.
- **Market shown:** books' consensus as of now; once kicked off, the closing consensus (falls back to the last pre-kickoff lines until closing lines are ingested the next morning).
- **Game center** re-prices team totals and alt ladders from the snapshot's stored distribution (`book/pricing.py`), so they always match it.
- **Week board** lists games with at least one FBS team. **Rankings** read the latest live rating run (optionally within a week); records come from completed games before that run.
- **No Book data in public responses (#139):** snapshots carry no TSI Book prices or picks, and the game center's markets are `FairMarkets` (TSI's probability + no-vig odds per line; `services/read/fair_markets.py`). Picks are still published and graded nightly; the owner reads them through `/book/ledger` (with the key), the CLI and the weekly review.
- **Ledger** = picks on locked snapshots (`pending`/`graded`) plus `open` picks on not-yet-started games (may still change).
- **Team schedules** show the published snapshot when there is one, else a rebuilt forecast for games TSI never published (`rebuilt_forecasts`, #152), else the nightly season sim's stored forecast (`sim_game_forecasts`, #145). The matchup tool (`/matchup`) was removed in #145.
- `season` defaults to the current season everywhere; unknown team/game → 404.

## Data flow per week (in season)

**Daily, 11:00 UTC** (`.github/workflows/daily-refresh.yml`, started by cron-job.org through the `workflow_dispatch` API; GitHub's own schedule at 14:23 UTC is a backup that skips itself when a run refreshed in the last 20 hours, #126, #191), one job:
1. Ingest current-season games, advanced stats, lines (built: Phase 1)
2. `tsi rate`: refit `season` + `predictive` ratings from the committed artifact → new `live` `model_run` + `team_ratings` rows (Power, Résumé, predictive) (built: Phase 2)
3. Generate and publish prediction snapshots for upcoming games; grade finished picks (Phase 3)
4. Revalidate the site (Phase 6)

Rankings therefore move the morning after any game, including midweek games.
**Lock:** the locked prediction is the latest snapshot published before kickoff (a query, not a scheduled job); picks are graded against it and the closing line.

## Caching & revalidation
- **API** (`api/caching.py`, decision #61): successful GETs send `Cache-Control: public, max-age=300, stale-while-revalidate=86400`; errors are `no-store`. Every JSON body carries a strong `ETag`; `If-None-Match` → empty 304. Responses over 1 KB are gzipped (rankings 74 KB → 16 KB). CORS allows only `TSI_CORS_ORIGINS`, GET only, no credentials, `ETag` exposed.
- **Web** (Cache Components, decision #68): every API read in `web/lib/api/queries.ts` is a `"use cache"` function with the custom `tsi` profile (stale 5 min, revalidate daily (hourly before #145), expire 2 days; `next.config.ts`) and tags `tsi` + one of `meta`, `rankings`, `teams`, `ledger`, `report`, `week-{season}-{n}`, `team-{slug}`, `game-{id}` (`lib/api/tags.ts`). Phase 6 calls `revalidateTag` from `/api/revalidate` after each nightly run.
- After each nightly run, the workflow wakes the API (`/health`), calls `POST /api/revalidate` with `Authorization: Bearer $REVALIDATE_TOKEN` (constant-time check; 401 wrong token, 503 unset), which runs `revalidateTag("tsi", { expire: 0 })`, then visits the main pages so the first reader gets fresh ones (#80). `expire: 0` (Phase 12.2) means the next visit to *any* page waits for fresh data (a team page builds in ~0.8–1.4 s, measured 2026-11-05) instead of being served the previous day's page while the new one builds, as `"max"` did: that left team pages nobody pre-visited showing old schedules.
- Result: nearly every page view is served from Vercel's cache, and the API is only hit after the nightly revalidation (and the daily safety-net re-check).

## Environments & secrets
All secrets come from environment variables; none are in code. See [09-conventions.md](09-conventions.md) §3.

| Var | Secret? | Where |
|---|---|---|
| `CFBD_API_KEY` | yes | `backend/.env`, GitHub Actions secret (ingest only; not on the API host) |
| `DATABASE_URL` | yes | `backend/.env`: Neon `dev` branch (copy of production, #82); GH secret + Render: Neon `production` branch |
| `CFBD_MONTHLY_CALL_BUDGET` | no | `backend/.env` (default 980: ~1,000 free tier minus a margin); ingest refuses to exceed it |
| `TSI_CORS_ORIGINS` | no | API host (the Vercel URL); `http://localhost:3000` locally |
| `TSI_API_URL` | no | `web/.env.local`, Vercel env, GH Actions **variable** (nightly wake-up; CI no longer builds the site, #191) |
| `SITE_URL` | no | GH Actions variable: the Vercel URL the nightly job refreshes |
| `REVALIDATE_TOKEN` | yes | `web/.env.local`, Vercel env + GH secret (server-only; never `NEXT_PUBLIC_`) |
| `NEON_API_KEY` | yes | GH secret (the nightly transfer check, #179); optional in `backend/.env`. A Neon personal API key, read here only for one GET of the project |
| `NEON_PROJECT_ID` | no | GH Actions **variable** (and optional `backend/.env`) |
