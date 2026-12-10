import type { Metadata, Viewport } from "next";
import { PLATES } from "@/components/research-lab/art/plates";
import { Chapter } from "@/components/m07/Chapter";
import { chapterIntroScript } from "@/components/m01/intro";
import { loadM07 } from "@/components/m07/facts";

export const metadata: Metadata = {
  title: "M07: Integrated backend research",
  description:
    "Twenty qualifying sessions, sixty decisive battles: one backend from the official classification to a corner comparison, every battle with a status and its reasons, checked against the FIA record, and an acceptance target visibly missed.",
};

export const viewport: Viewport = {
  themeColor: "#490a16",
  colorScheme: "light",
};

/**
 * M07, drawn with the M01 chapter's system. Rendered on the server: loadM07()
 * reads the committed M07 evidence matrices, acceptance figures, parity table
 * and Montréal 2024 run, and fails the build if they stop reproducing a value
 * recorded in the M07 chapter. This static route takes precedence over
 * /research/[milestone] for m07.
 */
export default function M07Chapter() {
  const data = loadM07();
  const Plate = PLATES.m07;
  return (
    <>
      <script dangerouslySetInnerHTML={{ __html: chapterIntroScript("m07") }} />
      <Chapter data={data} plateArt={<Plate />} />
    </>
  );
}
