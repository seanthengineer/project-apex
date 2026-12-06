import type { Metadata, Viewport } from "next";
import { PLATES } from "@/lab/gallery02/art/plates";
import { EXHIBITS } from "@/lab/gallery02/content";
import { Gallery02 } from "@/lab/gallery02/Gallery02";

export const metadata: Metadata = { title: "Research Lab, prototype 02" };

export const viewport: Viewport = {
  themeColor: "#edebe5",
  colorScheme: "light",
};

/**
 * LAB PROTOTYPE (M10 Research Lab Prototype 02): the light exhibition gallery
 * of the nine research chapters. The drawings are rendered here, on the
 * server, so their source geometry never ships to the browser.
 *
 * The entrance plays once per session and never under reduced motion. This
 * runs while the HTML is parsed, before the first paint, so a returning
 * visitor opens directly on the resting arrangement.
 */
const ONCE = `try{var k="apex-lab-gallery02-intro",d=document.documentElement;if(sessionStorage.getItem(k)==="1"||matchMedia("(prefers-reduced-motion: reduce)").matches){d.dataset.g2Intro="off"}else{d.dataset.g2Intro="play";sessionStorage.setItem(k,"1")}}catch(e){}`;

export default function ResearchGallery02Page() {
  const plates = EXHIBITS.map((e) => {
    const Plate = PLATES[e.slug];
    if (!Plate) throw new Error(`No plate for ${e.slug}`);
    return <Plate key={e.slug} />;
  });
  return (
    <>
      <script dangerouslySetInnerHTML={{ __html: ONCE }} />
      <Gallery02 exhibits={EXHIBITS} plates={plates} />
    </>
  );
}
