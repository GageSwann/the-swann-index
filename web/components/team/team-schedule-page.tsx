import Link from "next/link"
import { notFound } from "next/navigation"

import { boardRanks } from "@/components/board/board-ranks"
import { getRankings, getTeamGames } from "@/lib/api/queries"
import { teamDivision } from "@/lib/divisions"
import { cfb } from "@/lib/routes"

import { PageTeamLight } from "./page-team-light"
import { TeamHeader } from "./team-header"
import { TeamScheduleList } from "./team-schedule-list"

/**
 * A team's schedule page (#217): the team header, then this season's games. Ranks are
 * Résumé ranks (#159): the team's own division's as numbers, the other division's marked
 * "FCS" (Phase 12.6), as on the All schedule.
 */
export async function TeamSchedulePage({ slug }: { slug: string }) {
  const [data, fbs, fcs] = await Promise.all([
    getTeamGames(slug),
    getRankings({ type: "resume" }).catch(() => null),
    getRankings({ type: "resume", division: "fcs" }).catch(() => null),
  ])
  if (!data) notFound()
  const fcsTeam = teamDivision(data.team) === "fcs"
  const ranks = { ...boardRanks(fbs), ...boardRanks(fcs, !fcsTeam) }

  return (
    <div className="space-y-6">
      <PageTeamLight team={data.team} />
      <TeamHeader profile={data} />
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 className="text-2xl font-semibold font-stretch-condensed">{data.season} Schedule</h2>
        <Link
          href={cfb.team(slug)}
          className="text-sm text-muted-foreground underline decoration-muted-foreground underline-offset-4 hover:text-foreground hover:decoration-foreground"
        >
          Team page
        </Link>
      </div>
      {data.games.length === 0 ? (
        <p className="text-muted-foreground">No games on the schedule yet.</p>
      ) : (
        <TeamScheduleList team={data.team} games={data.games} ranks={ranks} />
      )}
    </div>
  )
}
