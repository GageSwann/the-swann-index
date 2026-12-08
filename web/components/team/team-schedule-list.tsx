"use client"

import Link from "next/link"

import { type BoardRanks, shownRank } from "@/components/board/board-ranks"
import { PhaseLabel, useGamePhase } from "@/components/game/game-phase"
import type { TeamGame, TeamRef } from "@/lib/api/types"
import { chance, points } from "@/lib/format/numbers"
import { teamSpread, totalLine, tsiSpread, tsiTotal } from "@/lib/format/odds"
import { formatKickoff, formatShortDay } from "@/lib/format/time"
import { cfb } from "@/lib/routes"
import { cn } from "@/lib/utils"

import { weekName } from "./team-schedule-label"
import { SiteMark } from "./site-mark"
import { TeamLogo } from "./team-logo"

/**
 * A team's season as one list (#217): a row per game from the team's side, like a
 * season schedule. The date and week, the opponent ("vs", "at" or N, #207) with the game's
 * name, the result or TSI's projected score, TSI's win chance, then TSI's spread and total
 * next to Vegas's. Every row opens the game center.
 */
export function TeamScheduleList({
  team,
  games,
  ranks,
}: {
  team: TeamRef
  games: TeamGame[]
  ranks: BoardRanks
}) {
  return (
    <div className="overflow-hidden rounded-md border border-border bg-card">
      <div className="grid grid-cols-[7rem_minmax(0,1fr)_8rem_4rem_8.5rem_8.5rem] gap-3 border-b border-border px-4 py-2 text-xs text-muted-foreground max-lg:hidden">
        <span>Date</span>
        <span>Opponent</span>
        <span className="text-right">Score</span>
        <span className="text-right">Win</span>
        <span className="text-right">TSI line</span>
        <span className="text-right">Vegas</span>
      </div>
      <ol className="divide-y divide-border">
        {games.map((g) => (
          <Row key={g.game.id} team={team} entry={g} ranks={ranks} />
        ))}
      </ol>
    </div>
  )
}

/** Under a season-sim forecast (#144): where the numbers come from, and when the real one comes. */
const FORECAST_NOTE =
  "Season forecast. TSI publishes its prediction, with lines, with the next nightly run."

function Row({ team, entry, ranks }: { team: TeamRef; entry: TeamGame; ranks: BoardRanks }) {
  const { game, forecast } = entry
  const home = game.home.id === team.id
  const opponent = home ? game.away : game.home
  const p = game.prediction
  const m = game.market
  const r = game.result
  const final = r?.final === true
  const phase = useGamePhase({
    kickoff: game.kickoff,
    tbd: game.kickoff_tbd,
    final,
    locked: p?.locked,
  })
  const underway = phase === "live" || phase === "pending"
  const fc = !p && !final && !underway ? forecast : null
  const side = <T,>(h: T, a: T) => (home ? h : a)
  const proj = p
    ? side([p.proj_home, p.proj_away], [p.proj_away, p.proj_home])
    : fc
      ? side([fc.proj_home, fc.proj_away], [fc.proj_away, fc.proj_home])
      : null
  const prob = p
    ? side(p.home_win_prob, 1 - p.home_win_prob)
    : fc
      ? side(fc.home_win_prob, 1 - fc.home_win_prob)
      : null
  const ours = final && r ? side(r.home_points, r.away_points) : null
  const theirs = final && r ? side(r.away_points, r.home_points) : null
  const outcome =
    ours == null || theirs == null ? null : ours > theirs ? "W" : ours < theirs ? "L" : "T"
  const site = game.neutral ? "neutral" : home ? "home" : "away"
  const rank = shownRank(ranks[opponent.id])
  const when = game.kickoff ? formatShortDay(game.kickoff) : "TBA"

  const score = outcome ? (
    <span className="tabular-nums">
      <span
        className={cn(
          "font-semibold",
          outcome === "W" ? "text-up" : outcome === "L" ? "text-down" : "",
        )}
      >
        {outcome}
      </span>{" "}
      {ours}–{theirs}
    </span>
  ) : underway ? (
    <span className="font-medium">
      <PhaseLabel phase={phase} />
    </span>
  ) : proj ? (
    <span
      className="text-muted-foreground tabular-nums"
      title={fc ? FORECAST_NOTE : "TSI's projected score"}
    >
      {points(proj[0])}–{points(proj[1])}
      {fc && <span aria-hidden>*</span>}
    </span>
  ) : (
    <span className="text-muted-foreground">–</span>
  )
  const tsi = p ? `${tsiSpread(side(p.spread, -p.spread))}, ${tsiTotal(p.total)}` : "–"
  const vegas =
    m?.spread != null
      ? `${teamSpread(side(m.spread, -m.spread))}${m.total != null ? `, ${totalLine(m.total)}` : ""}`
      : "–"

  return (
    <li>
      <Link
        href={cfb.game(game.id)}
        className="group grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 gap-y-1 px-4 py-3 hover:bg-muted lg:grid-cols-[7rem_minmax(0,1fr)_8rem_4rem_8.5rem_8.5rem] lg:gap-y-0"
      >
        {/* Date and week: its own column on wide screens, the row's first line on phones. */}
        <span className="text-xs text-muted-foreground max-lg:col-span-2 lg:text-sm">
          <span className="lg:block">{when}</span>
          <span className="lg:hidden">, {formatKickoff(game.kickoff, game.kickoff_tbd)} · </span>
          <span className="lg:block lg:text-xs">{weekName(entry)}</span>
        </span>
        <span className="flex min-w-0 items-center gap-2">
          <SiteMark site={site} />
          <TeamLogo team={opponent} size={28} />
          <span className="min-w-0">
            <span className="block truncate font-medium group-hover:underline">
              {rank && (
                <span className="mr-1 text-xs font-normal text-muted-foreground tabular-nums">
                  {rank.fcs ? `FCS ${rank.rank}` : `#${rank.rank}`}
                </span>
              )}
              {opponent.school}
            </span>
            {entry.title && (
              <span className="block truncate text-xs text-muted-foreground">{entry.title}</span>
            )}
          </span>
        </span>
        <span className="text-right">{score}</span>
        <span className="text-right text-muted-foreground tabular-nums max-lg:hidden">
          {prob == null ? "–" : chance(prob)}
        </span>
        <span className="text-right tabular-nums max-lg:hidden">{tsi}</span>
        <span className="text-right tabular-nums max-lg:hidden">{vegas}</span>
        {/* Phones: the lines on one small line under the opponent. */}
        <span className="col-span-2 text-xs text-muted-foreground tabular-nums lg:hidden">
          {prob != null && !final && <>Win {chance(prob)} · </>}
          {fc ? "Season forecast" : `TSI ${tsi}`} · Vegas {vegas}
        </span>
      </Link>
    </li>
  )
}
