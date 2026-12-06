import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import {
  buildDenseCenterline,
  cascadeIntensityAtX,
  meanderCenterY,
  queryMeander,
  riverSurfaceAtX,
} from "./river_spline.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const REPO = resolve(HERE, "../../../..");
const require = createRequire(join(REPO, "tools/art/package.json"));
const sharp = require("sharp");

const MAT_SIZE = 1024;
const MAP_W = 220;
const MAP_H = 260;
const MASK_W = 880;
const MASK_H = 1040;
const GRID_DENSITY = 2;

function clamp(v, lo, hi) {
  return v < lo ? lo : v > hi ? hi : v;
}

function smoothstep(e0, e1, x) {
  const t = clamp((x - e0) / (e1 - e0), 0, 1);
  return t * t * (3 - 2 * t);
}

function wrap(i, n) {
  return ((i % n) + n) % n;
}

function hash(a, b, seed) {
  let h = (seed ^ Math.imul(a, 0x27d4eb2d) ^ Math.imul(b, 0x165667b1)) >>> 0;
  h = Math.imul(h ^ (h >>> 15), 0x85ebca6b);
  h = Math.imul(h ^ (h >>> 13), 0xc2b2ae35);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

function periodicNoise(seed, period) {
  const fade = (t) => t * t * t * (t * (t * 6 - 15) + 10);
  const grad = (i, j) => {
    const a = hash(wrap(i, period), wrap(j, period), seed) * Math.PI * 2;
    return [Math.cos(a), Math.sin(a)];
  };
  return (u, v) => {
    const x = u * period;
    const y = v * period;
    const i = Math.floor(x);
    const j = Math.floor(y);
    const fx = x - i;
    const fy = y - j;
    const dot = (di, dj) => {
      const [gx, gy] = grad(i + di, j + dj);
      return gx * (fx - di) + gy * (fy - dj);
    };
    const sx = fade(fx);
    const sy = fade(fy);
    const top = dot(0, 0) + sx * (dot(1, 0) - dot(0, 0));
    const bot = dot(0, 1) + sx * (dot(1, 1) - dot(0, 1));
    return Math.SQRT2 * (top + sy * (bot - top));
  };
}

function periodicFbm(seed, basePeriod, octaves) {
  const layers = Array.from({ length: octaves }, (_, k) =>
    periodicNoise(seed + k * 97, basePeriod * 2 ** k)
  );
  const norm = layers.reduce((s, _, k) => s + 0.5 ** k, 0);
  return (u, v) =>
    layers.reduce((s, fn, k) => s + fn(u, v) * 0.5 ** k, 0) / norm;
}

function valueNoise2d(x, y, seed) {
  const ix = Math.floor(x);
  const iy = Math.floor(y);
  const fx = x - ix;
  const fy = y - iy;
  const ux = fx * fx * (3 - 2 * fx);
  const uy = fy * fy * (3 - 2 * fy);
  const a = hash(ix, iy, seed);
  const b = hash(ix + 1, iy, seed);
  const c = hash(ix, iy + 1, seed);
  const d = hash(ix + 1, iy + 1, seed);
  return a + (b - a) * ux + (c - a) * uy + (a - b - c + d) * ux * uy;
}

function fbm2d(x, y, seed, octaves = 4) {
  let sum = 0;
  let amp = 0.5;
  let freq = 1;
  let norm = 0;
  for (let k = 0; k < octaves; k++) {
    sum += valueNoise2d(x * freq, y * freq, seed + k * 131) * amp;
    norm += amp;
    amp *= 0.5;
    freq *= 2;
  }
  return sum / norm;
}

function boxBlurPeriodic(values, size, r) {
  if (r <= 0) return new Float32Array(values);
  const pass = (src, horiz) => {
    const out = new Float32Array(size * size);
    const inv = 1 / (2 * r + 1);
    for (let a = 0; a < size; a++) {
      let sum = 0;
      for (let k = -r; k <= r; k++) {
        sum += horiz ? src[a * size + wrap(k, size)] : src[wrap(k, size) * size + a];
      }
      for (let b = 0; b < size; b++) {
        const at = horiz ? a * size + b : b * size + a;
        out[at] = sum * inv;
        const add = wrap(b + r + 1, size);
        const drop = wrap(b - r, size);
        sum += horiz
          ? src[a * size + add] - src[a * size + drop]
          : src[add * size + a] - src[drop * size + a];
      }
    }
    return out;
  };
  return pass(pass(values, true), false);
}

function blendAxisHalfShift(rgb, size, axis, seed) {
  const out = Buffer.alloc(rgb.length);
  const half = size >> 1;
  const band = size * 0.09;
  const seamWarp = periodicFbm(seed, 5, 3);
  for (let y = 0; y < size; y++) {
    const v = (y + 0.5) / size;
    for (let x = 0; x < size; x++) {
      const u = (x + 0.5) / size;
      const dist = axis === 0 ? Math.min(x, size - 1 - x) : Math.min(y, size - 1 - y);
      const jitter = seamWarp(u, v) * band * 0.45;
      const w = smoothstep(band * 0.08, band, dist + jitter);
      const sx = axis === 0 ? (x + half) % size : x;
      const sy = axis === 1 ? (y + half) % size : y;
      const dst = (y * size + x) * 3;
      const alt = (sy * size + sx) * 3;
      for (let c = 0; c < 3; c++) {
        out[dst + c] = Math.round(rgb[dst + c] * w + rgb[alt + c] * (1 - w));
      }
    }
  }
  return out;
}

function periodicChamferDist(isZero, size) {
  // Two-pass periodic chamfer distance transform (3-4 approximation) repeated twice for seamless wrap
  const n = size * size;
  const d = new Float32Array(n);
  const INF = 1e6;
  for (let i = 0; i < n; i++) d[i] = isZero[i] ? 0 : INF;

  const at = (y, x) => d[wrap(y, size) * size + wrap(x, size)];
  const D1 = 1.0;
  const D2 = 1.41421356;

  for (let iter = 0; iter < 2; iter++) {
    for (let y = 0; y < size; y++) {
      for (let x = 0; x < size; x++) {
        const i = y * size + x;
        let v = d[i];
        if (v === 0) continue;
        v = Math.min(
          v,
          at(y, x - 1) + D1,
          at(y - 1, x) + D1,
          at(y - 1, x - 1) + D2,
          at(y - 1, x + 1) + D2
        );
        d[i] = v;
      }
    }
    for (let y = size - 1; y >= 0; y--) {
      for (let x = size - 1; x >= 0; x--) {
        const i = y * size + x;
        let v = d[i];
        if (v === 0) continue;
        v = Math.min(
          v,
          at(y, x + 1) + D1,
          at(y + 1, x) + D1,
          at(y + 1, x + 1) + D2,
          at(y + 1, x - 1) + D2
        );
        d[i] = v;
      }
    }
  }
  return d;
}

async function prepareSeamlessRgb(rawPath, opts) {
  const { data } = await sharp(rawPath)
    .resize(MAT_SIZE, MAT_SIZE, { kernel: "lanczos3" })
    .removeAlpha()
    .raw()
    .toBuffer({ resolveWithObject: true });

  const n = MAT_SIZE * MAT_SIZE;
  const lum = new Float32Array(n);
  let meanLum = 0;
  for (let i = 0; i < n; i++) {
    const l = (0.299 * data[i * 3] + 0.587 * data[i * 3 + 1] + 0.114 * data[i * 3 + 2]) / 255;
    lum[i] = l;
    meanLum += l;
  }
  meanLum /= n;

  const lowLum = boxBlurPeriodic(lum, MAT_SIZE, 96);
  const scale = opts.colorScale || [1, 1, 1];
  const equalized = Buffer.alloc(data.length);
  for (let i = 0; i < n; i++) {
    const factor = 1 + (meanLum / Math.max(0.05, lowLum[i]) - 1) * opts.equalize;
    for (let c = 0; c < 3; c++) {
      equalized[i * 3 + c] = clamp(Math.round(data[i * 3 + c] * factor * scale[c]), 0, 255);
    }
  }

  return blendAxisHalfShift(
    blendAxisHalfShift(equalized, MAT_SIZE, 0, opts.seed + 11),
    MAT_SIZE,
    1,
    opts.seed + 29
  );
}

async function writeMaterialMaps(outDir, seamless, h01, opts) {
  const n = MAT_SIZE * MAT_SIZE;
  const blurR = opts.normalBlur ?? 2;
  const smoothH = boxBlurPeriodic(h01, MAT_SIZE, blurR);
  const nearH = boxBlurPeriodic(h01, MAT_SIZE, opts.aoNear ?? 4);
  const farH = boxBlurPeriodic(h01, MAT_SIZE, opts.aoFar ?? 20);

  const normalBuf = Buffer.alloc(n * 3);
  const roughBuf = Buffer.alloc(n);
  const heightBuf = Buffer.alloc(n);
  const aoBuf = Buffer.alloc(n);

  const atH = (r, c) => smoothH[wrap(r, MAT_SIZE) * MAT_SIZE + wrap(c, MAT_SIZE)];
  let sumNx = 0;
  let sumNy = 0;

  for (let y = 0; y < MAT_SIZE; y++) {
    for (let x = 0; x < MAT_SIZE; x++) {
      const i = y * MAT_SIZE + x;
      heightBuf[i] = Math.round(clamp(h01[i], 0, 1) * 255);

      const dx = (atH(y, x + 1) - atH(y, x - 1)) * 0.5 * opts.relief * (MAT_SIZE / 64);
      const dy = (atH(y + 1, x) - atH(y - 1, x)) * 0.5 * opts.relief * (MAT_SIZE / 64);
      const nx = -dx;
      const ny = dy;
      const nz = 1;
      const len = Math.hypot(nx, ny, nz);
      const unx = nx / len;
      const uny = ny / len;
      const unz = nz / len;
      sumNx += unx;
      sumNy += uny;
      normalBuf[i * 3] = clamp(Math.round((unx * 0.5 + 0.5) * 255), 0, 255);
      normalBuf[i * 3 + 1] = clamp(Math.round((uny * 0.5 + 0.5) * 255), 0, 255);
      normalBuf[i * 3 + 2] = clamp(Math.round((unz * 0.5 + 0.5) * 255), 0, 255);

      const cavityGain = opts.cavityGain ?? 2.5;
      const cavity = Math.max(0, nearH[i] - h01[i]) * cavityGain + Math.max(0, farH[i] - h01[i]) * (cavityGain * 0.55);
      const baseOcc = opts.baseAo ? opts.baseAo[i] : 1;
      const open = clamp(baseOcc * (1 - cavity), opts.aoMin, 1);
      aoBuf[i] = Math.round(open * 255);

      const rough = clamp(opts.roughMax - h01[i] * (opts.roughMax - opts.roughMin), opts.roughMin, 1);
      roughBuf[i] = Math.round(rough * 255);
    }
  }

  mkdirSync(outDir, { recursive: true });
  await Promise.all([
    sharp(seamless, { raw: { width: MAT_SIZE, height: MAT_SIZE, channels: 3 } })
      .jpeg({ quality: 93 })
      .toFile(join(outDir, "color.jpg")),
    sharp(normalBuf, { raw: { width: MAT_SIZE, height: MAT_SIZE, channels: 3 } })
      .png()
      .toFile(join(outDir, "normal.png")),
    sharp(roughBuf, { raw: { width: MAT_SIZE, height: MAT_SIZE, channels: 1 } })
      .jpeg({ quality: 92 })
      .toFile(join(outDir, "roughness.jpg")),
    sharp(heightBuf, { raw: { width: MAT_SIZE, height: MAT_SIZE, channels: 1 } })
      .png()
      .toFile(join(outDir, "height.png")),
    sharp(aoBuf, { raw: { width: MAT_SIZE, height: MAT_SIZE, channels: 1 } })
      .jpeg({ quality: 92 })
      .toFile(join(outDir, "ao.jpg")),
  ]);
  return { meanNx: sumNx / n, meanNy: sumNy / n };
}

async function buildMaterial(rawPath, outDir, opts) {
  const seamless = await prepareSeamlessRgb(rawPath, opts);
  const n = MAT_SIZE * MAT_SIZE;
  const sLum = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    sLum[i] = (0.299 * seamless[i * 3] + 0.587 * seamless[i * 3 + 1] + 0.114 * seamless[i * 3 + 2]) / 255;
  }
  const medLum = boxBlurPeriodic(sLum, MAT_SIZE, 20);
  const clumpNoise = periodicFbm(opts.seed, 6, 4);
  const fineNoise = periodicFbm(opts.seed + 50, 24, 2);

  const clumpWeight = opts.clumpWeight ?? 0.22;
  const fineWeight = opts.fineWeight ?? 0.06;
  const rawH = new Float32Array(n);
  let hMin = Infinity;
  let hMax = -Infinity;
  for (let y = 0; y < MAT_SIZE; y++) {
    const v = (y + 0.5) / MAT_SIZE;
    for (let x = 0; x < MAT_SIZE; x++) {
      const u = (x + 0.5) / MAT_SIZE;
      const i = y * MAT_SIZE + x;
      const localRelief = (sLum[i] - medLum[i]) * opts.lumHeightWeight;
      const h = 0.5 + localRelief + clumpWeight * clumpNoise(u, v) + fineWeight * fineNoise(u, v);
      rawH[i] = h;
      if (h < hMin) hMin = h;
      if (h > hMax) hMax = h;
    }
  }

  const h01 = new Float32Array(n);
  const span = Math.max(1e-5, hMax - hMin);
  for (let i = 0; i < n; i++) {
    h01[i] = clamp(0.04 + 0.92 * ((rawH[i] - hMin) / span), 0, 1);
  }
  return writeMaterialMaps(outDir, seamless, h01, opts);
}

