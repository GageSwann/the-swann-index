"""Order a conference's teams the way conferences break ties (#221).

Teams are ordered by conference win percentage. A group tied on it goes through its
conference's ladder of steps (`rules.py`; a two-team ladder and a ladder for three or more):
the first step that tells the tied teams apart splits them into tiers, best first, and each
tier starts the ladder again from its first step, with the ladder for its size. That is the
conferences' restart rule ("once a team is placed, the others go back to the first step"),
applied to every place, not only the title game's.

Steps conferences take from outside data (SportSource Analytics ratings, CFP rankings, a
draw) are stood in for by TSI's own numbers (`RATING`, `RESUME`); a tie nothing separates
falls back to the season rating, then the name, so the order is always the same.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import Enum
from fractions import Fraction


@dataclass(frozen=True)
class Result:
    """A finished conference game between two members (title games excluded)."""

    winner: int
    loser: int


@dataclass(frozen=True)
class Season:
    """What the steps read: every finished conference game and each team's own numbers."""

    teams: Sequence[int]  # every member of the conference
    results: Sequence[Result]
    rating: Mapping[int, float] = field(default_factory=dict)  # TSI season rating (Power)
    resume: Mapping[int, float] = field(default_factory=dict)  # TSI strength of record
    total_wins: Mapping[int, int] = field(default_factory=dict)  # regular-season wins (Big 12)
    # mean of TSI's Power and Résumé ranks (lower is better), for computer-ranking composites
    composite: Mapping[int, float] = field(default_factory=dict)


class Step(Enum):
    HEAD_TO_HEAD = "head-to-head"
    COMMON = "record vs. all common conference opponents"
    PLACED = "record vs. common opponents in order of finish"
    OPPONENTS = "conference win % of all conference opponents"
    TOTAL_WINS = "total wins"
    RATING = "rating (TSI's stands in for SportSource / CFP)"
    RESUME = "team success (TSI's Résumé stands in for SportSource)"
    COMPOSITE = "computer rankings composite (TSI's Power and Résumé ranks stand in)"


@dataclass(frozen=True)
class Ladder:
    two: tuple[Step, ...]  # two teams tied
    many: tuple[Step, ...]  # three or more
    # Head-to-head among 3+ without a full round robin: a team that beat every other tied
    # team goes first; `lost_to_all`: one that lost to every other goes last.
    lost_to_all: bool = True
    round_robin_only: bool = False  # 3+: head-to-head only when all played each other


def pct(wins: int, games: int) -> Fraction:
    return Fraction(wins, games) if games else Fraction(1, 2)


class _Table:
    def __init__(self, season: Season) -> None:
        self.season = season
        self.beat: dict[int, list[int]] = {t: [] for t in season.teams}
        self.lost: dict[int, list[int]] = {t: [] for t in season.teams}
        for r in season.results:
            self.beat[r.winner].append(r.loser)
            self.lost[r.loser].append(r.winner)

    def record(self, team: int, against: set[int] | None = None) -> tuple[int, int]:
        wins = [o for o in self.beat[team] if against is None or o in against]
        losses = [o for o in self.lost[team] if against is None or o in against]
        return len(wins), len(losses)

    def win_pct(self, team: int, against: set[int] | None = None) -> Fraction:
        w, lo = self.record(team, against)
        return pct(w, w + lo)

    def opponents(self, team: int) -> set[int]:
        return set(self.beat[team]) | set(self.lost[team])


def order(season: Season, ladder: Ladder, members: Sequence[int] | None = None) -> list[int]:
    """`members` (default: every team) best first."""
    table = _Table(season)
    teams = list(members if members is not None else season.teams)
    return [
        t
        for tier in _tiers(teams, lambda t: table.win_pct(t))
        for t in _resolve(tier, table, ladder)
    ]


def _tiers(teams: Sequence[int], key: Callable[[int], object]) -> list[list[int]]:
    """Teams grouped by `key`, best (highest) group first; order within a group kept."""
    values = sorted({key(t) for t in teams}, reverse=True)  # type: ignore[type-var]
    return [[t for t in teams if key(t) == v] for v in values]


def _resolve(group: list[int], table: _Table, ladder: Ladder) -> list[int]:
    if len(group) < 2:
        return group
    steps = ladder.two if len(group) == 2 else ladder.many
    for step in steps:
        key = _key(step, group, table, ladder)
        if key is None:
            continue
        tiers = _tiers(group, key)
        if len(tiers) > 1:
            return [t for tier in tiers for t in _resolve(tier, table, ladder)]
    season = table.season
    return sorted(group, key=lambda t: (-season.rating.get(t, 0.0), t))


def _key(
    step: Step, group: list[int], table: _Table, ladder: Ladder
) -> Callable[[int], object] | None:
    """A sort key (higher is better) for the tied `group`, or None when the step can't apply."""
    tied = set(group)
    season = table.season
    if step is Step.HEAD_TO_HEAD:
        return _head_to_head(group, table, ladder)
    if step is Step.COMMON:
        common = set.intersection(*(table.opponents(t) for t in group)) - tied
        return (lambda t: table.win_pct(t, common)) if common else None
    if step is Step.PLACED:
        return _placed(group, table)
    if step is Step.OPPONENTS:
        return lambda t: _opponents_pct(t, table)
    if step is Step.TOTAL_WINS:
        return lambda t: season.total_wins.get(t, 0)
    if step is Step.RATING:
        return lambda t: season.rating.get(t, float("-inf"))
    if step is Step.COMPOSITE:
        return lambda t: -season.composite.get(t, float("inf"))
    return lambda t: season.resume.get(t, float("-inf"))


def _head_to_head(
    group: list[int], table: _Table, ladder: Ladder
) -> Callable[[int], object] | None:
    tied = set(group)
    played = {t: table.opponents(t) & tied for t in group}
    if all(played[t] == tied - {t} for t in group):  # a full round robin (two teams who met)
        return lambda t: table.win_pct(t, tied)
    if len(group) == 2 or ladder.round_robin_only:
        return None

    def key(t: int) -> int:
        others = tied - {t}
        if set(table.beat[t]) >= others:
            return 1
        if ladder.lost_to_all and set(table.lost[t]) >= others:
            return -1
        return 0

    return key


def _placed(group: list[int], table: _Table) -> Callable[[int], object] | None:
    """Record against the best-placed common opponents first, then the next: the rest of the
    conference in tiers by conference win %, each tier taken together (the Pac-12's wording;
    the others leave ties among opponents to the commissioner). The first tier the tied teams
    did differently against decides, so the key is the tuple of those records."""
    tied = set(group)
    others = [t for t in table.season.teams if t not in tied]
    common = set.intersection(*(table.opponents(t) for t in group))
    tiers = [set(tier) & common for tier in _tiers(others, lambda t: table.win_pct(t))]
    tiers = [tier for tier in tiers if tier]
    if not tiers:
        return None
    return lambda t: tuple(table.win_pct(t, tier) for tier in tiers)


def _opponents_pct(team: int, table: _Table) -> Fraction:
    wins = games = 0
    for o in table.opponents(team):
        w, lo = table.record(o)
        wins, games = wins + w, games + w + lo
    return pct(wins, games)
