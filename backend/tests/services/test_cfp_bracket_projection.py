"""The official CFP bracket (#213): its checks, what is already decided, and its odds."""

from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from tsi.db.queries.playoff_games import BracketMismatchError, PlayoffGame
from tsi.services.cfp_bracket_projection import check_field
from tsi.services.official_bracket import known_games
from tsi.services.playoff_projection import bracket_odds
from tsi.sim.bracket import play_bracket
from tsi.sim.cfp_brackets import CFP_BRACKETS
from tsi.sim.cfp_format import FORMAT_2026 as FMT
from tsi.sim.fcs_brackets import FCS_BRACKETS
from tsi.sim.fcs_format import FCS_FORMAT_2026
from tsi.sim.known_games import KnownGames
from tsi.sim.season import SimulatedGames

FIELD = list(range(100, 112))  # team ids by seed
FBS = range(100, 140)
KICK = datetime(2026, 12, 19, 18, tzinfo=UTC)
FIRST = "College Football Playoff First Round Game"


def game(home: int, away: int, hp=None, ap=None, notes: str = FIRST, neutral=False) -> PlayoffGame:
    return PlayoffGame(1, KICK, home, away, neutral, hp, ap, hp is not None, notes)


def play(known: KnownGames | None, sims: int = 4, gap: float = 1.0):
    """Teams 0-11 by seed; `gap` points per seed; no noise. Returns results and the sites."""
    sim = SimulatedGames(np.zeros((sims, 0)), np.zeros((sims, 12)), 1e-9, np.random.default_rng(0))
    sites = set()

    def margin(a: int, b: int, neutral: bool) -> float:
        sites.add((a, b, neutral))
        return (b - a) * gap

    return play_bracket(np.tile(np.arange(12), (sims, 1)), sim, margin, FMT, known), sites


def test_the_field_must_be_twelve_different_fbs_teams() -> None:
    check_field(FIELD, FBS, [], FMT)  # CFBD hasn't listed the games yet: fine
    for bad in (FIELD[:11], [*FIELD, 112], [*FIELD[:11], FIELD[0]], [*FIELD[:11], 999]):
        with pytest.raises(BracketMismatchError):
            check_field(bad, FBS, [], FMT)


def test_scheduled_first_round_games_must_be_in_the_bracket() -> None:
    check_field(FIELD, FBS, [game(104, 111), game(107, 108)], FMT)  # 5 v 12, 8 v 9
    check_field(FIELD, FBS, [game(111, 104)], FMT)  # either way round
    check_field(FIELD, FBS, [game(104, 999)], FMT)  # a team to be decided
    check_field(FIELD, FBS, [game(100, 101, notes="... Quarterfinal at the Rose Bowl")], FMT)
    with pytest.raises(BracketMismatchError):
        check_field(FIELD, FBS, [game(104, 110)], FMT)  # 5 v 11


def test_a_finished_game_keeps_its_winner_and_a_scheduled_one_its_site() -> None:
    known = KnownGames({(4, 11): 11}, {(4, 11): (4, False), (5, 10): (10, True)})
    results, sites = play(known)

    assert (results.quarterfinalists == 11).any(axis=1).all()  # the 12 seed won its game
    assert not (results.quarterfinalists == 4).any()
    assert (10, 5, True) in sites and (5, 10, False) not in sites
    assert (3, 11, True) in sites  # it meets the 4 seed, at a neutral site
    assert results.champion.tolist() == [0] * 4


def test_known_games_for_no_pairing_change_nothing() -> None:
    plain, plain_sites = play(None)
    with_known, sites = play(KnownGames({}, {}))

    assert sites == plain_sites
    assert (plain.semifinalists == with_known.semifinalists).all()


def test_a_decided_bracket_has_certain_odds() -> None:
    """Every favorite loses, all the way to the title."""
    upsets = [(4, 11), (5, 10), (6, 9), (7, 8), (0, 8), (1, 9), (2, 10), (3, 11), (8, 11), (9, 10)]
    known = KnownGames({(a, b): b for a, b in [*upsets, (10, 11)]}, {})
    results, _ = play(known)

    odds = {i: bracket_odds(i, results, FMT) for i in range(12)}
    assert [i for i in odds if odds[i].champion == 1] == [11]
    assert {i for i in odds if odds[i].final == 1} == {10, 11}
    assert {i for i in odds if odds[i].semifinal == 1} == {8, 9, 10, 11}
    assert {i for i in odds if odds[i].bye == 1} == {0, 1, 2, 3}
    assert all(o.make == 1 for o in odds.values())


def test_games_after_the_run_have_no_winner_yet() -> None:
    """A replay of an earlier day never sees a later result (rule 1)."""
    index = {t: i for i, t in enumerate(FIELD)}
    games = [game(104, 111, 20, 27)]

    assert known_games(games, index, KICK + timedelta(hours=1)).winners == {(4, 11): 11}
    early = known_games(games, index, KICK - timedelta(hours=1))
    assert early.winners == {} and early.sites == {(4, 11): (4, False)}


def test_every_entered_bracket_is_complete() -> None:
    fields = [(b.field, FMT.field_size) for b in CFP_BRACKETS.values()]
    fields += [(b.field, FCS_FORMAT_2026.field_size) for b in FCS_BRACKETS.values()]
    for field, size in fields:
        assert len(field) == size and len(set(field)) == size
    for season, b in CFP_BRACKETS.items():
        assert b.announced.tzinfo is not None and b.announced.year == season
