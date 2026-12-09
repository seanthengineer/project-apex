/**
 * M02 research chapter: the build-time loader.
 *
 * Every number the chapter prints comes from one of three places:
 *   - RECORDED: the M02 research record (docs/research/m02b/report.md and the
 *     M02a report), restated in model.ts RECORD with its source;
 *   - RESULT TABLES: the reviewed M02b outputs committed in
 *     docs/research/m02b/results/, read here, unchanged, at build time;
 *   - M01 EXTRACT: the two Suzuka laps already checked by components/m01/facts.ts.
 * loadM02() recomputes each recorded value that the result tables can
 * reproduce and throws if one disagrees, so the page cannot render a drifted
 * number. Server only: it reads files.
 */
import { readFileSync } from "node:fs";
import path from "node:path";
import {
  METHOD_CODES,
  RECORD,
  type CoverageRow,
  type HeldOutEvent,
  type Line,
  type M02Data,
  type Method,
  type MethodSummary,
  type SyntheticLap,
} from "./model";

const RESULTS = path.join(process.cwd(), "..", "docs", "research", "m02b", "results");

/** The committed result tables the chapter reads, for provenance. */
export const RESULT_FILES = [
  "suzuka_heldout_all_methods.csv",
  "suzuka_eligibility.csv",
  "suzuka_anchor_noise.csv",
  "synthetic_methods.csv",
] as const;

type Row = Record<string, string>;

function readCsv(name: (typeof RESULT_FILES)[number]): Row[] {
  const text = readFileSync(path.join(RESULTS, name), "utf-8").replace(/\r\n/g, "\n").trim();
  const [head, ...lines] = text.split("\n");
  const cols = head.split(",");
  return lines.map((line, i) => {
    const cells = line.split(",");
    if (cells.length !== cols.length) throw new Error(`M02 chapter: ${name} row ${i + 2} has ${cells.length} fields, expected ${cols.length}`);
    return Object.fromEntries(cols.map((c, k) => [c, cells[k]]));
  });
}

function check(label: string, ok: boolean) {
  if (!ok) throw new Error(`M02 chapter data does not reproduce the recorded value: ${label}`);
}

/**
 * |a - b| within the rounding of the recorded value. The report rounds some
 * values twice (C's mean, -20.495 ms, printed -20.5 in a table and then -21),
 * so the tolerance is 0.55 of a unit in the last printed digit, not 0.5.
 */
function near(a: number, recorded: number, label: string) {
  const s = String(recorded);
  const dp = s.includes(".") ? s.split(".")[1].length : 0;
  check(`${label}: ${a.toFixed(3)} against ${recorded}`, Math.abs(a - recorded) <= 0.55 * 10 ** -dp + 1e-9);
}

const mean = (xs: number[]) => xs.reduce((p, q) => p + q, 0) / xs.length;
const sd = (xs: number[]) => {
  const m = mean(xs);
  return Math.sqrt(xs.reduce((p, q) => p + (q - m) ** 2, 0) / (xs.length - 1));
};
/** Linear-interpolation quantile, as numpy's default. */
const quantile = (xs: number[], q: number) => {
  const a = [...xs].sort((p, r) => p - r);
  const h = (a.length - 1) * q;
  const lo = Math.floor(h);
  return a[lo] + (a[Math.min(lo + 1, a.length - 1)] - a[lo]) * (h - lo);
};
const corr = (xs: number[], ys: number[]) => {
  const mx = mean(xs);
  const my = mean(ys);
  let sxy = 0;
  let sxx = 0;
  let syy = 0;
  xs.forEach((x, i) => {
    sxy += (x - mx) * (ys[i] - my);
    sxx += (x - mx) ** 2;
    syy += (ys[i] - my) ** 2;
  });
  return sxy / Math.sqrt(sxx * syy);
};

let cached: M02Data | null = null;

