import { expect, test, type Page } from "@playwright/test";

/**
 * M10 Stage 2d, revised in Stage 2e and completed in Stage 2f: the integrated cinematic homepage. Full
 * screen; since the visual refinement (10 Dec 2026) the permanent site header (silver rods,
 * GitHub, LinkedIn, menu) frames it, and the hero mark itself is the header's logo. The intro (logo reveal, condensed car build,
 * push-in to a resting side close-up) must never stand between the visitor and
 * the two destinations, which wait one scroll below, and must degrade to a
 * settled page.
 */

const info = (page: Page) => page.evaluate(() => window.__apexHome!.info());

async function hooked(page: Page) {
  await page.waitForFunction(() => Boolean(window.__apexHome), undefined, { timeout: 15_000 });
}

async function sceneReady(page: Page) {
  await page.waitForFunction(() => Boolean(window.__apexHome?.info().ready), undefined, { timeout: 60_000 });
}

const introAttr = (page: Page) => page.evaluate(() => document.documentElement.dataset.intro);

test.describe("homepage intro", () => {
  test("a first visit plays the intro and the destinations work at once", async ({ page }) => {
    await page.goto("/");
    expect(await introAttr(page)).toBe("play");
    await hooked(page);
    expect((await info(page)).mode).toBe("play");
    // Clickable during the intro: no waiting for the sequence.
    await page
      .getByRole("navigation", { name: "Destinations" })
      .getByRole("link", { name: "Research Lab", exact: true })
      .click();
    // The click itself is the claim under test. Under the full parallel suite the production
    // server took 4.8 to 7.2 s to answer the /research payload (trace, 4 December 2026), so
    // the URL check allows for server latency.
    await expect(page).toHaveURL(/\/research$/, { timeout: 15_000 });
  });

  test("any key resolves the intro at once", async ({ page }) => {
    await page.goto("/");
    await hooked(page);
    expect((await info(page)).phase).toBe("intro");
    await page.keyboard.press("x");
    const after = await info(page);
    expect(after.phase).toBe("settled");
    expect(await introAttr(page)).toBe("settled");
    // The mark is in its title slot, not mid-flight.
    const transform = await page
      .locator("h1#landing-title > span")
      .evaluate((el) => getComputedStyle(el).transform);
    expect(["none", "matrix(1, 0, 0, 1, 0, 0)"]).toContain(transform);
    // The settled control set is the single optional full build (owner's corrections,
    // 10 Dec 2026): no pause, play or replay control duplicates it.
    await expect(page.getByRole("button", { name: "Watch the full build" })).toBeVisible();
    await expect(page.getByRole("button", { name: /Replay intro|Pause motion|Play motion/ })).toHaveCount(0);
  });

  test("the skip control resolves the intro", async ({ page }) => {
    await page.goto("/");
    await hooked(page);
    await page.getByRole("button", { name: "Skip intro" }).click();
    expect((await info(page)).phase).toBe("settled");
  });

  test("it plays once per browser session", async ({ page }) => {
    await page.goto("/");
    await hooked(page);
    expect((await info(page)).mode).toBe("play");
    await page.reload();
    expect(await introAttr(page)).toBe("settled");
    await hooked(page);
    const later = await info(page);
    expect(later.mode).toBe("settled");
    expect(later.phase).toBe("settled");
  });

  test("reduced motion opens settled and nothing drifts", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/");
    expect(await introAttr(page)).toBe("settled");
    await hooked(page);
    const i = await info(page);
    expect(i.mode).toBe("settled");
    expect(i.motion).toBe("reduced");
    await expect(page.getByRole("button", { name: /motion/ })).toHaveCount(0);
    // The finished mark: no corner drawing, no construction lines.
    const corner = await page.locator('h1 [data-l="corner"]').evaluate((el) => getComputedStyle(el).opacity);
    expect(corner).toBe("0");
    await page.waitForTimeout(1500);
    expect((await info(page)).drifting).toBe(false);
  });

  test("scrolling is never blocked and resolves the intro", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop", "wheel input");
    await page.goto("/");
    await hooked(page);
    await page.mouse.move(700, 400);
    await page.mouse.wheel(0, 700);
    await expect.poll(() => page.evaluate(() => window.scrollY)).toBeGreaterThan(100);
    expect((await info(page)).phase).toBe("settled");
  });

  test("no layout shift while the intro plays", async ({ page }) => {
    await page.goto("/");
    await hooked(page);
    await page.waitForTimeout(4500);
    const cls = await page.evaluate(() =>
      (performance.getEntriesByType("layout-shift") as (PerformanceEntry & { value: number; hadRecentInput: boolean })[])
        .filter((e) => !e.hadRecentInput)
        .reduce((s, e) => s + e.value, 0),
    );
    expect(cls).toBeLessThanOrEqual(0.01);
  });
});

