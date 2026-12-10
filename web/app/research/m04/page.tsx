import type { Metadata, Viewport } from "next";
import { PLATES } from "@/components/research-lab/art/plates";
import { Chapter } from "@/components/m04/Chapter";
import { chapterIntroScript } from "@/components/m01/intro";
import { loadM04 } from "@/components/m04/facts";

export const metadata: Metadata = {
  title: "M04: Two-driver corner atlas",
  description:
    "The 2026 Azerbaijan Grand Prix pole laps placed on one reference and read zone by zone: observed minimum speeds, braking and throttle brackets, and the events every registration method resolves.",
};

export const viewport: Viewport = {
  themeColor: "#edebe5",
  colorScheme: "light",
};

/**
 * M04, drawn with the M01 chapter's system. Rendered on the server: loadM04()
 * reads the committed M04 result tables and fails the build if they stop
 * reproducing a value recorded in the M04 report. This static route takes
 * precedence over /research/[milestone] for m04.
 */
export default function M04Chapter() {
  const data = loadM04();
  const Plate = PLATES.m04;
  return (
    <>
      <script dangerouslySetInnerHTML={{ __html: chapterIntroScript("m04") }} />
      <Chapter data={data} plateArt={<Plate />} />
    </>
  );
}
