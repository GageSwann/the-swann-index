import type { TeamGame } from "@/lib/api/types"
import { scheduleWeekName } from "@/lib/schedule-week"

/** "Week 3", or "Bowl Season" for a postseason game: the postseason is one page of the
 * schedule (#212). */
export function weekName(g: TeamGame): string {
  return scheduleWeekName(g.game.season_type === "postseason" ? "bowls" : g.game.week)
}
