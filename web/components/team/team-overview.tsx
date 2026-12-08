import { GameOfWeekCard } from "@/components/home/game-of-week"
import type { RankedTeam, TeamProfile } from "@/lib/api/types"
import type { Division } from "@/lib/divisions"
import { gameWhen } from "@/lib/format/time"

import { ConferenceStandingsList } from "./conference-standings"
import { PlayoffNextCard } from "./playoff-next-card"
import { RankNeighbors } from "./rank-neighbors"

const SCHEDULE_LINK = { href: "#schedule", label: "Full Schedule" }

/**
 * Under the team header (owner, #199, #222): three columns: the team's conference standings
 * (left, held to the Next Game card's height), the Next Game card, the same card as the home
 * page's Game of the Week (center), and where the team stands in the Résumé and Power
 * rankings with its neighbors (right). The full schedule follows across the page (#223).
 * Phones: the card, the rankings, then the standings.
 */
export function TeamOverview({
  profile,
  ranked,
  division,
}: {
  profile: TeamProfile
  ranked: RankedTeam[] // the team's division, both ranks per team
  division: Division
}) {
  const card = profile.next_game ?? null
  const final = !!card?.game.result?.final
  // The card's ranks: Résumé, like the home page's default, within the team's division.
  const resumeTop = ranked.flatMap((t) =>
    t.rank_resume != null && t.rank_resume <= 25 ? [{ team: t.team, rank: t.rank_resume }] : [],
  )
  return (
    <div className="grid gap-8 lg:grid-cols-[15.5rem_minmax(0,1fr)_15.5rem] xl:grid-cols-[18rem_minmax(0,1fr)_18rem]">
      <div className="min-w-0 lg:col-start-2 lg:row-start-1">
        {profile.playoff_next ? (
          // A playoff team whose next round CFBD doesn't list yet (#227).
          <PlayoffNextCard
            team={profile.team}
            rec={{ wins: profile.wins, losses: profile.losses, ties: profile.ties }}
            conf={profile.conf_record}
            next={profile.playoff_next}
            neutral={division !== "fcs" || profile.playoff_next.title.endsWith("Championship")}
            link={SCHEDULE_LINK}
          />
        ) : (
          <GameOfWeekCard
            id="next-game"
            title={final ? "Last Game" : "Next Game"}
            pick={card}
            teams={resumeTop}
            division={division}
            when={card ? gameWhen(card.game) : null}
            empty="No games on the schedule yet."
            className="h-full"
            link={SCHEDULE_LINK}
          />
        )}
      </div>
      <div className="min-w-0 lg:col-start-3 lg:row-start-1">
        <RankNeighbors ranked={ranked} slug={profile.team.slug} division={division} />
      </div>
      {/* The standings fill the row, which is at least as tall as a full card with TSI's
          lines (#225): a card without lines (a game not yet published) stretches to the same
          size, so every team page shows the same standings box. */}
      <div className="relative min-w-0 lg:col-start-1 lg:row-start-1 lg:min-h-[37rem]">
        <div className="lg:absolute lg:inset-0">
          <ConferenceStandingsList team={profile.team} standings={profile.standings} />
        </div>
      </div>
    </div>
  )
}
