/**
 * Authored icon set: 24 unit grid, 1.5 stroke, square caps and mitred
 * joins to match the wordmark geometry. Decorative by default.
 */

import type { SVGProps } from "react";

type IconProps = SVGProps<SVGSVGElement>;

function Base({ children, ...props }: IconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      width="24"
      height="24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.5}
      strokeLinecap="square"
      strokeLinejoin="miter"
      aria-hidden="true"
      focusable="false"
      {...props}
    >
      {children}
    </svg>
  );
}

/** Arrow for "go to" actions. */
export function ArrowRight(props: IconProps) {
  return (
    <Base {...props}>
      <path d="M4 12h15" />
      <path d="M13 6l6 6-6 6" />
    </Base>
  );
}

export function ArrowLeft(props: IconProps) {
  return (
    <Base {...props}>
      <path d="M20 12H5" />
      <path d="M11 6l-6 6 6 6" />
    </Base>
  );
}

/** Two lap lines under one shared cursor: the Trackside comparison. */
export function CompareIcon(props: IconProps) {
  return (
    <Base {...props}>
      <path d="M3 16c3 0 4-8 8-8s5 6 10 6" />
      <path d="M3 19c3 0 4.5-7 8.5-7s4.5 4 9.5 4" opacity="0.55" />
      <path d="M14 4v17" strokeDasharray="1.5 2" />
    </Base>
  );
}

/** Layered drawing sheets: the Research Lab chapters. */
export function SheetsIcon(props: IconProps) {
  return (
    <Base {...props}>
      <path d="M7 3h11v15H7z" />
      <path d="M4 6v15h11" opacity="0.55" />
      <path d="M10 8h5M10 11h5M10 14h3" />
    </Base>
  );
}

/*
 * Brand glyphs for the global header's outbound links (M10 visual refinement).
 * Filled, not stroked: they are the services' own marks, drawn in currentColor.
 * GitHub: the Primer Octicons "mark-github" path (MIT licence). LinkedIn: the
 * "in" logo, used only to link to a profile, as LinkedIn's brand guidelines allow.
 */
function Glyph({ children, viewBox, ...props }: IconProps) {
  return (
    <svg viewBox={viewBox} width="24" height="24" fill="currentColor" aria-hidden="true" focusable="false" {...props}>
      {children}
    </svg>
  );
}

export function GitHubMark(props: IconProps) {
  return (
    <Glyph viewBox="0 0 16 16" {...props}>
      <path d="M8 0c4.42 0 8 3.58 8 8a8.013 8.013 0 0 1-5.45 7.59c-.4.08-.55-.17-.55-.38 0-.27.01-1.13.01-2.2 0-.75-.25-1.23-.54-1.48 1.78-.2 3.65-.88 3.65-3.95 0-.88-.31-1.59-.82-2.15.08-.2.36-1.02-.08-2.12 0 0-.67-.22-2.2.82-.64-.18-1.32-.27-2-.27-.68 0-1.36.09-2 .27-1.53-1.03-2.2-.82-2.2-.82-.44 1.1-.16 1.92-.08 2.12-.51.56-.82 1.28-.82 2.15 0 3.06 1.86 3.75 3.64 3.95-.23.2-.44.55-.51 1.07-.46.21-1.61.55-2.33-.66-.15-.24-.6-.83-1.23-.82-.67.01-.27.38.01.53.34.19.73.9.82 1.13.16.45.68 1.31 2.69.94 0 .67.01 1.3.01 1.49 0 .21-.15.45-.55.38A7.995 7.995 0 0 1 0 8c0-4.42 3.58-8 8-8Z" />
    </Glyph>
  );
}

export function LinkedInMark(props: IconProps) {
  return (
    <Glyph viewBox="0 0 24 24" {...props}>
      <path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433a2.062 2.062 0 1 1 0-4.125 2.062 2.062 0 0 1 0 4.125zM7.119 20.452H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z" />
    </Glyph>
  );
}
