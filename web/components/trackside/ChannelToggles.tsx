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
 * Channel toggles. A channel the backend reports as unavailable for both laps is disabled and its
 * reason is printed beside the row, not hidden in a tooltip. The disabled toggle stays focusable
 * (aria-disabled) so a keyboard user reaches the reason through its description.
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
              data-channel={spec.key}
              data-state={state.enabled ? (on ? "on" : "off") : "unavailable"}
              onClick={() => {
                if (state.enabled) onToggle(spec.key);
              }}
            >
              <span className={styles.label}>{spec.label}</span>
              {!state.enabled && <span className={styles.tag}>Unavailable</span>}
              {state.enabled && state.missing.length > 0 && (
                <span className={styles.tag}>{state.missing.map((r) => codes[r]).join(", ")} unavailable</span>
              )}
            </button>
          );
        })}
      </div>
      {unavailable.length > 0 && (
        <ul className={styles.reasons}>
          {unavailable.map(({ spec, state }) => (
            <li key={spec.key} id={`${base}-${spec.key}`}>
              <span className={styles.reasonName}>{spec.label}</span> {state.reason}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
