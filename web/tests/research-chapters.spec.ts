import { readFileSync } from "node:fs";
import path from "node:path";
import { expect, test, type Page } from "@playwright/test";

/**
 * Research chapters M03 to M09 (/research/m03 ... /research/m09), each drawn
 * with the M01/M02 chapter system. The same contract as research-m02.spec.ts,
 * applied to every chapter from one table: the gallery journey with Back and
 * Forward, the return link to the chapter's plate (restoring the gallery
 * theme), the handover to the next chapter and Back, the recorded values and
 * scene order, banned wording and development notes, figure captions, the
 * published figures (byte-identical; anything else 404), the entrance and
 * reduced motion, phone layout, and each chapter's own instruments against
 * the committed research tables.
 */

const ROOT = path.join(__dirname, "..", "..");
const RECORD = (slug: string) => `https://github.com/seanthengineer/project-apex/blob/main/research/${slug}/README.md`;

function csv(rel: string): Record<string, string>[] {
  const [head, ...rows] = readFileSync(path.join(ROOT, "docs", rel), "utf-8").replace(/\r\n/g, "\n").trim().split("\n");
  const split = (line: string) => {
    const out: string[] = [];
    let cur = "";
    let q = false;
    for (let i = 0; i < line.length; i++) {
      const c = line[i];
      if (q) {
        if (c === '"' && line[i + 1] === '"') {
          cur += '"';
          i++;
        } else if (c === '"') q = false;
        else cur += c;
      } else if (c === '"') q = true;
      else if (c === ",") {
        out.push(cur);
        cur = "";
      } else cur += c;
    }
    out.push(cur);
    return out;
  };
  const cols = split(head);
  return rows.map((r) => Object.fromEntries(split(r).map((v, i) => [cols[i], v])));
}

const signed = (v: number, d: number) => {
  const s = Math.abs(v).toFixed(d);
  return Number(s) === 0 ? s : `${v < 0 ? "−" : "+"}${s}`;
};

type Spec = {
  slug: string;
  /** The chapter's h1 accessible name. */
  h1: string;
  /** Position in the nine-plate gallery. */
  plate: number;
  question: string;
  h2: string[];
  values: string[];
  banned?: RegExp[];
  captions: [string, string][];
  /** Served figure name to its path under docs/research/. */
  figures: Record<string, string>;
  hidden: string[];
  next: { name: RegExp; href: string; h1: string; slug?: string };
  narrow: number;
  instruments: (page: Page) => Promise<void>;
};

/* ------------------------------------------------------------------ M03 */

const m03Offsets = csv("research/m03/results/lap_match_summary.csv").map((r) => ({ seg: r.segment, drv: r.driver, off: Number(r.set_time_offset_s) }));

