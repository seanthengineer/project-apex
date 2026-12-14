import type { Metadata, Viewport } from "next";
import { PLATES } from "@/components/research-lab/art/plates";
import { Chapter } from "@/components/m08/Chapter";
import { loadM08 } from "@/components/m08/facts";

export const metadata: Metadata = {
  title: "M08: Timing integrity and evidence",
  description:
    "Can the circuit reference and the official timing labels be trusted? A position screen tested on planted faults, label errors written into raw timing messages, six circuits opened once after a frozen protocol, and the M08A registry that qualifies every claim by the evidence it depends on.",
};

export const viewport: Viewport = {
  themeColor: "#0D0D0D",
  colorScheme: "light",
};

/**
 * M08, drawn with the M01 chapter's system, with the M08A supplement folded in
 * as a scene (M08A keeps its own record and route). Rendered on the server:
 * loadM08() reads the committed M08 and M08A result tables and fails the
 * build if they stop reproducing a value recorded in either chapter. This
 * static route takes precedence over /research/[milestone] for m08.
 */
export default function M08Chapter() {
  const data = loadM08();
  const Plate = PLATES.m08;
  return (
    <>
      <Chapter data={data} plateArt={<Plate />} />
    </>
  );
}