async function buildPebbleMaterial(rawPath, outDir, opts) {
  // Dome-based 3D height & normal builder for painted river pebbles so dark slate stones AND pale stones
  // both pop as convex rounded pebbles with deep crevices and crisp height-blending over river sand.
  // Classify stones vs crevices/sand on unscaled RGB, then apply opts.colorScale to the output albedo.
  const seamlessUnscaled = await prepareSeamlessRgb(rawPath, {
    ...opts,
    colorScale: [1, 1, 1],
  });
  const n = MAT_SIZE * MAT_SIZE;
  const sLum = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    sLum[i] =
      (0.299 * seamlessUnscaled[i * 3] +
        0.587 * seamlessUnscaled[i * 3 + 1] +
        0.114 * seamlessUnscaled[i * 3 + 2]) /
      255;
  }
  const medLum = boxBlurPeriodic(sLum, MAT_SIZE, 16);
  const wideLum = boxBlurPeriodic(sLum, MAT_SIZE, 48);

  // Detect dark stone-edge crevices and flat damp sand background (keep mossy spots on stone tops convex)
  const isBackground = new Uint8Array(n);
  for (let i = 0; i < n; i++) {
    const r = seamlessUnscaled[i * 3] / 255;
    const g = seamlessUnscaled[i * 3 + 1] / 255;
    const b = seamlessUnscaled[i * 3 + 2] / 255;
    const l = sLum[i];
    const isCrevice = l < 0.255 || l < medLum[i] - 0.062;
    const sandDist = Math.hypot(r - 0.375, g - 0.355, b - 0.312);
    const isSand = sandDist < 0.046 && l < 0.41 && Math.abs(l - medLum[i]) < 0.036;
    if (isCrevice || isSand) {
      isBackground[i] = 1;
    }
  }

  const scale = opts.colorScale || [1, 1, 1];
  const seamless = Buffer.alloc(seamlessUnscaled.length);
  for (let i = 0; i < n; i++) {
    for (let c = 0; c < 3; c++) {
      seamless[i * 3 + c] = clamp(Math.round(seamlessUnscaled[i * 3 + c] * scale[c]), 0, 255);
    }
  }

  const dist = periodicChamferDist(isBackground, MAT_SIZE);
  const grainNoise = periodicFbm(opts.seed + 77, 28, 3);
  const h01 = new Float32Array(n);
  const baseAo = new Float32Array(n);

  for (let y = 0; y < MAT_SIZE; y++) {
    const v = (y + 0.5) / MAT_SIZE;
    for (let x = 0; x < MAT_SIZE; x++) {
      const u = (x + 0.5) / MAT_SIZE;
      const i = y * MAT_SIZE + x;
      const d = dist[i];
      // Rounded dome profile for each pebble: steep bevel at base, gently curved top
      const dome = d > 0
        ? 0.20 + 0.78 * (0.62 * Math.pow(clamp(d / 20, 0, 1), 0.52) + 0.38 * smoothstep(0, 10, d))
        : 0.08 + 0.07 * clamp((sLum[i] - 0.22) / 0.20, 0, 1);
      const micro = (sLum[i] - wideLum[i]) * 0.16 + grainNoise(u, v) * 0.035;
      h01[i] = clamp(dome + micro, 0.02, 0.99);

      // Strong contact occlusion in crevices and around stone bases
      const creviceFactor = d > 0 ? smoothstep(0, 6, d) : 0;
      baseAo[i] = 0.42 + 0.58 * creviceFactor;
    }
  }

  return writeMaterialMaps(outDir, seamless, h01, {
    ...opts,
    baseAo,
  });
}