test.describe("homepage stage", () => {
  test("without WebGL or under reduced motion the hero final poster carries the stage", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/");
    await hooked(page);
    await expect.poll(async () => (await info(page)).phase, { timeout: 10_000 }).toBe("settled");
    const poster = page.getByTestId("home-stage").locator("img");
    await expect.poll(() => poster.evaluate((el) => Number(getComputedStyle(el).opacity))).toBeGreaterThan(0.99);
    expect(await poster.evaluate((el: HTMLImageElement) => el.complete && el.naturalWidth > 0)).toBe(true);
  });

  test("scroll sequence advances and reverses smoothly across all five cinematic stages", async ({ page }) => {
    await page.goto("/");
    await hooked(page);
    await page.evaluate(() => window.__apexHome!.skip());
    await sceneReady(page);
    expect((await info(page)).frameIndex).toBe(0);

    await toEnd(page);
    await expect.poll(async () => (await info(page)).frameIndex, { timeout: 10_000 }).toBeGreaterThan(140);
    const endInfo = await info(page);
    expect(endInfo.chapter).toContain("Hero Reveal");
    expect(endInfo.frameStats!.cachedCount).toBeLessThanOrEqual(32);

    await page.evaluate(() => window.scrollTo(0, 0));
    await expect.poll(async () => (await info(page)).frameIndex, { timeout: 10_000 }).toBe(0);
  });

  test("the full build is optional and can be skipped", async ({ page }) => {
    await page.goto("/");
    await sceneReady(page);
    // The intro may already have finished by the time the scene is ready; skip is idempotent.
    await page.evaluate(() => window.__apexHome!.skip());
    await page.getByRole("button", { name: "Watch the full build" }).click();
    expect((await info(page)).phase).toBe("build");
    await expect(page.getByRole("button", { name: "Skip build" })).toBeVisible();
    await page.keyboard.press("Escape");
    expect((await info(page)).phase).toBe("settled");
  });

  test("the permanent header frames the page: the mark settles at the top centre as its logo", async ({ page }) => {
    await page.goto("/");
    await hooked(page);
    // No text navigation bar; the header carries only the logo, rods and icon controls.
    await expect(page.getByRole("navigation", { name: "Primary" })).toHaveCount(0);
    const header = page.getByRole("banner");
    await expect(header).toHaveCount(1);
    await expect(header.getByRole("button", { name: "Menu" })).toBeAttached();
    // On the homepage the header's logo slot is the hero mark: there is no second logo link.
    await expect(page.getByRole("link", { name: "APEX home" })).toHaveCount(0);
    await expect(page.getByText("Where Formula 1 qualifying is decided")).toHaveCount(0);
    await page.evaluate(() => window.__apexHome!.skip());
    const mark = await page.locator("h1#landing-title > span").boundingBox();
    const vw = page.viewportSize()!.width;
    expect(mark!.y).toBeLessThan(64);
    expect(Math.abs(mark!.x + mark!.width / 2 - vw / 2)).toBeLessThanOrEqual(2);
    expect(mark!.width).toBeLessThan(vw * 0.5);
  });
});

