import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import {
  CHAPTERS,
  STATE_LABEL,
  getChapter,
  getNeighbours,
} from "@/lib/milestones";
import { BuildNote } from "@/components/BuildNote";
import { ChapterRail } from "@/components/ChapterRail";
import { ArrowLeft, ArrowRight } from "@/components/Icons";
import styles from "./chapter.module.css";

// M01 to M09 have their own full chapters at app/research/m01 ... app/research/m09.
const FULL_CHAPTERS = new Set(["m01", "m02", "m03", "m04", "m05", "m06", "m07", "m08", "m09"]);

export function generateStaticParams() {
  return CHAPTERS.filter((c) => !FULL_CHAPTERS.has(c.slug)).map((c) => ({ milestone: c.slug }));
}

export async function generateMetadata({
  params,
}: PageProps<"/research/[milestone]">): Promise<Metadata> {
  const { milestone } = await params;
  const chapter = getChapter(milestone);
  if (!chapter) return { title: "Chapter not found" };
  return {
    title: `${chapter.code}: ${chapter.title}`,
    description: chapter.question,
  };
}

export default async function ChapterPage({
  params,
}: PageProps<"/research/[milestone]">) {
  const { milestone } = await params;
  const chapter = getChapter(milestone);
  // Unknown slugs are not prerendered and must 404 (dynamicParams is not
  // available with Cache Components).
  if (!chapter || chapter.slug !== milestone) notFound();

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

        {chapter.slug === "m08a" ? (
          <BuildNote stage={3} tag="Read in M08">
            This supplement is presented inside the{" "}
            <Link href="/research/m08">M08 chapter</Link>, with its claim
            registry. Its own record stays in the APEX repository.
          </BuildNote>
        ) : chapter.slug === "m10" ? (
          <BuildNote stage={3}>
            This is the website you are using. The Research Lab is open;
            Trackside, its second destination, is still in development.
          </BuildNote>
        ) : (
          <BuildNote stage={3}>
            The full interactive chapter, with its methods, figures, measured
            findings, limitations and provenance, is in preparation from the
            published research record.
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
