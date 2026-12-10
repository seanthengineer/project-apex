/**
 * Research Lab chapters M03 to M09: the recurring parts of a chapter, drawn
 * exactly as the owner-approved M02 chapter draws them (components/m02), with
 * the M01 chapter sheet (components/m01/chapter.module.css). Server components.
 * M01 and M02 keep their own copies; nothing here changes them.
 */
import Image from "next/image";
import Link from "next/link";
import type { CSSProperties, ReactNode } from "react";
import { EXHIBITS } from "@/components/research-lab/content";
import s from "@/components/m01/chapter.module.css";
import l from "./lab.module.css";

/** The published repository record. The repository is private for now; the links work once it is public. */
export const recordUrl = (slug: string) => `https://github.com/seanthengineer/project-apex/blob/main/research/${slug}/README.md`;

export function Kind({ children }: { children: ReactNode }) {
  return <span className={s.kind}>{children}</span>;
}

/** Role A (higher-ranked driver) is a circle, role B a square: the project's marker rule. */
export function RoleMark({ role, x, y, r, fill, className }: { role: "A" | "B"; x: number; y: number; r: number; fill?: string; className?: string }) {
  const k = (v: number) => Math.round(v * 10) / 10;
  return role === "A" ? (
    <circle cx={k(x)} cy={k(y)} r={r} fill={fill} className={className} />
  ) : (
    <rect x={k(x - r * 0.9)} y={k(y - r * 0.9)} width={k(r * 1.8)} height={k(r * 1.8)} fill={fill} className={className} />
  );
}

/** The chapter's plate as the gallery shows it, for the entrance (code, context, title, subject, material). */
export function LabPlate({ slug, art }: { slug: string; art: ReactNode }) {
  const e = EXHIBITS.find((x) => x.slug === slug);
  if (!e) throw new Error(`No gallery entry for ${slug}`);
  const material = e.material === "ivory" ? l.plateIvory : "";
  return (
    <span className={`${s.platePaper} ${material}`} data-plate>
      <span className={s.plateFace}>
        <span className={s.plateTop}>
          <span className={s.plateCode}>{e.code}</span>
          <span>{e.context}</span>
        </span>
        <span className={s.plateArt}>{art}</span>
        <span className={s.plateFoot}>
          <span className={s.plateTitle}>{e.title}</span>
          <span className={s.plateState}>{e.subject}</span>
        </span>
      </span>
    </span>
  );
}

export function SceneHead({ id, title, children }: { id: string; title: ReactNode; children?: ReactNode }) {
  return (
    <div className={s.sceneHead}>
      <h2 id={`${id}-h`} className={s.h2} data-reveal>
        {title}
      </h2>
      {children ? (
        <p className={s.lede} data-reveal>
          {children}
        </p>
      ) : null}
    </div>
  );
}

export type LedgerColumn = { head: string; items: readonly (readonly [string, string])[] };

export function Ledger({ columns }: { columns: readonly LedgerColumn[] }) {
  return (
    <div className={s.ledger}>
      {columns.map((col) => (
        <div key={col.head} className={s.ledgerCol} data-reveal>
          <h3 className={s.h3}>{col.head}</h3>
          <ul>
            {col.items.map(([text, src]) => (
              <li key={text}>
                {text} <span className={s.src}>{src}</span>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  );
}

export type PublishedFigure = { file: string; w: number; h: number; title: string };

/** Original research figures, unaltered, each opening at full resolution (served by the chapter's figures route). */
export function Originals({ slug, figures, note }: { slug: string; figures: readonly PublishedFigure[]; note: ReactNode }) {
  return (
    <div className={s.originals}>
      <h3 className={s.h3}>The published figures</h3>
      <p className={s.originalsNote}>{note}</p>
      <ul className={s.originalsList}>
        {figures.map((f) => (
          <li key={f.file}>
            <a href={`/research/${slug}/figures/${f.file}`} className={`${s.original} ${l.originalFit}`} target="_blank" rel="noopener">
              <span className={`${s.originalImg} ${l.originalFit}`}>
                <Image
                  src={`/research/${slug}/figures/${f.file}`}
                  alt={`${f.title}, the original research figure.`}
                  width={f.w}
                  height={f.h}
                  unoptimized
                  sizes="(max-width: 700px) 45vw, 18vw"
                />
              </span>
              <span className={s.originalCap}>
                {f.title}
                <span className={s.srOnly}> (opens the full-resolution image in a new tab)</span>
              </span>
            </a>
          </li>
        ))}
      </ul>
    </div>
  );
}

const Arrow = () => (
  <svg width="22" height="10" viewBox="0 0 22 10" aria-hidden="true">
    <path d="M0 5H20M16 1l4 4-4 4" fill="none" stroke="currentColor" strokeWidth="1.2" />
  </svg>
);

/** The closing scene: the next chapter's question, its link, and the chapter's provenance. */
export function NextScene({
  index,
  slug,
  lead,
  question,
  href,
  linkLabel,
  data,
  status,
}: {
  index: number;
  slug: string;
  lead: ReactNode;
  question: string;
  href: string;
  linkLabel: string;
  data: ReactNode;
  status: ReactNode;
}) {
  const code = slug.toUpperCase();
  return (
    <section id="next" className={`${s.scene} ${s.next}`} aria-labelledby="next-h" data-scene={index}>
      <p className={s.nextLead} data-reveal>
        {lead}
      </p>
      <h2 id="next-h" className={s.nextQ} data-reveal>
        {question}
      </h2>
      <p data-reveal>
        <Link href={href} className={s.nextLink}>
          {linkLabel}
          <Arrow />
        </Link>
      </p>

      <footer className={s.provenance}>
        <h3 className={s.h3}>Provenance</h3>
        <dl>
          <div>
            <dt>Data</dt>
            <dd>{data}</dd>
          </div>
          <div>
            <dt>Status</dt>
            <dd>{status}</dd>
          </div>
          <div>
            <dt>Full research</dt>
            <dd>
              <a href={recordUrl(slug)} className={s.recordLink} rel="noopener">
                Read the full {code} research
              </a>
            </dd>
          </div>
        </dl>
      </footer>
    </section>
  );
}

/**
 * A text table's columns in whole grid columns: each span is n columns and the gutter after
 * them, so every cell's text starts on a column of the chapter grid (lab.module.css, .table col).
 * The spans add up to the grid's 12; on phones the table keeps its automatic layout and scrolls.
 */
export function Cols({ spans }: { spans: readonly number[] }) {
  return (
    <colgroup>
      {spans.map((n, i) => (
        <col key={i} style={{ "--span": n } as CSSProperties} />
      ))}
    </colgroup>
  );
}
