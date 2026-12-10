/**
 * The M07 research chapter (/research/m07): seven scenes on the M01 chapter
 * system. The battle matrix (scene 02) and the motion shell are client
 * components; every other figure is drawn on the server.
 *
 * Sources: the committed M07 evidence matrices (amendment A1 and the original
 * frozen rules), acceptance figures, parity table and the Montréal 2024 run,
 * read and checked by facts.ts; values the M07 chapter states that no table
 * carries are in RECORD. Twenty development sessions, FastF1 only; not
 * independently validated. No zone time is drawn or printed: the three
 * published timing figures, which draw model gap curves between timing lines,
 * stay in the research record (publication policy v2.0).
 */
import type { ReactNode } from "react";
import { ChapterShell } from "@/components/m01/ChapterShell";
import { fmt } from "@/components/m02/model";
import s from "@/components/m01/chapter.module.css";
import m from "@/components/m02/m02.module.css";
import { Cols, LabPlate, Ledger, NextScene, Originals, SceneHead, type LedgerColumn } from "@/components/lab/Parts";
import l from "@/components/lab/lab.module.css";
import { Matrix } from "./Matrix";
import { RECORD, type M07Data } from "./facts";

const r1 = (v: number) => Math.round(v * 10) / 10;
const pct = (v: number) => `${(v * 100).toFixed(1)} %`;

export const SCENES = [
  { id: "opening", label: "Opening" },
  { id: "matrix", label: "Sixty battles" },
  { id: "rules", label: "The rules" },
  { id: "shortfall", label: "Shortfall" },
  { id: "checks", label: "Checks" },
  { id: "interpretation", label: "Interpretation" },
  { id: "next", label: "Toward M08" },
] as const;

/**
 * Published M07 figures shown here, by served name. The three timing figures
 * (Montréal 2024 A, Shanghai 2024 B, Las Vegas 2026 A), which draw model gap
 * curves between timing lines, are withheld; their names answer 404.
 */
export const FIGURES = [
  { file: "m07_acceptance_matrix.png", w: 1680, h: 1616, title: "M07: every battle under both rule sets" },
  { file: "montreal-2024_a_01_circuit_speed_maps.png", w: 1950, h: 703, title: "Montréal 2024 A: speed maps of the two tied laps and their difference" },
  { file: "baku-2026_c_02_lap_overlay.png", w: 1950, h: 1641, title: "Baku 2026 C: full lap, zones Z2 and Z3 hatched for a yellow flag" },
  { file: "baku-2026_c_03_corner_atlas_p1.png", w: 1950, h: 1369, title: "Baku 2026 C: corner atlas, page 1, flagged zones labelled" },
  { file: "baku-2026_a_01_circuit_speed_maps.png", w: 1950, h: 863, title: "Baku 2026 A: speed maps" },
  { file: "baku-2026_a_04_corner_phase_summary.png", w: 1950, h: 984, title: "Baku 2026 A: entry, minimum and exit speed differences by zone" },
  { file: "baku-2026_a_05_event_locations.png", w: 1950, h: 961, title: "Baku 2026 A: braking onset, minimum speed and full throttle stations" },
  { file: "baku-2026_a_08_data_quality.png", w: 1950, h: 1276, title: "Baku 2026 A: sampling, removed samples, registration spread and checks" },
  { file: "portimao-2021_a_01_circuit_speed_maps.png", w: 1950, h: 705, title: "Portimão 2021 A: speed maps" },
  { file: "suzuka-2025_a_06_following_straights.png", w: 1950, h: 1036, title: "Suzuka 2025 A: speed on the following straights" },
] as const;

/* ------------------------------------------------------------ scene 01 */

const STEPS: [string, string][] = [
  ["Session", "FastF1, one call"],
  ["Classification", "checked against the FIA"],
  ["Battles A, B, C", "from the knockout rules"],
  ["Deciding laps", "official time to the ms"],
  ["Cleaning", "frozen frames removed"],
  ["Reference", "other teams' laps"],
  ["Registration", "four related methods"],
  ["Status", "complete, limited, rejected"],
];

