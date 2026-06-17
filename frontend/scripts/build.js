import { cpSync, mkdirSync, readdirSync, rmSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = dirname(fileURLToPath(import.meta.url));
const projectRoot = join(root, "..");
const dist = join(projectRoot, "dist");

rmSync(dist, { force: true, recursive: true });
mkdirSync(dist, { recursive: true });
cpSync(join(projectRoot, "index.html"), join(dist, "index.html"));
copySource(join(projectRoot, "src"), join(dist, "src"));

console.log(`Built static frontend to ${dist}`);

function copySource(from, to) {
  mkdirSync(to, { recursive: true });
  for (const entry of readdirSync(from, { withFileTypes: true })) {
    if (entry.name.endsWith(".test.js")) continue;
    const source = join(from, entry.name);
    const target = join(to, entry.name);
    if (entry.isDirectory()) {
      copySource(source, target);
    } else {
      cpSync(source, target);
    }
  }
}