function sampleStamp(grid, u, v) {
  const rCount = grid.length;
  const cCount = grid[0].length;
  const x = u * (cCount - 1);
  const y = v * (rCount - 1);
  const col = Math.min(Math.floor(x), cCount - 2);
  const row = Math.min(Math.floor(y), rCount - 2);
  const fx = x - col;
  const fy = y - row;
  return (
    (grid[row][col] * (1 - fx) + grid[row][col + 1] * fx) * (1 - fy) +
    (grid[row + 1][col] * (1 - fx) + grid[row + 1][col + 1] * fx) * fy
  );
}

function computeStampDeltas(gameDir, terrain) {
  const game = JSON.parse(readFileSync(join(gameDir, "game.json"), "utf8"));
  const stampsData = {};
  for (const [name, relPath] of Object.entries(game.files.stamps || {})) {
    stampsData[name] = JSON.parse(readFileSync(join(gameDir, relPath), "utf8")).heights;
  }
  const rows = terrain.heights.length;
  const cols = terrain.heights[0].length;
  const lift = new Float64Array(rows * cols);
  const dig = new Float64Array(rows * cols);

  for (const imp of terrain.stamps || []) {
    const grid = stampsData[imp.stamp];
    if (!grid) continue;
    const rad = ((imp.rotation || 0) * Math.PI) / 180;
    const sin = Math.sin(rad);
    const cos = Math.cos(rad);
    const [px, py] = imp.position;
    const [sx, sy] = imp.size;
    const hx = (Math.abs(cos) * sx + Math.abs(sin) * sy) / 2;
    const hy = (Math.abs(sin) * sx + Math.abs(cos) * sy) / 2;
    const c0 = Math.max(0, Math.floor((px - hx) * GRID_DENSITY));
    const c1 = Math.min(cols - 1, Math.ceil((px + hx) * GRID_DENSITY));
    const r0 = Math.max(0, Math.floor((py - hy) * GRID_DENSITY));
    const r1 = Math.min(rows - 1, Math.ceil((py + hy) * GRID_DENSITY));
    const target = imp.height > 0 ? lift : dig;
    const absH = Math.abs(imp.height);
    for (let r = r0; r <= r1; r++) {
      const wy = r / GRID_DENSITY;
      for (let c = c0; c <= c1; c++) {
        const wx = c / GRID_DENSITY;
        const along = cos * (wx - px) + sin * (wy - py);
        const across = -sin * (wx - px) + cos * (wy - py);
        const u = along / sx + 0.5;
        const v = across / sy + 0.5;
        if (u >= 0 && u <= 1 && v >= 0 && v <= 1) {
          const val = sampleStamp(grid, u, v) * absH;
          const idx = r * cols + c;
          if (val > target[idx]) target[idx] = val;
        }
      }
    }
  }
  return { lift, dig, rows, cols };
}

function buildFinalHeights(terrain, lift, dig) {
  const rows = terrain.heights.length;
  const cols = terrain.heights[0].length;
  const out = new Float64Array(rows * cols);
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const idx = r * cols + c;
      out[idx] = terrain.heights[r][c] + lift[idx] - dig[idx];
    }
  }
  return out;
}

function sampleFlatGrid(grid, cols, rows, x, y) {
  const gx = clamp((x / MAP_W) * (cols - 1), 0, cols - 1.001);
  const gy = clamp((y / MAP_H) * (rows - 1), 0, rows - 1.001);
  const ix = Math.floor(gx);
  const iy = Math.floor(gy);
  const fx = gx - ix;
  const fy = gy - iy;
  const h00 = grid[iy * cols + ix];
  const h10 = grid[iy * cols + ix + 1];
  const h01 = grid[(iy + 1) * cols + ix];
  const h11 = grid[(iy + 1) * cols + ix + 1];
  return (h00 * (1 - fx) + h10 * fx) * (1 - fy) + (h01 * (1 - fx) + h11 * fx) * fy;
}

function approxCreekCenterY(x) {
  return meanderCenterY(x);
}