function Pipeline({ narrow }: { narrow?: boolean }) {
  if (narrow) {
    const W = 360;
    const rowH = 44;
    const H = STEPS.length * rowH + 8;
    return (
      <svg className={m.narrow} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`The M07 backend, in order: ${STEPS.map(([a, b]) => `${a}, ${b}`).join("; ")}.`}>
        <path className={l.rule} d={`M12 ${rowH / 2}V${(STEPS.length - 0.5) * rowH}`} />
        {STEPS.map(([a, b], i) => {
          const y = i * rowH + rowH / 2;
          return (
            <g key={a}>
              <rect x={6} y={y - 6} width={12} height={12} className={i === STEPS.length - 1 ? `${l.slot} ${l.slotOn}` : l.slot} />
              <text className={m.rowName} x={30} y={y - 2}>
                {a}
              </text>
              <text className={m.rowSub} x={30} y={y + 13}>
                {b}
              </text>
            </g>
          );
        })}
      </svg>
    );
  }
  const W = 1200;
  const H = 120;
  const step = (W - 20) / STEPS.length;
  const y = 40;
  return (
    <svg className={m.wide} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`The M07 backend, in order: ${STEPS.map(([a, b]) => `${a}, ${b}`).join("; ")}.`}>
      <path className={l.rule} d={`M${10 + step / 2} ${y}H${10 + step * (STEPS.length - 0.5)}`} />
      {STEPS.map(([a, b], i) => {
        const x = r1(10 + step * (i + 0.5));
        return (
          <g key={a}>
            <rect x={x - 7} y={y - 7} width={14} height={14} className={i === STEPS.length - 1 ? `${l.slot} ${l.slotOn}` : l.slot} />
            <text className={m.rowName} x={x} y={y + 34} textAnchor="middle">
              {a}
            </text>
            <text className={m.rowSub} x={x} y={y + 52} textAnchor="middle">
              {b}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

function Opening({ data }: { data: M07Data }) {
  return (
    <section id="opening" className={`${s.scene} ${s.opening}`} aria-labelledby="m07-title" data-scene="0">
      <div className={s.openGrid}>
        <div>
          <h1 id="m07-title" className={s.title} data-intro="lead">
            <span className={s.numeral}>M07</span> <span className={s.titleText}>Integrated backend research</span>
          </h1>
          <blockquote className={s.question} data-intro="support">
            <p>{RECORD.question}</p>
            <footer>Research question, as recorded in the milestone register</footer>
          </blockquote>
        </div>
        <dl className={s.facts} data-intro="facts">
          <div className={s.fact}>
            <dt>Sessions</dt>
            <dd>
              <span className={s.factValue}>{data.sessions.length}</span>
              <span className={s.factSub}>qualifying sessions from 2019 to 2026, seven of them first opened after the amended rules were frozen</span>
            </dd>
          </div>
          <div className={s.fact}>
            <dt>Battles</dt>
            <dd>
              <span className={s.factValue}>{data.sessions.length * 3}</span>
              <span className={s.factSub}>the pole battle and both knockout cuts of every session, each with an explicit status</span>
            </dd>
          </div>
          <div className={s.fact}>
            <dt>Complete</dt>
            <dd>
              <span className={s.factValue}>
                {data.a1.all.complete} of {data.a1.all.eligible}
              </span>
              <span className={s.factSub}>
                eligible battles, {pct(data.a1.all.rate)}, against a 90&nbsp;% benchmark set before the results
              </span>
            </dd>
          </div>
          <div className={`${s.fact} ${s.factGap}`}>
            <dt>Corner timing</dt>
            <dd>
              <span className={s.factValue}>Unavailable</span>
              <span className={s.factSub}>every zone time difference is reported as unresolved</span>
            </dd>
          </div>
        </dl>
      </div>

      <figure className={s.openFigure} data-intro="figure">
        <div className={s.openTraces}>
          <Pipeline />
          <Pipeline narrow />
        </div>
        <figcaption className={s.caption}>
          The backend, from a season and a Grand Prix to a status for each of its three decisive battles. Every analytical step reuses a
          method tested in an earlier chapter; M07 adds the orchestration, the check against the FIA&apos;s published classification and the
          evidence rules. A schematic, not data.
        </figcaption>
      </figure>
    </section>
  );
}

/* ------------------------------------------------------------ scene 02 */

function MatrixScene({ data }: { data: M07Data }) {
  return (
    <section id="matrix" className={s.scene} aria-labelledby="matrix-h" data-scene="1">
      <SceneHead id="matrix" title="Sixty battles, each with its reasons">
        Every battle ends with a status and the reasons for it, and the backend refuses to guess when the evidence is incomplete. Choose a
        battle; switch the rules to see the same sessions under the original protocol.
      </SceneHead>

      <figure className={s.instrumentFigure}>
        <Matrix sessions={data.sessions} start={{ session: "Spielberg 2023", battle: "B" }} />
        <figcaption className={s.caption}>
          From the committed evidence matrices, both rule sets: real FastF1 timing and telemetry, one lap per driver, development sessions
          only. A complete battle is a comparison the evidence supports, not a resolved time difference: no zone time is resolved in any of
          them.
        </figcaption>
      </figure>

      <p className={s.statement} data-reveal>
        {data.counts.analysed} of {data.sessions.length * 3} battles were analysed and {data.counts.rejected} rejected; no failure is
        unexplained.
      </p>
    </section>
  );
}

/* ------------------------------------------------------------ scene 03 */

function AcceptBars({ data, narrow }: { data: M07Data; narrow?: boolean }) {
  const W = narrow ? 360 : 1200;
  const L = narrow ? 0 : 330;
  const Rp = narrow ? 44 : 120;
  const top = 24;
  const rowH = narrow ? 58 : 40;
  const rows = [
    { name: "Original rules, 13 sessions", sub: "the historical record", r: data.original, key: false },
    { name: "Amendment A1, same 13 sessions", sub: "retrospective, not a test", r: data.a1.original13, key: false },
    { name: "Amendment A1, 7 later sessions", sub: "prospective, the fairer test", r: data.a1.prospective, key: false },
    { name: "Amendment A1, all 20 sessions", sub: "the decision figure", r: data.a1.all, key: true },
  ];
  const H = top + rows.length * rowH + 30;
  const X = (v: number) => r1(L + v * (W - L - Rp));
  const yb = top + rows.length * rowH - 6;
  return (
    <svg
      className={narrow ? m.narrow : m.wide}
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={`Complete battles among eligible battles: ${rows.map((x) => `${x.name}, ${x.r.complete} of ${x.r.eligible}, ${pct(x.r.rate)}`).join("; ")}. Benchmark 90 %.`}
    >
      {[0, 0.25, 0.5, 0.75, 1].map((t) => (
        <g key={t}>
          <path className={t === 0 ? m.axis : s.openGrid1} d={`M${X(t)} ${top - 8}V${yb}`} />
          <text className={m.axTick} x={X(t)} y={H - 8} textAnchor="middle">
            {Math.round(t * 100)}
            {t === 1 ? " %" : ""}
          </text>
        </g>
      ))}
      <path className={m.refLine} d={`M${X(RECORD.target)} ${top - 12}V${yb}`} />
      <text className={m.bandLbl} x={X(RECORD.target) - 4} y={top - 14} textAnchor="end">
        benchmark 90 %
      </text>
      {rows.map((x, k) => {
        const y = top + k * rowH;
        const by = narrow ? y + 24 : y + 4;
        const txt = `${pct(x.r.rate)}${narrow ? "" : `, ${x.r.complete} of ${x.r.eligible}`}`;
        const tw = txt.length * (narrow ? 6 : 6.4);
        const end = X(x.r.rate) + 6;
        const cross = end < X(RECORD.target) + 4 && end + tw > X(RECORD.target) - 4;
        const tx = cross ? X(RECORD.target) + 6 : end;
        return (
          <g key={x.name}>
            <text className={x.key ? m.rowName : m.rowSub} x={0} y={narrow ? y + 12 : y + 16} style={narrow ? { fontSize: 11.5 } : undefined}>
              {x.name}
            </text>
            {!narrow ? (
              <text className={m.rowSub} x={0} y={y + 31} style={{ fontSize: 11 }}>
                {x.sub}
              </text>
            ) : null}
            <rect x={X(0)} y={by} width={X(x.r.rate) - X(0)} height={narrow ? 16 : 22} className={x.key ? l.bar : l.barSoft} />
            <text className={x.key ? m.val : m.rowSub} x={tx} y={by + (narrow ? 12 : 16)}>
              {txt}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

const LAYERS: [string, string, string][] = [
  ["1. Execution", "Did the analysis run without an unexplained failure?", "Yes"],
  ["2. Official validity", "Is the classification FIA-verified, and are both deciding laps valid?", "Yes"],
  ["3. Telemetry", "Does the telemetry support the measurements: gaps up to 1.5 s, full coverage?", "Yes"],
  ["4. Corner interpretability", "Is a given zone a like-for-like comparison?", "No: the affected zones are marked"],
  ["5. Context", "Red flags, yellow flags, weather, compounds", "No: reported with its evidence"],
];

function Rules({ data }: { data: M07Data }) {
  return (
    <section id="rules" className={s.scene} aria-labelledby="rules-h" data-scene="2">
      <SceneHead id="rules" title="Changing the rules, in the open">
        The acceptance rules were frozen before the first full sweep, and they counted red flags, yellow flags and wet weather against a
        battle. The owner judged that too broad. The amendment separates evidence from context, and the original result stays on the record.
      </SceneHead>

      <figure className={m.figure}>
        <div className={l.tableWrap} role="region" aria-label="Five layers, kept separate under amendment A1" tabIndex={0}>
          <table className={l.table}>
            <caption>Five layers, kept separate under amendment A1</caption>
            <Cols spans={[3, 6, 3]} />
            <thead>
              <tr>
                <th scope="col">Layer</th>
                <th scope="col">Question</th>
                <th scope="col">Can it downgrade a battle?</th>
              </tr>
            </thead>
            <tbody>
              {LAYERS.map(([a, b, c]) => (
                <tr key={a}>
                  <th scope="row">{a}</th>
                  <td>{b}</td>
                  <td>
                    <span className={l.cellNote}>{c}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <figcaption className={s.caption}>
          From the acceptance protocol and amendment A1, written before the prospective sweep. A lap that overlaps a
          red-flag suspension is still rejected; a yellow flag marks only the zones its marshal sector overlaps.
        </figcaption>
      </figure>

      <figure className={`${m.figure} ${l.block}`}>
        <AcceptBars data={data} />
        <AcceptBars data={data} narrow />
        <figcaption className={s.caption}>
          Complete battles among eligible battles under each assessment, from the committed acceptance figures. The rise from{" "}
          {pct(data.original.rate)} to {pct(data.a1.all.rate)} is not a like-for-like gain: both the rules and the sessions changed.
        </figcaption>
      </figure>

      <div className={s.twoCol}>
        <p data-reveal>
          On the same thirteen sessions the amendment moves the figure from {pct(data.original.rate)} to {pct(data.a1.original13.rate)}. That
          is reclassification, not better telemetry, and it is no test of the amendment, whose author knew those sessions. The seven sessions
          opened afterwards are the fairer test: {data.a1.prospective.complete} of {data.a1.prospective.eligible},{" "}
          {pct(data.a1.prospective.rate)}. All twenty together give {data.a1.all.complete} of {data.a1.all.eligible}, below the benchmark,
          and the benchmark was not moved.
        </p>
        <p className={s.pull} data-reveal>
          The target was not met, and the record says so.
        </p>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------ scene 04 */

function RefLength({ data, narrow }: { data: M07Data; narrow?: boolean }) {
  const W = narrow ? 360 : 1200;
  const L = narrow ? 0 : 300;
  const Rp = narrow ? 66 : 140;
  const top = 30;
  const rowH = narrow ? 50 : 34;
  const cal = data.hockenheim[0].calM;
  const rows = [
    ...data.hockenheim.map((h) => ({ name: `Battle ${h.battle} reference`, v: h.refM, key: true })),
    { name: "Median calibration path", v: cal, key: false },
    { name: "Rebuilt without two laps", v: RECORD.hockenheim.rebuiltM, key: false },
  ];
  const H = top + rows.length * rowH + 30;
  const lo = 4300;
  const hi = 5300;
  const X = (v: number) => r1(L + ((v - lo) / (hi - lo)) * (W - L - Rp));
  const yb = top + rows.length * rowH - 6;
  const pub = RECORD.hockenheim.publishedKm * 1000;
  const bx0 = X(cal * (1 - RECORD.hockenheim.tolerance));
  const bx1 = X(cal * (1 + RECORD.hockenheim.tolerance));
  return (
    <svg
      className={narrow ? m.narrow : m.wide}
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={`Hockenheim 2019 reference lengths: ${rows.map((x) => `${x.name} ${fmt.n(x.v, 1)} m`).join("; ")}. Tolerance 2 % of the calibration path; published length ${fmt.n(pub, 0)} m.`}
    >
      {/* Desktop: one band and one line through every row. Phone: the row names sit on their own line,
          so band and line are drawn only across each row's marks and leave the names clear. */}
      {(narrow ? rows.map((_, k) => [top + k * rowH + 22, 16]) : [[top - 8, yb - top + 8]]).map(([y0, h]) => (
        <g key={y0}>
          <rect className={l.band} x={bx0} y={y0} width={bx1 - bx0} height={h} />
          <path className={m.refLine} d={`M${X(pub)} ${y0}v${h}`} />
        </g>
      ))}
      <text className={m.bandLbl} x={bx0} y={top - 14}>
        ±2 %
      </text>
      {!narrow ? (
        <text className={m.bandLbl} x={X(pub) + 5} y={top - 14}>
          published 4.574 km
        </text>
      ) : null}
      {(narrow ? [4500, 5000] : [4400, 4600, 4800, 5000, 5200]).map((t, i, a) => (
        <g key={t}>
          <path className={s.openGrid1} d={`M${X(t)} ${top - 8}V${yb}`} />
          <text className={m.axTick} x={X(t)} y={H - 8} textAnchor="middle">
            {fmt.n(t, 0)}
            {i === a.length - 1 ? " m" : ""}
          </text>
        </g>
      ))}
      {rows.map((x, k) => {
        const y = top + k * rowH;
        const ty = narrow ? y + 12 : y + 16;
        const my = narrow ? y + 30 : y + 11;
        const left = x.v < pub && X(pub) - X(x.v) < 90;
        const label = `${fmt.n(x.v, 1)} m`;
        const stemEnd = left ? X(x.v) - 15 - label.length * (narrow ? 6 : 6.4) : X(x.v);
        return (
          <g key={x.name}>
            <text className={x.key ? m.rowName : m.rowSub} x={0} y={ty} style={narrow ? { fontSize: 11.5 } : undefined}>
              {x.name}
            </text>
            <path className={l.rule} d={`M${X(lo)} ${my}H${r1(stemEnd)}`} opacity={0.3} />
            <circle cx={X(x.v)} cy={my} r={4.4} className={x.key ? l.mark : l.markHollow} />
            <text className={x.key ? m.val : m.rowSub} x={left ? X(x.v) - 9 : X(x.v) + 9} y={my + 4} textAnchor={left ? "end" : "start"} style={narrow ? { fontSize: 11 } : undefined}>
              {label}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

function Shortfall({ data }: { data: M07Data }) {
  const short = data.sessions.flatMap((x) => x.a1).filter((b) => b.eligible && b.status !== "complete");
  return (
    <section id="shortfall" className={s.scene} aria-labelledby="shortfall-h" data-scene="3">
      <SceneHead id="shortfall" title="Five battles, five stated causes">
        Five eligible battles are not complete. Each has a cause the backend recorded before anyone looked at a corner, and none is an
        unexplained failure.
      </SceneHead>

      <figure className={m.figure}>
        <div className={l.tableWrap} role="region" aria-label="Eligible battles that are not complete" tabIndex={0}>
          <table className={l.table}>
            <caption>Eligible battles that are not complete</caption>
            <Cols spans={[2, 2, 1, 7]} />
            <thead>
              <tr>
                <th scope="col">Battle</th>
                <th scope="col">Laps</th>
                <th scope="col" className={l.num}>
                  Margin
                </th>
                <th scope="col">Status and cause</th>
              </tr>
            </thead>
            <tbody>
              {short.map((b) => (
                <tr key={`${b.session}${b.battle}`}>
                  <th scope="row">
                    {b.session} {b.battle}
                  </th>
                  <td>
                    {b.a} against {b.b}
                  </td>
                  <td className={l.num}>{b.marginMs}&nbsp;ms</td>
                  <td>
                    {b.status}
                    <span className={l.cellNote}>{b.reasons.join(" ")}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <figcaption className={s.caption}>
          From the committed evidence matrix under amendment A1, reasons as recorded with their codes written out. Each is a data limitation
          or an unresolved official record, not a software defect.
        </figcaption>
      </figure>

      <figure className={`${m.figure} ${l.block}`}>
        <RefLength data={data} />
        <RefLength data={data} narrow />
        <figcaption className={s.caption}>
          Hockenheim 2019: the circuit reference each battle built, against the median path of the calibration laps and its 2&nbsp;%
          tolerance, from the committed evidence matrix; the dotted line is the published 4.574&nbsp;km. The rebuilt length is the chapter&apos;s causal check, run once and not used to change
          the pipeline.
        </figcaption>
      </figure>

      <div className={s.twoCol}>
        <p data-reveal>
          At Hockenheim, M07 traced the stretch to two calibration laps ({RECORD.hockenheim.badLaps}), each with three position samples
          placed 265 to 340&nbsp;m off the circuit. The reference builder pools and smooths every calibration lap without a screen, so they
          stretched the reference by 10 to 14&nbsp;%. Rebuilt without those two laps it measures {fmt.n(RECORD.hockenheim.rebuiltM, 1)}&nbsp;m, in
          line with the published {RECORD.hockenheim.publishedKm}&nbsp;km. The pipeline was not changed after seeing a prospective result.
          M08 later revised the cause: the samples lie on the circuit, but the position stream is displaced in time at the timing line, so
          the builder projected them onto the wrong part of the track; the 265 to 340&nbsp;m were the sideways offsets of that projection.
        </p>
        <p className={s.pull} data-reveal>
          The length check stopped a distorted reference before any corner was compared.
        </p>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------ scene 05 */

function Checks({ data }: { data: M07Data }) {
  const [rus, ver] = data.tie;
  const sec = (v: number) => (v / 1000).toFixed(3);
  const clock = (x: string) => x.split(":").reduce((p, v) => p * 60 + Number(v), 0);
  const dt = clock(ver.set) - clock(rus.set);
  const lead = `${Math.floor(dt / 60)} min ${dt % 60} s`;
  const rows: [string, string][] = [
    ["M03 regression", `The three Baku 2026 battles reproduce exactly: ${data.regression.join(", ")} ms.`],
    ["M04 regression", `The ${RECORD.m04Tables} published M04 tables reproduce to within 1e-6.`],
    [
      "FIA classification",
      `${data.fia.sessions} of ${data.fia.sessions} sessions verified, ${fmt.n(data.fia.fields)} fields: ${data.fia.agree} agree on every field; Melbourne 2026 differs on ${data.fia.melbourneDrivers} drivers who set no time, and the FIA document is used.`,
    ],
    ["Deciding laps", `${data.laps} of ${data.laps} confirmed against the FIA time of day, the largest difference ${data.setTimeMax.toFixed(2)} s; the FIA prints to the second.`],
    ["Car numbers", `${fmt.n(RECORD.carNumbers.values)} values in ${RECORD.carNumbers.files} tables and files, none with a leading zero or a decimal.`],
    ["Parity", `Each battle run alone reproduces the all-battle run: statuses, reasons and eight tables identical for all ${data.parity} battles compared.`],
    ["Tests", `${RECORD.tests} passed, none failed; Ruff clean.`],
  ];
  return (
    <section id="checks" className={s.scene} aria-labelledby="checks-h" data-scene="4">
      <SceneHead id="checks" title="Checked against the official record">
        The backend compares every classification it builds with the FIA&apos;s published document, field by field, and confirms every
        deciding lap against the official time of day. Agreement there is agreement between two records of the same timing, not a physical
        validation of it.
      </SceneHead>

      <figure className={m.figure}>
        <div className={l.tableWrap} role="region" aria-label="Verification" tabIndex={0}>
          <table className={l.table}>
            <caption>Verification</caption>
            <Cols spans={[2, 10]} />
            <tbody>
              {rows.map(([a, b]) => (
                <tr key={a}>
                  <th scope="row">{a}</th>
                  <td>{b}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <figcaption className={s.caption}>
          From the committed evidence matrix and parity table, with the counts the M07 chapter states for regressions, car numbers and tests.
          Software verification of a development panel; none of it opens a protected validation session.
        </figcaption>
      </figure>

      <figure className={`${m.figure} ${l.block}`}>
        <div className={l.tableWrap} role="region" aria-label="Montréal 2024, a pole decided on a tie" tabIndex={0}>
          <table className={l.table}>
            <caption>Montréal 2024, a pole decided on a tie</caption>
            <Cols spans={[4, 4, 4]} />
            <thead>
              <tr>
                <th scope="col"></th>
                <th scope="col">
                  {rus.code}, {rus.team}
                </th>
                <th scope="col">
                  {ver.code}, {ver.team}
                </th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <th scope="row">Q3 lap</th>
                <td>{rus.lap}</td>
                <td>{ver.lap}</td>
              </tr>
              <tr>
                <th scope="row">Official time</th>
                <td>1:{sec(rus.ms - 60000).padStart(6, "0")}</td>
                <td>1:{sec(ver.ms - 60000).padStart(6, "0")}</td>
              </tr>
              <tr>
                <th scope="row">Time set, UTC</th>
                <td>{rus.set}</td>
                <td>{ver.set}</td>
              </tr>
              <tr>
                <th scope="row">Sectors, s</th>
                <td>{rus.s.map(sec).join(" / ")}</td>
                <td>{ver.s.map(sec).join(" / ")}</td>
              </tr>
              <tr>
                <th scope="row">Classified</th>
                <td>1st</td>
                <td>2nd</td>
              </tr>
            </tbody>
          </table>
        </div>
        <figcaption className={s.caption}>
          Official timing, exact, from the committed Montréal 2024 run. Both laps carry exactly 72,000&nbsp;ms; {rus.code}&apos;s lap was set {lead} earlier, so{" "}
          {rus.code} ranks first under Art. 39.4(a)(iv) of the 2024 Sporting Regulations. The FIA document agrees on all {data.canadaFields} compared
          fields and on the order.
        </figcaption>
      </figure>

      <div className={s.twoCol}>
        <p data-reveal>
          Equal lap times, different laps: {ver.code} was {rus.s[0] - ver.s[0]}&nbsp;ms faster to the first timing line and {rus.code}{" "}
          {ver.s[1] - rus.s[1]}&nbsp;ms faster through the second sector. The ordering does not depend on input row order or on the starting
          grid. The battle is complete, and its corner comparison is a set of observations about two single laps.
        </p>
        <p className={s.pull} data-reveal>
          A tie is resolved by the regulations, not by the telemetry.
        </p>
      </div>

      <Originals
        slug="m07"
        figures={FIGURES}
        note="Original M07 research figures, unaltered: the acceptance matrix and battle figures from the published runs. Each opens at full resolution. The three timing figures, which draw model gap curves between timing lines, remain in the research record and are not shown here."
      />
    </section>
  );
}

/* ------------------------------------------------------------ scene 06 */

function ledger(data: M07Data): LedgerColumn[] {
  return [
    {
      head: "Established, development panel",
      items: [
        [`One backend runs from a session name to a status for every battle: ${data.sessions.length * 3} battles in ${data.sessions.length} sessions, none failing unexplained.`, "M07 results"],
        [`Every classification checked against the FIA document: ${fmt.n(data.fia.fields)} fields, one documented difference.`, "M07 verification"],
        ["Deleted, tied and interrupted laps are handled by stated rule, never by substitution.", "M07 method"],
        ["Context (flags, weather, compounds) is reported with its evidence and kept apart from validity.", "M07 A1"],
      ],
    },
    {
      head: "Not met, and not claimed",
      items: [
        [`The 90 % benchmark: ${data.a1.all.complete} of ${data.a1.all.eligible} eligible battles, ${pct(data.a1.all.rate)}; prospective sessions alone ${pct(data.a1.prospective.rate)}.`, "M07 closure"],
        ["Any resolved zone or corner time difference: none, by design.", "M07, M06"],
        ["That the rise from 72.7 % is a software gain: the rules and the sessions both changed.", "M07 results"],
        ["Independent validation: the protected sessions were never opened.", "M07"],
      ],
    },
    {
      head: "Open limits",
      items: [
        ["Reference robustness: a faulty position stream in calibration laps can stretch the reference, and M07 has no screen for it. M08 builds one.", "M07, M08"],
        ["An ambiguous deletion message at Spielberg 2023 that cannot be tied to a lap.", "M07"],
        ["Each battle is one lap per driver: no repeatable trait, and no split between driver, car, set-up, tyres or track.", "M07"],
        ["Wet-session references thin out in places and are filled.", "M07 Sochi 2021"],
      ],
    },
  ];
}

function Interpretation({ data }: { data: M07Data }) {
  return (
    <section id="interpretation" className={s.scene} aria-labelledby="interpretation-h" data-scene="5">
      <SceneHead id="interpretation" title="What the backend does, and what it cannot yet claim">
        M07 joins the earlier chapters into one reproducible path from a session to a verified comparison, and it refuses to guess when the
        evidence is incomplete. It closed as an engineering milestone with its acceptance target visibly missed.
      </SceneHead>
      <Ledger columns={ledger(data)} />
    </section>
  );
}

/* ------------------------------------------------------------ the chapter */

export function Chapter({ data, plateArt }: { data: M07Data; plateArt: ReactNode }) {
  return (
    <ChapterShell
      chapter="m07"
      scenes={SCENES.map((x) => ({ id: x.id, label: x.label }))}
      plate={<LabPlate slug="m07" art={plateArt} />}
    >
      <Opening data={data} />
      <MatrixScene data={data} />
      <Rules data={data} />
      <Shortfall data={data} />
      <Checks data={data} />
      <Interpretation data={data} />
      <NextScene
        index={6}
        slug="m07"
        lead="Every chapter so far rests on two inputs taken on trust: the position feed that builds the circuit reference, and the official timing labels that score it. The next chapter tests both. Its question:"
        question="Can the circuit reference and the official timing labels be trusted?"
        href="/research/m08"
        linkLabel="M08, timing integrity and evidence"
        data={
          <>
            Twenty Grand Prix qualifying sessions, 2019 to 2026: FastF1 3.9.2 classifications, timing, race-control messages, car and position
            data; FIA Final Qualifying Classifications by link and hash only. The chapter reads the committed M07 evidence matrices unchanged.
          </>
        }
        status={<>Real data, development sessions only; software verified, acceptance benchmark not met; no independent validation. Zone time allocation Unavailable, not shown.</>}
      />
    </ChapterShell>
  );
}
