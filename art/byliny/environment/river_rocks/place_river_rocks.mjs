// Deterministically place modular 3D river rocks, ragged bankside rock promontories,
// diagonal V-chute cascades (no straight dam walls!), ford/bridge anchors, and sparse
// asymmetrical mid-stream rocks along the meandering river of "Заросший тракт", preserving
// all existing cliffs, hero, bridge, and ford objects in `games/byliny/scene.json`, and
// exporting `river_rock_footprints.json` for terrain contact AO.
//
// Run:
//   node art/byliny/environment/river_rocks/place_river_rocks.mjs

import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import {
  CASCADES,
  MAP_H,
  MAP_W,
  clamp,
  meanderCenterY,
  meanderTangent,
  riverBedAtX,
  riverHalfWidthAtX,
  riverSurfaceAtX,
} from "../../locations/solovey_01_trakt/river_spline.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const REPO = resolve(HERE, "../../../..");
const GAME_DIR = join(REPO, "games/byliny");
const RESULT_PATH = join(HERE, "work/result.json");
const GRID_DENSITY = 2;

const RIVER_ROCK_PREFIXES = ["Речной ", "Порог "];

function isRiverRockName(name) {
  return typeof name === "string" && RIVER_ROCK_PREFIXES.some((p) => name.startsWith(p));
}

function hash01(seed) {
  let h = (seed ^ 0x9e3779b9) >>> 0;
  h = Math.imul(h ^ (h >>> 16), 0x85ebca6b);
  h = Math.imul(h ^ (h >>> 13), 0xc2b2ae35);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

function normDeg(deg) {
  return ((Math.round(deg) % 360) + 360) % 360;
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

function buildFinalHeightSampler(gameDir) {
  const terrain = JSON.parse(readFileSync(join(gameDir, "terrain.json"), "utf8"));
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
  const finalH = new Float64Array(rows * cols);
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const idx = r * cols + c;
      finalH[idx] = terrain.heights[r][c] + lift[idx] - dig[idx];
    }
  }
  return (x, y) => {
    const gx = clamp((x / MAP_W) * (cols - 1), 0, cols - 1.001);
    const gy = clamp((y / MAP_H) * (rows - 1), 0, rows - 1.001);
    const ix = Math.floor(gx);
    const iy = Math.floor(gy);
    const fx = gx - ix;
    const fy = gy - iy;
    const h00 = finalH[iy * cols + ix];
    const h10 = finalH[iy * cols + ix + 1];
    const h01 = finalH[(iy + 1) * cols + ix];
    const h11 = finalH[(iy + 1) * cols + ix + 1];
    return (h00 * (1 - fx) + h10 * fx) * (1 - fy) + (h01 * (1 - fx) + h11 * fx) * fy;
  };
}

// Convert river-local coordinates (x, across) into world (cx, cy) along the meander normal.
// across > 0 -> South bank (+Y side); across < 0 -> North bank (-Y side).
function riverPoint(x, across) {
  const cy = meanderCenterY(x);
  const tan = meanderTangent(x);
  return {
    cx: x + tan.nx * across,
    cy: cy + tan.ny * across,
    tan,
    surf: riverSurfaceAtX(x),
    bed: riverBedAtX(x),
    hw: riverHalfWidthAtX(x),
  };
}

