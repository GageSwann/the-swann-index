import type { Meta } from "@/lib/api/types"

/**
 * One page of the schedule: a regular-season week, or "bowls" (#212). Bowls, the playoff and
 * the late FCS playoff rounds are all CFBD's postseason week 1, so they share a page, at
 * `/cfb/schedule/{season}/bowls`.
 */
export type ScheduleWeek = number | "bowls"

const POSTSEASON_WEEK = 1

/** The schedule page in play: week 1 before the season, bowls once the postseason starts. */
export function currentScheduleWeek(meta: Pick<Meta, "season_type" | "week">): ScheduleWeek {
  return meta.season_type === "postseason" ? "bowls" : Math.max(1, meta.week)
}

/** A schedule address's week segment; null when it isn't one. */
export function parseScheduleWeek(raw: string): ScheduleWeek | null {
  if (raw === "bowls") return "bowls"
  return /^[1-9]\d?$/.test(raw) ? Number(raw) : null
}

export function scheduleWeekName(week: ScheduleWeek): string {
  return week === "bowls" ? "Bowl Season" : `Week ${week}`
}

/** The API's (week, season type) for a schedule page: the arguments of `getWeekGames`. */
export function apiWeek(week: ScheduleWeek): [number, "regular" | "postseason"] {
  return week === "bowls" ? [POSTSEASON_WEEK, "postseason"] : [week, "regular"]
}
