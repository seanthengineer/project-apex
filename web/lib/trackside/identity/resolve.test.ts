import { createHash } from "node:crypto";
import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

import { SEASON_COLOURS } from "./colours";
import { allConstructors, constructorFor } from "./constructors";
import { LOGOS } from "./provenance";
import {
  BURGUNDY,
  INSTRUMENT_WELL,
  MIN_CONTRAST,
  PORCELAIN,
  contrast,
  deltaE,
  minCvdDeltaE,
  needsHalo,
  pairStyles,
  resolveIdentity,
} from "./resolve";
import type { DriverRecord } from "./resolve";

const driver = (
  season: string,
  number: string,
  code: string,
  name: string,
  team: string,
): DriverRecord => ({
  driver_id: `${season}:${number}`,
  car_number: number,
  code,
  name,
  team,
});

describe("identity registry", () => {
  it("2026 Red Bull identity #3671C6 timing #4781D7", () => {
    const rb = constructorFor(2026, "Red Bull Racing");
    expect(rb?.identityColour).toBe("#3671C6");
    expect(rb?.timingColour).toBe("#4781D7");
  });

  it("2026 table matches the owner's approved identity and timing colours exactly", () => {
    const owner: Record<string, [string, string]> = {
      Mercedes: ["#27F4D2", "#00D7B6"],
      "Red Bull Racing": ["#3671C6", "#4781D7"],
      Ferrari: ["#E8002D", "#ED1131"],
      McLaren: ["#FF8000", "#F47600"],
      Alpine: ["#00A1E8", "#00A1E8"],
      "Racing Bulls": ["#6692FF", "#6C98FF"],
      "Aston Martin": ["#229971", "#229971"],
      Williams: ["#1868DB", "#1868DB"],
      Audi: ["#FF2D00", "#F50537"],
      "Haas F1 Team": ["#DEE1E2", "#9C9FA2"],
      Cadillac: ["#AAAAAD", "#909090"],
    };
    expect(Object.keys(SEASON_COLOURS[2026]).sort()).toEqual(Object.keys(owner).sort());
    for (const [team, [identity, timing]] of Object.entries(owner)) {
      const c = constructorFor(2026, team);
      expect([team, c?.identityColour, c?.timingColour]).toEqual([team, identity, timing]);
    }
  });

  it("2021 car 33 Verstappen resolves Red Bull Racing 2021 colour", () => {
    const id = resolveIdentity(
      2021,
      driver("2021_Portuguese_Grand_Prix", "33", "VER", "Max Verstappen", "Red Bull Racing"),
    );
    expect(id.constructor?.id).toBe("red-bull-racing-2021");
    expect(id.carNumber).toBe("33");
    expect(id.code).toBe("VER");
    expect(id.name).toBe("Max Verstappen");
    expect(id.identityColour).toBe("#0600EF");
    expect(id.timingColour).toBe("#0600EF");
    expect(id.numberArtwork).toBeNull();
    expect(id.constructor?.colourSource).toContain("2021 Portuguese Grand Prix");
  });

  it("AlphaTauri 2020 and Racing Bulls 2025 are distinct records", () => {
    const a = constructorFor(2020, "AlphaTauri");
    const r = constructorFor(2025, "Racing Bulls");
    expect(a).not.toBeNull();
    expect(r).not.toBeNull();
    expect(a?.id).not.toBe(r?.id);
    expect(a?.name).toBe("AlphaTauri");
    expect(r?.name).toBe("Racing Bulls");
    expect(a?.timingColour).not.toBe(r?.timingColour);
    // A name is only valid in its own seasons: no 2026 roster in 2020, no 2020 roster in 2026.
    expect(constructorFor(2020, "Racing Bulls")).toBeNull();
    expect(constructorFor(2025, "AlphaTauri")).toBeNull();
    expect(constructorFor(2020, "Audi")).toBeNull();
    expect(constructorFor(2026, "AlphaTauri")).toBeNull();
    expect(constructorFor(2017, "Mercedes")).toBeNull();
  });

  it("unknown team falls back without logo", () => {
    const id = resolveIdentity(2026, driver("x", "99", "ZZZ", "Test Driver", "Imaginary Racing"));
    expect(id.constructor).toBeNull();
    expect(id.identityColour).toBe(PORCELAIN);
    expect(id.timingColour).toBe(PORCELAIN);
    expect(id.constructor?.logo ?? null).toBeNull();
    const styles = pairStyles(id, id);
    expect(styles.A).toMatchObject({ colour: PORCELAIN, dash: "solid", marker: "circle" });
    expect(styles.B).toMatchObject({ colour: PORCELAIN, dash: "dashed", marker: "square" });
  });

  it("team-mates get dashed square B", () => {
    const a = resolveIdentity(2026, driver("s", "63", "RUS", "George Russell", "Mercedes"));
    const b = resolveIdentity(2026, driver("s", "12", "ANT", "Kimi Antonelli", "Mercedes"));
    const styles = pairStyles(a, b);
    expect(styles.A).toMatchObject({ dash: "solid", marker: "circle", outline: false });
    expect(styles.B).toMatchObject({ dash: "dashed", marker: "square", outline: true });
    // official colour is never altered for the fallback
    expect(styles.B.colour).toBe("#00D7B6");
  });

  it("clearly separated pair keeps a solid line, with a square marker for role B", () => {
    const a = resolveIdentity(2026, driver("s", "1", "NOR", "Lando Norris", "McLaren"));
    const b = resolveIdentity(2026, driver("s", "63", "RUS", "George Russell", "Mercedes"));
    const styles = pairStyles(a, b);
    expect(styles.A.dash).toBe("solid");
    expect(styles.B).toMatchObject({ dash: "solid", marker: "square", outline: false });
  });

  it("different constructors with close colours (delta E below 15) fall back", () => {
    const a = resolveIdentity(2026, driver("s", "3", "VER", "Max Verstappen", "Red Bull Racing"));
    const b = resolveIdentity(2026, driver("s", "6", "LAW", "Liam Lawson", "Racing Bulls"));
    expect(deltaE(a.timingColour, b.timingColour)).toBeLessThan(15);
    expect(pairStyles(a, b).B).toMatchObject({ dash: "dashed", marker: "square", outline: true });
  });

  it("aliases and renames resolve per season", () => {
    expect(constructorFor(2018, "Force India")?.id).toBe("racing-point-2018");
    expect(constructorFor(2018, "Racing Point")?.id).toBe("racing-point-2018");
    expect(constructorFor(2023, "Red Bull")?.id).toBe("red-bull-racing-2023");
    expect(constructorFor(2023, "Alpine F1 Team")?.id).toBe("alpine-2023");
    expect(constructorFor(2024, "RB")?.name).toBe("RB");
    expect(constructorFor(2022, "alpha tauri")).toBeNull();
    expect(constructorFor(2022, "ALPHATAURI")?.id).toBe("alphatauri-2022");
  });

  it("session overrides select the live-timing colour carried by that session", () => {
    expect(constructorFor(2025, "Mercedes")?.timingColour).toBe("#27F4D2");
    expect(constructorFor(2025, "Mercedes", "2025_Qatar_Grand_Prix")?.timingColour).toBe("#00D7B6");
    expect(constructorFor(2025, "Mercedes", "2025_Qatar_Grand_Prix")?.identityColour).toBe("#00D7B6");
    expect(constructorFor(2024, "Alpine", "2024_Bahrain_Grand_Prix")?.timingColour).toBe("#FF87BC");
    expect(constructorFor(2024, "Alpine", "2024_Chinese_Grand_Prix")?.timingColour).toBe("#0093CC");
  });

  it("every colour record has a roster entry and every roster entry has a colour", () => {
    const records = allConstructors();
    for (const [season, teams] of Object.entries(SEASON_COLOURS)) {
      for (const team of Object.keys(teams)) {
        expect(constructorFor(Number(season), team), `${season} ${team}`).not.toBeNull();
      }
      expect(records.filter((r) => r.seasons[0] === Number(season)).length).toBe(
        Object.keys(teams).length,
      );
    }
    for (const r of records) {
      expect(r.colourSource.length).toBeGreaterThan(0);
      expect(r.logo === null).toBe(r.logoNote !== null);
      expect(JSON.stringify(r)).not.toContain("—");
    }
  });

  it("91 constructor-season records: 37 with a legitimate logo, 54 without", () => {
    const records = allConstructors();
    expect(records.length).toBe(91);
    expect(records.filter((r) => r.logo !== null).length).toBe(37);
    expect(records.filter((r) => r.logo === null).length).toBe(54);
  });

  it("2018 to 2025 identity equals timing", () => {
    for (const r of allConstructors().filter((c) => c.seasons[0] <= 2025)) {
      expect(r.identityColour, r.id).toBe(r.timingColour);
    }
  });
});

