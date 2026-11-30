import type { Meta } from "@/lib/api/types"

type SeasonPoint = Pick<Meta, "season_type" | "week">

/** The week alone: "Week 13", "Bowl Season", "Preseason". */
export function weekName(at: SeasonPoint): string {
  if (at.season_type === "postseason") return "Bowl Season"
  return at.week > 0 ? `Week ${at.week}` : "Preseason"
}

/** Where a season is: "Week 13, 2026", "Bowl Season, 2026", "Preseason, 2026". */
export function weekLabel(at: SeasonPoint & Pick<Meta, "season">): string {
  return `${weekName(at)}, ${at.season}`
}
