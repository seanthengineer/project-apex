import { describe, expect, it } from "vitest";
import { CHAPTERS, isResearchPage } from "./milestones";

describe("isResearchPage", () => {
  it("recognises the gallery and every chapter page", () => {
    expect(isResearchPage("/research")).toBe(true);
    for (const chapter of CHAPTERS) expect(isResearchPage(`/research/${chapter.slug}`)).toBe(true);
  });

  it("treats a missing address under /research as not a research page", () => {
    // The not-found page is prerendered once; reading it as research would not hydrate.
    for (const path of ["/research/m10", "/research/m99", "/research/m01/nope", "/research/", "/researcher"]) {
      expect(isResearchPage(path)).toBe(false);
    }
  });

  it("leaves other destinations alone", () => {
    for (const path of ["/", "/trackside", "/lab"]) expect(isResearchPage(path)).toBe(false);
  });
});