export function loadM02(): M02Data {
  if (cached) return cached;

  /* ------------------------------------------------ held-out timing lines */
  const held = readCsv("suzuka_heldout_all_methods.csv");
  check("held-out rows", held.length === 1400);
  const byKey = new Map<string, HeldOutEvent>();
  const gapSd = new Map<string, number>();
  for (const r of held) {
    const method = r.method as Method;
    check(`known method ${r.method}`, (METHOD_CODES as readonly string[]).includes(method));
    const line = r.line.toUpperCase() as Line;
    const key = `${r.drv}|${r.lap}|${line}`;
    let ev = byKey.get(key);
    if (!ev) {
      ev = { drv: r.drv, lap: Number(r.lap), line, err: {} as Record<Method, number>, sdModel: NaN };
      byKey.set(key, ev);
    }
    const e = Number(r.err_ms);
    check(`finite error ${key} ${method}`, Number.isFinite(e));
    ev.err[method] = e;
    if (method === "E-path") {
      ev.sdModel = Number(r.sd_ms);
      gapSd.set(key, Number(r.gap_sd_ms));
    }
  }
  const events = [...byKey.values()];
  check("200 withheld crossings", events.length === RECORD.paired.events);
  check("every crossing has all seven methods", events.every((e) => METHOD_CODES.every((m) => m in e.err)));
  check("100 laps in the held-out test", new Set(events.map((e) => `${e.drv}|${e.lap}`)).size === RECORD.eligibility.eligible);

  const summary: MethodSummary[] = METHOD_CODES.map((code) => {
    const all = events.map((e) => e.err[code]);
    const s1 = events.filter((e) => e.line === "S1").map((e) => e.err[code]);
    const s2 = events.filter((e) => e.line === "S2").map((e) => e.err[code]);
    const absE = all.map(Math.abs);
    const [rSd, rLo, rHi] = RECORD.heldOutSd[code];
    const [rMean, rS1, rS2, rP90, rMax] = RECORD.heldOutRow[code];
    const out: MethodSummary = {
      code,
      n: all.length,
      mean: mean(all),
      sd: sd(all),
      sdLo: rLo,
      sdHi: rHi,
      biasS1: mean(s1),
      biasS2: mean(s2),
      p90: quantile(absE, 0.9),
      max: Math.max(...absE),
    };
    near(out.sd, rSd, `${code} held-out SD`);
    near(out.mean, rMean, `${code} mean error`);
    near(out.biasS1, rS1, `${code} S1 bias`);
    near(out.biasS2, rS2, `${code} S2 bias`);
    near(out.p90, rP90, `${code} p90 |e|`);
    near(out.max, rMax, `${code} max |e|`);
    return out;
  });
  const ePath = summary.find((m) => m.code === "E-path")!;
  near(ePath.biasS2, RECORD.ePathS2Bias[0], "E-path S2 bias, one decimal");

  /* ------------------------------------------------ paired E-path against D */
  const D = events.map((e) => e.err.D);
  const E = events.map((e) => e.err["E-path"]);
  const C = events.map((e) => e.err.C);
  const ePathCloser = events.filter((e) => Math.abs(e.err["E-path"]) < Math.abs(e.err.D)).length;
  check("E-path closer on 79 of 200", ePathCloser === RECORD.paired.ePathCloser);
  const pairedCorr = { DvE: corr(D, E), EvC: corr(E, C), DvC: corr(D, C) };
  near(pairedCorr.DvE, RECORD.corr.DvE, "correlation D, E-path");
  near(pairedCorr.EvC, RECORD.corr.EvC, "correlation E-path, C");
  near(pairedCorr.DvC, RECORD.corr.DvC, "correlation D, C");
  // The bootstrap intervals are recorded, not recomputed; their point estimates are checked.
  const rms = (xs: number[]) => Math.sqrt(mean(xs.map((x) => x * x)));
  near(sd(E) - sd(D), RECORD.paired.sd[0], "paired SD difference");
  near(rms(E) - rms(D), RECORD.paired.rms[0], "paired RMS difference");
  near(mean(E.map(Math.abs)) - mean(D.map(Math.abs)), RECORD.paired.meanAbs[0], "paired mean |e| difference");

  /* ------------------------------------------------ uncertainty calibration */
  const keyOf = (e: HeldOutEvent) => `${e.drv}|${e.lap}|${e.line}`;
  const zModel = events.map((e) => e.err["E-path"] / e.sdModel);
  const zGap = events.map((e) => e.err["E-path"] / Math.hypot(e.sdModel, gapSd.get(keyOf(e))!));
  const share = (z: number[], k: number) => z.filter((v) => Math.abs(v) < k).length / z.length;
  const modelOnly: CoverageRow = {
    label: "Model SD only",
    sigmaEps: null,
    n: events.length,
    within1: share(zModel, 1),
    within2: share(zModel, 2),
    errSd: ePath.sd,
  };
  const withGap: CoverageRow = { ...modelOnly, label: "Model SD and gap term", within1: share(zGap, 1), within2: share(zGap, 2) };
  near(modelOnly.within1, RECORD.coverage.modelOnly[0], "coverage within 1 SD, model only");
  near(modelOnly.within2, RECORD.coverage.modelOnly[1], "coverage within 2 SD, model only");
  check("coverage with the gap term (recorded to the whole per cent)", Math.abs(withGap.within1 - RECORD.coverage.withGap[0]) <= 0.0051 && Math.abs(withGap.within2 - RECORD.coverage.withGap[1]) <= 0.0051);
  near(quantile(events.map((e) => e.sdModel), 0.5), RECORD.coverage.medianModelSd, "median model SD");

  const soft = readCsv("suzuka_anchor_noise.csv").map((r): CoverageRow => ({
    label: "Soft anchors, model SD with the empirical term",
    sigmaEps: Number(r.s_anchor_ms),
    n: Number(r.n),
    within1: Number(r.cover1),
    within2: Number(r.cover2),
    errSd: Number(r.sd),
  }));
  check("four calibration rows", soft.length === RECORD.soft.length);
  soft.forEach((row, i) => {
    const rec = RECORD.soft[i];
    check(`calibration row ${i} term`, row.sigmaEps === rec.sigmaEps && row.n === 100);
    near(row.errSd, rec.sd, `calibration row ${i} SD`);
    near(row.within1, rec.within1, `calibration row ${i} within 1 SD`);
    near(row.within2, rec.within2, `calibration row ${i} within 2 SD`);
  });

  /* ------------------------------------------------ synthetic known answers */
  const synRows = readCsv("synthetic_methods.csv");
  const synByLap = new Map<number, SyntheticLap>();
  for (const r of synRows) {
    const lap = Number(r.lap);
    const m = r.method as Method;
    check(`synthetic method ${r.method}`, (METHOD_CODES as readonly string[]).includes(m));
    const entry = synByLap.get(lap) ?? { lap, rms: {} as Record<Method, number> };
    entry.rms[m] = Number(r.rms_ms);
    synByLap.set(lap, entry);
  }
  const synthetic = [...synByLap.values()].sort((a, b) => a.lap - b.lap);
  check("24 synthetic laps", synthetic.length === 24 && synthetic.every((l) => METHOD_CODES.every((m) => m in l.rms)));
  const syntheticMean = Object.fromEntries(
    METHOD_CODES.map((m) => {
      const v = mean(synthetic.map((l) => l.rms[m]));
      near(v, RECORD.syntheticRms[m], `${m} synthetic per-lap RMS`);
      return [m, v];
    }),
  ) as Record<Method, number>;

  /* ------------------------------------------------ eligibility */
  const elig = readCsv("suzuka_eligibility.csv");
  const ok = elig.filter((r) => r.eligible === "True");
  const parts = { Q1: 0, Q2: 0, Q3: 0 };
  ok.forEach((r) => (parts[r.part as keyof typeof parts] += 1));
  const eligibility = {
    rows: elig.length,
    eligible: ok.length,
    drivers: new Set(ok.map((r) => r.drv)).size,
    teams: new Set(ok.map((r) => r.team)).size,
    parts,
  };
  const R = RECORD.eligibility;
  check(
    "eligibility counts",
    eligibility.rows === R.rows && eligibility.eligible === R.eligible && eligibility.drivers === R.drivers && eligibility.teams === R.teams,
  );
  check("eligible laps per segment", parts.Q1 === R.Q1 && parts.Q2 === R.Q2 && parts.Q3 === R.Q3);

  cached = {
    events,
    summary,
    synthetic,
    syntheticMean,
    coverage: { modelOnly, withGap, soft },
    paired: { ePathCloser, corr: pairedCorr },
    eligibility,
  };
  return cached;
}
