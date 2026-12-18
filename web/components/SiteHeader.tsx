"use client";

/**
 * The permanent global header (M10 visual refinement, Stage 3).
 *
 * The header is transparent. The approved APEX logo sits at the viewport
 * centre independently of the rods and controls. Thin machined silver rods run out from both sides at the
 * height of the letterforms' centre; the right rod is interrupted, in order,
 * for GitHub, LinkedIn and the menu.
 *
 * On the homepage the intro's own mark lands in the logo's place and stays
 * there (components/home/HomeHero.tsx), so the header leaves that slot empty;
 * the rods and links grow out from it once the intro settles.
 */
import Link from "next/link";
import { usePathname } from "next/navigation";
import { isResearchPage } from "@/lib/milestones";
import { useSyncExternalStore } from "react";
import { ApexMarkStatic } from "@/lab/mark/ApexMarkStatic";
import { GITHUB_URL, LINKEDIN_URL } from "@/lib/site";
import { GitHubMark, LinkedInMark } from "./Icons";
import { SiteMenu } from "./SiteMenu";
import s from "./SiteHeader.module.css";

function subscribePosition(update: () => void) {
  window.addEventListener("scroll", update, { passive: true });
  window.addEventListener("resize", update);
  return () => {
    window.removeEventListener("scroll", update);
    window.removeEventListener("resize", update);
  };
}

function paperReachesControls() {
  const header = document.querySelector<HTMLElement>("body > header");
  return header !== null && window.scrollY >= header.offsetHeight / 2;
}

export function SiteHeader() {
  const pathname = usePathname();
  const home = pathname === "/";
  const trackside = pathname === "/trackside";
  const research = isResearchPage(pathname);
  const scrolled = useSyncExternalStore(subscribePosition, paperReachesControls, () => false);
  const onPaper = /^\/research\/m\d+[a-z]?$/.test(pathname) && scrolled;

  return (
    <header className={s.header} data-on-home={home ? "" : undefined} data-on-paper={onPaper ? "" : undefined}
      data-trackside={trackside ? "" : undefined} data-research={research ? "" : undefined}>
      <div className={s.side} data-side="left" aria-hidden="true">
        <span className={s.rod} data-seg="lead" />
      </div>

      {!home && (
        <Link href="/" className={s.logo} aria-label="APEX home" data-menu-inert="">
          <ApexMarkStatic id="header-mark" className={s.mark} title={null} />
        </Link>
      )}
      {trackside && (
        <nav className={s.tracksideNav} aria-label="Primary">
          <Link href="/" data-menu-inert="">Home</Link>
          <Link href="/research" data-menu-inert="">Research Lab</Link>
          <Link href="/trackside" aria-current="page" data-menu-inert="">Trackside</Link>
        </nav>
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
