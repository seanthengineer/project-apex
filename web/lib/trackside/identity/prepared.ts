import registry from "./constructor-registry.json";
import { normaliseTeamName } from "./constructors";

export type PreparedConstructor = (typeof registry.constructors)[number];

const byName = new Map<string, Set<string>>();
const byProviderId = new Map<string, Set<string>>();
const providerIds: Readonly<Record<string, string[]>> = registry.providerIds["ergast/jolpica constructorId"];

function indexAlias(index: Map<string, Set<string>>, alias: string, lineage: string) {
  const key = normaliseTeamName(alias);
  const matches = index.get(key) ?? new Set<string>();
  matches.add(lineage);
  index.set(key, matches);
}

for (const constructor of registry.constructors) {
  for (const alias of [constructor.displayName, ...constructor.aliases])
    indexAlias(byName, alias, constructor.lineage);
  for (const id of providerIds[constructor.id] ?? [])
    indexAlias(byProviderId, id, constructor.lineage);
}

/** Display artwork follows the approved lineage. Official session colours remain separate. */
export function preparedConstructorFor(season: number, team: string): PreparedConstructor | null {
  const key = normaliseTeamName(team);
  const matches = byName.get(key) ?? byProviderId.get(key);
  if (matches?.size !== 1) return null;
  const entries = registry.constructors.filter(
    (constructor) => matches.has(constructor.lineage)
      && season >= constructor.seasons.from
      && season <= constructor.seasons.to,
  );
  return entries.length === 1 ? entries[0] : null;
}