function buildCandidates() {
  const list = [];
  let seq = 1;

  // =========================================================================
  // 1. FIVE NATURAL DIAGONAL V-CHUTE ROCKY CASCADES (NO straight dam walls!)
  // =========================================================================
  // Staggered bankside crag jaws pinch the river diagonally, leaving an open foaming chute
  // with low wet stepping slabs where whitewater visibly rushes over & between the boulders.
  for (let ci = 0; ci < CASCADES.length; ci++) {
    const c = CASCADES[ci];
    const flip = ci % 2 === 0 ? 1 : -1;
    const hw = riverHalfWidthAtX(c.cx);

    // North crag jaw pinching diagonally into the rapid throat
    const pN = riverPoint(c.cx - 0.8 * flip, -(hw - 0.10));
    list.push({
      id: `Порог ${c.id}-С`,
      model: ci % 2 === 0 ? "river_boulder_cluster" : "river_bank_ledge",
      role: "cascade_jaw",
      cx: pN.cx,
      cy: pN.cy,
      rot: normDeg(pN.tan.angleDeg + 18 * flip),
      scale: 0.96 + 0.14 * hash01(seq++ * 17),
      surf: pN.surf,
      sink: 0.34,
    });

    // South crag jaw staggered slightly along X (diagonal natural pinch!)
    const pS = riverPoint(c.cx + 1.0 * flip, +(hw - 0.05));
    list.push({
      id: `Порог ${c.id}-Ю`,
      model: ci % 2 === 0 ? "river_bank_ledge" : "river_boulder_cluster",
      role: "cascade_jaw",
      cx: pS.cx,
      cy: pS.cy,
      rot: normDeg(pS.tan.angleDeg + 180 - 16 * flip),
      scale: 0.94 + 0.12 * hash01(seq++ * 23),
      surf: pS.surf,
      sink: 0.34,
    });

    // Low diagonally-angled cascade step tucked to one side of the chute (leaves open pouring throat!)
    const pStep = riverPoint(c.cx + 0.2, -0.34 * hw * flip);
    list.push({
      id: `Порог ${c.id}-уступ`,
      model: "river_cascade_step",
      role: "cascade",
      cx: pStep.cx,
      cy: pStep.cy,
      rot: normDeg(pStep.tan.angleDeg - 90 + 26 * flip),
      scale: 0.72,
      surf: pStep.surf,
      emergeRatio: 0.28,
    });

    // Low wet flat splash slab slightly downstream on the opposite side of the chute
    const pSlab = riverPoint(c.cx + 2.1, +0.32 * hw * flip);
    list.push({
      id: `Порог ${c.id}-плита`,
      model: "river_boulder_flat",
      role: "stream",
      cx: pSlab.cx,
      cy: pSlab.cy,
      rot: normDeg(pSlab.tan.angleDeg + 35 * flip),
      scale: 0.64,
      surf: pSlab.surf,
      emergeRatio: 0.26,
    });

    // Tall crag anchor high on the camera-facing North bank framing the rapid
    const pAnchor = riverPoint(c.cx - 1.4 * flip, -(hw + 1.45));
    list.push({
      id: `Речной утёс-${c.id}`,
      model: "river_boulder_tall",
      role: "bank",
      cx: pAnchor.cx,
      cy: pAnchor.cy,
      rot: normDeg(hash01(seq++ * 41) * 360),
      scale: 0.96,
      surf: pAnchor.surf,
      sink: 0.30,
    });
  }

  // =========================================================================
  // 2. DENSE RUGGED BANKSIDE ROCK PROMONTORIES & WATERLINE OUTCROPS
  // =========================================================================
  // Following the reference: boulders heavily line and jut out from the eroded banks in
  // tight asymmetrical clusters, breaking up the brown cut banks into organic rocky noses!
  const bankLedges = [
    // West canyon & upper bends
    { x: 11.5, side: -1, off: 0.15, scale: 1.02 },
    { x: 15.0, side: 1,  off: 0.25, scale: 0.90 },
    { x: 24.0, side: 1,  off: 0.10, scale: 0.98 },
    { x: 26.5, side: -1, off: 0.25, scale: 0.88 },
    { x: 36.5, side: -1, off: 0.05, scale: 1.06 },
    { x: 41.5, side: -1, off: 0.25, scale: 0.94 },
    { x: 40.0, side: 1,  off: 0.15, scale: 0.92 },
    { x: 45.5, side: 1,  off: 0.30, scale: 0.86 },

    // Central S-bend between ford & bridge (HERO showcase!)
    { x: 74.5, side: -1, off: 0.05, scale: 1.04 },
    { x: 79.5, side: -1, off: 0.00, scale: 1.12 },
    { x: 84.5, side: -1, off: 0.18, scale: 0.98 },
    { x: 91.5, side: -1, off: 0.15, scale: 0.92 },
    { x: 98.0, side: -1, off: 0.10, scale: 1.02 },
    { x: 103.5, side: -1, off: 0.05, scale: 1.06 },
    { x: 75.5, side: 1,  off: 0.20, scale: 0.94 },
    { x: 82.0, side: 1,  off: 0.10, scale: 0.98 },
    { x: 88.0, side: 1,  off: 0.05, scale: 1.08 },
    { x: 94.0, side: 1,  off: 0.18, scale: 1.00 },
    { x: 101.5, side: 1, off: 0.05, scale: 1.02 },
    { x: 107.5, side: 1, off: 0.22, scale: 0.92 },

    // East of Kalinov Bridge -> East S-bend
    { x: 131.5, side: -1, off: 0.10, scale: 0.98 },
    { x: 141.5, side: -1, off: 0.05, scale: 1.08 },
    { x: 147.0, side: -1, off: 0.20, scale: 0.92 },
    { x: 145.5, side: 1,  off: 0.15, scale: 0.96 },
    { x: 152.5, side: 1,  off: 0.05, scale: 1.08 },
    { x: 158.5, side: 1,  off: 0.20, scale: 0.96 },
    { x: 163.5, side: -1, off: 0.08, scale: 1.04 },
    { x: 169.5, side: -1, off: 0.05, scale: 1.10 },
    { x: 175.5, side: -1, off: 0.18, scale: 0.98 },
    { x: 172.5, side: 1,  off: 0.15, scale: 0.94 },
    { x: 179.0, side: 1,  off: 0.22, scale: 0.92 },

    // East canyon exit
    { x: 193.5, side: -1, off: 0.12, scale: 1.02 },
    { x: 198.5, side: 1,  off: 0.15, scale: 0.98 },
  ];

  for (const b of bankLedges) {
    const hw = riverHalfWidthAtX(b.x);
    const p = riverPoint(b.x, b.side * (hw + b.off));
    const jitter = (hash01(seq++ * 53) - 0.5) * 18;
    const rot = normDeg(p.tan.angleDeg + (b.side < 0 ? 0 : 180) + jitter);
    list.push({
      id: `Речной уступ-${seq}`,
      model: "river_bank_ledge",
      role: "ledge",
      cx: p.cx,
      cy: p.cy,
      rot,
      scale: b.scale,
      surf: p.surf,
      sink: 0.34,
    });
  }

  // Tight waterline rock promontories jutting half into the stream from the banks!
  // Creates the rugged stone-lined shoreline silhouette seen on the reference image.
  const promontories = [
    { x: 22.5, side: -1, off: -0.45, model: "river_boulder_cluster", scale: 0.88 },
    { x: 35.0, side: 1,  off: -0.35, model: "river_boulder_large",   scale: 0.82 },
    { x: 43.8, side: -1, off: -0.40, model: "river_boulder_cluster", scale: 0.84 },
    // Central S-bend rocky spurs jutting into bends
    { x: 73.0, side: 1,  off: -0.40, model: "river_boulder_cluster", scale: 0.86 },
    { x: 77.2, side: -1, off: -0.55, model: "river_boulder_large",   scale: 0.84 },
    { x: 82.8, side: -1, off: -0.45, model: "river_boulder_flat",    scale: 0.78 },
    { x: 85.2, side: 1,  off: -0.55, model: "river_boulder_cluster", scale: 0.90 },
    { x: 90.8, side: 1,  off: -0.45, model: "river_boulder_flat",    scale: 0.76 },
    { x: 95.5, side: -1, off: -0.50, model: "river_boulder_cluster", scale: 0.88 },
    { x: 100.2, side: 1, off: -0.55, model: "river_boulder_large",   scale: 0.86 },
    { x: 105.5, side: -1, off: -0.45, model: "river_boulder_flat",   scale: 0.78 },
    { x: 109.2, side: 1, off: -0.40, model: "river_boulder_large",   scale: 0.76 },
    // East of bridge rocky spurs
    { x: 132.8, side: 1, off: -0.45, model: "river_boulder_cluster", scale: 0.86 },
    { x: 143.5, side: -1, off: -0.55, model: "river_boulder_large",  scale: 0.84 },
    { x: 149.2, side: 1, off: -0.50, model: "river_boulder_cluster", scale: 0.88 },
    { x: 155.5, side: -1, off: -0.45, model: "river_boulder_flat",   scale: 0.80 },
    { x: 161.0, side: 1, off: -0.50, model: "river_boulder_large",   scale: 0.84 },
    { x: 166.8, side: -1, off: -0.55, model: "river_boulder_cluster", scale: 0.90 },
    { x: 174.5, side: 1, off: -0.45, model: "river_boulder_flat",    scale: 0.78 },
    { x: 181.0, side: -1, off: -0.45, model: "river_boulder_large",  scale: 0.82 },
    { x: 196.0, side: -1, off: -0.45, model: "river_boulder_cluster", scale: 0.86 },
  ];

  for (const pr of promontories) {
    const hw = riverHalfWidthAtX(pr.x);
    const p = riverPoint(pr.x, pr.side * (hw + pr.off));
    const rot = normDeg(hash01(seq++ * 71) * 360);
    list.push({
      id: `Речной мыс-${seq}`,
      model: pr.model,
      role: "promontory",
      cx: p.cx,
      cy: p.cy,
      rot,
      scale: pr.scale,
      surf: p.surf,
      emergeRatio: pr.model === "river_boulder_flat" ? 0.34 : 0.50,
    });
  }

  // =========================================================================
  // 3. FORD FLANKS & KALINOV BRIDGE ABUTMENT ANCHORS
  // =========================================================================
  const anchors = [
    // Western ford flanks (leaves X=51..66 completely clear!)
    { x: 47.8, side: -1, extra: 0.25, model: "river_boulder_cluster", scale: 1.00 },
    { x: 48.4, side: 1,  extra: 0.35, model: "river_boulder_flat",    scale: 0.96 },
    // Kalinov Bridge 4 corner abutments (tucked cleanly beside deck X=115..125 without blocking road!)
    { x: 110.5, side: -1, extra: 0.45, model: "river_boulder_cluster", scale: 1.00 },
    { x: 111.0, side: 1,  extra: 0.40, model: "river_boulder_tall",    scale: 0.92 },
    { x: 129.4, side: -1, extra: 0.40, model: "river_boulder_tall",    scale: 0.94 },
    { x: 129.2, side: 1,  extra: 0.45, model: "river_boulder_cluster", scale: 1.02 },
  ];
  for (const a of anchors) {
    const hw = riverHalfWidthAtX(a.x);
    const p = riverPoint(a.x, a.side * (hw + a.extra));
    list.push({
      id: `Речной опора-${seq}`,
      model: a.model,
      role: "bank",
      cx: p.cx,
      cy: p.cy,
      rot: normDeg(p.tan.angleDeg + (a.side < 0 ? 15 : 195) + (hash01(seq++ * 67) - 0.5) * 40),
      scale: a.scale,
      surf: p.surf,
      sink: 0.32,
    });
  }

  // =========================================================================
  // 4. SPARSE, IRREGULAR MID-STREAM ROCKS (NO stepping-stone row!)
  // =========================================================================
  // Only 14 varied-scale asymmetrical rocks inside the channel across 220 m, leaving long
  // open gleams of flowing water with delicate white foam ribbons curving past the rock spurs!
  const streamRocks = [
    // Upper canyon: one pair + one lone stone
    { x: 13.0, frac:  0.16, model: "river_boulder_large", scale: 0.68, emerge: 0.44 },
    { x: 25.0, frac: -0.24, model: "river_boulder_flat",  scale: 0.58, emerge: 0.28 },
    { x: 38.5, frac:  0.14, model: "river_boulder_large", scale: 0.76, emerge: 0.48 },
    { x: 40.3, frac: -0.10, model: "river_boulder_flat",  scale: 0.52, emerge: 0.26 },

    // Central S-bend (X = 72..111): just 4 irregular focal rocks with wide flowing stretches between!
    { x: 78.5, frac:  0.22, model: "river_boulder_large", scale: 0.72, emerge: 0.46 },
    { x: 80.2, frac:  0.02, model: "river_boulder_flat",  scale: 0.50, emerge: 0.25 },
    { x: 92.8, frac: -0.18, model: "river_boulder_large", scale: 0.80, emerge: 0.48 },
    { x: 104.8, frac: 0.16, model: "river_boulder_flat",  scale: 0.60, emerge: 0.28 },

    // East of Kalinov Bridge (X = 130..183): 5 organic stones (one pair + three irregular solos)
    { x: 145.5, frac:  0.20, model: "river_boulder_large", scale: 0.74, emerge: 0.46 },
    { x: 147.2, frac: -0.04, model: "river_boulder_flat",  scale: 0.52, emerge: 0.25 },
    { x: 158.0, frac: -0.22, model: "river_boulder_large", scale: 0.70, emerge: 0.44 },
    { x: 171.0, frac:  0.18, model: "river_boulder_flat",  scale: 0.58, emerge: 0.28 },
    { x: 179.5, frac: -0.14, model: "river_boulder_large", scale: 0.68, emerge: 0.44 },

    // Eastern gorge exit
    { x: 196.5, frac:  0.14, model: "river_boulder_large", scale: 0.74, emerge: 0.46 },
  ];

  for (const sr of streamRocks) {
    const hw = riverHalfWidthAtX(sr.x);
    const p = riverPoint(sr.x, sr.frac * hw);
    const rot = normDeg(hash01(seq++ * 97) * 360);
    list.push({
      id: `Речной валун-${seq}`,
      model: sr.model,
      role: "stream",
      cx: p.cx,
      cy: p.cy,
      rot,
      scale: sr.scale,
      surf: p.surf,
      emergeRatio: sr.emerge,
    });
  }

  // =========================================================================
  // 5. UPPER-BANK MOSSY ACCENT BOULDERS (tucked into bank grass & earth cuts)
  // =========================================================================
  const bankAccents = [
    { x: 22.0, side: -1, extra: 1.5, model: "river_boulder_tall",    scale: 0.88 },
    { x: 34.5, side: 1,  extra: 1.3, model: "river_boulder_cluster", scale: 0.90 },
    { x: 42.5, side: 1,  extra: 1.2, model: "river_boulder_large",   scale: 0.74 },
    { x: 72.5, side: 1,  extra: 1.2, model: "river_boulder_cluster", scale: 0.92 },
    { x: 77.5, side: -1, extra: 1.6, model: "river_boulder_tall",    scale: 0.86 },
    { x: 83.2, side: 1,  extra: 1.1, model: "river_boulder_cluster", scale: 0.94 },
    { x: 87.0, side: -1, extra: 1.4, model: "river_boulder_large",   scale: 0.76 },
    { x: 90.2, side: -1, extra: 1.1, model: "river_boulder_cluster", scale: 0.96 },
    { x: 96.0, side: 1,  extra: 1.4, model: "river_boulder_large",   scale: 0.78 },
    { x: 100.0, side: -1, extra: 1.2, model: "river_boulder_tall",   scale: 0.88 },
    { x: 106.8, side: -1, extra: 1.4, model: "river_boulder_flat",   scale: 0.82 },
    { x: 133.5, side: 1,  extra: 1.3, model: "river_boulder_cluster", scale: 0.92 },
    { x: 144.8, side: -1, extra: 1.3, model: "river_boulder_tall",   scale: 0.88 },
    { x: 151.5, side: -1, extra: 1.1, model: "river_boulder_cluster", scale: 0.94 },
    { x: 158.0, side: 1,  extra: 1.4, model: "river_boulder_large",  scale: 0.80 },
    { x: 165.5, side: 1,  extra: 1.2, model: "river_boulder_cluster", scale: 0.92 },
    { x: 173.0, side: -1, extra: 1.4, model: "river_boulder_large",  scale: 0.78 },
    { x: 179.0, side: -1, extra: 1.4, model: "river_boulder_tall",   scale: 0.88 },
  ];

  for (const ba of bankAccents) {
    const hw = riverHalfWidthAtX(ba.x);
    const p = riverPoint(ba.x, ba.side * (hw + ba.extra));
    const rot = normDeg(hash01(seq++ * 131) * 360);
    list.push({
      id: `Речной камень-${seq}`,
      model: ba.model,
      role: "bank",
      cx: p.cx,
      cy: p.cy,
      rot,
      scale: ba.scale,
      surf: p.surf,
      sink: 0.28,
    });
  }

  return list;
}

