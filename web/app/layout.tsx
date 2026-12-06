import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import { NotOnHome } from "@/components/NotOnHome";
import { SiteHeader } from "@/components/SiteHeader";
import { SiteFooter } from "@/components/SiteFooter";
import "./globals.css";

/*
 * Typography roles (docs/m10/approved-visual-direction.md, section 10).
 *
 * TEMPORARY SUBSTITUTES. The approved faces are FF DIN (engineering-facing
 * headings, controls, labels and numerical data) and Suisse Int'l
 * (supporting text and research reading). Their licensed webfont files are
 * not in the repository. Until they are, development uses:
 *   - Barlow, standing in for FF DIN   (SIL OFL, app/fonts/OFL-Barlow.txt)
 *   - Inter,  standing in for Suisse   (SIL OFL, app/fonts/OFL-Inter.txt)
 * Never present these substitutes as the final faces. To adopt the
 * licensed fonts, replace the two `src` lists below; components use the
 * role tokens --font-din and --font-text only.
 */
const dinSubstitute = localFont({
  variable: "--font-din-substitute",
  display: "swap",
  src: [
    { path: "./fonts/barlow-400-latin.woff2", weight: "400", style: "normal" },
    { path: "./fonts/barlow-500-latin.woff2", weight: "500", style: "normal" },
    { path: "./fonts/barlow-600-latin.woff2", weight: "600", style: "normal" },
  ],
});

const textSubstitute = localFont({
  variable: "--font-text-substitute",
  display: "swap",
  src: [{ path: "./fonts/inter-latin.woff2", weight: "100 900", style: "normal" }],
});

export const metadata: Metadata = {
  title: {
    default: "APEX | Formula 1 qualifying engineering research",
    template: "%s | APEX",
  },
  description:
    "Engineering research into decisive Formula 1 qualifying margins: braking, corner speed, throttle and acceleration, with every claim held to its evidence.",
};

export const viewport: Viewport = {
  themeColor: "#0b0e13",
  colorScheme: "dark",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en-GB" suppressHydrationWarning className={`${dinSubstitute.variable} ${textSubstitute.variable}`}>
      <body>
        <a className="skip-link" href="#main">
          Skip to content
        </a>
        <NotOnHome>
          <SiteHeader />
        </NotOnHome>
        <main id="main" tabIndex={-1}>
          {children}
        </main>
        <SiteFooter />
      </body>
    </html>
  );
}