function sculptMeanderingRiver(terrain, lift, dig, dense) {
  // Fully C1-smooth meandering forest-stream terrain builder (zero grid staircases):
  // 1) Smoothly fills leftover hollows of the old straight trench outside the new winding channel
  //    so no detached puddles or fat straight pools appear.
  // 2) Carves the bold meandering rocky channel with organic varying half-width, stepped cascade
  //    chutes, deep benchmark pools, gentle walkable gravel ford ramps (X=52..65), and clean bridge
  //    clearance (X=114..126) so no bank earth pokes through the wooden bridge deck.
  // 3) Raises rugged, irregular eroded earthy banks (0.75-1.30 m rise on outer bends) tapering
  //    smoothly back into the meadow, preserving every elevation & route check in byliny_game.rs.
  const rows = terrain.heights.length;
  const cols = terrain.heights[0].length;

  for (let r = 0; r < rows; r++) {
    const wy = r / GRID_DENSITY;
    if (wy < 88 || wy > 138) continue;
    const safeY = smoothstep(90.5, 94.0, wy) * (1 - smoothstep(133.5, 137.0, wy));
    if (safeY <= 0.001) continue;

    for (let c = 0; c < cols; c++) {
      const wx = c / GRID_DENSITY;
      const idx = r * cols + c;
      const curFinal = terrain.heights[r][c] + lift[idx] - dig[idx];

      // Stay well clear of chapel hill (182, 138) and (188, 144)
      const chapelDist = Math.hypot((wx - 183.0) / 14.0, (wy - 140.0) / 10.5);
      const chapelSafe = smoothstep(0.78, 1.25, chapelDist);

      const q = queryMeander(dense, wx, wy);
      const side = q.signed >= 0 ? 1 : -1;

      // Ford & bridge zones need smooth walkable profiles and strict elevation clearance
      const fordMask = smoothstep(48.0, 52.5, q.cx) * (1 - smoothstep(63.5, 67.5, q.cx));
      const bridgeMask = smoothstep(111.5, 115.0, q.cx) * (1 - smoothstep(125.0, 128.5, q.cx));
      const roadClear = clamp(Math.max(fordMask, bridgeMask), 0, 1);

      // Bold asymmetric bank wobble creates organic rocky promontories, mossy tongues & irregular coves
      const sideSeed = side > 0 ? 2111 : 2377;
      const bankWobble =
        ((fbm2d(wx * 0.085, wy * 0.085, sideSeed, 3) - 0.5) * 2.15 +
          (fbm2d(wx * 0.22, wy * 0.22, sideSeed + 79, 2) - 0.5) * 0.85) *
        (1 - roadClear * 0.80);

      const localHW = clamp(q.hw + bankWobble, 1.95, 5.15);
      const absD = q.dist;

      // Pass A: Smoothly fill old straight-trench depressions that now sit OUTSIDE our new meander
      let workingFinal = curFinal;
      const outsideNew = smoothstep(localHW + 0.8, localHW + 3.4, absD);
      const corridorFill = (1 - smoothstep(12.0, 19.0, absD)) * safeY * chapelSafe * (1 - bridgeMask * 0.9);
      const minDryBank = q.surf + 0.44 + (fbm2d(wx * 0.08, wy * 0.08, 3011, 2) - 0.5) * 0.14;
      if (outsideNew > 0.001 && corridorFill > 0.001 && workingFinal < minDryBank) {
        const liftAmt = (minDryBank - workingFinal) * outsideNew * corridorFill;
        workingFinal += liftAmt;
      }

      // Pass B: Carve meandering channel & crisp eroded banks
      // Keep gorge mouths tight against cliffs (X < 18 or X > 194) so cliff plateaus >= 3.5 m stay untouched
      const gorgeTight = Math.max(1 - smoothstep(12, 22, wx), smoothstep(192, 204, wx));
      const maxReach = 14.5 * (1 - gorgeTight * 0.42);
      if (absD > maxReach) {
        if (Math.abs(workingFinal - curFinal) > 0.002) {
          const newBase = workingFinal - lift[idx] + dig[idx];
          terrain.heights[r][c] = Math.round(newBase * 100) / 100;
        }
        continue;
      }

      // Bed micro-relief (subtle cobble bars, zeroed at benchmark points & ford)
      const bedNoise =
        (fbm2d(wx * 0.19, wy * 0.19, 2503, 3) - 0.5) * 0.09 * (1 - fordMask * 0.85);
      const benchPin = Math.max(
        Math.exp(-(((wx - 90) / 4.0) ** 2 + ((wy - 126) / 4.0) ** 2)),
        Math.exp(-(((wx - 120) / 4.0) ** 2 + ((wy - 126) / 4.0) ** 2)),
        Math.exp(-(((wx - 154) / 4.0) ** 2 + ((wy - 123) / 4.0) ** 2)),
        Math.exp(-(((wx - 58) / 4.5) ** 2 + ((wy - 120.5) / 4.5) ** 2))
      );
      const targetBed = q.bed + bedNoise * (1 - benchPin);

      // Outer meander bends (where river curves away from bank) get steeper, taller undercut earth bluffs!
      // curv > 0 means river bends South (+Y), so North bank (side = -1) is the outer cut bank.
      const outerBend = clamp(-q.curv * side * 14.0, 0, 1);
      const notchNoise = fbm2d(wx * 0.075, wy * 0.075, side > 0 ? 2711 : 2833, 3);
      const crestDetail =
        (fbm2d(wx * 0.16, wy * 0.16, 2909, 2) - 0.5) * 0.24 +
        (fbm2d(wx * 0.34, wy * 0.34, 2963, 2) - 0.5) * 0.10;

      // Bank rim elevation: strong natural variation so mossy grassy inner bends dip gently toward
      // the boulders while eroded outer bends rise into rugged 0.85..1.32 m undercut earth banks.
      const baseBankRise = (0.64 + outerBend * 0.54 + (notchNoise - 0.45) * 0.48) * (1 - roadClear * 0.62);
      const rimAboveWater = clamp(baseBankRise + crestDetail * (1 - roadClear * 0.8), 0.38, 1.34);

      // Under the bridge deck (X=114..126, Y=118..134, deck Z=0.22): keep banks cleanly below deck!
      const underBridgeDeck =
        bridgeMask * smoothstep(116.5, 118.5, wy) * (1 - smoothstep(133.5, 135.5, wy));
      const bridgeApproach =
        bridgeMask * (smoothstep(112.0, 115.0, wy) * (1 - smoothstep(116.5, 118.5, wy)) +
                      smoothstep(133.5, 135.5, wy) * (1 - smoothstep(137.0, 139.0, wy)));

      const naturalAmbient = Math.max(workingFinal, q.surf + 0.52);
      let bankRimZ = Math.max(naturalAmbient, q.surf + rimAboveWater);

      // Gentle approachable banks on the western ford (Y=113..128) so Dobrynya walks smoothly in/out
      if (fordMask > 0.01) {
        const fordRim = q.surf + 0.42;
        bankRimZ = bankRimZ * (1 - fordMask) + Math.min(bankRimZ, fordRim) * fordMask;
      }
      // Keep bridge approaches at natural road elevation (~0.34..0.40) and under-deck low
      if (bridgeMask > 0.01) {
        const safeBridgeBank = Math.min(workingFinal, 0.36);
        bankRimZ = bankRimZ * (1 - bridgeMask) + safeBridgeBank * bridgeMask;
      }

      // Cross-section profile (all C1 smoothstep, zero hard clamps):
      //   0 .. floorEnd: flat-ish pebbled riverbed
      //   floorEnd .. bankTopDist: crisp steep eroded earth cut (wider gentle gravel ramp at ford)
      //   bankTopDist .. tailDist: smooth terrace back-slope blending into valley meadow
      const floorEnd = localHW * (0.64 + fordMask * 0.14);
      const bankSlopeWidth = 2.05 + fordMask * 2.45 + (1 - outerBend) * 0.45 + bridgeMask * 0.8;
      const bankTopDist = localHW + bankSlopeWidth * 0.72;
      const tailDist = bankTopDist + 8.5 * (1 - gorgeTight * 0.48) * (1 - bridgeMask * 0.45);

      const channelWeight = (1 - smoothstep(bankTopDist, tailDist, absD)) * safeY * chapelSafe;
      if (channelWeight <= 0.001 && Math.abs(workingFinal - curFinal) <= 0.002) continue;

      const bankClimb = smoothstep(floorEnd, bankTopDist, absD);
      let profileZ = targetBed * (1 - bankClimb) + bankRimZ * bankClimb;

      // Inside the bridge deck zone, gently keep carved shoulders below deck underside (z <= 0.12)
      if (underBridgeDeck > 0.01) {
        const maxUnder = 0.12;
        if (profileZ > maxUnder) {
          profileZ = profileZ * (1 - underBridgeDeck) + maxUnder * underBridgeDeck;
        }
      }

      // Blend profile cleanly: 100% carved inside waterline + cut bank, tapering smoothly across back-slope
      const carveStrength = Math.max(
        1 - smoothstep(localHW + 0.3, bankTopDist + 0.8, absD),
        channelWeight * 0.85
      ) * safeY * chapelSafe * (1 - bridgeApproach * 0.85);

      // In outer gorge mouths, only carve DOWN into the canyon floor (never lower high cliff walls >= 2.2 m)
      const cliffWallProtect = gorgeTight * smoothstep(1.3, 2.8, workingFinal) * smoothstep(localHW + 0.4, localHW + 2.8, absD);
      const finalWeight = clamp(carveStrength * (1 - cliffWallProtect), 0, 1);

      let nextFinal = workingFinal * (1 - finalWeight) + profileZ * finalWeight;
      // Never push high cliff plateaus down near river mouths
      if (wy < 92 || wy > 136) {
        nextFinal = Math.max(nextFinal, -0.32);
      }

      if (Math.abs(nextFinal - curFinal) > 0.002) {
        const newBase = nextFinal - lift[idx] + dig[idx];
        terrain.heights[r][c] = Math.round(newBase * 100) / 100;
      }
    }
  }
}

