import type { Metadata } from "next"
import { notFound } from "next/navigation"
import { Suspense } from "react"

import { PageLoading } from "@/components/layout/page-loading"
import { PageTeamLight } from "@/components/team/page-team-light"
import { TeamHeader } from "@/components/team/team-header"
import { TeamOverview } from "@/components/team/team-overview"
import { getRankings, getTeam } from "@/lib/api/queries"
import { scheduleOdds } from "@/lib/api/schedule-odds"
import { rankText, teamDivision } from "@/lib/divisions"
import { pageMeta } from "@/lib/metadata"
import { record, signed } from "@/lib/format/numbers"

type Props = PageProps<"/cfb/teams/[slug]">

/** Prerender the current Top 25; every other team renders on first visit and is cached. */
export async function generateStaticParams() {
  const rankings = await getRankings()
  return (rankings?.teams ?? []).slice(0, 25).map((t) => ({ slug: t.team.slug }))
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const profile = await getTeam((await params).slug).catch(() => null)
  if (!profile) return { title: "Team" }
  const { team, ratings: r } = profile
  const rec = record(profile.wins, profile.losses, profile.ties)
  return pageMeta({
    ownImage: true,
    title: team.school,
    description: r?.rank_resume
      ? `${team.school} (${rec}) is ${rankText(r.rank_resume, teamDivision(team))} in the TSI Résumé rankings and ${r.rank_power ? rankText(r.rank_power, teamDivision(team)) : "unranked"} in Power, rating ${signed(r.rating)}. Schedule, conference standings, next game and ranking neighbors.`
      : `${team.school} (${rec}): schedule and TSI win chances.`,
  })
}

export default function TeamPage(props: Props) {
  return (
    <Suspense fallback={<PageLoading title="Team">Loading the team.</PageLoading>}>
      <TeamView {...props} />
    </Suspense>
  )
}

async function TeamView({ params }: Props) {
  const { slug } = await params
  // Both divisions' rankings are cached; the team's own decides its profile ranks.
  const [profile, fbs, fcs] = await Promise.all([
    getTeam(slug),
    getRankings(),
    getRankings({ division: "fcs" }).catch(() => null),
  ])
  if (!profile) notFound()
  const division = teamDivision(profile.team)
  const ranked = (division === "fcs" ? fcs : fbs)?.teams ?? []
  const odds = scheduleOdds(profile.schedule)
  // The schedule shows Résumé ranks (owner, #202), within the team's division.
  const ranks = new Map(
    ranked.flatMap((t) => (t.rank_resume != null ? [[t.team.id, t.rank_resume] as const] : [])),
  )

  return (
    <div className="space-y-10">
      <PageTeamLight team={profile.team} />
      <TeamHeader profile={profile} />
      <TeamOverview
        profile={profile}
        odds={odds}
        ranked={ranked}
        division={division}
        ranks={ranks}
      />
    </div>
  )
}
