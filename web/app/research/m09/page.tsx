import type { Metadata, Viewport } from "next";
import { PLATES } from "@/components/research-lab/art/plates";
import { Chapter } from "@/components/m09/Chapter";
import { chapterIntroScript } from "@/components/m01/intro";
import { loadM09 } from "@/components/m09/facts";

export const metadata: Metadata = {
  title: "M09: Advanced corner analysis",
  description:
    "What do braking, corner speed, throttle and gear say about decisive qualifying battles across sessions? Six sessions and 18 battles, every corner measured in six phases under four registration methods, repeated-lap cohorts and three pre-registered hypotheses, each result at the level its evidence allows.",
};

export const viewport: Viewport = {
  themeColor: "#490a16",
  colorScheme: "light",
};

/**
 * M09, drawn with the M01 chapter's system. Rendered on the server: loadM09()
 * reads the committed M09 result tables and fails the build if they stop
 * reproducing a value the chapter's record states. This static route takes
 * precedence over /research/[milestone] for m09.
 */
export default function M09Chapter() {
  const data = loadM09();
  const Plate = PLATES.m09;
  return (
    <>
      <script dangerouslySetInnerHTML={{ __html: chapterIntroScript("m09") }} />
      <Chapter data={data} plateArt={<Plate />} />
    </>
  );
}
