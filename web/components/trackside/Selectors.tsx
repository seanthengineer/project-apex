"use client";

import { useId, useRef, useState } from "react";
import type { KeyboardEvent, ReactNode } from "react";

import type { SessionDetails } from "@/lib/trackside/contract";
import { useTrackside } from "@/lib/trackside/store";
import type { TracksideStore } from "@/lib/trackside/store";
import { battleOptionLabel, groupLapsBySegment, lapChoiceLabel, quickestSelectable, telemetryPending } from "@/lib/trackside/workstation";

import styles from "./Selectors.module.css";

type Mode = "official" | "free";
type Draft = { driverA: string; lapA: string; driverB: string; lapB: string };

const EMPTY_DRAFT: Draft = { driverA: "", lapA: "", driverB: "", lapB: "" };

/** Plain words for a session's availability in the Grand Prix list. Unknown values add no note. */
const AVAILABILITY_NOTE: Record<string, string> = {
  limited: "partially available",
  temporarily_inaccessible: "temporarily unavailable",
  unavailable: "source data unavailable",
};

/** The two laps a free selection asked for, with their drivers once the session is loaded. */
function draftFrom(selection: { lap_a: string; lap_b: string } | null, details: SessionDetails | null): Draft {
  if (!selection) return EMPTY_DRAFT;
  const driverOf = (lapId: string) => details?.laps.find((l) => l.lap_id === lapId)?.driver_id ?? "";
  return {
    driverA: driverOf(selection.lap_a),
    lapA: selection.lap_a,
    driverB: driverOf(selection.lap_b),
    lapB: selection.lap_b,
  };
}

function Field({
  label,
  children,
  wide = false,
  field,
}: {
  label: string;
  children: (id: string) => ReactNode;
  wide?: boolean;
  /** Names the field for the phone layout (Season and Session sit side by side). */
  field?: string;
}) {
  const id = useId();
  return (
    <div className={styles.field} data-wide={wide ? "true" : undefined} data-field={field}>
      <label htmlFor={id}>{label}</label>
      {children(id)}
    </div>
  );
}

/**
 * The selector bar. Official Battle: Season, Grand Prix, Session, Battle. Free Comparison:
 * the same session choices, then Driver A, Lap A, Driver B, Lap B and a swap button. Until a
 * session is connected every control is present but disabled, and nothing is selectable.
 */
