import { useId } from "react";
import { HUNGARORING } from "@/components/home/hungaroring";

const OUTLINE = `M${HUNGARORING.points.map(([x, y]) => `${(x * (1000 / 1.12) + 500).toFixed(1)} ${(-y * (1000 / 1.12) + 500).toFixed(1)}`).join("L")}Z`;

/** OpenStreetMap Hungaroring outline, with the landing object's silver face and bevel. */
export function HungaroringSilhouette() {
  const face = useId();
  return (
    <svg viewBox="0 0 1000 1000" width="100%" height="100%" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id={face} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#f1f3f6" />
          <stop offset="0.42" stopColor="#c6c9cf" />
          <stop offset="0.7" stopColor="#a7acb4" />
          <stop offset="1" stopColor="#d8dbe0" />
        </linearGradient>
      </defs>
      <g fill="none" strokeLinejoin="round" strokeLinecap="round">
        <path d={OUTLINE} stroke="#5e636b" strokeWidth="33" transform="translate(10 14)" />
        <path d={OUTLINE} stroke="#8d9299" strokeWidth="33" />
        <path d={OUTLINE} stroke={`url(#${face})`} strokeWidth="24" />
      </g>
    </svg>
  );
}