// Protected gameplay points & routes from engine/tests/byliny_game.rs
const PROTECTED_POINTS = [
  { x: 58.0,  y: 120.5, r: 6.5, label: "ford center" },
  { x: 58.0,  y: 132.0, r: 4.5, label: "ford south" },
  { x: 58.0,  y: 134.0, r: 4.5, label: "west route south" },
  { x: 58.0,  y: 108.0, r: 4.5, label: "ford north" },
  { x: 62.0,  y: 102.0, r: 4.5, label: "west route north" },
  { x: 90.0,  y: 134.0, r: 3.5, label: "deep-water test start" },
  { x: 120.0, y: 136.0, r: 5.5, label: "bridge south approach" },
  { x: 120.0, y: 115.0, r: 5.5, label: "bridge north approach" },
  { x: 123.0, y: 97.0,  r: 5.0, label: "north clearing" },
  { x: 146.0, y: 144.0, r: 5.0, label: "east loop" },
  { x: 182.0, y: 138.0, r: 6.0, label: "chapel hill" },
];

function boxOverlaps(ax, ay, ar, bx0, by0, bx1, by1) {
  const cx = clamp(ax, bx0, bx1);
  const cy = clamp(ay, by0, by1);
  return Math.hypot(ax - cx, ay - cy) < ar;
}

