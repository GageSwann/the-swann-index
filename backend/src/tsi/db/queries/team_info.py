"""Team display info, stored ratings, and win-loss records for read pages."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import Row, func, or_, select, union_all
from sqlalchemy.orm import Session

from tsi.db.models import Game, Team, TeamRating, TeamSeason
from tsi.db.queries.filters import one_of
from tsi.team_colors import corrected_colors


@dataclass(frozen=True)
class TeamRef:
    id: int
    slug: str
    school: str
    abbreviation: str | None
    mascot: str | None
    color: str | None
    alt_color: str | None
    logo_url: str | None
    conference: str | None
    division: str | None


@dataclass(frozen=True)
class StoredRating:
    team_id: int
    basis: str  # 'season' | 'predictive'
    rating: float
    off_rating: float
    def_rating: float
    games_played: int
    provisional: bool
    rank_power: int | None
    rank_resume: int | None
    sor: float | None
    sos: float | None


@dataclass(frozen=True)
class Record:
    wins: int = 0
    losses: int = 0
    ties: int = 0


def team_refs(
    session: Session,
    season: int,
    team_ids: Iterable[int] | None = None,
    division: str | None = None,
) -> dict[int, TeamRef]:
    """Teams with their conference/division in `season` (left join: teams without a row too)."""
    query = select(
        Team.id,
        Team.slug,
        Team.school,
        Team.abbreviation,
        Team.mascot,
        Team.color,
        Team.alt_color,
        Team.logo_url,
        TeamSeason.conference,
        TeamSeason.division,
    ).outerjoin(TeamSeason, (TeamSeason.team_id == Team.id) & (TeamSeason.season == season))
    if team_ids is not None:
        query = query.where(one_of(Team.id, team_ids))
    if division is not None:
        query = query.where(TeamSeason.division == division)
    return {row[0]: _team_ref(row) for row in session.execute(query)}


def _team_ref(row: Row[tuple]) -> TeamRef:
    """A TeamRef with CFBD's colors corrected where they are wrong (`tsi.team_colors`)."""
    team_id, slug, school, abbreviation, mascot, color, alt, logo, conference, division = row
    color, alt = corrected_colors(team_id, color, alt)
    return TeamRef(
        team_id, slug, school, abbreviation, mascot, color, alt, logo, conference, division
    )


def team_id_by_slug(session: Session, slug: str) -> int | None:
    return team_ids_by_slug(session, [slug]).get(slug)


def team_ids_by_slug(session: Session, slugs: Iterable[str]) -> dict[str, int]:
    query = select(Team.slug, Team.id).where(one_of(Team.slug, slugs))
    return {slug: tid for slug, tid in session.execute(query)}


def stored_ratings(
    session: Session,
    run_ids: Iterable[int],
    team_id: int | None = None,
    basis: str | None = None,
    team_ids: Iterable[int] | None = None,  # only these teams (the standings, #221)
) -> dict[int, list[StoredRating]]:
    """run id -> its raw ratings (both bases, or only `basis`), optionally for one team."""
    query = select(
        TeamRating.run_id,
        TeamRating.team_id,
        TeamRating.basis,
        TeamRating.rating,
        TeamRating.off_rating,
        TeamRating.def_rating,
        TeamRating.games_played,
        TeamRating.provisional,
        TeamRating.rank_power,
        TeamRating.rank_resume,
        TeamRating.sor,
        TeamRating.sos,
    ).where(one_of(TeamRating.run_id, run_ids), TeamRating.variant == "raw")
    if team_id is not None:
        query = query.where(TeamRating.team_id == team_id)
    if team_ids is not None:
        query = query.where(one_of(TeamRating.team_id, list(team_ids)))
    if basis is not None:  # half the rows when only one rating set is used (#148)
        query = query.where(TeamRating.basis == basis)
    out: dict[int, list[StoredRating]] = defaultdict(list)
    for run_id, *rest in session.execute(query):
        out[run_id].append(StoredRating(*rest))
    return out


