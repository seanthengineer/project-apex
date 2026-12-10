/**
 * Research chapters: the inline script that runs before first paint. It sets
 * the page theme attribute (html[data-<chapter>-chapter]) and decides whether
 * the entrance plays (first visit in a session, motion allowed). ChapterShell
 * reads html[data-<chapter>-intro]. M01 established the pattern; M02 reuses it,
 * and m01IntroScript() returns exactly the string it always did.
 */
export const M01_INTRO_KEY = "apex-lab-m01-intro";

/** Chapters with a full chapter page. html.dataset keys are `${chapter}Intro`. */
export type ChapterSlug = "m01" | "m02" | "m03" | "m04" | "m05" | "m06" | "m07" | "m08" | "m09";

export const introKey = (chapter: ChapterSlug) => `apex-lab-${chapter}-intro`;

export function chapterIntroScript(chapter: ChapterSlug): string {
  const k = JSON.stringify(introKey(chapter));
  return `try{var d=document.documentElement;d.setAttribute("data-${chapter}-chapter","");if(sessionStorage.getItem(${k})==="1"||matchMedia("(prefers-reduced-motion: reduce)").matches){d.dataset.${chapter}Intro="off"}else{d.dataset.${chapter}Intro="play";sessionStorage.setItem(${k},"1")}}catch(e){}`;
}

export function m01IntroScript(): string {
  return chapterIntroScript("m01");
}
