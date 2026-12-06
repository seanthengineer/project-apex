import type { Metadata, Viewport } from "next";
import { PLATES } from "@/components/research-lab/art/plates";
import { Chapter } from "@/components/m01/Chapter";
import { m01IntroScript } from "@/components/m01/intro";
import { loadM01 } from "@/components/m01/facts";

export const metadata: Metadata = {
  title: "M01: First telemetry comparison",
  description:
    "What two qualifying laps of public Formula 1 telemetry can and cannot establish: Verstappen and Norris, Suzuka 2025, sample by sample.",
};

export const viewport: Viewport = {
  themeColor: "#edebe5",
  colorScheme: "light",
};

/**
 * M01, the first Research Lab chapter. Rendered on the server from the
 * checked two-lap extract (components/m01/facts.ts); loadM01() fails the
 * build if the extract stops reproducing a value recorded in the M01
 * research record. This static route takes precedence over
 * /research/[milestone] for m01.
 */
export default function M01Chapter() {
  const data = loadM01();
  const Plate = PLATES.m01;
  return (
    <>
      <script dangerouslySetInnerHTML={{ __html: m01IntroScript() }} />
      <Chapter data={data} plateArt={<Plate />} />
    </>
  );
}
