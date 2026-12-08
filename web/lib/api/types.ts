// Friendly names for the API's response types, generated from docs/api/openapi.json
// into ./schema.d.ts (`npm run api:types`). Never edit schema.d.ts by hand.
import type { components } from "./schema"

type Schemas = components["schemas"]

export type Meta = Schemas["Meta"]
export type Rankings = Schemas["Rankings"]
export type RankedTeam = Schemas["RankedTeam"]
export type TopRankings = Schemas["TopRankings"]
export type TopTeam = Schemas["TopTeam"]
export type TeamRecord = Schemas["Record"]
export type TeamRef = Schemas["TeamRef"]
export type TeamProfile = Schemas["TeamProfile"]
export type RatingPoint = Schemas["RatingPoint"]
export type ScheduleGame = Schemas["ScheduleGame"]
export type ConferenceStandings = Schemas["ConferenceStandings"]
export type StandingsRow = Schemas["StandingsRow"]
export type TeamSeasonGames = Schemas["TeamSeasonGames"]
export type TeamGame = Schemas["TeamGame"]
export type GameForecast = Schemas["GameForecast"]
export type WeekBoard = Schemas["WeekBoard"]
export type GameSummary = Schemas["GameSummary"]
export type GameCenter = Schemas["GameCenter"]
export type GamesOfWeek = Schemas["GamesOfWeek"]
export type GameOfWeekView = Schemas["GameOfWeekView"]
export type GameCard = Schemas["GameCard"]
// TSI's chances and fair (no-vig) prices; the Book's prices are owner-only (#139).
export type FairMarkets = Schemas["FairMarkets"]
export type FairTwoWay = Schemas["FairTwoWay"]
export type SnapshotPoint = Schemas["SnapshotPoint"]
export type Playoff = Schemas["Playoff"]
export type PlayoffTeam = Schemas["PlayoffTeam"]
export type PlayoffGame = Schemas["PlayoffGameView"]
export type SnapshotView = Schemas["SnapshotView"]
export type AdjustmentNote = Schemas["AdjustmentNote"]

export type RankingType = "power" | "resume"
export type SeasonType = "regular" | "postseason"
