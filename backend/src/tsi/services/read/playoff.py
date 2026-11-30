"""`/playoff`: playoff odds and a projected bracket from the latest stored season sim.

Odds come from the nightly simulation: the College Football Playoff for FBS teams
(decision #100), the 24-team FCS bracket for FCS teams (#125). Fair futures odds are the
same chances as American odds without vig (doc 05 §7). None when the latest run has no
playoff odds for that division. Once a field is set, its bracket is the official one,
with the real games' scores and TSI's win chances (FCS #157, CFP #213).
"""

from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy.orm import Session

from tsi.book.odds import american_from_prob
from tsi.db.queries.runs import run_and_baseline, run_params
from tsi.db.queries.sim import StoredSim, stored_sims
from tsi.db.queries.team_info import Record, TeamRef, records, stored_ratings, team_refs
from tsi.divisions import FCS, RATED_DIVISION
from tsi.services.read.bracket_rounds import BracketRound, cfp_rounds, fcs_rounds
from tsi.services.read.playoff_bracket import (
    PlayoffGameView,
    official_field_ids,
    playoff_games,
)
from tsi.sim.cfp_format import FORMAT_2026, CfpFormat
from tsi.sim.fcs_format import FCS_FORMAT_2026, FcsFormat
from tsi.sim.projected_field import OddsRow, projected_fcs_field, projected_field

LISTED = 0.01  # teams below this chance of making the field are left off the table
PRICED = (0.001, 0.999)  # fair odds only between these chances (beyond: "—")


@dataclass(frozen=True)
class FairOdds:
    """American odds without vig; None when the chance is too close to 0 or 1 to price."""

    playoff: int | None
    conference: int | None
    title: int | None


@dataclass(frozen=True)
class PlayoffTeam:
    team: TeamRef
    wins: int
    losses: int
    rank_resume: int | None  # today's Résumé rank (the committee stand-in)
    playoff_prob: float
    bye_prob: float
    seed_dist: list[float]  # P(seed = 1..12) for the CFP; P(seed = 1..16) for FCS
    quarterfinal_prob: float
    semifinal_prob: float
    final_prob: float
    champion_prob: float
    conference_title_prob: float | None  # None: no conference champion (independents)
    fair_odds: FairOdds


@dataclass(frozen=True)
class Playoff:
    season: int
    season_type: str  # of `week`: "postseason" once bowl season starts
    week: int
    as_of: datetime
    sims: int | None
    division: str  # fbs (the CFP) / fcs (the FCS playoff)
    field_size: int
    seeds: int  # seeded teams (12 CFP, 16 FCS); the rest are placed by rank
    byes: int  # seeds that skip the first round
    rounds: list[BracketRound]  # the bracket, first round first
    projected: list[PlayoffTeam]  # one representative field (or the official one), seed 1 first
    teams: list[PlayoffTeam]  # every team in the division with a 1%+ chance, likeliest first
    official: bool = False  # `projected` is the real field, in bracket position order (#157)
    games: list[PlayoffGameView] = field(default_factory=list)  # the real playoff games


def playoff(
    session: Session,
    season: int,
    division: str = RATED_DIVISION,
    fmt: CfpFormat = FORMAT_2026,
    fcs_fmt: FcsFormat = FCS_FORMAT_2026,
    now: datetime | None = None,  # for the real games' shown forecasts (official bracket)
) -> Playoff | None:
    run, _ = run_and_baseline(session, season)
    if run is None:
        return None
    sims = {t: s for t, s in stored_sims(session, run.id).items() if s.playoff_prob is not None}
    refs = team_refs(session, season, sims)
    sims = {t: s for t, s in sims.items() if refs[t].division == division}
    if not sims:
        return None
    rec = records(session, season, run.run_at)
    resume_rank = {
        r.team_id: r.rank_resume
        for r in stored_ratings(session, [run.id], basis="season").get(run.id, [])
    }
    rows = {t: _team(refs[t], rec.get(t, Record()), resume_rank.get(t), s) for t, s in sims.items()}
    odds_rows = [
        OddsRow(
            t,
            refs[t].slug,
            refs[t].conference,
            s.playoff_prob,
            s.conference_title_prob,
            s.seed_dist or [],
        )  # fmt: skip
        for t, s in sims.items()
    ]
    fcs = division == FCS
    params = run_params(session, run.id).get("sim", {})
    field_set = params.get("fcs_field" if fcs else "cfp_field")
    official = _official(session, season, division, rows) if field_set else None
    if official is not None:
        projected = official
    else:
        picked = projected_fcs_field(odds_rows, fcs_fmt) if fcs else projected_field(odds_rows, fmt)
        projected = [rows[r.team_id] for r in picked]
    return Playoff(
        season=run.season,
        season_type=run.season_type,
        week=run.week,
        as_of=run.run_at,
        sims=params.get("sims"),
        division=division,
        field_size=fcs_fmt.field_size if fcs else fmt.field_size,
        seeds=fcs_fmt.seeds if fcs else fmt.field_size,
        byes=fcs_fmt.byes if fcs else fmt.byes,
        rounds=fcs_rounds(fcs_fmt) if fcs else cfp_rounds(fmt),
        projected=projected,
        teams=sorted(
            (row for row in rows.values() if row.playoff_prob >= LISTED),
            key=lambda r: (-r.playoff_prob, -r.champion_prob, r.team.school),
        ),
        official=official is not None,
        games=playoff_games(session, season, division, now or run.run_at) if official else [],
    )


def _official(
    session: Session, season: int, division: str, rows: dict[int, "PlayoffTeam"]
) -> list["PlayoffTeam"] | None:
    """The official field in bracket order, if every team in it has stored odds."""
    ids = official_field_ids(session, season, division)
    if ids is None or any(t not in rows for t in ids):
        return None
    return [rows[t] for t in ids]


def _team(team: TeamRef, rec: Record, rank: int | None, s: StoredSim) -> PlayoffTeam:
    return PlayoffTeam(
        team=team,
        wins=rec.wins,
        losses=rec.losses,
        rank_resume=rank,
        playoff_prob=s.playoff_prob or 0.0,
        bye_prob=s.bye_prob or 0.0,
        seed_dist=s.seed_dist or [],
        quarterfinal_prob=s.quarterfinal_prob or 0.0,
        semifinal_prob=s.semifinal_prob or 0.0,
        final_prob=s.final_prob or 0.0,
        champion_prob=s.champion_prob or 0.0,
        conference_title_prob=s.conference_title_prob,
        fair_odds=FairOdds(
            playoff=_fair(s.playoff_prob),
            conference=_fair(s.conference_title_prob),
            title=_fair(s.champion_prob),
        ),
    )


def _fair(p: float | None) -> int | None:
    if p is None or not PRICED[0] <= p <= PRICED[1]:
        return None
    return american_from_prob(p)
