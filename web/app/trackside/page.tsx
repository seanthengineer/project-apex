import type { Metadata } from "next";
import { BuildNote } from "@/components/BuildNote";
import styles from "./trackside.module.css";

export const metadata: Metadata = {
  title: "Trackside",
  description:
    "Two-lap qualifying comparison on a shared circuit reference: speed, throttle, brake status and gear.",
};

const SELECTORS = ["Season", "Grand Prix", "Session", "Battle"] as const;

// Channel definitions restate the measurement limits in
// engineering/measurement-uncertainty.md and the project instructions.
const CHANNELS = [
  { name: "Speed", unit: "km/h", note: "Car feed speed" },
  { name: "Throttle", unit: "%", note: "Pedal position, not delivered torque" },
  { name: "Brake", unit: "on / off", note: "Binary status, not brake pressure" },
  { name: "Gear", unit: "1 to 8", note: "Selected forward gear" },
] as const;

// engineering/publication-policy.md, section 3.
const EVIDENCE = [
  { level: "Measured", key: "measured", text: "A valid, traceable descriptive observation." },
  { level: "Supported", key: "supported", text: "Meets its defined statistical or repeatability requirement." },
  { level: "Exploratory", key: "exploratory", text: "Meaningful, but sensitivity unresolved or evidence limited." },
  { level: "Unavailable", key: "unavailable", text: "Cannot be interpreted reliably. No value is shown." },
] as const;

export default function TracksidePage() {
  return (
    <div className={styles.page}>
      <header className={styles.head}>
        <div className={styles.headText}>
          <h1 className={styles.title}>Trackside</h1>
          <p className={styles.lede}>
            Two qualifying laps on one shared circuit reference, compared corner
            by corner.
          </p>
        </div>

        <form className={styles.controls} aria-describedby="trackside-status">
          <fieldset disabled className={styles.fieldset}>
            <legend className="visually-hidden">Session selection</legend>
            {SELECTORS.map((label) => {
              const id = `sel-${label.toLowerCase().replace(/\s+/g, "-")}`;
              return (
                <div key={label} className={styles.field}>
                  <label htmlFor={id}>{label}</label>
                  <select id={id} defaultValue="">
                    <option value="">Not connected</option>
                  </select>
                </div>
              );
            })}
          </fieldset>
        </form>
      </header>

      <div id="trackside-status" className={styles.statusBar}>
        <BuildNote stage={5}>
          No session is connected. Selections, the circuit and every channel stay
          empty until verified data packages from the APEX backend are wired in
          (Stages 4 and 5). Nothing on this page is sample data.
        </BuildNote>
      </div>

      <div className={styles.workstation}>
        <section className={styles.drivers} aria-labelledby="drivers-title">
          <h2 id="drivers-title" className={styles.panelTitle}>
            Drivers
          </h2>
          {(["A", "B"] as const).map((role) => (
            <div key={role} className={styles.driver} data-role={role}>
              <span className={styles.roleMark} aria-hidden="true" />
              <div>
                <p className={styles.driverRole}>Driver {role}</p>
                <p className={styles.empty}>No battle selected</p>
              </div>
            </div>
          ))}
        </section>

        <section className={styles.centre} aria-labelledby="circuit-title">
          <div className={styles.panel}>
            <h2 id="circuit-title" className={styles.panelTitle}>
              Circuit
            </h2>
            <div className={styles.mapEmpty}>
              <p className={styles.empty}>
                The circuit map appears when a session is loaded. Its geometry
                comes from the session position reference, never drawn by hand.
              </p>
            </div>
          </div>

          <div className={styles.panel}>
            <h2 className={styles.panelTitle}>Channels</h2>
            <ul className={styles.channels}>
              {CHANNELS.map((c) => (
                <li key={c.name} className={styles.channel}>
                  <div className={styles.channelLabel}>
                    <span className={styles.channelName}>{c.name}</span>
                    <span className={styles.unit}>{c.unit}</span>
                    <span className={styles.channelNote}>{c.note}</span>
                  </div>
                  <div className={styles.trace} aria-label={`${c.name} trace, no data`} role="img" />
                </li>
              ))}
            </ul>
            <p className={styles.axis}>
              Distance along the shared reference, in reference metres
            </p>
          </div>
        </section>

        <section className={styles.inspector} aria-labelledby="inspector-title">
          <h2 id="inspector-title" className={styles.panelTitle}>
            Corner inspector
          </h2>
          <p className={styles.empty}>
            Select a corner on the circuit to inspect entry, sampled minimum
            speed, exit and the following straight.
          </p>
          <h3 className={styles.subTitle}>Evidence levels</h3>
          <dl className={styles.evidence}>
            {EVIDENCE.map((e) => (
              <div key={e.key} data-level={e.key}>
                <dt>{e.level}</dt>
                <dd>{e.text}</dd>
              </div>
            ))}
          </dl>
          <p className={styles.footnote}>
            Corner and zone time allocation is currently Unavailable: APEX does not
            yet resolve it reliably.
          </p>
        </section>
      </div>
    </div>
  );
}
