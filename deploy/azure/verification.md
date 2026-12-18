# Avalon production-readiness verification

Backend branch feat/avalon-backend based on efc908a. The separate frontend branch (PR #17, head 92aca10) contains the coordinated public-origin implementation and approved motion patches. No merge or deployment has been performed.

## Configuration and integrity

- The original proxy requires loopback browser hostnames and TRACKSIDE_LOCAL_REAL_DATA=1. A public hostname therefore receives real_data_disabled before Python is called. The backend also uses that response for disabled real data or an incorrect shared key. Production startup now requires explicit real-data configuration, two independent keys, separate absolute input and writable storage paths, and bounded settings.
- TracingInsights now binds cached session files and lap payloads to the manifest hashes. Online recovery fetches an absent or mismatched member from a provider instead of accepting modified valid JSON as a fresh local snapshot. OpenF1 timing data is checked against its session index. The lower-priority provider can be reconsidered after a 15-minute cooldown. The privileged local storage owner is still trusted.
- Temporary processing failures remain retryable. Intrinsically unavailable quantities retain their evidence limitations. An interrupted comparison retry marks the old manifest damaged before replacing parts, and live previews take precedence. A failed retry cannot serve the old manifest with partially replaced data.
- Job execution has bounded admission, queue-inclusive deadlines, coalesced requests, cooperative cancellation and one acquisition operation at a time. Public cancellation and catalogue refresh are denied. A stuck worker triggers supervised single-process restart. The shared queue can still be contended, and a restart interrupts other jobs.
- Deployment uses a dedicated persistent mount, private service users and environment files, rate limits, HTTPS, HSTS, readiness monitoring and a rollback procedure. Generated artifacts are retired on startup by age, aggregate size or low disk space. Provider observations are retained and require capacity monitoring and operator archival. The live VM, DNS, certificate, filesystem and service configuration need verification before release.

## Austin 2018

The existing M08 evidence for United States 2018 shows eight divergent original FastF1 folds and zero divergent screened folds. Screened lengths span 5508.7 to 5508.8 m. Both front-row target laps have suspect positions. See the [M08 report](../../docs/research/m08/report.md).

A new offline Trackside comparison using a copy of the existing FastF1 input returned the following results. The source archive was already cached. No additional session was acquired.

| Diagnostic | Result |
| --- | --- |
| Research-tier reference | Rejected, 7952.4 m against median path 5476.1 m |
| Screened relaxed reference | 5508.8104 m against median path 5484.8 m |
| Calibration laps excluded | 43 |
| Comparison execution | 200.57 s, succeeded |
| Official classification | FastF1 classification with FIA verification unavailable |
| Lap-time delta A minus B | -61 ms |
| Alignment | Speed-scaled for both roles |
| Elapsed samples | 387 for A, 388 for B |
| Timing, elapsed, distance, reference, observations | All ready |
| Corner-time quantities | 24 exploratory, zero measured |

The position screen does not validate local time differences. Markers are unavailable. Speed-scaled stations and corner-time estimates retain their exploratory status. The equivalent TracingInsights Austin archive was absent locally and its geometry remains unverified. The offline diagnostic and result JSON are in outputs/tmp/avalon-austin-check.

## Initial verification before dependency remediation

- Full Python pytest run: 1447 passed, 2 failed, 16 skipped, 3 xfailed. The two failures expected the old relaxed-reference cache keys. The corrected regression tests assert the versioned cache keys and continued research-key stability.
- Trackside rerun: 358 passed, 1 failed. The remaining test's mocked processing callback left the newly required damage marker set. The corrected regression asserts that an interrupted retry is withheld and simulates the successful publication and marker reset. Final targeted rerun of the three corrected cases and production tests: 19 passed. The unchanged numerical tests passed in the complete run.
- Ruff passed. Python pip check passed. The final configuration check added enforcement of service-owned, private POSIX state directories. Its production test rerun returned 16 passed and 1 POSIX-only skip on Windows.
- Local production-build Next.js bridge against real FastAPI (cached data): catalogue 200, 33 sessions, cross-origin 403, direct missing-key 403, preparation and session 200, M09 200.
- Real production-origin Next.js against FastAPI production_app: readiness, public catalogue, preparation and cached session all 200. Foreign origin, public refresh/cancellation and direct proxy-key-only admin requests returned 403. Oversized body returned 413. This used loopback with the expected reverse-proxy headers, not a live HTTPS certificate.
- Python CI installs the Trackside extra and checks direct imports before collection. Web CI runs unit tests, smoke, site integration and all Trackside Playwright specs, including the production-origin spec from the frontend branch. Workflows have not run on GitHub.

## Performance

Codex profiled a base and candidate production build, isolated from the active frontend checkout. Chrome 159 at 1366 x 768, real Radeon 610M GPU and 4x CDP CPU throttling. The initial profile identified forced style calculation in the scroll callback: reading scrollY after GSAP wrote styles. Codex proposed a native scroll-timeline progress bar with a JavaScript fallback. The implementer adopted the patch and independently reproduced the improvement over interleaved repeated trials.

The following medians use the second experiment, which compared the original base to the integrated frontend candidate. Three repetitions of each build. The complete method and ranges are in engineering/audits/2026-12-17-web-production-readiness.md on the frontend branch.

| Interaction metric | Baseline | Candidate |
| --- | ---: | ---: |
| Scroll forced style/layout in long animation frames | 1414 ms | 16 ms |
| Scroll frames over 25 ms | 49.2% | 39.0% |
| Transition frames over 25 ms | 36.6% | 14.1% |

In the first repeated experiment the motion changes reduced forced style/layout from 530 to 87 ms. The scroll-timeline patch reduced the remainder to 2 ms. No page errors occurred across the profiling runs. The initial single-pair intro and gallery improvements and apparent transition regression did not reproduce. Telemetry and gallery improvements were inconclusive. The paths exercised 2D canvas and video. WebGL-only paths, long-duration memory retention and real-network behaviour remain unverified. The bitmap cache estimate reached 253 MiB in the initial profile.

The frontend audit records 418 unit passes and 2 skips, clean lint and type checks, successful production build, no accessibility violations in 42 page views, plus Playwright 507 passed, 1 failed, 20 skipped in the deployed configuration. The lab run recorded 569 passed, 1 failed, 26 skipped. The intermittent failures passed isolated reruns. The branch retains the approved experience and motion assets. The native scroll patch has a JavaScript fallback.

## Dependency and credential audit (18 December 2026)

- npm production-lock audit returned zero known advisories at the time of the check.
- The earlier installed Python runtime closure contained 50 distributions. pip-audit flagged filelock 3.32.7 with 40 advisories. All 40 identifiers and affected ranges were confirmed against the GitHub Advisory Database. Its 51 filelock records included 40 whose ranges covered 3.32.7. None covered the selected 4.6.2 release. The owner authorized the major-version constraint change. The private POSIX directory guard remains in place.
- The [production dependency lock](../../requirements/production-linux-py313.txt) contains 51 distributions, including the existing scientific versions and pinned setuptools for the editable build. A fresh Windows Python 3.13 environment installed the hash-checked wheels, and its resolved versions matched every Linux lock pin. pip check and imports passed. The final pip-audit run returned zero known vulnerabilities. The [dependency record](../../requirements/README.md) includes the advisory sources and reproducible lock instructions.
- A targeted tracked-file scan for common credential/key formats and raw-cache extensions returned no matches. This does not attest to all possible secrets or historical Git objects. Production credentials belong in root-only environment files and are never bundled into Next.js.
- The full runtime graph is hash-locked for Python 3.13 on x86-64 Linux. The deployment operator must still record the installed environment and audit on the VM before enabling public service. Provider redistribution rights, imagery rights and actual Azure capacity remain owner decisions.

## Frontend integration

The nginx HSTS header, canonical Host and forwarded HTTPS headers, credential stripping and 16 KiB cap match PR #17's proxy. The public origin and loopback URL are explicit. The satellite registration directory and layout registry are optional absolute paths in web.env.example. Both remain unset until the files and rights are verified. The backend admin key is never provided to the web service.

Playwright collection against the unchanged frontend head selected 164 Trackside tests across six specs using the workflow's trackside glob. The production-origin tests are included on desktop and mobile. The lab-build refusal test is expected to skip in site-only CI. The backend PR originates from efc908a, which predates the production-origin spec and the frontend's entrance-test fixes. Merge and validate PR #17 first, then validate the combined backend PR checks on the updated main branch before merging the backend. Both PRs must be integrated before deployment.

## Final local regression and integration, 18 December 2026

The complete suite ran in a fresh CPython 3.13.17 Windows environment with the
51 production pins from the hash-checked lock and the development extra.
All installed production versions matched the lock, pip check passed, and
FastAPI, FastF1 and filelock imported successfully. Numerical thread counts
matched the service environment. Ruff passed. The complete
`python -m pytest -q` suite finished in 734.65 seconds with 1,451 passed,
17 skipped, 3 expected failures and zero unexpected failures. The Windows-only
run skips the POSIX permission test, which Linux CI exercises. There were
444 warnings, principally dependency and pandas deprecation warnings.

The real production-mode Next.js and FastAPI integration ran again with filelock
4.6.2. Readiness, catalogue, cached session preparation and session retrieval
returned 200. Foreign origin, unauthenticated direct API access and public or
proxy-key-only administrative requests returned 403. The oversized request
returned 413. No new provider session was acquired.

The independent local integration reviewer checked the lock, verified the
frontend coordination settings, and identified the need for fail-fast staging
symlink activation and stopping catalogue refresh during maintenance. The
runbook now includes those corrections. The additional external AI review
was blocked by automatic approval review because the command would transmit
private source and configuration. The earlier backend review and local
integration review remain the available independent evidence.

The local production lock SHA-256 is
`c4d9340731c9a89ffae89aad75d078c4bab62d05fe78255b0097d7aa1c664d0a`
(the Windows checkout bytes). Git may normalize line endings on checkout.
GitHub CI results are checked against the published commit after opening the PR.

Raw profile evidence, test logs and diagnostic results are under outputs/tmp in the original checkout. The backend did not edit web/.
