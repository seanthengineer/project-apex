import type { Metadata } from "next";
import { notFound } from "next/navigation";
import styles from "./lab.module.css";

/**
 * Prototype lab (M10 Stage 2). Isolated from the production site: not linked
 * from navigation, never indexed, and in production builds only served when
 * APEX_LAB=1 is set at build time (the Playwright suite sets it).
 */
export const metadata: Metadata = {
  title: { default: "Lab", template: "%s | APEX Lab" },
  robots: { index: false, follow: false },
};

function labEnabled(): boolean {
  return process.env.NODE_ENV !== "production" || process.env.APEX_LAB === "1";
}

export default function LabLayout({ children }: LayoutProps<"/lab">) {
  if (!labEnabled()) notFound();
  return (
    <div className={styles.lab}>
      <p className={styles.banner}>
        <span className={styles.tag}>Prototype lab</span>
        Isolated work for owner review. Not part of the production site and not linked from its
        navigation.
      </p>
      {children}
    </div>
  );
}
