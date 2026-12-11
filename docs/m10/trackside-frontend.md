# Trackside frontend handover

## Checkpoint

- Frontend `feat/trackside-frontend` continues the frontend Task 7 checkpoint `9088b19`. The branch already contains backend `f187dda`, which also remains checked out in `outputs/tmp/trackside-backend`.
- The owner’s 24-section brief and composition correction were recovered from the original planning conversation. The tracked plan and local Superpowers ledger record the implementation decisions. [Frontend plan](trackside-frontend-plan.md) · [Approved composition](../../design-references/m10/05_Trackside_Workstation_Reference.png)
- The pending Task 7 specialist review was dispatched again. The React reviewer, frontend engineer and validation specialist reached the provider usage limit. The lead resumed in the existing worktree. Independent review remains due.

## Local startup

1. Use the [backend handover](trackside-backend-handover.md#setup) to start FastAPI from the backend worktree on `127.0.0.1:8765`. Point it at the existing raw input and FIA paths plus the private prepared store. Set `TRACKSIDE_ALLOW_ACQUISITION=0` for cached integration. For Canada 2025, use the acquisition cache at `outputs/tmp/trackside-runtime/fastf1/cache` if that is where the session was prepared.
2. Set `TRACKSIDE_BACKEND_URL=http://127.0.0.1:8765`, `TRACKSIDE_LOCAL_REAL_DATA=1` and the same private `TRACKSIDE_ACCESS_KEY` in the Next.js process. From the frontend `web/` directory, run `npm.cmd run dev -- --hostname 127.0.0.1` and open `/trackside`. For a production preview, run `npm.cmd run build` and then `npm.cmd run start -- --hostname 127.0.0.1`.
3. To develop without the backend, start or build Next.js with `NEXT_PUBLIC_TRACKSIDE_FIXTURE=1`. The committed synthetic fixture is labelled in the UI. Leave that variable unset for authentic integration.

Use the current frontend tip as the review checkout. The working backend, contract and proxy are already ancestors of this branch. Keep changes to `src/apex/trackside/`, `contracts/trackside/` and the API bridge in the backend worktree. Trackside components, styles and tests live in the frontend checkout, with one hand-off change in `web/components/home/Destinations.tsx`. [Ownership and routes](trackside-contract.md)

## Implementation

- One store joins timing, reference, elapsed, distance and observations to the active comparison. The main chart can render elapsed telemetry while distance is pending. The circuit, telemetry and status labels use the shared replay clock. A driver finishes at their recorded lap duration. A finished marker stays on the reference line only with supported finish-line position.
- The inspector displays backend quantities and A-minus-B records. Find Out More opens the region chart and phase observations, downstream samples and ranges, evidence, uncertainty and provenance. Return to Circuit restores focus without resetting the comparison, zone or cursor. Unavailable and within-resolution values remain explicit. Corner-time allocation is unavailable.
- The home hand-off stores a one-use viewport rectangle for the silver Hungaroring object. Trackside carries that object through a short GSAP entrance. The analytical circuit draws from its own backend reference. Reduced motion shows the settled states and navigation disposes the timelines.
- Constructor logos use uniform plates where a registered asset is permitted. The session car number uses the approved typographic treatment because official driver-number artwork has no verified reuse permission in the registry. [Identity provenance](trackside-identity-provenance.md)

## Private evidence

Production browser captures belong under `outputs/generated/trackside/owner-review/`. The validation harness and machine results stay under the ignored `outputs/tmp/trackside-frontend-validation/`. The original research, proxy boundary and A1 redistribution restriction apply to the data and the authentic screenshots. [Release blockers](release-blockers.md)
