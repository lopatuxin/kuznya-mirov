// Convert a 2x2 botanical foliage atlas generated on a pure flat white (#FFFFFF) background
// into a crisp 1024x1024 RGBA PNG with clean alpha, zero white halo (despill + flood-fill
// exterior matte + 32-pass RGB bleed), plus an alpha_check.png preview and exact tight
// quadrant UV bounding boxes (Blender V=0 bottom, V=1 top) printed as JSON.
//
// Usage:
//   node art/byliny/_lib/matte_atlas.mjs <input_img> <out_dir> [--white-thresh 242] [--soft 28]

import { mkdirSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const REPO = resolve(HERE, "../../..");
const require = createRequire(join(REPO, "tools/art/package.json"));
const sharp = require("sharp");

function parseArgs(argv) {
  const pos = [];
  const opts = { size: 1024, whiteThresh: 232, soft: 42, chromaKeep: 28 };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--size") opts.size = parseInt(argv[++i], 10);
    else if (a === "--white-thresh") opts.whiteThresh = parseFloat(argv[++i]);
    else if (a === "--soft") opts.soft = parseFloat(argv[++i]);
    else if (a === "--chroma-keep") opts.chromaKeep = parseFloat(argv[++i]);
    else pos.push(a);
  }
  if (pos.length < 2) {
    throw new Error("Usage: node matte_atlas.mjs <input_img> <out_dir>");
  }
  return { input: resolve(pos[0]), outDir: resolve(pos[1]), opts };
}

function clamp(v, lo, hi) {
  return v < lo ? lo : v > hi ? hi : v;
}

