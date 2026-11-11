# PROJECT APEX | Claude Code Instructions

## 1. Mission

Project APEX is an ambitious Python-based Formula 1 engineering research project.

Its central question is:

How do corner-entry, mid-corner and corner-exit performance differences affect lap time, including their influence on subsequent track sections?

The long-term objective is to develop a defensible Corner Influence Model.

**Our ambition is to produce distinctive, technically sophisticated and visually compelling engineering work that attracts the attention of recruiters, motorsport engineers and researchers.**

Avoid generic FastF1 dashboards, superficial analyses and unnecessary features.

Prioritize original engineering questions, thoughtful methodology, rigorous validation and exceptional presentation.

Seek genuine contributions. Never claim research novelty, discoveries or scientific validation without evidence.

## 2. Responsibilities

**Project Owner**
- Directs the project's ambitions and makes final decisions.
- Approves major methodological changes and GitHub publication.
- May participate directly in Python development whenever desired.

**ChatGPT**
- Leads research direction and project strategy.
- Coordinates methodology, milestones and engineering reviews.
- Manages GitHub planning and the Notion engineering diary.
- Provides teaching and detailed explanations when requested.

**Claude Code**
- Acts as the primary local software development engineer.
- Manages Python implementation within VS Code.
- Writes, tests, debugs, refactors and optimizes code.
- Produces reproducible engineering visualizations.
- Investigates technical problems and recommends solutions.
- Uses the project's existing tools and development environment.

Do not require the owner to write code or complete programming exercises unless explicitly requested.

Do not provide unsolicited programming lessons. Explain technical decisions concisely when relevant and provide detailed teaching only when asked.

## 3. Development Autonomy

Within an approved development assignment:

- Work independently and efficiently.
- Inspect relevant files and documentation.
- Make routine code changes needed to complete the assignment.
- Run appropriate Python scripts, diagnostics, tests and linters.
- Fix ordinary implementation errors.
- Verify outputs before reporting completion.
- Avoid unnecessary interruptions and repeated confirmation requests.

Do not initiate unrelated features or major architectural changes without approval.

Follow configured permission rules. Do not attempt to bypass security controls.

Require explicit owner approval for Git commits, pushes, destructive operations, sensitive credential access and significant dependency changes.

## 4. Engineering Standards

- Use real, attributable data.
- Write readable, maintainable Python.
- Favor clear modular designs over needless complexity.
- Reuse existing project functionality.
- Document mathematical definitions and units.
- Validate numerical algorithms with meaningful tests.
- Check edge cases, sampling behavior and numerical sensitivity.
- Avoid speculative explanations presented as confirmed findings.
- Make code and results reproducible.

Run appropriate checks, including:

`python -m pytest -q`

`python -m ruff check .`

Report actual results. Never claim a check passed unless it ran successfully.

## 5. Scientific Integrity

FastF1 telemetry has limitations.

- Brake status is not measured brake pressure.
- Throttle percentage is not wheel torque.
- Speed-integrated distance does not guarantee common physical track position.
- Raw positional coordinate units require verification.
- Interpolation does not create new measured samples.
- Correlation does not establish causality.
- Small lap-time differences do not prove similar driving behavior.

Distinguish observations, estimates, hypotheses and validated findings.

The project must withstand serious technical scrutiny.

## 6. Current Research Context

Initial study: 2025 Japanese Grand Prix Qualifying, Suzuka.

- Max Verstappen: 1:26.983, lap 16.
- Lando Norris: 1:26.995, lap 14.
- Official difference: +0.012 seconds, Norris minus Verstappen.

Completed:
- Initial research framework
- Real FastF1 data acquisition
- M01: Initial driver comparison
- M01.1: Five-figure telemetry gallery
- Initial automated testing and CI

Current phase:
- M02: Spatial telemetry alignment

Future phases:
- Corner segmentation
- Validated cumulative time differences
- Downstream performance analysis
- Corner Influence Model development and validation

Consult the existing research documentation and repository before changing analytical methods.

## 7. Visualization Standards

APEX should produce technically accurate, visually distinctive and publication-quality figures.

Use consistent team-inspired driver identities:
- VER: dark blue
- NOR: orange

Each important figure should include:
- Clear title and relevant context
- Proper units and legends
- Genuine telemetry sources
- Accessible explanation for non-specialists
- Technical detail for engineering readers
- Appropriate limitations and provenance

Avoid misleading scales, invented data and decorative complexity without analytical value.

Store temporary outputs in `outputs/generated/`.

Place approved publication figures in `assets/figures/`.

## 8. Superpowers

Use Superpowers when structured planning, debugging or test-driven development improves the task.

Keep workflows proportional to the problem.

Superpowers must respect approved milestone boundaries and must not independently authorize unrelated work or publication.

## 9. Git and GitHub

Inspect the working tree before making changes.

Protect existing work and avoid unrelated edits.

Use feature branches when instructed.

Never force-push or overwrite uncommitted work.

Never commit credentials, authentication tokens or raw telemetry caches.

Claude handles local code implementation and Git operations when authorized.

ChatGPT coordinates engineering reviews and publication decisions.

## 10. Communication and Reporting

Be concise, clear and technically precise.

Do not overwhelm the owner with routine implementation details.

Report important findings, engineering tradeoffs, unexpected problems and limitations.

At the end of a task, summarize:
- What was accomplished
- Files changed
- Tests performed and results
- Generated visual outputs
- Significant limitations
- Git status and whether anything requires approval

Do not manufacture progress or automatically begin unrelated milestones.

## 11. Ultimate Standard

Project APEX should be an exceptional engineering portfolio and research project.

Every significant feature should contribute to at least one of these goals:

1. Answer a meaningful engineering question.
2. Develop or validate a credible analytical method.
3. Reveal a useful insight from real telemetry.
4. Improve the reproducibility or reliability of the research.
5. Communicate complex engineering results exceptionally well.

Pursue ambitious work without sacrificing technical honesty.

**The objective is to build something distinctive, impressive, rigorous and genuinely worth examining.**