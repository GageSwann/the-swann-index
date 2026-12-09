import Link from "next/link"

import { CardHeading } from "@/components/home/game-of-week"
import type { PlayoffNext, TeamRecord, TeamRef } from "@/lib/api/types"
import { record } from "@/lib/format/numbers"
import { formatShortDay } from "@/lib/format/time"
import { cfb } from "@/lib/routes"
import { cn } from "@/lib/utils"

import { NeutralTag } from "./site-mark"
import { TeamLogo } from "./team-logo"

type Entry = PlayoffNext["candidates"][number]

/**
 * A playoff team's next round before CFBD lists the game (owner, #227): a bye team, or a
 * winner waiting on another game. In the Next Game card's frame: the round (and the CFP
 * quarterfinal's bowl), "Date to be announced", the team with its seed, and the opponent
 * or the teams that can still get there, side by side, with the deciding game's link. No
 * prediction until the game is on the schedule (the next nightly run publishes it).
 */
export function PlayoffNextCard({
  team,
  rec,
  conf,
  next,
  neutral,
  link,
}: {
  team: TeamRef
  rec: TeamRecord
  conf: TeamRecord | null | undefined
  next: PlayoffNext
  neutral: boolean // the CFP's rounds are at neutral sites; the FCS's at the higher seed
  link?: { href: string; label: string }
}) {
  const deciding = next.deciding_game
  return (
    <section aria-labelledby="next-game" className="flex h-full min-w-0 flex-col gap-2">
      <CardHeading id="next-game" title="Next Game" link={link} />
      <div className="flex flex-1 flex-col justify-between gap-5 rounded-md border border-border bg-card p-5">
        <div className="space-y-0.5">
          <div className="flex items-baseline justify-between gap-3">
            <p className="min-w-0 text-sm font-semibold text-foreground">
              {next.title}
              {next.site && (
                <span className="font-normal text-muted-foreground"> · {next.site}</span>
              )}
            </p>
            <span className="shrink-0 rounded-full border border-border px-2.5 py-0.5 text-xs font-medium">
              Upcoming
            </span>
          </div>
          <p className="text-sm text-muted-foreground">Date to be announced</p>
        </div>

        <div
          className={cn(
            "grid gap-x-4",
            // Two teams side by side need more than half a phone's card: that side keeps
            // its width and the team across from it takes the rest (#230).
            !next.opponent && next.candidates.length === 2
              ? "grid-cols-[minmax(max-content,1fr)_auto_minmax(0,1fr)]"
              : "grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)]",
          )}
        >
          {next.opponent ? (
            <Side entry={next.opponent} />
          ) : (
            <Candidates entries={next.candidates} deciding={deciding} />
          )}
          <span className="self-center text-sm text-muted-foreground">
            {neutral ? <NeutralTag /> : "vs"}
          </span>
          <Side
            entry={{ team, seed: next.seed ?? null }}
            line={`${record(rec.wins, rec.losses, rec.ties)}${conf ? ` (${record(conf.wins, conf.losses, conf.ties)})` : ""}`}
            alignEnd
          />
        </div>

        <p className="border-t border-border pt-4 text-sm text-muted-foreground">
          {next.opponent
            ? "TSI publishes its prediction once the game is on the schedule."
            : "TSI publishes its prediction once the matchup is set."}
        </p>
      </div>
    </section>
  )
}

/**
 * The teams that can still reach this game, side by side with "or" between (owner's pick
 * of four layouts, #229), at the size of the team across from them (#230): logo, then seed
 * and abbreviation, each linked to its team, and
 * under them the deciding game's day linked to its game center. Wraps past two.
 */
function Candidates({
  entries,
  deciding,
}: {
  entries: Entry[]
  deciding: PlayoffNext["deciding_game"]
}) {
  return (
    <div className="flex min-w-0 flex-col items-start gap-2">
      <ul className="flex flex-wrap items-start gap-x-3 gap-y-2">
        {entries.map((c, i) => (
          <li key={c.team.id} className="flex items-start gap-3">
            {i > 0 && (
              <span className="mt-3.5 text-sm text-muted-foreground" aria-hidden>
                or
              </span>
            )}
            <Link
              href={cfb.team(c.team.slug)}
              aria-label={c.team.school}
              className="group flex flex-col items-center gap-2"
            >
              <TeamLogo team={c.team} size={48} />
              <span className="text-2xl leading-tight font-bold whitespace-nowrap font-stretch-condensed group-hover:underline">
                <Seed seed={c.seed} />
                {c.team.abbreviation ?? c.team.school}
              </span>
            </Link>
          </li>
        ))}
      </ul>
      <span className="text-sm text-muted-foreground">
        {deciding ? (
          <Link
            href={cfb.game(deciding.id)}
            className="underline decoration-muted-foreground underline-offset-4 hover:text-foreground hover:decoration-foreground"
          >
            Winner · {formatShortDay(deciding.start_time)}
          </Link>
        ) : (
          "Winner advances"
        )}
      </span>
    </div>
  )
}

/**
 * "(1) " before a seeded team's name, the bracket's way, like "#19 " before a ranked team on
 * the game cards (owner, #230; an unseeded FCS team has none).
 */
function Seed({ seed }: { seed: number | null | undefined }) {
  if (seed == null) return null
  return <span className="text-muted-foreground tabular-nums">({seed}) </span>
}

function Side({
  entry,
  line,
  alignEnd = false,
}: {
  entry: Entry
  line?: string
  alignEnd?: boolean
}) {
  return (
    <div
      className={cn(
        "flex min-w-0 flex-col gap-2",
        alignEnd ? "items-end text-right" : "items-start",
      )}
    >
      <Link
        href={cfb.team(entry.team.slug)}
        className={cn("group flex min-w-0 flex-col gap-2", alignEnd ? "items-end" : "items-start")}
      >
        <TeamLogo team={entry.team} size={48} />
        <span className="max-w-full text-2xl leading-tight font-bold text-balance font-stretch-condensed group-hover:underline">
          <Seed seed={entry.seed} />
          {entry.team.school}
        </span>
      </Link>
      {line && <span className="text-sm text-muted-foreground">{line}</span>}
    </div>
  )
}