test.describe("homepage destinations", () => {
  test("after the intro, a scroll prompt leads to the destinations, which enter", async ({ page }) => {
    await page.goto("/");
    await hooked(page);
    const prompt = page.getByRole("link", { name: "Scroll to continue" });
    await expect(prompt).toBeHidden();
    await page.evaluate(() => window.__apexHome!.skip());
    await expect(prompt).toBeVisible();
    const panels = page.getByRole("navigation", { name: "Destinations" }).getByRole("link");
    await expect(panels.first()).not.toHaveAttribute("data-in", "");
    // Let the prompt's entrance finish first: a click that lands mid-animation is retried by
    // Playwright with forced scrollIntoView alignments, which for an element in a sticky
    // container scroll the document towards its static position (seen once under full-suite load).
    await prompt.evaluate((el) => Promise.all(el.getAnimations().map((a) => a.finished)));
    await prompt.click();
    await expect.poll(() => page.evaluate(() => window.scrollY / window.innerHeight)).toBeGreaterThan(0.8);
    await expect(panels.nth(0)).toHaveAttribute("data-in", "");
    await expect(panels.nth(1)).toHaveAttribute("data-in", "");
    await expect.poll(() => panels.nth(1).evaluate((el) => Number(getComputedStyle(el).opacity))).toBeGreaterThan(0.99);
    // The scene stays alive behind the panels: scroll progress is tracked.
    expect((await info(page)).composition.scroll).toBeGreaterThan(0.8);
  });

  test("keyboard focus brings a destination in at once, wakes its object and rings its label", async ({ page }) => {
    await page.goto("/");
    await hooked(page);
    const link = page
      .getByRole("navigation", { name: "Destinations" })
      .getByRole("link", { name: "Trackside", exact: true });
    // Real Tab presses (the first also resolves the intro), so :focus-visible applies.
    for (let i = 0; i < 12 && !(await link.evaluate((el) => el === document.activeElement)); i++) {
      await page.keyboard.press("Tab");
    }
    await expect(link).toBeFocused();
    await expect.poll(() => link.evaluate((el) => Number(getComputedStyle(el).opacity))).toBeGreaterThan(0.99);
    // The object wakes as it would under the pointer.
    await expect(link).toHaveAttribute("data-state", "hover");
    // A two-pixel Porcelain White ring around the label.
    const ring = await link.getByText("Trackside", { exact: true }).evaluate((el) => {
      const c = getComputedStyle(el);
      return [c.outlineStyle, c.outlineWidth, c.outlineColor];
    });
    expect(ring).toEqual(["solid", "2px", "rgb(245, 241, 235)"]);
  });
});

/** Scroll to the very end of the page and let the rAF-throttled scroll handler run. */
async function toEnd(page: Page) {
  await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
  await expect
    .poll(() => page.evaluate(() => Number(getComputedStyle(document.querySelector("[data-home]")!).getPropertyValue("--q"))))
    .toBeGreaterThan(0.95);
}

test.describe("homepage statement (Stage 2f)", () => {
  test("the research statement takes the full screen over the same, still living car", async ({ page }) => {
    await page.goto("/");
    await hooked(page);
    await page.evaluate(() => window.__apexHome!.skip());
    await sceneReady(page);
    const statement = page.getByRole("region", { name: "About APEX" });
    await expect(statement).toContainText(
      "APEX is an independent Formula 1 engineering project exploring driver performance, one corner at a time. " +
        "From braking and corner entry to throttle application and acceleration onto the next straight, " +
        "APEX examines the finer details that separate one driver from another.",
    );
    await expect(statement).toContainText(
      "Original APEX concept artwork inspired by the 2026 Formula 1 regulations. Illustrative only.",
    );
    await expect(statement).not.toContainText("OpenStreetMap");
    await expect(statement).not.toContainText("Hungaroring");
    await expect(statement.getByRole("link")).toHaveCount(0);
    await toEnd(page);
    const vp = page.viewportSize()!;
    const box = (await statement.boundingBox())!;
    // A full screen of its own: it fills the window at the end of the page.
    expect(box.height).toBeGreaterThanOrEqual(vp.height - 1);
    // The words have resolved, and the scene behind them is still pinned.
    const body = statement.locator("div").first();
    await expect.poll(() => body.evaluate((el) => Number(getComputedStyle(el).opacity))).toBeGreaterThan(0.99);
    expect(await page.locator("section[aria-labelledby='landing-title']").evaluate((el) => el.getBoundingClientRect().top)).toBe(0);
    const i = await info(page);
    expect(i.composition.statement).toBeGreaterThan(0.95);
    // The drafting sheet is over the car.
    expect(await page.getByTestId("home-blueprint").evaluate((el) => Number(getComputedStyle(el).opacity))).toBeGreaterThan(0.95);
    // The statement is not a box: no opaque background over the scene.
    expect(await statement.evaluate((el) => getComputedStyle(el).backgroundColor)).toBe("rgba(0, 0, 0, 0)");
  });

  test("a small, centred attribution line ends the page, with no build label", async ({ page }) => {
    await page.goto("/");
    await hooked(page);
    await page.evaluate(() => window.__apexHome!.skip());
    const footer = page.getByRole("contentinfo");
    await expect(footer.locator("p")).toHaveText(
      "Project APEX. Independent engineering research on public F1 data via FastF1, TracingInsights, Jolpica and OpenF1. Not affiliated with Formula 1 or the FIA.",
    );
    await expect(page.getByText("Development build")).toHaveCount(0);
    await toEnd(page);
    const vp = page.viewportSize()!;
    const line = (await footer.locator("p").boundingBox())!;
    expect(Math.abs(line.x + line.width / 2 - vp.width / 2)).toBeLessThanOrEqual(2);
    const lh = await footer.locator("p").evaluate((el) => parseFloat(getComputedStyle(el).lineHeight));
    // One line on a desktop screen; it wraps naturally on a phone.
    if (vp.width >= 1200) expect(line.height).toBeLessThan(lh * 1.5);
    // It sits at the foot of the last screen, over the pinned scene, which never unpins.
    expect(line.y + line.height).toBeLessThanOrEqual(vp.height);
    expect(line.y + line.height).toBeGreaterThan(vp.height - 64);
    expect(await page.locator("section[aria-labelledby='landing-title']").evaluate((el) => el.getBoundingClientRect().top)).toBe(0);
    // No horizontal overflow anywhere on the page.
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBe(0);
  });

  test("other routes carry the same attribution footer, with no build label", async ({ page }) => {
    await page.goto("/research");
    await expect(page.getByRole("contentinfo")).toContainText("Not affiliated with Formula 1 or the FIA.");
    await expect(page.getByText("Development build")).toHaveCount(0);
  });

  test("reduced motion: the statement resolves by opacity alone and the sheet does not draw", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/");
    await hooked(page);
    await toEnd(page);
    const body = page.getByRole("region", { name: "About APEX" }).locator("div").first();
    expect(await body.evaluate((el) => getComputedStyle(el).transform)).toBe("none");
    await expect.poll(() => body.evaluate((el) => Number(getComputedStyle(el).opacity))).toBeGreaterThan(0.99);
    const arc = page.getByTestId("home-blueprint").locator('[data-d="draw"] path').first();
    expect(await arc.evaluate((el) => getComputedStyle(el).strokeDashoffset)).toMatch(/^0(px|%)?$/);
  });
});

