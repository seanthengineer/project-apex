/**
 * STAGE 1 PLACEHOLDER WORDMARK, SUPERSEDED.
 * The owner approved a different wordmark on 4 December 2026: angular,
 * extended metallic letters under a silver-to-amber corner arc
 * (design-references/m10/04_APEX_Logo_User_Approved.webp, and
 * docs/m10/approved-visual-direction.md section 9). Stage 2 replaces this
 * component with an original vector of that design. Favicon Concept 02
 * (A with the arc) likewise replaces app/icon.svg.
 *
 * Placeholder construction, authored as SVG geometry:
 *
 * Construction (cap height H = 100 units, phi = 1.618...):
 * - letter width     H / phi        = 61.8
 * - stroke weight    H / phi^4      = 14.6
 * - letter spacing   H / phi^3      = 23.6
 * - A counter apex   at H / phi     = 61.8 from the top
 * Four letters: 4 * 61.8 + 3 * 23.6 = 318 units wide.
 *
 * The A is a solid apex delta with a golden-section counter, so the mark
 * reads as both the letter and the project's name.
 *
 * Provisional for Stage 1: the metallic material is a vertical linear
 * gradient. Stage 2 may replace it with a lit, animated treatment.
 */

interface WordmarkProps {
  /** Unique id prefix: required when more than one mark is on a page. */
  id: string;
  className?: string;
  /** Accessible name. Pass null when a visible text label already names it. */
  title?: string | null;
  tone?: "metal" | "flat";
}

const A =
  "M0 100 L30.9 0 L61.8 100 Z M19.1 100 L30.9 61.8 L42.7 100 Z";
const P =
  "M85.4 0 H138.2 L147.2 9 V52.8 L138.2 61.8 H100 V100 H85.4 Z M100 14.6 V47.2 H132.6 V14.6 Z";
const E =
  "M170.8 0 H232.6 V14.6 H185.4 V42.7 H223.4 V57.3 H185.4 V85.4 H232.6 V100 H170.8 Z";
const X =
  "M256.2 0 H273.4 L287.1 30.7 L300.8 0 H318 L295.7 50 L318 100 H300.8 L287.1 69.3 L273.4 100 H256.2 L278.5 50 Z";

export function Wordmark({
  id,
  className,
  title = "APEX",
  tone = "metal",
}: WordmarkProps) {
  const gradientId = `${id}-metal`;
  const titleId = `${id}-title`;
  return (
    <svg
      className={className}
      viewBox="0 0 318 100"
      role={title ? "img" : undefined}
      aria-labelledby={title ? titleId : undefined}
      aria-hidden={title ? undefined : true}
      focusable="false"
    >
      {title ? <title id={titleId}>{title}</title> : null}
      {tone === "metal" ? (
        <defs>
          <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#f6f3ec" />
            <stop offset="0.38" stopColor="#c8ccd2" />
            <stop offset="0.5" stopColor="#7d848e" />
            <stop offset="0.56" stopColor="#a9afb7" />
            <stop offset="0.82" stopColor="#dfe2e5" />
            <stop offset="1" stopColor="#8e949c" />
          </linearGradient>
        </defs>
      ) : null}
      <path
        d={`${A} ${P} ${E} ${X}`}
        fill={tone === "metal" ? `url(#${gradientId})` : "currentColor"}
        fillRule="evenodd"
      />
    </svg>
  );
}
