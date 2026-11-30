"""What a win in each coming game is worth (#141), from the season simulation."""

import logging
from datetime import datetime

import numpy as np

from tsi.db.queries.schedule import UpcomingGame
from tsi.sim.season import SimulatedGames
from tsi.sim.stakes import GameStakes, team_stakes

logger = logging.getLogger(__name__)


def safe_stakes(*args) -> dict[int, GameStakes]:
    """Stakes are an extra for the games of the week: a failure here must not lose the
    night's simulation, so it's logged and the picks go without stakes."""
    try:
        return game_stakes(*args)
    except Exception:
        logger.exception("game stakes failed; games of the week go without them")
        return {}


def game_stakes(
    upcoming: list[UpcomingGame],  # in simulation column order
    simulated: SimulatedGames,
    index: dict[int, int],  # team id -> simulation index
    n_fbs: int,
    n_rated: int,
    fields: tuple[np.ndarray | None, np.ndarray | None],  # FBS, FCS playoff fields
    champion: dict[int, np.ndarray],  # simulation index -> its conference's champion
    until: datetime,
) -> dict[int, GameStakes]:
    """Stakes of each game before `until` between two rated teams (#141)."""
    out: dict[int, GameStakes] = {}
    for j, g in enumerate(upcoming):
        home, away = index[g.home_id], index[g.away_id]
        if g.start_time is None or g.start_time >= until or max(home, away) >= n_rated:
            continue
        home_won = simulated.home_wins[:, j]

        def side(i: int, won: np.ndarray):
            return team_stakes(i, won, fields[0] if i < n_fbs else fields[1], champion.get(i))

        out[g.id] = GameStakes(side(home, home_won), side(away, ~home_won))
    return out
