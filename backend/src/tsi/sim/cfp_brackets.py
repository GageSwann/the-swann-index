"""The official College Football Playoff brackets, entered by hand once announced (#213).

The committee announces the field and seeds on selection Sunday (2026: Dec 6); CFBD lists
the games but no seeds. To enter a season: the 12 site slugs by seed, 1 first (the bracket
itself is in `sim/cfp_format.py`), and the announcement time in UTC, e.g.

    2026: OfficialCfpBracket(
        announced=datetime(2026, 12, 6, 17, tzinfo=UTC),
        field=("seed-1-slug", "seed-2-slug", ..., "seed-12-slug"),
    ),

Push it before the next nightly run. The run ignores (and logs) a bracket with an unknown
team or one that contradicts the first-round games CFBD lists, and one dated later than
the run, so a replay of an earlier day never sees the field.
"""

from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass(frozen=True)
class OfficialCfpBracket:
    announced: datetime  # UTC
    field: tuple[str, ...]  # team slugs by seed
    # Where each quarterfinal is played, in `cfp_format` order (seeds 1-4's games), for the
    # bye teams' next-game cards (#227); optional.
    quarterfinal_bowls: tuple[str, ...] = ()


CFP_BRACKETS: dict[int, OfficialCfpBracket] = {
    # Announced Sunday, Dec 6, 2026 (selection show, noon ET). First round: 12 Boise State
    # at 5 Texas, 11 Iowa at 6 Tennessee, 10 Texas Tech at 7 Miami, 9 Indiana at 8 BYU.
    # Quarterfinals: 1 Georgia v 8/9 (Peach), 2 Utah v 7/10 (Fiesta), 3 Notre Dame v 6/11
    # (Cotton), 4 Wake Forest v 5/12 (Rose), as in `cfp_format.FORMAT_2026`.
    2026: OfficialCfpBracket(
        announced=datetime(2026, 12, 6, 17, tzinfo=UTC),
        field=(
            "georgia",
            "utah",
            "notre-dame",
            "wake-forest",
            "texas",
            "tennessee",
            "miami",
            "byu",
            "indiana",
            "texas-tech",
            "iowa",
            "boise-state",
        ),
        # NBC Sports' and Yahoo Sports' brackets (#220): 1 v 8/9, 2 v 7/10, 3 v 6/11, 4 v 5/12.
        quarterfinal_bowls=("Peach Bowl", "Fiesta Bowl", "Cotton Bowl", "Rose Bowl"),
    ),
}
