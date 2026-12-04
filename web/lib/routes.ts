import type { RankingType } from "@/lib/api/types"
import type { Division, DivisionView } from "@/lib/divisions"

/**
 * Every page address on the site, built in one place (#183): college football lives under
 * /cfb, so other sports (CBB, CBASE) can sit beside it. FBS is each section's default view;
 * the other divisions add a segment. The old unprefixed addresses redirect here
 * (`next.config.ts`).
 */
const CFB = "/cfb"

export const cfb = {
  home: CFB,
  /** A division's rankings: Résumé, or Power at `/power` (#205; "all" is Power only). */
  rankings: (division: DivisionView = "fbs", type?: RankingType) =>
    (division === "fbs" ? `${CFB}/rankings` : `${CFB}/rankings/${division}`) +
    (type === "power" && division !== "all" ? "/power" : ""),
  /** The board: no season means the current week. */
  schedule: (season?: number | string, week?: number | string, division: DivisionView = "fbs") =>
    season === undefined || week === undefined
      ? `${CFB}/schedule`
      : `${CFB}/schedule/${season}/${week}${division === "fbs" ? "" : `/${division}`}`,
  playoffs: (division: Division = "fbs") =>
    division === "fbs" ? `${CFB}/playoffs` : `${CFB}/playoffs/${division}`,
  team: (slug: string) => `${CFB}/teams/${slug}`,
  /** A team's schedule page (#217): this season's games as schedule cards. */
  teamSchedule: (slug: string) => `${CFB}/teams/${slug}/schedule`,
  game: (id: number) => `${CFB}/games/${id}`,
  /** The header search's team list (JSON, #193). */
  searchIndex: `${CFB}/search-index`,
}
