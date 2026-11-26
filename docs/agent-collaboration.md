# Claude × Codex engineering protocol

**Status:** permanent project protocol, established 26 Nov 2026 (owner authorization of the M05 scientific-integrity correction).

**Summary in `CLAUDE.md`:** section "Claude × Codex collaboration". **Decision record:** [decision log](decision-log.md#claude--codex-engineering-protocol-26-november-2026).

**Purpose.** Every substantial engineering or scientific change in Project APEX is implemented by one agent and checked by another, independent one. The aim is to find defects before publication, not to produce agreement.

## 1. Authority and roles

The hierarchy of authority is unchanged by this protocol.

| Role | Who | Responsibilities | Limits |
|---|---|---|---|
| Final authority | Project owner | Research scope, major methodological changes, Git commits and pushes, merges, publication | — |
| Research direction | ChatGPT | Methodology review, milestones, GitHub publication recommendations | Recommends; the owner decides |
| Lead engineer and integration coordinator | Claude Code | Plans, implements, tests, runs the analyses, decides routine engineering questions, integrates review findings, writes the consolidated report | No commit, push, merge or publication without explicit owner approval |
| Independent reviewer | OpenAI Codex, through the installed Codex plugin | Reviews plans, code, numerics, statistics, interpretation and documentation; reproduces claims from the repository | Read-only by default; never commits, pushes or publishes; its approval is **not** owner approval |

Claude remains the coordinator. Codex's findings are evidence for Claude to evaluate, not instructions that bypass it or the owner.

## 2. Direct delegation through the plugin

**Plugin:** `openai-codex/codex`. The companion script is `codex-companion.mjs` in the plugin's `scripts/` folder; Claude finds its path with `/codex:setup`, which also checks installation and login.

| Need | Command (run by Claude) | Notes |
|---|---|---|
| Readiness | `node codex-companion.mjs setup --json` | Reports CLI, login and review-gate state |
| Independent task (plan, audit, numerical check) | `node codex-companion.mjs task --background --effort high "<prompt>"` | **Read-only sandbox** unless `--write` is passed. Claude never passes `--write` for reviews |
| Code review of the working tree or branch | `node codex-companion.mjs review --background` / `adversarial-review` | Uses the same read-only sandbox |
| Progress / result | `status <job>` · `result <job>` | Job records are kept in the plugin data folder, keyed by workspace |

**Every delegated prompt states:**
- the repository, branch and HEAD;
- the files in scope;
- that the work is read-only;
- what Codex must do (reproduce, challenge, find counterexamples);
- the required output: numbered findings, each with evidence (file:line, command or calculation), a classification (§4) and a severity (blocking / important / minor), plus an overall verdict.

The prompt must ask Codex to challenge the work, not to approve it.

## 3. When independent review is required

| Stage | Required for | What Codex reviews |
|---|---|---|
| **Plan** | Any substantial change: new analytical methods, changed rules or thresholds, anything that changes a published result, data-handling changes | The plan, against the code and data, before implementation |
| **Implementation** | The same changes, after implementation and tests | The diff: correctness, edge cases, secondary effects, regression tests |
| **Numerical and statistical** | Any new statistic, test, bound or inference | Assumptions, arithmetic, reproduction of the key numbers |
| **Interpretation and documentation** | Before handing results to the owner | Claims against the regenerated tables; captions; consistency across README, report, decision log and `CLAUDE.md` |

Routine work does not need delegation: small refactors, wording fixes, test additions without behavioural change, and reruns of existing scripts.

## 4. Classifying findings

| Class | Meaning | Handling |
|---|---|---|
| **Verified implementation defect** | Reproduced: code does not do what its definition says | Fixed by Claude, test-first (§6) |
| **Methodological concern** | The code does what it says, but the method or inference is questionable | Claude evaluates it with reasoning, counterexamples or sensitivity analysis. It is corrected, bounded or documented as a limitation |
| **Documentation or interpretation** | The text claims more, or something different, than the evidence shows | Wording corrected against the regenerated results |
| **Disagreement** | Claude and Codex reach different conclusions after examining the evidence | Escalated (§7); never resolved by assertion |

A passing test suite is not evidence of scientific accuracy, and an automatic Codex "approval" is not evidence that no defect remains.

## 5. Evidence requirements

- **Reproducible:** every claim (by either agent) names its source: file and line, command, table, or calculation. Numbers are recomputed from the repository or the cached development data, not quoted from memory or from a summary.
- **Original first:** before a correction, the original behaviour is recorded and the defect reproduced with a minimal example.
- **Original versus corrected:** every correction that changes results reports both values and attributes each change to its cause.
- **No manufactured evidence:** a missing record is reported as missing.

## 6. Correction workflow (per verified defect)

1. Record the original behaviour.
2. Build a minimal reproduction.
3. Add a regression test that fails on the original code.
4. Implement the smallest defensible correction.
5. Run the targeted tests, then the full suite (`python -m pytest -q`, `python -m ruff check .`).
6. Compare results with the original implementation, including secondary effects.
7. Request independent Codex review.

Never weaken a test to obtain a pass. Never tune a correction to preserve a preferred result.

## 7. Bounded cycles and escalation

- **At most three substantive review-and-correction cycles per assignment** (normally: plan, implementation and results, final documentation). A further cycle needs a specific unresolved, blocking finding and is stated in the report.
- **No unbounded loops.** No repeated reviews of unchanged work, no repeated expensive experiments, and long analyses are not re-run without cause.
- **Disagreements** that remain after the cycles are reported to the owner with:
  - the issue;
  - each agent's reasoning;
  - the supporting calculations or tests;
  - the remaining uncertainty;
  - the consequence for published claims.

  The affected claim is reported as **unresolved** until the owner decides.

## 8. Protection of prior research and data

- **Published research is a historical record.** It is never silently overwritten. Corrections are dated and stored beside the original:
  - an archive of the superseded results and figures;
  - a dated correction record;
  - dated amendments appended to a pre-specified protocol, whose original text stays verbatim.
- **Dataset separation.** Both agents are bound by the validation-data rules in `CLAUDE.md` and `docs/m02-validation-protocol.md`:
  - reserved validation sessions (Monza, Hungaroring, Spa) and sealed-test sessions (Monaco, Interlagos) are not downloaded or opened until the owner approves a frozen protocol;
  - new development sessions need a documented need and owner approval.
- **Raw observations are read-only.** Caches, raw telemetry, credentials, private FIA transcriptions, virtual environments and regenerable intermediates are never committed.

## 9. GitHub permission boundaries

- **Codex** works read-only and never runs Git write operations.
- **Claude** may inspect history, create a local branch and edit files within an authorized assignment.
- **Owner approval is required** for every commit, push, merge, pull request and publication, as is any access to sensitive credentials. Force-pushes, destructive resets or cleans and history rewrites are never performed.
- **A successful automatic review is not permission.** Neither a Codex "ALLOW" nor a passing test run authorizes any Git operation.

## 10. Automatic review gate

The plugin offers a **stop-time review gate**: when enabled, every time Claude finishes a turn, a Codex task reviews that turn's edits and can block the stop.

**What was verified (26 Nov 2026, plugin 1.0.6):**
- **Sandbox:** the gate runs a Codex `task` without `--write`, so it is **read-only** and cannot change files or Git state.
- **Scope:** the setting is stored per workspace (plugin state keyed by a hash of the repository path), so enabling it here does not change other projects.
- **Time limit:** each gate review stops after 15 minutes.
- **No cycle limit:** the Stop hook does **not** check Claude Code's `stop_hook_active` flag. A blocking verdict can therefore trigger a new full review at every subsequent stop, with no cycle limit. Every turn that edits files also costs a full Codex review.

**Decision:** the gate is **left disabled**. That last point conflicts with §7 (bounded cycles, controlled token use). Independent review is instead run explicitly at the stages in §3, which gives the same independence with a fixed number of cycles.

**Project-specific configuration, if the owner wants it:** `/codex:setup --enable-review-gate`, run in this repository. It is workspace-scoped, so no global settings change. Disable it with `/codex:setup --disable-review-gate`. If a future plugin version honours `stop_hook_active` or adds a cycle limit, this decision should be revisited.

## 11. Consolidated final report

At the end of an assignment Claude gives the owner one report with:

| Section | Contents |
|---|---|
| A. Integration and governance | Protocol, plugin and review-gate status, permission boundaries kept |
| B. Engineering or scientific correction | Each finding's status, reproduced evidence, code changes and regression tests, original against corrected results |
| C. Research conclusions | Findings that survived, changed, were withdrawn, or remain unresolved, and the implications |
| D. Independent review | Original Codex findings, Claude's responses, final Codex review, outstanding disagreements |
| E. Verification | Pytest (passed / failed / skipped), Ruff, numerical and sensitivity checks, figure and link integrity, reproducibility limits |
| F. GitHub readiness | Branch, HEAD, changed files, working-tree state, confirmation of no unauthorized Git operations, a recommended commit and publication plan |
| G. Owner decisions | Only the decisions that need explicit approval |

## 12. Record

**First independent audit (26 Nov 2026).**
- Job `task-mwxa8ai7-cmwox7`, Codex session `01a216f0-e7f3-73a1-a4f0-375baee95313`.
- A read-only audit of M05 at commit `2464abc`, with seven findings (F1–F7).
- It led to the M05 scientific-integrity correction: [correction record](research/m05/correction-2026-11-26.md).

**Review cycles of that correction.**
- Plan, implementation and final review: three cycles.
- One bounded verification of two reopened fixes.
- **One closure review** (`task-mwxrmnpe-ifxukz`, "CLOSURE: VERIFIED"):
  - It covered only the three edge-case fixes made after the bounded verification.
  - The owner authorized it explicitly as an exception to §7.
  - Codex had to show, for each fix, that the regression test fails under the old rule. It also had to replay the published tables read-only.
