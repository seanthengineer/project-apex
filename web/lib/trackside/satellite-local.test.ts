import { readFileSync } from "node:fs";

import { expect, it } from "vitest";

import type { Reference } from "./contract";
import { makeProjector } from "./geometry";
import { makeSatellitePlan, measureSatelliteRegistration } from "./satellite";

const cachePath = process.env.TRACKSIDE_REGISTRATION_REFERENCE_FILE;
const controlsPath = process.env.TRACKSIDE_REGISTRATION_CONTROLS_FILE;

it.skipIf(!cachePath && !controlsPath)("audits local controls against the exact cached provider reference", () => {
  if (!cachePath || !controlsPath) throw new Error("Set both registration input paths.");
  const { payload: reference }: { payload: Reference } = JSON.parse(readFileSync(cachePath, "utf8"));
  const controls = readFileSync(controlsPath, "utf8");
  const residuals = measureSatelliteRegistration(reference, controls);
  console.info(JSON.stringify({ referenceId: reference.reference_id, ...residuals }));
  expect(residuals?.accepted).toBe(true);
  // The stub is only used to count URLs that would be needed. This does not make any requests.
  const tileCounts = [370, 620, 870].map((h) => {
    const projector = makeProjector(reference.line, reference.rotation_deg, { w: 1000, h, pad: 80 });
    const plan = makeSatellitePlan(reference, projector, "stub-scope-key", controls);
    expect(plan).not.toBeNull();
    return { h, count: plan!.tiles.length, level: plan!.tiles[0].level };
  });
  console.info(JSON.stringify({ tileCounts }));
});
