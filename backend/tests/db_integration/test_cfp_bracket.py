"""The official CFP bracket from the database to the API's payload (#213)."""

from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from tsi.db.models import Game, ModelRun, SimResult, Team, TeamRating, TeamSeason
from tsi.db.queries.playoff_games import cfp_schedule
from tsi.db.queries.sim import playoff_field_set
from tsi.services.cfp_bracket_projection import official_cfp_odds
from tsi.services.read import playoff_bracket
from tsi.services.read.playoff import playoff
from tsi.services.read.teams import team_profile
from tsi.services.sim_store import _playoff_columns
from tsi.sim.cfp_brackets import OfficialCfpBracket
from tsi.sim.cfp_format import FORMAT_2026
from tsi.sim.season import SimulatedGames

pytestmark = pytest.mark.db

ANNOUNCED = datetime(2026, 12, 6, 17, tzinfo=UTC)
KICK = datetime(2026, 12, 19, 18, tzinfo=UTC)
TEAMS = list(range(1, 15))  # 1-12 by seed, 13-14 left out
BRACKET = OfficialCfpBracket(ANNOUNCED, tuple(f"t{t}" for t in range(1, 13)))


def add_game(s, gid, home, away, note, kind="postseason", points=(None, None)) -> None:
    s.add(
        Game(id=gid, season=2026, week=1, season_type=kind, start_time=KICK, home_id=home,
             away_id=away, home_points=points[0], away_points=points[1], notes=note,
             completed=points[0] is not None, neutral_site=False, conference_game=False)
    )  # fmt: skip


@pytest.fixture
def seeded(sessions):
    with sessions.begin() as s:
        s.add_all([Team(id=t, school=f"T{t}", slug=f"t{t}") for t in TEAMS])
        s.flush()
        s.add_all(TeamSeason(team_id=t, season=2026, division="fbs") for t in TEAMS)
        note = "College Football Playoff First Round Game"
        add_game(s, 1, 5, 12, note, points=(10, 20))  # the 12 seed won
        add_game(s, 2, 8, 9, note)
        add_game(s, 3, 13, 14, "Some Bowl")
        add_game(s, 4, 13, 14, "ACC Championship", kind="regular")
        add_game(s, 5, 13, 14, "FCS Championship - First Round")
    return sessions


def odds(sessions, now, bracket=BRACKET):
    n = len(TEAMS)
    sim = SimulatedGames(np.zeros((50, 0)), np.zeros((50, n)), 10.0, np.random.default_rng(0))
    with sessions() as s:
        return official_cfp_odds(
            s, 2026, now, TEAMS, {t: i for i, t in enumerate(TEAMS)}, sim,
            lambda a, b, neutral: 0.0, FORMAT_2026, {2026: bracket},
        )  # fmt: skip


def test_only_playoff_games_are_read(seeded) -> None:
    with seeded() as s:
        assert [g.id for g in cfp_schedule(s, 2026)] == [1, 2]
        assert [g.winner for g in cfp_schedule(s, 2026)] == [12, None]


def test_odds_start_at_the_announcement_and_follow_results(seeded) -> None:
    assert odds(seeded, ANNOUNCED - timedelta(minutes=1)) is None
    before, after = odds(seeded, ANNOUNCED), odds(seeded, KICK + timedelta(days=1))

    assert {t for t in TEAMS if before[t].make == 1} == set(range(1, 13))
    assert 0 < before[12].quarterfinal < 1  # its game is later than this run
    assert (after[12].quarterfinal, after[5].quarterfinal, after[5].champion) == (1, 0, 0)
    assert after[13].make == 0 and sum(o.champion for o in after.values()) == pytest.approx(1)


@pytest.mark.parametrize("slugs", [("t1",) * 12, ("nobody", *BRACKET.field[1:]), ("t1", "t2")])
def test_a_wrong_bracket_is_ignored(seeded, slugs) -> None:
    assert odds(seeded, KICK, OfficialCfpBracket(ANNOUNCED, slugs)) is None


@pytest.mark.parametrize("entered", [True, False])
def test_the_api_shows_the_official_bracket(seeded, monkeypatch, entered) -> None:
    now = KICK + timedelta(days=1)
    result = odds(seeded, now)
    monkeypatch.setattr(playoff_bracket, "CFP_BRACKETS", {2026: BRACKET})
    with seeded.begin() as s:
        sim = {"sims": 50, **({"cfp_field": "official"} if entered else {})}
        run = ModelRun(kind="live", season=2026, week=1, season_type="postseason", run_at=now,
                       model_version="t", params={"sim": sim}, git_sha="x")  # fmt: skip
        s.add(run)
        s.flush()
        s.add(TeamRating(run_id=run.id, team_id=1, variant="raw", basis="season", rating=1,
                         off_rating=1, def_rating=0))  # fmt: skip
        s.add_all(
            SimResult(
                run_id=run.id,
                team_id=t,
                expected_wins=9,
                win_dist=[1.0],
                win_out_prob=0,
                **_playoff_columns(result[t]),
            )  # fmt: skip
            for t in TEAMS
        )
    with seeded() as s:
        shown = playoff(s, 2026, "fbs", now=now)
        assert playoff_field_set(s, run.id, "fbs") is entered  # for team pages (#214)
        assert not playoff_field_set(s, run.id, "fcs")
        made, missed = (team_profile(s, t, 2026, now).projection for t in ("t1", "t13"))
    assert made.playoff_field_set is missed.playoff_field_set is entered
    assert (made.playoff_prob, missed.playoff_prob) == (1, 0)

    assert shown.official is entered and shown.season_type == "postseason"
    assert len(shown.teams) == 12  # only the field
    if entered:
        assert [t.team.slug for t in shown.projected] == list(BRACKET.field)
        assert [(g.game_id, g.completed) for g in shown.games] == [(1, True), (2, False)]
    else:
        assert shown.games == []
