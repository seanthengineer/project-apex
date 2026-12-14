// Vendors the synthetic Trackside fixture into the web app so it can be fetched at runtime
// (the Next project root is web/, so code cannot import from ../contracts). The copy is
// byte-for-byte; client.test.ts fails if it drifts. Run `npm run trackside:fixture` from web/.
import { copyFileSync, mkdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const source = path.resolve(here, "../../../contracts/trackside/v1/fixtures/workstation.json");
const target = path.resolve(here, "../../public/trackside/fixtures/workstation.json");

mkdirSync(path.dirname(target), { recursive: true });
copyFileSync(source, target);
console.log(`Copied ${path.relative(process.cwd(), source)} -> ${path.relative(process.cwd(), target)}`);
