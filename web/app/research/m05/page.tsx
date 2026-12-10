import type { Metadata, Viewport } from "next";
import { PLATES } from "@/components/research-lab/art/plates";
import { Chapter } from "@/components/m05/Chapter";
import { chapterIntroScript } from "@/components/m01/intro";
import { loadM05 } from "@/components/m05/facts";

export const metadata: Metadata = {
  title: "M05: Corner dynamics and repeatability",
  description:
    "Every eligible qualifying lap of Russell and Leclerc at the 2026 Azerbaijan Grand Prix, zone by zone: which corner behaviours repeat, which single-lap differences were ordinary lap-to-lap variation, and why corner timing stays unresolved.",
};

export const viewport: Viewport = {
  themeColor: "#edebe5",
  colorScheme: "light",
};

/**
 * M05, drawn with the M01 chapter's system. Rendered on the server: loadM05()
 * reads the committed M05 result tables and fails the build if they stop
 * reproducing a value recorded in the M05 report. This static route takes
 * precedence over /research/[milestone] for m05.
 */
export default function M05Chapter() {
  const data = loadM05();
  const Plate = PLATES.m05;
  return (
    <>
      <script dangerouslySetInnerHTML={{ __html: chapterIntroScript("m05") }} />
      <Chapter data={data} plateArt={<Plate />} />
    </>
  );
}
