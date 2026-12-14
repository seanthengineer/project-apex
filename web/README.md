# APEX web application

[Project APEX](../README.md) · [Research index](../research/README.md) · [Engineering architecture](../engineering/architecture.md)

Next.js, React and TypeScript provide the presentation layer. The Research Lab presents the research chapters using recorded results, figures and interactive instruments. Its chapter loaders check recorded values against the research tables at build time.

## Development commands

Run from `web/` with Node.js 20 or later and npm.

| Command | Purpose |
| :--- | :--- |
| `npm ci` | Install the recorded dependencies |
| `npm run dev` | Development server |
| `npm run build` | Production build |
| `npm run start` | Serve the production build |
| `npm run lint` | ESLint |
| `npm run typecheck` | Generate route types and check TypeScript |
| `npm run test:e2e` | Playwright browser tests against a production build |

The Playwright configuration uses Google Chrome and desktop/mobile viewport profiles. See [configuration](playwright.config.ts) and [tests](tests/).

## Source structure

| Path | Responsibility |
| :--- | :--- |
| [app/](app/) | Routes, global styles and server-rendered chapter pages |
| [components/](components/) | Navigation, presentation components and interactive instruments |
| [lib/](lib/) | Site configuration and shared data |
| [public/](public/) | Brand and presentation assets |
| [tests/](tests/) | Browser regression checks |

The reusable [Python research code](../src/README.md) is separate from the web presentation.
