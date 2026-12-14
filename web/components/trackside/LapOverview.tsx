"use client";

import { useId, useState } from "react";
import type { CSSProperties } from "react";
import type { Comparison, Lap, LapSeries, Role, SessionDetails } from "@/lib/trackside/contract";
import { lapTime, sectorTime, UNAVAILABLE } from "@/lib/trackside/format";
import { covered } from "@/lib/trackside/geometry";
import { contrast, GROUND } from "@/lib/trackside/identity/resolve";
import { useTrackside } from "@/lib/trackside/store";
import type { TracksideStore } from "@/lib/trackside/store";
import {
  battleLabel,
  compoundName,
  lapsText,
  sectorResult,
  speedText,
  trackStatusLabel,
  weatherRows,
  type SectorResult,
} from "@/lib/trackside/workstation";

import type { PairView } from "./pair";
import { PaneState } from "./PaneState";
import { RoleKey } from "./RoleKey";
import styles from "./LapOverview.module.css";

export type SampledSpeeds = { A: number | null; B: number | null; pending: boolean };
const TABS = ["Lap overview", "Comparison", "Conditions"] as const;
const DASH = "–";

function code(pair: PairView, role: Role): string {
  return pair[role]?.identity.code ?? role;
}

function notes(list: string[]): string {
  return list.length ? list.join(" · ") : "None reported";
}

function sampled(lap: LapSeries | null | undefined) {
  const speed: number[] = [];
  const throttle: number[] = [];
  let brakeOn = 0;
  let brakeCount = 0;
  for (const point of lap?.points ?? []) {
    const time = point.elapsed_ms;
    if (!lap || time === null || time === undefined) continue;
    if (typeof point.values.speed_kmh === "number" && covered(lap, "speed_kmh", time)) speed.push(point.values.speed_kmh);
    if (typeof point.values.throttle_pct === "number" && covered(lap, "throttle_pct", time)) throttle.push(point.values.throttle_pct);
    if (typeof point.values.brake === "boolean" && covered(lap, "brake", time)) {
      brakeCount++;
      if (point.values.brake) brakeOn++;
    }
  }
  const mean = (values: number[]) => values.length ? values.reduce((sum, value) => sum + value, 0) / values.length : null;
  return [
    speed.length ? speedText(Math.max(...speed)) : DASH,
    mean(speed) === null ? DASH : speedText(mean(speed)),
    speed.length ? speedText(Math.min(...speed)) : DASH,
    throttle.length ? `${mean(throttle)?.toFixed(1)} %` : DASH,
    brakeCount ? `${(100 * brakeOn / brakeCount).toFixed(1)} %` : DASH,
  ];
}

function lapAndSegment(lap: Lap): string {
  return `${lap.lap_number} · ${lap.segment ?? DASH}`;
}

function tyre(lap: Lap): string {
  const compound = compoundName(lap.context.tyre_compound);
  const age = lap.context.tyre_life_laps;
  if (compound && age !== null) return `${compound}, ${lapsText(age)}`;
  if (compound) return compound;
  if (age !== null) return lapsText(age);
  return UNAVAILABLE;
}

function rank(data: Comparison, role: Role): string {
  const n = data.classification?.ranks[role] ?? null;
  return n === null ? UNAVAILABLE : `P${n}`;
}

function battleOf(data: Comparison, details: SessionDetails | null) {
  return data.mode === "free" ? undefined : details?.battles.find((b) => b.battle_id === data.battle_id);
}

function battleText(data: Comparison, details: SessionDetails | null): string {
  if (data.mode === "free") return "Free comparison";
  const battle = battleOf(data, details);
  return battle ? battleLabel(battle) : UNAVAILABLE;
}

