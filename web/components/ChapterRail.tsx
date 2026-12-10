import Link from "next/link";
import { CHAPTERS } from "@/lib/milestones";
import styles from "./ChapterRail.module.css";

/** Persistent chapter navigation for research chapter pages. */
export function ChapterRail({ current }: { current: string }) {
  return (
    <nav className={styles.rail} aria-label="All chapters">
      <ol className={styles.list}>
        {CHAPTERS.map((c) => (
          <li key={c.slug} data-nested={c.supplements ? true : undefined}>
            <Link
              href={`/research/${c.slug}`}
              className={styles.link}
              aria-current={c.slug === current ? "page" : undefined}
            >
              <span className={styles.code}>{c.code}</span>
              <span className={styles.title}>{c.title}</span>
            </Link>
          </li>
        ))}
      </ol>
    </nav>
  );
}
