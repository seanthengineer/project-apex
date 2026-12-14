# Trackside frontend handover

## Checkpoint

The [11 December exploratory correction](trackside-exploratory-correction.md) supersedes the initial access, analysis and availability policy described below. Its review record identifies the current code and private screenshots.

- Frontend `feat/trackside-frontend` continues the frontend Task 7 checkpoint `9088b19` and the implementation checkpoint `8e88903`. The backend worktree at `outputs/tmp/trackside-backend` extends baseline `f187dda` with loopback-origin fix `34b4587` and Windows fingerprint fix `a214a67`. The frontend branch incorporates those commits as `2cdde87` and `9dcac59`.
- The owner’s 24-section brief and composition correction were recovered from the original planning conversation. The tracked plan and local Superpowers ledger record the implementation decisions. [Frontend plan](trackside-frontend-plan.md) · [Approved composition](../../design-references/m10/05_Trackside_Workstation_Reference.png)
- The pending Task 7 specialist review was dispatched again. The React reviewer, frontend engineer and validation specialist reached the provider usage limit. The lead resumed in the existing worktree. Independent review remains due.

## Local startup

1. Use the [backend handover](trackside-backend-handover.md#setup) to start FastAPI from the backend worktree on `127.0.0.1:8765`. Point it at the existing raw input and FIA paths plus the private prepared store. Enable authorised missing-session acquisition with `TRACKSIDE_ALLOW_ACQUISITION=1`, or set `0` for deterministic cached integration. Reuse the acquisition cache at `outputs/tmp/trackside-runtime/fastf1/cache`.
2. Set `TRACKSIDE_BACKEND_URL=http://127.0.0.1:8765`, `TRACKSIDE_LOCAL_REAL_DATA=1` and the same private `TRACKSIDE_ACCESS_KEY` in the Next.js process. From the frontend `web/` directory, run `npm.cmd run dev -- --hostname 127.0.0.1` and open `/trackside`. For a production preview, run `npm.cmd run build` and then `npm.cmd run start -- --hostname 127.0.0.1`.
3. To develop without the backend, start or build Next.js with `NEXT_PUBLIC_TRACKSIDE_FIXTURE=1`. The committed synthetic fixture is labelled in the UI. Leave that variable unset for authentic integration.

Use the current frontend tip as the review checkout. It contains the working backend, v1 contract and loopback proxy fix. Keep ownership of `src/apex/trackside/`, `contracts/trackside/` and the API bridge in the backend worktree. Trackside components, styles and tests live in the frontend checkout, with one hand-off change in `web/components/home/Destinations.tsx`. [Ownership and routes](trackside-contract.md)

## Implementation

- One store joins timing, reference, elapsed, distance and observations to the active comparison. The main chart can render elapsed telemetry while distance is pending. The circuit, telemetry and status labels use the shared replay clock. A driver finishes at their recorded lap duration. A finished marker stays on the reference line only with supported finish-line position.
- The inspector displays backend quantities and A-minus-B records. Find Out More opens the region chart, phase observations, downstream samples and ranges, evidence, uncertainty and provenance. Return to Circuit restores focus without resetting the comparison, zone or cursor. Exploratory zone durations identify their calculation basis. Unavailable and within-resolution values remain explicit.
- The home hand-off stores a one-use viewport rectangle for the silver Hungaroring object. Trackside carries that object through a short GSAP entrance. The analytical circuit draws from its own backend reference. Reduced motion shows the settled states and navigation disposes the timelines.
- Constructor logos use uniform plates where a registered asset is permitted. The session car number uses the approved typographic treatment because official driver-number artwork has no verified reuse permission in the registry. [Identity provenance](trackside-identity-provenance.md)

## Private evidence

Production browser captures belong under `outputs/generated/trackside/owner-review/`. The validation harness and machine results stay under the ignored `outputs/tmp/trackside-frontend-validation/`. The original research, proxy boundary and A1 redistribution restriction apply to the data and the authentic screenshots. [Release blockers](release-blockers.md)

- Canada 2025 qualifying Official Battles A, B and C and an eligible free pair all rendered through the real Next.js proxy and FastAPI service. Lap and sector times, the signed lap difference, 20 displayed zone values and 8 downstream values per comparison matched the API. The backend retained the Limited evidence state and provider timing provenance.
- Battle C exercised the HTTP 202 path and returned the final 200 package after processing. All four prepared comparisons returned 200 on the final run. Observed comparison GETs were 26 to 124 ms on loopback.
- The Canada replay showed missing position coverage before Verstappen’s recorded finish and Finished at the recorded duration. Desktop and mobile axe scans found zero WCAG violations on the workstation and in technical detail. The 1440 × 900 preview showed zero requested animation frames over a 600 ms paused sample after settling.
- Five viewports rendered without horizontal overflow or overlapping circuit labels in the captured Canada state. The 1440 × 900 circuit well measured 312 px high. The first telemetry plot began at approximately 847 px, down from 1,055 px at the interrupted checkpoint.
- The proxy returned 403 to a foreign origin and FastAPI returned 403 without the private key. Legitimate browser-origin POSTs passed, and the active key was absent from the production JavaScript chunks.
- The Python regression run reported 1,106 passed, 12 fixture-dependent skips, 3 expected failures and one Windows fingerprint failure. The failure was fixed in the backend worktree and all 17 Trackside tests then passed together. The existing independent legacy-fixture evidence remains in the [backend handover](trackside-backend-handover.md#baseline-test-reconciliation). No scientific-method changes were made.
- Frontend lint, type checking, 264 unit tests, Lab and site-only builds, and Python Ruff passed. The initial full Lab browser run recorded 524 passes, 12 skips and 18 failures. The 15 Trackside failures passed on the site-only run after fixes. Its two failures were the Back-navigation overlay assertions, corrected to check that the retained route is hidden and that its animation state is cleared. The final focused rerun recorded 18 passes and two project-specific skips. The three homepage/Research failures from the full Lab run passed across the site-only and focused reruns. The full Lab suite was not repeated after the fixes.

The private folder includes desktop and mobile analytical workstation and technical detail captures, plus three additional sizes. The machine evidence includes `production-progressive-report.json`, `production-live-report.json`, `lab-verified-results.json`, `site-verified-results.json`, `site-review-results.json` and `python-regression.xml`.
