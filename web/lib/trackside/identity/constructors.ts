/**
 * Constructor identity records, one per constructor and season, 2018 to 2026.
 *
 * The registry keys on (season, team name from the session record). Aliases are the team-name
 * strings a session record can carry for that constructor in that season. They come from the
 * cached FastF1 `TeamName` values, plus a few well-known variants that the cache could not
 * confirm (marked "unconfirmed" below and in docs/m10/trackside-identity-provenance.md).
 *
 * Identity is historical: the 2026 roster and colours are never applied to earlier seasons,
 * and a renamed team is a distinct record per season (AlphaTauri 2020 and Racing Bulls 2025
 * are different records even though they share an owner lineage).
 */
import { COLOUR_GAPS, SEASON_COLOURS } from "./colours";
import { LOGOS, logoFor } from "./provenance";
import type { Logo, LogoKey } from "./provenance";

export type { Logo } from "./provenance";

export type ConstructorIdentity = {
  /** `<slug>-<season>`: unique per constructor and season. */
  id: string;
  /** The team name carried by the session record for that season. */
  name: string;
  /** Inclusive season range. The registry builds one record per season: [season, season]. */
  seasons: [number, number];
  aliases: string[];
  identityColour: string;
  timingColour: string;
  /** Where the colours come from, including the source session. */
  colourSource: string;
  logo: Logo | null;
  /** Why there is no logo (null when there is one). */
  logoNote: string | null;
};

type Spec = {
  slug: string;
  /** TeamName as carried by the cached session records of the season. */
  name: string;
  aliases: string[];
  logo?: LogoKey;
  noLogo?: string;
};

const NO_LOGO = {
  redBull:
    "No logo file with a free licence for this constructor was found on Wikimedia Commons (only a 2005 raster mark), so the team name is shown without a logo.",
  ferrari:
    "No logo file with a free licence for the Ferrari team mark was found on Wikimedia Commons, so the team name is shown without a logo.",
  astonMartin:
    "No logo file with a free licence for this constructor was found on Wikimedia Commons, so the team name is shown without a logo.",
  racingBulls:
    "No logo file with a free licence for this constructor was found on Wikimedia Commons, so the team name is shown without a logo.",
  generic:
    "No logo file with a free licence matching this constructor and season was found on Wikimedia Commons, so the team name is shown without a logo.",
  williams:
    "The free-licence Williams file found covers the 2025 branding only. Other Williams files on Commons are raster files or carry a licence claim that does not fit the team's own mark, so none is used for this season.",
  cadillac:
    "The only Commons file found is a raster upload tagged CC0 as the uploader's own work, which cannot grant rights over the team's logo. It is not used, so the team name is shown without a logo.",
  kickSauber:
    "No logo file with a free licence matching this constructor and season was found on Wikimedia Commons, so the team name is shown without a logo.",
};

