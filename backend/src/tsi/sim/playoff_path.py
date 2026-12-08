"""A team's next round in an official playoff bracket, before CFBD lists the game (#227).

CFBD lists a playoff game only once both teams are known, so a bye team (the CFP's top
four, the FCS's top eight) or a winner waiting on another game has no next game in the
data. The bracket does: each game's slots are a field position or the winner of a game in
the previous round (`services/read/bracket_rounds.py`). Played games decide the winners;
an undecided slot holds every team that can still reach it. Pure: no I/O.
"""

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Slot:
    seed: int | None = None  # a field position (1-based)
    game: int | None = None  # or: the winner of this game in the previous round


@dataclass(frozen=True)
class Played:
    home_id: int
    away_id: int
    winner: int | None  # None until final


@dataclass(frozen=True)
class NextRound:
    round_index: int  # in `rounds` (0 = the first round)
    game_index: int  # within that round
    opponent: int | None  # once decided
    candidates: tuple[int, ...]  # while it isn't: every team that can still get there


def next_round(
    rounds: Sequence[Sequence[Sequence[Slot]]],  # round -> game -> its two slots
    field: Sequence[int],  # team ids by position
    played: Sequence[Played],
    team: int,
) -> NextRound | None:
    """The team's first undecided bracket game; None if it isn't in the field or is out."""
    if team not in field:
        return None
    results = {frozenset((p.home_id, p.away_id)): p.winner for p in played}
    previous: list[frozenset[int]] = []  # who can come out of each game of the last round
    for r, games in enumerate(rounds):
        current: list[frozenset[int]] = []
        for g, slots in enumerate(games):
            a, b = (_occupants(s, field, previous) for s in slots)
            winner = results.get(a | b) if len(a) == 1 and len(b) == 1 else None
            if {team} in (a, b):
                if winner is None:
                    other = b if a == {team} else a
                    known = next(iter(other)) if len(other) == 1 else None
                    order = list(field).index
                    return NextRound(r, g, known, tuple(sorted(other, key=order)))
                if winner != team:
                    return None
            current.append(frozenset({winner}) if winner is not None else a | b)
        previous = current
    return None


def _occupants(slot: Slot, field: Sequence[int], previous: list[frozenset[int]]) -> frozenset[int]:
    if slot.seed is not None:
        return frozenset({field[slot.seed - 1]})
    assert slot.game is not None
    return previous[slot.game]