function sculptMountainCliffs(terrain, lift, dig) {
  // Reshape outer west, east, and SW/SE corner mountain slopes into calm, natural forested
  // plateaus tucked cleanly behind the 3D modular cliff walls (preserving all river channels,
  // bluffs, walkable routes, farm terrace, chapel hill, and outer elevation checks >= 3.5 m).
  const rows = terrain.heights.length;
  const cols = terrain.heights[0].length;

  for (let r = 0; r < rows; r++) {
    const wy = r / GRID_DENSITY;
    for (let c = 0; c < cols; c++) {
      const wx = c / GRID_DENSITY;
      const idx = r * cols + c;
      const curFinal = terrain.heights[r][c] + lift[idx] - dig[idx];

      // Stay well clear of the river channel & clay river bluffs
      const cy = approxCreekCenterY(wx);
      const riverClear = smoothstep(10.5, 22.0, Math.abs(wy - cy));
      if (riverClear <= 0.001) continue;

      // Stay well clear of chapel hill (183, 142) and farm terrace (52, 165)
      const chapelDist = Math.hypot((wx - 183) / 16, (wy - 142) / 14);
      const chapelClear = smoothstep(0.90, 1.45, chapelDist);

      // Organic contour undulation so the plateau rim follows natural canyon bays & spurs
      const rimWave =
        (fbm2d(wx * 0.045, wy * 0.045, 3109, 3) - 0.5) * 4.5 +
        (fbm2d(wx * 0.11, wy * 0.11, 3203, 2) - 0.5) * 1.8;

      // West & East outer forest plateaus (calm ~4.6..5.2 m behind the 3D cliff faces)
      const westPlateau = 1 - smoothstep(12.5, 22.5, wx + rimWave * 0.65);
      const eastPlateau = smoothstep(197.5, 207.5, wx + rimWave * 0.65);

      // SW & SE foreground corner backing terraces (stay clear of central road clearing X=78..142)
      const swCorner = smoothstep(228, 245, wy + rimWave * 0.5) * (1 - smoothstep(48, 72, wx + rimWave * 0.5));
      const seCorner = smoothstep(228, 245, wy + rimWave * 0.5) * smoothstep(148, 172, wx + rimWave * 0.5);

      // Pull down any leftover lumpy heightmap foothills spilling into the valley just in front of cliffs
      const westZone = 1 - smoothstep(20, 32, wx);
      const eastZone = smoothstep(188, 200, wx);
      const southZone = smoothstep(222, 238, wy) * (1 - smoothstep(74, 86, wx) * (1 - smoothstep(134, 146, wx)));
      const zoneMask = clamp(Math.max(westZone, eastZone, southZone), 0, 1) * riverClear * chapelClear;
      if (zoneMask <= 0.001) continue;

      const plateauAmt = clamp(Math.max(westPlateau, eastPlateau, swCorner * 0.85, seCorner * 0.85), 0, 1);
      const gentleRoll =
        (fbm2d(wx * 0.04, wy * 0.04, 3407, 3) - 0.5) * 0.65 +
        (fbm2d(wx * 0.12, wy * 0.12, 3511, 2) - 0.5) * 0.22;

      // Valley edge floor right at the foot of the cliffs (~0.25..0.95 m depending on northness)
      const northBase = smoothstep(210, 35, wy) * 0.65 + 0.18;
      const targetPlateauH = 4.85 + gentleRoll;
      const targetFinal = northBase * (1 - plateauAmt) + targetPlateauH * plateauAmt;

      // Blend cleanly in the outer cliff corridor without disturbing inner valley slopes
      const nextFinal = curFinal * (1 - zoneMask) + targetFinal * zoneMask;
      const clampedFinal = Math.max(-0.25, nextFinal);
      const newBase = clampedFinal - lift[idx] + dig[idx];
      terrain.heights[r][c] = Math.round(newBase * 100) / 100;
    }
  }
}

function buildRiverPoints() {
  // Sample the exact Catmull-Rom meandering river centerline every 1.5 m with generous ribbon width (22 m)
  // so the sculpted meandering banks always define 100% of the irregular shoreline with zero straight clipping.
  const points = [];
  let prevSurface = Infinity;
  const step = 1.5;
  for (let x = 0; x <= MAP_W + 1e-6; x += step) {
    const cx = Math.min(MAP_W, Math.round(x * 100) / 100);
    const cy = Math.round(meanderCenterY(cx) * 100) / 100;
    const rawSurf = Math.round(riverSurfaceAtX(cx) * 1000) / 1000;
    const surf = Math.min(prevSurface, rawSurf);
    prevSurface = surf;
    points.push([cx, cy, surf, 22.0]);
  }
  if (points[points.length - 1][0] < MAP_W) {
    const cy = Math.round(meanderCenterY(MAP_W) * 100) / 100;
    const rawSurf = Math.round(riverSurfaceAtX(MAP_W) * 1000) / 1000;
    points.push([MAP_W, cy, Math.min(prevSurface, rawSurf), 22.0]);
  }
  return points;
}

function formatTerrainJson(terrain) {
  const parts = [];
  parts.push(`  "covers": [\n${terrain.covers.map((c) => `    ${JSON.stringify(c)}`).join(",\n")}\n  ]`);
  if (terrain.tint) {
    parts.push(`  "tint": ${JSON.stringify(terrain.tint)}`);
  }
  if (terrain.water) {
    const w = terrain.water;
    const riversStr = w.rivers
      .map((r) => `      { "points": ${JSON.stringify(r.points)} }`)
      .join(",\n");
    parts.push(
      `  "water": {\n    "color": ${JSON.stringify(w.color)},\n    "clarity": ${w.clarity},\n    "ripple": ${w.ripple},\n    "rivers": [\n${riversStr}\n    ]\n  }`
    );
  }
  if (terrain.stamps) {
    parts.push(`  "stamps": [\n${terrain.stamps.map((s) => `    ${JSON.stringify(s)}`).join(",\n")}\n  ]`);
  }
  parts.push(`  "heights": [\n${terrain.heights.map((row) => `    ${JSON.stringify(row)}`).join(",\n")}\n  ]`);
  return `{\n${parts.join(",\n")}\n}\n`;
}

function distToPolyline(px, py, pts) {
  let bestDist = Infinity;
  let bestHalfW = 5;
  let bestSigned = 0;
  for (let k = 0; k < pts.length - 1; k++) {
    const [x0, y0, w0] = pts[k];
    const [x1, y1, w1] = pts[k + 1];
    const vx = x1 - x0;
    const vy = y1 - y0;
    const l2 = vx * vx + vy * vy;
    const t = l2 > 0 ? clamp(((px - x0) * vx + (py - y0) * vy) / l2, 0, 1) : 0;
    const cx = x0 + vx * t;
    const cy = y0 + vy * t;
    const dx = px - cx;
    const dy = py - cy;
    const d = Math.hypot(dx, dy);
    if (d < bestDist) {
      bestDist = d;
      bestHalfW = w0 + (w1 - w0) * t;
      const len = Math.sqrt(l2) || 1;
      bestSigned = (dx * -vy + dy * vx) / len;
    }
  }
  return { dist: bestDist, halfW: bestHalfW, signed: bestSigned };
}

function distToRiver(px, py, riverPts) {
  let bestDist = Infinity;
  let bestSurf = -0.35;
  let bestSignedY = 0;
  for (let k = 0; k < riverPts.length - 1; k++) {
    const [x0, y0, s0] = riverPts[k];
    const [x1, y1, s1] = riverPts[k + 1];
    const vx = x1 - x0;
    const vy = y1 - y0;
    const l2 = vx * vx + vy * vy;
    const t = l2 > 0 ? clamp(((px - x0) * vx + (py - y0) * vy) / l2, 0, 1) : 0;
    const cx = x0 + vx * t;
    const cy = y0 + vy * t;
    const d = Math.hypot(px - cx, py - cy);
    if (d < bestDist) {
      bestDist = d;
      bestSurf = s0 + (s1 - s0) * t;
      bestSignedY = py - cy;
    }
  }
  return { dist: bestDist, surface: bestSurf, signedY: bestSignedY };
}

