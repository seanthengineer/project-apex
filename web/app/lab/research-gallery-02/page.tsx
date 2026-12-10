import type { Metadata, Viewport } from "next";
import { PLATES } from "@/components/research-lab/art/plates";
import { EXHIBITS } from "@/components/research-lab/content";
import { INTRO_KEY, introScript } from "@/components/research-lab/intro";
import { ResearchGallery } from "@/components/research-lab/ResearchGallery";

export const metadata: Metadata = { title: "Research Lab, prototype 02" };

export const viewport: Viewport = {
  themeColor: "#edebe5",
  colorScheme: "light",
};

/**
 * LAB PROTOTYPE (M10 Research Lab Prototype 02), kept for historical
 * comparison. Since Stage 3B the approved gallery is the production Research
 * Lab at /research; this route renders the same component with the
 * prototype note. The drawings are rendered here, on the server, so their
 * source geometry never ships to the browser.
 */
export default function ResearchGallery02Page() {
  const plates = EXHIBITS.map((e) => {
    const Plate = PLATES[e.slug];
    if (!Plate) throw new Error(`No plate for ${e.slug}`);
    return <Plate key={e.slug} />;
  });
  return (
    <>
      <script dangerouslySetInnerHTML={{ __html: introScript(INTRO_KEY.lab) }} />
      <ResearchGallery exhibits={EXHIBITS} plates={plates} labNote="Prototype 02 · lab only" />
    </>
  );
}
