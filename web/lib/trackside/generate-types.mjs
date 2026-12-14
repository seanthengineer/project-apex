// Generates lib/trackside/contract.gen.ts from the nine Trackside v1 JSON Schemas.
// Run with `npm run trackside:types` from web/. Never edit the generated file by hand.
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { compile } from "json-schema-to-typescript";

const here = path.dirname(fileURLToPath(import.meta.url));
const schemaDir = path.resolve(here, "../../../contracts/trackside/v1");
const outFile = path.resolve(here, "contract.gen.ts");

// Each schema file is self-contained, but they repeat shared definitions (Provenance, Reason, Lap,
// ...). Merge the definitions by name so every shared type is emitted exactly once.
const rootNames = {
  "Catalogue.schema.json": "CatalogueEnvelope",
  "Comparison.schema.json": "ComparisonEnvelope",
  "Failure.schema.json": "FailureEnvelope",
  "Job.schema.json": "JobEnvelope",
  "Observations.schema.json": "ObservationsEnvelope",
  "Reference.schema.json": "ReferenceEnvelope",
  "Selection.schema.json": "SelectionBody",
  "Series.schema.json": "SeriesEnvelope",
  "SessionDetails.schema.json": "SessionDetailsEnvelope",
};

// Pydantic adds an auto title to every property. Keep titles only on named definitions so the
// generator does not mint a named type for each enum or field.
//
// The schemas are Pydantic 2020-12 output, which json-schema-to-typescript does not fully model,
// so this also normalises three things:
//   1. prefixItems becomes a fixed-length tuple (items array).
//   2. An object keyed by an enum (propertyNames) becomes named properties. Role keys A and B are
//      always present on the wire; other enum-keyed maps (availability, channel values) are partial.
//   3. Every declared property is required: the contract says unknown nullable fields are present
//      as JSON null, and the synthetic fixture is checked to carry every key. Selection is the
//      request body and keeps its optional fields.
function normalise(node, isDefinitionRoot, keepOptional) {
  if (Array.isArray(node)) return node.map((item) => normalise(item, false, keepOptional));
  if (node === null || typeof node !== "object") return node;
  const out = {};
  for (const [key, value] of Object.entries(node)) {
    if (key === "title" && !isDefinitionRoot) continue;
    if (key === "default") continue;
    if (key === "prefixItems") {
      out.items = value.map((item) => normalise(item, false, keepOptional));
      out.additionalItems = false;
    } else if (key === "properties" || key === "$defs") {
      out[key] = Object.fromEntries(
        Object.entries(value).map(([name, child]) => [
          name,
          normalise(child, key === "$defs", keepOptional),
        ]),
      );
    } else {
      out[key] = normalise(value, false, keepOptional);
    }
  }
  if (out.type === "object" && out.propertyNames?.enum && out.additionalProperties) {
    const keys = out.propertyNames.enum;
    const valueSchema = out.additionalProperties;
    out.properties = Object.fromEntries(keys.map((name) => [name, valueSchema]));
    out.required = keys.every((name) => name === "A" || name === "B") ? keys : [];
    out.additionalProperties = false;
    delete out.propertyNames;
  } else if (out.type === "object" && out.properties && !keepOptional) {
    out.required = Object.keys(out.properties);
  }
  return out;
}

const definitions = {};
const files = readdirSync(schemaDir).filter((name) => name.endsWith(".schema.json")).sort();
for (const file of files) {
  const rootName = rootNames[file];
  if (!rootName) throw new Error(`No root name registered for ${file}`);
  const schema = JSON.parse(readFileSync(path.join(schemaDir, file), "utf8"));
  const { $defs = {}, ...root } = schema;
  for (const [name, definition] of Object.entries($defs)) {
    const next = normalise({ ...definition, title: name }, true, name === "SelectionBody");
    const previous = definitions[name];
    if (previous && JSON.stringify(previous) !== JSON.stringify(next)) {
      throw new Error(`Definition ${name} differs between schema files (seen again in ${file}).`);
    }
    definitions[name] = next;
  }
  definitions[rootName] = normalise({ ...root, title: rootName }, true, file === "Selection.schema.json");
}

const combined = {
  title: "TracksideContractV1",
  type: "object",
  additionalProperties: false,
  properties: Object.fromEntries(
    Object.values(rootNames).map((name) => [name, { $ref: `#/$defs/${name}` }]),
  ),
  $defs: definitions,
};

const banner =
  "/**\n" +
  " * GENERATED FILE. Do not edit by hand.\n" +
  " * Source: contracts/trackside/v1/*.schema.json\n" +
  " * Regenerate with `npm run trackside:types` from web/.\n" +
  " */";

const output = await compile(combined, "TracksideContractV1", {
  bannerComment: banner,
  additionalProperties: false,
  unreachableDefinitions: true,
  strictIndexSignatures: false,
  format: true,
});

writeFileSync(outFile, output.replace(/\r\n/g, "\n"));
console.log(`Wrote ${path.relative(process.cwd(), outFile)}`);
