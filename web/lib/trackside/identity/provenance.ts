/**
 * Provenance of every committed constructor logo.
 *
 * Only files whose Wikimedia Commons page states a free licence or public-domain status are
 * used. Each logo was downloaded into a scratch directory, inspected, and written here as a
 * sanitised copy (SVG: scripts, event handlers, foreignObject, external references, comments,
 * metadata and wrapper elements removed; viewBox kept; nothing redrawn or recoloured). The
 * SHA-256 is of the committed file and is checked by resolve.test.ts.
 *
 * Logos are marks of their owners: "Trademark of <owner>; used to identify the constructor
 * only". They are rendered with <img> only, never inlined.
 */
export type Logo = {
  src: string;
  width: number;
  height: number;
  alt: string;
  sourceUrl: string;
  licence: string;
  trademark: string;
  retrieved: string;
  sha256: string;
};

export type LogoRecord = Logo & {
  /** Direct file URL on upload.wikimedia.org. */
  fileUrl: string;
  /** Licence template named on the Commons file page. */
  licenceTemplate: string;
  /** Author or credit line as the Commons page gives it. */
  credit: string;
  /** Constructor-season records that use this file. */
  appliesTo: string;
};

export const LOGO_RETRIEVED = "2026-12-10";

export const LOGOS = {
  "mercedes-2026": {
    src: "/trackside/identity/logos/mercedes-2026.svg",
    width: 500,
    height: 552,
    alt: "Mercedes-AMG Petronas Formula One Team logo",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Mercedes-AMG_Petronas_F1_Team_logo_(2026).svg",
    fileUrl: "https://upload.wikimedia.org/wikipedia/commons/f/fc/Mercedes-AMG_Petronas_F1_Team_logo_%282026%29.svg",
    licence: "Public domain ({{PD-textlogo}} on Wikimedia Commons)",
    licenceTemplate: "{{PD-textlogo}}",
    credit: "Mercedes-AMG Petronas F1 Team (credit: shop.mercedesamgf1.com)",
    trademark: "Trademark of Mercedes-AMG Petronas F1 Team; used to identify the constructor only",
    retrieved: LOGO_RETRIEVED,
    sha256: "2cec256cd3114f2ef8af8fe3c3e6f9d09dd3436531f44bab646a2fc0e6d95bd8",
    appliesTo: "Mercedes 2026",
  },
  "mercedes-amg-petronas": {
    src: "/trackside/identity/logos/mercedes-amg-petronas.svg",
    width: 358,
    height: 112,
    alt: "Mercedes-AMG Petronas Formula One Team logo",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Mercedes_AMG_Petronas_F1_Logo.svg",
    fileUrl: "https://upload.wikimedia.org/wikipedia/commons/f/fb/Mercedes_AMG_Petronas_F1_Logo.svg",
    licence: "Public domain ({{PD-textlogo}} on Wikimedia Commons)",
    licenceTemplate: "{{PD-textlogo}}",
    credit: "Unknown author (credit: vectorize.net)",
    trademark: "Trademark of Mercedes-AMG Petronas F1 Team; used to identify the constructor only",
    retrieved: LOGO_RETRIEVED,
    sha256: "3ef79acb42f11f92fd3b1128ee333e46ab26291d9a1032131f1a3bd95266409b",
    appliesTo: "Mercedes 2018 to 2025",
  },
  "mclaren-2026": {
    src: "/trackside/identity/logos/mclaren-2026.svg",
    width: 500,
    height: 38,
    alt: "McLaren logo",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:McLaren_logo_(2026).svg",
    fileUrl: "https://upload.wikimedia.org/wikipedia/commons/b/bc/McLaren_logo_%282026%29.svg",
    licence: "Public domain ({{PD-textlogo}} on Wikimedia Commons)",
    licenceTemplate: "{{PD-textlogo}}",
    credit: "McLaren (credit: www.mclaren.com)",
    trademark: "Trademark of McLaren; used to identify the constructor only",
    retrieved: LOGO_RETRIEVED,
    sha256: "66e61e326e3d7dc4955feb40de39a4ad185b20f378d77012774772128acea0ae",
    appliesTo: "McLaren 2026",
  },
  "mclaren-speedmark": {
    src: "/trackside/identity/logos/mclaren-speedmark.svg",
    width: 824,
    height: 452,
    alt: "McLaren Speedmark",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:McLaren_Speedmark.svg",
    fileUrl: "https://upload.wikimedia.org/wikipedia/commons/c/cb/McLaren_Speedmark.svg",
    licence: "Public domain ({{PD-textlogo}} on Wikimedia Commons)",
    licenceTemplate: "{{PD-textlogo}}",
    credit: "Ved havet (own work)",
    trademark: "Trademark of McLaren; used to identify the constructor only",
    retrieved: LOGO_RETRIEVED,
    sha256: "6b8cfc5b15d9000445a9121a7b43726aa23464e6cceda139e6693a3d4ee7f535",
    appliesTo: "McLaren 2018 to 2025",
  },
  "alpine-f1-team": {
    src: "/trackside/identity/logos/alpine-f1-team.svg",
    width: 362,
    height: 332,
    alt: "Alpine F1 Team logo",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Alpine_F1_Team_Logo.svg",
    fileUrl: "https://upload.wikimedia.org/wikipedia/commons/7/7e/Alpine_F1_Team_Logo.svg",
    licence: "Public domain ({{PD-textlogo}} on Wikimedia Commons)",
    licenceTemplate: "{{PD-textlogo}}",
    credit: "Alpine F1 Team (credit: Alpine F1 Team press kit PDF)",
    trademark: "Trademark of Alpine; used to identify the constructor only",
    retrieved: LOGO_RETRIEVED,
    sha256: "ae304d7cbf7f78a9065244133894048e17d8aacdca6219ba7c887f0664a27128",
    appliesTo: "Alpine 2021 to 2026",
  },
  "atlassian-williams": {
    src: "/trackside/identity/logos/atlassian-williams.svg",
    width: 500,
    height: 257,
    alt: "Atlassian Williams F1 Team logo",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Atlassian_Williams_F1_Team_logo.svg",
    fileUrl: "https://upload.wikimedia.org/wikipedia/commons/1/12/Atlassian_Williams_F1_Team_logo.svg",
    licence: "Public domain ({{PD-textlogo}} on Wikimedia Commons)",
    licenceTemplate: "{{PD-textlogo}}",
    credit: "Atlassian Williams F1 Team (credit: williamsf1.com)",
    trademark: "Trademark of Williams; used to identify the constructor only",
    retrieved: LOGO_RETRIEVED,
    sha256: "f5b0f51d57eab86314fab307e4ff5f96aebb17427c3f4f58b9841a8a28cfc48b",
    appliesTo: "Williams 2025",
  },
  "haas-f1-team": {
    src: "/trackside/identity/logos/haas-f1-team.svg",
    width: 546,
    height: 181,
    alt: "Haas F1 Team logo",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Haas_F1_Team_Logo.svg",
    fileUrl: "https://upload.wikimedia.org/wikipedia/commons/5/54/Haas_F1_Team_Logo.svg",
    licence: "Public domain ({{PD-textlogo}} on Wikimedia Commons)",
    licenceTemplate: "{{PD-textlogo}}",
    credit: "Haas F1 Team",
    trademark: "Trademark of Haas F1 Team; used to identify the constructor only",
    retrieved: LOGO_RETRIEVED,
    sha256: "ec6a47ffe8be81fdeb158561124e8db63afaba04f188739fb8fcbbf15615f043",
    appliesTo: "Haas F1 Team 2018 to 2025",
  },
  "tgr-haas-2026": {
    src: "/trackside/identity/logos/tgr-haas-2026.svg",
    width: 199,
    height: 183,
    alt: "TGR Haas F1 Team logo",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:TGR_Haas_F1_Team_Logo_(2026).svg",
    fileUrl: "https://upload.wikimedia.org/wikipedia/commons/1/18/TGR_Haas_F1_Team_Logo_%282026%29.svg",
    licence: "Public domain ({{PD-textlogo}} on Wikimedia Commons)",
    licenceTemplate: "{{PD-textlogo}}",
    credit: "Haas F1 Team (credit: haasf1team.com)",
    trademark: "Trademark of Haas F1 Team; used to identify the constructor only",
    retrieved: LOGO_RETRIEVED,
    sha256: "4b202c712b0e88f8a5754074a8e25b9f5bc6bfc7a120700a04c84d8aca0d9bbf",
    appliesTo: "Haas F1 Team 2026",
  },
  "audi-revolut-f1-team": {
    src: "/trackside/identity/logos/audi-revolut-f1-team.svg",
    width: 1030,
    height: 983,
    alt: "Audi Revolut F1 Team logo",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Audif1.com_logo17.svg",
    fileUrl: "https://upload.wikimedia.org/wikipedia/commons/3/30/Audif1.com_logo17.svg",
    licence: "Public domain ({{PD-textlogo|simple}} on Wikimedia Commons)",
    licenceTemplate: "{{PD-textlogo|simple}}",
    credit: "Audi Revolut F1 Team / Sauber Motorsport AG (credit: audif1.com)",
    trademark: "Trademark of Audi; used to identify the constructor only",
    retrieved: LOGO_RETRIEVED,
    sha256: "249a3478cd11d102992f66515b54f7a645acf75424b27b2af9662b6d6b7c3a16",
    appliesTo: "Audi 2026",
  },
  "alfa-romeo-stake": {
    src: "/trackside/identity/logos/alfa-romeo-stake.svg",
    width: 240,
    height: 50,
    alt: "Alfa Romeo F1 Team Stake logo",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:AlfaRomeoF1Stake.svg",
    fileUrl: "https://upload.wikimedia.org/wikipedia/commons/1/11/AlfaRomeoF1Stake.svg",
    licence: "Public domain ({{PD-textlogo}} on Wikimedia Commons)",
    licenceTemplate: "{{PD-textlogo}}",
    credit: "Sauber Motorsport AG (credit: autogear.pt)",
    trademark: "Trademark of Alfa Romeo; used to identify the constructor only",
    retrieved: LOGO_RETRIEVED,
    sha256: "931ffc5b04cd925017575c2c24bcacf451bb247ad6a309d51b4d0a4015013214",
    appliesTo: "Alfa Romeo 2023",
  },
  "bwt-racing-point": {
    src: "/trackside/identity/logos/bwt-racing-point.svg",
    width: 378,
    height: 230,
    alt: "BWT Racing Point Formula One Team logo",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:BWT_Racing_Point_Logo.svg",
    fileUrl: "https://upload.wikimedia.org/wikipedia/commons/4/48/BWT_Racing_Point_Logo.svg",
    licence: "Public domain ({{PD-textlogo}} on Wikimedia Commons)",
    licenceTemplate: "{{PD-textlogo}}",
    credit: "Racing Point UK Limited (extracted from PDF)",
    trademark: "Trademark of Racing Point; used to identify the constructor only",
    retrieved: LOGO_RETRIEVED,
    sha256: "68162fbe629b66970ec9e258e60500a8c2685cc4fe9da13c22aa5caa3be7245d",
    appliesTo: "Racing Point 2020",
  },
} as const satisfies Record<string, LogoRecord>;

export type LogoKey = keyof typeof LOGOS;

/** The public Logo shape for a registered file. */
export function logoFor(key: LogoKey): Logo {
  const { src, width, height, alt, sourceUrl, licence, trademark, retrieved, sha256 } = LOGOS[key];
  return { src, width, height, alt, sourceUrl, licence, trademark, retrieved, sha256 };
}
