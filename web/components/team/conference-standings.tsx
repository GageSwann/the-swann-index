import Link from "next/link"
import { Fragment } from "react"

import { TeamLogo } from "@/components/team/team-logo"
import type { ConferenceStandings, StandingsRow, TeamRef } from "@/lib/api/types"
import { record } from "@/lib/format/numbers"
import { cfb } from "@/lib/routes"
import { cn } from "@/lib/utils"

import { ScrollToTeam } from "./scroll-to-team"

/**
 * The team's conference standings (owner, #221), in place of the schedule list: the place,
 * the team and its record with the conference record ("9-3 (9-0)"), ordered by conference
 * record with the conference's own tiebreakers (the API's `standings`). Conferences that
 * play in divisions (the Sun Belt, the SWAC) show each division under its name. The team's
 * own row is highlighted. On wide screens the list is held to the Next Game card's height
 * (#222) and sized for 12 rows (#226): 12 teams fill it exactly, fewer stretch, more scroll
 * at the same row height, opening with the team in the middle (#223, `scroll-to-team.tsx`).
 * Independents get the same box with a note in its middle (sections never hide, #90).
 */
export function ConferenceStandingsList({
  team,
  standings,
}: {
  team: TeamRef
  standings: ConferenceStandings | null | undefined
}) {
  const title = standings ? `${standings.conference} Standings` : "Conference Standings"
  return (
    <section aria-labelledby="standings-heading" className="flex h-full min-w-0 flex-col gap-2">
      <h2 id="standings-heading" className="text-lg font-semibold font-stretch-condensed">
        {title}
      </h2>
      {!standings ? (
        <p className="flex flex-1 items-center justify-center rounded-md border border-border bg-card p-4 text-center text-sm text-balance text-muted-foreground">
          {team.school} plays as an independent, outside any conference&apos;s standings.
        </p>
      ) : (
        <ScrollToTeam
          label={title}
          className="relative flex min-h-0 flex-1 flex-col divide-y divide-border overflow-y-auto rounded-md border border-border bg-card text-sm"
        >
          {standings.groups.map((group) => (
            <Fragment key={group.name ?? "all"}>
              {group.name && (
                <li
                  aria-hidden
                  className="bg-muted/50 px-2.5 py-1 text-xs font-semibold tracking-wide text-muted-foreground uppercase"
                >
                  {group.name}
                </li>
              )}
              {group.rows.map((row) => (
                <Row
                  key={row.team.id}
                  row={row}
                  me={row.team.id === team.id}
                  division={group.name}
                />
              ))}
            </Fragment>
          ))}
        </ScrollToTeam>
      )}
    </section>
  )
}

function Row({
  row,
  me,
  division,
}: {
  row: StandingsRow
  me: boolean
  division: string | null | undefined
}) {
  const overall = record(row.wins, row.losses, row.ties)
  const conference = record(row.conf_wins, row.conf_losses, row.conf_ties)
  return (
    <li className={cn("flex flex-[1_0_calc(100%/12)]", me && "bg-muted")}>
      <Link
        href={cfb.team(row.team.slug)}
        aria-current={me ? "page" : undefined}
        aria-label={`${row.place}${division ? ` in the ${division}` : ""}: ${row.team.school}, ${overall} overall, ${conference} in conference`}
        className="group grid w-full grid-cols-[1.75rem_1.5rem_minmax(0,1fr)_auto] items-center gap-2 px-2.5 py-1.5"
      >
        <span className="font-semibold tabular-nums">{row.place}</span>
        <TeamLogo team={row.team} size={20} />
        <span className={cn("truncate group-hover:underline", me && "font-semibold")}>
          {row.team.school}
        </span>
        <span className="text-muted-foreground tabular-nums">
          {overall} <span className="text-foreground">({conference})</span>
        </span>
      </Link>
    </li>
  )
}
