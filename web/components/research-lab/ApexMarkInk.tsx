/**
 * The Research Lab's APEX wordmark (approved in Prototype 02): the approved wordmark
 * for a light ground. Letterforms, arc blade and terminal are the approved
 * geometry (lab/mark/geometry.ts), unchanged; only the tones adapt: graphite
 * letters and a graphite arc. The terminal carries the two owner-authorised logo
 * changes of the M10 visual refinement (docs/m10/visual-refinement.md, decision 1):
 * Mugello Burgundy #490A16 with a fine machined silver edge.
 */
import { LETTERS, MARK_COLOURS, MARK_VIEWBOX, TERMINAL_PATH, arcBladePath } from "@/lab/mark/geometry";

const BLADE = arcBladePath();

export function ApexMarkInk({ id, className }: { id: string; className?: string }) {
  return (
    <svg className={className} viewBox={MARK_VIEWBOX} aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id={`${id}-l`} gradientUnits="userSpaceOnUse" x1="70" y1="100" x2="470" y2="166">
          <stop offset="0" stopColor="#3c4a56" />
          <stop offset="1" stopColor="#1b252d" />
        </linearGradient>
        <linearGradient id={`${id}-a`} gradientUnits="userSpaceOnUse" x1="142" y1="0" x2="510" y2="0">
          <stop offset="0" stopColor="#56656f" />
          <stop offset="0.55" stopColor="#56656f" stopOpacity="0.9" />
          <stop offset="1" stopColor="#3c4a56" />
        </linearGradient>
        <linearGradient id={`${id}-tip`} gradientUnits="userSpaceOnUse" x1="0" y1="84" x2="0" y2="96">
          {MARK_COLOURS.terminalEdge.map((s) => (
            <stop key={s.offset} offset={s.offset} stopColor={s.color} />
          ))}
        </linearGradient>
      </defs>
      <path d={BLADE} fill={`url(#${id}-a)`} />
      <path
        d={TERMINAL_PATH}
        fill={MARK_COLOURS.terminal}
        stroke={`url(#${id}-tip)`}
        strokeWidth={1}
        strokeLinejoin="miter"
        vectorEffect="non-scaling-stroke"
      />
      {LETTERS.map((l) => (
        <path key={l.id} d={l.d} fill={`url(#${id}-l)`} />
      ))}
    </svg>
  );
}