async function buildTerrainAndMasks() {
  const gameDir = join(REPO, "games/byliny");
  const terrainPath = join(gameDir, "terrain.json");
  const terrain = JSON.parse(readFileSync(terrainPath, "utf8"));
  const baseHeightsPath = join(HERE, "terrain_base_heights.json");
  terrain.heights = JSON.parse(readFileSync(baseHeightsPath, "utf8"));

  const { lift, dig, rows, cols } = computeStampDeltas(gameDir, terrain);
  const denseCenterline = buildDenseCenterline(0.5);
  sculptMeanderingRiver(terrain, lift, dig, denseCenterline);
  sculptMountainCliffs(terrain, lift, dig);
  const finalH = buildFinalHeights(terrain, lift, dig);

  const riverPts = buildRiverPoints();

  terrain.covers = [
    { material: "grass" },
    { material: "road", mask: "terrain/road.png" },
    { material: "river_sand", mask: "terrain/river_sand.png" },
    { material: "pebble", mask: "terrain/pebble.png" },
    { material: "river_clay", mask: "terrain/river_clay.png" },
    { material: "cliff_rock", mask: "terrain/cliff_rock.png" },
  ];
  terrain.tint = "terrain/tint.png";
  terrain.water = {
    color: "#36535b",
    clarity: 0.94,
    ripple: 0.56,
    rivers: [{ points: riverPts }],
  };

  writeFileSync(terrainPath, formatTerrainJson(terrain), "utf8");

  const mainTract = [
    [101, 262, 2.5],
    [103, 246, 2.7],
    [105, 232, 2.5],
    [108, 218, 2.7],
    [112, 202, 3.6],
    [117, 186, 2.8],
    [120, 168, 2.5],
    [120, 148, 2.6],
    [120, 134, 2.4],
    [120, 118, 2.4],
    [118, 100, 3.0],
    [114, 82, 2.7],
    [111, 64, 2.8],
    [110, 46, 2.8],
    [110, 28, 2.6],
    [110, 12, 2.5],
  ];

  const westBranch = [
    [108, 208, 1.8],
    [92, 198, 1.5],
    [77, 184, 1.4],
    [66, 168, 1.8],
    [62, 152, 1.6],
    [60, 135, 1.5],
    [59, 120, 2.3],
    [61, 102, 1.4],
    [66, 84, 1.3],
    [76, 68, 1.5],
    [92, 56, 1.7],
    [108, 52, 2.0],
  ];

  const eastBranch = [
    [116, 196, 1.4],
    [134, 188, 1.1],
    [152, 178, 1.0],
    [166, 165, 1.0],
    [176, 150, 1.3],
    [175, 142, 1.5],
    [158, 143, 1.0],
    [140, 146, 1.1],
    [122, 148, 1.4],
  ];

  const campSpurs = [
    [
      [117, 99, 1.8],
      [104, 98, 1.5],
      [94, 98, 1.8],
    ],
    [
      [118, 98, 1.8],
      [132, 97, 1.5],
      [144, 98, 1.8],
    ],
  ];

  const clearings = [
    { cx: 113, cy: 199, rx: 6.5, ry: 5.5, strength: 0.84 },
    { cx: 63, cy: 158, rx: 7.0, ry: 6.0, strength: 0.80 },
    { cx: 95, cy: 98, rx: 8.5, ry: 5.5, strength: 0.78 },
    { cx: 143, cy: 98, rx: 9.0, ry: 5.5, strength: 0.78 },
    { cx: 110, cy: 52, rx: 8.5, ry: 5.0, strength: 0.80 },
  ];

  const cliffFpPath = join(REPO, "art/byliny/environment/cliffs/cliff_footprints.json");
  const riverRockFpPath = join(REPO, "art/byliny/environment/river_rocks/river_rock_footprints.json");
  const forestFpPath = join(REPO, "art/byliny/environment/forest/forest_footprints.json");
  const riverFloraFpPath = join(REPO, "art/byliny/environment/river_flora/river_flora_footprints.json");
  const cliffFootprints = [
    ...(existsSync(cliffFpPath) ? JSON.parse(readFileSync(cliffFpPath, "utf8")) : []),
    ...(existsSync(riverRockFpPath) ? JSON.parse(readFileSync(riverRockFpPath, "utf8")) : []),
    ...(existsSync(forestFpPath) ? JSON.parse(readFileSync(forestFpPath, "utf8")) : []),
    ...(existsSync(riverFloraFpPath) ? JSON.parse(readFileSync(riverFloraFpPath, "utf8")) : []),
  ];

  const roadMask = Buffer.alloc(MASK_W * MASK_H);
  const sandMask = Buffer.alloc(MASK_W * MASK_H);
  const pebbleMask = Buffer.alloc(MASK_W * MASK_H);
  const clayMask = Buffer.alloc(MASK_W * MASK_H);
  const rockMask = Buffer.alloc(MASK_W * MASK_H);
  const tintBuf = Buffer.alloc(MASK_W * MASK_H * 4);

  for (let row = 0; row < MASK_H; row++) {
    const wy = ((row + 0.5) / MASK_H) * MAP_H;
    for (let col = 0; col < MASK_W; col++) {
      const wx = ((col + 0.5) / MASK_W) * MAP_W;
      const idx = row * MASK_W + col;

      const edgeNoise = (fbm2d(wx * 0.09, wy * 0.09, 101, 4) - 0.5) * 2.8
        + (fbm2d(wx * 0.28, wy * 0.28, 202, 3) - 0.5) * 1.2;

      const m = distToPolyline(wx, wy, mainTract);
      const w = distToPolyline(wx, wy, westBranch);
      const e = distToPolyline(wx, wy, eastBranch);
      const s1 = distToPolyline(wx, wy, campSpurs[0]);
      const s2 = distToPolyline(wx, wy, campSpurs[1]);

      let roadVal = 0;
      for (const seg of [m, w, e, s1, s2]) {
        const d = seg.dist + edgeNoise * 0.45;
        const fade = clamp(seg.halfW * 0.48, 0.65, 1.3);
        const v = 1 - smoothstep(seg.halfW - fade * 0.7, seg.halfW + fade, d);
        if (v > roadVal) roadVal = v;
      }

      for (const c of clearings) {
        const wxn = wx + (fbm2d(wx * 0.11, wy * 0.11, 707, 3) - 0.5) * 4.5;
        const wyn = wy + (fbm2d(wx * 0.11 + 19, wy * 0.11 + 7, 808, 3) - 0.5) * 4.0;
        const nd = Math.hypot((wxn - c.cx) / c.rx, (wyn - c.cy) / c.ry);
        const v = (1 - smoothstep(0.55, 1.12, nd)) * c.strength;
        if (v > roadVal) roadVal = v;
      }

      const z = sampleFlatGrid(finalH, cols, rows, wx, wy);
      const zx = sampleFlatGrid(finalH, cols, rows, wx + 0.75, wy) - sampleFlatGrid(finalH, cols, rows, wx - 0.75, wy);
      const zy = sampleFlatGrid(finalH, cols, rows, wx, wy + 0.75) - sampleFlatGrid(finalH, cols, rows, wx, wy - 0.75);
      const slopeDeg = Math.atan(Math.hypot(zx, zy) / 1.5) * (180 / Math.PI);

      const steepFade = 1 - smoothstep(14, 24, slopeDeg);
      roadVal *= steepFade;

      const river = distToRiver(wx, wy, riverPts);
      const aboveWater = z - river.surface;
      const nearBridge = Math.abs(wx - 120) < 6 && wy > 115 && wy < 137;

      if (river.dist < 9 && aboveWater < (nearBridge ? 0.12 : 0.08)) {
        roadVal *= smoothstep(-0.08, nearBridge ? 0.14 : 0.12, aboveWater);
      }

      const breakup = fbm2d(wx * 0.22, wy * 0.22, 303, 3);
      if (roadVal > 0.12 && roadVal < 0.88) {
        roadVal = clamp(roadVal + (breakup - 0.5) * 0.34, 0, 1);
      }
      roadMask[idx] = Math.round(clamp(roadVal, 0, 1) * 255);

      // --- Layered natural woodland-river materials: dark wet cobble bed + warm eroded earth banks +
      //     minimal damp silt eddies (no bright sandy beach strip!) ---
      let sandVal = 0;
      let pebbleVal = 0;
      let clayVal = 0;

      if (river.dist < 15.0) {
        const shoreNoise = (fbm2d(wx * 0.16, wy * 0.16, 909, 4) - 0.5) * 0.22
          + (fbm2d(wx * 0.48, wy * 0.48, 955, 2) - 0.5) * 0.10;
        const barNoise = fbm2d(wx * 0.095, wy * 0.095, 1411, 4);
        const clusterNoise = fbm2d(wx * 0.24, wy * 0.24, 1523, 3);
        const microBreak = fbm2d(wx * 0.58, wy * 0.58, 1733, 2) - 0.5;
        const cascBoost = cascadeIntensityAtX(wx);

        // 1. Dark wet 3D river cobbles: continuous across the whole submerged bed, cascades, ford,
        //    and wet waterline rim (0..0.28 m above water) so pale boulders & white foam pop crisply!
        const fordDist = Math.hypot((wx - 58.5) / 10.5, (wy - 120.5) / 12.0);
        const fordZone = 1 - smoothstep(0.42, 1.12, fordDist + (clusterNoise - 0.5) * 0.28);

        const inChannel = 1 - smoothstep(4.2, 8.2, river.dist + shoreNoise * 3.8);
        const underwaterBed = 1 - smoothstep(-0.04, 0.22 - fordZone * 0.16, aboveWater + shoreNoise * 0.55);
        const rimCobbles =
          (1 - smoothstep(0.05, 0.30, Math.abs(aboveWater + shoreNoise * 0.35))) *
          (1 - smoothstep(4.5, 8.0, river.dist)) *
          smoothstep(0.32, 0.72, clusterNoise);

        const bedCobbleStrength = clamp(
          0.74 + barNoise * 0.18 + cascBoost * 0.18 - fordZone * 0.34,
          0.32,
          0.95
        );
        const rawPebble = Math.max(
          inChannel * underwaterBed * bedCobbleStrength * (1 - fordZone * 0.52),
          fordZone * (1 - smoothstep(-0.08, 0.04, aboveWater + shoreNoise * 0.15)) * 0.44,
          rimCobbles * 0.68 * (1 - fordZone * 0.85)
        );
        pebbleVal = clamp(rawPebble, 0, 0.95) * (1 - smoothstep(26, 38, slopeDeg));
        if (nearBridge && aboveWater > 0.22) {
          pebbleVal *= 1 - smoothstep(0.22, 0.36, aboveWater);
        }

        // 2. Subtle damp river silt in calm pockets + smooth warm wet-sand/gravel transition ramps & bed at the Western Ford
        //    so the dirt track enters the shallow sunlit ford naturally without a dark speckled pebble wall!
        const gentleSilt = 1 - smoothstep(10, 18, slopeDeg);
        const siltPatch = smoothstep(0.56, 0.84, barNoise) * (1 - cascBoost * 0.85) * (1 - fordZone * 0.6);
        const siltH = 1 - smoothstep(-0.02, 0.11, aboveWater + shoreNoise * 0.5);
        const fordRampSand =
          fordZone *
          (1 - smoothstep(0.14, 0.52, aboveWater + shoreNoise * 0.22)) *
          0.78;
        sandVal = Math.max(inChannel * siltH * gentleSilt * siltPatch * 0.34, fordRampSand);
        if (nearBridge && aboveWater > 0.16) {
          sandVal *= 1 - smoothstep(0.16, 0.28, aboveWater);
        }

        // 3. Rugged broken-up eroded brown woodland earth banks: concentrates on steep cut banks &
        //    rocky bluffs with jagged mossy grass tongues overhanging unevenly right to the waterline!
        const clayBand = 1 - smoothstep(6.2, 11.4, river.dist);
        const bankPatch = fbm2d(wx * 0.075, wy * 0.075, 1613, 3);
        const turfTongue = fbm2d(wx * 0.19, wy * 0.19, 1789, 3);
        const lipBreak = (clusterNoise - 0.5) * 12.5 + microBreak * 8.5 + (bankPatch - 0.5) * 9.0;
        const bankHeightBand =
          smoothstep(-0.08, 0.05, aboveWater + shoreNoise * 0.22) *
          (1 - smoothstep(0.72, 1.48, aboveWater + (turfTongue - 0.5) * 0.52));
        const steepCut = smoothstep(14.5, 25.0, slopeDeg + lipBreak);
        const waterlineCut =
          smoothstep(12.5, 21.5, slopeDeg + lipBreak * 0.65) *
          (1 - smoothstep(0.16, 0.68, Math.abs(aboveWater - 0.24)));
        const pocketKeep = smoothstep(0.28, 0.64, bankPatch + (slopeDeg - 16) * 0.025);
        clayVal =
          clayBand *
          bankHeightBand *
          pocketKeep *
          clamp(Math.max(steepCut, waterlineCut * 0.84), 0, 1) *
          (1 - fordZone * 0.86);

        if (nearBridge && (wy < 118.5 || wy > 133.5)) {
          clayVal *= 1 - smoothstep(0.18, 0.34, aboveWater);
        }

        // Let dark wet cobbles peek through cleanly at the very waterline foot of eroded banks
        const toeWash = 1 - smoothstep(-0.05, 0.14, aboveWater);
        if (clayVal > 0.22) {
          const drop = 1 - smoothstep(0.22, 0.72, clayVal) * (1 - toeWash * 0.62);
          sandVal *= drop;
          pebbleVal *= drop;
        }
        clayVal *= 1 - toeWash * 0.42;
      }

      sandMask[idx] = Math.round(clamp(sandVal, 0, 1) * 255);
      pebbleMask[idx] = Math.round(clamp(pebbleVal, 0, 1) * 255);
      clayMask[idx] = Math.round(clamp(clayVal, 0, 1) * 255);

      // --- Mountain cliff rock mask: 0 now that real 3D Blender cliff models replace stretched
      //     heightmap rock wallpaper — outer terrain stays clean mossy forest grass! ---
      const rockVal = 0;
      rockMask[idx] = 0;

      // --- Macro tint map (128 = 1.0 neutral) ---
      const northness = smoothstep(235, 30, wy);
      let tr = 1.04 * (1 - northness) + 0.87 * northness;
      let tg = 1.01 * (1 - northness) + 0.92 * northness;
      let tb = 0.94 * (1 - northness) + 1.01 * northness;

      const macroA = fbm2d(wx * 0.035, wy * 0.035, 404, 4) - 0.5;
      const macroB = fbm2d(wx * 0.09, wy * 0.09, 505, 3) - 0.5;
      tr *= 1 + macroA * 0.16 + macroB * 0.07;
      tg *= 1 + macroA * 0.13 + macroB * 0.06;
      tb *= 1 + macroA * 0.08 + macroB * 0.04;

      if (roadVal > 0.45 && m.dist < m.halfW) {
        const rutJitter = (fbm2d(wx * 0.14, wy * 0.14, 606, 2) - 0.5) * 0.6;
        const rutPresence = smoothstep(0.30, 0.70, fbm2d(wx * 0.05, wy * 0.05, 650, 2));
        const off = m.signed + rutJitter;
        const rutL = Math.exp(-((off + 0.82) ** 2) / 0.28);
        const rutR = Math.exp(-((off - 0.82) ** 2) / 0.28);
        const rut = Math.max(rutL, rutR) * smoothstep(0.45, 0.9, roadVal) * rutPresence;
        tr *= 1 - rut * 0.08;
        tg *= 1 - rut * 0.09;
        tb *= 1 - rut * 0.10;
        const center = Math.exp(-(off ** 2) / 0.65) * smoothstep(0.5, 0.9, roadVal);
        tr *= 1 + center * 0.04;
        tg *= 1 + center * 0.03;
        tb *= 1 + center * 0.01;
      }

      // Riverbank atmosphere & palette harmony (bridges reference mossy green into valley autumn-olive):
      // 1) Damp deep woodland moss-green grass hugging the riverbanks (from overview_v1.jpg!)
      // 2) Subtle cool deep riverbed shadow underwater so white foam & pale granite boulders pop
      // 3) Subtle damp darkening on steep undercut earth bluffs
      let creekShade = 0;
      if (river.dist < 16.5) {
        const mossWave = 0.65 + 0.55 * fbm2d(wx * 0.08, wy * 0.08, 1811, 3);
        const grassOnly = (1 - clamp(roadVal * 1.1 + clayVal * 0.9 + pebbleVal * 0.85, 0, 1));
        const bankMossZone =
          (1 - smoothstep(4.2, 15.0, river.dist + (macroB * 3.8))) *
          smoothstep(0.04, 0.36, aboveWater) *
          grassOnly *
          clamp(mossWave, 0.30, 1.0);
        tr *= 1 - bankMossZone * 0.20;
        tg *= 1 + bankMossZone * 0.09;
        tb *= 1 - bankMossZone * 0.13;

        const bluffShade = clayVal * smoothstep(18, 38, slopeDeg);
        tr *= 1 - bluffShade * 0.06;
        tg *= 1 - bluffShade * 0.08;
        tb *= 1 - bluffShade * 0.10;

        const fordLight = 1 - smoothstep(4.0, 9.5, Math.hypot((wx - 58.2) / 1.1, wy - 120.5));
        creekShade = smoothstep(0.18, -0.45, aboveWater) * (1 - smoothstep(6.5, 12.5, river.dist)) * (1 - fordLight * 0.85);
        tr *= (1 - creekShade * 0.11) * (1 + fordLight * 0.14);
        tg *= (1 - creekShade * 0.07) * (1 + fordLight * 0.12);
        tb *= (1 - creekShade * 0.04) * (1 + fordLight * 0.08);
      }

      const highEdge = smoothstep(1.2, 3.6, z);
      const edgeWood = Math.max(smoothstep(34, 10, wx), smoothstep(186, 210, wx), highEdge * 0.75);
      // Do not crush bare rock faces under forest-edge darkening so shaded west cliffs stay crisp & readable
      const woodDarken = edgeWood * (1 - rockVal * 0.92);
      tr *= 1 - woodDarken * 0.22;
      tg *= 1 - woodDarken * 0.18;
      tb *= 1 - woodDarken * 0.14;

      // Subtle vertical weathering on cliff rock + gentle sky bounce on the shadowed west cliff wall
      if (rockVal > 0.05) {
        const baseDamp = (1 - smoothstep(0.5, 2.6, z)) * rockVal;
        const crestSun = smoothstep(2.6, 5.8, z) * rockVal;
        const westShadowLift = (1 - smoothstep(22, 38, wx)) * rockVal * 0.08;
        tr *= 1 - baseDamp * 0.05 + crestSun * 0.05 + westShadowLift;
        tg *= 1 - baseDamp * 0.04 + crestSun * 0.04 + westShadowLift;
        tb *= 1 - baseDamp * 0.03 + crestSun * 0.02 + westShadowLift * 1.1;
      }

      const farmDist = Math.hypot((wx - 62) / 18, (wy - 160) / 15);
      const scorch = 1 - smoothstep(0.30, 1.10, farmDist + (macroB * 0.55));
      tr *= 1 - scorch * 0.20;
      tg *= 1 - scorch * 0.22;
      tb *= 1 - scorch * 0.21;

      // Soft contact shadow darkening along the foot of placed 3D cliff walls & boulders
      let cliffContact = 0;
      for (let k = 0; k < cliffFootprints.length; k++) {
        const fp = cliffFootprints[k];
        const dx = wx - fp.cx;
        const dy = wy - fp.cy;
        if (Math.abs(dx) > fp.padR || Math.abs(dy) > fp.padR) continue;
        const lx = dx * fp.cos + dy * fp.sin;
        const ly = -dx * fp.sin + dy * fp.cos;
        const ex = Math.max(0, Math.abs(lx) - fp.hx);
        const ey = Math.max(0, Math.abs(ly) - fp.hy);
        const d = Math.hypot(ex, ey);
        const s = (1 - smoothstep(0.0, fp.skirt, d)) * fp.strength;
        if (s > cliffContact) cliffContact = s;
      }
      if (cliffContact > 0.005) {
        tr *= 1 - cliffContact * 0.24;
        tg *= 1 - cliffContact * 0.22;
        tb *= 1 - cliffContact * 0.18;
      }

      const skyOcc = clamp(1 - creekShade * 0.10 - clayVal * 0.07 - woodDarken * 0.20 - cliffContact * 0.22, 0.56, 1);

      tintBuf[idx * 4] = clamp(Math.round(tr * 128), 64, 176);
      tintBuf[idx * 4 + 1] = clamp(Math.round(tg * 128), 64, 176);
      tintBuf[idx * 4 + 2] = clamp(Math.round(tb * 128), 64, 176);
      tintBuf[idx * 4 + 3] = clamp(Math.round(skyOcc * 255), 130, 255);
    }
  }

  const terrainDir = join(gameDir, "terrain");
  mkdirSync(terrainDir, { recursive: true });
  await Promise.all([
    sharp(roadMask, { raw: { width: MASK_W, height: MASK_H, channels: 1 } })
      .png()
      .toFile(join(terrainDir, "road.png")),
    sharp(sandMask, { raw: { width: MASK_W, height: MASK_H, channels: 1 } })
      .png()
      .toFile(join(terrainDir, "river_sand.png")),
    sharp(pebbleMask, { raw: { width: MASK_W, height: MASK_H, channels: 1 } })
      .png()
      .toFile(join(terrainDir, "pebble.png")),
    sharp(clayMask, { raw: { width: MASK_W, height: MASK_H, channels: 1 } })
      .png()
      .toFile(join(terrainDir, "river_clay.png")),
    sharp(rockMask, { raw: { width: MASK_W, height: MASK_H, channels: 1 } })
      .png()
      .toFile(join(terrainDir, "cliff_rock.png")),
    sharp(tintBuf, { raw: { width: MASK_W, height: MASK_H, channels: 4 } })
      .png()
      .toFile(join(terrainDir, "tint.png")),
  ]);
}

