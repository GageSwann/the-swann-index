import { ScrollIntoView } from "@/components/ui/scroll-into-view"
import type { TeamProfile } from "@/lib/api/types"
import { teamDivision } from "@/lib/divisions"
import { chance, record } from "@/lib/format/numbers"

import { WinHistogram } from "./win-histogram"
import { Stat } from "@/components/ui/stat"

/**
 * Where the season is headed (decision #98): projected wins, the chance to win out, and
 * conference title odds from the nightly season simulation, plus the spread of final
 * win totals. Shown for every rated team; a value the API doesn't have is left out.
 */
export function ProjectionCard({ profile }: { profile: TeamProfile }) {
  if (!profile.ratings) return null // unrated teams (D-II and below) aren't shown at all
  const fcs = teamDivision(profile.team) === "fcs"
  const proj = profile.projection
  const conf = profile.team.conference ?? "conference"
  // Once the official field is in (#214), a team is in it or not: no chance to show.
  const fieldSet = proj?.playoff_field_set === true
  const madeField = fieldSet && proj?.playoff_prob === 1
  const rec = record(profile.wins, profile.losses, profile.ties)

  return (
    <section id="projection" aria-labelledby="projection-heading" className="scroll-mt-6 space-y-3">
      <ScrollIntoView id="projection" />
      <h2 id="projection-heading" className="text-2xl font-semibold font-stretch-condensed">
        Projected record
      </h2>
      <div className="space-y-5 rounded-md border border-border bg-card p-5">
        <dl className="grid grid-cols-2 gap-x-6 gap-y-3 sm:grid-cols-3 lg:grid-cols-6">
          <Stat label="Record now" value={rec} />
          {proj && <Stat label="Projected wins" value={proj.expected_wins.toFixed(1)} />}
          {proj && <Stat label="Wins out" value={chance(proj.win_out_prob)} />}
          {proj?.conference_title_prob != null && (
            <Stat label={`Wins the ${conf}`} value={chance(proj.conference_title_prob)} />
          )}
          {proj?.playoff_prob != null &&
            (fieldSet ? (
              <Stat label="Playoff" value={madeField ? "Made it" : "Missed it"} />
            ) : (
              <Stat label="Makes the playoff" value={chance(proj.playoff_prob)} />
            ))}
          {proj?.champion_prob != null && (!fieldSet || madeField) && (
            <Stat label="Wins the title" value={chance(proj.champion_prob)} />
          )}
        </dl>
        {proj?.title_game_prob != null && (
          <p className="text-sm text-muted-foreground">
            Plays in the {conf} title game in {chance(proj.title_game_prob)} of simulated seasons.
          </p>
        )}
        {proj && <WinHistogram dist={proj.win_dist} school={profile.team.school} />}
        <p className="max-w-[70ch] text-sm text-muted-foreground">
          {proj
            ? projectionNote(proj, fcs)
            : "The season projection appears after the next nightly update."}
        </p>
      </div>
    </section>
  )
}

type Projection = NonNullable<TeamProfile["projection"]>

/** How the numbers are made, and what the playoff ones mean before and after the field is set. */
function projectionNote(proj: Projection, fcs: boolean): string {
  const method =
    "Each remaining game uses TSI's published prediction, and in every simulated season each team can be better or worse than its rating for the rest of the year."
  if (proj.playoff_field_set) {
    const page = fcs ? "the FCS Playoffs page" : "the Playoffs page"
    const made = proj.playoff_prob === 1
    const bracket = made
      ? `The chance to win the title plays out the official bracket (see ${page}); projected wins leave out playoff games still to come.`
      : `The playoff field is set: the official bracket is on ${page}.`
    return `${method} ${bracket}`
  }
  return fcs
    ? `${method} Conference titles follow the simulated standings; FCS playoff odds are on the FCS Playoffs page.`
    : `${method} Conference title games follow the simulated standings (simplified tiebreakers) and count as a win; the playoff field follows the simulated Résumé rankings (see the Playoffs page).`
}
