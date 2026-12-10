import type { Metadata, Viewport } from "next";
import { PLATES } from "@/components/research-lab/art/plates";
import { Chapter } from "@/components/m03/Chapter";
import { chapterIntroScript } from "@/components/m01/intro";
import { loadM03 } from "@/components/m03/facts";

export const metadata: Metadata = {
  title: "M03: Decisive qualifying battles",
  description:
    "Which laps decided pole and the knockout cuts: rules-aware battle discovery from the official classification of 2026 Azerbaijan Grand Prix qualifying, with every deciding lap identified and checked.",
};

export const viewport: Viewport = {
  themeColor: "#490a16",
  colorScheme: "light",
};

/**
 * M03, drawn with the M01 chapter's system as M02 is. Rendered on the server:
 * loadM03() reads the committed M03 result tables and fails the build if they
 * stop reproducing a value recorded in the M03 report. This static route
 * takes precedence over /research/[milestone] for m03.
 */
export default function M03Chapter() {
  const data = loadM03();
  const Plate = PLATES.m03;
  return (
    <>
      <script dangerouslySetInnerHTML={{ __html: chapterIntroScript("m03") }} />
      <Chapter data={data} plateArt={<Plate />} />
    </>
  );
}
