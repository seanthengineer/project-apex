"use client";

/**
 * The Research Lab's discreet index control (approved in Prototype 02).
 *
 * An original control in the spirit of the owner's Forge reference: a quiet
 * "Index" label with two unequal rules at the top right, no header bar. It
 * opens a full-window paper sheet (clip reveal from the top) with the three
 * site destinations and the nine chapters. While open, the page behind it is
 * inert; Escape or the trigger closes it and focus returns to the trigger.
 * The production header is not changed (docs/m10 records how this could be
 * adopted site-wide).
 */
import Link from "next/link";
import { useCallback, useEffect, useId, useRef, type CSSProperties } from "react";
import { NAV_ITEMS } from "@/lib/navigation";
import { ApexMarkInk } from "./ApexMarkInk";
import type { ExhibitEntry } from "./content";
import s from "./gallery.module.css";

type Props = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  exhibits: readonly ExhibitEntry[];
  /** Brings chapter i to the centre of the gallery. */
  onChapter: (index: number) => void;
  /** Elements made inert while the sheet is open. */
  inertTargets: () => (Element | null)[];
  /** Lab only: the prototype note at the foot of the sheet. */
  labNote?: string;
};

const DESTINATIONS = [{ href: "/", label: "Home" }, ...NAV_ITEMS];

export function IndexMenu({ open, onOpenChange, exhibits, onChapter, inertTargets, labNote }: Props) {
  const sheetId = useId();
  const trigger = useRef<HTMLButtonElement>(null);
  const sheet = useRef<HTMLDivElement>(null);
  const wasOpen = useRef(false);

  const close = useCallback(
    (returnFocus: boolean) => {
      onOpenChange(false);
      if (returnFocus) trigger.current?.focus({ preventScroll: true });
    },
    [onOpenChange],
  );

  // Inert background, focus on open, focus back to the trigger on close.
  useEffect(() => {
    const targets = inertTargets().filter((t): t is Element => t !== null);
    if (open) {
      targets.forEach((t) => t.setAttribute("inert", ""));
      const first = sheet.current?.querySelector<HTMLElement>("a[href]");
      first?.focus({ preventScroll: true });
    } else if (wasOpen.current) {
      targets.forEach((t) => t.removeAttribute("inert"));
    }
    wasOpen.current = open;
    return () => {
      if (open) targets.forEach((t) => t.removeAttribute("inert"));
    };
  }, [open, inertTargets]);

  // Escape closes; Tab stays between the trigger and the sheet.
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        close(true);
        return;
      }
      if (e.key !== "Tab" || !sheet.current || !trigger.current) return;
      const items = [
        trigger.current,
        ...sheet.current.querySelectorAll<HTMLElement>("a[href], button:not([disabled])"),
      ];
      const first = items[0];
      const last = items[items.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, close]);

  let k = 0;
  const step = () => ({ "--k": k++ }) as CSSProperties;

  return (
    <>
      <button
        ref={trigger}
        type="button"
        className={s.menuTrigger}
        aria-expanded={open}
        aria-controls={sheetId}
        onClick={() => (open ? close(false) : onOpenChange(true))}
      >
        <span className={s.menuLabel}>
          <span aria-hidden={open}>Index</span>
          <span aria-hidden={!open}>Close</span>
        </span>
        <span className={s.menuGlyph} aria-hidden="true">
          <span />
          <span />
        </span>
      </button>

      <div
        ref={sheet}
        id={sheetId}
        className={s.menu}
        data-open={open}
        role="dialog"
        aria-modal="true"
        aria-label="Site index"
        aria-hidden={!open}
      >
        <span className={s.menuMark} aria-hidden="true">
          <ApexMarkInk id={`${sheetId}-mark`} className={s.wordmark} />
        </span>
        <div className={s.menuGrid}>
          <nav aria-label="Site">
            <p className={`${s.menuKicker} ${s.menuItem}`} style={step()}>
              Site
            </p>
            <ul className={s.menuMain}>
              {DESTINATIONS.map((d, i) => {
                const current = d.href === "/research";
                return (
                  <li key={d.href} className={s.menuItem} style={step()}>
                    <Link
                      href={d.href}
                      aria-current={current ? "page" : undefined}
                      tabIndex={open ? undefined : -1}
                      onClick={() => onOpenChange(false)}
                    >
                      <span aria-hidden="true">{String(i + 1).padStart(2, "0")}</span>
                      {d.label}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </nav>
          <nav aria-label="Research chapters">
            <p className={`${s.menuKicker} ${s.menuItem}`} style={step()}>
              Research Lab · nine chapters
            </p>
            <ul className={s.menuChapters}>
              {exhibits.map((e, i) => (
                <li key={e.slug} className={s.menuItem} style={step()}>
                  <a
                    href={`#${e.slug}`}
                    tabIndex={open ? undefined : -1}
                    onClick={(ev) => {
                      ev.preventDefault();
                      onOpenChange(false);
                      onChapter(i);
                    }}
                  >
                    <b>{e.code}</b>
                    {e.title}
                  </a>
                  {e.includes ? (
                    <span className={s.menuSub}>
                      Includes{" "}
                      <Link
                        href={`/research/${e.includes.slug}`}
                        tabIndex={open ? undefined : -1}
                        onClick={() => onOpenChange(false)}
                      >
                        {e.includes.code}, {e.includes.title}
                      </Link>
                    </span>
                  ) : null}
                </li>
              ))}
            </ul>
          </nav>
        </div>
        <div className={`${s.menuFoot} ${s.menuItem}`} style={step()}>
          <p>
            Project APEX. Independent engineering research using public Formula 1 timing and
            telemetry via FastF1. Not affiliated with Formula 1 or the FIA.
          </p>
          {labNote ? <p>{labNote}</p> : null}
        </div>
      </div>
    </>
  );
}