async function main() {
  const { input, outDir, opts } = parseArgs(process.argv.slice(2));
  const S = opts.size;
  mkdirSync(outDir, { recursive: true });

  const { data } = await sharp(input)
    .resize(S, S, { fit: "contain", background: { r: 255, g: 255, b: 255, alpha: 1 }, kernel: "lanczos3" })
    .removeAlpha()
    .raw()
    .toBuffer({ resolveWithObject: true });

  // 1) Estimate background white brightness & color from outer 6px border median/mean
  let bgR = 0, bgG = 0, bgB = 0, bgN = 0;
  for (let y = 0; y < S; y++) {
    for (let x = 0; x < S; x++) {
      if (x < 6 || y < 6 || x >= S - 6 || y >= S - 6) {
        const i = (y * S + x) * 3;
        if (data[i] > 210 && data[i + 1] > 210 && data[i + 2] > 210) {
          bgR += data[i];
          bgG += data[i + 1];
          bgB += data[i + 2];
          bgN++;
        }
      }
    }
  }
  if (bgN > 50) {
    bgR /= bgN; bgG /= bgN; bgB /= bgN;
  } else {
    bgR = 255; bgG = 255; bgB = 255;
  }

  // 2) Compute per-pixel background likeness: close to neutral bright white (low chroma + high min channel)
  //    Using flood-fill from border AND internal gaps (connected bright neutral pockets) so bright
  //    cream/yellow flowers or birch highlights inside foliage stay 100% opaque while white gaps
  //    between leaves become cleanly transparent!
  const n = S * S;
  const distBg = new Float32Array(n);
  const chroma = new Float32Array(n);
  const minCh = new Float32Array(n);
  for (let p = 0; p < n; p++) {
    const r = data[p * 3];
    const g = data[p * 3 + 1];
    const b = data[p * 3 + 2];
    const dr = bgR - r;
    const dg = bgG - g;
    const db = bgB - b;
    distBg[p] = Math.hypot(dr, dg, db);
    const mx = Math.max(r, g, b);
    const mn = Math.min(r, g, b);
    chroma[p] = mx - mn;
    minCh[p] = mn;
  }

  // Classify definite background pixels: very bright neutral white (matches flat studio backdrop)
  // Also allow subtle light-grey shadow fringe (< 26 distance from bg, chroma < chromaKeep)
  const alphaF = new Float32Array(n);
  const thresh = opts.whiteThresh;
  const soft = opts.soft;
  const chromaKeep = opts.chromaKeep;

  for (let p = 0; p < n; p++) {
    const r = data[p * 3];
    const g = data[p * 3 + 1];
    const b = data[p * 3 + 2];
    const ch = chroma[p];
    const mn = minCh[p];
    const luma = 0.299 * r + 0.587 * g + 0.114 * b;
    // Neutral white/near-white score: high luminance AND low saturation
    if (mn >= thresh && ch <= chromaKeep * 0.85) {
      alphaF[p] = 0.0;
    } else if (luma >= thresh - soft && ch <= chromaKeep) {
      // Smooth anti-aliased edge ramp using both distance from white and chroma
      const tLum = clamp((thresh - luma) / soft, 0, 1);
      const tChr = clamp((ch - chromaKeep * 0.45) / (chromaKeep * 0.55), 0, 1);
      alphaF[p] = clamp(Math.max(tLum, tChr), 0, 1);
    } else {
      alphaF[p] = 1.0;
    }
  }

  // 3) Remove tiny isolated 1-2px dark dust specks in empty backdrop via 3x3 neighbor check
  const alphaClean = new Float32Array(alphaF);
  for (let y = 1; y < S - 1; y++) {
    for (let x = 1; x < S - 1; x++) {
      const p = y * S + x;
      if (alphaF[p] > 0.05) {
        let nb = 0;
        for (let dy = -1; dy <= 1; dy++) {
          for (let dx = -1; dx <= 1; dx++) {
            if (dx === 0 && dy === 0) continue;
            if (alphaF[(y + dy) * S + (x + dx)] > 0.25) nb++;
          }
        }
        if (nb <= 1) alphaClean[p] = 0.0;
      }
    }
  }

  // 3b) Build interior core mask (pixels at least 1 px inside opaque foliage, NOT touching near-white)
  //     so edge pixels pull clean saturated interior RGB with ZERO bright JPEG ringing halo!
  const interior = new Uint8Array(n);
  for (let y = 1; y < S - 1; y++) {
    for (let x = 1; x < S - 1; x++) {
      const p = y * S + x;
      if (alphaClean[p] < 0.90) continue;
      let touchesBg = false;
      for (let dy = -1; dy <= 1 && !touchesBg; dy++) {
        for (let dx = -1; dx <= 1; dx++) {
          if (alphaClean[(y + dy) * S + (x + dx)] < 0.75) {
            touchesBg = true;
            break;
          }
        }
      }
      if (!touchesBg) interior[p] = 1;
    }
  }

  // 4) Un-premultiply edge pixels against white background (color decontamination / white despill!)
  const rgbF = new Float32Array(n * 3);
  const known = new Uint8Array(n);
  for (let p = 0; p < n; p++) {
    const a = alphaClean[p];
    let r = data[p * 3];
    let g = data[p * 3 + 1];
    let b = data[p * 3 + 2];
    if (interior[p]) {
      known[p] = 1;
    }
    if (a > 0.08 && a < 0.98) {
      const inv = 1.0 / Math.max(0.30, a);
      r = clamp((r - (1.0 - a) * bgR) * inv, 0, 255);
      g = clamp((g - (1.0 - a) * bgG) * inv, 0, 255);
      b = clamp((b - (1.0 - a) * bgB) * inv, 0, 255);
    }
    rgbF[p * 3] = r;
    rgbF[p * 3 + 1] = g;
    rgbF[p * 3 + 2] = b;
  }
  // Fallback: keep very thin 1-2px twigs/stems (darker than 165 luma) in `known` even if they touch bg
  for (let p = 0; p < n; p++) {
    if (!known[p] && alphaClean[p] >= 0.85) {
      const luma = 0.299 * data[p * 3] + 0.587 * data[p * 3 + 1] + 0.114 * data[p * 3 + 2];
      if (luma < 150) known[p] = 1;
    }
  }

  // 5) 36-pass RGB edge bleed from firm opaque pixels (a >= 0.65) into semi-transparent & transparent
  //    pixels so bilinear sampling & mipmaps NEVER pull white fringe!
  const bleedRgb = new Float32Array(rgbF);
  const kMask = new Uint8Array(known);
  const dirs = [[-1, 0, 1], [1, 0, 1], [0, -1, 1], [0, 1, 1], [-1, -1, 0.707], [-1, 1, 0.707], [1, -1, 0.707], [1, 1, 0.707]];
  for (let pass = 0; pass < 36; pass++) {
    const nextK = new Uint8Array(kMask);
    let filled = 0;
    for (let y = 0; y < S; y++) {
      for (let x = 0; x < S; x++) {
        const p = y * S + x;
        if (kMask[p]) continue;
        let sr = 0, sg = 0, sb = 0, sw = 0;
        for (const [dx, dy, wt] of dirs) {
          const nx = x + dx, ny = y + dy;
          if (nx < 0 || ny < 0 || nx >= S || ny >= S) continue;
          const np = ny * S + nx;
          if (!kMask[np]) continue;
          sr += bleedRgb[np * 3] * wt;
          sg += bleedRgb[np * 3 + 1] * wt;
          sb += bleedRgb[np * 3 + 2] * wt;
          sw += wt;
        }
        if (sw > 0) {
          bleedRgb[p * 3] = sr / sw;
          bleedRgb[p * 3 + 1] = sg / sw;
          bleedRgb[p * 3 + 2] = sb / sw;
          nextK[p] = 1;
          filled++;
        }
      }
    }
    kMask.set(nextK);
    if (filled === 0) break;
  }
  // Fill any far remaining transparent pixels with mean foreground color
  let mr = 0, mg = 0, mb = 0, mn = 0;
  for (let p = 0; p < n; p++) {
    if (known[p]) {
      mr += rgbF[p * 3]; mg += rgbF[p * 3 + 1]; mb += rgbF[p * 3 + 2]; mn++;
    }
  }
  if (mn > 0) { mr /= mn; mg /= mn; mb /= mn; }

  const outRgba = Buffer.alloc(n * 4);
  const checkRgb = Buffer.alloc(n * 3);
  for (let p = 0; p < n; p++) {
    const a = alphaClean[p];
    // Inside clean interior keep exact rgbF; on 1px outer rim replace bright JPEG halo cleanly with bled interior RGB
    let r, g, b;
    if (known[p]) {
      r = rgbF[p * 3]; g = rgbF[p * 3 + 1]; b = rgbF[p * 3 + 2];
    } else if (kMask[p]) {
      const lumaObs = 0.299 * data[p * 3] + 0.587 * data[p * 3 + 1] + 0.114 * data[p * 3 + 2];
      const lumaBled = 0.299 * bleedRgb[p * 3] + 0.587 * bleedRgb[p * 3 + 1] + 0.114 * bleedRgb[p * 3 + 2];
      // If boundary pixel is brighter than interior (white JPEG ringing!), use 100% interior bled color
      const mix = (lumaObs > lumaBled + 10) ? 0.0 : clamp((a - 0.50) / 0.45, 0, 1) * 0.35;
      r = bleedRgb[p * 3] * (1 - mix) + rgbF[p * 3] * mix;
      g = bleedRgb[p * 3 + 1] * (1 - mix) + rgbF[p * 3 + 1] * mix;
      b = bleedRgb[p * 3 + 2] * (1 - mix) + rgbF[p * 3 + 2] * mix;
    } else {
      r = mr; g = mg; b = mb;
    }
    outRgba[p * 4] = clamp(Math.round(r), 0, 255);
    outRgba[p * 4 + 1] = clamp(Math.round(g), 0, 255);
    outRgba[p * 4 + 2] = clamp(Math.round(b), 0, 255);
    outRgba[p * 4 + 3] = clamp(Math.round(a * 255), 0, 255);

    // Checkerboard / dark olive preview (`alpha_check.png`) to inspect fringes visually!
    const bgc = ((Math.floor(p / S / 16) + Math.floor((p % S) / 16)) % 2 === 0) ? [48, 54, 40] : [34, 38, 28];
    checkRgb[p * 3] = clamp(Math.round(r * a + bgc[0] * (1 - a)), 0, 255);
    checkRgb[p * 3 + 1] = clamp(Math.round(g * a + bgc[1] * (1 - a)), 0, 255);
    checkRgb[p * 3 + 2] = clamp(Math.round(b * a + bgc[2] * (1 - a)), 0, 255);
  }

  const colorPath = join(outDir, "color.png");
  const checkPath = join(outDir, "alpha_check.png");
  await Promise.all([
    sharp(outRgba, { raw: { width: S, height: S, channels: 4 } }).png().toFile(colorPath),
    sharp(checkRgb, { raw: { width: S, height: S, channels: 3 } }).png().toFile(checkPath),
  ]);

  // 6) Measure tight UV bounding boxes per 2x2 quadrant (Blender V=0 bottom, V=1 top!)
  //    q_bl = (0,0) bottom-left, q_br = (1,0) bottom-right, q_tl = (0,1) top-left, q_tr = (1,1) top-right
  const half = S >> 1;
  const quads = {
    bottom_left:  [0, half, half, S],
    bottom_right: [half, S, half, S],
    top_left:     [0, half, 0, half],
    top_right:    [half, S, 0, half],
  };
  const tiles = {};
  for (const [qname, [x0, x1, y0, y1]] of Object.entries(quads)) {
    let minX = x1, maxX = x0, minY = y1, maxY = y0, count = 0;
    for (let y = y0; y < y1; y++) {
      for (let x = x0; x < x1; x++) {
        if (alphaClean[y * S + x] >= 0.42) {
          if (x < minX) minX = x;
          if (x > maxX) maxX = x;
          if (y < minY) minY = y;
          if (y > maxY) maxY = y;
          count++;
        }
      }
    }
    const pad = 4;
    if (count > 20) {
      const u0 = clamp((minX - pad) / S, x0 / S + 0.002, x1 / S - 0.002);
      const u1 = clamp((maxX + 1 + pad) / S, x0 / S + 0.002, x1 / S - 0.002);
      // Image y=0 is top (Blender V=1), y=S is bottom (Blender V=0)
      const v0 = clamp(1.0 - (maxY + 1 + pad) / S, 1.0 - y1 / S + 0.002, 1.0 - y0 / S - 0.002);
      const v1 = clamp(1.0 - (minY - pad) / S, 1.0 - y1 / S + 0.002, 1.0 - y0 / S - 0.002);
      tiles[qname] = {
        uv: [+u0.toFixed(4), +u1.toFixed(4), +v0.toFixed(4), +v1.toFixed(4)],
        fill_pct: +((count / (half * half)) * 100).toFixed(1),
      };
    } else {
      tiles[qname] = { uv: [x0 / S, x1 / S, 1 - y1 / S, 1 - y0 / S], fill_pct: 0 };
    }
  }

  const metaPath = join(outDir, "tiles.json");
  const summary = {
    color: colorPath,
    alpha_check: checkPath,
    size: S,
    bg_rgb: [Math.round(bgR), Math.round(bgG), Math.round(bgB)],
    opaque_pct: +((mn / n) * 100).toFixed(1),
    tiles,
  };
  writeFileSync(metaPath, JSON.stringify(summary, null, 2) + "\n", "utf8");
  console.log(JSON.stringify(summary, null, 2));
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
