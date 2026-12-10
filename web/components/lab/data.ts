/**
 * Research Lab chapters M03 to M09: shared build-time reading and checking.
 *
 * Each chapter's facts.ts reads the committed research tables under docs/
 * (never generated or ignored files) at build time, recomputes every value
 * the research record states and the tables can reproduce, and throws if one
 * disagrees, so a page can never render a drifted number. The same pattern as
 * components/m02/facts.ts, factored out for the later chapters. Server only.
 */
import { readFileSync } from "node:fs";
import path from "node:path";

/** The repository's docs/ folder (the web app runs from web/). */
export const DOCS = path.join(process.cwd(), "..", "docs");

export type Row = Record<string, string>;

/** Split one CSV record, honouring double-quoted fields (RFC 4180, no embedded newlines). */
function splitRecord(line: string): string[] {
  const out: string[] = [];
  let cur = "";
  let quoted = false;
  for (let i = 0; i < line.length; i++) {
    const c = line[i];
    if (quoted) {
      if (c === '"' && line[i + 1] === '"') {
        cur += '"';
        i++;
      } else if (c === '"') quoted = false;
      else cur += c;
    } else if (c === '"') quoted = true;
    else if (c === ",") {
      out.push(cur);
      cur = "";
    } else cur += c;
  }
  out.push(cur);
  return out;
}

/** Read a committed CSV under docs/, every field as text. */
export function readCsv(rel: string): Row[] {
  const text = readFileSync(path.join(DOCS, rel), "utf-8").replace(/^﻿/, "").replace(/\r\n/g, "\n").trim();
  const [head, ...lines] = text.split("\n");
  const cols = splitRecord(head);
  return lines.map((line, i) => {
    const cells = splitRecord(line);
    if (cells.length !== cols.length)
      throw new Error(`Research Lab: ${rel} row ${i + 2} has ${cells.length} fields, expected ${cols.length}`);
    return Object.fromEntries(cols.map((c, k) => [c, cells[k]]));
  });
}

/** Read a committed JSON file under docs/. */
export function readJson<T>(rel: string): T {
  return JSON.parse(readFileSync(path.join(DOCS, rel), "utf-8")) as T;
}

/** Throw unless ok: the page must not render a value the record does not support. */
export function check(chapter: string, label: string, ok: boolean) {
  if (!ok) throw new Error(`${chapter} chapter data does not reproduce the recorded value: ${label}`);
}

/**
 * |a - recorded| within 0.55 of a unit in the recorded value's last printed
 * digit (reports sometimes round twice), as in components/m02/facts.ts.
 */
export function near(chapter: string, a: number, recorded: number, label: string) {
  const str = String(recorded);
  const dp = str.includes(".") ? str.split(".")[1].length : 0;
  check(chapter, `${label}: ${a.toFixed(4)} against ${recorded}`, Math.abs(a - recorded) <= 0.55 * 10 ** -dp + 1e-9);
}

/** A number column, or throw (an empty or non-numeric cell is never read as zero). */
export function num(row: Row, col: string, rel = ""): number {
  const v = row[col];
  const x = v === undefined || v.trim() === "" ? NaN : Number(v);
  if (!Number.isFinite(x)) throw new Error(`Research Lab: ${rel} column ${col} is not a number: ${JSON.stringify(v)}`);
  return x;
}

/** A number column that may be empty (returns null; never zero). */
export function numOrNull(row: Row, col: string): number | null {
  const v = row[col];
  if (v === undefined || v.trim() === "" || v === "nan" || v === "NaN") return null;
  const x = Number(v);
  return Number.isFinite(x) ? x : null;
}

export const bool = (v: string | undefined) => v === "True" || v === "true" || v === "1";

export const mean = (xs: number[]) => xs.reduce((p, q) => p + q, 0) / xs.length;
export const sd = (xs: number[]) => {
  const m = mean(xs);
  return Math.sqrt(xs.reduce((p, q) => p + (q - m) ** 2, 0) / (xs.length - 1));
};
export const median = (xs: number[]) => {
  const v = [...xs].sort((a, b) => a - b);
  const k = v.length >> 1;
  return v.length % 2 ? v[k] : (v[k - 1] + v[k]) / 2;
};
