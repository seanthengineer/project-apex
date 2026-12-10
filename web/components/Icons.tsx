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
