import type { Metadata } from "next";
import Link from "next/link";
import { CHAPTERS, STATE_LABEL, type Chapter } from "@/lib/milestones";
import { BuildNote } from "@/components/BuildNote";
import { ArrowRight } from "@/components/Icons";
import styles from "./research.module.css";

export const metadata: Metadata = {
  title: "Research Lab",
  description:
    "The APEX research chapters M01 to M10: questions, contributions and recorded status.",
};

function ChapterRow({ chapter, nested = false }: { chapter: Chapter; nested?: boolean }) {
  return (
    <div className={styles.row} data-nested={nested || undefined}>
      <span className={styles.code}>{chapter.code}</span>
      <div className={styles.rowBody}>
        <h2 className={styles.rowTitle}>
          <Link href={`/research/${chapter.slug}`} className={styles.rowLink}>
            {chapter.title}
          </Link>
        </h2>
        <p className={styles.question}>{chapter.question}</p>
      </div>
      <p className={styles.state} data-state={chapter.state}>
        {STATE_LABEL[chapter.state]}
      </p>
      <ArrowRight className={styles.rowArrow} />
    </div>
  );
}

export default function ResearchLabPage() {
  const primary = CHAPTERS.filter((c) => !c.supplements);
  const supplementsOf = (code: string) =>
    CHAPTERS.filter((c) => c.supplements === code);

  return (
    <div className={styles.page}>
      <header className={styles.intro}>
        <h1 className={styles.title}>Research Lab</h1>
        <p className={styles.lede}>
          Each chapter answers one engineering question about decisive qualifying
          laps. Statuses repeat the recorded verdicts, including targets that were
          not met and questions that remain open.
        </p>
        <BuildNote stage={3}>
          This index is the working foundation. The scroll-progressive chapter
          cards and the immersive chapter scenes are built in Stage 3.
        </BuildNote>
      </header>

      <nav aria-label="Research chapters">
        <ol className={styles.list}>
          {primary.map((chapter) => {
            const supplements = supplementsOf(chapter.code);
            return (
              <li key={chapter.slug} className={styles.item}>
                <ChapterRow chapter={chapter} />
                {supplements.length > 0 ? (
                  <ul
                    className={styles.sublist}
                    aria-label={`Supplements to ${chapter.code}`}
                  >
                    {supplements.map((s) => (
                      <li key={s.slug}>
                        <ChapterRow chapter={s} nested />
                      </li>
                    ))}
                  </ul>
                ) : null}
              </li>
            );
          })}
        </ol>
      </nav>

      <aside className={styles.archive} aria-labelledby="archive-title">
        <h2 id="archive-title" className={styles.archiveTitle}>
          Engineering Archive
        </h2>
        <p className={styles.archiveBody}>
          Historical, superseded and failed experiments stay on record, separate
          from the chapter sequence. The archive entrance opens with the Research
          Lab build in Stage 3.
        </p>
      </aside>
    </div>
  );
}
