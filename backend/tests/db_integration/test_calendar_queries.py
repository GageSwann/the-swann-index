"""When the week in play changes: Army-Navy's week lasts through its weekend (#212)."""

from datetime import UTC, datetime

import pytest

from tsi.db.models import CalendarWeek, Game, Team, TeamSeason
from tsi.db.queries.calendar import calendar_week, freshness

pytestmark = pytest.mark.db

WEEK_15 = datetime(2026, 12, 7, 8, tzinfo=UTC)
CFBD_POSTSEASON = datetime(2026, 12, 12, 8, tzinfo=UTC)  # Saturday, before Army-Navy
END = datetime(2027, 1, 28, 7, 59, tzinfo=UTC)
ARMY_NAVY = datetime(2026, 12, 12, 20, tzinfo=UTC)


def seed(sessions, *games: tuple, postseason: datetime = CFBD_POSTSEASON) -> None:
    """`games`: (kickoff, season_type, notes, home team); 1-2 are FBS, 3-4 FCS."""
    weeks = [
        ("regular", 14, datetime(2026, 11, 30, 8, tzinfo=UTC)),
        ("regular", 15, WEEK_15),
        ("postseason", 1, postseason),
    ]
    with sessions.begin() as s:
        s.add_all([Team(id=t, school=f"T{t}", slug=f"t{t}") for t in (1, 2, 3, 4)])
        s.flush()
        s.add_all(
            TeamSeason(team_id=t, season=2026, division="fbs" if t < 3 else "fcs")
            for t in (1, 2, 3, 4)
        )
        s.add_all(
            CalendarWeek(season=2026, season_type=kind, week=w, start_date=start, end_date=END)
            for kind, w, start in weeks
        )
        s.add_all(
            Game(
                id=i,
                season=2026,
                week=15,
                season_type=kind,
                start_time=kickoff,
                home_id=home,
                away_id=home + 1,
                notes=notes,
                neutral_site=True,
                conference_game=False,
                completed=False,
            )
            for i, (kickoff, kind, notes, home) in enumerate(games, start=1)
        )


def week_at(sessions, *day: int) -> tuple[str, int]:
    """The week in play at `day`, checked on both readers."""
    now = datetime(*day, tzinfo=UTC)
    with sessions() as s:
        week = calendar_week(s, 2026, now)
        f = freshness(s, 2026, now)
    assert (f.season_type, f.week, f.last_regular_week) == (*week, 15)
    return week


def test_army_navy_week_lasts_through_its_weekend(sessions) -> None:
    seed(sessions, (ARMY_NAVY, "regular", None, 1))
    assert week_at(sessions, 2026, 12, 6, 11) == ("regular", 14)  # title-game Sunday
    assert week_at(sessions, 2026, 12, 7, 11) == ("regular", 15)
    assert week_at(sessions, 2026, 12, 12, 11) == ("regular", 15)  # Army-Navy morning
    assert week_at(sessions, 2026, 12, 13, 11) == ("regular", 15)
    assert week_at(sessions, 2026, 12, 14, 7, 59) == ("regular", 15)
    assert week_at(sessions, 2026, 12, 14, 8) == ("postseason", 1)


def test_bowls_and_fcs_playoff_games_do_not_hold_it_back(sessions) -> None:
    later = datetime(2026, 12, 18, 20, tzinfo=UTC)
    seed(
        sessions,
        (ARMY_NAVY, "regular", None, 1),
        (later, "postseason", "A Bowl", 1),
        (later, "regular", "FCS Championship - Semifinals", 3),
        (later, "regular", None, 3),  # any other FCS game
    )
    assert week_at(sessions, 2026, 12, 14, 8) == ("postseason", 1)


def test_a_sunday_night_kickoff_stays_in_its_week(sessions) -> None:
    sunday_night_eastern = datetime(2026, 12, 14, 1, tzinfo=UTC)  # Monday in UTC
    seed(sessions, (sunday_night_eastern, "regular", None, 1))
    assert week_at(sessions, 2026, 12, 14, 8) == ("postseason", 1)


def test_cfbd_date_wins_when_later_or_without_games(sessions) -> None:
    seed(
        sessions,
        (ARMY_NAVY, "regular", None, 1),
        postseason=datetime(2026, 12, 17, 8, tzinfo=UTC),
    )
    assert week_at(sessions, 2026, 12, 17, 7) == ("regular", 15)
    assert week_at(sessions, 2026, 12, 17, 8) == ("postseason", 1)


def test_no_regular_games_leaves_cfbds_date(sessions) -> None:
    seed(sessions)
    assert week_at(sessions, 2026, 12, 12, 8) == ("postseason", 1)


def test_a_misfiled_bowl_holds_it_back_a_week_at_most(sessions) -> None:
    seed(sessions, (datetime(2027, 1, 1, 20, tzinfo=UTC), "regular", "A Bowl", 1))
    assert week_at(sessions, 2026, 12, 19, 7) == ("regular", 15)
    assert week_at(sessions, 2026, 12, 19, 8) == ("postseason", 1)