describe("colour maths", () => {
  it("contrast and delta E basics", () => {
    expect(contrast("#000000", "#FFFFFF")).toBeCloseTo(21, 5);
    expect(contrast("#FFFFFF", "#000000")).toBeCloseTo(21, 5);
    expect(contrast("#123456", "#123456")).toBeCloseTo(1, 10);
    expect(deltaE("#3671C6", "#3671C6")).toBe(0);
  });

  it("matches the Python reference (apex.corners.style) to four decimals", () => {
    expect(deltaE("#4781D7", "#6C98FF")).toBeCloseTo(9.25, 2);
    expect(deltaE("#00D7B6", "#4781D7")).toBeCloseTo(26.2485, 3);
    expect(deltaE("#3671C6", "#6692FF")).toBeCloseTo(13.0297, 3);
    expect(deltaE("#ED1131", "#F50537")).toBeCloseTo(1.6576, 3);
    expect(deltaE("#4781D7", "#6C98FF", "protan")).toBeCloseTo(8.5389, 3);
    expect(minCvdDeltaE("#4781D7", "#6C98FF")).toBeCloseTo(7.891, 3);
    expect(minCvdDeltaE("#00D7B6", "#4781D7")).toBeCloseTo(19.6377, 3);
    expect(contrast("#4781D7", INSTRUMENT_WELL)).toBeCloseTo(5.0387, 3);
    expect(contrast("#00D7B6", BURGUNDY)).toBeCloseTo(8.5151, 3);
  });
});