async function main() {
  const onlyRock = process.argv.includes("--rock-only");
  const masksOnly = process.argv.includes("--masks-only");
  const matRoot = join(REPO, "games/byliny/materials");
  const stats = {};
  if (!onlyRock && !masksOnly) {
    stats.grass = await buildMaterial(join(HERE, "materials/grass_raw.jpg"), join(matRoot, "grass"), {
      seed: 20261202,
      equalize: 0.40,
      lumHeightWeight: 0.75,
      relief: 0.30,
      roughMin: 0.94,
      roughMax: 1.0,
      aoMin: 0.86,
    });
    stats.road = await buildMaterial(join(HERE, "materials/road_raw.jpg"), join(matRoot, "road"), {
      seed: 20261203,
      equalize: 0.40,
      lumHeightWeight: 1.05,
      relief: 0.55,
      roughMin: 0.89,
      roughMax: 0.99,
      aoMin: 0.82,
    });
    stats.river_sand = await buildMaterial(join(HERE, "materials/river_sand_raw.jpg"), join(matRoot, "river_sand"), {
      seed: 20261205,
      colorScale: [0.66, 0.66, 0.64],
      equalize: 0.25,
      lumHeightWeight: 0.70,
      clumpWeight: 0.10,
      fineWeight: 0.02,
      relief: 0.36,
      normalBlur: 2,
      roughMin: 0.90,
      roughMax: 0.99,
      aoMin: 0.88,
    });
    stats.pebble = await buildPebbleMaterial(join(HERE, "materials/pebble_raw.jpg"), join(matRoot, "pebble"), {
      seed: 20261204,
      colorScale: [0.80, 0.83, 0.86],
      equalize: 0.30,
      relief: 2.6,
      normalBlur: 1,
      aoNear: 5,
      aoFar: 18,
      cavityGain: 3.0,
      roughMin: 0.54,
      roughMax: 0.96,
      aoMin: 0.30,
    });
    stats.river_clay = await buildMaterial(join(HERE, "materials/river_clay_raw.jpg"), join(matRoot, "river_clay"), {
      seed: 20261206,
      colorScale: [1.08, 0.94, 0.80],
      equalize: 0.30,
      lumHeightWeight: 1.55,
      clumpWeight: 0.09,
      fineWeight: 0.05,
      relief: 2.3,
      normalBlur: 1,
      aoNear: 4,
      aoFar: 18,
      cavityGain: 3.4,
      roughMin: 0.84,
      roughMax: 0.99,
      aoMin: 0.34,
    });
  }
  if (!masksOnly) {
    stats.cliff_rock = await buildMaterial(join(HERE, "materials/cliff_rock_raw.jpg"), join(matRoot, "cliff_rock"), {
      seed: 20261207,
      colorScale: [0.96, 0.95, 0.92],
      equalize: 0.22,
      lumHeightWeight: 1.45,
      clumpWeight: 0.14,
      fineWeight: 0.015,
      relief: 1.05,
      normalBlur: 3,
      aoNear: 6,
      aoFar: 24,
      cavityGain: 1.6,
      roughMin: 0.88,
      roughMax: 0.99,
      aoMin: 0.64,
    });
  }
  await buildTerrainAndMasks();
  console.log("Normal tilt means:", JSON.stringify(stats));
  console.log("Built 6 materials (grass, road, river_sand, pebble, river_clay, cliff_rock) + river bluffs + mountain cliffs + 5 masks & tint");
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