const SEASON_SPECS: Record<number, Spec[]> = {
  2018: [
    { slug: "mercedes", name: "Mercedes", aliases: ["Mercedes", "Mercedes-AMG Petronas Motorsport"], logo: "mercedes-amg-petronas" },
    { slug: "ferrari", name: "Ferrari", aliases: ["Ferrari", "Scuderia Ferrari"], noLogo: NO_LOGO.ferrari },
    { slug: "red-bull-racing", name: "Red Bull Racing", aliases: ["Red Bull Racing", "Red Bull"], noLogo: NO_LOGO.redBull },
    { slug: "renault", name: "Renault", aliases: ["Renault", "Renault Sport", "Renault F1 Team"], noLogo: NO_LOGO.generic },
    { slug: "haas", name: "Haas F1 Team", aliases: ["Haas F1 Team", "Haas"], logo: "haas-f1-team" },
    { slug: "mclaren", name: "McLaren", aliases: ["McLaren", "McLaren F1 Team"], logo: "mclaren-speedmark" },
    // The team was renamed from Force India during 2018. The cache confirms only "Racing Point"
    // (Austin); the earlier names are unconfirmed aliases.
    { slug: "racing-point", name: "Racing Point", aliases: ["Racing Point", "Racing Point Force India", "Sahara Force India", "Force India"], noLogo: NO_LOGO.generic },
    { slug: "sauber", name: "Sauber", aliases: ["Sauber", "Alfa Romeo Sauber", "Sauber F1 Team"], noLogo: NO_LOGO.generic },
    { slug: "toro-rosso", name: "Toro Rosso", aliases: ["Toro Rosso", "Scuderia Toro Rosso"], noLogo: NO_LOGO.generic },
    { slug: "williams", name: "Williams", aliases: ["Williams", "Williams Martini Racing"], noLogo: NO_LOGO.williams },
  ],
  2019: [
    { slug: "mercedes", name: "Mercedes", aliases: ["Mercedes", "Mercedes-AMG Petronas Motorsport"], logo: "mercedes-amg-petronas" },
    { slug: "ferrari", name: "Ferrari", aliases: ["Ferrari", "Scuderia Ferrari"], noLogo: NO_LOGO.ferrari },
    { slug: "red-bull-racing", name: "Red Bull Racing", aliases: ["Red Bull Racing", "Red Bull"], noLogo: NO_LOGO.redBull },
    { slug: "renault", name: "Renault", aliases: ["Renault", "Renault Sport", "Renault F1 Team"], noLogo: NO_LOGO.generic },
    { slug: "haas", name: "Haas F1 Team", aliases: ["Haas F1 Team", "Haas"], logo: "haas-f1-team" },
    { slug: "mclaren", name: "McLaren", aliases: ["McLaren", "McLaren F1 Team"], logo: "mclaren-speedmark" },
    { slug: "racing-point", name: "Racing Point", aliases: ["Racing Point", "SportPesa Racing Point F1 Team"], noLogo: NO_LOGO.generic },
    { slug: "alfa-romeo-racing", name: "Alfa Romeo Racing", aliases: ["Alfa Romeo Racing", "Alfa Romeo"], noLogo: NO_LOGO.generic },
    { slug: "toro-rosso", name: "Toro Rosso", aliases: ["Toro Rosso", "Scuderia Toro Rosso"], noLogo: NO_LOGO.generic },
    { slug: "williams", name: "Williams", aliases: ["Williams", "ROKiT Williams Racing"], noLogo: NO_LOGO.williams },
  ],
  2020: [
    { slug: "mercedes", name: "Mercedes", aliases: ["Mercedes", "Mercedes-AMG Petronas Motorsport"], logo: "mercedes-amg-petronas" },
    { slug: "ferrari", name: "Ferrari", aliases: ["Ferrari", "Scuderia Ferrari"], noLogo: NO_LOGO.ferrari },
    { slug: "red-bull-racing", name: "Red Bull Racing", aliases: ["Red Bull Racing", "Red Bull"], noLogo: NO_LOGO.redBull },
    { slug: "renault", name: "Renault", aliases: ["Renault", "Renault Sport", "Renault F1 Team", "Renault DP World F1 Team"], noLogo: NO_LOGO.generic },
    { slug: "haas", name: "Haas F1 Team", aliases: ["Haas F1 Team", "Haas"], logo: "haas-f1-team" },
    { slug: "mclaren", name: "McLaren", aliases: ["McLaren", "McLaren F1 Team"], logo: "mclaren-speedmark" },
    { slug: "racing-point", name: "Racing Point", aliases: ["Racing Point", "BWT Racing Point F1 Team"], logo: "bwt-racing-point" },
    { slug: "alfa-romeo-racing", name: "Alfa Romeo Racing", aliases: ["Alfa Romeo Racing", "Alfa Romeo"], noLogo: NO_LOGO.generic },
    { slug: "alphatauri", name: "AlphaTauri", aliases: ["AlphaTauri", "Scuderia AlphaTauri"], noLogo: NO_LOGO.generic },
    { slug: "williams", name: "Williams", aliases: ["Williams", "Williams Racing"], noLogo: NO_LOGO.williams },
  ],
  2021: [
    { slug: "mercedes", name: "Mercedes", aliases: ["Mercedes", "Mercedes-AMG Petronas Motorsport"], logo: "mercedes-amg-petronas" },
    { slug: "ferrari", name: "Ferrari", aliases: ["Ferrari", "Scuderia Ferrari"], noLogo: NO_LOGO.ferrari },
    { slug: "red-bull-racing", name: "Red Bull Racing", aliases: ["Red Bull Racing", "Red Bull"], noLogo: NO_LOGO.redBull },
    { slug: "alpine", name: "Alpine", aliases: ["Alpine", "Alpine F1 Team"], logo: "alpine-f1-team" },
    { slug: "haas", name: "Haas F1 Team", aliases: ["Haas F1 Team", "Haas"], logo: "haas-f1-team" },
    { slug: "mclaren", name: "McLaren", aliases: ["McLaren", "McLaren F1 Team"], logo: "mclaren-speedmark" },
    { slug: "aston-martin", name: "Aston Martin", aliases: ["Aston Martin", "Aston Martin F1 Team"], noLogo: NO_LOGO.astonMartin },
    { slug: "alfa-romeo-racing", name: "Alfa Romeo Racing", aliases: ["Alfa Romeo Racing", "Alfa Romeo"], noLogo: NO_LOGO.generic },
    { slug: "alphatauri", name: "AlphaTauri", aliases: ["AlphaTauri", "Scuderia AlphaTauri"], noLogo: NO_LOGO.generic },
    { slug: "williams", name: "Williams", aliases: ["Williams", "Williams Racing"], noLogo: NO_LOGO.williams },
  ],
  2022: [
    { slug: "mercedes", name: "Mercedes", aliases: ["Mercedes", "Mercedes-AMG Petronas F1 Team"], logo: "mercedes-amg-petronas" },
    { slug: "ferrari", name: "Ferrari", aliases: ["Ferrari", "Scuderia Ferrari"], noLogo: NO_LOGO.ferrari },
    { slug: "red-bull-racing", name: "Red Bull Racing", aliases: ["Red Bull Racing", "Red Bull"], noLogo: NO_LOGO.redBull },
    { slug: "alpine", name: "Alpine", aliases: ["Alpine", "Alpine F1 Team"], logo: "alpine-f1-team" },
    { slug: "haas", name: "Haas F1 Team", aliases: ["Haas F1 Team", "Haas"], logo: "haas-f1-team" },
    { slug: "mclaren", name: "McLaren", aliases: ["McLaren", "McLaren F1 Team"], logo: "mclaren-speedmark" },
    { slug: "aston-martin", name: "Aston Martin", aliases: ["Aston Martin", "Aston Martin F1 Team"], noLogo: NO_LOGO.astonMartin },
    { slug: "alfa-romeo", name: "Alfa Romeo", aliases: ["Alfa Romeo", "Alfa Romeo F1 Team ORLEN"], noLogo: NO_LOGO.generic },
    { slug: "alphatauri", name: "AlphaTauri", aliases: ["AlphaTauri", "Scuderia AlphaTauri"], noLogo: NO_LOGO.generic },
    { slug: "williams", name: "Williams", aliases: ["Williams", "Williams Racing"], noLogo: NO_LOGO.williams },
  ],
  2023: [
    { slug: "mercedes", name: "Mercedes", aliases: ["Mercedes", "Mercedes-AMG Petronas F1 Team"], logo: "mercedes-amg-petronas" },
    { slug: "ferrari", name: "Ferrari", aliases: ["Ferrari", "Scuderia Ferrari"], noLogo: NO_LOGO.ferrari },
    // The cached 2023 Spanish Grand Prix record calls the team "Red Bull".
    { slug: "red-bull-racing", name: "Red Bull Racing", aliases: ["Red Bull Racing", "Red Bull"], noLogo: NO_LOGO.redBull },
    // The cached 2023 Spanish Grand Prix record calls the team "Alpine F1 Team".
    { slug: "alpine", name: "Alpine", aliases: ["Alpine", "Alpine F1 Team"], logo: "alpine-f1-team" },
    { slug: "haas", name: "Haas F1 Team", aliases: ["Haas F1 Team", "Haas"], logo: "haas-f1-team" },
    { slug: "mclaren", name: "McLaren", aliases: ["McLaren", "McLaren F1 Team"], logo: "mclaren-speedmark" },
    { slug: "aston-martin", name: "Aston Martin", aliases: ["Aston Martin", "Aston Martin F1 Team"], noLogo: NO_LOGO.astonMartin },
    { slug: "alfa-romeo", name: "Alfa Romeo", aliases: ["Alfa Romeo", "Alfa Romeo F1 Team Stake"], logo: "alfa-romeo-stake" },
    { slug: "alphatauri", name: "AlphaTauri", aliases: ["AlphaTauri", "Scuderia AlphaTauri"], noLogo: NO_LOGO.generic },
    { slug: "williams", name: "Williams", aliases: ["Williams", "Williams Racing"], noLogo: NO_LOGO.williams },
  ],
  2024: [
    { slug: "mercedes", name: "Mercedes", aliases: ["Mercedes", "Mercedes-AMG Petronas F1 Team"], logo: "mercedes-amg-petronas" },
    { slug: "ferrari", name: "Ferrari", aliases: ["Ferrari", "Scuderia Ferrari"], noLogo: NO_LOGO.ferrari },
    { slug: "red-bull-racing", name: "Red Bull Racing", aliases: ["Red Bull Racing", "Red Bull"], noLogo: NO_LOGO.redBull },
    { slug: "alpine", name: "Alpine", aliases: ["Alpine", "Alpine F1 Team"], logo: "alpine-f1-team" },
    { slug: "haas", name: "Haas F1 Team", aliases: ["Haas F1 Team", "Haas"], logo: "haas-f1-team" },
    { slug: "mclaren", name: "McLaren", aliases: ["McLaren", "McLaren F1 Team"], logo: "mclaren-speedmark" },
    { slug: "aston-martin", name: "Aston Martin", aliases: ["Aston Martin", "Aston Martin F1 Team"], noLogo: NO_LOGO.astonMartin },
    { slug: "kick-sauber", name: "Kick Sauber", aliases: ["Kick Sauber", "Stake F1 Team Kick Sauber"], noLogo: NO_LOGO.kickSauber },
    { slug: "rb", name: "RB", aliases: ["RB", "Visa Cash App RB", "Visa Cash App RB Formula One Team"], noLogo: NO_LOGO.racingBulls },
    { slug: "williams", name: "Williams", aliases: ["Williams", "Williams Racing"], noLogo: NO_LOGO.williams },
  ],
  2025: [
    { slug: "mercedes", name: "Mercedes", aliases: ["Mercedes", "Mercedes-AMG Petronas F1 Team"], logo: "mercedes-amg-petronas" },
    { slug: "ferrari", name: "Ferrari", aliases: ["Ferrari", "Scuderia Ferrari"], noLogo: NO_LOGO.ferrari },
    { slug: "red-bull-racing", name: "Red Bull Racing", aliases: ["Red Bull Racing", "Red Bull"], noLogo: NO_LOGO.redBull },
    { slug: "alpine", name: "Alpine", aliases: ["Alpine", "Alpine F1 Team"], logo: "alpine-f1-team" },
    { slug: "haas", name: "Haas F1 Team", aliases: ["Haas F1 Team", "Haas"], logo: "haas-f1-team" },
    { slug: "mclaren", name: "McLaren", aliases: ["McLaren", "McLaren F1 Team"], logo: "mclaren-speedmark" },
    { slug: "aston-martin", name: "Aston Martin", aliases: ["Aston Martin", "Aston Martin F1 Team"], noLogo: NO_LOGO.astonMartin },
    { slug: "kick-sauber", name: "Kick Sauber", aliases: ["Kick Sauber", "Stake F1 Team Kick Sauber"], noLogo: NO_LOGO.kickSauber },
    { slug: "racing-bulls", name: "Racing Bulls", aliases: ["Racing Bulls", "Visa Cash App Racing Bulls F1 Team"], noLogo: NO_LOGO.racingBulls },
    { slug: "williams", name: "Williams", aliases: ["Williams", "Atlassian Williams F1 Team", "Atlassian Williams Racing"], logo: "atlassian-williams" },
  ],
  2026: [
    { slug: "mercedes", name: "Mercedes", aliases: ["Mercedes", "Mercedes-AMG Petronas F1 Team"], logo: "mercedes-2026" },
    { slug: "ferrari", name: "Ferrari", aliases: ["Ferrari", "Scuderia Ferrari"], noLogo: NO_LOGO.ferrari },
    { slug: "red-bull-racing", name: "Red Bull Racing", aliases: ["Red Bull Racing", "Red Bull"], noLogo: NO_LOGO.redBull },
    { slug: "alpine", name: "Alpine", aliases: ["Alpine", "Alpine F1 Team"], logo: "alpine-f1-team" },
    { slug: "haas", name: "Haas F1 Team", aliases: ["Haas F1 Team", "Haas"], logo: "tgr-haas-2026" },
    { slug: "mclaren", name: "McLaren", aliases: ["McLaren", "McLaren F1 Team"], logo: "mclaren-2026" },
    { slug: "aston-martin", name: "Aston Martin", aliases: ["Aston Martin", "Aston Martin F1 Team"], noLogo: NO_LOGO.astonMartin },
    { slug: "audi", name: "Audi", aliases: ["Audi", "Audi F1 Team", "Audi Revolut F1 Team"], logo: "audi-revolut-f1-team" },
    { slug: "cadillac", name: "Cadillac", aliases: ["Cadillac", "Cadillac F1 Team", "Cadillac Formula 1 Team"], noLogo: NO_LOGO.cadillac },
    { slug: "racing-bulls", name: "Racing Bulls", aliases: ["Racing Bulls", "Visa Cash App Racing Bulls F1 Team"], noLogo: NO_LOGO.racingBulls },
    { slug: "williams", name: "Williams", aliases: ["Williams", "Atlassian Williams F1 Team", "Atlassian Williams Racing"], noLogo: NO_LOGO.williams },
  ],
};

