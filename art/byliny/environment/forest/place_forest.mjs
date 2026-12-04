// Deterministically register all 8 mountain conifer models in `games/byliny/game.json`,
// scatter dense multi-tiered boreal forest strictly atop & behind the West, East, SW, and SE
// 3D mountain cliffs and upper plateaus of "Заросший тракт", seat every trunk solidly onto the
// exact terrain + cliff-deck surface (zero floating roots, zero valley/road/chapel intrusion),
// preserve `"wind": [1.4, 0.35]` in `games/byliny/scene.json`, and export `forest_footprints.json`
// for soft canopy darkening in `build_terrain_probe.mjs`.
//
// Run:
//   node art/byliny/environment/forest/place_forest.mjs

import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const REPO = resolve(HERE, "../../../..");
const GAME_DIR = join(REPO, "games/byliny");
const MANIFEST_PATH = join(HERE, "work/kit/manifest.json");

const MAP_W = 220;
const MAP_H = 260;
const GRID_DENSITY = 2;

const FOREST_MODELS = [
  "spruce_tall_01",
  "spruce_tall_02",
  "spruce_mid_01",
  "spruce_young_01",
  "pine_tall_01",
  "pine_gnarled_01",
  "conifer_sapling_01",
  "spruce_snag_01",
];

// Protected gameplay/route/test areas (must remain 100% free of trees)
const PROTECTED = [
  { label: "spawn",     x: 103.6, y: 241.6, r: 22.0 },
  { label: "main1",     x: 114.0, y: 198.0, r: 16.0 },
  { label: "main2",     x: 120.0, y: 136.0, r: 16.0 },
  { label: "bridge",    x: 120.0, y: 124.0, r: 16.0 },
  { label: "ford",      x:  58.0, y: 120.5, r: 16.0 },
  { label: "farm",      x:  52.0, y: 165.0, r: 16.0 },
  { label: "west_test", x:  30.0, y: 165.0, r:  7.5 },
  { label: "east_test", x: 190.0, y: 165.0, r:  7.5 },
  { label: "chapel1",   x: 182.0, y: 138.0, r: 12.0 },
  { label: "chapel2",   x: 188.0, y: 144.0, r: 11.0 },
  { label: "east_loop", x: 164.0, y: 176.0, r: 12.0 },
  { label: "north1",    x: 110.0, y:  53.0, r: 16.0 },
  { label: "north2",    x: 110.0, y:  28.0, r: 16.0 },
];

function clamp(v, lo, hi) {
  return v < lo ? lo : v > hi ? hi : v;
}

// Deterministic Mulberry32 PRNG
function makeRng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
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

// Build an analytic top-deck surface sampler from all placed 3D cliffs in `scene.json`
// (so trees perched atop cliff shoulders sit solidly at cliff deck height, never floating or buried)
function buildCliffDeckSampler(sceneObjects) {
  const DECK_FRAC = {
    cliff_wall_wide_01: 0.80,
    cliff_corner_01: 0.80,
    cliff_crag_tall_01: 0.74,
    cliff_ledge_mid_01: 0.78,
    cliff_outcrop_slope_01: 0.66,
  };
  const decks = [];
  for (const o of sceneObjects) {
    if (!o.model || !(o.model in DECK_FRAC)) continue;
    const w = o.size[0];
    const d = o.size[1];
    const cx = o.position[0] + w * 0.5;
    const cy = o.position[1] + d * 0.5;
    const baseZ = o.position[2] ?? 0;
    const rad = ((o.rotation || 0) * Math.PI) / 180;
    const cos = Math.cos(rad);
    const sin = Math.sin(rad);
    const topZ = baseZ + o.height * DECK_FRAC[o.model];
    decks.push({
      model: o.model,
      name: o.name || "",
      cx,
      cy,
      hx: w * 0.42,
      hyBack: d * 0.42,
      hyFront: d * 0.30, // Keep back from sheer vertical front drop-off (+local Y)
      cos,
      sin,
      topZ,
      padR: Math.hypot(w, d) * 0.55,
    });
  }

  return (x, y) => {
    let bestZ = -Infinity;
    for (let i = 0; i < decks.length; i++) {
      const c = decks[i];
      const dx = x - c.cx;
      const dy = y - c.cy;
      if (Math.abs(dx) > c.padR || Math.abs(dy) > c.padR) continue;
      // Rotate into cliff local frame (+local Y = cliff front face)
      const lx = dx * c.cos + dy * c.sin;
      const ly = -dx * c.sin + dy * c.cos;
      if (Math.abs(lx) <= c.hx && ly >= -c.hyBack && ly <= c.hyFront) {
        // Gentle bevel down near front brink (+ly > 0.14*hyFront) so edge trees seat deeper
        const frontFrac = ly > 0 ? clamp(ly / c.hyFront, 0, 1) : 0;
        const z = c.topZ - frontFrac * frontFrac * 0.45;
        if (z > bestZ) bestZ = z;
      }
    }
    return bestZ;
  };
}

