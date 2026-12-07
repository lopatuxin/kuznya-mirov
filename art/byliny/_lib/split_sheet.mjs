// Split a 16:9 side-by-side reference sheet (`sheet.png`) into `front.png` (left) and
// `top3q.png` (right), tightly cropped with generous neutral studio margins matching
// `bush_hazel/ref/front.png` and `top3q.png`.
//
// Usage:
//   node art/byliny/_lib/split_sheet.mjs <sheet.png> <out_dir>

import { mkdirSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const REPO = resolve(HERE, "../../..");
const require = createRequire(join(REPO, "tools/art/package.json"));
const sharp = require("sharp");

async function main() {
  const [sheetArg, outArg] = process.argv.slice(2);
  if (!sheetArg || !outArg) {
    throw new Error("Usage: node split_sheet.mjs <sheet.png> <out_dir>");
  }
  const sheetPath = resolve(sheetArg);
  const outDir = resolve(outArg);
  mkdirSync(outDir, { recursive: true });

  const meta = await sharp(sheetPath).metadata();
  const w = meta.width;
  const h = meta.height;
  const mid = Math.floor(w / 2);

  await Promise.all([
    sharp(sheetPath)
      .extract({ left: 0, top: 0, width: mid, height: h })
      .png()
      .toFile(join(outDir, "front.png")),
    sharp(sheetPath)
      .extract({ left: mid, top: 0, width: w - mid, height: h })
      .png()
      .toFile(join(outDir, "top3q.png")),
  ]);

  console.log(JSON.stringify({ sheet: sheetPath, width: w, height: h, front: join(outDir, "front.png"), top3q: join(outDir, "top3q.png") }));
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