test.describe("homepage without JavaScript", () => {
  test.use({ javaScriptEnabled: false });

  test("the statement, destinations and attribution are all readable", async ({ page }) => {
    await page.goto("/");
    const statement = page.getByRole("region", { name: "About APEX" });
    await statement.scrollIntoViewIfNeeded();
    expect(await statement.locator("div").first().evaluate((el) => getComputedStyle(el).opacity)).toBe("1");
    // No veil without JavaScript, so the section carries its own.
    expect(await statement.evaluate((el) => getComputedStyle(el).backgroundColor)).not.toBe("rgba(0, 0, 0, 0)");
    await expect(page.getByRole("navigation", { name: "Destinations" }).getByRole("link")).toHaveCount(2);
    await expect(page.getByRole("contentinfo")).toBeVisible();
  });
});

test.describe("homepage resilience and controls (Stage 2f)", () => {
  test("settled: the full build is the only control, and the replay hook restarts the intro", async ({ page }) => {
    await page.goto("/");
    await hooked(page);
    await page.evaluate(() => window.__apexHome!.skip());
    await sceneReady(page);
    const controls = page.locator("button[data-when='settled']");
    await expect(controls).toHaveCount(1);
    await expect(controls).toHaveText("Watch the full build");
    await expect(page.getByRole("button", { name: /Replay intro|Pause motion|Play motion/ })).toHaveCount(0);
    await page.evaluate(() => window.__apexHome!.replay());
    const r = await info(page);
    expect(r.phase).toBe("intro");
    expect(await introAttr(page)).toBe("play");
    await page.getByRole("button", { name: "Skip intro" }).click();
    expect((await info(page)).phase).toBe("settled");
  });

  test("back and forward return to a settled homepage and a working destination", async ({ page }) => {
    await page.goto("/");
    await hooked(page);
    await page.getByRole("navigation", { name: "Destinations" }).getByRole("link", { name: "Trackside", exact: true }).click();
    await expect(page).toHaveURL(/\/trackside$/, { timeout: 15_000 });
    await page.goBack();
    await expect(page).toHaveURL(/\/$/);
    await hooked(page);
    expect(await introAttr(page)).toBe("settled");
    expect((await info(page)).mode).toBe("settled");
    await expect(page.getByRole("link", { name: "APEX home" })).toHaveCount(0);
    await page.goForward();
    await expect(page).toHaveURL(/\/trackside$/);
    await expect(page.getByRole("link", { name: "APEX home" })).toBeVisible();
    expect(await page.evaluate(() => typeof window.__apexHome)).toBe("undefined");
  });
});

test("first visit: the server-rendered settled controls never show while the intro plays", async ({ page }) => {
  await page.goto("/");
  await hooked(page);
  await page.evaluate(() => window.__apexHome!.skip());
  await sceneReady(page);
  const build = page.getByRole("button", { name: "Watch the full build" });
  await expect(build).toBeVisible();
  // The state the server HTML is in before hydration on a first visit: settled markup under "play".
  await page.evaluate(() => (document.documentElement.dataset.intro = "play"));
  await expect(build).toBeHidden();
});

