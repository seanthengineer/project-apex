import type { CSSProperties } from "react";

import { BURGUNDY, contrast } from "@/lib/trackside/identity/resolve";
import { splitName } from "@/lib/trackside/workstation";

import type { RoleView } from "./pair";
import { RoleKey } from "./RoleKey";
import styles from "./DriverIdentity.module.css";

/** Large type needs 3:1 on the burgundy. Below that the number gets a porcelain halo. */
const LARGE_TEXT_CONTRAST = 3;

type Props = {
  role: "A" | "B";
  view: RoleView | null;
  /** What the empty panel says, matching the state of the comparison. */
  emptyText: string;
};

/**
 * One driver: constructor logo beside the team name, the driver's full name and an oversized
 * typographic number in the identity colour. Role B is mirrored (right-aligned). The number and
 * name come from the session record; no photograph and no official number artwork.
 */
export function DriverIdentity({ role, view, emptyText }: Props) {
  if (!view) {
    return (
      <section className={styles.identity} data-role={role} data-empty="true">
        <h2 className="visually-hidden">{`Role ${role}`}</h2>
        <p className={styles.roleWord}>{`Role ${role}`}</p>
        <p className={styles.emptyText}>{emptyText}</p>
        <div className={styles.rule} />
      </section>
    );
  }

  const { identity, driver, lap } = view;
  const logo = identity.constructor?.logo ?? null;
  const { given, surname } = splitName(identity.name);
  const haloed = contrast(identity.identityColour, BURGUNDY) < LARGE_TEXT_CONTRAST;
  const vars = {
    "--identity": identity.identityColour,
    "--halo": haloed ? "rgb(245 241 235 / 0.85)" : "transparent",
  } as CSSProperties;

  return (
    <section className={styles.identity} data-role={role} style={vars}>
      <h2 className="visually-hidden">{`Role ${role}: ${identity.name}, ${driver.team ?? "team unavailable"}, number ${identity.carNumber}, lap ${lap.lap_number}`}</h2>
      <div className={styles.team}>
        {logo && (
          <span className={styles.plate}>
            {/* An SVG with a licence record: rendered with <img> only, never inlined. */}
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={logo.src} alt={logo.alt} width={logo.width} height={logo.height} className={styles.logo} />
          </span>
        )}
        <span className={styles.teamName} data-missing={driver.team ? undefined : "true"}>
          {driver.team ?? "Team unavailable"}
        </span>
      </div>
      <p className={styles.name} aria-hidden="true">
        {given && <span className={styles.given}>{given} </span>}
        <span className={styles.surname}>{surname}</span>
      </p>
      <div className={styles.numberRow}>
        <p className={styles.number} aria-hidden="true">
          {identity.carNumber}
        </p>
        <p className={styles.key}>
          <RoleKey style={view.style} />
          <span className={styles.code}>{identity.code}</span>
          <span className={styles.roleWord}>{`Role ${role}`}</span>
        </p>
      </div>
      <div className={styles.rule} />
    </section>
  );
}
