"use client";

/**
 * The site menu (M10 visual refinement, Stage 3): the Research Lab's approved
 * index (Prototype 02), adopted site-wide in the permanent header
 * (docs/m10/visual-refinement.md, decision 2).
 *
 * Trigger: three staggered rules of decreasing length that turn into a cross,
 * with no label box or button container. Sheet: a Porcelain White plane inset in
 * the burgundy environment below the header (clip reveal from the top). It holds
 * the approved index content: the three destinations, the nine chapters and the
 * attribution line, with the outbound profile links at its foot. While it is
 * open the rest of the page is inert; Escape or the trigger closes it and focus
 * returns to the trigger.
 *
 * Chapter links: on /research the gallery brings the chosen chapter to the
 * centre (CHAPTER_EVENT, sent once the sheet has closed and the page is no
 * longer inert, so the gallery can focus the plate). Elsewhere they open
 * /research#mNN, which the gallery honours on arrival.
 */
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useCallback, useEffect, useId, useRef, useState, type CSSProperties } from "react";
import { EXHIBITS } from "@/components/research-lab/content";
import { NAV_ITEMS } from "@/lib/navigation";
import { GITHUB_URL, LINKEDIN_URL } from "@/lib/site";
import s from "./SiteHeader.module.css";

/** Window event: detail is the chapter's index in EXHIBITS. */
export const CHAPTER_EVENT = "apex:research-chapter";

const DESTINATIONS = [{ href: "/", label: "Home" }, ...NAV_ITEMS];

/** Everything outside the sheet that must not be reachable while it is open. */
function inertTargets(): Element[] {
  return [
    document.querySelector("body > .skip-link"),
    document.querySelector("body > main"),
    document.querySelector("body > footer"),
    ...document.querySelectorAll("[data-menu-inert]"),
  ].filter((t): t is Element => t !== null);
}

function currentFor(pathname: string, href: string): "page" | "location" | undefined {
  if (pathname === href) return "page";
  if (href !== "/" && pathname.startsWith(`${href}/`)) return "location";
  return undefined;
}

export function SiteMenu() {
  const pathname = usePathname();
  const sheetId = useId();
  const trigger = useRef<HTMLButtonElement>(null);
  const sheet = useRef<HTMLDivElement>(null);
  const wasOpen = useRef(false);
  const pendingChapter = useRef<number | null>(null);
  const [open, setOpen] = useState(false);

  // A navigation (including Back) closes the sheet.
  const [shownFor, setShownFor] = useState(pathname);
  if (shownFor !== pathname) {
    setShownFor(pathname);
    setOpen(false);
  }

  const close = useCallback((returnFocus: boolean) => {
    setOpen(false);
    if (returnFocus) trigger.current?.focus({ preventScroll: true });
  }, []);

  // Page state, inert background, focus in on open; on close, the background is
  // released first, then a chosen chapter is handed to the gallery.
  useEffect(() => {
    const html = document.documentElement;
    const targets = inertTargets();
    if (open) {
      html.dataset.siteMenu = "open";
      targets.forEach((t) => t.setAttribute("inert", ""));
      sheet.current?.querySelector<HTMLElement>("a[href]")?.focus({ preventScroll: true });
    } else if (wasOpen.current) {
      delete html.dataset.siteMenu;
      targets.forEach((t) => t.removeAttribute("inert"));
      if (pendingChapter.current !== null) {
        window.dispatchEvent(new CustomEvent<number>(CHAPTER_EVENT, { detail: pendingChapter.current }));
        pendingChapter.current = null;
      }
    }
    wasOpen.current = open;
    return () => {
      if (!open) return;
      delete html.dataset.siteMenu;
      targets.forEach((t) => t.removeAttribute("inert"));
    };
  }, [open]);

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
      const items = [trigger.current, ...sheet.current.querySelectorAll<HTMLElement>("a[href], button:not([disabled])")];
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

  const onGallery = pathname === "/research";
  const tab = open ? undefined : -1;
  let k = 0;
  const step = () => ({ "--k": k++ }) as CSSProperties;

  return (
    <>
      <button
        ref={trigger}
        type="button"
        className={s.menuTrigger}
        aria-label="Menu"
        aria-expanded={open}
        aria-controls={sheetId}
        onClick={() => (open ? close(false) : setOpen(true))}
      >
        <span className={s.menuGlyph} aria-hidden="true">
          <span />
          <span />
          <span />
        </span>
      </button>

      <div className={s.veil} data-open={open} aria-hidden="true" onClick={() => close(false)} />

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
        <div className={s.menuGrid}>
          <nav aria-label="Site">
            <p className={`${s.menuKicker} ${s.menuItem}`} style={step()}>
              Site
            </p>
            <ul className={s.menuMain}>
              {DESTINATIONS.map((d, i) => (
                <li key={d.href} className={s.menuItem} style={step()}>
                  <Link
                    href={d.href}
                    aria-current={currentFor(pathname, d.href)}
                    tabIndex={tab}
                    onClick={() => setOpen(false)}
                  >
                    <span aria-hidden="true">{String(i + 1).padStart(2, "0")}</span>
                    {d.label}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
          <nav aria-label="Research chapters">
            <p className={`${s.menuKicker} ${s.menuItem}`} style={step()}>
              Research Lab · nine chapters
            </p>
            <ul className={s.menuChapters}>
              {EXHIBITS.map((e, i) => (
                <li key={e.slug} className={s.menuItem} style={step()}>
                  <Link
                    href={`/research#${e.slug}`}
                    tabIndex={tab}
                    aria-current={pathname === `/research/${e.slug}` ? "page" : undefined}
                    onClick={(ev) => {
                      if (onGallery) {
                        ev.preventDefault();
                        pendingChapter.current = i;
                      }
                      setOpen(false);
                    }}
                  >
                    <b>{e.code}</b>
                    {e.title}
                  </Link>
                  {e.includes ? (
                    <span className={s.menuSub}>
                      Includes{" "}
                      <Link
                        href={`/research/${e.includes.slug}`}
                        tabIndex={tab}
                        aria-current={pathname === `/research/${e.includes.slug}` ? "page" : undefined}
                        onClick={() => setOpen(false)}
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
            Project APEX. Independent engineering research on public F1 data via FastF1, TracingInsights, Jolpica and
            OpenF1. Not affiliated with Formula 1 or the FIA.
          </p>
          <p className={s.menuProfiles}>
            <a href={GITHUB_URL} tabIndex={tab} target="_blank" rel="noopener noreferrer">
              GitHub<span className={s.srOnly}> (opens in a new tab)</span>
            </a>
            <a href={LINKEDIN_URL} tabIndex={tab} target="_blank" rel="noopener noreferrer">
              LinkedIn<span className={s.srOnly}> (opens in a new tab)</span>
            </a>
          </p>
        </div>
      </div>
    </>
  );
}
