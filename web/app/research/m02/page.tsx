import type { Metadata, Viewport } from "next";
import { PLATES } from "@/components/research-lab/art/plates";
import { Chapter } from "@/components/m02/Chapter";
import { chapterIntroScript } from "@/components/m01/intro";
import { loadM01 } from "@/components/m01/facts";
import { loadM02 } from "@/components/m02/facts";

export const metadata: Metadata = {
  title: "M02: Spatial and timing alignment",
  description:
    "How much registration error remains when two qualifying laps are placed on one circuit reference: seven alignment methods, a synthetic known-answer study and 200 withheld official timing lines at Suzuka 2025.",
};

export const viewport: Viewport = {
  themeColor: "#490a16",
  colorScheme: "light",
};

/**
 * M02, the second Research Lab chapter, drawn with the M01 chapter's system.
 * Rendered on the server: loadM02() reads the committed M02b result tables
 * and fails the build if they stop reproducing a value recorded in the M02
 * research record; loadM01() supplies the two checked Suzuka laps. This
 * static route takes precedence over /research/[milestone] for m02.
 */
export default function M02Chapter() {
  const data = loadM02();
  const m01 = loadM01();
  const Plate = PLATES.m02;
  return (
    <>
      <script dangerouslySetInnerHTML={{ __html: chapterIntroScript("m02") }} />
      <Chapter data={data} m01={m01} plateArt={<Plate />} />
    </>
  );
}
