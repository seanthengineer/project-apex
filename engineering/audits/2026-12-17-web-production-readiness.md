# Website production-readiness audit, 17 December 2026

[Project APEX](../../README.md) · [Engineering index](../README.md) · [Testing](../testing.md)

A dated verification record for branch `feat/avalon-frontend`, base `efc908a`. It covers the frontend performance measurements and the browser-test stability observed before integration. It is a record of these runs on one machine, not a general performance claim.

## Performance method

Production builds, built without the prototype lab, were measured in isolated trees:

| Build | Contents |
|---|---|
| A | `efc908a` |
| B | A plus the homepage, gallery and Trackside transition motion refinements (commit `a826316`) |
| C | B plus the native scroll-timeline reading progress bar (commit `3e3272a`) |
| D | The branch head, which is B and C plus the production-readiness commits |

Measurement conditions:

- Headless Chrome, 1366 x 768 viewport, device scale 1.
- 4x CPU throttling through the Chrome DevTools Protocol; AMD Radeon 610M.
- Five scripted scenarios:
  - homepage intro to its settled state;
  - homepage wheel scroll, 26 steps down and 12 up;
  - the Trackside flag transition from the homepage;
  - telemetry chart hover and scroll;
  - Research Lab gallery wheel.
- Metrics: frame intervals from `requestAnimationFrame`, and long animation frames with their forced style and layout time.
- Three repetitions per build, interleaved (A, B, C, A, B, C, ...) so that machine drift affects every build alike. Values are medians, with the minimum and maximum in brackets.
- Experiment 1 compared A, B and C. Experiment 2, later and on a busier machine, compared A and D. Absolute values differ between experiments; compare builds within one experiment only.

## Results that reproduced

A result is reported only if the ranges did not overlap and the direction was the same in both experiments.

| Scenario and metric | Exp. 1 A | Exp. 1 B | Exp. 1 C | Exp. 2 A | Exp. 2 D |
| --- | --- | --- | --- | --- | --- |
| Scroll: forced style and layout in long animation frames (ms) | 530 [446-2625] | 87 [66-469] | 2 [0-2] | 1414 [882-2538] | 16 [2-18] |
| Scroll: frames longer than 25 ms (%) | 49.5 [48.9-49.7] | 39.8 [39.2-42.6] | 39.5 [38.6-43.4] | 49.2 [45.4-50.9] | 39.0 [36.6-39.5] |
| Transition: frames longer than 25 ms (%) | 38.2 [26.0-42.2] | 14.6 [11.4-19.8] | 11.8 [8.9-20.1] | 36.6 [28.4-58.6] | 14.1 [10.9-20.9] |

- **The motion refinements (A to B)** account for the fall in slow frames while scrolling and during the transition.
- **The scroll-timeline progress bar (B to C)** removes the forced layout that remained while scrolling: the old painter read the scroll position after GSAP had written styles. It does not change the frame figures on its own.

## Results that did not reproduce

The following are not claimed:

- **p95 frame interval:**
  - Scroll: 66.7 to 50.1 ms in experiment 1, 116.5 to 116.6 ms in experiment 2.
  - Transition: the ranges overlapped in both experiments.
  - Intro: worse in experiment 1 (33.4 to 50.1 ms) and better in experiment 2 (99.9 to 66.8 ms).
- **An earlier single paired profile** reported three things, and none was reproduced:
  - a transition regression (p95 150 to 266.6 ms); A alone spanned 66.8 to 199.8 ms in experiment 1, and the transition's share of slow frames fell in both experiments;
  - an intro improvement (250 to 100 ms);
  - a gallery improvement (150 to 67 ms).
- **Telemetry and gallery:** no consistent change.

No page errors occurred in any of the 63 measurements.

## Verification at the branch head

- **Unit tests (Vitest):** 418 passed, 2 skipped. Lint, type checking, Ruff and the production build pass.
- **Playwright, lab build** (every spec, desktop and mobile): 569 passed, 1 failed, 26 skipped.
- **Playwright, site-only build** (the deployed configuration): 507 passed, 1 failed, 20 skipped.
  - This includes the Trackside specs and the production-origin spec. The production-origin spec starts the real build behind a fake loopback backend.
- **Accessibility:** axe-core 4.10.3 with the WCAG 2.0 and 2.1 A and AA rules and the WCAG 2.2 AA rules, 14 routes at 390, 820 and 1440 px (42 page views):
  - no violations;
  - no horizontal overflow, broken images or hydration errors.

## Intermittent browser-test failures

These failures appeared in parallel two-worker runs and passed when rerun in isolation. They are recorded as observed. Their assertions are unchanged.

| Test | Project | Observed | In isolation |
|---|---|---|---|
| `web/tests/research-lab.spec.ts:315`, resizing keeps the chapter in view | desktop | Failed in two lab-build runs and one site-only run; a known load-sensitive test | Passed every rerun |
| `web/tests/research-chapters.spec.ts:788`, M04 prints the recorded values and the scenes in order | mobile | Failed once: `SyntaxError: Unterminated string in JSON at position 917504`, a truncated read | Passed 28 of 28 reruns, M03 to M09 |
| `web/tests/trackside-entrance.spec.ts:16`, direct and stale arrivals leave the entrance overlay hidden | desktop | Failed once: the telemetry chart was not visible within 5 s | Passed 40 of 40 entrance runs |
| `web/tests/home.spec.ts:434`, a glide started just after a native scroll is not cancelled | desktop and mobile | Failed once in one run, 10 px and 3 px short | Passed in every later run |

**Entrance specs under stress.** With four workers they time out on navigation (25 to 44 s) on both `efc908a` (7 of 40) and the branch head (3 of 40). The `efc908a` count also includes the outdated URL pattern described below. The cause is load sensitivity, not a regression.

## Failures at the base, fixed on the branch

- **Homepage footer centring:** the attribution line was 105 px off centre on desktop (`web/tests/home.spec.ts:257`).
- **Trackside entrance URL pattern:** the tests expected a bare `/trackside` path after the URL had gained the selection query.
- **Hydration on 404 pages:** React error #418 on not-found addresses under `/research`.
- **M01 at tablet widths:** horizontal overflow of up to 18 px between 761 and 900 px.
