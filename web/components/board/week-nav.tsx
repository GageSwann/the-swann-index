import Link from "next/link"

import type { DivisionView } from "@/lib/divisions"
import { cfb } from "@/lib/routes"
import type { ScheduleWeek } from "@/lib/schedule-week"

const STYLE = "rounded-md border border-border bg-card px-3 py-1.5 hover:text-primary"

/** Previous / next week links, then Bowl Season after the last week, staying in the division. */
export function WeekNav({
  season,
  week,
  lastWeek,
  division = "fbs",
}: {
  season: number
  week: ScheduleWeek
  lastWeek: number // the season's last regular week
  division?: DivisionView
}) {
  const previous = week === "bowls" ? lastWeek : week - 1
  const next: ScheduleWeek | null = week === "bowls" ? null : week < lastWeek ? week + 1 : "bowls"
  return (
    <nav aria-label="Weeks" className="flex items-center gap-2 text-sm">
      {previous > 0 ? (
        <Link href={cfb.schedule(season, previous, division)} className={STYLE}>
          ‹ <span className="max-sm:sr-only">Week </span>
          {previous}
        </Link>
      ) : null}
      {next === "bowls" ? (
        <Link href={cfb.schedule(season, next, division)} className={STYLE}>
          <span className="sm:hidden">Bowls</span>
          <span className="max-sm:hidden">Bowl Season</span> ›
        </Link>
      ) : next ? (
        <Link href={cfb.schedule(season, next, division)} className={STYLE}>
          <span className="max-sm:sr-only">Week </span>
          {next} ›
        </Link>
      ) : null}
    </nav>
  )
}
