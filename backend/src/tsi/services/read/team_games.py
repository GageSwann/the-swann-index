"""`/teams/{slug}/games`: a team's season as the CFB schedule's cards show it (#217).

Every game on the team's schedule in the week board's shape (`GameSummary`: TSI's shown
snapshot, the market, the result), plus the game's name (#211) and, for an unplayed game
TSI hasn't published yet (added since the last run; until #226, beyond the 8-day window),
last night's season-sim forecast (#144), so the whole season reads at a glance. The
header's record and conference record come with it. Reads only what the page shows: the
team's games, their current snapshots, markets and the sim forecasts of its unplayed games.
"""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from tsi.db.queries.games import team_games
from tsi.db.queries.runs import latest_rating_run
from tsi.db.queries.sim import StoredOutlook, stored_outlooks
from tsi.db.queries.snapshots import current_snapshots
from tsi.db.queries.team_info import Record, TeamRef, team_id_by_slug, team_refs
from tsi.services.read.game_card import game_title, team_records
from tsi.services.read.games import GameSummary, game_summaries


@dataclass(frozen=True)
class GameForecast:
    """The season sim's forecast for a game TSI hasn't published yet, home view (#144)."""

    proj_home: float
    proj_away: float
    home_win_prob: float
    adjusted: bool  # includes manual adjustments (decision #104)


@dataclass(frozen=True)
class TeamGame:
    game: GameSummary
    title: str | None  # the game's name: bowl, playoff round, title game, rivalry (#211)
    forecast: GameForecast | None  # unplayed, unpublished games only


@dataclass(frozen=True)
class TeamSeasonGames:
    team: TeamRef
    season: int
    wins: int
    losses: int
    ties: int
    conf_record: Record | None  # None for independents (#190)
    games: list[TeamGame]  # by kickoff


def team_season_games(
    session: Session, slug: str, season: int, now: datetime
) -> TeamSeasonGames | None:
    team_id = team_id_by_slug(session, slug)
    if team_id is None:
        return None
    games = team_games(session, season, team_id)
    ids = {team_id} | {g.home_id for g in games} | {g.away_id for g in games}
    refs = team_refs(session, season, ids)
    snaps = current_snapshots(session, [g.id for g in games], now)
    summaries = game_summaries(session, games, now, snaps, refs)
    unpublished = [s.id for s in summaries if s.prediction is None and s.result is None]
    latest = latest_rating_run(session, season) if unpublished else None
    outlooks = stored_outlooks(session, latest.id, unpublished) if latest else {}
    recs = team_records(session, season, now, {team_id})
    team = refs[team_id]
    overall = recs.overall_of(team)
    return TeamSeasonGames(
        team=team,
        season=season,
        wins=overall.wins,
        losses=overall.losses,
        ties=overall.ties,
        conf_record=recs.conference_of(team),
        games=[
            TeamGame(
                game=s,
                title=game_title(g.notes, s.home.slug, s.away.slug),
                forecast=_forecast(outlooks.get(s.id)),
            )
            for g, s in zip(games, summaries, strict=True)
        ],
    )


def _forecast(o: StoredOutlook | None) -> GameForecast | None:
    if o is None:
        return None
    return GameForecast(o.proj_home, o.proj_away, o.home_win_prob, o.adjusted)