export function Selectors({ store }: { store: TracksideStore }) {
  const connection = useTrackside(store, (s) => s.connection);
  const catalogue = useTrackside(store, (s) => s.catalogue.data);
  const sessionId = useTrackside(store, (s) => s.sessionId);
  const details = useTrackside(store, (s) => s.session.data);
  const selection = useTrackside(store, (s) => s.selection);
  const roles = useTrackside(store, (s) => s.comparison.data?.roles);
  const preferFree = useTrackside(store, (s) => s.preferFree);

  const connected = connection === "connected" && catalogue !== null;
  const [picked, setPicked] = useState<Mode | null>(null);
  const lastBattle = useRef<"A" | "B" | "C">("A");

  // The free-comparison draft is the store's free selection (the laps asked for, so it never
  // blanks while loading or after an error) plus the user's unsent edits. The edits are reset
  // while rendering when the requested pair changes (a swap, a URL), not in an effect, so focus
  // stays where the user left it.
  const freeSelection = selection?.mode === "free" ? selection : null;
  const selectionKey = freeSelection ? `${freeSelection.lap_a}|${freeSelection.lap_b}` : "";
  const [edits, setEdits] = useState<Partial<Draft>>({});
  const [seenKey, setSeenKey] = useState(selectionKey);
  if (seenKey !== selectionKey) {
    setSeenKey(selectionKey);
    setEdits({});
  }
  // The status area's "Open Free Comparison" overrides an earlier mode pick, once, when it is pressed.
  const [seenPrefer, setSeenPrefer] = useState(preferFree);
  if (seenPrefer !== preferFree) {
    setSeenPrefer(preferFree);
    if (preferFree) setPicked(null);
  }
  const draft: Draft = { ...draftFrom(freeSelection, details), ...edits };

  if (!connected) {
    const word = connection === "connecting" ? "Loading" : connection === "disabled" ? "Not connected" : "Unavailable";
    return (
      <div className={styles.controls} role="group" aria-label="Comparison choices">
        <ModeSwitch mode="official" disabled onChange={() => undefined} />
        <div className={styles.row}>
          {["Season", "Grand Prix", "Session", "Battle"].map((label) => (
            <Field key={label} label={label} field={label.toLowerCase().replace(" ", "")}>
              {(id) => (
                <select id={id} className={styles.select} disabled value="">
                  <option value="">{word}</option>
                </select>
              )}
            </Field>
          ))}
        </div>
      </div>
    );
  }

  const sessions = catalogue.sessions;
  const current = sessions.find((s) => s.session_id === sessionId);
  const season = current?.season ?? null;
  const seasons = [...catalogue.seasons].sort((a, b) => b - a);
  const events = sessions.filter((s) => s.season === season);
  // Free Comparison is also chosen from the status area when a battle cannot be identified.
  const mode: Mode = picked ?? (preferFree ? "free" : null) ?? selection?.mode ?? "official";
  const sessionReady = details !== null && details.session.session_id === sessionId;

  const pickSession = (id: string) => {
    setPicked(null);
    void store.selectSession(id);
  };

  const onMode = (next: Mode) => {
    if (next === mode) return;
    setPicked(next);
    if (next === "official") {
      void store.selectOfficial(lastBattle.current);
    } else {
      if (selection?.mode === "official") lastBattle.current = selection.battle;
      // Keep showing the pair already on screen, now as an explicit pair of laps.
      const a = roles?.A?.lap_id;
      const b = roles?.B?.lap_id;
      if (a && b) void store.selectFree(a, b);
    }
  };

  const commit = (next: Draft) => {
    setEdits(next);
    const ready = next.lapA && next.lapB && next.driverA && next.driverB && next.driverA !== next.driverB;
    if (ready) void store.selectFree(next.lapA, next.lapB);
  };

  return (
    <div className={styles.controls} role="group" aria-label="Comparison choices">
      <ModeSwitch mode={mode} onChange={onMode} />
      <div className={styles.row}>
        <Field label="Season" field="season">
          {(id) => (
            <select
              id={id}
              className={styles.select}
              value={season === null ? "" : String(season)}
              onChange={(e) => {
                setPicked(null);
                void store.selectSeason(Number(e.target.value));
              }}
            >
              {season === null && <option value="">Choose a season</option>}
              {seasons.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field label="Grand Prix" wide field="grandprix">
          {(id) => (
            <select
              id={id}
              className={styles.select}
              value={sessionId ?? ""}
              onChange={(e) => pickSession(e.target.value)}
            >
              {sessionId === null && <option value="">Choose a Grand Prix</option>}
              {events.map((s) => (
                <option key={s.session_id} value={s.session_id}>
                  {AVAILABILITY_NOTE[s.availability] ? `${s.event} · ${AVAILABILITY_NOTE[s.availability]}` : s.event}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field label="Session" field="session">
          {(id) => (
            // Qualifying is the only supported kind: shown, labelled, but not a control.
            <>
              <select
                id={id}
                className={styles.select}
                disabled
                value="Q"
                title="Only qualifying sessions are supported"
                aria-describedby={`${id}-note`}
              >
                <option value="Q">Qualifying</option>
              </select>
              <span id={`${id}-note`} className="visually-hidden">
                Only qualifying sessions are supported.
              </span>
            </>
          )}
        </Field>
        {mode === "official" && (
          <Field label="Battle" wide field="battle">
            {(id) => (
              <select
                id={id}
                className={styles.select}
                disabled={!sessionReady}
                value={selection?.mode === "official" ? selection.battle : ""}
                onChange={(e) => {
                  const code = e.target.value as "A" | "B" | "C";
                  lastBattle.current = code;
                  void store.selectOfficial(code);
                }}
              >
                {selection?.mode !== "official" && <option value="">{sessionReady ? "Choose a battle" : "Not available"}</option>}
                {sessionReady &&
                  details.battles.map((b) => (
                    <option key={b.code} value={b.code}>
                      {battleOptionLabel(b)}
                    </option>
                  ))}
              </select>
            )}
          </Field>
        )}
      </div>
      {mode === "free" && (
        <FreePair
          details={sessionReady ? details : null}
          draft={sessionReady ? draft : EMPTY_DRAFT}
          commit={commit}
          canSwap={Boolean(roles?.A && roles?.B)}
          onSwap={() => void store.swapRoles()}
        />
      )}
    </div>
  );
}

function FreePair({
  details,
  draft,
  commit,
  canSwap,
  onSwap,
}: {
  details: SessionDetails | null;
  draft: Draft;
  commit: (next: Draft) => void;
  canSwap: boolean;
  onSwap: () => void;
}) {
  const drivers = details?.drivers ?? [];
  const lapsOf = (driverId: string) => details?.laps.filter((l) => l.driver_id === driverId) ?? [];
  const checking = telemetryPending(details);

  const onDriver = (role: "A" | "B", driverId: string) => {
    const lap = quickestSelectable(lapsOf(driverId))?.lap_id ?? "";
    commit(role === "A" ? { ...draft, driverA: driverId, lapA: lap } : { ...draft, driverB: driverId, lapB: lap });
  };
  const onLap = (role: "A" | "B", lapId: string) =>
    commit(role === "A" ? { ...draft, lapA: lapId } : { ...draft, lapB: lapId });

  const driverSelect = (role: "A" | "B") => {
    const value = role === "A" ? draft.driverA : draft.driverB;
    const other = role === "A" ? draft.driverB : draft.driverA;
    return (
      <Field label={`Driver ${role}`}>
        {(id) => (
          <select
            id={id}
            className={styles.select}
            disabled={!details}
            value={value}
            onChange={(e) => onDriver(role, e.target.value)}
          >
            {value === "" && <option value="">Choose a driver</option>}
            {drivers.map((d) => (
              <option key={d.driver_id} value={d.driver_id} disabled={d.driver_id === other}>
                {`${d.code} · ${d.name ?? d.code}${d.driver_id === other ? " · already chosen" : ""}`}
              </option>
            ))}
          </select>
        )}
      </Field>
    );
  };

  const lapSelect = (role: "A" | "B") => {
    const driverId = role === "A" ? draft.driverA : draft.driverB;
    const value = role === "A" ? draft.lapA : draft.lapB;
    const groups = groupLapsBySegment(lapsOf(driverId));
    return (
      <Field label={`Lap ${role}`} wide>
        {(id) => (
          <select
            id={id}
            className={styles.select}
            disabled={!details || driverId === ""}
            value={value}
            onChange={(e) => onLap(role, e.target.value)}
          >
            {value === "" && (
              <option value="">{driverId === "" ? "Choose a driver first" : groups.length ? "Choose a lap" : "No laps recorded"}</option>
            )}
            {groups.map((g) => (
              <optgroup key={g.segment} label={g.segment === "Other" ? "Segment not recorded" : g.segment}>
                {g.laps.map((lap) => (
                  <option key={lap.lap_id} value={lap.lap_id} disabled={!lap.selectable}>
                    {lapChoiceLabel(lap, checking)}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
        )}
      </Field>
    );
  };

  return (
    <div className={styles.freeRow}>
      {driverSelect("A")}
      {lapSelect("A")}
      <button type="button" className={styles.swap} onClick={onSwap} disabled={!canSwap}>
        <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true" focusable="false">
          <path d="M3 7h13M12.5 3.5 16 7l-3.5 3.5M17 13H4M7.5 9.5 4 13l3.5 3.5" fill="none" stroke="currentColor" strokeWidth="1.5" />
        </svg>
        Swap
        <span className="visually-hidden"> roles A and B</span>
      </button>
      {driverSelect("B")}
      {lapSelect("B")}
      {draft.driverA !== "" && draft.driverA === draft.driverB && (
        <p className={styles.hint}>The two drivers must differ.</p>
      )}
    </div>
  );
}

const MODES: Array<{ value: Mode; label: string }> = [
  { value: "official", label: "Official battle" },
  { value: "free", label: "Free comparison" },
];

/** A two-option segmented control with radio-group semantics and roving focus. */
function ModeSwitch({ mode, onChange, disabled = false }: { mode: Mode; onChange: (m: Mode) => void; disabled?: boolean }) {
  const refs = useRef<Array<HTMLButtonElement | null>>([]);
  const onKey = (e: KeyboardEvent<HTMLDivElement>) => {
    const index = MODES.findIndex((m) => m.value === mode);
    let next = index;
    if (e.key === "ArrowRight" || e.key === "ArrowDown") next = (index + 1) % MODES.length;
    else if (e.key === "ArrowLeft" || e.key === "ArrowUp") next = (index - 1 + MODES.length) % MODES.length;
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = MODES.length - 1;
    else return;
    e.preventDefault();
    onChange(MODES[next].value);
    refs.current[next]?.focus();
  };
  return (
    <div className={styles.mode} role="radiogroup" aria-label="Comparison mode" onKeyDown={onKey}>
      {MODES.map((m, i) => {
        const checked = m.value === mode;
        return (
          <button
            key={m.value}
            ref={(el) => {
              refs.current[i] = el;
            }}
            type="button"
            role="radio"
            aria-checked={checked}
            tabIndex={checked ? 0 : -1}
            disabled={disabled}
            className={styles.modeOption}
            onClick={() => onChange(m.value)}
          >
            {m.label}
          </button>
        );
      })}
    </div>
  );
}
