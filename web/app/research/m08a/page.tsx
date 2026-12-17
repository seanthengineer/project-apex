import type { Metadata } from "next";
import Link from "next/link";
import { STATE_LABEL, getChapter, getNeighbours } from "@/lib/milestones";
import { BuildNote } from "@/components/BuildNote";
import { ChapterRail } from "@/components/ChapterRail";
import { ArrowLeft, ArrowRight } from "@/components/Icons";
import styles from "./chapter.module.css";

// M01 to M09 have their own full chapters at app/research/m01 ... app/research/m09. M08A, read
// inside M08, keeps this register page. A static route, so any other chapter URL is a real 404
// (a dynamic segment here streamed its not-found page with status 200).
const chapter = getChapter("m08a")!;

export const metadata: Metadata = {
  title: `${chapter.code}: ${chapter.title}`,
  description: chapter.question,
};

export default function ChapterPage() {
  const { previous, next } = getNeighbours(chapter.slug);

  return (
    <div className={styles.layout}>
      <ChapterRail current={chapter.slug} />

      <article className={styles.article} aria-labelledby="chapter-title">
        <Link href="/research" className={styles.back}>
          <ArrowLeft className={styles.backIcon} />
          Research Lab
        </Link>

        <header className={styles.head}>
          <p className={styles.code}>
            {chapter.code}
            {chapter.supplements ? (
              <span className={styles.supplement}>
                {" "}
                Supplement to {chapter.supplements}
              </span>
            ) : null}
          </p>
          <h1 id="chapter-title" className={styles.title}>
            {chapter.title}
          </h1>
          <p className={styles.question}>{chapter.question}</p>
        </header>

        <dl className={styles.facts}>
          <div>
            <dt>Status</dt>
            <dd>
              <span className={styles.state} data-state={chapter.state}>
                {STATE_LABEL[chapter.state]}
              </span>
              <span className={styles.statusLine}>{chapter.status}</span>
            </dd>
          </div>
          <div>
            <dt>Contribution</dt>
            <dd>{chapter.contribution}</dd>
          </div>
          <div>
            <dt>Full record</dt>
            <dd>
              <code>{chapter.source}</code> in the APEX repository
            </dd>
          </div>
        </dl>

        {chapter.slug === "m08a" && (
          <BuildNote stage={3} tag="Read in M08">
            This supplement is presented inside the{" "}
            <Link href="/research/m08">M08 chapter</Link>, with its claim
            registry. Its own record stays in the APEX repository.
          </BuildNote>
        )}

        <nav className={styles.pager} aria-label="Adjacent chapters">
          {previous ? (
            <Link
              href={`/research/${previous.slug}`}
              className={styles.pagerLink}
              rel="prev"
            >
              <span className={styles.pagerDir}>
                <ArrowLeft className={styles.pagerIcon} /> Previous
              </span>
              <span className={styles.pagerTitle}>
                {previous.code} {previous.title}
              </span>
            </Link>
          ) : (
            <span />
          )}
          {next ? (
            <Link
              href={`/research/${next.slug}`}
              className={styles.pagerLink}
              data-align="end"
              rel="next"
            >
              <span className={styles.pagerDir}>
                Next <ArrowRight className={styles.pagerIcon} />
              </span>
              <span className={styles.pagerTitle}>
                {next.code} {next.title}
              </span>
            </Link>
          ) : null}
        </nav>
      </article>
    </div>
  );
}
