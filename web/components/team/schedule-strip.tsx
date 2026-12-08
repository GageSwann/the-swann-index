import Link from "next/link"

import type { GameOdds } from "@/lib/api/schedule-odds"
import type { ScheduleGame } from "@/lib/api/types"
import { chance } from "@/lib/format/numbers"
import { formatMonthDay } from "@/lib/format/time"
import { cfb } from "@/lib/routes"
import { cn } from "@/lib/utils"

import { ScrollToRecent } from "./scroll-to-recent"
import { SiteMark } from "./site-mark"
import { TeamLogo } from "./team-logo"

/**
 * The season's schedule as a sideways strip of game tiles under the team header (owner,
 * #222): any length fits, so basketball's and baseball's long seasons work the same way.
 * The strip opens with the most recent finished game at the left edge and the next games to
 * its right; older games scroll in from the left. Once the season is over it opens at the
 * end. Each tile: date, where ("vs", "at", "N", #207), the opponent with its Résumé rank in
 * the Top 25 (#202), then the result (W in the up color, L in the down color) or TSI's win
 * chance before it. The next game is highlighted; every tile opens the game center.
 */
export function ScheduleStrip({
  slug,
  schedule,
  odds,
  nextId,
  ranks,
}: {
  slug: string
  schedule: ScheduleGame[]
  odds: Map<number, GameOdds>
  nextId: number | null // the Next Game card's game
  ranks: Map<number, number> // opponent id -> current Résumé rank in the team's division
}) {
  const recent = schedule.findLastIndex((g) => g.outcome != null)
  return (
    <section aria-labelledby="schedule-heading" className="min-w-0 space-y-2">
      <div className="flex items-baseline justify-between gap-3">
        <h2 id="schedule-heading" className="text-lg font-semibold font-stretch-condensed">
          Schedule
        </h2>
        <Link
          href={cfb.teamSchedule(slug)}
          className="text-sm text-muted-foreground underline decoration-muted-foreground underline-offset-4 hover:text-foreground hover:decoration-foreground"
        >
          Full Schedule
        </Link>
      </div>
      {schedule.length === 0 ? (
        <p className="rounded-md border border-border bg-card p-4 text-sm text-muted-foreground">
          No games on the schedule yet.
        </p>
      ) : (
        <ScrollToRecent className="relative flex gap-2 overflow-x-auto pb-2">
          {schedule.map((g, i) => (
            <Tile
              key={g.game_id}
              game={g}
              odds={odds.get(g.game_id)}
              rank={ranks.get(g.opponent.id) ?? null}
              next={g.game_id === nextId}
              recent={i === recent}
            />
          ))}
        </ScrollToRecent>
      )}
    </section>
  )
}

function Tile({
  game,
  odds,
  rank,
  next,
  recent,
}: {
  game: ScheduleGame
  odds: GameOdds | undefined
  rank: number | null
  next: boolean
  recent: boolean
}) {
  return (
    <li className="shrink-0" data-recent={recent || undefined}>
      <Link
        href={cfb.game(game.game_id)}
        aria-current={next ? "true" : undefined}
        className={cn(
          "group flex w-32 flex-col gap-1 rounded-md border border-border bg-card px-2.5 py-2 text-sm hover:border-foreground",
          next && "bg-muted",
        )}
      >
        <span className="text-xs text-muted-foreground tabular-nums">
          {game.kickoff ? formatMonthDay(game.kickoff) : `Wk ${game.week}`}
        </span>
        <span className="flex items-center gap-1.5">
          <SiteMark site={game.site} />
          <TeamLogo team={game.opponent} size={22} />
        </span>
        <span className="truncate group-hover:underline">
          {rank != null && rank <= 25 && (
            <span className="text-xs text-muted-foreground tabular-nums">#{rank} </span>
          )}
          {game.opponent.school}
        </span>
        <Outcome game={game} odds={odds} />
      </Link>
    </li>
  )
}

/** "W 35–14" once final; before that TSI's win chance ("62%"), or a dash without one. */
function Outcome({ game, odds }: { game: ScheduleGame; odds: GameOdds | undefined }) {
  if (game.outcome && game.team_points != null && game.opponent_points != null) {
    return (
      <span className="tabular-nums">
        <span
          className={cn(
            "font-semibold",
            game.outcome === "W" ? "text-up" : game.outcome === "L" ? "text-down" : "",
          )}
        >
          {game.outcome}
        </span>{" "}
        <span className="text-muted-foreground">
          {game.team_points}–{game.opponent_points}
        </span>
      </span>
    )
  }
  return (
    <span className="text-muted-foreground tabular-nums">
      {odds ? chance(odds.winProb) : "–"}
      {odds && <span className="sr-only"> TSI win chance</span>}
    </span>
  )
}
