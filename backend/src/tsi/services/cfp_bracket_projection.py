"""College Football Playoff odds from the official bracket (#213), once it is announced.

The 12 teams and seeds come from `sim/cfp_brackets.py`; CFBD's playoff games supply what is
already decided. Like the FCS bracket (#157): every simulated season plays the rest with
the same model, rating shifts and game noise, finished games keep their winner and
scheduled ones are played at their real site. Runs through the postseason.
"""

import logging
from collections.abc import Mapping, Sequence
from datetime import datetime

import numpy as np
from sqlalchemy.orm import Session

from tsi.db.queries.playoff_games import (
    BracketMismatchError,
    PlayoffGame,
    cfp_schedule,
    official_field,
)
from tsi.services.official_bracket import known_games
from tsi.services.playoff_projection import TeamPlayoff, bracket_odds
from tsi.sim.bracket import MeanMargin, play_bracket
from tsi.sim.cfp_brackets import CFP_BRACKETS, OfficialCfpBracket
from tsi.sim.cfp_format import CfpFormat
from tsi.sim.season import SimulatedGames

logger = logging.getLogger(__name__)


def check_field(
    field: Sequence[int], fbs: Sequence[int], games: Sequence[PlayoffGame], fmt: CfpFormat
) -> None:
    """The right number of different FBS teams, and every first-round game CFBD lists is in
    the bracket. CFBD may list them late (or with teams to be decided): missing is fine."""
    rated = set(fbs)
    if len(field) != fmt.field_size or len(set(field)) != len(field) or not rated.issuperset(field):
        raise BracketMismatchError(f"the bracket needs {fmt.field_size} different FBS teams")
    entered = {frozenset((field[hi - 1], field[lo - 1])) for hi, lo in fmt.first_round}
    scheduled = {
        frozenset((g.home_id, g.away_id))
        for g in games
        if g.first_round and rated.issuperset((g.home_id, g.away_id))
    }
    if scheduled - entered:
        raise BracketMismatchError(
            f"{len(scheduled - entered)} first-round games in CFBD aren't in the entered bracket"
        )


def official_cfp_odds(
    session: Session,
    season: int,
    now: datetime,
    fbs: Sequence[int],
    index: dict[int, int],  # team id -> simulation index
    sim: SimulatedGames,
    mean_margin: MeanMargin,  # simulation indexes
    fmt: CfpFormat,
    brackets: Mapping[int, OfficialCfpBracket] = CFP_BRACKETS,
) -> dict[int, TeamPlayoff] | None:
    """Every FBS team's odds from the official bracket; None before it is announced and
    entered, or when it can't be right (logged)."""
    bracket = brackets.get(season)
    if bracket is None or now < bracket.announced:
        return None
    games = cfp_schedule(session, season)
    try:
        field = official_field(session, bracket.field)
        check_field(field, fbs, games, fmt)
    except BracketMismatchError:
        logger.exception("CFP bracket %s not used", season)
        return None
    seeds = np.tile(np.array([index[t] for t in field]), (sim.shift.shape[0], 1))
    played = play_bracket(seeds, sim, mean_margin, fmt, known_games(games, index, now))
    return {t: bracket_odds(index[t], played, fmt) for t in fbs}
