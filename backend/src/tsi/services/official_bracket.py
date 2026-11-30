"""What CFBD's playoff games say about an official bracket, shared by the CFP and FCS."""

from collections.abc import Sequence
from datetime import datetime

from tsi.db.queries.playoff_games import PlayoffGame
from tsi.sim.known_games import KnownGames


def known_games(
    games: Sequence[PlayoffGame], index: dict[int, int], now: datetime | None = None
) -> KnownGames:
    """Decided winners and real sites, in simulation indexes. With `now`, games that kick
    off later have no winner yet (a replay of an earlier day)."""
    winners: dict[tuple[int, int], int] = {}
    sites: dict[tuple[int, int], tuple[int, bool]] = {}
    for g in games:
        if g.home_id not in index or g.away_id not in index:
            continue
        home, away = index[g.home_id], index[g.away_id]
        pair = (min(home, away), max(home, away))
        sites[pair] = (home, bool(g.neutral))
        if g.winner is not None and (now is None or g.start_time < now):
            winners[pair] = index[g.winner]
    return KnownGames(winners, sites)
