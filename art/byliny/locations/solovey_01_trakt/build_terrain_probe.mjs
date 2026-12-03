import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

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
  const seamless = await prepareSeamlessRgb(rawPath, opts);
  const n = MAT_SIZE * MAT_SIZE;
  const sLum = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    sLum[i] = (0.299 * seamless[i * 3] + 0.587 * seamless[i * 3 + 1] + 0.114 * seamless[i * 3 + 2]) / 255;
  }
  const medLum = boxBlurPeriodic(sLum, MAT_SIZE, 16);
  const wideLum = boxBlurPeriodic(sLum, MAT_SIZE, 48);

  // Detect dark stone-edge crevices and flat damp sand background (keep mossy spots on stone tops convex)
  const isBackground = new Uint8Array(n);
  for (let i = 0; i < n; i++) {
    const r = seamless[i * 3] / 255;
    const g = seamless[i * 3 + 1] / 255;
    const b = seamless[i * 3 + 2] / 255;
    const l = sLum[i];
    const isCrevice = l < 0.255 || l < medLum[i] - 0.062;
    const sandDist = Math.hypot(r - 0.375, g - 0.355, b - 0.312);
    const isSand = sandDist < 0.046 && l < 0.41 && Math.abs(l - medLum[i]) < 0.036;
    if (isCrevice || isSand) {
      isBackground[i] = 1;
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

function riverSurfaceAtX(x) {
  if (x <= 46) return -0.24 - 0.03 * (x / 46);
  if (x <= 64) return -0.27 - 0.02 * ((x - 46) / 18);
  if (x <= 66) return -0.29 - 0.01 * ((x - 64) / 2);
  if (x <= 69) return -0.30 - 0.07 * ((x - 66) / 3);
  if (x <= 74) return -0.37 - 0.015 * ((x - 69) / 5);
  if (x <= 135) return -0.385 - 0.025 * ((x - 74) / 61);
  return -0.41 - 0.04 * ((x - 135) / (MAP_W - 135));
}

function riverWidthAtX(x) {
  // Wide enough that the sculpted terrain valley — never an artificial straight ribbon clip —
  // defines 100% of the water's organic shoreline.
  if (x >= 46 && x <= 72) return 20.0;
  return 18.0;
}

function smoothFordSill(terrain, lift, dig) {
  const rows = terrain.heights.length;
  const cols = terrain.heights[0].length;
  const fordCenterY = (x) => 115.0 + ((x - 45) / 25) * 8.5;

  for (let r = 0; r < rows; r++) {
    const wy = r / GRID_DENSITY;
    if (wy < 110 || wy > 130) continue;
    for (let c = 0; c < cols; c++) {
      const wx = c / GRID_DENSITY;
      if (wx < 45 || wx > 71) continue;

      const idx = r * cols + c;
      const curFinal = terrain.heights[r][c] + lift[idx] - dig[idx];
      const cy = fordCenterY(wx);
      const bankWobble = (fbm2d(wx * 0.16, wy * 0.16, 2441, 2) - 0.5) * 2.2;
      const dy = Math.abs(wy - cy) + bankWobble * smoothstep(1.8, 4.0, Math.abs(wy - cy));

      const bankFade = 1 - smoothstep(2.2, 5.8, dy);
      if (bankFade <= 0) continue;

      const xBlend = smoothstep(45, 48, wx) * (1 - smoothstep(68, 71, wx));
      if (xBlend <= 0) continue;

      const fordCore = smoothstep(52, 55, wx) * (1 - smoothstep(62, 65, wx));
      const floorZ = -0.41 * (1 - fordCore) + -0.38 * fordCore;
      const digAmount = Math.max(0, curFinal - floorZ) * bankFade * xBlend;
      if (digAmount > 0.002) {
        const blendedFinal = curFinal - digAmount;
        const newBase = blendedFinal - lift[idx] + dig[idx];
        terrain.heights[r][c] = Math.round(newBase * 100) / 100;
      }
    }
  }
}

function approxCreekCenterY(x) {
  const anchors = [
    [0, 100.0],
    [15, 102.5],
    [30, 107.5],
    [45, 115.0],
    [60, 119.5],
    [75, 123.5],
    [95, 125.5],
    [120, 125.5],
    [140, 124.0],
    [160, 120.0],
    [180, 113.5],
    [200, 105.0],
    [220, 99.0],
  ];
  for (let i = 0; i < anchors.length - 1; i++) {
    const [x0, y0] = anchors[i];
    const [x1, y1] = anchors[i + 1];
    if (x <= x1) {
      const t = clamp((x - x0) / (x1 - x0), 0, 1);
      return y0 + (y1 - y0) * t;
    }
  }
  return 99.0;
}

function sculptRiverBluffs(terrain, lift, dig) {
  // Sculpt organic meandering shorelines and naturally eroded, segmented undercut river bluffs:
  // 1) Meandering bank undulation breaks ruler-straight channel edges into coves and sand spits.
  // 2) Segmented bluffs (human-scale 1.0-1.5 m above water, broad 16-20 m terrace back-slopes,
  //    eroded slumped notches and jagged protruding lips) replace artificial uniform dikes,
  //    while keeping all routes, bridge ramps, ford floor, and test elevations intact.
  const rows = terrain.heights.length;
  const cols = terrain.heights[0].length;

  const bluffs = [
    // 1. West ravine north bluff (facing camera directly)
    { x0: 8, x1: 43, fadeIn: 6, fadeOut: 7, side: -1, edgeDist: 3.3, crestDist: 5.2, tailDist: 18.0, height: 1.15, notchX: 26, notchW: 4.5, notchDepth: 0.80 },
    // 2. Central north clay bluff between ford and bridge (deep washout draw breaks it into two organic ledges)
    { x0: 74, x1: 107, fadeIn: 5, fadeOut: 6, side: -1, edgeDist: 3.1, crestDist: 5.0, tailDist: 17.5, height: 0.96, notchX: 90, notchW: 4.5, notchDepth: 0.86 },
    // 3. South undercut bluff below the chapel hill (east of bridge, blends into hill toe north of Y=135)
    { x0: 144, x1: 180, fadeIn: 6, fadeOut: 7, side: 1, edgeDist: 3.2, crestDist: 5.1, tailDist: 14.5, height: 0.88, notchX: 163, notchW: 4.5, notchDepth: 0.78 },
    // 4. Far east north bluff leading into the eastern ravine (facing camera directly)
    { x0: 174, x1: 216, fadeIn: 7, fadeOut: 4, side: -1, edgeDist: 3.2, crestDist: 5.1, tailDist: 18.0, height: 1.25, notchX: 196, notchW: 5.0, notchDepth: 0.76 },
  ];

  // Pass 1: C1-smooth organic shoreline undulation (zero hard clamps or thresholds)
  for (let r = 0; r < rows; r++) {
    const wy = r / GRID_DENSITY;
    if (wy < 92 || wy > 136) continue;
    const safeY = smoothstep(92, 95, wy) * (1 - smoothstep(133, 136, wy));
    if (safeY <= 0.001) continue;
    for (let c = 0; c < cols; c++) {
      const wx = c / GRID_DENSITY;
      if (wx < 8 || wx > 212) continue;

      // Stay clear of ford floor (45..70) and bridge approaches (111..131)
      const awayFord = 1 - smoothstep(43, 47, wx) * (1 - smoothstep(69, 73, wx));
      const awayBridge = 1 - smoothstep(109, 113, wx) * (1 - smoothstep(128, 132, wx));
      const safeX = awayFord * awayBridge * smoothstep(8, 12, wx) * (1 - smoothstep(208, 212, wx));
      if (safeX <= 0.001) continue;

      const cy = approxCreekCenterY(wx);
      const absDy = Math.abs(wy - cy);
      if (absDy < 3.1 || absDy > 9.8) continue;

      const idx = r * cols + c;
      const curFinal = terrain.heights[r][c] + lift[idx] - dig[idx];
      const surf = riverSurfaceAtX(wx);
      const above = curFinal - surf;
      if (above < -0.35 || above > 0.58) continue;

      // Starts smoothly at absDy = 3.1 and tapers out by 6.0 so shoreline curves gently without
      // digging detached puddles back behind the bank
      const shoreBand = smoothstep(3.1, 4.3, absDy) * (1 - smoothstep(4.8, 6.2, absDy));
      const heightBand = smoothstep(-0.32, -0.04, above) * (1 - smoothstep(0.20, 0.48, above));
      const wave =
        (fbm2d(wx * 0.095, wy * 0.095, 2111, 3) - 0.5) * 0.34 +
        (fbm2d(wx * 0.24, wy * 0.24, 2221, 2) - 0.5) * 0.12;
      const delta = wave * shoreBand * heightBand * safeX * safeY;
      if (Math.abs(delta) < 0.002) continue;

      const nextFinal = curFinal + delta;
      const newBase = nextFinal - lift[idx] + dig[idx];
      terrain.heights[r][c] = Math.round(newBase * 100) / 100;
    }
  }

  // Pass 2: C1-smooth additive segmented clay bluffs (tapers smoothly to 0 at toe & ends — zero grid steps)
  for (let r = 0; r < rows; r++) {
    const wy = r / GRID_DENSITY;
    if (wy < 76 || wy > 137) continue;
    const bluffSafeY = smoothstep(76, 80, wy) * (1 - smoothstep(134, 137, wy));
    if (bluffSafeY <= 0.001) continue;
    for (let c = 0; c < cols; c++) {
      const wx = c / GRID_DENSITY;
      const cy = approxCreekCenterY(wx);
      const dy = wy - cy;
      const idx = r * cols + c;
      const curFinal = terrain.heights[r][c] + lift[idx] - dig[idx];

      let bluffAdd = 0;
      for (const b of bluffs) {
        if (wx < b.x0 || wx > b.x1) continue;
        const alongX = smoothstep(b.x0, b.x0 + b.fadeIn, wx) * (1 - smoothstep(b.x1 - b.fadeOut, b.x1, wx));
        if (alongX <= 0) continue;

        // Slumped washout notch breaks the bluff into distinct natural eroded faces
        const notch = Math.exp(-(((wx - b.notchX) / b.notchW) ** 2));
        const notchRecess = notch * 1.35;
        const notchScale = 1 - notch * b.notchDepth;

        // Multi-scale irregular lip jitter (protruding earthy noses + recessed hollows)
        const bankJitter =
          (fbm2d(wx * 0.11, wy * 0.11, 1201, 3) - 0.5) * 2.0 +
          (fbm2d(wx * 0.28, wy * 0.28, 1259, 2) - 0.5) * 0.7 -
          notchRecess;
        const dist = dy * b.side + bankJitter;
        if (dist < b.edgeDist || dist > b.tailDist) continue;

        // Smooth cliff face from edgeDist -> crestDist (softer inside slumped notch),
        // then broad gentle terrace slope back into the meadow
        const localCrest = b.crestDist + notch * 1.4;
        const rise = smoothstep(b.edgeDist, localCrest, dist);
        const tail = 1 - smoothstep(localCrest + 0.8, b.tailDist, dist);
        const crestNoise =
          0.74 +
          0.38 * fbm2d(wx * 0.085, wy * 0.085, 1307, 3) +
          0.16 * (fbm2d(wx * 0.26, wy * 0.26, 1381, 2) - 0.5);
        const lobeSkew = 0.86 + 0.28 * smoothstep(b.x0, b.x1, wx);
        const add = b.height * alongX * notchScale * lobeSkew * rise * tail * crestNoise * bluffSafeY;
        if (add > bluffAdd) bluffAdd = add;
      }

      if (bluffAdd > 0.002) {
        // Reduce addition slightly on already high hillsides so bluffs blend naturally without over-lifting
        const capFade = 1 - smoothstep(0.6, 2.0, curFinal);
        const nextFinal = curFinal + bluffAdd * capFade;
        const newBase = nextFinal - lift[idx] + dig[idx];
        terrain.heights[r][c] = Math.round(newBase * 100) / 100;
      }
    }
  }

  // Pass 3: Smoothly fill the shallow bank hollow west of the north bridge abutment (from the
  // wide valley-floor stamp) so no detached puddle sits behind the sandy bank
  for (let r = 228; r <= 252; r++) {
    const wy = r / GRID_DENSITY;
    for (let c = 200; c <= 232; c++) {
      const wx = c / GRID_DENSITY;
      const g = Math.exp(-(((wx - 108.5) / 4.2) ** 2) - (((wy - 120.8) / 2.2) ** 2));
      if (g < 0.01) continue;
      terrain.heights[r][c] = Math.round((terrain.heights[r][c] + 0.14 * g) * 100) / 100;
    }
  }
}

function sculptMountainCliffs(terrain, lift, dig) {
  // Break up the uniform straight brush-stroke edges of the outer west/east mountain ridges and
  // southern flanking hills into organic rocky spurs, buttresses, recessed gullies and stepped crag
  // benches (C1-smooth, strictly clear of the river channel, walkable routes, farm terrace & chapel top).
  const rows = terrain.heights.length;
  const cols = terrain.heights[0].length;

  const snapBase = terrain.heights.map((row) => Float64Array.from(row));
  const sampleBase = (x, y) => {
    const gx = clamp(x * GRID_DENSITY, 0, cols - 1.001);
    const gy = clamp(y * GRID_DENSITY, 0, rows - 1.001);
    const ix = Math.floor(gx);
    const iy = Math.floor(gy);
    const fx = gx - ix;
    const fy = gy - iy;
    return (
      (snapBase[iy][ix] * (1 - fx) + snapBase[iy][ix + 1] * fx) * (1 - fy) +
      (snapBase[iy + 1][ix] * (1 - fx) + snapBase[iy + 1][ix + 1] * fx) * fy
    );
  };

  for (let r = 0; r < rows; r++) {
    const wy = r / GRID_DENSITY;
    for (let c = 0; c < cols; c++) {
      const wx = c / GRID_DENSITY;

      // Only touch outer west & east mountain zones and southern corner flanks
      const westZone = 1 - smoothstep(23, 33, wx);
      const eastZone = smoothstep(187, 197, wx);
      const swFlank = smoothstep(224, 240, wy) * (1 - smoothstep(68, 86, wx));
      const seFlank = smoothstep(224, 240, wy) * smoothstep(134, 152, wx);
      const sideWall = Math.max(westZone, eastZone);
      const mountainMask = Math.max(sideWall, swFlank * 0.7, seFlank * 0.7);
      if (mountainMask <= 0.001) continue;

      // Stay well clear of the river channel & banks so water flow and river bluffs stay untouched
      const cy = approxCreekCenterY(wx);
      const riverClear = smoothstep(10.5, 19.5, Math.abs(wy - cy));
      if (riverClear <= 0.001) continue;

      // Stay clear of chapel hill plateau (X 172..194, Y 132..152) and test points (30,165) & (190,165)
      const chapelDist = Math.hypot((wx - 183) / 15, (wy - 142) / 13);
      const chapelClear = smoothstep(0.85, 1.35, chapelDist);

      const effect = mountainMask * riverClear * chapelClear;
      if (effect <= 0.001) continue;

      // 1) Organic horizontal domain warp of the straight base cliff rim (protruding spurs & recessed gullies)
      //    Keep warp bounded inward so ridges never block routes or open holes at test coords (8,50)/(8,180)/(212,50)/(212,180)
      const rimBand = sideWall * smoothstep(4, 10, Math.min(wx, MAP_W - wx));
      const warpX =
        ((fbm2d(wx * 0.055, wy * 0.065, 3109, 3) - 0.5) * 6.8 +
          (fbm2d(wx * 0.14, wy * 0.15, 3203, 2) - 0.5) * 2.4) *
        rimBand *
        riverClear;
      const warpY =
        ((fbm2d(wx * 0.06, wy * 0.06, 3313, 3) - 0.5) * 5.0) *
        rimBand *
        riverClear;

      const origBase = snapBase[r][c];
      const warpedBase = sampleBase(wx + warpX, wy + warpY);
      // Light 5-tap blur on the warped ridge removes leftover sharp brush-edge creases
      const blurW =
        (warpedBase * 4 +
          sampleBase(wx + warpX - 1.5, wy + warpY) +
          sampleBase(wx + warpX + 1.5, wy + warpY) +
          sampleBase(wx + warpX, wy + warpY - 1.5) +
          sampleBase(wx + warpX, wy + warpY + 1.5)) /
        8;
      const smoothWarp = warpedBase * 0.45 + blurW * 0.55;
      const blendedBase = origBase + (smoothWarp - origBase) * (0.84 * effect);

      // 2) Add rocky crag ribs, terraced rock steps & irregular crest peaks on elevated rock mass
      const idx = r * cols + c;
      const curFinal = blendedBase + lift[idx] - dig[idx];
      const highFactor = smoothstep(0.55, 2.6, curFinal);

      // Stepped natural rock terraces (subtle sinusoidal shelf modulation by height)
      const strataStep = Math.sin(curFinal * 2.0 + fbm2d(wx * 0.09, wy * 0.09, 3407, 2) * 3.2) * 0.16;
      // Jagged rocky buttress ridges running down the cliff faces
      const ridgeA = (fbm2d(wx * 0.08, wy * 0.065, 3511, 3) - 0.44) * 1.30;
      const ridgeB = (fbm2d(wx * 0.20, wy * 0.20, 3607, 2) - 0.5) * 0.42;
      const cragAdd = (strataStep + ridgeA + ridgeB) * highFactor * effect;

      // Never dig negative hollows on the mountains; preserve strong outer crest height
      const nextBase = Math.max(origBase - 0.90 * effect, blendedBase + cragAdd);
      const nextFinal = nextBase + lift[idx] - dig[idx];
      if (nextFinal >= -0.25) {
        terrain.heights[r][c] = Math.round(nextBase * 100) / 100;
      }
    }
  }
}

function buildRiverPoints(finalH, cols, rows) {
  const rawY = [];
  const xs = [];
  for (let x = 0; x <= MAP_W; x += 2) {
    xs.push(x);
    let sumY = 0;
    let sumW = 0;
    let minZ = Infinity;
    let minY = approxCreekCenterY(x);
    const estY = approxCreekCenterY(x);
    for (let y = estY - 12; y <= estY + 12; y += 0.5) {
      const z = sampleFlatGrid(finalH, cols, rows, x, y);
      if (z < minZ) {
        minZ = z;
        minY = y;
      }
      if (z < -0.32) {
        const w = (-0.32 - z) ** 2;
        sumY += y * w;
        sumW += w;
      }
    }
    rawY.push(sumW > 0 ? sumY / sumW : minY);
  }

  const smoothY = rawY.map((_, i) => {
    const weights = [0.1, 0.22, 0.36, 0.22, 0.1];
    let s = 0;
    for (let k = -2; k <= 2; k++) {
      const j = clamp(i + k, 0, rawY.length - 1);
      s += rawY[j] * weights[k + 2];
    }
    return s;
  });

  const points = [];
  let prevSurface = Infinity;
  for (let i = 0; i < xs.length; i++) {
    const x = xs[i];
    const y = Math.round(smoothY[i] * 100) / 100;
    const rawSurf = Math.round(riverSurfaceAtX(x) * 1000) / 1000;
    const surf = Math.min(prevSurface, rawSurf);
    prevSurface = surf;
    const width = riverWidthAtX(x);
    points.push([x, y, surf, width]);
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
  smoothFordSill(terrain, lift, dig);
  sculptRiverBluffs(terrain, lift, dig);
  sculptMountainCliffs(terrain, lift, dig);
  const finalH = buildFinalHeights(terrain, lift, dig);

  const riverPts = buildRiverPoints(finalH, cols, rows);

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
    color: "#345660",
    clarity: 0.72,
    ripple: 0.5,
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

      // --- Layered natural river materials: damp sand/silt + patchy 3D pebbles + undercut clay bluffs ---
      let sandVal = 0;
      let pebbleVal = 0;
      let clayVal = 0;

      if (river.dist < 14.5) {
        const shoreNoise = (fbm2d(wx * 0.16, wy * 0.16, 909, 4) - 0.5) * 0.24
          + (fbm2d(wx * 0.48, wy * 0.48, 955, 2) - 0.5) * 0.11;
        const barNoise = fbm2d(wx * 0.085, wy * 0.085, 1411, 4);
        const clusterNoise = fbm2d(wx * 0.23, wy * 0.23, 1523, 3);
        const microBreak = (fbm2d(wx * 0.55, wy * 0.55, 1733, 2) - 0.5);

        // 1. River sand & silt: realistic damp sandbars, coves & gentle inner bends with crisp broken grass edges
        const gentleBank = 1 - smoothstep(18, 29, slopeDeg);
        const southSide = smoothstep(-0.5, 1.5, river.signedY);
        const northSide = smoothstep(0.5, -1.5, river.signedY);
        const southWestBeach = southSide * smoothstep(10, 18, wx) * (1 - smoothstep(38, 46, wx));
        const southMidBeach = southSide * smoothstep(70, 78, wx) * (1 - smoothstep(104, 112, wx));
        const northEastBeach = northSide * smoothstep(130, 138, wx) * (1 - smoothstep(166, 176, wx));
        const beachFactor = clamp(Math.max(southWestBeach, southMidBeach, northEastBeach), 0, 1);
        const beachWave = (fbm2d(wx * 0.12, wy * 0.12, 1619, 3) - 0.5) * 3.4
          + microBreak * 1.1;
        const beachReach = 5.8 + beachFactor * 2.8 + beachWave * (0.45 + 0.55 * beachFactor);
        const beachHeightCap = 0.22 + beachFactor * 0.19;

        // Tighter organic edge transition so grass tufts break through crisply instead of soft airbrush blur
        const sandBand = 1 - smoothstep(beachReach * 0.66, beachReach, river.dist + shoreNoise * 4.6);
        const sandByH = 1 - smoothstep(beachHeightCap - 0.14, beachHeightCap, aboveWater + shoreNoise * 0.95);
        sandVal = sandBand * sandByH * (aboveWater < 0.04 ? 1.0 : gentleBank);
        if (sandVal > 0.08 && sandVal < 0.92 && aboveWater > 0.02) {
          sandVal = clamp(sandVal + microBreak * 0.28, 0, 1);
        }
        if (nearBridge && aboveWater > 0.24) {
          sandVal *= 1 - smoothstep(0.24, 0.40, aboveWater);
        }

        // 2. Patchy 3D river pebbles (approved convex stone domes protruding through damp river sand
        //    via height-blending: dense on ford & riffle, plus natural waterline stone clusters along beaches
        //    and at the water-washed foot of bluffs!)
        const fordDist = Math.hypot((wx - 59) / 10.5, (wy - 120) / 8.5);
        const fordZone = 1 - smoothstep(0.45, 1.15, fordDist + (clusterNoise - 0.5) * 0.35);
        const riffleZone = Math.exp(-(((wx - 69) / 7.5) ** 2)) * (1 - smoothstep(3.5, 7.5, river.dist));
        const westBar = Math.exp(-(((wx - 28) / 10.0) ** 2)) * (1 - smoothstep(3.0, 7.5, river.dist));
        const eastBar = Math.exp(-(((wx - 150) / 13.0) ** 2)) * (1 - smoothstep(3.0, 8.0, river.dist));

        // Scattered 3D pebbles along the wet shoreline edge so sandy banks feel anchored and real
        const waterlineBand = (1 - smoothstep(0.06, 0.22, Math.abs(aboveWater + shoreNoise * 0.3)))
          * (1 - smoothstep(4.8, 8.0, river.dist));
        const shoreScatter = waterlineBand * smoothstep(0.42, 0.74, clusterNoise) * 0.48;

        const patchStrength = clamp(
          smoothstep(0.44, 0.78, barNoise) * 0.62
            + smoothstep(0.50, 0.82, clusterNoise) * 0.28
            + fordZone * 0.75
            + riffleZone * 0.80
            + westBar * 0.45
            + eastBar * 0.50,
          0,
          0.92
        );
        const pebbleBand = 1 - smoothstep(4.0, 7.6, river.dist + shoreNoise * 4.5);
        const pebbleByH = 1 - smoothstep(0.04, 0.28, aboveWater + shoreNoise);
        const basePebble = Math.max(pebbleBand * pebbleByH, fordZone * (1 - smoothstep(0.14, 0.36, aboveWater)))
          * patchStrength;
        pebbleVal = clamp(Math.max(basePebble, shoreScatter), 0, 0.92)
          * (1 - smoothstep(23, 33, slopeDeg));

        if (nearBridge && aboveWater > 0.22) {
          pebbleVal *= 1 - smoothstep(0.22, 0.36, aboveWater);
        }

        // 3. Eroded riverbank clay/loam bluffs: exposed on steep undercut cuts with ragged grassy overhang
        //    on top and damp slumped sand/pebble washout right at the water's edge
        const clayBand = 1 - smoothstep(7.2, 13.0, river.dist);
        const lipBreak = (clusterNoise - 0.5) * 9.0 + microBreak * 5.5;
        const steepClay = smoothstep(16, 28, slopeDeg + lipBreak);
        const bluffUnderfoot = smoothstep(14, 24, slopeDeg) * (1 - smoothstep(0.12, 0.75, Math.abs(aboveWater)));
        clayVal = clayBand * clamp(Math.max(steepClay, bluffUnderfoot * 0.80), 0, 1);

        // Ragged grassy crest transition (turf overhangs unevenly onto the cliff lip)
        clayVal *= smoothstep(13.5, 22.5, slopeDeg + lipBreak * 0.65);

        // At the very foot of bluffs near the waterline, let a bit of washed sand & stones peek out
        const toeWash = 1 - smoothstep(-0.04, 0.14, aboveWater);
        if (clayVal > 0.25) {
          const drop = 1 - smoothstep(0.25, 0.72, clayVal) * (1 - toeWash * 0.45);
          sandVal *= drop;
          pebbleVal *= drop;
        }
        clayVal *= 1 - toeWash * 0.28;
      }

      sandMask[idx] = Math.round(clamp(sandVal, 0, 1) * 255);
      pebbleMask[idx] = Math.round(clamp(pebbleVal, 0, 1) * 255);
      clayMask[idx] = Math.round(clamp(clayVal, 0, 1) * 255);

      // --- Mountain cliff rock mask: solid monolithic bedrock strictly on steep mountain walls
      //     (clean rim & foot transitions, zero speckled gravel rash on flat grass or gentle hills) ---
      let rockVal = 0;
      {
        const rimWave = (fbm2d(wx * 0.06, wy * 0.06, 4111, 3) - 0.5) * 6.5
          + (fbm2d(wx * 0.14, wy * 0.14, 4217, 2) - 0.5) * 2.5;

        // Outer mountain walls (west & east ridges + steep SW/SE valley-mouth shoulders)
        const westMt = 1 - smoothstep(26, 38, wx);
        const eastMt = smoothstep(182, 194, wx);
        const southShoulder = smoothstep(224, 240, wy) * (1 - smoothstep(82, 98, wx) * (1 - smoothstep(122, 138, wx)));
        const outerMt = clamp(Math.max(westMt, eastMt, southShoulder), 0, 1);

        if (outerMt > 0.01) {
          // Clean solid cliff rock on genuinely steep mountain faces, tight break at rim and toe
          const steepFace = smoothstep(16.0, 23.0, slopeDeg + rimWave);
          // Keep flat grassy saddles/plateaus on mountain crests cleanly grassy
          const flatTopTurf = smoothstep(3.2, 4.6, z)
            * (1 - smoothstep(6.5, 13.5, slopeDeg + rimWave * 0.5));
          // Keep low flat meadow foot cleanly grassy right up to the cliff base
          const cliffRise = smoothstep(0.55, 1.35, z);
          const outerRock = steepFace * cliffRise * (1 - flatTopTurf * 0.92);
          rockVal = clamp(outerRock * outerMt, 0, 1);
        }

        // Keep clay river bluffs and river shoreline completely clean
        if (clayVal > 0.06) {
          rockVal *= 1 - smoothstep(0.06, 0.30, clayVal);
        }
        if (river.dist < 13.5) {
          const riverDrop = 1 - smoothstep(6.5, 13.5, river.dist);
          const lowBank = 1 - smoothstep(0.95, 2.3, z);
          rockVal *= 1 - riverDrop * lowBank;
        }
        // Never cover dirt roads / footpaths with cliff rock
        if (roadVal > 0.10) {
          rockVal *= 1 - smoothstep(0.10, 0.45, roadVal);
        }
      }
      rockMask[idx] = Math.round(clamp(rockVal, 0, 1) * 255);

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

      // Riverbank color variation: subtle natural shade under eroded clay bluffs without over-tinting photo textures
      if (river.dist < 13) {
        const sandWarmth = sandVal * (1 - pebbleVal * 0.6) * (aboveWater > -0.15 ? 1 : 0.4);
        tr *= 1 + sandWarmth * 0.02;
        tg *= 1 + sandWarmth * 0.01;
        tb *= 1 - sandWarmth * 0.01;

        const bluffShade = clayVal * smoothstep(24, 44, slopeDeg);
        tr *= 1 - bluffShade * 0.02;
        tg *= 1 - bluffShade * 0.03;
        tb *= 1 - bluffShade * 0.04;
      }

      const creekShade = smoothstep(0.15, -0.55, z) * (1 - smoothstep(7, 13, river.dist));
      tr *= 1 - creekShade * 0.08;
      tg *= 1 - creekShade * 0.06;
      tb *= 1 - creekShade * 0.04;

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

      const skyOcc = clamp(1 - creekShade * 0.10 - clayVal * 0.07 - woodDarken * 0.20 - rockVal * (1 - smoothstep(0.6, 2.6, z)) * 0.04, 0.62, 1);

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
      colorScale: [0.76, 0.77, 0.76],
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
