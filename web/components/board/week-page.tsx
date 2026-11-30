import { notFound } from "next/navigation"

import { PageHeading } from "@/components/layout/page-heading"
import { DivisionNav } from "@/components/ui/division-nav"
import { getMeta, getRankings, getWeekGames } from "@/lib/api/queries"
import { DIVISION_NAME, type DivisionView } from "@/lib/divisions"
import { cfb } from "@/lib/routes"
import {
  apiWeek,
  currentScheduleWeek,
  type ScheduleWeek,
  scheduleWeekName,
} from "@/lib/schedule-week"

import { boardRanks } from "./board-ranks"
import { BoardView } from "./board-view"
import { WeekNav } from "./week-nav"

/**
 * One week's matchup board for a division (decision #113): every game with a team of that
 * division ("all": FBS or FCS). Card ranks are each team's own division's: in "all", FBS
 * ranks as numbers and FCS ranks marked "FCS" (Phase 12.6). "bowls": every bowl and playoff
 * game on one page (#212).
 */
export async function WeekPage({
  season,
  week,
  division,
}: {
  season: number
  week: ScheduleWeek | null // null: not a week
  division: DivisionView
}) {
  if (!Number.isInteger(season) || week === null) notFound()

  const [board, rankings, fcsRankings, meta] = await Promise.all([
    getWeekGames(season, ...apiWeek(week), division),
    getRankings({
      season,
      type: "resume", // the board shows Résumé ranks (owner, #159)
      division: division === "fcs" ? "fcs" : "fbs",
    }).catch(() => null),
    // The All view marks FCS teams' own Top 25 ranks too (Phase 12.6).
    division === "all"
      ? getRankings({ season, type: "resume", division: "fcs" }).catch(() => null)
      : Promise.resolve(null),
    getMeta(),
  ])
  const ranks = { ...boardRanks(rankings), ...boardRanks(fcsRankings, true) }
  const isCurrent = meta.season === season && currentScheduleWeek(meta) === week
  // The API names the current season's last week; others ran to 15 or 16.
  const lastWeek = (season === meta.season && meta.last_regular_week) || 16
  const bowls = week === "bowls"
  const teams = division === "all" ? "an FBS or FCS team" : `an ${DIVISION_NAME[division]} team`

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <PageHeading title={`${scheduleWeekName(week)}, ${season}`} phoneHidden>
          {isCurrent && !bowls ? "This week's games. " : ""}TSI&apos;s projected score and win
          probability for every {bowls ? "bowl and playoff game" : "game"} with {teams}, next to the
          betting market.
        </PageHeading>
        <div className="mb-6 flex w-full flex-wrap items-center justify-between gap-3 sm:w-auto sm:justify-start">
          <DivisionNav
            current={division}
            label="Games shown"
            hrefs={{
              fbs: cfb.schedule(season, week),
              fcs: cfb.schedule(season, week, "fcs"),
              all: cfb.schedule(season, week, "all"),
            }}
          />
          <WeekNav season={season} week={week} lastWeek={lastWeek} division={division} />
        </div>
      </div>
      {board.games.length === 0 ? (
        <p className="text-muted-foreground">
          {bowls
            ? `Bowl and playoff games with ${teams} appear here once they’re announced.`
            : `No games with ${teams} are scheduled for week ${week}.`}
        </p>
      ) : (
        <BoardView games={board.games} ranks={ranks} />
      )}
    </>
  )
}
