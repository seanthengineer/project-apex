import { describe, expect, it } from "vitest";

import type { LapSeries, RefPoint, SeriesPoint } from "./contract";
import { covered, makeProjector, roleStationAt, stationToXY, valueAt } from "./geometry";

// A 400 m square lap that starts and ends at (0, 0), as in the synthetic reference.
const SQUARE: RefPoint[] = [
  { station_m: 0, x_m: 0, y_m: 0 },
  { station_m: 100, x_m: 100, y_m: 0 },
  { station_m: 200, x_m: 100, y_m: 100 },
  { station_m: 300, x_m: 0, y_m: 100 },
  { station_m: 400, x_m: 0, y_m: 0 },
];

describe("stationToXY", () => {
  it("interpolates along the line and reports the segment heading", () => {
    const p = stationToXY(SQUARE, 50);
    expect(p).not.toBeNull();
    expect(p!.x).toBeCloseTo(50);
    expect(p!.y).toBeCloseTo(0);
    expect(p!.heading).toBeCloseTo(0);
    const q = stationToXY(SQUARE, 150)!;
    expect(q.x).toBeCloseTo(100);
    expect(q.y).toBeCloseTo(50);
    expect(q.heading).toBeCloseTo(Math.PI / 2);
    const r = stationToXY(SQUARE, 250)!;
    expect(r.x).toBeCloseTo(50);
    expect(r.heading).toBeCloseTo(Math.PI);
  });

  it("wraps at the lap length", () => {
    const a = stationToXY(SQUARE, 450)!;
    expect(a.x).toBeCloseTo(50);
    expect(a.y).toBeCloseTo(0);
    const b = stationToXY(SQUARE, -50)!;
    expect(b.x).toBeCloseTo(0);
    expect(b.y).toBeCloseTo(50);
    const c = stationToXY(SQUARE, 400)!;
    expect(c.x).toBeCloseTo(0);
    expect(c.y).toBeCloseTo(0);
  });

  it("returns null for an empty or degenerate line and for a non-finite station", () => {
    expect(stationToXY([], 10)).toBeNull();
    expect(stationToXY([{ station_m: 0, x_m: 1, y_m: 1 }], 10)).toBeNull();
    expect(stationToXY(SQUARE, Number.NaN)).toBeNull();
  });

  it("closes an open polyline back to its first point when a lap length is given", () => {
    const open = SQUARE.slice(0, 4);
    const p = stationToXY(open, 350, 400)!;
    expect(p.x).toBeCloseTo(0);
    expect(p.y).toBeCloseTo(50);
  });
});

describe("makeProjector", () => {
  const box = { w: 220, h: 120, pad: 10 };

  it("fits the line inside the padded box with a uniform scale and north up", () => {
    const proj = makeProjector(SQUARE, 0, box);
    const [x0, y0] = proj.toScreen(0, 0);
    const [x1, y1] = proj.toScreen(100, 100);
    // 100 m square in a 200 x 100 drawable area: scale 1.0, centred horizontally.
    expect(Math.abs(x1 - x0)).toBeCloseTo(100);
    expect(Math.abs(y1 - y0)).toBeCloseTo(100);
    expect(y1).toBeLessThan(y0); // larger provider y is higher on screen
    expect(x1).toBeGreaterThan(x0);
    const all = SQUARE.map((p) => proj.toScreen(p.x_m, p.y_m));
    for (const [x, y] of all) {
      expect(x).toBeGreaterThanOrEqual(box.pad - 1e-9);
      expect(x).toBeLessThanOrEqual(box.w - box.pad + 1e-9);
      expect(y).toBeGreaterThanOrEqual(box.pad - 1e-9);
      expect(y).toBeLessThanOrEqual(box.h - box.pad + 1e-9);
    }
    expect(proj.box).toEqual({ w: 220, h: 120 });
  });

  it("rotates counter-clockwise by rotation_deg before fitting", () => {
    const line: RefPoint[] = [
      { station_m: 0, x_m: 0, y_m: 0 },
      { station_m: 100, x_m: 100, y_m: 0 },
    ];
    const proj = makeProjector(line, 90, { w: 120, h: 120, pad: 10 });
    const [ax, ay] = proj.toScreen(0, 0);
    const [bx, by] = proj.toScreen(100, 0);
    // after a 90 degree CCW turn the +x segment points north, which is up the screen
    expect(bx).toBeCloseTo(ax);
    expect(by).toBeLessThan(ay);
  });

  it("converts a provider heading to a screen heading", () => {
    const proj = makeProjector(SQUARE, 0, box);
    // north in the provider frame is up the screen: SVG angle -90 degrees
    expect(proj.screenHeading(Math.PI / 2)).toBeCloseTo(-Math.PI / 2);
    const rot = makeProjector(SQUARE, 90, box);
    // a +x heading rotated 90 degrees CCW points north
    expect(rot.screenHeading(0)).toBeCloseTo(-Math.PI / 2);
  });

  it("copes with an empty line", () => {
    const proj = makeProjector([], 0, box);
    const [x, y] = proj.toScreen(5, 5);
    expect(Number.isFinite(x)).toBe(true);
    expect(Number.isFinite(y)).toBe(true);
  });
});