const SPECS: Spec[] = [
  {
    slug: "m03",
    h1: "M03 Decisive qualifying battles",
    plate: 3,
    question: "Which two drivers define each decisive qualifying boundary, and which counted laps established their order?",
    h2: [
      "Three competitions, not one",
      "Rank in the segment, not final position",
      "Four checks before a lap counts",
      "The laps that counted",
      "What discovery established, and what it leaves to telemetry",
      "What differs at entry, minimum speed, exit and the following straight?",
    ],
    values: [
      "entrants: 16 go through from Q1, 10 from Q2",
      "837 ms",
      "264 ms, not 295",
      "none of the 13 unflagged deletions (11 pit in-laps, 2 without a lap time) is a selected lap",
      "Every one of the 47 official segment times matched exactly one undeleted lap",
      "1:42.526",
      "1:45.799",
      "agree on 88 of 88 classification fields",
      "A margin of 92 ms at the Q3 cut is a real 92 ms.",
    ],
    captions: [
      ["opening", "They do not say where in the lap any of it arose"],
      ["segments", "drawn here as the rule only"],
      ["rank", "appears only as a relative gap"],
      ["checks", "no telemetry"],
      ["evidence", "consistent with whole-second FIA times"],
    ],
    figures: Object.fromEntries(
      [
        "m03_01_battle_overview.png",
        "m03_02_margin_comparison.png",
        "m03_03_classification_ladders.png",
        "m03_04_advancement_boundaries.png",
        "m03_05_lap_selection_evidence.png",
        "m03_06_gap_context.png",
      ].map((f) => [f, `m03/figures/${f}`]),
    ),
    hidden: ["battles.csv", "../m03/report.md"],
    next: { name: /M04, two-driver corner atlas/, href: "/research/m04", h1: "M04 Two-driver corner atlas", slug: "m04" },
    narrow: 2,
    instruments: async (page) => {
      // Ladder: battle C at 22 entrants names LAW and BOR; the rule alone for other field sizes.
      const ladder = page.locator("#segments");
      await ladder.scrollIntoViewIfNeeded();
      await expect(ladder.locator("table caption")).toHaveText("Battle C, Q2 advancement boundary");
      await expect(ladder.locator("table")).toContainText("LAW against BOR");
      await expect(ladder.locator("table")).toContainText("264 ms");
      await ladder.getByRole("button", { name: /^A/ }).click();
      await expect(ladder.locator("table caption")).toHaveText("Battle A, Pole position battle");
      await expect(ladder.locator("table")).toContainText("P1 and P2");
      await ladder.getByRole("button", { name: /^24/ }).click();
      await expect(ladder.getByRole("button", { name: /^24/ })).toHaveAttribute("aria-pressed", "true");
      await expect(ladder.locator("table")).not.toContainText("RUS");
      await ladder.getByRole("button", { name: /^C/ }).click();
      await expect(ladder.locator("table")).toContainText("Q1 rank 17 against 18");

      // Set-time strip: the readout matches the committed lap-match table; Home and End reach the extremes.
      const slider = page.locator("#evidence svg[role='slider']");
      const read = page.locator("#evidence table").first();
      const offsetCell = read.locator("tr", { has: page.locator("th", { hasText: "FIA set time" }) }).locator("td");
      await slider.scrollIntoViewIfNeeded();
      await expect(read.locator("caption")).toHaveText("LAW, Q1, battle lap");
      const law = m03Offsets.find((o) => o.seg === "Q1" && o.drv === "LAW")!;
      await expect(offsetCell).toHaveText(`${signed(law.off, 2)} s`);
      await slider.focus();
      await page.keyboard.press("Home");
      const lo = [...m03Offsets].sort((a, b) => a.off - b.off)[0];
      await expect(read.locator("caption")).toContainText(`${lo.drv}, ${lo.seg}`);
      await expect(offsetCell).toHaveText(`${signed(lo.off, 2)} s`);
      await page.keyboard.press("End");
      const hi = [...m03Offsets].sort((a, b) => b.off - a.off)[0];
      await expect(read.locator("caption")).toContainText(`${hi.drv}, ${hi.seg}`);
      await expect(offsetCell).toHaveText(`${signed(hi.off, 2)} s`);
    },
  },

  /* ---------------------------------------------------------------- M04 */
  {
    slug: "m04",
    h1: "M04 Two-driver corner atlas",
    plate: 4,
    question: "What differs at entry, minimum speed, exit and the following straight?",
    h2: [
      "One reference, ten zones",
      "Corner by corner, what the samples show",
      "Seven events every method resolves",
      "Why the atlas gives places, not time",
      "What one lap pair can show, and what it cannot",
      "Which of these differences hold across repeated laps?",
    ],
    values: [
      "no part of the 837 ms is assigned to a corner",
      "5,960.5 m",
      "0.71 % short of the published 6,003 m",
      "Seven events in ten zones give 70 comparisons",
      "RUS's final lift came 16 to 20 m earlier",
      "125 against 116 km/h",
      "338 predictions per method",
      "C −6.6 ms [−14.1, +1.7]",
      "Under the project's publication policy those zone allocations are Unavailable and are not shown.",
    ],
    // No time is ever attributed to a corner or zone.
    banned: [/gain(?:ed|s)? \d+ ms/i, /los(?:t|es) \d+ ms/i, /\d+ ms (?:in|at|through) (?:Z\d|T\d)/],
    captions: [
      ["opening", "they do not locate the gap more finely than that"],
      ["reference", "not a geometric apex"],
      ["atlas", "One lap pair from one development session"],
      ["events", "Metres along the reference, not time"],
      ["limits", "not independent validation"],
    ],
    figures: Object.fromEntries(
      [
        "m04_01_speed_maps.png",
        "m04_02_brake_throttle_accel_maps.png",
        "m04_03_full_lap_overlay.png",
        "m04_04_corner_deep_dive.png",
        "m04_05_corner_summary.png",
        "m04_07_corner_atlas.png",
      ].map((f) => [f, `m04/figures/${f}`]),
    ),
    // Figure 06 draws model-dependent zone time allocations: withheld under policy v2.0.
    hidden: ["m04_06_timing_limits.png", "zone_deltas.csv"],
    next: { name: /M05, corner dynamics and repeatability/, href: "/research/m05", h1: "M05 Corner dynamics and repeatability", slug: "m05" },
    narrow: 5,
    instruments: async (page) => {
      const desc = csv("research/m04/results/descriptors_primary.csv");
      const cmp = csv("research/m04/results/event_comparison.csv");
      const min = (drv: string, z: number) => Number(desc.find((r) => r.driver === drv && Number(r.zone_id) === z)!.min_speed_kmh);
      const resolved = (z: number) => cmp.filter((r) => Number(r.zone_id) === z && r.all_methods_disjoint === "True");
      const atlas = page.locator("#atlas");
      const read = atlas.locator("table").first();
      await atlas.scrollIntoViewIfNeeded();
      // Opens on Z8: five resolved orders, each line the CSV's range over methods.
      await expect(read.locator("caption")).toHaveText("Z8 · T11–T12");
      await expect(read).toContainText(`RUS ${min("RUS", 8)}, LEC ${min("LEC", 8)} km/h`);
      await expect(read).toContainText(`${resolved(8).length} of 7`);
      const bo = resolved(8).find((r) => r.event === "brake_on")!;
      await expect(atlas).toContainText(
        `Final brake on: RUS ${Math.round(-Number(bo.diff_m_max))} to ${Math.round(-Number(bo.diff_m_min))} m earlier.`,
      );
      await atlas.getByRole("button", { name: "Z2 T2" }).click();
      await expect(atlas.getByRole("button", { name: "Z2 T2" })).toHaveAttribute("aria-pressed", "true");
      await expect(read.locator("caption")).toHaveText("Z2 · T2");
      const lift = resolved(2)[0];
      await expect(atlas).toContainText(`Final lift: RUS ${Math.round(-Number(lift.diff_m_max))} to ${Math.round(-Number(lift.diff_m_min))} m earlier.`);
      await atlas.getByRole("button", { name: "Z10 T16" }).click();
      await expect(read).toContainText(`RUS ${min("RUS", 10)}, LEC ${min("LEC", 10)} km/h`);
      await expect(read).toContainText("none");
    },
  },

  /* ---------------------------------------------------------------- M05 */
  {
    slug: "m05",
    h1: "M05 Corner dynamics and repeatability",
    plate: 5,
    question:
      "How repeatable are corner-entry, braking, minimum-speed, throttle, exit and downstream-speed behaviours within a driver, and how do those variations compare with the differences between two drivers?",
    h2: [
      "Within one driver, between two",
      "Four observations that repeat",
      "From the corner exit onto the straight",
      "More laps, and still no corner time",
      "What repeats, and what one lap could not tell",
      "How accurately do telemetry-derived passing times reproduce official timing-line intervals across circuits?",
    ],
    values: [
      "11 of 156",
      "eligible laps of RUS and LEC, of 26 and 23 run",
      "78 + 24",
      "the pole lap's 125 km/h was RUS's fastest of eight",
      "RUS in 3rd gear at the minimum on all 8 laps, LEC in 2nd on all 7",
      "the mean count of such contrasts is 0.015 (6,435 relabellings) and 0.025 within segments",
      "293.0 to 294.9 against 288.0 to 290.4 km/h",
      "places LEC a median 3.4 m past the line and RUS 0.4 m",
      "zone times are Unavailable and are not shown",
    ],
    banned: [/gain(?:ed|s)? \d+ ms/i, /los(?:t|es) \d+ ms/i, /rules out lap-to-lap/i, /0\.05 expected/i, /reverses/i],
    captions: [
      ["opening", "M04's pair is one lap from each driver's spread"],
      ["spread", "Development evidence from one session"],
      ["repeat", "not separable into car, power unit and driver"],
      ["downstream", "unsupported where the nearest sample is over 60 m away"],
      ["timing", "Exact timing, no model"],
    ],
    figures: Object.fromEntries(
      [
        "m05_01_dataset_audit.png",
        "m05_02_repeatability_maps.png",
        "m05_03_multilap_overlay.png",
        "m05_04_entry_braking_minimum.png",
        "m05_05_corner_exit.png",
        "m05_06_exit_to_straight.png",
      ].map((f) => [f, `m05/figures/${f}`]),
    ),
    // Figure 07 draws model zone-time differences: withheld under policy v2.0.
    hidden: ["m05_07_integrated_summary.png", "zone_time_summary.csv"],
    next: { name: /M06, registration accuracy/, href: "/research/m06", h1: "M06 Registration accuracy", slug: "m06" },
    narrow: 3,
    instruments: async (page) => {
      const v = csv("research/m05/results/verdicts.csv");
      const c = csv("research/m05/results/contrasts_all_methods.csv").filter((r) => r.method === "D");
      const row = (z: number, d: string) => c.find((r) => Number(r.zone_id) === z && r.descriptor === d)!;
      const sp = page.locator("#spread");
      const read = sp.locator("table").first();
      await sp.scrollIntoViewIfNeeded();
      // Opens on minimum speed at T16: medians and lap ranges from the committed contrast table.
      await expect(read.locator("caption")).toHaveText("Z10 · T16, minimum speed");
      const t16 = row(10, "min_speed_kmh");
      await expect(read).toContainText(`${Number(t16.median_a).toFixed(1)} km/h (8)`);
      await expect(read).toContainText(`${Number(t16.min_b).toFixed(1)} to ${Number(t16.max_b).toFixed(1)}`);
      await expect(read).toContainText("overlapping, 0 of 4 methods");
      // Gear at minimum: T16 exceeds under all four methods.
      await sp.getByRole("button", { name: /^Gear at minimum/ }).click();
      await expect(read).toContainText("exceeds, 4 of 4 methods");
      // Approach speed, Z1: the eleven include it; the verdict is the committed one.
      await sp.getByRole("button", { name: /^Approach speed/ }).click();
      await sp.getByRole("button", { name: "Z1, T1" }).click();
      const z1 = v.find((r) => r.zone_id === "1" && r.descriptor === "entry_speed_max_kmh")!;
      await expect(read).toContainText(`${z1.verdict}, ${Number(z1.methods_separated)} of 4 methods`);
      await expect(read.locator("caption")).toHaveText("Z1 · T1, approach speed");
    },
  },

  /* ---------------------------------------------------------------- M06 */
  {
    slug: "m06",
    h1: "M06 Registration accuracy",
    plate: 6,
    question: "How accurately do telemetry-derived passing times reproduce official timing-line intervals across circuits?",
    h2: [
      "One interval the fit never sees",
      "Twelve circuits, six methods",
      "Where the better score comes from",
      "An uncertainty band, right on average",
      "What a sector total cannot vouch for",
      "What twelve circuits establish, and what stays open",
      "Can one backend combine official battles with full corner analysis across seasons?",
    ],
    values: [
      "1,746 laps scored",
      "61.5 / 91.1 ms",
      "K0 errs by 61.5 ms and frozen D by 91.1. K0 is closer on 10 of 12 circuits.",
      "D failed on 41 laps across 6 circuits, 26 of them at Las Vegas, where 5,476 car samples were removed",
      "with an interval of −50.3 to −11.5 ms",
      "the difference shrinks to −7.8 ms [−13.2, −2.6]",
      "its error at Portimão rises by 95 ms",
      "an anchor-clock offset of −30 ms brings K0's margin over D down to 4.7 ms",
      "covers 0.948 of laps, against 0.950",
      "6 of 12 fall outside the target, 3 too wide and 3 too narrow",
      "corner and zone time allocations are Unavailable and are not shown",
    ],
    // No time is attributed to a corner, a zone or a driver; nothing is called validated.
    banned: [/gain(?:ed|s)? \d+ ms/i, /los(?:t|es) \d+ ms/i, /independently validated/i, /\bVER\b/, /\bNOR\b/],
    captions: [
      ["opening", "no method reaches it on any circuit"],
      ["test", "not to scale and not data"],
      ["bench", "the same sessions chose the methods compared here"],
      ["failures", "hollow marks on the laps where both methods succeed"],
      ["bands", "pre-registered target"],
      ["limits", "A conditional scenario, not a measurement"],
    ],
    figures: Object.fromEntries(
      [
        "m06_01_primary_duration_rms.png",
        "m06_02_paired_k0_vs_d.png",
        "m06_03_mechanism_h1.png",
        "m06_04_relative_lag.png",
        "m06_05_adversarial_scenario.png",
        "m06_06_e2_mechanism_gate.png",
        "m06_07_offset_sensitivity.png",
        "m06_08_cross_circuit.png",
        "m06_09_circuit_atlas.png",
        "m06_10_failure_anatomy.png",
        "m06_12_method_ranking.png",
        "m06_13_error_distributions.png",
        "m06_14_uncertainty_calibration.png",
        "m06_15_sensitivity.png",
        "m06_16_falsification.png",
        "m06_17_plausible_but_wrong.png",
        "m06_18_sector_vs_corner.png",
        "m06_19_b50_context.png",
      ].map((f) => [f, `m06/figures/${f}`]),
    ),
    // Figure 11 prints a model VER-NOR section-time difference: withheld under policy v2.0.
    hidden: ["m06_11_driver_comparison.png", "primary_circuit.csv"],
    next: { name: /M07, integrated backend research/, href: "/research/m07", h1: "M07 Integrated backend research", slug: "m07" },
    narrow: 5,
    instruments: async (page) => {
      const R = "research/m06/results/cross_circuit";
      const prim = csv(`${R}/primary_circuit.csv`);
      const both = csv(`${R}/unpenalised_both_success.csv`);
      const bands = csv(`${R}/g2_bands.csv`);
      const offs = csv(`${R}/followup_offsets_session.csv`);
      const rms = (c: string, m: string) => prim.find((r) => r.circuit === c && r.method === m)!;
      const bench = page.locator("#bench");
      const read = bench.locator("table").first();
      await bench.scrollIntoViewIfNeeded();
      // Opens on Suzuka: every method's RMS from the committed primary table.
      await expect(read.locator("caption")).toHaveText("Suzuka 2025");
      for (const m of ["D", "K0", "K1b", "K1c", "E-path", "E-dist"]) await expect(read).toContainText(`${Number(rms("Suzuka", m).rms).toFixed(1)} ms`);
      // Las Vegas: D's 26 failures, K0's 3, the both-succeed difference and the band coverage.
      await bench.getByRole("button", { name: /^Las Vegas/ }).click();
      await expect(bench.getByRole("button", { name: /^Las Vegas/ })).toHaveAttribute("aria-pressed", "true");
      await expect(read.locator("caption")).toHaveText("Las Vegas 2026");
      const lvD = rms("Las Vegas", "D");
      const lvK = rms("Las Vegas", "K0");
      await expect(read).toContainText(`${Number(lvD.rms).toFixed(1)} ms, ${lvD.failures} failed`);
      await expect(read).toContainText(`${Number(lvK.rms).toFixed(1)} ms, ${lvK.failures} failed`);
      const b = both.find((r) => r.circuit === "Las Vegas")!;
      await expect(read).toContainText(`${signed(Number(b.K0) - Number(b.D), 1)} ms`);
      await expect(read).toContainText(Number(bands.find((r) => r.outer === "Las Vegas")!.cov_speed).toFixed(3));
      // The offset sweep: D's RMS at the ends of the pre-registered range.
      const at = (d: number) => Number(offs.find((r) => r.circuit === "Las Vegas" && r.method === "D" && Number(r.delta_ms) === d)!.rms).toFixed(1);
      await expect(bench).toContainText(`D runs from ${at(-65)} to ${at(65)}`);
    },
  },

  /* ---------------------------------------------------------------- M07 */
  {
    slug: "m07",
    h1: "M07 Integrated backend research",
    plate: 7,
    question: "Can one backend combine official battles with full corner analysis across seasons?",
    h2: [
      "Sixty battles, each with its reasons",
      "Changing the rules, in the open",
      "Five battles, five stated causes",
      "Checked against the official record",
      "What the backend does, and what it cannot yet claim",
      "Can the circuit reference and the official timing labels be trusted?",
    ],
    values: [
      "36 of 41",
      "87.8 %, against a 90 % benchmark set before the results",
      "57 of 60 battles were analysed and 3 rejected; no failure is unexplained.",
      "That is reclassification, not better telemetry",
      "15 of 19, 78.9 %",
      "Rebuilt without those two laps it measures 4,573.1 m",
      "2,457 fields",
      "120 of 120 confirmed against the FIA time of day, the largest difference 1.30 s",
      "RUS's lap was set 7 min 8 s earlier",
      "Zone time allocation Unavailable, not shown",
    ],
    // No time is attributed to a corner, a zone or a driver; nothing is called validated.
    banned: [/gain(?:ed|s)? \d+ ms/i, /los(?:t|es) \d+ ms/i, /independently validated/i, /\bms (?:faster|slower) (?:in|through|at) (?:Z|T)\d/i],
    captions: [
      ["opening", "A schematic, not data"],
      ["matrix", "no zone time is resolved in any of them"],
      ["rules", "written before the prospective sweep"],
      ["shortfall", "not a software defect"],
      ["checks", "none of it opens a protected validation session"],
    ],
    figures: {
      "m07_acceptance_matrix.png": "m07/figures/m07_acceptance_matrix.png",
      "montreal-2024_a_01_circuit_speed_maps.png": "m07/runs/montreal-2024/A/figures/m07_A_01_circuit_speed_maps.png",
      "baku-2026_c_02_lap_overlay.png": "m07/runs/baku-2026/C/figures/m07_C_02_lap_overlay.png",
      "baku-2026_c_03_corner_atlas_p1.png": "m07/runs/baku-2026/C/figures/m07_C_03_corner_atlas_p1.png",
      "baku-2026_a_01_circuit_speed_maps.png": "m07/runs/baku-2026/A/figures/m07_A_01_circuit_speed_maps.png",
      "baku-2026_a_04_corner_phase_summary.png": "m07/runs/baku-2026/A/figures/m07_A_04_corner_phase_summary.png",
      "baku-2026_a_05_event_locations.png": "m07/runs/baku-2026/A/figures/m07_A_05_event_locations.png",
      "baku-2026_a_08_data_quality.png": "m07/runs/baku-2026/A/figures/m07_A_08_data_quality.png",
      "portimao-2021_a_01_circuit_speed_maps.png": "m07/runs/portimao-2021/A/figures/m07_A_01_circuit_speed_maps.png",
      "suzuka-2025_a_06_following_straights.png": "m07/runs/suzuka-2025/A/figures/m07_A_06_following_straights.png",
    },
    // The timing figures draw model gap curves between timing lines: withheld under policy v2.0.
    hidden: ["montreal-2024_a_07_timing.png", "las-vegas-2026_a_07_timing.png", "shanghai-2024_b_07_timing.png", "m07_a_07_timing.png", "evidence_matrix.csv"],
    next: { name: /M08, timing integrity and evidence/, href: "/research/m08", h1: "M08 Timing integrity and evidence", slug: "m08" },
    narrow: 3,
    instruments: async (page) => {
      const rows = csv("research/m07/results/evidence_matrix.csv");
      const orig = csv("research/m07/results/evidence_matrix_original.csv");
      const lbl = (r: Record<string, string>) => `${r.location} ${r.year}`;
      const scene = page.locator("#matrix");
      const read = scene.locator("table").first();
      const slider = scene.getByRole("slider");
      await scene.scrollIntoViewIfNeeded();
      // Opens on Spielberg 2023 B: limited by an unmatched deletion, as the committed matrix records.
      const sp = rows.find((r) => lbl(r) === "Spielberg 2023" && r.battle === "B")!;
      await expect(read.locator("caption")).toHaveText("Spielberg 2023, battle B");
      await expect(read).toContainText(`${sp.driver_a} lap ${sp.lap_a} against ${sp.driver_b} lap ${sp.lap_b}`);
      await expect(read).toContainText(`${sp.margin_ms} ms`);
      await expect(read).toContainText(sp.status);
      await expect(scene).toContainText("Unmatched deletion");
      await expect(scene).toContainText("Under these rules: 36 of 41 eligible battles complete.");
      // Original rules: Spielberg was opened after the original assessment; the record figure is 16 of 22.
      await scene.getByRole("button", { name: /^Original rules/ }).click();
      await expect(scene.getByRole("button", { name: /^Original rules/ })).toHaveAttribute("aria-pressed", "true");
      await expect(read).toContainText("opened after the original assessment");
      await expect(scene).toContainText("Under these rules: 16 of 22 eligible battles complete.");
      // Keyboard: Home reaches the first session, whose status under the original rules is the original matrix's.
      await slider.focus();
      await page.keyboard.press("Home");
      const first = orig.find((r) => lbl(r) === lbl(rows[0]) && r.battle === "B")!;
      await expect(read.locator("caption")).toHaveText(`${lbl(rows[0])}, battle B`);
      await expect(read).toContainText(first.status);
      await expect(slider).toHaveAttribute("aria-valuenow", "2");
    },
  },  {
    slug: "m08",
    h1: "M08 Timing integrity and evidence",
    plate: 8,
    question: "Can the circuit reference and the official timing labels be trusted?",
    h2: [
      "A reference that quietly grows",
      "Faults planted where the truth is known",
      "Can a timing label reach its own prediction?",
      "Six circuits opened once",
      "M08A: every claim qualified by what it depends on",
      "A measurement-integrity study, with its negatives kept",
      "What do braking, corner speed, throttle and gear say about decisive battles across sessions?",
    ],
    values: [
      "2,948",
      "1,440",
      "about 5,069 m against a published 4,574 m",
      "5,160.6 m",
      "4,570.6 m",
      "4,570.8 m",
      "missed the clean reference by 3.5 m to 2.9 km, by more than 5 m in 23 of 24 cases",
      "at most 0.01 m in length and 0.69 m at a timing line",
      "K0 at −0.008 [−0.014, −0.003]",
      "by at most 0.21 ms",
      "−1.2 ms [−10.7, +13.2], K0 lower on 4 of 5",
      "COTA: 8 of 10 folds fail without the screen, none with it",
      "catch 16 of 17 displaced laps with a 1.6 % false-flag rate",
      "R0 not resolved; no independent validation. Zone time allocation Unavailable, not shown",
    ],
    // No time is attributed to a corner, a zone or a driver; nothing is called validated.
    banned: [/gain(?:ed|s)? \d+ ms/i, /los(?:t|es) \d+ ms/i, /independently validated/i, /\bms (?:faster|slower) (?:in|through|at) (?:Z|T)\d/i],
    captions: [
      ["opening", "A schematic, not data"],
      ["reference", "an unflagged lap is not proven clean"],
      ["planted", "not a false-flag rate on fresh data"],
      ["labels", "could not be tested"],
      ["prospective", "an accurate sector says nothing about a corner inside it"],
      ["m08a", "Eligibility governs how a finding may be presented, not whether it is true"],
    ],
    figures: Object.fromEntries(
      [
        "01_hockenheim_mechanism",
        "02_position_survey",
        "03_synthetic_detection",
        "04_reference_impact",
        "05_hockenheim_influence",
        "06_r0_pathways",
        "07_r0_absorption",
        "08_r0_absorption_forest",
        "09_prospective_circuits",
        "10_prospective_distributions",
        "11_band_coverage",
        "12_failures_and_retention",
        "13_r0_pathway_map",
      ].map((n) => [`m08_${n}.png`, `m08/figures/m08_${n}.png`]),
    ),
    // Tables and other chapters' figures are not served from this route.
    hidden: ["m08_14_none.png", "survey_by_session.csv", "m07_acceptance_matrix.png"],
    next: { name: /M09, advanced corner analysis/, href: "/research/m09", h1: "M09 Advanced corner analysis", slug: "m09" },
    narrow: 3,
    instruments: async (page) => {
      const R = "research/m08/results";
      /* Planted faults: opens on a 50 m time displacement under the combined screen. */
      const det = csv(`${R}/position/synthetic_detection.csv`);
      const hit = (fault: string, size: number, sc: string) => det.filter((r) => r.fault === fault && r.size_m === String(size) && r[sc] === "True").length;
      const planted = page.locator("#planted");
      const dRead = planted.locator("table").first();
      const dSlider = planted.getByRole("slider");
      await planted.scrollIntoViewIfNeeded();
      await expect(dRead.locator("caption")).toHaveText("Time displacement, 50 m");
      for (const [name, sc] of [["Anchor", "anchor"], ["Kinematic", "kinematic"], ["Consensus", "consensus"], ["Combined", "combined"]]) {
        await expect(dRead.locator("tr", { hasText: name })).toContainText(`${hit("timewarp", 50, sc)} of 60`);
      }
      await planted.getByRole("button", { name: /^Anchor/ }).click();
      await expect(planted.getByRole("button", { name: /^Anchor/ })).toHaveAttribute("aria-pressed", "true");
      await expect(dSlider).toHaveAttribute("aria-valuetext", new RegExp(`the anchor screen flagged ${hit("timewarp", 50, "anchor")} of 60`));
      await dSlider.focus();
      await page.keyboard.press("End");
      await expect(dRead.locator("caption")).toHaveText("Time displacement, 400 m");
      await expect(dSlider).toHaveAttribute("aria-valuenow", "24");
      await page.keyboard.press("ArrowUp");
      await page.keyboard.press("Home");
      await expect(dRead.locator("caption")).toHaveText("Drift, 10 m");
      await expect(dRead.locator("tr", { hasText: "Anchor" })).toContainText(`${hit("drift", 10, "anchor")} of 60`);
      await expect(dSlider).toHaveAttribute("aria-valuenow", "13");

      /* Label absorption: opens on Portimão 2021 under D, the one interval that clears the limit. */
      const ab = csv(`${R}/r0/absorption_by_session.csv`).filter((r) => r.mode === "consistent" && r.cond === "full" && r.session.startsWith("2021_Portuguese"));
      const po = csv(`${R}/r0/absorption_pooled.csv`).filter((r) => r.mode === "consistent" && r.cond === "full" && r.panel === "development");
      const beta = (r: Record<string, string>) => `${signed(+r.beta, 3)} [${signed(+r.lo, 3)}, ${signed(+r.hi, 3)}]`;
      const labels = page.locator("#labels");
      const aRead = labels.locator("table").first();
      await labels.scrollIntoViewIfNeeded();
      const d = ab.find((r) => r.method === "D")!;
      await expect(aRead.locator("caption")).toHaveText("Portimão 2021, D");
      await expect(aRead.locator("tr", { hasText: "β" })).toContainText(beta(d));
      await expect(aRead).toContainText("outside: the interval clears the limit");
      await expect(aRead.locator("tr", { hasText: "Largest move" })).toContainText(`${(+d.max_abs_delta_ms).toFixed(1)} ms`);
      await labels.getByRole("button", { name: /^K0\s*the method/ }).click();
      const k0 = ab.find((r) => r.method === "K0")!;
      await expect(aRead.locator("caption")).toHaveText("Portimão 2021, K0");
      await expect(aRead.locator("tr", { hasText: "β" })).toContainText(beta(k0));
      await expect(aRead).toContainText("inside the limit, interval included");
      await expect(aRead.locator("tr", { hasText: "Pooled, development" })).toContainText(beta(po.find((r) => r.method === "K0")!));

      /* The M08A registry: opens on M08's first claim; a zone time allocation is never restated. */
      const claims = csv("research/m08a/results/claims/claims.csv");
      const ORDER = ["M01", "M02b", "M03", "M04", "M05", "M06", "M07", "M08", "M08A"].filter((c) => claims.some((x) => x.chapter === c));
      const sup = page.locator("#m08a");
      const rRead = sup.locator("table").first();
      const rSlider = sup.getByRole("slider");
      await sup.scrollIntoViewIfNeeded();
      await expect(rRead.locator("caption")).toHaveText(claims.find((x) => x.chapter === "M08")!.claim);
      await sup.getByRole("button", { name: /^Prohibited/ }).click();
      await expect(sup.getByRole("button", { name: /^Prohibited/ })).toHaveAttribute("aria-pressed", "true");
      await expect(sup).toContainText(`Showing ${claims.filter((x) => x.eligibility === "prohibited").length} of ${claims.length}.`);
      await rSlider.focus();
      await page.keyboard.press("Home");
      await expect(rRead.locator("caption")).toHaveText(claims.find((x) => x.chapter === "M01")!.claim);
      const m07 = claims.filter((x) => x.chapter === "M07");
      const zone = m07.findIndex((x) => x.measurement_use === "zone_time_allocation");
      for (let k = 0; k < ORDER.indexOf("M07"); k++) await page.keyboard.press("ArrowRight");
      for (let k = 0; k < zone; k++) await page.keyboard.press("ArrowDown");
      await expect(rRead.locator("caption")).toHaveText(m07[zone].claim);
      await expect(sup.locator("[aria-live]")).toContainText("It is prohibited as a finding, and its statement is not restated here.");
      await expect(sup.locator("[aria-live]")).not.toContainText(m07[zone].statement.slice(0, 40));
    },
  },  {
    slug: "m09",
    h1: "M09 Advanced corner analysis",
    plate: 9,
    question: "What do braking, corner speed, throttle and gear say about decisive battles across sessions?",
    h2: [
      "Six sessions, chosen before any was opened",
      "One corner, every event a bracket",
      "What repeats across a driver's laps",
      "About a quarter resolves",
      "Three hypotheses, frozen in advance",
      "Every result at the level its evidence allows",
      "How do braking, corner speed, throttle and acceleration relate to the margins that decide qualifying?",
    ],
    values: [
      "of 2,250 deciding-lap comparisons keep one direction under all four registration methods",
      "its session clock anchors disagreed by 8.095 s",
      "HAM lap 10, 1:15.144, against BOT lap 8, 1:15.203: an official margin of 59 ms",
      "their brackets overlap within −25.8 to +15.0 m, so no braking-point difference is stated",
      "Across the panel 76 of 1,128 judged contrasts separate",
      "559 of 2,250 keep one direction under all four methods: 396 speeds, 107 event locations and 56 gears",
      "mostly gears (30 of 74)",
      "2 of 462 location items repeat",
      "21.9 % against 2.7 %",
      "65 % of low-speed events disagree against 19 % at high speed",
      "H3 could not be evaluated: 3 separated exits against 47",
      "638 traceable claims are registered, none above conditional",
      "Corner and zone time allocation Unavailable, not shown",
    ],
    // No time is attributed to a corner, a zone or a driver; nothing is called validated.
    banned: [/gain(?:ed|s)? \d+ ms/i, /los(?:t|es) \d+ ms/i, /independently validated/i, /\bms (?:faster|slower) (?:in|through|at) (?:Z|T)\d/i],
    captions: [
      ["opening", "A schematic, not data"],
      ["panel", "the panel meets its composition rule only under that definition"],
      ["anatomy", "one lap per driver, development analysis"],
      ["repeats", "10 limited, 7 unsupported"],
      ["resolution", "are not compared and not drawn"],
      ["hypotheses", "cluster-bootstrap intervals"],
      ["interpretation", "none above conditional"],
    ],
    figures: {
      "m09_a_full_circuit.png": "m09/figures/m09_P1_2020_Tuscan_Grand_Prix_A_full_circuit.png",
      "m09_b_synchronized_telemetry.png": "m09/figures/m09_P1_2020_Tuscan_Grand_Prix_B_synchronized_telemetry.png",
      "m09_c_corner_anatomy_z1.png": "m09/figures/m09_P1_2020_Tuscan_Grand_Prix_C_corner_anatomy_Z1.png",
      "m09_d_exit_to_straight.png": "m09/figures/m09_P1_2020_Tuscan_Grand_Prix_D_exit_to_straight.png",
      "m09_e_repeated_laps.png": "m09/figures/m09_P1_2020_Tuscan_Grand_Prix_E_repeated_laps.png",
      "m09_f_measurement_integrity.png": "m09/figures/m09_F_measurement_integrity.png",
      "m09_g_cross_circuit.png": "m09/figures/m09_G_cross_circuit.png",
    },
    // The figure text record, other chapters' figures and unknown names are not served from this route.
    hidden: ["figure_text.json", "m09_h_none.png", "m08_01_hockenheim_mechanism.png"],
    // The last chapter returns to the Research Lab.
    next: { name: /The Research Lab, all nine chapters/, href: "/research", h1: "Nine chapters exploring the science of Formula 1 qualifying performance." },
    narrow: 3,
    instruments: async (page) => {
      const S = "research/m09/results/sessions";
      /* Corner anatomy: opens on Z1 of the Mugello pole battle; levels as the published anatomy figure gives them. */
      const pair = csv(`${S}/2020_Tuscan_Grand_Prix/A/phase_pair.csv`);
      const robustText = (r: Record<string, string>) => {
        const d = r.unit === "gear" ? 0 : 1;
        return `${signed(+r.delta, d)} ${r.unit} [${signed(+r.delta_low, d)}, ${signed(+r.delta_high, d)}]`;
      };
      const measured = (z: string) => pair.filter((r) => r.zone === z && r.comparison === "robust" && ["supported", "conditional"].includes(r.eligibility));
      const anat = page.locator("#anatomy");
      const aRead = anat.locator("table").first();
      const aSlider = anat.getByRole("slider");
      await anat.scrollIntoViewIfNeeded();
      await expect(aRead.locator("caption")).toHaveText("Z1, HAM minus BOT");
      for (const r of measured("Z1")) await expect(aRead).toContainText(robustText(r));
      await expect(aRead.locator("tr", { hasText: "Minimum sampled speed" })).toContainText("Measured, robust");
      await expect(aRead.locator("tr", { hasText: "Zone-end speed" })).toContainText("Exploratory, alignment sensitive");
      await expect(aRead.locator("tr", { hasText: "Brake on" })).toContainText("no resolved difference");
      await anat.getByRole("button", { name: "Z3", exact: true }).click();
      await expect(anat.getByRole("button", { name: "Z3", exact: true })).toHaveAttribute("aria-pressed", "true");
      await expect(aRead.locator("caption")).toHaveText("Z3, HAM minus BOT");
      for (const r of measured("Z3")) await expect(aRead).toContainText(robustText(r));
      await aSlider.focus();
      await page.keyboard.press("End");
      await expect(aRead.locator("caption")).toHaveText("Z6, HAM minus BOT");
      await expect(aSlider).toHaveAttribute("aria-valuenow", "6");
      await page.keyboard.press("Home");
      await expect(aRead.locator("caption")).toHaveText("Z1, HAM minus BOT");

      /* Repeated laps: opens on the same battle at the Z1 minimum speed, one of its five separations. */
      const cv = csv(`${S}/2020_Tuscan_Grand_Prix/A/cohort_verdicts.csv`);
      const z1 = cv.find((r) => r.zone_id === "1" && r.descriptor === "min_speed_kmh")!;
      const rep = page.locator("#repeats");
      const rRead = rep.locator("table").first();
      await rep.scrollIntoViewIfNeeded();
      await expect(rRead.locator("caption")).toHaveText("Z1, minimum sampled speed");
      expect(z1.verdict).toBe("exceeds");
      await expect(rRead.locator("tr", { hasText: "Difference of medians" })).toContainText(`${signed(+z1.delta, 1)} km/h`);
      await expect(rRead.locator("tr", { hasText: "Level" })).toContainText("Supported");
      await expect(rRead.getByRole("row", { name: /^Separate / })).toContainText(
        `${cv.filter((r) => r.verdict === "exceeds").length} of ${cv.filter((r) => r.verdict !== "too few laps").length} judged`,
      );
      // Madrid's pole battle is the one complete cohort; its Q2 cut is unsupported (ALB 2 eligible laps).
      await rep.getByRole("button", { name: "Madrid 2026", exact: true }).click();
      await expect(rRead.locator("tr", { hasText: "Cohort" })).toContainText("complete, NOR 5 laps, ANT 6");
      await rep.getByRole("button", { name: /^Q2 cut/ }).click();
      await expect(rRead.locator("caption")).toHaveText("Madrid 2026, Q2 cut");
      await expect(rep).toContainText("Unsupported cohort: ALB has 2 eligible laps");
      await expect(rep.getByRole("slider")).toHaveCount(0);
      // Keyboard on a supported grid: Jeddah's Q2 cut, Home goes to Z1.
      await rep.getByRole("button", { name: "Jeddah 2021", exact: true }).click();
      const jv = csv(`${S}/2021_Saudi_Arabian_Grand_Prix/C/cohort_verdicts.csv`);
      const slider = rep.getByRole("slider");
      await slider.focus();
      await page.keyboard.press("Home");
      const row = jv.find((r) => r.zone_id === "1" && r.descriptor === "min_speed_kmh")!;
      await expect(rRead.locator("caption")).toHaveText("Z1, minimum sampled speed");
      await expect(rRead.locator("tr", { hasText: "Verdict" })).toContainText(row.verdict === "exceeds" ? "separate" : row.verdict === "overlapping" ? "overlap" : "not judged");
    },
  },
];

