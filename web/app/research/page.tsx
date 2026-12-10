import type { Metadata, Viewport } from "next";
import { PLATES } from "@/components/research-lab/art/plates";
import { EXHIBITS } from "@/components/research-lab/content";
import { INTRO_KEY, introScript } from "@/components/research-lab/intro";
import { ResearchGallery } from "@/components/research-lab/ResearchGallery";

export const metadata: Metadata = {
  title: "Research Lab",
  description:
    "Nine chapters exploring the science of Formula 1 qualifying performance, from telemetry measurement and spatial alignment to corner dynamics, repeatability, timing uncertainty and the interpretation of evidence.",
};

export const viewport: Viewport = {
  themeColor: "#edebe5",
  colorScheme: "light",
};

/**
 * The Research Lab: the owner-approved light exhibition gallery (Research
 * Lab Prototype 02, M10 Stage 3), promoted unchanged in Stage 3B. It replaces
 * the Stage 1 development index. Nine chapters, M01 to M09; M08A is reached
 * from M08, and every chapter URL (/research/<slug>, M10 included) is
 * unchanged. The drawings are rendered on the server, so their source
 * geometry never ships to the browser.
 */
export default function ResearchLabPage() {
  const plates = EXHIBITS.map((e) => {
    const Plate = PLATES[e.slug];
    if (!Plate) throw new Error(`No plate for ${e.slug}`);
    return <Plate key={e.slug} />;
  });
  return (
    <>
      <script dangerouslySetInnerHTML={{ __html: introScript(INTRO_KEY.research) }} />
      <ResearchGallery exhibits={EXHIBITS} plates={plates} />
    </>
  );
}
