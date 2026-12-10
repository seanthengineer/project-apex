import type { Metadata, Viewport } from "next";
import { PLATES } from "@/components/research-lab/art/plates";
import { Chapter } from "@/components/m06/Chapter";
import { chapterIntroScript } from "@/components/m01/intro";
import { loadM06 } from "@/components/m06/facts";

export const metadata: Metadata = {
  title: "M06: Registration accuracy",
  description:
    "Twelve qualifying sessions, one per circuit: how accurately six telemetry registration methods reproduce a withheld official sector duration, where the frozen method fails, how well its uncertainty is calibrated, and why sector accuracy cannot vouch for a corner.",
};

export const viewport: Viewport = {
  themeColor: "#edebe5",
  colorScheme: "light",
};

/**
 * M06, drawn with the M01 chapter's system. Rendered on the server: loadM06()
 * reads the committed twelve-circuit M06 result tables and fails the build if
 * they stop reproducing a value recorded in the M06 report. This static route
 * takes precedence over /research/[milestone] for m06.
 */
export default function M06Chapter() {
  const data = loadM06();
  const Plate = PLATES.m06;
  return (
    <>
      <script dangerouslySetInnerHTML={{ __html: chapterIntroScript("m06") }} />
      <Chapter data={data} plateArt={<Plate />} />
    </>
  );
}
