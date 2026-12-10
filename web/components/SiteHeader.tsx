import Link from "next/link";
import { Suspense } from "react";
import { ApexMarkStatic } from "@/lab/mark/ApexMarkStatic";
import { NavLinks } from "./NavLinks";
import { NAV_ITEMS } from "@/lib/navigation";
import styles from "./SiteHeader.module.css";

/** Static fallback: same links, without the current-page marker. */
function NavFallback() {
  return (
    <ul className={styles.list}>
      {NAV_ITEMS.map((item) => (
        <li key={item.href}>
          <Link className={styles.link} data-tone={item.tone} href={item.href}>
            {item.label}
          </Link>
        </li>
      ))}
    </ul>
  );
}

export function SiteHeader() {
  return (
    <header className={styles.header}>
      <div className={styles.inner}>
        <Link href="/" className={styles.home} aria-label="APEX home">
          <ApexMarkStatic id="header-mark" className={styles.mark} title={null} />
        </Link>
        <nav aria-label="Primary" className={styles.nav}>
          <Suspense fallback={<NavFallback />}>
            <NavLinks listClass={styles.list} linkClass={styles.link} />
          </Suspense>
        </nav>
      </div>
    </header>
  );
}
