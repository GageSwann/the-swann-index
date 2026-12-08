"""A team's conference standings, for its team page (#221).

Ordered by conference record with the conference's tiebreakers (`tsi/standings/`): the
conference games played so far (title games excluded), TSI's ratings standing in for the
outside rankings some steps use. Once the title game is on the schedule, its two teams are
placed first (each first in its division when the conference plays in divisions): the
conference has then decided the order at the top, outside data included.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from tsi.db.queries.conference import ConferenceGameRow, conference_games, conference_members
from tsi.db.queries.team_info import Record, TeamRef, records, stored_ratings, team_refs
from tsi.divisions import FCS, RATED_DIVISION
from tsi.services.read.game_card import team_records
from tsi.standings.ladder import Result, Season, Step, order
from tsi.standings.rules import ladder_for

NO_STANDINGS = frozenset({"FBS Independents", "FCS Independents"})


@dataclass(frozen=True)
class StandingsRow:
    place: int  # 1 = first in its group
    team: TeamRef
    wins: int  # overall
    losses: int
    ties: int
    conf_wins: int  # conference games, title games excluded
    conf_losses: int
    conf_ties: int


@dataclass(frozen=True)
class StandingsGroup:
    name: str | None  # the division ("East"); None in a conference without divisions
    rows: list[StandingsRow]


@dataclass(frozen=True)
class ConferenceStandings:
    conference: str
    groups: list[StandingsGroup]


def conference_standings(
    session: Session, season: int, team: TeamRef, now: datetime, run_id: int | None
) -> ConferenceStandings | None:
    """`team`'s conference, best first; None for independents."""
    conf = team.conference
    if not conf or conf in NO_STANDINGS:
        return None
    members = conference_members(session, season, (RATED_DIVISION, FCS), conference=conf)
    ids = sorted(m.team_id for m in members)
    if team.id not in ids:
        return None
    games = conference_games(session, season, ids)
    ladder = ladder_for(conf)
    steps = set(ladder.two) | set(ladder.many)
    ratings = (
        stored_ratings(session, [run_id], basis="season", team_ids=ids).get(run_id, [])
        if run_id is not None
        else []
    )
    total = (
        records(session, season, now, ids, regular_only=True) if Step.TOTAL_WINS in steps else {}
    )
    season_data = Season(
        teams=ids,
        results=_results(games, now),
        rating={r.team_id: r.rating for r in ratings},
        resume={r.team_id: r.sor for r in ratings if r.sor is not None},
        total_wins={t: r.wins for t, r in total.items()},
        composite={
            r.team_id: ((r.rank_power or 999) + (r.rank_resume or 999)) / 2 for r in ratings
        },
    )
    divisions: dict[str | None, list[int]] = defaultdict(list)
    for m in sorted(members, key=lambda m: m.team_id):
        divisions[m.conference_division].append(m.team_id)
    if len(divisions) < 2 or None in divisions:
        divisions = {None: ids}  # no divisions (or incomplete data): one table
    title = _title_teams(games)
    refs = team_refs(session, season, ids)
    recs = team_records(session, season, now, ids)
    groups = []
    for name in sorted(divisions, key=lambda d: d or ""):
        ordered = _title_first(order(season_data, ladder, divisions[name]), title)
        groups.append(
            StandingsGroup(
                name,
                [
                    _row(i + 1, refs[t], recs.overall, recs.conference)
                    for i, t in enumerate(ordered)
                ],
            )
        )
    return ConferenceStandings(conf, groups)


def _results(games: list[ConferenceGameRow], now: datetime) -> list[Result]:
    """Finished conference games that count (title games and ties don't, like the sim's)."""
    out = []
    for g in games:
        if g.title_game or not g.conference_game or not g.completed:
            continue
        if g.home_points is None or g.away_points is None or g.home_points == g.away_points:
            continue
        if g.start_time is None or g.start_time >= now:
            continue
        home_won = g.home_points > g.away_points
        out.append(Result(*((g.home_id, g.away_id) if home_won else (g.away_id, g.home_id))))
    return out


def _title_teams(games: list[ConferenceGameRow]) -> set[int]:
    for g in games:
        if g.title_game:
            return {g.home_id, g.away_id}
    return set()


def _title_first(ordered: list[int], title: set[int]) -> list[int]:
    """The title game's teams first (in the ladder's order), then everyone else."""
    return [t for t in ordered if t in title] + [t for t in ordered if t not in title]


def _row(
    place: int, team: TeamRef, overall: dict[int, Record], conference: dict[int, Record]
) -> StandingsRow:
    o, c = overall.get(team.id, Record()), conference.get(team.id, Record())
    return StandingsRow(place, team, o.wins, o.losses, o.ties, c.wins, c.losses, c.ties)
