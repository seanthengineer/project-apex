import { readFileSync, readdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

import { expect, it } from "vitest";

import type { Reference } from "@/lib/trackside/contract";
import { makeProjector } from "@/lib/trackside/geometry";
import { makeSatellitePlan } from "@/lib/trackside/satellite";

import { automaticSatelliteRegistration } from "./layout-registration";

const audit = process.env.TRACKSIDE_AUTOMATIC_IMAGERY_AUDIT;

it.skipIf(!audit)("audits automatic imagery against the local provider reference stores", async () => {
  if (!audit) return;
  const settings: { directories: string[]; coldReference: string; output: string; manifestDirectory?: string } =
    JSON.parse(readFileSync(audit, "utf8"));
  const references = new Map<string, Reference>();
  const cold: Reference = JSON.parse(readFileSync(settings.coldReference, "utf8")).data;
  references.set(cold.reference_id, cold);
  for (const directory of settings.directories) {
    for (const file of readdirSync(directory).filter((name) => name.endsWith(".json"))) {
      const reference: Reference = JSON.parse(readFileSync(join(directory, file), "utf8")).payload;
      references.set(reference.reference_id, reference);
    }
  }
  const report = [];
  for (const reference of references.values()) {
    const started = performance.now();
    const match = await automaticSatelliteRegistration(reference);
    const matchMs = Math.round((performance.now() - started) * 10) / 10;
    const projector = makeProjector(reference.line, reference.rotation_deg, { w: 1000, h: 620, pad: 80 });
    const planned = match && makeSatellitePlan(reference, projector, "stub-validation-key", JSON.stringify([match]));
    report.push({ session: reference.session_id, reference: reference.reference_id,
      match: !!planned, matchMs, p95M: match?.visualEvidence.p95M, maxM: match?.visualEvidence.maxM,
      archiveRelease: match?.archiveRelease });
    if (planned && settings.manifestDirectory && /^ref-[a-f0-9]{32}$/.test(reference.reference_id)) {
      writeFileSync(join(settings.manifestDirectory, `${reference.reference_id}.json`), JSON.stringify([match]));
    }
    if (reference.reference_id === cold.reference_id) {
      expect(planned?.tiles.length).toBeGreaterThan(0);
      writeFileSync(join(settings.output, "cold-imagery-manifest.json"), JSON.stringify([match]));
    }
  }
  writeFileSync(join(settings.output, "automatic-coverage.json"), JSON.stringify(report, null, 2));
}, 30_000);
