import type { Metadata } from "next";
import { CHAPTERS, STATE_LABEL } from "@/lib/milestones";
import { ResearchGallery, type GalleryItem } from "@/lab/gallery/ResearchGallery";
import { SUMMARIES } from "@/lab/gallery/summaries";

export const metadata: Metadata = { title: "Research Lab gallery" };

/**
 * LAB PROTOTYPE (M10 Research Lab Prototype 01): the full-screen milestone
 * gallery on the APEX corner arc. Titles and states come from the chapter
 * registry; the card descriptions from lab/gallery/summaries.ts.
 */
const ITEMS: GalleryItem[] = CHAPTERS.map((c) => ({
  slug: c.slug,
  code: c.code,
  title: c.title,
  state: c.state,
  stateLabel: STATE_LABEL[c.state],
  summary: SUMMARIES[c.slug],
  supplements: c.supplements,
}));

/**
 * The entrance plays once per session. This runs while the HTML is parsed,
 * before the first paint, so a later full load opens on the resting arc
 * without the entrance starting and being cut.
 */
const ONCE = `try{var k="apex-lab-gallery-intro";if(sessionStorage.getItem(k)==="1")document.documentElement.dataset.galleryIntro="off";sessionStorage.setItem(k,"1")}catch(e){}`;

export default function ResearchGalleryPage() {
  return (
    <>
      <script dangerouslySetInnerHTML={{ __html: ONCE }} />
      <ResearchGallery items={ITEMS} />
    </>
  );
}
