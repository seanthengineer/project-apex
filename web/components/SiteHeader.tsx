"use client";

/**
 * The permanent global header (M10 visual refinement, Stage 3).
 *
 * No bar: no box, card, glass, border or shadow. Its only background is the
 * burgundy of the environment, there so content scrolling beneath it never
 * crosses the logo. The approved APEX logo sits at the exact centre of the
 * viewport (a three-column grid with equal outer tracks), independent of
 * everything else. Thin machined silver rods run out from both sides at the
 * height of the letterforms' centre; the right rod is interrupted, in order,
 * for GitHub, LinkedIn and the menu.
 *
 * On the homepage the intro's own mark lands in the logo's place and stays
 * there (components/home/HomeHero.tsx), so the header leaves that slot empty;
 * the rods and links grow out from it once the intro settles, and the header
 * takes the burgundy ground only once the page scrolls.
 */
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useSyncExternalStore } from "react";
import { ApexMarkStatic } from "@/lab/mark/ApexMarkStatic";
import { GITHUB_URL, LINKEDIN_URL } from "@/lib/site";
import { GitHubMark, LinkedInMark } from "./Icons";
import { SiteMenu } from "./SiteMenu";
import s from "./SiteHeader.module.css";

function subscribeScroll(onChange: () => void) {
  window.addEventListener("scroll", onChange, { passive: true });
  return () => window.removeEventListener("scroll", onChange);
}

const readScrolled = () => window.scrollY > 2;

export function SiteHeader() {
  const home = usePathname() === "/";
  const scrolled = useSyncExternalStore(subscribeScroll, readScrolled, () => false);

  return (
    <header className={s.header} data-on-home={home ? "" : undefined} data-scrolled={scrolled ? "" : undefined}>
      <div className={s.side} data-side="left" aria-hidden="true">
        <span className={s.rod} data-seg="lead" />
      </div>

      {home ? (
        <span className={s.logoSlot} aria-hidden="true" />
      ) : (
        <Link href="/" className={s.logo} aria-label="APEX home" data-menu-inert="">
          <ApexMarkStatic id="header-mark" className={s.mark} title={null} />
        </Link>
      )}

      <div className={s.side} data-side="right">
        <span className={s.rod} data-seg="lead" aria-hidden="true" />
        <a
          className={s.icon}
          data-social=""
          href={GITHUB_URL}
          target="_blank"
          rel="noopener noreferrer"
          aria-label="Project APEX on GitHub (opens in a new tab)"
          data-menu-inert=""
        >
          <GitHubMark className={s.glyph} />
        </a>
        <span className={s.rod} data-seg="gap" data-social="" aria-hidden="true" />
        <a
          className={s.icon}
          data-social=""
          href={LINKEDIN_URL}
          target="_blank"
          rel="noopener noreferrer"
          aria-label="LinkedIn profile (opens in a new tab)"
          data-menu-inert=""
        >
          <LinkedInMark className={s.glyph} />
        </a>
        <span className={s.rod} data-seg="gap" data-social="" aria-hidden="true" />
        <SiteMenu />
        <span className={s.rod} data-seg="tail" aria-hidden="true" />
      </div>
    </header>
  );
}
