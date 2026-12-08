from tsi.services.read.bracket_rounds import cfp_rounds, fcs_rounds
from tsi.sim.cfp_format import FORMAT_2026
from tsi.sim.fcs_format import FCS_FORMAT_2026
from tsi.sim.playoff_path import NextRound, Played, Slot, next_round

CFP = [[[Slot(s.seed, s.game) for s in game] for game in r.games] for r in cfp_rounds(FORMAT_2026)]
FCS = [
    [[Slot(s.seed, s.game) for s in game] for game in r.games] for r in fcs_rounds(FCS_FORMAT_2026)
]
FIELD = [100 + seed for seed in range(1, 13)]  # seed s is team 100 + s


def team(seed: int) -> int:
    return 100 + seed


def test_a_bye_seed_waits_on_its_first_round_game() -> None:
    # Seed 1 meets the 8/9 winner in the quarterfinals (no re-seeding).
    assert next_round(CFP, FIELD, [], team(1)) == NextRound(1, 0, None, (team(8), team(9)))
    assert next_round(CFP, FIELD, [], team(4)) == NextRound(1, 3, None, (team(5), team(12)))


def test_a_decided_first_round_names_the_opponent() -> None:
    played = [Played(team(8), team(9), winner=team(9))]
    assert next_round(CFP, FIELD, played, team(1)) == NextRound(1, 0, team(9), (team(9),))
    # The winner moves on to the same game; the loser is out.
    assert next_round(CFP, FIELD, played, team(9)) == NextRound(1, 0, team(1), (team(1),))
    assert next_round(CFP, FIELD, played, team(8)) is None


def test_two_rounds_out_lists_everyone_who_can_still_get_there() -> None:
    played = [
        Played(team(8), team(9), winner=team(8)),
        Played(team(1), team(8), winner=team(1)),  # quarterfinal: 1 beats 8
    ]
    # Semifinal: the 1 and 4 quarterfinals meet; 4's game waits on the 5/12 winner.
    nxt = next_round(CFP, FIELD, played, team(1))
    assert nxt == NextRound(2, 0, None, (team(4), team(5), team(12)))


def test_teams_outside_the_field_and_champions_have_no_next_round() -> None:
    assert next_round(CFP, FIELD, [], 999) is None
    played = [
        Played(team(8), team(9), team(8)),
        Played(team(5), team(12), team(5)),
        Played(team(1), team(8), team(1)),
        Played(team(4), team(5), team(4)),
        Played(team(7), team(10), team(7)),
        Played(team(6), team(11), team(6)),
        Played(team(2), team(7), team(2)),
        Played(team(3), team(6), team(3)),
        Played(team(1), team(4), team(1)),
        Played(team(2), team(3), team(2)),
        Played(team(1), team(2), team(1)),
    ]
    assert next_round(CFP, FIELD, played, team(1)) is None  # champion: nothing left


def test_fcs_bye_seed_and_quarterfinal() -> None:
    field = [200 + p for p in range(1, 25)]  # position p is team 200 + p
    # Seed 1 meets the 16/17 winner in the second round.
    assert next_round(FCS, field, [], 201) == NextRound(1, 0, None, (216, 217))
    played = [Played(216, 217, 216), Played(201, 216, 201)]
    # Quarterfinal: the 1 and 8 second-round games meet; 8's waits on the 9/24 game.
    assert next_round(FCS, field, played, 201) == NextRound(2, 0, None, (208, 209, 224))
