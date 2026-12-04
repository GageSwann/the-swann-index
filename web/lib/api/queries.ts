import "server-only"

import { cacheLife, cacheTag } from "next/cache"

import { apiClient, orNull, required } from "./client"
import * as tags from "./tags"
import type {
  GameCenter,
  GamesOfWeek,
  Meta,
  Playoff,
  RankingType,
  Rankings,
  SeasonType,
  TeamProfile,
  TeamRef,
  TeamSeasonGames,
  TopRankings,
  WeekBoard,
} from "./types"
import type { Division, DivisionView } from "@/lib/divisions"

// One cached function per API endpoint. Arguments are part of each cache key; every
// entry is tagged `tsi` plus a narrower tag (lib/api/tags.ts) for targeted refreshes.

export async function getMeta(): Promise<Meta> {
  "use cache"
  cacheLife("tsi")
  cacheTag(tags.ALL, tags.META)
  return required("/cfb/meta/current", await apiClient().GET("/cfb/meta/current"))
}

export async function getRankings(
  options: { season?: number; week?: number; type?: RankingType; division?: DivisionView } = {},
): Promise<Rankings | null> {
  "use cache"
  cacheLife("tsi")
  cacheTag(tags.ALL, tags.RANKINGS)
  const { season, week, type = "power", division = "fbs" } = options
  const result = await apiClient().GET("/cfb/rankings", {
    params: { query: { season, week, type, division } },
  })
  return orNull("/cfb/rankings", result)
}

/** Teams of a division (or "all": FBS and FCS), alphabetical (the sitemap). */
export async function getTeams(
  options: { season?: number; division?: DivisionView } = {},
): Promise<TeamRef[]> {
  "use cache"
  cacheLife("tsi")
  cacheTag(tags.ALL)
  const { season, division = "fbs" } = options
  return required(
    "/teams",
    await apiClient().GET("/cfb/teams", { params: { query: { season, division } } }),
  )
}

export async function getTeam(slug: string, season?: number): Promise<TeamProfile | null> {
  "use cache"
  cacheLife("tsi")
  cacheTag(tags.ALL, tags.team(slug))
  const result = await apiClient().GET("/cfb/teams/{slug}", {
    params: { path: { slug }, query: { season } },
  })
  return orNull(`/cfb/teams/${slug}`, result)
}

/** A team's season as schedule cards (#217): its schedule page. Same tag as its team page. */
export async function getTeamGames(slug: string, season?: number): Promise<TeamSeasonGames | null> {
  "use cache"
  cacheLife("tsi")
  cacheTag(tags.ALL, tags.team(slug))
  const result = await apiClient().GET("/cfb/teams/{slug}/games", {
    params: { path: { slug }, query: { season } },
  })
  return orNull(`/cfb/teams/${slug}/games`, result)
}

export async function getWeekGames(
  season: number,
  week: number,
  seasonType: SeasonType = "regular",
  division: DivisionView = "fbs",
): Promise<WeekBoard> {
  "use cache"
  cacheLife("tsi")
  cacheTag(tags.ALL, tags.week(season, week))
  const result = await apiClient().GET("/cfb/weeks/{season}/{week}/games", {
    params: { path: { season, week }, query: { season_type: seasonType, division } },
  })
  return required(`/cfb/weeks/${season}/${week}/games`, result)
}

/**
 * A division's Power and Résumé Top 25 with movement and records: the home page's rails,
 * at a fraction of the reads of two full rankings (#155).
 */
export async function getTopRankings(division: "fbs" | "fcs"): Promise<TopRankings | null> {
  "use cache"
  cacheLife("tsi")
  cacheTag(tags.ALL, tags.RANKINGS)
  const result = await apiClient().GET("/cfb/rankings/top", { params: { query: { division } } })
  return orNull("/cfb/rankings/top", result)
}

/** This poll week's games of the week (picked with Sunday's rankings, held all week). */
export async function getGamesOfWeek(): Promise<GamesOfWeek> {
  "use cache"
  cacheLife("tsi")
  cacheTag(tags.ALL)
  return required("/cfb/games-of-week", await apiClient().GET("/cfb/games-of-week"))
}

export async function getGame(id: number): Promise<GameCenter | null> {
  "use cache"
  cacheLife("tsi")
  cacheTag(tags.ALL, tags.game(id))
  const result = await apiClient().GET("/cfb/games/{game_id}", {
    params: { path: { game_id: id } },
  })
  return orNull(`/cfb/games/${id}`, result)
}

/** CFP or FCS playoff odds and a bracket (official once the field is set); null without odds. */
export async function getPlayoff(
  division: Division = "fbs",
  season?: number,
): Promise<Playoff | null> {
  "use cache"
  cacheLife("tsi")
  cacheTag(tags.ALL, tags.PLAYOFF)
  const result = await apiClient().GET("/cfb/playoff", { params: { query: { season, division } } })
  return orNull("/cfb/playoff", result)
}
