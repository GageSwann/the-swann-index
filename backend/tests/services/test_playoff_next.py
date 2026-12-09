from datetime import UTC, datetime

import pytest

from tsi.db.queries.playoff_games import PlayoffGame
from tsi.db.queries.team_info import Record, TeamRef
from tsi.services.read import playoff_next as module
from tsi.services.read.game_card import Records
from tsi.sim.cfp_brackets import OfficialCfpBracket

SLUGS = tuple(f"t{seed}" for seed in range(1, 13))
NOW = datetime(2026, 12, 10, tzinfo=UTC)
RECORDS = Records(overall={108: Record(10, 3), 109: Record(11, 2)}, conference={})


def ref(team_id: int) -> TeamRef:
    seed = team_id - 100
    return make_ref(team_id, f"t{seed}", f"Team {seed}")


def make_ref(team_id: int, slug: str, school: str) -> TeamRef:
    return TeamRef(team_id, slug, school, None, None, None, None, None, None, "fbs")


def first_round(home: int, away: int, final: bool = False) -> PlayoffGame:
    return PlayoffGame(
        id=home * 1000 + away,
        start_time=datetime(2026, 12, 19, tzinfo=UTC),
        home_id=home,
        away_id=away,
        neutral=False,
        home_points=30 if final else None,
        away_points=20 if final else None,
        completed=final,
        notes="College Football Playoff First Round Game",
    )


@pytest.fixture
def bracket(monkeypatch: pytest.MonkeyPatch):
    def install(schedule: list[PlayoffGame], announced: datetime = NOW) -> None:
        bowls = ("Peach Bowl", "Fiesta Bowl", "Cotton Bowl", "Rose Bowl")
        cfp = {2026: OfficialCfpBracket(announced, SLUGS, bowls)}
        monkeypatch.setattr(module, "CFP_BRACKETS", cfp)
        monkeypatch.setattr(
            module, "official_field_ids", lambda *_: [100 + s for s in range(1, 13)]
        )
        monkeypatch.setattr(module, "cfp_schedule", lambda *_: schedule)
        monkeypatch.setattr(module, "team_refs", lambda _s, _y, ids: {i: ref(i) for i in ids})
        monkeypatch.setattr(module, "team_records", lambda *_: RECORDS)

    return install


def test_a_bye_team_waits_on_its_first_round_game(bracket) -> None:
    bracket([first_round(108, 109)])
    nxt = module.playoff_next(None, 2026, ref(101), NOW)

    assert nxt is not None
    assert (nxt.title, nxt.site, nxt.seed, nxt.opponent) == (
        "College Football Playoff Quarterfinal",
        "Peach Bowl",
        1,
        None,
    )
    assert [(c.team.id, c.seed, c.record) for c in nxt.candidates] == [
        (108, 8, Record(10, 3)),
        (109, 9, Record(11, 2)),
    ]
    assert nxt.deciding_game is not None and nxt.deciding_game.id == 108109


def test_once_decided_the_opponent_is_named(bracket) -> None:
    bracket([first_round(108, 109, final=True)])  # 8 wins
    nxt = module.playoff_next(None, 2026, ref(101), NOW)

    assert nxt is not None and nxt.opponent is not None
    assert (nxt.opponent.team.id, nxt.opponent.seed, nxt.candidates) == (108, 8, [])
    assert module.playoff_next(None, 2026, ref(109), NOW) is None  # the loser is out


def test_nothing_before_the_announcement_or_outside_the_field(bracket) -> None:
    bracket([], announced=datetime(2026, 12, 11, tzinfo=UTC))
    assert module.playoff_next(None, 2026, ref(101), NOW) is None
    bracket([])
    outsider = make_ref(999, "nope", "Nope")
    assert module.playoff_next(None, 2026, outsider, NOW) is None


def test_a_listed_game_is_left_to_the_schedule(bracket) -> None:
    # The first round is on CFBD's schedule: the normal next-game card shows it.
    bracket([first_round(108, 109)])
    assert module.playoff_next(None, 2026, ref(108), NOW) is None