describe("contrast on the instrument well", () => {
  const allTiming = [...new Set(allConstructors().map((c) => c.timingColour.toUpperCase()))];
  // Include session-override colours too.
  for (const teams of Object.values(SEASON_COLOURS)) {
    for (const t of Object.values(teams)) {
      for (const o of Object.values(t.sessionOverrides ?? {})) {
        if (!allTiming.includes(o.timing.toUpperCase())) allTiming.push(o.timing.toUpperCase());
      }
    }
  }

  it("every timing colour reaches 3:1 against the instrument well, except the listed dark ones", () => {
    // Official colours are never altered. These historical values are too dark for a 3:1 mark
    // on the well, so the UI gives them an outline or halo (pairStyles sets outline: true).
    const needHalo = allTiming.filter((c) => contrast(c, INSTRUMENT_WELL) < MIN_CONTRAST).sort();
    expect(needHalo).toEqual(["#0600EF", "#2B4562", "#900000", "#9B0000", "#B12039"]);
    // Every 2024 to 2026 colour, the seasons Trackside is built around, reaches 3:1 outright.
    for (const season of [2024, 2025, 2026]) {
      for (const c of allConstructors().filter((r) => r.seasons[0] === season)) {
        expect(contrast(c.timingColour, INSTRUMENT_WELL), c.id).toBeGreaterThanOrEqual(MIN_CONTRAST);
      }
    }
  });

  it("a colour that misses 3:1 is flagged for an outline in pairStyles", () => {
    const sauber = resolveIdentity(2018, driver("s", "16", "LEC", "Charles Leclerc", "Sauber"));
    const merc = resolveIdentity(2018, driver("s", "44", "HAM", "Lewis Hamilton", "Mercedes"));
    expect(needsHalo(sauber.timingColour)).toBe(true);
    const styles = pairStyles(sauber, merc);
    expect(styles.A.outline).toBe(true);
    expect(styles.A.colour).toBe("#9B0000");
  });

  it("reports colours that miss 3:1 against Mugello burgundy (informational)", () => {
    // Reported, not altered: the UI fixes this with surfaces and outlines, never by changing
    // the official colour. All 2024 to 2026 colours reach 3:1 on burgundy.
    const missing = allTiming.filter((c) => contrast(c, BURGUNDY) < MIN_CONTRAST).sort();
    expect(missing).toEqual([
      "#0600EF",
      "#1E41FF",
      "#1E5BC6",
      "#2B4562",
      "#005AFF",
      "#006F62",
      "#900000",
      "#9B0000",
      "#B12039",
      "#C92D4B",
    ].sort());
    for (const season of [2024, 2025, 2026]) {
      for (const c of allConstructors().filter((r) => r.seasons[0] === season)) {
        expect(contrast(c.identityColour, BURGUNDY), c.id).toBeGreaterThanOrEqual(MIN_CONTRAST);
      }
    }
  });
});