/** Lap timing, descriptive sample statistics, and the context the provider recorded. */
export function LapOverview({
  store,
  pair,
  speeds,
}: {
  store: TracksideStore;
  pair: PairView;
  speeds: SampledSpeeds;
}) {
  const pane = useTrackside(store, (s) => s.comparison);
  const details = useTrackside(store, (s) => s.session.data);
  const elapsed = useTrackside(store, (s) => s.elapsed.data);
  const [tab, setTab] = useState(0);
  const tabId = useId();
  const data = pane.data;
  const A = data?.roles.A ?? null;
  const B = data?.roles.B ?? null;

  if ((pane.status !== "ready" && pane.status !== "limited") || !data || !A || !B) {
    return (
      <PaneState
        pane={pane}
        title="Lap overview"
        idleText="Battle, tyres and conditions appear when a battle or two laps are chosen."
        onRetry={() => void store.retry("comparison")}
      />
    );
  }

  const a = code(pair, "A");
  const b = code(pair, "B");
  const speed = (v: number | null) => (v === null && speeds.pending ? "Loading" : speedText(v));
  const telemetry = elapsed?.comparison_id === data.comparison_id ? elapsed : null;
  const statsA = tab === 1 ? sampled(telemetry?.roles.A) : [];
  const statsB = tab === 1 ? sampled(telemetry?.roles.B) : [];

  return (
    <div key={`${data.comparison_id}|${A.lap_id}|${B.lap_id}`} className={styles.overview}>
      <div className={styles.tabs} role="tablist" aria-label="Lap analysis">
        {TABS.map((label, i) => (
          <button key={label} type="button" role="tab" id={`${tabId}-${i}`} aria-selected={tab === i}
            aria-controls={`${tabId}-panel`} tabIndex={tab === i ? 0 : -1} onClick={() => setTab(i)}
            onKeyDown={(event) => {
              const direction = event.key === "ArrowLeft" ? -1 : event.key === "ArrowRight" ? 1 : 0;
              if (!direction) return;
              event.preventDefault();
              const next = (i + direction + TABS.length) % TABS.length;
              setTab(next);
              document.getElementById(`${tabId}-${next}`)?.focus();
            }}>{label}</button>
        ))}
      </div>
      <div role="tabpanel" tabIndex={0} id={`${tabId}-panel`} aria-labelledby={`${tabId}-${tab}`}>
      <table className={styles.facts}>
        <caption className="visually-hidden">{TABS[tab]} for the two selected laps.</caption>
        <colgroup>
          <col style={{ width: "40%" }} />
          <col style={{ width: "30%" }} />
          <col style={{ width: "30%" }} />
        </colgroup>
        <thead>
          <tr>
            <th scope="col">
              <span className="visually-hidden">Measure</span>
            </th>
            <th scope="col">
              <span className={styles.head}>
                {a}
                <RoleKey style={pair.A?.style ?? null} />
              </span>
            </th>
            <th scope="col">
              <span className={styles.head}>
                {b}
                <RoleKey style={pair.B?.style ?? null} />
              </span>
            </th>
          </tr>
        </thead>
        <tbody>
          {tab === 0 && <>
          <Fact label="Lap time" a={lapTime(A.timing.lap.value_ms)} b={lapTime(B.timing.lap.value_ms)}
            colours={[pair.A?.identity.identityColour, pair.B?.identity.identityColour]} />
          {([0, 1, 2] as const).map((sector) => {
            const left = A.timing.sectors[sector]?.value_ms ?? null;
            const right = B.timing.sectors[sector]?.value_ms ?? null;
            return <Fact key={sector} label={`Sector ${sector + 1}`} a={sectorTime(left)} b={sectorTime(right)}
              results={[sectorResult(left, right), sectorResult(right, left)]} />;
          })}
          <Fact label="Top speed" a={speed(speeds.A)} b={speed(speeds.B)} />
          <Fact label="Tyre" a={tyre(A)} b={tyre(B)} />
          <Fact label="Lap, segment" a={lapAndSegment(A)} b={lapAndSegment(B)} />
          <Shared label="Battle" value={battleText(data, details)} />
          <Fact label="Classified" a={rank(data, "A")} b={rank(data, "B")} />
          </>}
          {tab === 1 && <>
            {["Peak sampled speed", "Mean sampled speed", "Minimum sampled speed", "Mean sampled throttle", "Brake-on samples"].map((label, i) =>
              <Fact key={label} label={label} a={statsA[i]} b={statsB[i]} />)}
          </>}
          {tab === 2 && <>
          {weatherRows(A.context.weather, B.context.weather).map((row) => (
            <Fact key={row.label} label={row.label} a={row.a} b={row.b} />
          ))}
          <Fact
            label="Track status"
            a={trackStatusLabel(A.context.track_status, false)}
            b={trackStatusLabel(B.context.track_status, false)}
            wide
          />
          <Fact label="Flag notes" a={notes(A.context.flag_notes)} b={notes(B.context.flag_notes)} wide />
          <Fact label="Conditions" a={notes(A.context.condition_notes)} b={notes(B.context.condition_notes)} wide />
          </>}
        </tbody>
      </table>
      </div>
    </div>
  );
}

/** A value that belongs to the pair, not to one role: it spans both value columns. */
function Shared({ label, value }: { label: string; value: string }) {
  return (
    <tr data-shared="true">
      <th scope="row">{label}</th>
      <td colSpan={2} data-unavailable={value === UNAVAILABLE ? "true" : undefined}>
        {value === UNAVAILABLE ? DASH : value}
      </td>
    </tr>
  );
}

function Fact({
  label,
  a,
  b,
  wide = false,
  results,
  colours,
}: {
  label: string;
  a: string;
  b: string;
  wide?: boolean;
  results?: [SectorResult, SectorResult];
  colours?: [string | undefined, string | undefined];
}) {
  const cell = (value: string, index: 0 | 1) => {
    const missing = value === UNAVAILABLE || value === DASH;
    const result = results?.[index];
    const colour = missing ? undefined : colours?.[index];
    const style = colour ? { "--fact-identity": colour } as CSSProperties : undefined;
    return <td aria-label={missing ? UNAVAILABLE : undefined} data-unavailable={missing || undefined} data-result={result} style={style}
      data-identity={colour ? (contrast(colour, GROUND) >= 4.5 ? "base" : "lifted") : undefined}>
      {missing ? DASH : value}{result && <span className="visually-hidden">{` (${result})`}</span>}
    </td>;
  };
  return (
    <tr data-wide={wide || undefined}>
      <th scope="row">{label}</th>
      {cell(a, 0)}
      {cell(b, 1)}
    </tr>
  );
}
