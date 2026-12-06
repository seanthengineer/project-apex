/**
 * M01 research chapter: the inline script that runs before first paint. It sets
 * the page theme attribute and decides whether the entrance plays (first visit
 * in a session, motion allowed). ChapterShell reads html[data-m01-intro].
 */
export const M01_INTRO_KEY = "apex-lab-m01-intro";

export function m01IntroScript(): string {
  const k = JSON.stringify(M01_INTRO_KEY);
  return `try{var d=document.documentElement;d.setAttribute("data-m01-chapter","");if(sessionStorage.getItem(${k})==="1"||matchMedia("(prefers-reduced-motion: reduce)").matches){d.dataset.m01Intro="off"}else{d.dataset.m01Intro="play";sessionStorage.setItem(${k},"1")}}catch(e){}`;
}
