from typing import Literal

from fastapi import APIRouter, HTTPException

from tsi.api.deps import NowDep, SessionsDep, read, season_or_current
from tsi.db.queries.team_info import TeamRef
from tsi.services.read.team_games import TeamSeasonGames, team_season_games
from tsi.services.read.teams import TeamProfile, team_list, team_profile

router = APIRouter(tags=["teams"])


@router.get("/teams", response_model=list[TeamRef])
async def get_teams(
    sessions: SessionsDep,
    now: NowDep,
    season: int | None = None,
    division: Literal["fbs", "fcs", "all"] = "fbs",
) -> list[TeamRef]:
    """Teams of a season (slug, name, colors, logo, conference): FBS, FCS, or both."""
    return await read(sessions, lambda s: team_list(s, season_or_current(season, now), division))


@router.get("/teams/{slug}", response_model=TeamProfile)
async def get_team(
    slug: str,
    sessions: SessionsDep,
    now: NowDep,
    season: int | None = None,
) -> TeamProfile:
    """Team profile: ratings and ranks, rating history, the next game's card and the
    conference standings. The schedule is `/teams/{slug}/games` (#223)."""
    profile = await read(
        sessions, lambda s: team_profile(s, slug, season_or_current(season, now), now)
    )
    if profile is None:
        raise HTTPException(404, f"Unknown team {slug!r}.")
    return profile


@router.get("/teams/{slug}/games", response_model=TeamSeasonGames)
async def get_team_games(
    slug: str,
    sessions: SessionsDep,
    now: NowDep,
    season: int | None = None,
) -> TeamSeasonGames:
    """A team's season as schedule cards (#217): every game with TSI's prediction, the market
    and the result; unplayed games TSI hasn't published yet carry the season sim's forecast."""
    games = await read(
        sessions, lambda s: team_season_games(s, slug, season_or_current(season, now), now)
    )
    if games is None:
        raise HTTPException(404, f"Unknown team {slug!r}.")
    return games
