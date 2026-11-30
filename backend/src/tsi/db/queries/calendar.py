"""The calendar week in play, and the site's freshness facts in a single round trip.

CFBD ends the last regular week on Saturday morning, hours before Army-Navy kicks off. Here
that week runs through its weekend like every other: the postseason starts on the Monday
after the last FBS regular-season game, or on CFBD's date when that is later (#212).
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import ColumnElement, Select, case, func, or_, select
from sqlalchemy.orm import Session

from tsi.db.models import CalendarWeek, Game, ModelRun, Prediction, TeamSeason
from tsi.db.queries.runs import newest_first, rating_runs_query
from tsi.divisions import RATED_DIVISION

WEEK_OPENS = timedelta(hours=8)  # CFBD's weeks open on Mondays at 08:00 UTC
# The most the postseason is held back: a bowl misfiled as a regular game can't hold it on.
LONGEST_HOLD = timedelta(days=7)


def _week_start(season: int) -> ColumnElement[datetime]:
    """When a calendar week starts: CFBD's date, but the postseason waits for the Monday
    after the last FBS regular-season game (FCS playoff games are often filed as regular)."""
    # A plain (uncorrelated) list of teams: Postgres hashes it once instead of looking up
    # every game's teams.
    fbs = select(TeamSeason.team_id).where(
        TeamSeason.season == season, TeamSeason.division == RATED_DIVISION
    )
    last_game = (
        select(func.max(Game.start_time))
        .where(
            Game.season == season,
            Game.season_type == "regular",
            func.coalesce(Game.notes, "").not_ilike("FCS Championship%"),
            or_(Game.home_id.in_(fbs), Game.away_id.in_(fbs)),
        )
        .correlate(None)
        .scalar_subquery()
    )
    monday_after = (
        func.date_trunc("week", last_game - WEEK_OPENS, "UTC") + timedelta(days=7) + WEEK_OPENS
    )
    # LEAST and GREATEST skip NULLs, so no games must fall back to CFBD's date explicitly.
    held = func.least(
        func.coalesce(monday_after, CalendarWeek.start_date),
        CalendarWeek.start_date + LONGEST_HOLD,
    )
    return case(
        (CalendarWeek.season_type == "postseason", func.greatest(CalendarWeek.start_date, held)),
        else_=CalendarWeek.start_date,
    )


def _latest_week(season: int, now: datetime, column) -> Select:
    start = _week_start(season)
    return (
        select(column)
        .where(CalendarWeek.season == season, start <= now)
        .order_by(start.desc())
        .limit(1)
    )


def calendar_week(session: Session, season: int, now: datetime) -> tuple[str, int]:
    """(season_type, week) of the latest calendar week that has started; ('regular', 0) before."""
    row = session.execute(
        _latest_week(season, now, CalendarWeek.season_type).add_columns(CalendarWeek.week)
    ).first()
    return (row[0], row[1]) if row else ("regular", 0)


@dataclass(frozen=True)
class Freshness:
    season_type: str
    week: int
    last_regular_week: int | None  # None before the calendar is loaded
    ratings_at: datetime | None  # latest daily rating run
    model_version: str | None  # of that run
    published_at: datetime | None  # latest prediction snapshot


def freshness(session: Session, season: int, now: datetime) -> Freshness:
    """Week in play, latest rating run and latest snapshot: one statement of subqueries."""

    def latest_run(column):
        return newest_first(rating_runs_query(season, column)).limit(1).scalar_subquery()

    row = session.execute(
        select(
            _latest_week(season, now, CalendarWeek.season_type).scalar_subquery(),
            _latest_week(season, now, CalendarWeek.week).scalar_subquery(),
            select(func.max(CalendarWeek.week))
            .where(CalendarWeek.season == season, CalendarWeek.season_type == "regular")
            .scalar_subquery(),
            latest_run(ModelRun.run_at),
            latest_run(ModelRun.model_version),
            select(func.max(Prediction.published_at)).scalar_subquery(),
        )
    ).one()
    season_type, week, last_regular, ratings_at, version, published = row
    return Freshness(
        season_type or "regular", week or 0, last_regular, ratings_at, version, published
    )