def records(
    session: Session,
    season: int,
    before: datetime,
    team_ids: Iterable[int] | None = None,
    conference_only: bool = False,
    regular_only: bool = False,
) -> dict[int, Record]:
    """Win-loss records of every team (or only `team_ids`) from games completed and kicked
    off before `before`. `conference_only`: the conference record, as the standings count it
    (#190): games CFBD flags as conference games, without conference title games (billed
    as a "championship", like the season sim's standings, `db/queries/conference.py`).
    `regular_only`: regular-season games without title games (the Big 12's "total wins in a
    12-game season", #221).

    Tallied in the database (one row per team instead of every game of every division).
    """
    done = [
        Game.season == season,
        Game.completed,
        Game.home_points.is_not(None),
        Game.away_points.is_not(None),
        Game.start_time < before,
    ]
    if regular_only:
        done += [
            Game.season_type == "regular",
            or_(Game.notes.is_(None), ~Game.notes.ilike("%championship%")),
        ]
    if conference_only:
        done += [
            Game.conference_game,
            or_(Game.notes.is_(None), ~Game.notes.ilike("%championship%")),
        ]
    home = select(
        Game.home_id.label("team_id"),
        Game.home_points.label("pf"),
        Game.away_points.label("pa"),
    ).where(*done)
    away = select(Game.away_id, Game.away_points, Game.home_points).where(*done)
    sides = union_all(home, away).subquery()
    query = select(
        sides.c.team_id,
        func.count().filter(sides.c.pf > sides.c.pa),
        func.count().filter(sides.c.pf < sides.c.pa),
        func.count().filter(sides.c.pf == sides.c.pa),
    ).group_by(sides.c.team_id)
    if team_ids is not None:
        query = query.where(one_of(sides.c.team_id, list(team_ids)))
    return {team: Record(w, lo, t) for team, w, lo, t in session.execute(query)}


def tally_records(results: Iterable[tuple[int, int, int, int]]) -> dict[int, Record]:
    """Records from (home_id, away_id, home_points, away_points) of finished games."""
    tally: dict[int, list[int]] = defaultdict(lambda: [0, 0, 0])
    for home, away, hp, ap in results:
        if hp == ap:
            tally[home][2] += 1
            tally[away][2] += 1
        else:
            winner, loser = (home, away) if hp > ap else (away, home)
            tally[winner][0] += 1
            tally[loser][1] += 1
    return {team: Record(*t) for team, t in tally.items()}


@dataclass(frozen=True)
class RankRow:
    """A team's season-set rating and ranks in one run: all a movement baseline needs."""

    team_id: int
    rating: float
    rank_power: int | None
    rank_resume: int | None


RANK_COLUMNS = (
    TeamRating.team_id,
    TeamRating.rating,
    TeamRating.rank_power,
    TeamRating.rank_resume,
)


def season_ranks(
    session: Session, run_id: int, team_ids: Iterable[int] | None = None
) -> list[RankRow]:
    """The season set's rating and ranks of every team (or only `team_ids`) in a run
    (rankings' Sunday baseline: a quarter of the bytes of both sets' full rows, #154)."""
    query = select(*RANK_COLUMNS).where(
        TeamRating.run_id == run_id, TeamRating.variant == "raw", TeamRating.basis == "season"
    )
    if team_ids is not None:
        query = query.where(one_of(TeamRating.team_id, list(team_ids)))
    return [RankRow(*row) for row in session.execute(query)]


def top_ranks(session: Session, run_id: int, season: int, division: str, n: int) -> list[RankRow]:
    """Teams of a division in a run's Power or Résumé top `n` (stored ranks are within the
    division): the home page's rails (#155)."""
    query = (
        select(*RANK_COLUMNS)
        .join(
            TeamSeason,
            (TeamSeason.team_id == TeamRating.team_id) & (TeamSeason.season == season),
        )
        .where(
            TeamRating.run_id == run_id,
            TeamRating.variant == "raw",
            TeamRating.basis == "season",
            TeamSeason.division == division,
            (TeamRating.rank_power <= n) | (TeamRating.rank_resume <= n),
        )
    )
    return [RankRow(*row) for row in session.execute(query)]