/*
 * Frontend audit, 10 December 2026: three defects, each pinned by a regression test.
 */

/**
 * True while any page content that scrolls over the pinned scene lies over the focused control
 * (at its centre or a corner). The content's own boxes count even where they are transparent:
 * the focus ring must never sit under the panels, the statement or the footer.
 */
async function coveredByContent(page: Page) {
  return page.evaluate(() => {
    const el = document.activeElement as HTMLElement;
    const scene = document.querySelector("section[aria-labelledby='landing-title']")!;
    const r = el.getBoundingClientRect();
    const points = [
      [r.left + r.width / 2, r.top + r.height / 2],
      [r.left + 1, r.top + 1],
      [r.right - 1, r.top + 1],
      [r.left + 1, r.bottom - 1],
      [r.right - 1, r.bottom - 1],
    ];
    // Hit-test every box, including those that take no clicks.
    const all = document.createElement("style");
    all.textContent = "* { pointer-events: auto !important; }";
    document.head.append(all);
    try {
      return points.some(([x, y]) => {
        if (x < 0 || y < 0 || x >= innerWidth || y >= innerHeight) return true;
        const stack = document.elementsFromPoint(x, y);
        const at = stack.findIndex((e) => e === el || el.contains(e));
        return at < 0 || stack.slice(0, at).some((e) => !scene.contains(e) && e.closest("[data-home]"));
      });
    } finally {
      all.remove();
    }
  });
}

test.describe("homepage audit fixes (10 December 2026)", () => {
  test("reduced motion: scrolling never changes the frame index and keeps hero final poster", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/");
    await hooked(page);
    const rest = await info(page);
    await toEnd(page);
    const end = await info(page);
    expect(end.composition.statement).toBeGreaterThan(0.95);
    expect(end.frameIndex).toBe(rest.frameIndex);
    expect(end.poster).toBe(true);
  });

  test("keyboard focus on the scene's controls is never hidden under the content scrolled over them", async ({ page }) => {
    await page.goto("/");
    await hooked(page);
    await page.evaluate(() => window.__apexHome!.skip());
    await sceneReady(page);
    const first = page.getByRole("navigation", { name: "Destinations" }).getByRole("link").first();
    const build = page.getByRole("button", { name: "Watch the full build" });
    const prompt = page.getByRole("link", { name: "Scroll to continue" });
    for (const end of [false, true]) {
      for (const [control, presses] of [[build, 1], [prompt, 2]] as const) {
        await first.focus();
        if (end) await toEnd(page);
        await expect.poll(() => page.evaluate(() => window.scrollY)).toBeGreaterThan(200);
        for (let n = 0; n < presses; n++) await page.keyboard.press("Shift+Tab");
        await expect(control).toBeFocused();
        await expect.poll(() => coveredByContent(page), { timeout: 5000 }).toBe(false);
      }
    }
  });

  test("a glide started just after a native scroll is not mistaken for another input and cancelled", async ({ page }) => {
    await page.goto("/");
    await hooked(page);
    await page.evaluate(() => window.__apexHome!.skip());
    const target = await page.evaluate(
      () => document.getElementById("destinations")!.getBoundingClientRect().top + window.scrollY,
    );
    for (let run = 0; run < 3; run++) {
      await page.evaluate(() => window.scrollTo(0, 0));
      await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(0);
      // A native scroll, then "Scroll to continue" glides in the same task, while that scroll's
      // event is still queued (as when focus has just scrolled the page natively).
      await page.evaluate(() => {
        window.scrollTo(0, 300);
        document.querySelector<HTMLAnchorElement>("[data-testid='home-prompt']")!.click();
      });
      await expect.poll(() => page.evaluate(() => Math.round(window.scrollY)), { timeout: 5000 }).toBe(Math.round(target));
    }
  });

  test("a scene that finishes loading after the visitor has left starts nothing on the hidden page", async ({ page }) => {
    await page.goto("/");
    await hooked(page);
    await page.getByRole("navigation", { name: "Destinations" }).getByRole("link", { name: "Trackside", exact: true }).click();
    await expect(page).toHaveURL(/\/trackside$/, { timeout: 15_000 });
    await page.goBack();
    await expect(page).toHaveURL(/\/$/);
    await hooked(page);
    expect((await info(page)).phase).toBe("settled");
    await expect.poll(async () => (await info(page)).ready).toBe(true);
  });
});
