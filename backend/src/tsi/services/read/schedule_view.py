"""One game on a team page's schedule: the result and TSI's view."""

from dataclasses import dataclass
from datetime import datetime

from tsi.db.queries.games import GameRow
from tsi.db.queries.sim import StoredOutlook
from tsi.db.queries.snapshots import SnapshotRow
from tsi.db.queries.team_info import TeamRef
from tsi.services.read.common import Score, current_snapshot, result_of


@dataclass(frozen=True)
class ScheduleForecast:
    """Last night's season-simulation forecast, from this team's view (#144): shown for
    games TSI hasn't published a prediction for yet (beyond the 8-day window)."""

    team_points: float
    opponent_points: float
    win_prob: float
    spread: float  # negative = this team favored
    adjusted: bool  # includes manual adjustments (decision #104)


@dataclass(frozen=True)
class ScheduleGame:
    game_id: int
    kickoff: datetime | None
    week: int
    season_type: str
    opponent: TeamRef
    site: str  # 'home' | 'away' | 'neutral'
    result: Score | None  # home/away points as played
    team_points: int | None
    opponent_points: int | None
    outcome: str | None  # 'W' | 'L' | 'T' once final
    projected_team: float | None  # TSI projection, latest (or locked) snapshot
    projected_opponent: float | None
    win_prob: float | None  # TSI win probability for this team
    spread: float | None  # TSI spread from this team's view (negative = favored)
    adjusted: bool  # the prediction above includes manual adjustments (decision #104)
    forecast: ScheduleForecast | None = None  # unpublished, unplayed games only (#144)
    kickoff_tbd: bool = False  # date only: the site never flips it to "in progress" (13.5)
    rebuilt: bool = False  # the prediction above was rebuilt later (#152), not published


def schedule_game(
    g: GameRow,
    team_id: int,
    refs: dict[int, TeamRef],
    snaps: list[SnapshotRow],
    now: datetime,
    outlook: StoredOutlook | None = None,
) -> ScheduleGame:
    home = g.home_id == team_id
    sign = 1 if home else -1
    opponent = refs[g.away_id if home else g.home_id]
    result = result_of(g)
    team_pts = opp_pts = outcome = None
    if result is not None:
        team_pts, opp_pts = (
            (result.home_points, result.away_points)
            if home
            else (result.away_points, result.home_points)
        )
        if result.final:
            outcome = "W" if team_pts > opp_pts else "L" if team_pts < opp_pts else "T"
    snap, _ = current_snapshot(snaps, g.start_time, now)
    return ScheduleGame(
        game_id=g.id,
        kickoff=g.start_time,
        kickoff_tbd=g.start_time_tbd,
        week=g.week,
        season_type=g.season_type,
        opponent=opponent,
        site="neutral" if g.neutral else "home" if home else "away",
        result=result,
        team_points=team_pts,
        opponent_points=opp_pts,
        outcome=outcome,
        projected_team=None if snap is None else (snap.proj_home if home else snap.proj_away),
        projected_opponent=None if snap is None else (snap.proj_away if home else snap.proj_home),
        win_prob=None if snap is None else (snap.home_win_prob if home else 1 - snap.home_win_prob),
        spread=None if snap is None else sign * snap.spread,
        adjusted=snap is not None and snap.adjusted,
        forecast=_forecast(outlook, home) if snap is None and outcome is None else None,
        rebuilt=snap is not None and snap.rebuilt,
    )


def _forecast(o: StoredOutlook | None, home: bool) -> ScheduleForecast | None:
    if o is None:
        return None
    team, opp = (o.proj_home, o.proj_away) if home else (o.proj_away, o.proj_home)
    win = o.home_win_prob if home else 1 - o.home_win_prob
    return ScheduleForecast(team, opp, win, opp - team, o.adjusted)