/* ------------------------------------------------------------------ the shared contract */

for (const c of SPECS) {
  const URL = `/research/${c.slug}`;
  const intro = `apex-lab-${c.slug}-intro`;
  const attr = `data-${c.slug}-chapter`;
  const introAttr = `data-${c.slug}-intro`;
  const text = async (page: Page, sel = `[data-${c.slug}-root]`) => (await page.locator(sel).innerText()).replace(/ /g, " ");
  const openSettled = async (page: Page) => {
    await page.addInitScript((k) => sessionStorage.setItem(k, "1"), intro);
    await page.goto(URL);
    await expect(page.locator("html")).toHaveAttribute(introAttr, "off");
  };

  test.describe(`${c.slug.toUpperCase()} research chapter`, () => {
    test("one URL: Research Lab to the chapter, then Back and Forward", async ({ page }) => {
      await page.addInitScript((k) => {
        sessionStorage.setItem("apex-research-intro", "1");
        sessionStorage.setItem(k, "1");
      }, intro);
      await page.goto(`/research#${c.slug}`);
      await page.waitForFunction(() => Boolean(window.__apexGallery02));
      await expect(page.locator("[data-counter]")).toHaveText(new RegExp(`0${c.plate}\\s*/\\s*09`));
      await page.locator(`[data-slug='${c.slug}']`).click();
      await expect(page).toHaveURL(new RegExp(`${URL}$`));
      await expect(page.getByRole("heading", { level: 1 })).toHaveAccessibleName(c.h1);
      await expect(page.locator("html")).toHaveAttribute(attr, "");

      await page.goBack();
      await expect(page).toHaveURL(new RegExp(`/research(#${c.slug})?$`));
      await page.waitForFunction(() => Boolean(window.__apexGallery02));
      await expect(page.locator("html")).not.toHaveAttribute(attr, "");
      await expect(page.locator("[data-slug]")).toHaveCount(9);

      await page.goForward();
      await expect(page).toHaveURL(new RegExp(`${URL}$`));
      await expect(page.locator("html")).toHaveAttribute(attr, "");
    });

    test("the return link leaves for the chapter's plate and restores the gallery", async ({ page }) => {
      await page.addInitScript(() => sessionStorage.setItem("apex-research-intro", "1"));
      await openSettled(page);
      const back = page.locator(`[data-${c.slug}-root] header a`).first();
      await expect(back).toHaveAttribute("href", `/research#${c.slug}`);
      await back.click();
      await expect(page).toHaveURL(new RegExp(`/research#${c.slug}$`));
      await page.waitForFunction(() => Boolean(window.__apexGallery02));
      await expect(page.locator("html")).not.toHaveAttribute(attr, "");
      await expect(page.locator("[data-counter]")).toHaveText(new RegExp(`0${c.plate}\\s*/\\s*09`));
    });

    test("leaving for the next chapter hands the page over; Back re-themes this chapter", async ({ page }) => {
      if (c.next.slug) await page.addInitScript((k) => sessionStorage.setItem(k, "1"), `apex-lab-${c.next.slug}-intro`);
      await openSettled(page);
      const onward = page.getByRole("link", { name: c.next.name });
      await expect(onward).toHaveAttribute("href", c.next.href);
      await onward.click();
      await expect(page).toHaveURL(new RegExp(`${c.next.href.replace(/[#]/g, "\\$&")}$`));
      await expect(page.getByRole("heading", { level: 1 })).toHaveAccessibleName(c.next.h1);
      await expect(page.locator("html")).not.toHaveAttribute(attr, "");
      if (c.next.slug) await expect(page.locator("html")).toHaveAttribute(`data-${c.next.slug}-chapter`, "");
      await page.goBack();
      await expect(page).toHaveURL(new RegExp(`${URL}$`));
      await expect(page.locator("html")).toHaveAttribute(attr, "");
    });

    test("prints the recorded values and the scenes in order", async ({ page }) => {
      await openSettled(page);
      await expect(page.getByText(c.question)).toBeVisible();
      const h2 = await page.getByRole("heading", { level: 2 }).allInnerTexts();
      expect(h2.map((t) => t.replace(/\s+/g, " "))).toEqual(c.h2);
      // Scroll the whole chapter once: scroll-revealed notes (the exploded sheets on desktop) are hidden
      // from innerText until their scene has been reached. Then poll, as the reveals animate in.
      await page.evaluate(async () => {
        for (let y = 0; y < document.documentElement.scrollHeight; y += 500) {
          window.scrollTo(0, y);
          await new Promise((r) => setTimeout(r, 40));
        }
      });
      for (const v of c.values) await expect.poll(() => text(page), { message: v }).toContain(v);
      // The rail lists every scene.
      await expect(page.locator(`[data-${c.slug}-root] nav ol li`)).toHaveCount(c.h2.length + 1);
    });

    test("no development notes or file names; one link to the full record", async ({ page }) => {
      await openSettled(page);
      const body = await text(page, "body");
      for (const banned of [
        /lab concept/i,
        /owner review/i,
        /\bstage \d/i,
        /\.py\b/,
        /\.png\b/,
        /\.csv\b/,
        /local cache/i,
        /README\.md/,
        /development build/i,
        /in preparation/i,
        /—/,
        ...(c.banned ?? []),
      ]) {
        expect(body, String(banned)).not.toMatch(banned);
      }
      const record = page.getByRole("link", { name: `Read the full ${c.slug.toUpperCase()} research` });
      await expect(record).toHaveCount(1);
      await expect(record).toHaveAttribute("href", RECORD(c.slug));
    });

    test("every figure states what it is", async ({ page }) => {
      await openSettled(page);
      for (const [id, phrase] of c.captions) await expect(page.locator(`#${id} figcaption`).first(), id).toContainText(phrase);
    });

    test("instruments: readouts match the committed research tables", async ({ page }) => {
      await openSettled(page);
      await c.instruments(page);
    });

    test("published figures are byte-identical; nothing else is served", async ({ page, request }) => {
      await openSettled(page);
      const links = page.locator(`a[href^='/research/${c.slug}/figures/']`);
      await expect(links).toHaveCount(Object.keys(c.figures).length);
      for (const href of await links.evaluateAll((as) => as.map((a) => a.getAttribute("href")!))) {
        const name = href.split("/").pop()!;
        const res = await request.get(href);
        expect(res.status(), href).toBe(200);
        expect(res.headers()["content-type"]).toBe("image/png");
        expect(Buffer.compare(await res.body(), readFileSync(path.join(ROOT, "docs", "research", c.figures[name]))), `${href} is byte-identical`).toBe(0);
      }
      for (const hidden of [...c.hidden, "secret.txt"]) {
        expect((await request.get(`/research/${c.slug}/figures/${encodeURIComponent(hidden)}`)).status(), hidden).toBe(404);
      }
    });

    test("entrance plays once per session and any key finishes it", async ({ page }) => {
      await page.goto(URL);
      const overlay = page.locator("[class*='entrance']").first();
      await expect(overlay).toBeVisible();
      await expect(page.locator("html")).toHaveAttribute(introAttr, "running");
      // The entrance shows this chapter's plate.
      await expect(overlay.locator("[data-plate]")).toContainText(c.slug.toUpperCase());
      await page.keyboard.press("Shift");
      await expect(page.locator("html")).toHaveAttribute(introAttr, "done");
      await expect(overlay).toBeHidden();
      await page.reload();
      await expect(page.locator("html")).toHaveAttribute(introAttr, "off");
      expect(await page.evaluate(() => sessionStorage.getItem("apex-lab-m01-intro"))).toBeNull();
    });

    test("reduced motion: no entrance, no replay control, content complete", async ({ browser }) => {
      const ctx = await browser.newContext({ reducedMotion: "reduce" });
      const page = await ctx.newPage();
      await page.goto(URL);
      await expect(page.locator("html")).toHaveAttribute(introAttr, "off");
      await expect(page.locator("[class*='entrance']").first()).toBeHidden();
      await expect(page.getByRole("button", { name: "Replay entrance" })).toHaveCount(0);
      await page.locator("#interpretation").scrollIntoViewIfNeeded();
      await expect(page.locator("#interpretation h2")).toHaveCSS("opacity", "1");
      await ctx.close();
    });

    test("phone width: no horizontal overflow, phone drawings shown", async ({ page }) => {
      await page.setViewportSize({ width: 390, height: 844 });
      await openSettled(page);
      // Let every instrument measure itself.
      await page.waitForTimeout(150);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(overflow).toBeLessThanOrEqual(0);
      await expect(page.locator("svg[class*='narrow']")).toHaveCount(c.narrow);
      for (const svg of await page.locator("svg[class*='narrow']").all()) await expect(svg).toBeVisible();
      for (const svg of await page.locator("svg[class*='wide']").all()) await expect(svg).toBeHidden();
    });
  });
}