function main() {
  const report = JSON.parse(readFileSync(RESULT_PATH, "utf8")).reports;
  const heightAt = buildFinalHeightSampler(GAME_DIR);

  const scenePath = join(GAME_DIR, "scene.json");
  const scene = JSON.parse(readFileSync(scenePath, "utf8"));
  const preserved = (scene.objects || []).filter((o) => !isRiverRockName(o.name));

  // Existing physical obstacles (cliffs & cliff boulders) so river rocks never clip into them awkwardly
  const existingModels = preserved
    .filter((o) => o.model && o.model !== "hero_base" && Array.isArray(o.position) && Array.isArray(o.size))
    .map((o) => ({
      name: o.name,
      cx: o.position[0] + o.size[0] / 2,
      cy: o.position[1] + o.size[1] / 2,
      r: Math.max(o.size[0], o.size[1]) * 0.42,
    }));

  const candidates = buildCandidates();
  const placedObjects = [];
  const placedCircles = [];
  const footprints = [];
  const skipped = [];
  const counts = {};

  for (const item of candidates) {
    const info = report[item.model];
    if (!info) throw new Error(`Missing model in river_rocks result.json: ${item.model}`);
    const [mw, md, mh] = info.size_blender;
    const w = +(mw * item.scale).toFixed(2);
    const d = +(md * item.scale).toFixed(2);
    const h = +(mh * item.scale).toFixed(2);
    const rad = (item.rot * Math.PI) / 180;
    const cos = Math.cos(rad);
    const sin = Math.sin(rad);
    const boundR = Math.max(w, d) * 0.46;

    // 1. Keep inside map bounds with margin
    if (item.cx < 4 || item.cx > MAP_W - 4 || item.cy < 86 || item.cy > 142) {
      skipped.push(`${item.id}: out of river corridor`);
      continue;
    }

    // 2. Keep Western Ford corridor 100% open & walkable (X=51.5..65.5, Y=106..135)
    if (boxOverlaps(item.cx, item.cy, boundR * 0.85, 51.5, 106.0, 65.5, 135.0)) {
      skipped.push(`${item.id}: overlaps western ford`);
      continue;
    }

    // 3. Keep Kalinov Bridge deck & approaches 100% clear (X=114.0..126.0, Y=113..138)
    if (boxOverlaps(item.cx, item.cy, boundR * 0.85, 114.0, 113.0, 126.0, 138.0)) {
      skipped.push(`${item.id}: overlaps bridge deck/approaches`);
      continue;
    }

    // 4. Keep protected test waypoints clear
    let tooClosePt = null;
    for (const pt of PROTECTED_POINTS) {
      if (Math.hypot(item.cx - pt.x, item.cy - pt.y) < pt.r + boundR * 0.6) {
        tooClosePt = pt.label;
        break;
      }
    }
    if (tooClosePt) {
      skipped.push(`${item.id}: close to ${tooClosePt}`);
      continue;
    }

    // 5. Avoid colliding into existing cliff walls & cliff boulders
    let cliffHit = null;
    for (const ex of existingModels) {
      if (Math.hypot(item.cx - ex.cx, item.cy - ex.cy) < ex.r + boundR * 0.55) {
        cliffHit = ex.name;
        break;
      }
    }
    if (cliffHit) {
      skipped.push(`${item.id}: overlaps existing ${cliffHit}`);
      continue;
    }

    // 6. Allow tight natural geological interlocking between bank ledges, promontories & cascades,
    //    while preventing stacked duplicates of the same role.
    let selfHit = null;
    for (const p of placedCircles) {
      const allowTightNest =
        (item.role === "promontory" && (p.role === "ledge" || p.role === "bank")) ||
        (item.role === "bank" && (p.role === "ledge" || p.role === "cascade_jaw" || p.role === "promontory")) ||
        (item.role === "cascade" && p.role === "cascade_jaw") ||
        (item.role === "stream" && (p.role === "stream" || p.role === "cascade"));
      const factor = allowTightNest ? 0.34 : 0.60;
      if (Math.hypot(item.cx - p.cx, item.cy - p.cy) < (boundR + p.r) * factor) {
        selfHit = p.id;
        break;
      }
    }
    if (selfHit) {
      skipped.push(`${item.id}: overlaps ${selfHit}`);
      continue;
    }

    // Compute exact terrain-anchored baseZ (zero floating edges!)
    let minZ = Infinity;
    const centerZ = heightAt(item.cx, item.cy);
    const probes = [
      [0, 0],
      [-0.44, -0.44], [0, -0.46], [0.44, -0.44],
      [-0.46,  0.00],             [0.46,  0.00],
      [-0.44,  0.44], [0,  0.46], [0.44,  0.44],
    ];
    for (const [ux, uy] of probes) {
      const lx = ux * w;
      const ly = uy * d;
      const wx = clamp(item.cx + cos * lx - sin * ly, 0, MAP_W);
      const wy = clamp(item.cy + sin * lx + cos * ly, 0, MAP_H);
      const z = heightAt(wx, wy);
      if (z < minZ) minZ = z;
    }

    let baseZ;
    if (item.role === "cascade") {
      // Low stepped rock shelf letting whitewater visibly pour over & beside it
      const targetBase = item.surf - (1 - item.emergeRatio) * h;
      baseZ = Math.min(targetBase, minZ - 0.12);
      baseZ = Math.max(baseZ, item.surf - h * 0.78);
    } else if (item.role === "stream" || item.role === "promontory") {
      // Buried solidly in bed/toe while upper crown rises naturally above water
      const targetBase = item.surf - (1 - item.emergeRatio) * h;
      baseZ = Math.min(targetBase, centerZ - 0.10, minZ - 0.08);
      const minEmerge = item.role === "promontory" ? 0.32 : 0.20;
      baseZ = Math.max(baseZ, item.surf + minEmerge - h);
    } else {
      // Bank ledge, cascade jaw, or upper-bank accent boulder: strictly anchored below lowest perimeter point!
      baseZ = minZ - (item.sink ?? 0.30);
      if (item.role === "ledge" || item.role === "cascade_jaw") {
        baseZ = Math.min(baseZ, item.surf - 0.22);
      }
    }
    baseZ = +baseZ.toFixed(2);

    const px = +(item.cx - w / 2).toFixed(2);
    const py = +(item.cy - d / 2).toFixed(2);
    placedObjects.push({
      name: item.id,
      model: item.model,
      position: [px, py, baseZ],
      size: [w, d],
      height: h,
      rotation: item.rot,
    });
    placedCircles.push({ id: item.id, role: item.role, cx: item.cx, cy: item.cy, r: boundR });
    counts[item.model] = (counts[item.model] || 0) + 1;

    // Export contact shadow footprint for dry bank ledges & bank accent boulders
    if (item.role === "ledge" || item.role === "bank" || item.role === "cascade_jaw") {
      const hx = w * 0.44;
      const hy = d * 0.44;
      const skirt = item.role === "ledge" ? 1.45 : 1.15;
      footprints.push({
        cx: +item.cx.toFixed(2),
        cy: +item.cy.toFixed(2),
        hx: +hx.toFixed(2),
        hy: +hy.toFixed(2),
        cos,
        sin,
        skirt,
        strength: item.role === "ledge" ? 0.52 : 0.44,
        padR: +(Math.hypot(hx, hy) + skirt + 0.5).toFixed(2),
      });
    }
  }

  scene.objects = [...preserved, ...placedObjects];
  const lines = scene.objects.map((o) => `    ${JSON.stringify(o)}`).join(",\n");
  writeFileSync(scenePath, `{\n  "objects": [\n${lines}\n  ]\n}\n`, "utf8");
  writeFileSync(join(HERE, "river_rock_footprints.json"), JSON.stringify(footprints, null, 2) + "\n", "utf8");

  console.log(`Placed ${placedObjects.length} river rock objects (preserved ${preserved.length} existing scene objects).`);
  console.log("By model:", JSON.stringify(counts));
  if (skipped.length > 0) {
    console.log(`Skipped ${skipped.length} candidates:\n  - ${skipped.join("\n  - ")}`);
  }
}

main();