// ---------------------------------------------------------------- series fixtures

function pt(
  elapsed: number | null,
  station: number | null,
  values: SeriesPoint["values"] = {},
  breaks: SeriesPoint["break_before"] = [],
): SeriesPoint {
  return { station_m: station, elapsed_ms: elapsed, values, break_before: breaks };
}

describe("covered", () => {
  const s: LapSeries = {
    lap_id: "x",
    coverage: { position: [[0, 100], [200, 300]], gear: [] },
    points: [],
  };
  it("is true only inside a listed interval, ends inclusive", () => {
    expect(covered(s, "position", 0)).toBe(true);
    expect(covered(s, "position", 100)).toBe(true);
    expect(covered(s, "position", 150)).toBe(false);
    expect(covered(s, "position", 250)).toBe(true);
    expect(covered(s, "position", 301)).toBe(false);
  });
  it("is false for unsupported or unlisted channels", () => {
    expect(covered(s, "gear", 10)).toBe(false);
    expect(covered(s, "speed_kmh", 10)).toBe(false);
  });
});

describe("roleStationAt", () => {
  // Elapsed series with a position gap between 2000 and 4000 ms.
  const gapped: LapSeries = {
    lap_id: "B",
    coverage: { position: [[0, 2000], [4000, 6000]] },
    points: [
      pt(0, 0),
      pt(400, 50),
      pt(2000, 200),
      pt(4000, 300, {}, ["position"]),
      pt(4400, 340),
      pt(6000, 400),
    ],
  };

  it("interpolates station between adjacent covered points", () => {
    const r = roleStationAt(gapped, 200);
    expect(r.finished).toBe(false);
    expect(r.stationM).toBeCloseTo(25);
    expect(roleStationAt(gapped, 4200).stationM).toBeCloseTo(320);
  });

  it("returns the sample itself on an exact timestamp", () => {
    expect(roleStationAt(gapped, 400).stationM).toBe(50);
    expect(roleStationAt(gapped, 4000).stationM).toBe(300);
  });

  it("roleStationAt null inside position gap and across break_before position", () => {
    expect(roleStationAt(gapped, 3000).stationM).toBeNull();
    expect(roleStationAt(gapped, 3000).finished).toBe(false);
    // a series whose coverage claims continuity but the later point breaks position
    const broken: LapSeries = {
      lap_id: "B",
      coverage: { position: [[0, 1000]] },
      points: [pt(0, 0), pt(500, 40, {}, ["position"]), pt(1000, 90)],
    };
    expect(roleStationAt(broken, 250).stationM).toBeNull();
    expect(roleStationAt(broken, 750).stationM).toBeCloseTo(65);
  });

  it("does not bridge samples more than 600 ms apart", () => {
    const sparse: LapSeries = {
      lap_id: "S",
      coverage: { position: [[0, 2000]] },
      points: [pt(0, 0), pt(700, 70), pt(2000, 200)],
    };
    expect(roleStationAt(sparse, 300).stationM).toBeNull();
    expect(roleStationAt(sparse, 1000).stationM).toBeNull();
    const exactlyLimit: LapSeries = {
      lap_id: "S",
      coverage: { position: [[0, 600]] },
      points: [pt(0, 0), pt(600, 60)],
    };
    expect(roleStationAt(exactlyLimit, 300).stationM).toBeCloseTo(30);
  });

  it("requires station values on both bracketing points", () => {
    const s: LapSeries = {
      lap_id: "S",
      coverage: { position: [[0, 800]] },
      points: [pt(0, 0), pt(400, null), pt(800, 80)],
    };
    expect(roleStationAt(s, 200).stationM).toBeNull();
    expect(roleStationAt(s, 600).stationM).toBeNull();
    expect(roleStationAt(s, 400).stationM).toBeNull();
  });

  it("never interpolates across a decrease larger than half a lap", () => {
    const s: LapSeries = {
      lap_id: "W",
      coverage: { position: [[0, 800]] },
      points: [pt(0, 380), pt(400, 10), pt(800, 60)],
    };
    expect(roleStationAt(s, 200, 400).stationM).toBeNull();
    expect(roleStationAt(s, 600, 400).stationM).toBeCloseTo(35);
    // without a lap length the series maximum stands in for it
    expect(roleStationAt(s, 200).stationM).toBeNull();
  });

  it("is null before the first sample", () => {
    const s: LapSeries = {
      lap_id: "S",
      coverage: { position: [[100, 500]] },
      points: [pt(100, 5), pt(500, 50)],
    };
    expect(roleStationAt(s, 50)).toEqual({ stationM: null, finished: false });
  });

  it("finished after coverage end", () => {
    const short: LapSeries = {
      lap_id: "S",
      coverage: { position: [[0, 1000]] },
      points: [pt(0, 0), pt(500, 50), pt(1000, 100)],
    };
    // Just before its own last sample it is still located; at the sample it reads Finished.
    expect(roleStationAt(short, 999)).toEqual({ stationM: expect.closeTo(99.9, 1), finished: false });
    const after = roleStationAt(short, 1200);
    expect(after.finished).toBe(true);
    expect(after.stationM).toBeNull();
    // beyond coverage but points continue: not finished until the points end too
    const ragged: LapSeries = {
      lap_id: "S",
      coverage: { position: [[0, 500]] },
      points: [pt(0, 0), pt(500, 50), pt(900, 90)],
    };
    expect(roleStationAt(ragged, 700).finished).toBe(false);
    expect(roleStationAt(ragged, 1000).finished).toBe(true);
  });

  it("reads Finished at exactly its own last sample (the backend's elapsed_end_ms is the largest sample time)", () => {
    // The longer lap's last sample time equals elapsed_end_ms: playback ends exactly there.
    const longer: LapSeries = {
      lap_id: "L",
      coverage: { position: [[0, 1200]] },
      points: [pt(0, 0), pt(600, 60), pt(1200, 120)],
    };
    expect(roleStationAt(longer, 1200)).toEqual({ stationM: null, finished: true });
    expect(roleStationAt(longer, 1199).finished).toBe(false);
    // A series with no position coverage at all still finishes at its last sample.
    const uncovered: LapSeries = { lap_id: "U", coverage: {}, points: [pt(0, 0), pt(500, 50)] };
    expect(roleStationAt(uncovered, 500).finished).toBe(true);
    expect(roleStationAt(uncovered, 499).finished).toBe(false);
  });

  it("is neither finished nor located for an empty series", () => {
    expect(roleStationAt({ lap_id: "E", coverage: {}, points: [] }, 100)).toEqual({
      stationM: null,
      finished: false,
    });
  });
});

