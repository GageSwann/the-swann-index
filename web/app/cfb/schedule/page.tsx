import { redirect } from "next/navigation"

import { getMeta } from "@/lib/api/queries"
import { cfb } from "@/lib/routes"
import { currentScheduleWeek } from "@/lib/schedule-week"

/** `/cfb/schedule` always means the current week (Bowl Season once it starts). */
export default async function CurrentWeekPage() {
  const meta = await getMeta()
  redirect(cfb.schedule(meta.season, currentScheduleWeek(meta)))
}
