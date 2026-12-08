import type { BoardRanks } from "@/components/board/board-ranks"
import type { TeamSeasonGames } from "@/lib/api/types"

import { TeamScheduleList } from "./team-schedule-list"

/**
 * The team page's full schedule (owner, #223): under the standings, the Next Game card and
 * the rankings, across the page's whole width, a row per game from the team's side (the
 * old schedule page's list, #217). Ranks are Résumé ranks (#159): the team's own division's
 * as numbers, the other division's marked "FCS" (Phase 12.6).
 */
export function TeamScheduleSection({
  data,
  ranks,
}: {
  data: TeamSeasonGames | null
  ranks: BoardRanks
}) {
  return (
    <section
      id="schedule"
      aria-labelledby="schedule-heading"
      className="min-w-0 scroll-mt-6 space-y-2"
    >
      <h2 id="schedule-heading" className="text-lg font-semibold font-stretch-condensed">
        {data ? `${data.season} Schedule` : "Schedule"}
      </h2>
      {!data || data.games.length === 0 ? (
        <p className="rounded-md border border-border bg-card p-4 text-sm text-muted-foreground">
          No games on the schedule yet.
        </p>
      ) : (
        <TeamScheduleList team={data.team} games={data.games} ranks={ranks} />
      )}
    </section>
  )
}
