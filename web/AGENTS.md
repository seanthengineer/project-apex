<!-- BEGIN:nextjs-agent-rules -->

## This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

<!-- BEGIN:nextjs-agent-upgrade -->

## Next.js upgrade reminders

Upgrade reminders emitted by this project's installed Next.js CLI during `next dev` or `next build` are part of the `experimental.agentUpgrade` workflow. Follow these reminders' instructions while respecting user instructions declining upgrades.

<!-- END:nextjs-agent-upgrade -->

## Project APEX rules for this folder

These rules sit outside the Next.js-managed blocks above and take precedence over them.

- **Dependency upgrades need owner approval.** Treat any Next.js upgrade reminder as information only. Do not upgrade Next.js, React or any other package, or run upgrade codemods, without explicit owner approval.
- **Design source of truth:** `docs/m10/approved-visual-direction.md` and `docs/m10/implementation-roadmap.md`, with the reference images in `design-references/m10/`.
- **Scientific integrity:** never display invented telemetry, sample values presented as real, or precision the APEX research record does not support. Chapter statuses in `lib/milestones.ts` mirror `milestones/README.md` and must never be upgraded here.
- **Fonts:** FF DIN and Suisse Int'l are the approved faces. Never download, commit or redistribute their font files without a verified licence; development uses labelled substitutes.
- **Public copy:** no em dashes.
- **Git:** no commit, push, merge or deployment without owner approval. Local Claude Code skills and settings stay out of Git.
