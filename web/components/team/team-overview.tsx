import { GameOfWeekCard } from "@/components/home/game-of-week"
import type { GameOdds } from "@/lib/api/schedule-odds"
import type { RankedTeam, TeamProfile } from "@/lib/api/types"
import type { Division } from "@/lib/divisions"
import { gameWhen } from "@/lib/format/time"

import { ConferenceStandingsList } from "./conference-standings"
import { RankNeighbors } from "./rank-neighbors"
import { ScheduleStrip } from "./schedule-strip"

/**
 * Under the team header (owner, #222): the schedule as a sideways strip of games, then three
 * columns: the team's conference standings (left, held to the Next Game card's height, as
 * the schedule list was), the Next Game card, the same card as the home page's Game of the
 * Week (center), and where the team stands in the Résumé and Power rankings with its
 * neighbors (right). Phones: the strip, the card, the rankings, then the standings.
 */
export function TeamOverview({
  profile,
  odds,
  ranked,
  division,
  ranks,
}: {
  profile: TeamProfile
  odds: Map<number, GameOdds>
  ranked: RankedTeam[] // the team's division, both ranks per team
  division: Division
  ranks: Map<number, number> // team id -> current Résumé rank in the division (#202)
}) {
  const card = profile.next_game ?? null
  const final = !!card?.game.result?.final
  // The card's ranks: Résumé, like the home page's default, within the team's division.
  const resumeTop = ranked.flatMap((t) =>
    t.rank_resume != null && t.rank_resume <= 25 ? [{ team: t.team, rank: t.rank_resume }] : [],
  )
  return (
    <div className="space-y-8">
      <ScheduleStrip
        slug={profile.team.slug}
        schedule={profile.schedule}
        odds={odds}
        nextId={card && !final ? card.game.id : null}
        ranks={ranks}
      />
      <div className="grid gap-8 lg:grid-cols-[15.5rem_minmax(0,1fr)_15.5rem] xl:grid-cols-[18rem_minmax(0,1fr)_18rem]">
        <div className="min-w-0 lg:col-start-2 lg:row-start-1">
          <GameOfWeekCard
            id="next-game"
            title={final ? "Last Game" : "Next Game"}
            pick={card}
            teams={resumeTop}
            division={division}
            when={card ? gameWhen(card.game) : null}
            empty="No games on the schedule yet."
            className="h-full"
          />
        </div>
        <div className="min-w-0 lg:col-start-3 lg:row-start-1">
          <RankNeighbors ranked={ranked} slug={profile.team.slug} division={division} />
        </div>
        {/* The row's height comes from the card and the rankings; the standings fill it. */}
        <div className="relative min-w-0 lg:col-start-1 lg:row-start-1">
          <div className="lg:absolute lg:inset-0">
            <ConferenceStandingsList team={profile.team} standings={profile.standings} />
          </div>
        </div>
      </div>
    </div>
  )
}
