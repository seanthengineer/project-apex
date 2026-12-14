"use client";

import { useId } from "react";

import type { ChannelKey, Role } from "@/lib/trackside/contract";
import type { ChannelSpec, ChannelState } from "@/lib/trackside/telemetry";

import styles from "./ChannelToggles.module.css";

export type ToggleChannel = { spec: ChannelSpec; state: ChannelState };

type Props = {
  channels: ToggleChannel[];
  selected: ReadonlySet<ChannelKey>;
  /** Driver codes, for naming a role that has no data for a channel. */
  codes: Record<Role, string>;
  onToggle: (key: ChannelKey) => void;
};

/**
 * Unavailable channels keep a focusable control and a description of the backend's reason.
 */
export function ChannelToggles({ channels, selected, codes, onToggle }: Props) {
  const base = useId();
  const unavailable = channels.filter((c) => !c.state.enabled);

  return (
    <div className={styles.root}>
      <div className={styles.row} role="group" aria-label="Channels">
        {channels.map(({ spec, state }) => {
          const on = state.enabled && selected.has(spec.key);
          const reasonId = `${base}-${spec.key}`;
          return (
            <button
              key={spec.key}
              type="button"
              className={styles.toggle}
              aria-pressed={on}
              aria-disabled={state.enabled ? undefined : true}
              aria-describedby={state.enabled ? undefined : reasonId}
              title={state.enabled ? undefined : "Unavailable for these laps"}
              data-channel={spec.key}
              data-state={state.enabled ? (on ? "on" : "off") : "unavailable"}
              onClick={() => {
                if (state.enabled) onToggle(spec.key);
              }}
            >
              <span className={styles.label}>{spec.label}</span>
              {spec.unit && spec.unit !== "rpm" && <span className={styles.unit} aria-hidden="true">{spec.unit}</span>}
              {state.enabled && state.missing.length > 0 && (
                <span className={styles.tag}>{state.missing.map((r) => codes[r]).join(", ")} unavailable</span>
              )}
            </button>
          );
        })}
      </div>
      {unavailable.length > 0 && (
        <ul className="visually-hidden">
          {unavailable.map(({ spec }) => (
            <li key={spec.key} id={`${base}-${spec.key}`}>
              {spec.label} is unavailable for these laps.
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
