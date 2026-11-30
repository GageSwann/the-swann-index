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
from datetime import datetime


@dataclass(frozen=True)
class OfficialCfpBracket:
    announced: datetime  # UTC
    field: tuple[str, ...]  # team slugs by seed


CFP_BRACKETS: dict[int, OfficialCfpBracket] = {}