// Check whether (x, y) is strictly inside one of the 4 approved mountain forest domains:
//   - West canyon wall + plateau (North & South of river, plus NW cliff shoulder)
//   - East canyon wall + plateau (North & South of river, plus NE cliff shoulder)
//   - SW foreground cliff shoulder & bottom-left corner
//   - SE foreground cliff shoulder & bottom-right corner
// Returns { zone, edgeDist } where edgeDist = approx distance inward from the valley-facing cliff brink (m),
// or null if outside mountain zones.
function classifyMountainZone(x, y) {
  if (x < 1.2 || x > MAP_W - 1.2 || y < 1.2 || y > MAP_H - 1.2) return null;

  // River gorge corridor exclusion (keep river mouth water & immediate sheer gorge edge strictly open!)
  if (y > 90.8 && y < 113.2) return null;

  // 1) SW foreground cliff shoulder & bottom-left corner (behind Скала ЮЗ-1..5 & Тыл ЮЗ-1..4)
  // Curve from (19, 224) -> (31, 234) -> (42, 240) -> (52, 244.5) -> (63, 249) -> (68.5, 252)
  if (x <= 68.5 && y >= 224.0) {
    // Piece-wise linear brink Y(x): trees live strictly SOUTH (y >= brinkY) of the cliff face!
    let brinkY;
    if (x <= 23) brinkY = 224.0 + ((x - 18.0) / 5.0) * 5.0;
    else if (x <= 41.5) brinkY = 229.0 + ((x - 23.0) / 18.5) * 11.5;
    else if (x <= 62.5) brinkY = 240.5 + ((x - 41.5) / 21.0) * 8.2;
    else brinkY = 248.7 + ((x - 62.5) / 6.0) * 4.8;
    if (y >= brinkY) {
      return { zone: "SW", edgeDist: Math.min(y - brinkY, 68.5 - x) };
    }
  }

  // 2) SE foreground cliff shoulder & bottom-right corner (mirror of SW)
  if (x >= 151.5 && y >= 224.0) {
    const mx = MAP_W - x;
    let brinkY;
    if (mx <= 23) brinkY = 224.0 + ((mx - 18.0) / 5.0) * 5.0;
    else if (mx <= 41.5) brinkY = 229.0 + ((mx - 23.0) / 18.5) * 11.5;
    else if (mx <= 62.5) brinkY = 240.5 + ((mx - 41.5) / 21.0) * 8.2;
    else brinkY = 248.7 + ((mx - 62.5) / 6.0) * 4.8;
    if (y >= brinkY) {
      return { zone: "SE", edgeDist: Math.min(y - brinkY, x - 151.5) };
    }
  }

  // 3) West canyon wall & upper plateau — NORTH of river (plus NW corner cliff Скала СЗ-1)
  if (y <= 90.8) {
    // NW corner cliff shoulder around (27, 6.5)
    if (x <= 33.5 && y <= 8.5) {
      return { zone: "WN", edgeDist: Math.min(8.5 - y, 33.5 - x) };
    }
    const maxW = y > 82.0 ? 16.0 : 19.4;
    if (x <= maxW) {
      return { zone: "WN", edgeDist: Math.min(maxW - x, 90.8 - y) };
    }
  }

  // 4) West canyon wall & upper plateau — SOUTH of river
  if (y >= 113.2 && y <= 230.0) {
    const maxW = y < 121.0 ? 16.6 : y > 214.0 ? 20.4 : 19.8;
    if (x <= maxW) {
      return { zone: "WS", edgeDist: Math.min(maxW - x, y - 113.2) };
    }
  }

  // 5) East canyon wall & upper plateau — SOUTH of river (keeping chapel hill 174..192, 134..152 & east_test clear!)
  if (y >= 111.5 && y <= 230.0) {
    // Behind chapel hill (Y=125..156), cliffs sit slightly further east (X=204.5..208.5)
    const minE = y < 120.0 ? 203.8 : (y >= 122.0 && y <= 157.0) ? 202.2 : (y > 214.0 ? 199.6 : 200.2);
    if (x >= minE) {
      return { zone: "ES", edgeDist: Math.min(x - minE, y - 111.5) };
    }
  }

  // 6) East canyon wall & upper plateau — NORTH of river (plus NE corner cliff Скала СВ-1)
  if (y <= 90.5) {
    if (x >= 186.5 && y <= 8.5) {
      return { zone: "EN", edgeDist: Math.min(8.5 - y, x - 186.5) };
    }
    const minE = y > 82.0 ? 204.2 : 200.6;
    if (x >= minE) {
      return { zone: "EN", edgeDist: Math.min(x - minE, 90.5 - y) };
    }
  }

  return null;
}