/** Lower-case, accent-free, punctuation-free team name used for alias matching. */
export function normaliseTeamName(team: string): string {
  return team
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

function colourSourceText(season: number, name: string, sessionId?: string): string {
  const c = SEASON_COLOURS[season]?.[name];
  if (!c) return "";
  const live = "Formula 1 live-timing TeamColor (FastF1 session.results)";
  if (sessionId && c.sessionOverrides?.[sessionId]) {
    return `${live}, ${sessionId.replace(/_/g, " ")}`;
  }
  if (season === 2026) {
    return `Owner-approved 2026 identity and timing colours. Timing colour equals the ${live} of ${c.sourceSession.replace(/_/g, " ")}.`;
  }
  return `${live}, ${c.sourceSession.replace(/_/g, " ")}. Identity colour equals timing colour (the only official value).`;
}

function build(season: number, spec: Spec, sessionId?: string): ConstructorIdentity {
  const base = SEASON_COLOURS[season]?.[spec.name];
  if (!base) throw new Error(`no colour record for ${spec.name} ${season}`);
  const colours = (sessionId && base.sessionOverrides?.[sessionId]) || base;
  const logo = spec.logo ? logoFor(spec.logo) : null;
  return {
    id: `${spec.slug}-${season}`,
    name: spec.name,
    seasons: [season, season],
    aliases: spec.aliases,
    identityColour: colours.identity,
    timingColour: colours.timing,
    colourSource: colourSourceText(season, spec.name, sessionId),
    logo,
    logoNote: logo ? null : (spec.noLogo ?? NO_LOGO.generic),
  };
}

const cache = new Map<string, ConstructorIdentity>();

/**
 * The constructor record for a season and a team name from the session record.
 * Returns null for an unknown team or season: the caller falls back to neutral styling and
 * no logo. `sessionId` selects the live-timing colour of a session whose value differs from
 * the season default (for example 2025 Qatar, or 2024 Bahrain).
 */
export function constructorFor(
  season: number,
  team: string,
  sessionId?: string,
): ConstructorIdentity | null {
  const specs = SEASON_SPECS[season];
  if (!specs) return null;
  const key = normaliseTeamName(team);
  const spec = specs.find((s) => s.aliases.some((a) => normaliseTeamName(a) === key));
  if (!spec) return null;
  const override = sessionId && SEASON_COLOURS[season]?.[spec.name]?.sessionOverrides?.[sessionId];
  const cacheKey = `${season}|${spec.slug}|${override ? sessionId : ""}`;
  let record = cache.get(cacheKey);
  if (!record) {
    record = build(season, spec, override ? sessionId : undefined);
    cache.set(cacheKey, record);
  }
  return record;
}

/** Every constructor-season record, using the season default colours. */
export function allConstructors(): ConstructorIdentity[] {
  return Object.keys(SEASON_SPECS)
    .map(Number)
    .flatMap((season) => SEASON_SPECS[season].map((s) => build(season, s)));
}

export { COLOUR_GAPS, LOGOS };
