/**
 * Official timing colours by season and team, transcribed from the Formula 1 live-timing
 * `TeamColor` field as read through FastF1 `session.results` from the local cache
 * (web/scripts/trackside-team-colours.py). Nothing here is altered for contrast.
 *
 * 2018 to 2025: identity colour = timing colour = the live-timing value (the only official
 * value at that time). The default is the value carried by the most cached sessions of the
 * season (ties go to the earliest), and `sourceSession` is the first cached session that
 * carries it. A session that carries a different value is listed in `sessionOverrides`.
 *
 * 2026: the owner's approved two-column table (identity colour / timing colour). The timing
 * column equals the live-timing value in all seven cached 2026 sessions.
 *
 * Seasons are never mixed: the 2026 roster and colours are not applied to earlier seasons.
 */
export type ColourPair = { identity: string; timing: string };
export type SeasonColour = ColourPair & {
  /** Session id (M09 form) of the first cached session carrying the default timing colour. */
  sourceSession: string;
  /** Other cached sessions of the season whose live-timing value differs from the default. */
  sessionOverrides?: Record<string, ColourPair>;
};

export const SEASON_COLOURS: Record<number, Record<string, SeasonColour>> = {
  2018: {
    "Ferrari": { identity: "#DC0000", timing: "#DC0000", sourceSession: "2018_United_States_Grand_Prix" },
    "Haas F1 Team": { identity: "#828282", timing: "#828282", sourceSession: "2018_United_States_Grand_Prix" },
    "McLaren": { identity: "#FF8700", timing: "#FF8700", sourceSession: "2018_United_States_Grand_Prix" },
    "Mercedes": { identity: "#00D2BE", timing: "#00D2BE", sourceSession: "2018_United_States_Grand_Prix" },
    "Racing Point": { identity: "#F596C8", timing: "#F596C8", sourceSession: "2018_United_States_Grand_Prix" },
    "Red Bull Racing": { identity: "#1E41FF", timing: "#1E41FF", sourceSession: "2018_United_States_Grand_Prix" },
    "Renault": { identity: "#FFF500", timing: "#FFF500", sourceSession: "2018_United_States_Grand_Prix" },
    "Sauber": { identity: "#9B0000", timing: "#9B0000", sourceSession: "2018_United_States_Grand_Prix" },
    "Toro Rosso": { identity: "#469BFF", timing: "#469BFF", sourceSession: "2018_United_States_Grand_Prix" },
    "Williams": { identity: "#FFFFFF", timing: "#FFFFFF", sourceSession: "2018_United_States_Grand_Prix" },
  },
  2019: {
    "Alfa Romeo Racing": { identity: "#9B0000", timing: "#9B0000", sourceSession: "2019_German_Grand_Prix" },
    "Ferrari": { identity: "#DC0000", timing: "#DC0000", sourceSession: "2019_German_Grand_Prix" },
    "Haas F1 Team": { identity: "#BD9E57", timing: "#BD9E57", sourceSession: "2019_German_Grand_Prix" },
    "McLaren": { identity: "#FF8700", timing: "#FF8700", sourceSession: "2019_German_Grand_Prix" },
    "Mercedes": { identity: "#00D2BE", timing: "#00D2BE", sourceSession: "2019_German_Grand_Prix" },
    "Racing Point": { identity: "#F596C8", timing: "#F596C8", sourceSession: "2019_German_Grand_Prix" },
    "Red Bull Racing": { identity: "#1E41FF", timing: "#1E41FF", sourceSession: "2019_German_Grand_Prix" },
    "Renault": { identity: "#FFF500", timing: "#FFF500", sourceSession: "2019_German_Grand_Prix" },
    "Toro Rosso": { identity: "#469BFF", timing: "#469BFF", sourceSession: "2019_German_Grand_Prix" },
    "Williams": { identity: "#FFFFFF", timing: "#FFFFFF", sourceSession: "2019_German_Grand_Prix" },
  },
  2020: {
    "Alfa Romeo Racing": { identity: "#9B0000", timing: "#9B0000", sourceSession: "2020_Tuscan_Grand_Prix" },
    "AlphaTauri": { identity: "#FFFFFF", timing: "#FFFFFF", sourceSession: "2020_Tuscan_Grand_Prix" },
    "Ferrari": { identity: "#DC0000", timing: "#DC0000", sourceSession: "2020_Tuscan_Grand_Prix" },
    "Haas F1 Team": { identity: "#787878", timing: "#787878", sourceSession: "2020_Tuscan_Grand_Prix" },
    "McLaren": { identity: "#FF8700", timing: "#FF8700", sourceSession: "2020_Tuscan_Grand_Prix" },
    "Mercedes": { identity: "#00D2BE", timing: "#00D2BE", sourceSession: "2020_Tuscan_Grand_Prix" },
    "Racing Point": { identity: "#F596C8", timing: "#F596C8", sourceSession: "2020_Tuscan_Grand_Prix" },
    "Red Bull Racing": { identity: "#1E41FF", timing: "#1E41FF", sourceSession: "2020_Tuscan_Grand_Prix" },
    "Renault": { identity: "#FFF500", timing: "#FFF500", sourceSession: "2020_Tuscan_Grand_Prix" },
    "Williams": { identity: "#0082FA", timing: "#0082FA", sourceSession: "2020_Tuscan_Grand_Prix" },
  },
  2021: {
    "Alfa Romeo Racing": { identity: "#900000", timing: "#900000", sourceSession: "2021_Portuguese_Grand_Prix" },
    "AlphaTauri": { identity: "#2B4562", timing: "#2B4562", sourceSession: "2021_Portuguese_Grand_Prix" },
    "Alpine": { identity: "#0090FF", timing: "#0090FF", sourceSession: "2021_Portuguese_Grand_Prix" },
    "Aston Martin": { identity: "#006F62", timing: "#006F62", sourceSession: "2021_Portuguese_Grand_Prix" },
    "Ferrari": { identity: "#DC0004", timing: "#DC0004", sourceSession: "2021_Portuguese_Grand_Prix" },
    "Haas F1 Team": { identity: "#FFFFFF", timing: "#FFFFFF", sourceSession: "2021_Portuguese_Grand_Prix" },
    "McLaren": { identity: "#FF9800", timing: "#FF9800", sourceSession: "2021_Portuguese_Grand_Prix" },
    "Mercedes": { identity: "#00D2BE", timing: "#00D2BE", sourceSession: "2021_Portuguese_Grand_Prix" },
    "Red Bull Racing": { identity: "#0600EF", timing: "#0600EF", sourceSession: "2021_Portuguese_Grand_Prix" },
    "Williams": { identity: "#005AFF", timing: "#005AFF", sourceSession: "2021_Portuguese_Grand_Prix" },
  },
  2022: {
    "Alfa Romeo": { identity: "#B12039", timing: "#B12039", sourceSession: "2022_Emilia_Romagna_Grand_Prix" },
    "AlphaTauri": { identity: "#4E7C9B", timing: "#4E7C9B", sourceSession: "2022_Emilia_Romagna_Grand_Prix" },
    "Alpine": { identity: "#2293D1", timing: "#2293D1", sourceSession: "2022_Emilia_Romagna_Grand_Prix" },
    "Aston Martin": { identity: "#2D826D", timing: "#2D826D", sourceSession: "2022_Emilia_Romagna_Grand_Prix" },
    "Ferrari": { identity: "#ED1C24", timing: "#ED1C24", sourceSession: "2022_Emilia_Romagna_Grand_Prix" },
    "Haas F1 Team": { identity: "#B6BABD", timing: "#B6BABD", sourceSession: "2022_Emilia_Romagna_Grand_Prix" },
    "McLaren": { identity: "#F58020", timing: "#F58020", sourceSession: "2022_Emilia_Romagna_Grand_Prix" },
    "Mercedes": { identity: "#6CD3BF", timing: "#6CD3BF", sourceSession: "2022_Emilia_Romagna_Grand_Prix" },
    "Red Bull Racing": { identity: "#1E5BC6", timing: "#1E5BC6", sourceSession: "2022_Emilia_Romagna_Grand_Prix" },
    "Williams": { identity: "#37BEDD", timing: "#37BEDD", sourceSession: "2022_Emilia_Romagna_Grand_Prix" },
  },
  2023: {
    "Alfa Romeo": { identity: "#C92D4B", timing: "#C92D4B", sourceSession: "2023_Austrian_Grand_Prix" },
    "AlphaTauri": { identity: "#5E8FAA", timing: "#5E8FAA", sourceSession: "2023_Austrian_Grand_Prix" },
    "Alpine": { identity: "#2293D1", timing: "#2293D1", sourceSession: "2023_Austrian_Grand_Prix" },
    "Aston Martin": { identity: "#358C75", timing: "#358C75", sourceSession: "2023_Austrian_Grand_Prix" },
    "Ferrari": { identity: "#F91536", timing: "#F91536", sourceSession: "2023_Austrian_Grand_Prix" },
    "Haas F1 Team": { identity: "#B6BABD", timing: "#B6BABD", sourceSession: "2023_Austrian_Grand_Prix" },
    "McLaren": { identity: "#F58020", timing: "#F58020", sourceSession: "2023_Austrian_Grand_Prix" },
    "Mercedes": { identity: "#6CD3BF", timing: "#6CD3BF", sourceSession: "2023_Austrian_Grand_Prix" },
    "Red Bull Racing": { identity: "#3671C6", timing: "#3671C6", sourceSession: "2023_Austrian_Grand_Prix" },
    "Williams": { identity: "#37BEDD", timing: "#37BEDD", sourceSession: "2023_Austrian_Grand_Prix" },
  },
  2024: {
    "Alpine": { identity: "#0093CC", timing: "#0093CC", sourceSession: "2024_Chinese_Grand_Prix",
      sessionOverrides: { "2024_Bahrain_Grand_Prix": { identity: "#FF87BC", timing: "#FF87BC" } } },
    "Aston Martin": { identity: "#229971", timing: "#229971", sourceSession: "2024_Bahrain_Grand_Prix" },
    "Ferrari": { identity: "#E80020", timing: "#E80020", sourceSession: "2024_Chinese_Grand_Prix",
      sessionOverrides: { "2024_Bahrain_Grand_Prix": { identity: "#E8002D", timing: "#E8002D" } } },
    "Haas F1 Team": { identity: "#B6BABD", timing: "#B6BABD", sourceSession: "2024_Bahrain_Grand_Prix" },
    "Kick Sauber": { identity: "#52E252", timing: "#52E252", sourceSession: "2024_Bahrain_Grand_Prix" },
    "McLaren": { identity: "#FF8000", timing: "#FF8000", sourceSession: "2024_Bahrain_Grand_Prix" },
    "Mercedes": { identity: "#27F4D2", timing: "#27F4D2", sourceSession: "2024_Bahrain_Grand_Prix" },
    "RB": { identity: "#6692FF", timing: "#6692FF", sourceSession: "2024_Bahrain_Grand_Prix" },
    "Red Bull Racing": { identity: "#3671C6", timing: "#3671C6", sourceSession: "2024_Bahrain_Grand_Prix" },
    "Williams": { identity: "#64C4FF", timing: "#64C4FF", sourceSession: "2024_Bahrain_Grand_Prix" },
  },
  2025: {
    "Alpine": { identity: "#0093CC", timing: "#0093CC", sourceSession: "2025_Japanese_Grand_Prix",
      sessionOverrides: { "2025_Qatar_Grand_Prix": { identity: "#00A1E8", timing: "#00A1E8" } } },
    "Aston Martin": { identity: "#229971", timing: "#229971", sourceSession: "2025_Japanese_Grand_Prix" },
    "Ferrari": { identity: "#E80020", timing: "#E80020", sourceSession: "2025_Japanese_Grand_Prix",
      sessionOverrides: { "2025_Qatar_Grand_Prix": { identity: "#ED1131", timing: "#ED1131" } } },
    "Haas F1 Team": { identity: "#B6BABD", timing: "#B6BABD", sourceSession: "2025_Japanese_Grand_Prix",
      sessionOverrides: { "2025_Qatar_Grand_Prix": { identity: "#9C9FA2", timing: "#9C9FA2" } } },
    "Kick Sauber": { identity: "#52E252", timing: "#52E252", sourceSession: "2025_Japanese_Grand_Prix",
      sessionOverrides: { "2025_Qatar_Grand_Prix": { identity: "#01C00E", timing: "#01C00E" } } },
    "McLaren": { identity: "#FF8000", timing: "#FF8000", sourceSession: "2025_Japanese_Grand_Prix",
      sessionOverrides: { "2025_Qatar_Grand_Prix": { identity: "#F47600", timing: "#F47600" } } },
    "Mercedes": { identity: "#27F4D2", timing: "#27F4D2", sourceSession: "2025_Japanese_Grand_Prix",
      sessionOverrides: { "2025_Qatar_Grand_Prix": { identity: "#00D7B6", timing: "#00D7B6" } } },
    "Racing Bulls": { identity: "#6692FF", timing: "#6692FF", sourceSession: "2025_Japanese_Grand_Prix",
      sessionOverrides: { "2025_Qatar_Grand_Prix": { identity: "#6C98FF", timing: "#6C98FF" } } },
    "Red Bull Racing": { identity: "#3671C6", timing: "#3671C6", sourceSession: "2025_Japanese_Grand_Prix",
      sessionOverrides: { "2025_Qatar_Grand_Prix": { identity: "#4781D7", timing: "#4781D7" } } },
    "Williams": { identity: "#64C4FF", timing: "#64C4FF", sourceSession: "2025_Japanese_Grand_Prix",
      sessionOverrides: { "2025_Qatar_Grand_Prix": { identity: "#1868DB", timing: "#1868DB" } } },
  },
  2026: {
    "Alpine": { identity: "#00A1E8", timing: "#00A1E8", sourceSession: "2026_Australian_Grand_Prix" },
    "Aston Martin": { identity: "#229971", timing: "#229971", sourceSession: "2026_Australian_Grand_Prix" },
    "Audi": { identity: "#FF2D00", timing: "#F50537", sourceSession: "2026_Australian_Grand_Prix" },
    "Cadillac": { identity: "#AAAAAD", timing: "#909090", sourceSession: "2026_Australian_Grand_Prix" },
    "Ferrari": { identity: "#E8002D", timing: "#ED1131", sourceSession: "2026_Australian_Grand_Prix" },
    "Haas F1 Team": { identity: "#DEE1E2", timing: "#9C9FA2", sourceSession: "2026_Australian_Grand_Prix" },
    "McLaren": { identity: "#FF8000", timing: "#F47600", sourceSession: "2026_Australian_Grand_Prix" },
    "Mercedes": { identity: "#27F4D2", timing: "#00D7B6", sourceSession: "2026_Australian_Grand_Prix" },
    "Racing Bulls": { identity: "#6692FF", timing: "#6C98FF", sourceSession: "2026_Australian_Grand_Prix" },
    "Red Bull Racing": { identity: "#3671C6", timing: "#4781D7", sourceSession: "2026_Australian_Grand_Prix" },
    "Williams": { identity: "#1868DB", timing: "#1868DB", sourceSession: "2026_Australian_Grand_Prix" },
  },
};

/** Cached sessions that cannot confirm a colour. Recorded, never guessed. */
export const COLOUR_GAPS: string[] = [
  "2023_Spanish_Grand_Prix: TeamColor is empty for 20 of 20 drivers in the cached results, so this session cannot confirm any colour.",
];