function pickWeighted(rng, entries) {
  let total = 0;
  for (const [, w] of entries) total += w;
  let r = rng() * total;
  for (const [val, w] of entries) {
    r -= w;
    if (r <= 0) return val;
  }
  return entries[entries.length - 1][0];
}

// Natural Slavic boreal species composition by mountain zone, north-south gradient, and distance from cliff brink
function chooseCanopyModel(rng, zone, x, y, edgeDist) {
  const isNorth = y < 68;
  const isVeryNorth = y < 44;
  const isNearBrink = edgeDist < 3.0;
  const isEast = zone === "ES" || zone === "EN" || zone === "SE";

  // Leaning half-dead northern spruce snags appear organically toward the north edge approaching Fallen Forest!
  if (isNorth && edgeDist > 1.2) {
    const snagChance = isVeryNorth ? 0.16 : 0.08;
    if (rng() < snagChance) return "spruce_snag_01";
  }

  // Cliff brink: slightly more compact/young spruces and gnarled cliff pines gripping the rocky edge
  if (isNearBrink) {
    return pickWeighted(rng, [
      ["spruce_mid_01", 0.34],
      ["spruce_young_01", 0.28],
      ["spruce_tall_01", 0.18],
      ["pine_gnarled_01", isEast ? 0.14 : 0.09],
      ["spruce_tall_02", 0.06],
    ]);
  }

  // Interior ridge & upper plateau: dense towering boreal spruce backbone + emergent Scots pines!
  return pickWeighted(rng, [
    ["spruce_tall_01", 0.30],
    ["spruce_tall_02", 0.25],
    ["spruce_mid_01", 0.21],
    ["pine_tall_01", isEast ? 0.14 : 0.09],
    ["pine_gnarled_01", isEast ? 0.06 : 0.05],
    ["spruce_young_01", 0.05],
  ]);
}

