import type { CSSProperties } from "react";

import { splitName } from "@/lib/trackside/workstation";

import type { RoleView } from "./pair";
import { RoleKey } from "./RoleKey";
import styles from "./DriverIdentity.module.css";

type Props = {
  role: "A" | "B";
  view: RoleView | null;
  emptyText: string;
};

export function DriverIdentity({ role, view, emptyText }: Props) {
  if (!view) {
    return (
      <section className={styles.identity} data-role={role} data-empty="true">
        <h2 className={styles.roleWord}>{`Role ${role}`}</h2>
        <p className={styles.emptyText}>{emptyText}</p>
      </section>
    );
  }

  const { identity, driver, lap } = view;
  const logo = identity.artwork;
  const team = logo?.displayName ?? driver.team;
  const { given, surname } = splitName(identity.name);
  const vars = {
    "--identity": identity.identityColour,
    "--logo-height": logo?.optical.heightEm ?? 1,
    "--logo-width": logo?.optical.widthEm ?? 1,
    "--logo-x": logo?.optical.offsetXEm ?? 0,
    "--logo-y": logo?.optical.offsetYEm ?? 0,
  } as CSSProperties;

  return (
    <section className={styles.identity} data-role={role} data-logo-detail={logo?.detail} style={vars}>
      <h2 className="visually-hidden">
        {`Role ${role}: ${identity.name}, ${team ?? "team unavailable"}, lap ${lap.lap_number}`}
      </h2>
      <div className={styles.brand}>
        {logo ? (
          // Prepared SVGs are loaded as images so their internal graphics remain isolated.
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={`/trackside/identity/prepared/${logo.id}.svg`}
            alt={`${logo.displayName} logo`}
            width={Math.round(logo.aspectRatio * 100)}
            height={100}
            className={styles.logo}
          />
        ) : (
          <span className={styles.monogram} aria-hidden="true">
            {(team?.trim() || identity.code).slice(0, 2)}
          </span>
        )}
      </div>
      <div className={styles.driver}>
        <p className={styles.name} aria-hidden="true">
          {given && <span>{given} </span>}
          <strong>{surname}</strong>
        </p>
        <p className={styles.team} data-missing={team ? undefined : "true"}>{team ?? "Team unavailable"}</p>
        <p className={styles.key}>
          <RoleKey style={view.style} />
          <span>{identity.code}</span>
        </p>
      </div>
    </section>
  );
}
