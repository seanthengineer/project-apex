/**
 * Runs before the first paint, while the HTML is parsed:
 *   - marks the document (html[data-research-lab]) so the gallery's page
 *     theme applies from the first frame; ResearchGallery then holds the
 *     mark in a layout effect and removes it when the page is hidden or left;
 *   - decides the entrance.
 *
 * The Research Lab entrance plays once per session and never under reduced
 * motion. This inline script runs while the HTML is parsed, before the first
 * paint, so a returning visitor opens directly on the resting arrangement.
 * It sets document.documentElement.dataset.g2Intro to "play" or "off";
 * ResearchGallery reads it on mount. Each route passes its own session key,
 * so the lab prototype and /research do not share their first visit.
 */
export function introScript(sessionKey: string): string {
  return `document.documentElement.setAttribute("data-research-lab","");try{var k=${JSON.stringify(sessionKey)},d=document.documentElement;if(sessionStorage.getItem(k)==="1"||matchMedia("(prefers-reduced-motion: reduce)").matches){d.dataset.g2Intro="off"}else{d.dataset.g2Intro="play";sessionStorage.setItem(k,"1")}}catch(e){}`;
}

/** Session keys: one per route that renders the gallery. */
export const INTRO_KEY = {
  research: "apex-research-intro",
  lab: "apex-lab-gallery02-intro",
} as const;
