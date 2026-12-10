import type { Metadata } from "next";
import Link from "next/link";
import styles from "./lab.module.css";

export const metadata: Metadata = { title: "Prototype index" };

export default function LabIndex() {
  return (
    <>
      <header className={styles.header}>
        <h1>M10 Stage 2 prototypes</h1>
        <p className={styles.lede}>
          Each prototype is isolated from the production pages until the owner approves it.
        </p>
      </header>
      <ul className={styles.index}>
        <li>
          <Link href="/lab/logo">
            Corner-to-APEX logo reveal
            <span>Racing line, arc, metal letters, one glint, reduced-motion state, favicon.</span>
          </Link>
        </li>
        <li>
          <Link href="/lab/car">
            Car rendering feasibility
            <span>
              Real-time versus pre-rendered delivery, measured on a test article. Not a car.
            </span>
          </Link>
        </li>
        <li>
          <Link href="/lab/car-2026">
            2026 car feasibility study
            <span>
              An original, unbranded car built inside the FIA 2026 Section C (Issue 21) volumes.
            </span>
          </Link>
        </li>
        <li>
          <Link href="/lab/car-transition">
            Engineering-to-carbon transition
            <span>
              The approved car from reference volumes and section drawing to finished carbon.
            </span>
          </Link>
        </li>
        <li>
          <Link href="/lab/research-gallery">
            Research Lab gallery, prototype 01
            <span>
              The M01 to M10 milestone cards riding the APEX corner arc, full screen, with a short
              description beneath each.
            </span>
          </Link>
        </li>
        <li>
          <Link href="/lab/research-gallery-02">
            Research Lab gallery, prototype 02
            <span>
              Approved light exhibition: nine suspended research plates on an invisible arc,
              centred wordmark and a discreet index control. Now the production Research Lab at
              /research; kept here for comparison.
            </span>
          </Link>
        </li>
      </ul>
    </>
  );
}
