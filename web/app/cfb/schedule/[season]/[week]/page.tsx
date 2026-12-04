import type { Metadata } from "next"
import { Suspense } from "react"

import { WeekPage } from "@/components/board/week-page"
import { PageLoading } from "@/components/layout/page-loading"
import { getMeta } from "@/lib/api/queries"
import { pageMeta } from "@/lib/metadata"
import { currentScheduleWeek, parseScheduleWeek, scheduleWeekName } from "@/lib/schedule-week"

type Props = PageProps<"/cfb/schedule/[season]/[week]">

/** Prerender the current week; other weeks render on first visit and are cached. */
export async function generateStaticParams() {
  const meta = await getMeta()
  return [{ season: String(meta.season), week: String(currentScheduleWeek(meta)) }]
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { season, week: raw } = await params
  const week = parseScheduleWeek(raw)
  if (week === null) return { title: "Schedule" }
  const games = week === "bowls" ? "bowl and playoff" : `week ${week}`
  return pageMeta({
    title: `${scheduleWeekName(week)}, ${season}`,
    description: `TSI's projected scores and win probabilities for every ${games} game, next to the betting market.`,
  })
}

export default function WeekRoute(props: Props) {
  return (
    <Suspense fallback={<PageLoading title="Schedule">Loading the week&apos;s games.</PageLoading>}>
      <Board {...props} />
    </Suspense>
  )
}

async function Board({ params }: Props) {
  const raw = await params
  return <WeekPage season={Number(raw.season)} week={parseScheduleWeek(raw.week)} division="fbs" />
}
