"""A playoff team's next round before CFBD lists it (#227): the team pages' Next Game card.

CFBD lists a playoff game only once both teams are known, so a bye team (the CFP's top
four, the FCS's top eight) or a winner waiting on another game shows its last game as
final although it plays again. The official bracket (`sim/cfp_brackets.py`,
`sim/fcs_brackets.py`) says what comes next: the round, and the opponent or the teams
whose game decides it.
"""

from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy.orm import Session

from tsi.db.queries.playoff_games import PlayoffGame, cfp_schedule, fcs_playoff_schedule
from tsi.db.queries.team_info import Record, TeamRef, team_refs
from tsi.divisions import FCS
from tsi.services.read.bracket_rounds import BracketRound, cfp_rounds, fcs_rounds
from tsi.services.read.game_card import team_records
from tsi.services.read.playoff_bracket import official_field_ids
from tsi.sim.cfp_brackets import CFP_BRACKETS
from tsi.sim.cfp_format import FORMAT_2026
from tsi.sim.fcs_brackets import FCS_BRACKETS
from tsi.sim.fcs_format import FCS_FORMAT_2026
from tsi.sim.playoff_path import Played, Slot, next_round

CFP_ROUNDS = ("First Round", "Quarterfinal", "Semifinal", "National Championship")
FCS_ROUNDS = ("First Round", "Second Round", "Quarterfinal", "Semifinal", "Championship")


@dataclass(frozen=True)
class PlayoffEntry:
    team: TeamRef
    seed: int | None  # None: an unseeded FCS team
    # Records as of now, like the game cards' (#231); None for an independent's conference.
    record: Record = field(default_factory=Record)
    conf_record: Record | None = None


@dataclass(frozen=True)
class DecidingGame:
    """The scheduled game whose winner is the opponent."""

    id: int
    start_time: datetime


@dataclass(frozen=True)
class PlayoffNext:
    title: str  # "College Football Playoff Quarterfinal", "FCS Playoffs Semifinal"
    site: str | None  # "Peach Bowl" for a CFP quarterfinal, when entered
    seed: int | None  # the team's own
    opponent: PlayoffEntry | None  # once decided (CFBD lists the game soon after)
    candidates: list[PlayoffEntry]  # until then: every team that can still get there
    deciding_game: DecidingGame | None  # the scheduled game between two candidates


def playoff_next(session: Session, season: int, team: TeamRef, now: datetime) -> PlayoffNext | None:
    """The team's next playoff round if it is in this season's official bracket and still
    alive; None otherwise. Reads nothing for a team outside the bracket."""
    fcs = team.division == FCS
    if fcs:
        bracket = FCS_BRACKETS.get(season)
        rounds, names, prefix = fcs_rounds(FCS_FORMAT_2026), FCS_ROUNDS, "FCS Playoffs"
        seeds = FCS_FORMAT_2026.seeds
    else:
        bracket = CFP_BRACKETS.get(season)
        if bracket is not None and bracket.announced > now:
            bracket = None
        rounds, names, prefix = cfp_rounds(FORMAT_2026), CFP_ROUNDS, "College Football Playoff"
        seeds = FORMAT_2026.field_size
    if bracket is None or team.slug not in bracket.field:
        return None
    seeded = official_field_ids(session, season, FCS if fcs else "fbs")
    if seeded is None:
        return None
    schedule = (fcs_playoff_schedule if fcs else cfp_schedule)(session, season)
    played = [Played(g.home_id, g.away_id, g.winner) for g in schedule]
    nxt = next_round(_slots(rounds), seeded, played, team.id)
    if nxt is None or _scheduled(schedule, team.id, nxt.opponent):
        return None
    refs = team_refs(session, season, nxt.candidates)
    recs = team_records(session, season, now, nxt.candidates)

    def entry(team_id: int) -> PlayoffEntry:
        position = seeded.index(team_id) + 1
        ref = refs[team_id]
        return PlayoffEntry(
            ref,
            position if position <= seeds else None,
            recs.overall_of(ref),
            recs.conference_of(ref),
        )

    bowls = getattr(bracket, "quarterfinal_bowls", ())
    site = bowls[nxt.game_index] if not fcs and nxt.round_index == 1 and bowls else None
    deciding = None
    if nxt.opponent is None and len(nxt.candidates) == 2:
        pair = set(nxt.candidates)
        game = next((g for g in schedule if {g.home_id, g.away_id} == pair), None)
        if game is not None and not game.completed:
            deciding = DecidingGame(game.id, game.start_time)
    position = seeded.index(team.id) + 1
    return PlayoffNext(
        title=f"{prefix} {names[nxt.round_index]}",
        site=site,
        seed=position if position <= seeds else None,
        opponent=entry(nxt.opponent) if nxt.opponent is not None else None,
        candidates=[entry(t) for t in nxt.candidates] if nxt.opponent is None else [],
        deciding_game=deciding,
    )


def _slots(rounds: list[BracketRound]) -> list[list[list[Slot]]]:
    return [[[Slot(s.seed, s.game) for s in game] for game in r.games] for r in rounds]


def _scheduled(schedule: list[PlayoffGame], team_id: int, opponent: int | None) -> bool:
    """CFBD already lists the next game (the team's next-game card shows it)."""
    if opponent is None:
        return False
    return any({g.home_id, g.away_id} == {team_id, opponent} for g in schedule)
