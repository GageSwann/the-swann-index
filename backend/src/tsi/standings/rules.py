"""Each conference's tiebreaker ladder (#221), from its 2026 policy where we have the text.

Read on 2026-12-08: the Big Ten's (bigten.org, Nov 10, 2026), the Pac-12's (pac-12.com,
Sep 3, 2026), the Big 12's two-team steps (big12sports.com; its three-team steps follow
cfb.app's summary), the ACC's policy as amended July 1, 2026 (its PDF) and the SEC's
official tiebreakers (its PDF). Every other conference, FBS and FCS, uses `SHARED`: the
same shape as those (head-to-head, common opponents, common opponents in order of finish,
opponents' conference win %, then a rating). Outside data is stood in for by TSI's
numbers (`ladder.py`): SportSource's rating score and the SEC's capped scoring margin by
TSI's season rating, the ACC's Team Success Ranking by TSI's Résumé, the Pac-12's CFP
ranking by TSI's season rating, the Mountain West's composite of computer rankings by the
mean of TSI's Power and Résumé ranks (its rule as reported when it decided the 2026 tie).
"""

from tsi.standings.ladder import Ladder, Step

H2H, COMMON, PLACED, OPPONENTS = Step.HEAD_TO_HEAD, Step.COMMON, Step.PLACED, Step.OPPONENTS

SHARED = Ladder(
    two=(H2H, COMMON, PLACED, OPPONENTS, Step.RATING),
    many=(H2H, COMMON, PLACED, OPPONENTS, Step.RATING),
)

LADDERS: dict[str, Ladder] = {
    # Big Ten: 3+ without a round robin, only a team that beat all the others moves (no
    # "lost to all" rule); then SportSource's Team Rating Score, then a draw.
    "Big Ten": Ladder(two=SHARED.two, many=SHARED.many, lost_to_all=False),
    # SEC: A head-to-head (beat all / lost to all without a round robin), B common
    # opponents, C highest-placed common opponent onward, D opponents' cumulative
    # conference win %, E capped scoring margin (SportSource), F draw.
    "SEC": SHARED,
    # Big 12: the same, plus E total wins in a 12-game season before SportSource.
    "Big 12": Ladder(
        two=(H2H, COMMON, PLACED, OPPONENTS, Step.TOTAL_WINS, Step.RATING),
        many=(H2H, COMMON, PLACED, OPPONENTS, Step.TOTAL_WINS, Step.RATING),
    ),
    # ACC (2026): head-to-head, then SportSource's Team Success Ranking, then a draw.
    "ACC": Ladder(two=(H2H, Step.RESUME), many=(H2H, Step.RESUME)),
    # Mountain West (2026, as applied Nov 29): when head-to-head leaves a tie, the composite
    # of four computer rankings (SP+, ESPN SOR, KPI, SportSource) decides.
    "Mountain West": Ladder(two=(H2H, Step.COMPOSITE), many=(H2H, Step.COMPOSITE)),
    # Pac-12: two teams go to the highest-placed common opponent before all common
    # opponents, then the CFP ranking, then SportSource; 3+ use head-to-head only in a
    # full round robin, then common opponents, placed, opponents' win %, SportSource.
    "Pac-12": Ladder(
        two=(H2H, PLACED, COMMON, Step.RATING),
        many=(H2H, COMMON, PLACED, OPPONENTS, Step.RATING),
        round_robin_only=True,
    ),
}


def ladder_for(conference: str) -> Ladder:
    return LADDERS.get(conference, SHARED)