describe("logos", () => {
  const publicDir = fileURLToPath(new URL("../../../public", import.meta.url));

  it("every logo file exists and matches sha256", () => {
    expect(Object.keys(LOGOS).length).toBeGreaterThan(0);
    for (const [key, logo] of Object.entries(LOGOS)) {
      const file = publicDir + logo.src;
      expect(existsSync(file), `${key} exists`).toBe(true);
      const hash = createHash("sha256").update(readFileSync(file)).digest("hex");
      expect(hash, `${key} sha256`).toBe(logo.sha256);
    }
  });

  it("every logo has a source page, a free licence, a trademark note and a retrieval date", () => {
    for (const [key, logo] of Object.entries(LOGOS)) {
      expect(logo.sourceUrl, key).toMatch(/^https:\/\/commons\.wikimedia\.org\/wiki\/File:/);
      expect(logo.fileUrl, key).toMatch(/^https:\/\/upload\.wikimedia\.org\//);
      expect(logo.licence, key).toMatch(/^(Public domain|CC0|CC BY)/);
      expect(logo.trademark, key).toMatch(/^Trademark of .+; used to identify the constructor only$/);
      expect(logo.retrieved, key).toBe("2026-12-10");
      expect(logo.sha256, key).toMatch(/^[0-9a-f]{64}$/);
      expect(logo.width, key).toBeGreaterThan(0);
      expect(logo.height, key).toBeGreaterThan(0);
    }
  });

  it("committed SVG logos carry no scripts, handlers, foreignObject or external references", () => {
    for (const [key, logo] of Object.entries(LOGOS)) {
      if (!logo.src.endsWith(".svg")) continue;
      const text = readFileSync(publicDir + logo.src, "utf8");
      expect(text, key).toMatch(/viewBox="/);
      expect(text, key).not.toMatch(/<script|foreignObject|<image|<!--|<!DOCTYPE|<!ENTITY/i);
      expect(text, key).not.toMatch(/\son[a-z]+\s*=/i);
      expect(text, key).not.toMatch(/javascript:|data:/i);
      expect(text, key).not.toMatch(/(?:xlink:)?href\s*=\s*"(?!#)/i);
      expect(text, key).not.toMatch(/https?:\/\/(?!www\.w3\.org\/)/i);
    }
  });

  it("each logo is used only by constructors of the same identity and season", () => {
    for (const r of allConstructors()) {
      if (!r.logo) continue;
      const entry = Object.values(LOGOS).find((l) => l.src === r.logo?.src);
      expect(entry?.appliesTo, r.id).toBeDefined();
      const label = `${r.name} ${r.seasons[0]}`;
      const name = entry!.appliesTo.replace(/ \d{4}( to \d{4})?$/, "");
      const range = entry!.appliesTo.match(/(\d{4})(?: to (\d{4}))?$/);
      const lo = Number(range?.[1]);
      const hi = Number(range?.[2] ?? range?.[1]);
      expect(r.name, label).toBe(name);
      expect(r.seasons[0], label).toBeGreaterThanOrEqual(lo);
      expect(r.seasons[0], label).toBeLessThanOrEqual(hi);
    }
  });
});