describe("valueAt", () => {
  const s: LapSeries = {
    lap_id: "A",
    coverage: {
      speed_kmh: [[0, 1000], [2000, 3000]],
      gear: [[0, 3000]],
      brake: [[0, 3000]],
      rpm: [[0, 3000]],
    },
    points: [
      pt(0, 0, { speed_kmh: 100, gear: 3, brake: true, rpm: 9000 }),
      pt(500, 40, { speed_kmh: 200, gear: 4, brake: false, rpm: null }),
      pt(1000, 80, { speed_kmh: 220, gear: 4, brake: false, rpm: 9500 }),
      pt(2000, 150, { speed_kmh: 240, gear: 5, brake: false, rpm: 9700 }, ["speed_kmh"]),
      pt(2400, 190, { speed_kmh: null, gear: 5, brake: false, rpm: 9800 }),
      pt(3000, 230, { speed_kmh: 260, gear: 6, brake: false, rpm: 9900 }),
    ],
  };

  it("valueAt discrete uses previous sample, continuous never bridges null", () => {
    // discrete holds the latest sample at or before the axis value
    expect(valueAt(s, 250, "gear", "discrete")).toBe(3);
    expect(valueAt(s, 500, "gear", "discrete")).toBe(4);
    expect(valueAt(s, 999, "gear", "discrete")).toBe(4);
    expect(valueAt(s, 250, "brake", "discrete")).toBe(true);
    expect(valueAt(s, 600, "brake", "discrete")).toBe(false);
    // continuous interpolates between adjacent non-null samples
    expect(valueAt(s, 250, "speed_kmh", "continuous")).toBeCloseTo(150);
    // a null sample on either side of the bracket gives null, never a bridge
    expect(valueAt(s, 250, "rpm", "continuous")).toBeNull();
    expect(valueAt(s, 750, "rpm", "continuous")).toBeNull();
    expect(valueAt(s, 2200, "speed_kmh", "continuous")).toBeNull();
    expect(valueAt(s, 2700, "speed_kmh", "continuous")).toBeNull();
  });

  it("returns an exact sample value, including a null one as null", () => {
    expect(valueAt(s, 500, "speed_kmh", "continuous")).toBe(200);
    expect(valueAt(s, 500, "rpm", "continuous")).toBeNull();
    expect(valueAt(s, 500, "rpm", "discrete")).toBeNull();
  });

  it("is null outside that channel's coverage", () => {
    expect(valueAt(s, 1500, "speed_kmh", "continuous")).toBeNull();
    expect(valueAt(s, 1500, "speed_kmh", "discrete")).toBeNull();
    expect(valueAt(s, 1500, "gear", "discrete")).toBe(4);
    expect(valueAt(s, 5000, "gear", "discrete")).toBeNull();
    expect(valueAt(s, -10, "gear", "discrete")).toBeNull();
  });

  it("never interpolates across a break_before for that key", () => {
    const b: LapSeries = {
      lap_id: "A",
      coverage: { speed_kmh: [[0, 1000]], gear: [[0, 1000]] },
      points: [
        pt(0, 0, { speed_kmh: 100, gear: 3 }),
        pt(500, 40, { speed_kmh: 200, gear: 4 }, ["speed_kmh"]),
        pt(1000, 80, { speed_kmh: 300, gear: 4 }),
      ],
    };
    expect(valueAt(b, 250, "speed_kmh", "continuous")).toBeNull();
    expect(valueAt(b, 750, "speed_kmh", "continuous")).toBeCloseTo(250);
    // a break on another key does not affect this one
    expect(valueAt(b, 250, "gear", "discrete")).toBe(3);
  });

  it("does not hold a discrete sample across a break_before for that key", () => {
    const b: LapSeries = {
      lap_id: "A",
      coverage: { gear: [[0, 1000]], brake: [[0, 1000]] },
      points: [
        pt(0, 0, { gear: 3, brake: true }),
        pt(500, 40, { gear: 4, brake: false }, ["gear"]),
        pt(1000, 80, { gear: 4, brake: false }),
      ],
    };
    expect(valueAt(b, 250, "gear", "discrete")).toBeNull();
    expect(valueAt(b, 0, "gear", "discrete")).toBe(3);
    expect(valueAt(b, 500, "gear", "discrete")).toBe(4);
    expect(valueAt(b, 750, "gear", "discrete")).toBe(4);
    // brake has no break: it is held as before
    expect(valueAt(b, 250, "brake", "discrete")).toBe(true);
  });

  it("treats a series with a non-numeric first elapsed value as a distance series", () => {
    const d: LapSeries = {
      lap_id: "A",
      coverage: { speed_kmh: [[0, 100]] },
      points: [pt(null, 0, { speed_kmh: 100 }), pt(null, 100, { speed_kmh: 200 })],
    };
    expect(valueAt(d, 50, "speed_kmh", "continuous")).toBeCloseTo(150);
  });

  it("does not bridge samples more than 600 ms apart on the elapsed axis", () => {
    const far: LapSeries = {
      lap_id: "A",
      coverage: { speed_kmh: [[0, 2000]] },
      points: [pt(0, 0, { speed_kmh: 100 }), pt(1000, 80, { speed_kmh: 200 })],
    };
    expect(valueAt(far, 500, "speed_kmh", "continuous")).toBeNull();
  });

  it("works on a distance-axis series", () => {
    const d: LapSeries = {
      lap_id: "A",
      coverage: { speed_kmh: [[0, 100]], gear: [[0, 100]] },
      points: [
        pt(null, 0, { speed_kmh: 100, gear: 3 }),
        pt(null, 50, { speed_kmh: 200, gear: 4 }),
        pt(null, 100, { speed_kmh: 160, gear: 4 }),
      ],
    };
    expect(valueAt(d, 25, "speed_kmh", "continuous")).toBeCloseTo(150);
    expect(valueAt(d, 75, "speed_kmh", "continuous")).toBeCloseTo(180);
    expect(valueAt(d, 25, "gear", "discrete")).toBe(3);
    expect(valueAt(d, 50, "gear", "discrete")).toBe(4);
  });

  it("returns null for a boolean in a continuous read and for an empty series", () => {
    expect(valueAt(s, 250, "brake", "continuous")).toBeNull();
    expect(valueAt({ lap_id: "E", coverage: {}, points: [] }, 0, "gear", "discrete")).toBeNull();
  });
});