function heightRangeFor(model) {
  switch (model) {
    case "spruce_tall_01":     return [10.4, 12.6];
    case "spruce_tall_02":     return [11.6, 13.8];
    case "spruce_mid_01":      return [ 7.8, 10.0];
    case "spruce_young_01":    return [ 4.8,  6.8];
    case "pine_tall_01":       return [12.4, 15.0];
    case "pine_gnarled_01":    return [ 8.6, 11.2];
    case "conifer_sapling_01": return [ 2.2,  3.5];
    case "spruce_snag_01":     return [ 8.4, 10.6];
    default:                   return [ 9.0, 11.0];
  }
}

function swayRangeFor(model) {
  switch (model) {
    case "spruce_tall_01":     return [0.21, 0.27];
    case "spruce_tall_02":     return [0.19, 0.24];
    case "spruce_mid_01":      return [0.25, 0.31];
    case "spruce_young_01":    return [0.30, 0.38];
    case "pine_tall_01":       return [0.17, 0.23];
    case "pine_gnarled_01":    return [0.21, 0.27];
    case "conifer_sapling_01": return [0.35, 0.45];
    case "spruce_snag_01":     return [0.06, 0.11];
    default:                   return [0.22, 0.28];
  }
}

function main() {
  const manifest = JSON.parse(readFileSync(MANIFEST_PATH, "utf8"));
  const heightAt = buildFinalHeightSampler(GAME_DIR);

  // 1) Register all 8 forest models in `games/byliny/game.json` (non-solid: cliffs below handle blocking!)
  const gamePath = join(GAME_DIR, "game.json");
  const game = JSON.parse(readFileSync(gamePath, "utf8"));
  for (const name of FOREST_MODELS) {
    if (!manifest[name]) throw new Error(`Missing forest model in manifest: ${name}`);
    game.files.models[name] = {
      path: `models/${name}.glb`,
    };
  }
  writeFileSync(gamePath, JSON.stringify(game, null, 2) + "\n", "utf8");

  // 2) Load `scene.json`, preserve non-forest objects (remove temporary sample spruces & any previous forest)
  const scenePath = join(GAME_DIR, "scene.json");
  const scene = JSON.parse(readFileSync(scenePath, "utf8"));
  const forestSet = new Set(FOREST_MODELS);
  const preserved = scene.objects.filter(
    (o) => !forestSet.has(o.model) && !(o.name && o.name.startsWith("Ель-образец "))
  );
  const cliffDeckAt = buildCliffDeckSampler(preserved);

  // Combined support elevation: max(terrain, cliff deck)
  const supportAt = (x, y) => Math.max(heightAt(x, y), cliffDeckAt(x, y));

  // Safe seated base Z: inspect 5 points around the trunk root radius (r = 0.85 m) so NO root edge ever floats!
  // Returns null if the tree sits too low (off the mountain / down in the valley) or hangs over a sheer drop.
  function computeSeatedZ(x, y, isSapling) {
    const cZ = supportAt(x, y);
    if (cZ < 3.85) return null;
    const r = isSapling ? 0.55 : 0.85;
    const samples = [
      cZ,
      supportAt(x + r, y),
      supportAt(x - r, y),
      supportAt(x, y + r),
      supportAt(x, y - r),
    ];
    samples.sort((a, b) => a - b);
    // Reject spots hanging over a sheer vertical drop where >=2 root sides drop > 2.2 m below center!
    if (cZ - samples[1] > 2.2) return null;
    const minRootZ = samples[0];
    // Seat solidly below the lowest root quadrant (0.50..0.75 m sink) while never burying > 1.45 m below center
    const sink = isSapling ? 0.42 : 0.68;
    const seated = Math.max(cZ - 1.35, minRootZ - sink);
    // Reject if seated below mountain skirt floor (prevents valley intrusion!)
    if (seated < 2.95) return null;
    return +seated.toFixed(2);
  }

  function isProtected(x, y) {
    for (const pt of PROTECTED) {
      if (Math.hypot(x - pt.x, y - pt.y) < pt.r) return true;
    }
    return false;
  }

  const rng = makeRng(20261204);
  const placed = [];

  function tooClose(x, y, minDist, onlyCanopy = false) {
    for (let i = 0; i < placed.length; i++) {
      const p = placed[i];
      if (onlyCanopy && p.isSapling) continue;
      const d = Math.hypot(x - p.cx, y - p.cy);
      if (d < minDist) return true;
    }
    return false;
  }

  // Pass 1: Hand-tuned hero accent trees along key visible silhouettes (SW/SE corners, river mouths, east skyline pines)
  // Ensures iconic framing right near spawn & river gorges before dense procedural fill!
  const HERO_ACCENTS = [
    // SW shoulder framing left of spawn
    { model: "spruce_tall_01", cx: 61.5, cy: 250.2, height: 11.4, rot:  28, zone: "SW" },
    { model: "spruce_tall_02", cx: 54.0, cy: 247.5, height: 12.8, rot: 146, zone: "SW" },
    { model: "pine_gnarled_01", cx: 47.0, cy: 244.0, height: 10.2, rot:  62, zone: "SW" },
    { model: "spruce_mid_01",  cx: 65.5, cy: 254.2, height:  8.8, rot: 312, zone: "SW" },
    { model: "spruce_young_01", cx: 58.2, cy: 247.2, height: 5.8, rot: 204, zone: "SW" },
    // SE shoulder framing right of spawn (with stately Scots pine accent matching gameplay_ref_v1.jpg!)
    { model: "spruce_tall_01", cx: 158.0, cy: 249.8, height: 11.2, rot:  68, zone: "SE" },
    { model: "pine_tall_01",   cx: 165.5, cy: 247.0, height: 13.8, rot: 185, zone: "SE" },
    { model: "spruce_tall_02", cx: 173.0, cy: 243.5, height: 12.6, rot: 295, zone: "SE" },
    { model: "spruce_mid_01",  cx: 154.5, cy: 254.2, height:  8.6, rot:  18, zone: "SE" },
    { model: "pine_gnarled_01", cx: 181.5, cy: 239.0, height:  9.8, rot: 124, zone: "SE" },
    // River gorge cliff sentinels (framing West & East river entrances/exits cleanly from atop!)
    { model: "pine_gnarled_01", cx: 11.8, cy:  88.5, height:  9.6, rot: 250, zone: "WN" },
    { model: "spruce_tall_02",  cx:  6.2, cy:  87.5, height: 12.2, rot:  40, zone: "WN" },
    { model: "spruce_tall_01",  cx: 13.2, cy: 116.5, height: 11.4, rot: 165, zone: "WS" },
    { model: "pine_gnarled_01", cx:  6.8, cy: 115.5, height:  9.8, rot: 310, zone: "WS" },
    { model: "pine_gnarled_01", cx: 207.8, cy:  88.5, height:  9.8, rot:  95, zone: "EN" },
    { model: "spruce_tall_02",  cx: 213.8, cy:  87.0, height: 12.4, rot: 220, zone: "EN" },
    { model: "spruce_tall_01",  cx: 206.5, cy: 115.5, height: 11.2, rot: 345, zone: "ES" },
    { model: "pine_tall_01",    cx: 213.5, cy: 115.0, height: 13.4, rot: 130, zone: "ES" },
    // Iconic Scots pines along East canyon skyline (visible behind chapel & eastern trail)
    { model: "pine_tall_01",    cx: 206.5, cy: 146.5, height: 14.2, rot:  45, zone: "ES" },
    { model: "pine_gnarled_01", cx: 204.5, cy: 170.0, height: 10.4, rot: 215, zone: "ES" },
    { model: "pine_tall_01",    cx: 205.5, cy: 194.0, height: 13.8, rot: 305, zone: "ES" },
    // Northern leaning half-dead spruce snags foreshadowing Fallen Forest
    { model: "spruce_snag_01",  cx: 15.2, cy:  24.0, height:  9.6, rot: 268, zone: "WN" },
    { model: "spruce_snag_01",  cx: 14.8, cy:  48.5, height:  9.2, rot: 295, zone: "WN" },
    { model: "spruce_snag_01",  cx: 204.5, cy:  20.5, height:  9.8, rot:  82, zone: "EN" },
    { model: "spruce_snag_01",  cx: 205.2, cy:  45.0, height:  9.0, rot: 110, zone: "EN" },
  ];

  for (const h of HERO_ACCENTS) {
    if (isProtected(h.cx, h.cy)) continue;
    const z = computeSeatedZ(h.cx, h.cy, false);
    if (z === null) {
      console.warn(`HERO ACCENT SKIPPED (unsupported Z): ${h.model} at (${h.cx}, ${h.cy})`);
      continue;
    }
    const [sLo, sHi] = swayRangeFor(h.model);
    placed.push({
      model: h.model,
      zone: h.zone,
      cx: h.cx,
      cy: h.cy,
      z,
      height: h.height,
      rot: h.rot,
      sway: +(sLo + rng() * (sHi - sLo)).toFixed(2),
      isSapling: false,
    });
  }

  // Pass 2: Dense jittered-grid canopy fill across ALL 6 mountain zones
  // Spacing ~4.7 m with ±1.7 m organic jitter -> rich overlapping canopy with ZERO grid rows!
  const STEP_X = 4.65;
  const STEP_Y = 4.65;
  const candidates = [];
  for (let gx = 2.0; gx <= MAP_W - 2.0; gx += STEP_X) {
    for (let gy = 2.0; gy <= MAP_H - 2.0; gy += STEP_Y) {
      const cx = +(gx + (rng() - 0.5) * 3.1).toFixed(2);
      const cy = +(gy + (rng() - 0.5) * 3.1).toFixed(2);
      const info = classifyMountainZone(cx, cy);
      if (!info) continue;
      if (isProtected(cx, cy)) continue;
      candidates.push({ cx, cy, ...info });
    }
  }
  // Shuffle deterministically so fill priority is completely organic (no sweep stripes)
  for (let i = candidates.length - 1; i > 0; i--) {
    const j = Math.floor(rng() * (i + 1));
    [candidates[i], candidates[j]] = [candidates[j], candidates[i]];
  }

  for (const c of candidates) {
    // Allow tighter packing on outer backdrop rows, slightly airier on rocky edge
    const minDist = c.edgeDist < 2.5 ? 3.55 : 3.95;
    if (tooClose(c.cx, c.cy, minDist, true)) continue;
    const z = computeSeatedZ(c.cx, c.cy, false);
    if (z === null) continue;
    const model = chooseCanopyModel(rng, c.zone, c.cx, c.cy, c.edgeDist);
    const [hLo, hHi] = heightRangeFor(model);
    const [sLo, sHi] = swayRangeFor(model);
    // Keep front-brink trees slightly stepped down so tall rear backdrop towers cleanly behind them!
    const brinkScale = c.edgeDist < 2.2 && model.startsWith("spruce_tall") ? 0.90 : 1.0;
    placed.push({
      model,
      zone: c.zone,
      cx: c.cx,
      cy: c.cy,
      z,
      height: +((hLo + rng() * (hHi - hLo)) * brinkScale).toFixed(2),
      rot: Math.floor(rng() * 360),
      sway: +(sLo + rng() * (sHi - sLo)).toFixed(2),
      isSapling: false,
    });
  }

  // Pass 3: Cliff-brink undergrowth & conifer saplings (`conifer_sapling_01` + occasional `spruce_young_01`)
  // Bridges mossy cliff stones and tall tree trunks along the visible canyon rims & SW/SE shoulders!
  const sapCandidates = [];
  for (let gx = 2.0; gx <= MAP_W - 2.0; gx += 3.6) {
    for (let gy = 2.0; gy <= MAP_H - 2.0; gy += 3.6) {
      const cx = +(gx + (rng() - 0.5) * 2.6).toFixed(2);
      const cy = +(gy + (rng() - 0.5) * 2.6).toFixed(2);
      const info = classifyMountainZone(cx, cy);
      if (!info) continue;
      // Concentrate saplings near the visible rocky cliff brink (edgeDist <= 4.5 m) plus sparse inner floor
      if (info.edgeDist > 4.8 && rng() > 0.14) continue;
      if (isProtected(cx, cy)) continue;
      sapCandidates.push({ cx, cy, ...info });
    }
  }
  for (let i = sapCandidates.length - 1; i > 0; i--) {
    const j = Math.floor(rng() * (i + 1));
    [sapCandidates[i], sapCandidates[j]] = [sapCandidates[j], sapCandidates[i]];
  }

  let sapCount = 0;
  for (const c of sapCandidates) {
    if (sapCount >= 115) break;
    // Keep away from main tree trunks (>= 2.1 m) and other saplings (>= 3.4 m)
    if (tooClose(c.cx, c.cy, 2.25, true)) continue;
    let closeSap = false;
    for (const p of placed) {
      if (p.isSapling && Math.hypot(c.cx - p.cx, c.cy - p.cy) < 3.6) {
        closeSap = true;
        break;
      }
    }
    if (closeSap) continue;
    const z = computeSeatedZ(c.cx, c.cy, true);
    if (z === null) continue;
    const model = rng() < 0.80 ? "conifer_sapling_01" : "spruce_young_01";
    const [hLo, hHi] = heightRangeFor(model);
    const [sLo, sHi] = swayRangeFor(model);
    placed.push({
      model,
      zone: c.zone,
      cx: c.cx,
      cy: c.cy,
      z,
      height: +(hLo + rng() * (hHi - hLo)).toFixed(2),
      rot: Math.floor(rng() * 360),
      sway: +(sLo + rng() * (sHi - sLo)).toFixed(2),
      isSapling: true,
    });
    sapCount++;
  }

  // Pass 4: Picturesque saplings & young spruces clinging to the mossy rear deck of stepped cliff ledges
  // (`Уступ ...` and `Отрог ...`, topZ ~ 3.2..4.3 m) so walking right beside the canyon walls frames lush hanging greenery!
  for (const o of preserved) {
    if (!o.name || !(o.name.startsWith("Уступ ") || o.name.startsWith("Отрог "))) continue;
    const w = o.size[0];
    const d = o.size[1];
    const cx0 = o.position[0] + w * 0.5;
    const cy0 = o.position[1] + d * 0.5;
    const rad = ((o.rotation || 0) * Math.PI) / 180;
    const cos = Math.cos(rad);
    const sin = Math.sin(rad);
    const zone = cx0 < 110
      ? (cy0 > 224 ? "SW" : cy0 < 100 ? "WN" : "WS")
      : (cy0 > 224 ? "SE" : cy0 < 100 ? "EN" : "ES");
    // Place 2 accents tucked safely onto the rear-mid mossy terrace (local y = -0.18*d .. -0.02*d)
    const ledgeOffsets = [
      { ux: -0.22, uy: -0.14, model: "conifer_sapling_01" },
      { ux:  0.20, uy: -0.16, model: o.name.startsWith("Отрог ") ? "conifer_sapling_01" : "spruce_young_01" },
    ];
    for (const lo of ledgeOffsets) {
      const lx = lo.ux * w;
      const ly = lo.uy * d;
      const tx = +(cx0 + cos * lx - sin * ly).toFixed(2);
      const ty = +(cy0 + sin * lx + cos * ly).toFixed(2);
      if (isProtected(tx, ty)) continue;
      if (tooClose(tx, ty, 2.0, false)) continue;
      const deckZ = cliffDeckAt(tx, ty);
      if (!Number.isFinite(deckZ) || deckZ < 2.2) continue;
      const [hLo, hHi] = heightRangeFor(lo.model);
      const [sLo, sHi] = swayRangeFor(lo.model);
      const isSap = lo.model === "conifer_sapling_01";
      placed.push({
        model: lo.model,
        zone,
        cx: tx,
        cy: ty,
        z: +(deckZ - (isSap ? 0.42 : 0.62)).toFixed(2),
        height: +((hLo + rng() * (hHi - hLo)) * (isSap ? 0.95 : 0.88)).toFixed(2),
        rot: Math.floor(rng() * 360),
        sway: +(sLo + rng() * (sHi - sLo)).toFixed(2),
        isSapling: isSap,
      });
    }
  }

  // Sort deterministically by zone then Y then X for clean readable `scene.json`
  const ZONE_ORDER = { WN: 1, WS: 2, SW: 3, SE: 4, ES: 5, EN: 6 };
  const ZONE_RU = { WN: "ЗС", WS: "ЗЮ", SW: "ЮЗ", SE: "ЮВ", ES: "ВЮ", EN: "ВС" };
  placed.sort((a, b) => (ZONE_ORDER[a.zone] - ZONE_ORDER[b.zone]) || (a.cy - b.cy) || (a.cx - b.cx));

  const zoneIdx = {};
  const countsByModel = {};
  const countsByZone = {};
  const sceneEntries = [];
  const footprints = [];

  for (const t of placed) {
    zoneIdx[t.zone] = (zoneIdx[t.zone] || 0) + 1;
    countsByModel[t.model] = (countsByModel[t.model] || 0) + 1;
    countsByZone[t.zone] = (countsByZone[t.zone] || 0) + 1;
    const prefix = t.model.startsWith("pine_")
      ? "Сосна"
      : t.model === "conifer_sapling_01"
      ? "Подлесок"
      : t.model === "spruce_snag_01"
      ? "Сухостой"
      : "Ель";
    const name = `${prefix} ${ZONE_RU[t.zone]}-${zoneIdx[t.zone]}`;
    const footprint = t.isSapling ? 0.8 : 1.2;
    sceneEntries.push({
      name,
      model: t.model,
      position: [+(t.cx - footprint / 2).toFixed(2), +(t.cy - footprint / 2).toFixed(2), t.z],
      size: [footprint, footprint],
      height: t.height,
      rotation: t.rot,
      sway: t.sway,
    });

    // Canopy contact shadow footprint for `build_terrain_probe.mjs` `tint.png` darkening
    const crownR = t.model === "conifer_sapling_01"
      ? 1.4
      : t.model === "spruce_snag_01"
      ? 1.6
      : t.model.startsWith("pine_")
      ? 3.3
      : t.model === "spruce_young_01"
      ? 2.1
      : 3.0;
    const skirt = crownR * 0.85;
    footprints.push({
      cx: t.cx,
      cy: t.cy,
      hx: crownR * 0.45,
      hy: crownR * 0.45,
      cos: 1.0,
      sin: 0.0,
      skirt,
      strength: t.isSapling ? 0.38 : t.model === "spruce_snag_01" ? 0.30 : 0.62,
      padR: crownR + skirt + 0.8,
    });
  }

  // Write `games/byliny/scene.json` preserving `"wind"`
  const wind = Array.isArray(scene.wind) ? scene.wind : [1.4, 0.35];
  const allObjects = [...preserved, ...sceneEntries];
  const lines = allObjects.map((o) => `    ${JSON.stringify(o)}`).join(",\n");
  writeFileSync(
    scenePath,
    `{\n  "wind": ${JSON.stringify(wind)},\n  "objects": [\n${lines}\n  ]\n}\n`,
    "utf8"
  );

  // Write `forest_footprints.json`
  const fpPath = join(HERE, "forest_footprints.json");
  writeFileSync(fpPath, JSON.stringify(footprints, null, 2) + "\n", "utf8");

  console.log(`Placed ${sceneEntries.length} mountain forest trees (total scene objects: ${allObjects.length}).`);
  console.log("By zone:", countsByZone);
  console.log("By model:", countsByModel);
}

main();
