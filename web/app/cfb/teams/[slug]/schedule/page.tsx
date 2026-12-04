import type { Metadata } from "next"
import { Suspense } from "react"

import { PageHeading } from "@/components/layout/page-heading"
import { TeamSchedulePage } from "@/components/team/team-schedule-page"
import { getRankings, getTeamGames } from "@/lib/api/queries"
import { pageMeta } from "@/lib/metadata"
import { cfb } from "@/lib/routes"

type Props = PageProps<"/cfb/teams/[slug]/schedule">

/** Prerender the current Top 25, like the team pages; every other team renders on first visit. */
export async function generateStaticParams() {
  const rankings = await getRankings()
  return (rankings?.teams ?? []).slice(0, 25).map((t) => ({ slug: t.team.slug }))
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const slug = (await params).slug
  const data = await getTeamGames(slug).catch(() => null)
  if (!data) return { title: "Schedule" }
  return pageMeta({
    image: `${cfb.team(slug)}/opengraph-image`, // the team page's preview (logo, record, ranks)
    title: `${data.team.school} ${data.season} Schedule`,
    description: `${data.team.school}'s ${data.season} games: results, TSI's projected scores and win chances, next to the betting market.`,
  })
}

export default function TeamScheduleRoute(props: Props) {
  return (
    <Suspense fallback={<PageHeading title="Schedule">Loading the schedule.</PageHeading>}>
      <Schedule {...props} />
    </Suspense>
  )
}

async function Schedule({ params }: Props) {
  return <TeamSchedulePage slug={(await params).slug} />
}
