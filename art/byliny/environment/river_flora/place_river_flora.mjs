// Deterministically register and place the complete Byliny river vegetation & river details
// along all 220 m of the meandering creek of "Заросший тракт" (речка у Калинового моста):
//   - Emergent cattails/reeds (`river_cattails_01`), bank-edge sedge (`river_sedge_01`),
//     shaded riverbank ferns (`river_fern_cluster_01`), calm-pool floating water-lilies
//     (`river_lily_pads_01`), and meadow-blend grass/burdock tufts (`grass_tuft_autumn`,
//     `weed_clump_tall`).
//   - Riverbank shrubs (`river_willow_bush_01`, `bush_rowan_01`, `bush_autumn_01`) and
//     iconic Slavic riverside trees (`river_willow_tree_01`, `river_birch_01`,
//     `farmstead_tree_autumn`, plus gorge-mouth transition conifers).
//   - River details: fallen mossy driftwood logs (`river_driftwood_log_01`), uprooted river
//     snags (`river_snag_roots_01`), wet shoreline pebble clusters (`river_pebble_cluster_01`),
//     and rustic oak ford-marker posts (`river_ford_post_01`).
//
// Preserves every existing non-river-flora object in `games/byliny/scene.json`, keeps all
// routes/bridge/ford/protected test points 100% unobstructed, anchors every base solidly to
// exact terrain elevation (zero floating), and exports `river_flora_footprints.json` for soft
// ground shading in `build_terrain_probe.mjs`.
//
// Run:
//   node art/byliny/environment/river_flora/place_river_flora.mjs

import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import {
  MAP_H,
  MAP_W,
  buildDenseCenterline,
  cascadeIntensityAtX,
  clamp,
  meanderCenterY,
  meanderTangent,
  queryMeander,
  riverBedAtX,
  riverHalfWidthAtX,
  riverSurfaceAtX,
} from "../../locations/solovey_01_trakt/river_spline.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const REPO = resolve(HERE, "../../../..");
const GAME_DIR = join(REPO, "games/byliny");
const RIVER_MANIFEST_PATH = join(HERE, "work/kit/manifest.json");
const RIVER_FOLIAGE_MANIFEST_PATH = join(REPO, "art/byliny/environment/river_foliage/manifest.json");
const FARM_MANIFEST_PATH = join(REPO, "art/byliny/environment/farmstead_flora/work/kit/manifest.json");
const FOREST_MANIFEST_PATH = join(REPO, "art/byliny/environment/forest/work/kit/manifest.json");
const GRID_DENSITY = 2;

const RIVER_FLORA_PREFIX = "Берег ";

const REGISTER_MODELS = {
  river_cattails_01: { path: "models/river_cattails_01.glb" },
  river_sedge_01: { path: "models/river_sedge_01.glb", align_ground: 0.55 },
  river_fern_cluster_01: { path: "models/river_fern_cluster_01.glb", align_ground: 0.60 },
  river_lily_pads_01: { path: "models/river_lily_pads_01.glb" },
  river_willow_bush_01: { path: "models/river_willow_bush_01.glb" },
  river_willow_tree_01: { path: "models/river_willow_tree_01.glb" },
  river_birch_01: { path: "models/river_birch_01.glb" },
  river_driftwood_log_01: { path: "models/river_driftwood_log_01.glb", solid: true, walkable: false },
  river_snag_roots_01: { path: "models/river_snag_roots_01.glb", solid: true, walkable: false },
  river_pebble_cluster_01: { path: "models/river_pebble_cluster_01.glb" },
  river_ford_post_01: { path: "models/river_ford_post_01.glb", solid: true, walkable: false },
  // Upgraded AAA riverbank shrubs, herbs, and dense low understory ("подшёрсток мелкий")
  bush_rowan_01: { path: "models/bush_rowan_01.glb" },
  bush_autumn_01: { path: "models/bush_autumn_01.glb" },
  bush_hazel_01: { path: "models/bush_hazel_01.glb" },
  weed_clump_tall: { path: "models/weed_clump_tall.glb", align_ground: 0.45 },
  grass_tuft_autumn: { path: "models/grass_tuft_autumn.glb", align_ground: 0.65 },
  river_understory_grass_01: { path: "models/river_understory_grass_01.glb", align_ground: 0.88, cast_shadow: false },
  river_understory_clover_01: { path: "models/river_understory_clover_01.glb", align_ground: 0.88, cast_shadow: false },
  river_understory_shore_01: { path: "models/river_understory_shore_01.glb", align_ground: 0.90, cast_shadow: false },
  farmstead_tree_autumn: { path: "models/farmstead_tree_autumn.glb" },
};

function makeRng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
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

// Road polylines from `build_terrain_probe.mjs` so flora never sprouts in the middle of dirt tracks!
const ROADS = [
  // Main tract through Kalinov Bridge
  [[120, 148, 3.2], [120, 134, 3.2], [120, 118, 3.2], [118, 100, 3.4], [114, 82, 3.0]],
  // West branch through Western Ford
  [[62, 152, 2.4], [60, 135, 2.4], [59, 120, 3.6], [61, 102, 2.4], [66, 84, 2.2]],
  // East loop south of river
  [[176, 150, 2.0], [175, 142, 2.2], [158, 143, 1.8], [140, 146, 1.8], [122, 148, 2.2]],
  // North camp spurs
  [[117, 99, 2.4], [104, 98, 2.2], [94, 98, 2.4]],
  [[118, 98, 2.4], [132, 97, 2.2], [144, 98, 2.4]],
];

function onRoad(x, y, extraMargin = 0.8) {
  for (const pts of ROADS) {
    for (let k = 0; k < pts.length - 1; k++) {
      const [x0, y0, w0] = pts[k];
      const [x1, y1, w1] = pts[k + 1];
      const vx = x1 - x0;
      const vy = y1 - y0;
      const l2 = vx * vx + vy * vy;
      const t = l2 > 0 ? clamp(((x - x0) * vx + (y - y0) * vy) / l2, 0, 1) : 0;
      const cx = x0 + vx * t;
      const cy = y0 + vy * t;
      const hw = w0 + (w1 - w0) * t + extraMargin;
      if (Math.hypot(x - cx, y - cy) < hw) return true;
    }
  }
  return false;
}

function boxOverlaps(ax, ay, ar, bx0, by0, bx1, by1) {
  const cx = clamp(ax, bx0, bx1);
  const cy = clamp(ay, by0, by1);
  return Math.hypot(ax - cx, ay - cy) < ar;
}

// Protected test waypoints & gameplay areas
const PROTECTED_CIRCLES = [
  { x: 58.0, y: 120.5, r: 5.6, label: "ford center" },
  { x: 58.0, y: 132.0, r: 4.0, label: "ford south" },
  { x: 58.0, y: 134.0, r: 4.0, label: "west route south" },
  { x: 58.0, y: 108.0, r: 4.0, label: "ford north" },
  { x: 62.0, y: 102.0, r: 4.0, label: "west route north" },
  { x: 90.0, y: 134.0, r: 3.0, label: "deep-water test start" },
  { x: 120.0, y: 136.0, r: 5.0, label: "bridge south" },
  { x: 120.0, y: 115.0, r: 5.0, label: "bridge north" },
  { x: 123.0, y: 97.0, r: 5.5, label: "north clearing" },
  { x: 146.0, y: 144.0, r: 4.8, label: "east loop" },
  { x: 182.0, y: 138.0, r: 7.5, label: "chapel hill" },
  { x: 188.0, y: 144.0, r: 7.0, label: "chapel east" },
  { x: 95.0, y: 98.0, r: 8.5, label: "west bivouac clearing" },
  { x: 143.0, y: 98.0, r: 9.0, label: "east bivouac clearing" },
];

// Convert river-local coordinates (x, across) into world (cx, cy).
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

function main() {
  const riverManifest = JSON.parse(readFileSync(RIVER_MANIFEST_PATH, "utf8"));
  const farmManifest = JSON.parse(readFileSync(FARM_MANIFEST_PATH, "utf8"));
  const forestManifest = JSON.parse(readFileSync(FOREST_MANIFEST_PATH, "utf8"));
  const foliageManifest = JSON.parse(readFileSync(RIVER_FOLIAGE_MANIFEST_PATH, "utf8"));
  const allManifests = { ...forestManifest, ...farmManifest, ...riverManifest, ...foliageManifest };

  // 1) Register all river flora & detail models in `games/byliny/game.json`
  const gamePath = join(GAME_DIR, "game.json");
  const game = JSON.parse(readFileSync(gamePath, "utf8"));
  for (const [name, decl] of Object.entries(REGISTER_MODELS)) {
    game.files.models[name] = decl;
  }
  writeFileSync(gamePath, JSON.stringify(game, null, 2) + "\n", "utf8");

  const heightAt = buildFinalHeightSampler(GAME_DIR);
  const dense = buildDenseCenterline(0.5);

  // 2) Load `scene.json` and remove any previous `Берег ` entries (idempotent!)
  const scenePath = join(GAME_DIR, "scene.json");
  const scene = JSON.parse(readFileSync(scenePath, "utf8"));
  const preserved = (scene.objects || []).filter(
    (o) => !(typeof o.name === "string" && o.name.startsWith(RIVER_FLORA_PREFIX))
  );

  // Gather existing obstacles (cliffs, river rocks, trees, farmstead, bridge)
  const existingRocks = [];
  const existingCliffs = [];
  const existingTrees = [];
  for (const o of preserved) {
    if (!o.model || !Array.isArray(o.position) || !Array.isArray(o.size)) continue;
    const cx = o.position[0] + o.size[0] * 0.5;
    const cy = o.position[1] + o.size[1] * 0.5;
    const r = Math.max(o.size[0], o.size[1]) * 0.45;
    if (o.model.startsWith("river_")) {
      existingRocks.push({ name: o.name, model: o.model, cx, cy, r, w: o.size[0], d: o.size[1], z: o.position[2] ?? 0, h: o.height ?? 1 });
    } else if (o.model.startsWith("cliff_") || o.model === "boulder_cluster_01") {
      existingCliffs.push({ name: o.name, cx, cy, r });
    } else if (o.model.startsWith("spruce_") || o.model.startsWith("pine_") || o.model === "conifer_sapling_01") {
      existingTrees.push({ name: o.name, cx, cy, r: Math.max(1.2, r) });
    }
  }

  const rng = makeRng(20261205);
  const placed = [];
  const footprints = [];
  const counts = {};
  const skipped = [];
  let seq = 1;

  function modelDims(model, targetHeight) {
    const info = allManifests[model];
    if (!info) throw new Error(`Missing model manifest for ${model}`);
    const [mw, md, mh] = info.size;
    const scale = targetHeight / Math.max(0.01, mh);
    return {
      w: +(mw * scale).toFixed(2),
      d: +(md * scale).toFixed(2),
      h: +targetHeight.toFixed(2),
      scale,
    };
  }

  function perimeterMinZ(cx, cy, radius) {
    let minZ = heightAt(cx, cy);
    for (let k = 0; k < 8; k++) {
      const a = (Math.PI * 2 * k) / 8;
      const z = heightAt(clamp(cx + Math.cos(a) * radius, 0, MAP_W), clamp(cy + Math.sin(a) * radius, 0, MAP_H));
      if (z < minZ) minZ = z;
    }
    return minZ;
  }

  function hitsRock(cx, cy, pad, extraFactor = 0.78) {
    for (const rk of existingRocks) {
      if (Math.hypot(cx - rk.cx, cy - rk.cy) < rk.r * extraFactor + pad) return rk;
    }
    return null;
  }

  function hitsCliff(cx, cy, pad) {
    for (const cl of existingCliffs) {
      if (Math.hypot(cx - cl.cx, cy - cl.cy) < cl.r * 0.72 + pad) return cl;
    }
    return null;
  }

  function hitsExistingTree(cx, cy, minDist) {
    for (const tr of existingTrees) {
      if (Math.hypot(cx - tr.cx, cy - tr.cy) < minDist) return tr;
    }
    return null;
  }

  function hitsPlaced(cx, cy, minDist, roleFilter = null) {
    for (const p of placed) {
      if (roleFilter && !roleFilter(p)) continue;
      if (Math.hypot(cx - p.cx, cy - p.cy) < minDist) return p;
    }
    return null;
  }

  function blockedByCorridors(cx, cy, pad, isSolid = false) {
    if (cx < 2.5 || cx > MAP_W - 2.5 || cy < 82 || cy > 149) return "bounds";
    // Keep Kalinov Bridge deck & immediate road approaches 100% open (allow non-solid shoreline reeds right up to wing walls X=114.6 / 125.4!)
    if (isSolid) {
      if (boxOverlaps(cx, cy, pad, 114.4, 113.4, 125.6, 137.6)) return "bridge";
      if (boxOverlaps(cx, cy, pad, 52.8, 107.0, 63.4, 134.5)) return "ford";
    } else {
      if (boxOverlaps(cx, cy, pad * 0.45, 114.8, 114.0, 125.2, 137.0)) return "bridge";
      if (boxOverlaps(cx, cy, pad * 0.55, 53.0, 107.5, 63.0, 134.0)) return "ford";
    }
    // Keep farmstead terrace & fence clear
    if (boxOverlaps(cx, cy, pad, 28.0, 139.0, 82.5, 188.0)) return "farmstead";
    if (onRoad(cx, cy, isSolid ? pad + 1.0 : pad * 0.5 + 0.35)) return "road";
    if (isSolid) {
      for (const pt of PROTECTED_CIRCLES) {
        if (Math.hypot(cx - pt.x, cy - pt.y) < pt.r + pad) return pt.label;
      }
    } else {
      for (const pt of PROTECTED_CIRCLES) {
        if (Math.hypot(cx - pt.x, cy - pt.y) < pt.r * 0.78 + pad * 0.35) return pt.label;
      }
    }
    return null;
  }

  function addEntry({
    label,
    model,
    role,
    cx,
    cy,
    z,
    height,
    rot,
    sway = 0,
    footprintSize = null,
    shadeR = 0,
    shadeStrength = 0,
  }) {
    const dims = modelDims(model, height);
    const sx = footprintSize ? footprintSize[0] : dims.w;
    const sy = footprintSize ? footprintSize[1] : dims.d;
    const obj = {
      name: `${RIVER_FLORA_PREFIX}${label}-${seq++}`,
      model,
      position: [+(cx - sx * 0.5).toFixed(2), +(cy - sy * 0.5).toFixed(2), +z.toFixed(2)],
      size: [+sx.toFixed(2), +sy.toFixed(2)],
      height: dims.h,
      rotation: normDeg(rot),
    };
    if (sway > 0) {
      obj.sway = +sway.toFixed(2);
    }
    placed.push({ obj, role, model, cx, cy, z, r: Math.max(sx, sy) * 0.48 });
    counts[model] = (counts[model] || 0) + 1;

    if (shadeR > 0 && shadeStrength > 0) {
      const skirt = shadeR * 0.85;
      footprints.push({
        cx: +cx.toFixed(2),
        cy: +cy.toFixed(2),
        hx: +(shadeR * 0.45).toFixed(2),
        hy: +(shadeR * 0.45).toFixed(2),
        cos: 1.0,
        sin: 0.0,
        skirt: +skirt.toFixed(2),
        strength: +shadeStrength.toFixed(2),
        padR: +(shadeR + skirt + 0.6).toFixed(2),
      });
    }
  }

  // =========================================================================
  // PASS 1: WESTERN FORD MARKER POSTS & FLANKING COBBLE CLUSTERS (X=49..66)
  // =========================================================================
  // Two sturdy asymmetric rustic oak ford posts framing the road crossing (wide 10.6 m corridor clear!)
  const fordPosts = [
    { x: 52.8, acrossMul: 1.02, rot: 28,  h: 1.68 },
    { x: 63.4, acrossMul: -1.02, rot: 204, h: 1.62 },
  ];
  for (const fp of fordPosts) {
    const p = riverPoint(fp.x, fp.acrossMul * (riverHalfWidthAtX(fp.x) + 0.65));
    const minZ = perimeterMinZ(p.cx, p.cy, 0.35);
    addEntry({
      label: "веха брода",
      model: "river_ford_post_01",
      role: "prop",
      cx: p.cx,
      cy: p.cy,
      z: minZ - 0.14,
      height: fp.h,
      rot: fp.rot,
      shadeR: 1.0,
      shadeStrength: 0.40,
    });
  }

  // =========================================================================
  // PASS 2: FALLEN MOSSY DRIFTWOOD LOGS & UPROOTED RIVER SNAGS (SOLID + WATER WAKE!)
  // =========================================================================
  // Placed in dramatic slow bends & beside rock spurs — sun-lit mossy backs rise clearly above wet rim!
  const driftwoodSpecs = [
    // Upper west pool between Cascade 1A and 1B
    { x: 24.8, acrossFrac: 0.56, model: "river_driftwood_log_01", h: 0.90, rotOff: -24, emerge: 0.58 },
    // West bend above ford (North bank root snag gripping cut bank)
    { x: 42.6, acrossFrac: -0.92, model: "river_snag_roots_01", h: 1.24, rotOff: 38, emerge: 0.72 },
    // Central S-bend HERO showcase: mossy fallen log jutting diagonally from North bank into the bend!
    { x: 84.4, acrossFrac: -0.62, model: "river_driftwood_log_01", h: 0.96, rotOff: 28, emerge: 0.58 },
    // Central S-bend South bank mossy snag
    { x: 96.8, acrossFrac: 0.86, model: "river_snag_roots_01", h: 1.20, rotOff: 195, emerge: 0.68 },
    // East S-bend past Cascade 3: fallen mossy log half-submerged along South inner bend
    { x: 147.8, acrossFrac: 0.58, model: "river_driftwood_log_01", h: 0.94, rotOff: -22, emerge: 0.58 },
    // East pool North bank uprooted river snag
    { x: 165.8, acrossFrac: -0.88, model: "river_snag_roots_01", h: 1.26, rotOff: 18, emerge: 0.70 },
    // East canyon approach before Cascade 4: mossy log caught near South bank
    { x: 177.2, acrossFrac: 0.62, model: "river_driftwood_log_01", h: 0.92, rotOff: 162, emerge: 0.58 },
  ];
  for (const dw of driftwoodSpecs) {
    const hw = riverHalfWidthAtX(dw.x);
    const p = riverPoint(dw.x, dw.acrossFrac * hw);
    const reason = blockedByCorridors(p.cx, p.cy, 1.8, true);
    if (reason) {
      skipped.push(`driftwood ${dw.x}: ${reason}`);
      continue;
    }
    if (hitsRock(p.cx, p.cy, 0.75, 0.60)) {
      // Shift gently along river if touching rock center
      const p2 = riverPoint(dw.x + 1.8, dw.acrossFrac * hw);
      if (!hitsRock(p2.cx, p2.cy, 0.65, 0.60)) {
        p.cx = p2.cx;
        p.cy = p2.cy;
        p.surf = p2.surf;
      }
    }
    const baseZ = Math.min(p.surf - (1.0 - dw.emerge) * dw.h, heightAt(p.cx, p.cy) - 0.08);
    addEntry({
      label: dw.model === "river_driftwood_log_01" ? "коряга-бревно" : "коряга-выворотень",
      model: dw.model,
      role: "driftwood",
      cx: p.cx,
      cy: p.cy,
      z: baseZ,
      height: dw.h,
      rot: p.tan.angleDeg + dw.rotOff,
      shadeR: 1.5,
      shadeStrength: 0.36,
    });
  }

  // =========================================================================
  // PASS 3: ICONIC SLAVIC RIVERBANK TREES (WILLOWS, WHITE BIRCHES, AUTUMN TREE & GORGE CONIFERS)
  // =========================================================================
  // Carefully sited mostly on North bank or scenic flanks so 55-deg camera NEVER obscures bridge/ford/paths!
  const heroTrees = [
    // Leaning weeping river willows arching gracefully toward the water (model leans toward local +Y!)
    // Rotation ~0 leans South (+Y) over river from North bank!
    { x: 37.8, side: -1, extra: 2.3, model: "river_willow_tree_01", h: 6.4, rot: 352, sway: 0.27, shadeR: 3.4 },
    { x: 76.2, side: -1, extra: 2.4, model: "river_willow_tree_01", h: 6.9, rot: 14,  sway: 0.26, shadeR: 3.6 },
    { x: 105.2, side: -1, extra: 2.6, model: "river_willow_tree_01", h: 6.7, rot: 342, sway: 0.27, shadeR: 3.5 },
    { x: 158.0, side: -1, extra: 3.4, model: "river_willow_tree_01", h: 6.8, rot: 16,  sway: 0.26, shadeR: 3.5 },
    { x: 174.5, side: -1, extra: 2.8, model: "river_willow_tree_01", h: 6.5, rot: 348, sway: 0.27, shadeR: 3.4 },

    // Iconic lone white-barked Slavic birch NW of Western Ford (exact match to overview_v1.jpg!)
    { x: 44.2, side: -1, extra: 3.0, model: "river_birch_01", h: 8.8, rot: 42, sway: 0.31, shadeR: 2.7 },
    { x: 46.8, side: -1, extra: 5.2, model: "river_birch_01", h: 7.4, rot: 168, sway: 0.34, shadeR: 2.3 },

    // East riverbank Slavic birch grove (X=133..170, North & SE banks leading toward chapel hill — overview_v1.jpg!)
    { x: 133.5, side: -1, extra: 2.8, model: "river_birch_01", h: 8.6, rot: 25,  sway: 0.31, shadeR: 2.6 },
    { x: 139.0, side: -1, extra: 4.4, model: "river_birch_01", h: 9.4, rot: 118, sway: 0.29, shadeR: 2.8 },
    { x: 146.5, side: -1, extra: 3.8, model: "river_birch_01", h: 7.8, rot: 235, sway: 0.33, shadeR: 2.4 },
    { x: 148.5, side: -1, extra: 5.2, model: "river_birch_01", h: 9.0, rot: 74,  sway: 0.30, shadeR: 2.7 },
    { x: 162.5, side: -1, extra: 3.4, model: "river_birch_01", h: 8.9, rot: 310, sway: 0.30, shadeR: 2.6 },
    { x: 167.0, side: -1, extra: 5.0, model: "river_birch_01", h: 7.6, rot: 192, sway: 0.33, shadeR: 2.4 },
    // South-East birch pair framing the river bend above the chapel loop (keeps Porog 3-S & east_loop 100% open!)
    { x: 142.4, side: 1, extra: 6.2, model: "river_birch_01", h: 8.2, rot: 64,  sway: 0.32, shadeR: 2.5 },
    { x: 149.2, side: 1, extra: 6.4, model: "river_birch_01", h: 7.5, rot: 248, sway: 0.33, shadeR: 2.3 },
    { x: 164.0, side: 1, extra: 4.4, model: "river_birch_01", h: 8.6, rot: 140, sway: 0.31, shadeR: 2.6 },

    // Iconic gnarled autumn deciduous tree on South bank between farmstead & bridge (overview_v1.jpg!)
    { x: 96.5, side: 1, extra: 4.8, model: "farmstead_tree_autumn", h: 6.8, rot: 48, sway: 0.24, shadeR: 3.3 },

    // Gorge-mouth transition conifers stepping down from the cliffs right to the canyon riverbanks!
    // West Gorge (X=9..33)
    { x: 12.5, side: -1, extra: 2.6, model: "spruce_mid_01",      h: 8.2, rot: 45,  sway: 0.27, shadeR: 2.6 },
    { x: 18.8, side: -1, extra: 3.4, model: "spruce_young_01",    h: 5.6, rot: 170, sway: 0.33, shadeR: 2.0 },
    { x: 25.5, side: -1, extra: 3.6, model: "spruce_mid_01",      h: 7.8, rot: 280, sway: 0.28, shadeR: 2.5 },
    { x: 31.8, side: -1, extra: 4.5, model: "spruce_young_01",    h: 5.2, rot: 95,  sway: 0.34, shadeR: 1.9 },
    { x: 14.0, side:  1, extra: 3.0, model: "spruce_young_01",    h: 5.8, rot: 215, sway: 0.33, shadeR: 2.0 },
    { x: 21.5, side:  1, extra: 3.2, model: "conifer_sapling_01", h: 3.1, rot: 120, sway: 0.39, shadeR: 1.5 },
    { x: 29.0, side:  1, extra: 3.8, model: "conifer_sapling_01", h: 2.8, rot: 305, sway: 0.40, shadeR: 1.4 },
    // East Gorge (X=181..208)
    { x: 184.5, side: -1, extra: 3.4, model: "spruce_young_01",    h: 5.8, rot: 55,  sway: 0.33, shadeR: 2.0 },
    { x: 192.0, side: -1, extra: 2.8, model: "spruce_mid_01",      h: 8.4, rot: 185, sway: 0.27, shadeR: 2.6 },
    { x: 199.5, side: -1, extra: 2.5, model: "spruce_mid_01",      h: 8.8, rot: 310, sway: 0.26, shadeR: 2.7 },
    { x: 189.0, side:  1, extra: 3.2, model: "conifer_sapling_01", h: 3.0, rot: 140, sway: 0.40, shadeR: 1.5 },
    { x: 196.5, side:  1, extra: 2.8, model: "spruce_young_01",    h: 5.6, rot: 260, sway: 0.33, shadeR: 2.0 },
  ];

  for (const t of heroTrees) {
    const hw = riverHalfWidthAtX(t.x);
    const p = riverPoint(t.x, t.side * (hw + t.extra));
    const reason = blockedByCorridors(p.cx, p.cy, 1.8, false);
    if (reason) {
      skipped.push(`tree ${t.model} @${t.x}: ${reason}`);
      continue;
    }
    if (hitsCliff(p.cx, p.cy, 0.9) || hitsRock(p.cx, p.cy, 0.65, 0.72) || hitsExistingTree(p.cx, p.cy, 2.4)) {
      skipped.push(`tree ${t.model} @${t.x}: overlaps existing rock/cliff/tree`);
      continue;
    }
    const minZ = perimeterMinZ(p.cx, p.cy, 0.65);
    const sink = t.model === "conifer_sapling_01" ? 0.25 : 0.42;
    const label = t.model === "river_willow_tree_01"
      ? "ива"
      : t.model === "river_birch_01"
      ? "берёза"
      : t.model === "farmstead_tree_autumn"
      ? "дерево"
      : "ель устья";
    addEntry({
      label,
      model: t.model,
      role: "tree",
      cx: p.cx,
      cy: p.cy,
      z: minZ - sink,
      height: t.h,
      rot: t.rot,
      sway: t.sway,
      footprintSize: [1.1, 1.1],
      shadeR: t.shadeR,
      shadeStrength: 0.56,
    });
  }

  // =========================================================================
  // PASS 4: CALM BACKWATER FLOATING WATER-LILIES (`river_lily_pads_01`)
  // =========================================================================
  // Strictly inside calm sheltered eddies & slow bends (cascadeIntensity < 0.14, zero overlap with rocks/logs/ford/bridge!)
  const lilyZones = [
    // Slow pools west of ford
    { x: 43.2, frac:  0.48 }, { x: 45.6, frac:  0.54 }, { x: 46.8, frac: -0.50 },
    // Central S-bend quiet inner eddies (hero visual zone!)
    { x: 75.8, frac:  0.52 }, { x: 78.2, frac:  0.56 }, { x: 80.5, frac: -0.44 },
    { x: 86.8, frac: -0.48 }, { x: 89.2, frac: -0.54 }, { x: 91.2, frac:  0.50 },
    { x: 94.4, frac:  0.44 }, { x: 98.8, frac:  0.48 }, { x: 101.6, frac: -0.52 },
    { x: 105.8, frac: -0.48 }, { x: 108.4, frac:  0.44 }, { x: 110.2, frac: -0.44 },
    // Calm pockets near east bridge & East S-bend deep pool
    { x: 129.4, frac:  0.46 }, { x: 131.6, frac: -0.46 },
    { x: 142.8, frac:  0.50 }, { x: 145.6, frac: -0.52 },
    { x: 151.2, frac: -0.50 }, { x: 153.8, frac: -0.44 },
    { x: 160.2, frac:  0.52 }, { x: 163.0, frac:  0.46 },
    { x: 171.6, frac: -0.50 }, { x: 175.2, frac: -0.46 },
  ];
  for (const lz of lilyZones) {
    if (cascadeIntensityAtX(lz.x) > 0.14) continue;
    const hw = riverHalfWidthAtX(lz.x);
    const p = riverPoint(lz.x, lz.frac * hw);
    if (blockedByCorridors(p.cx, p.cy, 0.85, false)) continue;
    const bedZ = heightAt(p.cx, p.cy);
    if (p.surf - bedZ < 0.12) continue;
    if (hitsRock(p.cx, p.cy, 0.72, 0.74)) continue;
    if (hitsPlaced(p.cx, p.cy, 1.35, (q) => q.role === "driftwood" || q.role === "lily")) continue;
    const scale = 0.88 + rng() * 0.36;
    const lilyNative = allManifests.river_lily_pads_01.size;
    addEntry({
      label: "кувшинки",
      model: "river_lily_pads_01",
      role: "lily",
      cx: p.cx,
      cy: p.cy,
      z: p.surf + 0.016,
      height: +(lilyNative[2] * scale).toFixed(3),
      rot: rng() * 360,
      sway: 0,
      footprintSize: [+(lilyNative[0] * scale).toFixed(2), +(lilyNative[1] * scale).toFixed(2)],
    });
  }

  // =========================================================================
  // PASS 5: RIVERBANK SHRUB CLUSTERS (WILLOW BUSHES, CRIMSON ROWAN, AUTUMN & WILD HAZEL)
  // =========================================================================
  // Hand-curated asymmetric clusters flanking bridge corners, ford shoulders, bends & gorges
  const shrubAnchors = [
    // West gorge & upper bends
    { x: 15.5, side: -1, extra: 1.5, model: "river_willow_bush_01", h: 2.1 },
    { x: 22.8, side:  1, extra: 1.6, model: "river_willow_bush_01", h: 1.9 },
    { x: 27.6, side: -1, extra: 2.0, model: "bush_hazel_01",        h: 1.42 },
    { x: 33.2, side: -1, extra: 1.7, model: "bush_rowan_01",        h: 1.7 },
    { x: 36.0, side:  1, extra: 1.9, model: "bush_autumn_01",       h: 1.45 },
    { x: 41.2, side:  1, extra: 1.8, model: "river_willow_bush_01", h: 2.0 },
    { x: 43.8, side:  1, extra: 2.5, model: "bush_hazel_01",        h: 1.38 },
    // Western Ford flanks (framing the crossing without blocking X=52..64!)
    { x: 47.6, side: -1, extra: 1.9, model: "river_willow_bush_01", h: 2.05 },
    { x: 48.2, side:  1, extra: 1.8, model: "bush_rowan_01",        h: 1.65 },
    { x: 50.0, side: -1, extra: 2.6, model: "bush_hazel_01",        h: 1.36 },
    { x: 67.2, side:  1, extra: 2.5, model: "bush_hazel_01",        h: 1.40 },
    { x: 67.8, side: -1, extra: 2.1, model: "bush_rowan_01",        h: 1.68 },
    { x: 69.2, side:  1, extra: 1.9, model: "river_willow_bush_01", h: 1.95 },
    // Central S-bend (rich layered Slavic riparian shoreline!)
    { x: 74.0, side:  1, extra: 2.2, model: "bush_autumn_01",       h: 1.48 },
    { x: 78.2, side:  1, extra: 2.3, model: "bush_hazel_01",        h: 1.44 },
    { x: 80.5, side: -1, extra: 1.7, model: "river_willow_bush_01", h: 2.15 },
    { x: 82.4, side:  1, extra: 1.9, model: "bush_rowan_01",        h: 1.66 },
    { x: 83.2, side: -1, extra: 2.4, model: "bush_rowan_01",        h: 1.62 },
    { x: 85.8, side:  1, extra: 1.8, model: "river_willow_bush_01", h: 1.95 },
    { x: 88.8, side: -1, extra: 2.1, model: "bush_hazel_01",        h: 1.42 },
    { x: 91.2, side:  1, extra: 2.0, model: "bush_hazel_01",        h: 1.40 },
    { x: 92.2, side: -1, extra: 1.9, model: "bush_autumn_01",       h: 1.50 },
    { x: 94.5, side:  1, extra: 2.5, model: "bush_rowan_01",        h: 1.72 },
    { x: 97.6, side: -1, extra: 2.4, model: "bush_hazel_01",        h: 1.38 },
    { x: 98.8, side:  1, extra: 1.9, model: "river_willow_bush_01", h: 1.92 },
    { x: 99.8, side: -1, extra: 1.8, model: "river_willow_bush_01", h: 2.10 },
    { x: 102.8, side: 1, extra: 2.1, model: "bush_autumn_01",       h: 1.42 },
    { x: 106.4, side: 1, extra: 2.2, model: "bush_hazel_01",        h: 1.46 },
    // Kalinov Bridge 4-corner iconic framing (strictly clear of bridge deck X=114..126!)
    { x: 109.8, side: -1, extra: 1.7, model: "bush_rowan_01",        h: 1.75 },
    { x: 110.2, side:  1, extra: 1.8, model: "river_willow_bush_01", h: 1.95 },
    { x: 112.4, side: -1, extra: 2.5, model: "bush_hazel_01",        h: 1.36 },
    { x: 128.4, side:  1, extra: 2.3, model: "bush_hazel_01",        h: 1.40 },
    { x: 130.8, side: -1, extra: 2.1, model: "river_willow_bush_01", h: 2.15 },
    { x: 130.5, side:  1, extra: 1.8, model: "bush_rowan_01",        h: 1.72 },
    // East S-bend & birch bank
    { x: 134.8, side: -1, extra: 1.9, model: "bush_hazel_01",        h: 1.42 },
    { x: 136.8, side: -1, extra: 2.0, model: "bush_autumn_01",       h: 1.48 },
    { x: 138.8, side:  1, extra: 2.4, model: "bush_hazel_01",        h: 1.42 },
    { x: 141.2, side:  1, extra: 1.9, model: "river_willow_bush_01", h: 2.00 },
    { x: 143.6, side: -1, extra: 2.1, model: "bush_rowan_01",        h: 1.65 },
    { x: 146.5, side: -1, extra: 1.8, model: "river_willow_bush_01", h: 2.20 },
    { x: 150.2, side:  1, extra: 2.1, model: "bush_rowan_01",        h: 1.66 },
    { x: 153.5, side: -1, extra: 2.2, model: "bush_rowan_01",        h: 1.64 },
    { x: 156.4, side:  1, extra: 2.2, model: "bush_hazel_01",        h: 1.44 },
    { x: 157.8, side: -1, extra: 1.9, model: "bush_autumn_01",       h: 1.46 },
    { x: 159.5, side:  1, extra: 1.9, model: "bush_autumn_01",       h: 1.50 },
    { x: 164.8, side: -1, extra: 1.9, model: "river_willow_bush_01", h: 2.08 },
    { x: 169.5, side:  1, extra: 1.8, model: "river_willow_bush_01", h: 1.92 },
    { x: 172.6, side: -1, extra: 2.3, model: "bush_hazel_01",        h: 1.38 },
    { x: 175.8, side:  1, extra: 2.2, model: "bush_rowan_01",        h: 1.62 },
    { x: 180.8, side: -1, extra: 1.8, model: "river_willow_bush_01", h: 2.12 },
    // East gorge exit
    { x: 186.8, side:  1, extra: 2.1, model: "bush_hazel_01",        h: 1.40 },
    { x: 190.5, side: -1, extra: 1.7, model: "river_willow_bush_01", h: 2.00 },
    { x: 194.2, side:  1, extra: 1.8, model: "bush_autumn_01",       h: 1.52 },
  ];

  for (const sh of shrubAnchors) {
    const hw = riverHalfWidthAtX(sh.x);
    const p = riverPoint(sh.x, sh.side * (hw + sh.extra));
    const reason = blockedByCorridors(p.cx, p.cy, 1.1, false);
    if (reason) {
      skipped.push(`shrub ${sh.model} @${sh.x}: ${reason}`);
      continue;
    }
    if (hitsCliff(p.cx, p.cy, 0.7) || hitsRock(p.cx, p.cy, 0.45, 0.65)) continue;
    if (hitsPlaced(p.cx, p.cy, 1.45, (q) => q.role === "tree" || q.role === "shrub")) continue;
    const minZ = perimeterMinZ(p.cx, p.cy, 0.55);
    const sway = sh.model === "river_willow_bush_01" ? 0.39 + rng() * 0.08 : 0.41 + rng() * 0.07;
    const label = sh.model === "bush_rowan_01"
      ? "рябина"
      : sh.model === "river_willow_bush_01"
      ? "ивняк"
      : sh.model === "bush_hazel_01"
      ? "орешник"
      : "куст";
    addEntry({
      label,
      model: sh.model,
      role: "shrub",
      cx: p.cx,
      cy: p.cy,
      z: minZ - 0.16,
      height: sh.h * (0.90 + rng() * 0.20),
      rot: rng() * 360,
      sway,
      footprintSize: [0.95, 0.95],
      shadeR: sh.model === "river_willow_bush_01" ? 1.8 : sh.model === "bush_hazel_01" ? 1.55 : 1.45,
      shadeStrength: 0.42,
    });
  }

  // =========================================================================
  // PASS 6: WET SHORELINE GRANITE COBBLE CLUSTERS (`river_pebble_cluster_01`)
  // =========================================================================
  // Bridges scale between large boulders & flat ground, especially around Ford flanks & Bridge corners!
  const cobbleAnchors = [
    // Western Ford flanks (visual stone edge transition without entering walkable lane X=52..64!)
    { x: 50.8, side: -1, off: 0.15 }, { x: 51.0, side: 1, off: 0.15 },
    { x: 51.6, side: -1, off: 0.75 }, { x: 51.6, side: 1, off: 0.80 },
    { x: 64.6, side: -1, off: 0.20 }, { x: 64.8, side: 1, off: 0.25 },
    { x: 65.4, side: -1, off: 0.85 }, { x: 65.4, side: 1, off: 0.85 },
    // Kalinov Bridge 4-corner abutment transition stones (tucked right beside the wing walls!)
    { x: 113.6, side: -1, off: 0.25 }, { x: 113.6, side: 1, off: 0.25 },
    { x: 126.4, side: -1, off: 0.25 }, { x: 126.4, side: 1, off: 0.25 },
  ];
  for (const ca of cobbleAnchors) {
    const hw = riverHalfWidthAtX(ca.x);
    const p = riverPoint(ca.x, ca.side * (hw + ca.off));
    if (blockedByCorridors(p.cx, p.cy, 0.6, false)) continue;
    const minZ = perimeterMinZ(p.cx, p.cy, 0.55);
    addEntry({
      label: "галька",
      model: "river_pebble_cluster_01",
      role: "cobble",
      cx: p.cx,
      cy: p.cy,
      z: minZ - 0.10,
      height: 0.34 + rng() * 0.14,
      rot: rng() * 360,
    });
  }

  // Scatter natural wet cobble clusters along quiet inner bends & boulder toes across X=12..204
  for (let x = 14.0; x <= 202.0; x += 6.2) {
    const wx = x + (rng() - 0.5) * 3.0;
    const side = rng() < 0.5 ? -1 : 1;
    const hw = riverHalfWidthAtX(wx);
    const p = riverPoint(wx, side * (hw - 0.15 + rng() * 0.75));
    if (blockedByCorridors(p.cx, p.cy, 0.7, false)) continue;
    if (hitsRock(p.cx, p.cy, 0.45, 0.58) || hitsCliff(p.cx, p.cy, 0.6)) continue;
    if (hitsPlaced(p.cx, p.cy, 1.5, (q) => q.role === "cobble" || q.role === "driftwood")) continue;
    const minZ = perimeterMinZ(p.cx, p.cy, 0.50);
    addEntry({
      label: "галька",
      model: "river_pebble_cluster_01",
      role: "cobble",
      cx: p.cx,
      cy: p.cy,
      z: minZ - 0.11,
      height: 0.30 + rng() * 0.16,
      rot: rng() * 360,
    });
  }

  // =========================================================================
  // PASS 7: EMERGENT CATTAILS & REEDS (`river_cattails_01`) IN LUSH NATURAL STANDS
  // =========================================================================
  // Grouped in lively multi-clump stands (3-5 overlapping tufts together) framing bends, bridge corners & ford!
  const cattailStands = [
    // West bends
    { x: 14.2, side:  1, n: 4 }, { x: 23.5, side: -1, n: 4 }, { x: 35.8, side:  1, n: 4 },
    { x: 42.2, side:  1, n: 5 }, { x: 46.8, side: -1, n: 4 }, { x: 50.8, side:  1, n: 4 },
    { x: 51.2, side: -1, n: 3 },
    // Just east of Western Ford
    { x: 64.4, side:  1, n: 4 }, { x: 64.8, side: -1, n: 3 }, { x: 72.2, side: -1, n: 4 },
    // Central S-bend lush reed beds (eliminates bare bank gaps!)
    { x: 76.2, side:  1, n: 5 }, { x: 80.6, side:  1, n: 4 }, { x: 82.8, side: -1, n: 4 },
    { x: 87.8, side: -1, n: 5 }, { x: 89.2, side:  1, n: 4 }, { x: 93.0, side:  1, n: 5 },
    { x: 95.8, side: -1, n: 4 }, { x: 98.5, side:  1, n: 4 }, { x: 103.5, side: -1, n: 5 },
    { x: 106.4, side:  1, n: 4 }, { x: 108.6, side: -1, n: 4 }, { x: 110.0, side:  1, n: 4 },
    // Kalinov Bridge 4-corner waterline cattails tucked right up to the wooden abutments!
    { x: 113.8, side: -1, n: 4 }, { x: 113.8, side:  1, n: 4 },
    { x: 126.2, side: -1, n: 4 }, { x: 126.2, side:  1, n: 4 },
    // East S-bend & pool reed beds
    { x: 131.6, side:  1, n: 4 }, { x: 131.8, side: -1, n: 3 },
    { x: 141.8, side: -1, n: 5 }, { x: 146.8, side:  1, n: 5 },
    { x: 152.6, side: -1, n: 5 }, { x: 158.6, side:  1, n: 5 }, { x: 164.2, side:  1, n: 4 },
    { x: 170.6, side: -1, n: 5 }, { x: 176.2, side:  1, n: 4 }, { x: 181.2, side: -1, n: 4 },
    // East gorge exit
    { x: 193.5, side:  1, n: 4 }, { x: 199.2, side: -1, n: 4 },
  ];

  for (const st of cattailStands) {
    for (let k = 0; k < st.n; k++) {
      const dx = (k - (st.n - 1) * 0.5) * 0.95 + (rng() - 0.5) * 0.45;
      const rx = clamp(st.x + dx, 8, MAP_W - 8);
      if (cascadeIntensityAtX(rx) > 0.58) continue;
      const hw = riverHalfWidthAtX(rx);
      const across = st.side * (hw - 0.35 + rng() * 0.85);
      const p = riverPoint(rx, across);
      if (blockedByCorridors(p.cx, p.cy, 0.40, false)) continue;
      if (hitsRock(p.cx, p.cy, 0.25, 0.54) || hitsCliff(p.cx, p.cy, 0.45)) continue;
      if (hitsPlaced(p.cx, p.cy, 0.54, (q) => q.role === "cattail" || q.role === "driftwood")) continue;
      const tz = heightAt(p.cx, p.cy);
      const baseZ = Math.min(tz, p.surf - 0.06) - 0.06;
      const h = 1.52 + rng() * 0.52;
      addEntry({
        label: "рогоз",
        model: "river_cattails_01",
        role: "cattail",
        cx: p.cx,
        cy: p.cy,
        z: baseZ,
        height: h,
        rot: rng() * 360,
        sway: 0.56 + rng() * 0.16,
        footprintSize: [0.95, 0.95],
      });
    }
  }

  // =========================================================================
  // PASS 8: LUSH BANK-EDGE SEDGE (`river_sedge_01`) & SHADED FERNS (`river_fern_cluster_01`)
  // =========================================================================
  // A) Hug the bases of bank ledges & upper-bank boulders with lush ferns & sedge so ZERO rocks look pasted on bare grass!
  for (const rk of existingRocks) {
    const q = queryMeander(dense, rk.cx, rk.cy);
    if (!q || Math.abs(q.signed) < q.hw * 0.72) continue; // skip mid-stream rocks
    const bankSide = q.signed >= 0 ? 1 : -1;
    const nTufts = rk.model === "river_bank_ledge" ? 3 : 2;
    for (let k = 0; k < nTufts; k++) {
      const alongOff = (k - (nTufts - 1) * 0.5) * rk.w * 0.52 + (rng() - 0.5) * 0.45;
      const landPush = rk.r * 0.68 + 0.18 + rng() * 0.45;
      const tx = rk.cx + q.tx * alongOff + (-q.ty * bankSide) * landPush;
      const ty = rk.cy + q.ty * alongOff + (q.tx * bankSide) * landPush;
      if (blockedByCorridors(tx, ty, 0.42, false)) continue;
      if (hitsCliff(tx, ty, 0.40) || hitsRock(tx, ty, 0.18, 0.48)) continue;
      if (hitsPlaced(tx, ty, 0.62, (u) => u.role === "sedge" || u.role === "fern")) continue;
      const isFern = (bankSide < 0 && rng() < 0.55) || rng() < 0.36;
      const model = isFern ? "river_fern_cluster_01" : "river_sedge_01";
      const minZ = perimeterMinZ(tx, ty, 0.35);
      const centerZ = heightAt(tx, ty);
      if (minZ < q.surf - 0.08) continue;
      addEntry({
        label: isFern ? "папоротник" : "осока",
        model,
        role: isFern ? "fern" : "sedge",
        cx: tx,
        cy: ty,
        z: centerZ * 0.55 + minZ * 0.45 - 0.05,
        height: isFern ? (0.64 + rng() * 0.26) : (0.72 + rng() * 0.30),
        rot: rng() * 360,
        sway: isFern ? (0.48 + rng() * 0.14) : (0.60 + rng() * 0.16),
        footprintSize: [0.85, 0.85],
      });
    }
  }

  // B) Lush organic ribbon of overhanging bank-edge sedge & ferns softening the brown cut-bank lip across all 220 m
  for (let x = 8.0; x <= 210.0; x += 1.45) {
    for (const side of [-1, 1]) {
      if (rng() < 0.14) continue;
      const rx = x + (rng() - 0.5) * 0.95;
      const hw = riverHalfWidthAtX(rx);
      const extra = 0.10 + rng() * 1.40;
      const p = riverPoint(rx, side * (hw + extra));
      if (blockedByCorridors(p.cx, p.cy, 0.38, false)) continue;
      if (hitsCliff(p.cx, p.cy, 0.42) || hitsRock(p.cx, p.cy, 0.22, 0.52)) continue;
      if (hitsPlaced(p.cx, p.cy, 0.72, (u) => u.role === "sedge" || u.role === "fern" || u.role === "cattail")) continue;
      const minZ = perimeterMinZ(p.cx, p.cy, 0.32);
      const centerZ = heightAt(p.cx, p.cy);
      if (minZ < p.surf - 0.08) continue;
      const rPick = rng();
      const isFern = (side < 0 ? rPick < 0.32 : rPick < 0.20);
      const model = isFern ? "river_fern_cluster_01" : "river_sedge_01";
      addEntry({
        label: isFern ? "папоротник" : "осока",
        model,
        role: isFern ? "fern" : "sedge",
        cx: p.cx,
        cy: p.cy,
        z: centerZ * 0.55 + minZ * 0.45 - 0.05,
        height: isFern ? (0.62 + rng() * 0.26) : (0.72 + rng() * 0.32),
        rot: rng() * 360,
        sway: isFern ? (0.48 + rng() * 0.14) : (0.60 + rng() * 0.16),
        footprintSize: [0.85, 0.85],
      });
    }
  }

  // C) Outer bank-to-meadow blend: autumn grass tufts (`grass_tuft_autumn`) & wild burdock/wormwood (`weed_clump_tall`)
  for (let x = 14.0; x <= 204.0; x += 2.3) {
    for (const side of [-1, 1]) {
      if (rng() < 0.28) continue;
      const rx = x + (rng() - 0.5) * 1.6;
      const hw = riverHalfWidthAtX(rx);
      const extra = 1.6 + rng() * 3.8;
      const p = riverPoint(rx, side * (hw + extra));
      if (blockedByCorridors(p.cx, p.cy, 0.55, false)) continue;
      if (hitsCliff(p.cx, p.cy, 0.55) || hitsRock(p.cx, p.cy, 0.35, 0.65)) continue;
      if (hitsPlaced(p.cx, p.cy, 1.15, (u) => u.role === "meadow" || u.role === "shrub" || u.role === "tree")) continue;
      const minZ = perimeterMinZ(p.cx, p.cy, 0.32);
      const centerZ = heightAt(p.cx, p.cy);
      if (minZ < p.surf + 0.12) continue;
      const isWeed = rng() < 0.44;
      const model = isWeed ? "weed_clump_tall" : "grass_tuft_autumn";
      addEntry({
        label: isWeed ? "бурьян" : "трава",
        model,
        role: "meadow",
        cx: p.cx,
        cy: p.cy,
        z: centerZ * 0.60 + minZ * 0.40 - 0.04,
        height: isWeed ? (0.74 + rng() * 0.26) : (0.48 + rng() * 0.20),
        rot: rng() * 360,
        sway: isWeed ? (0.56 + rng() * 0.12) : (0.62 + rng() * 0.12),
        footprintSize: [0.76, 0.76],
      });
    }
  }

  // =========================================================================
  // PASS 9: DENSE 3-LAYER AAA RIVERBANK UNDERSTORY ("подшёрсток мелкий")
  // =========================================================================
  // Slope-aligned (`align_ground: 0.88..0.90`, `cast_shadow: false`) ground cover
  // placed as OVERLAPPING COMPOSITE RIBBONS & MERGED BOTANICAL DRIFTS (never isolated
  // polka-dot singletons!), anchored directly at `heightAt(cx, cy) - 0.025`.
  const uRng = makeRng(20261207);
  const understoryModels = {
    shore: { model: "river_understory_shore_01", label: "подшёрсток берега", nativeH: allManifests.river_understory_shore_01.size[2] },
    clover: { model: "river_understory_clover_01", label: "подшёрсток клевер", nativeH: allManifests.river_understory_clover_01.size[2] },
    grass: { model: "river_understory_grass_01", label: "подшёрсток трава", nativeH: allManifests.river_understory_grass_01.size[2] },
  };

  function understoryBlocked(cx, cy) {
    if (blockedByCorridors(cx, cy, 0.30, false)) return true;
    // Extra clean clearance on the Western Ford walkable crossing bar
    if (boxOverlaps(cx, cy, 0.25, 52.4, 112.5, 65.6, 128.5)) return true;
    if (hitsCliff(cx, cy, 0.35) || hitsRock(cx, cy, 0.04, 0.42)) return true;
    return false;
  }

  function tryAddUnderstory(kind, cx, cy, scale, minSameDist, minAnyDist, minAboveWater = -0.03) {
    if (understoryBlocked(cx, cy)) return false;
    const q = queryMeander(dense, cx, cy);
    if (!q) return false;
    const tz = heightAt(cx, cy);
    if (tz < q.surf + minAboveWater) return false;
    const role = `u_${kind}`;
    if (hitsPlaced(cx, cy, minSameDist, (u) => u.role === role)) return false;
    if (minAnyDist > 0 && hitsPlaced(cx, cy, minAnyDist, (u) => u.role.startsWith("u_"))) return false;
    const spec = understoryModels[kind];
    addEntry({
      label: spec.label,
      model: spec.model,
      role,
      cx,
      cy,
      z: tz - 0.025,
      height: +(spec.nativeH * scale).toFixed(3),
      rot: uRng() * 360,
      sway: 0.24 + uRng() * 0.10,
      footprintSize: [0.68, 0.68],
    });
    return true;
  }

  // Helper: stamp a merged organic cluster of overlapping carpets (no lone buttons!)
  function stampUnderstoryDrift(cx, cy, tx, ty, nPieces, spreadAlong, spreadAcross, kinds, minAboveWater = 0.02) {
    for (let k = 0; k < nPieces; k++) {
      const aOff = (k === 0 ? 0 : (uRng() - 0.5) * 2.0 * spreadAlong);
      const cOff = (k === 0 ? 0 : (uRng() - 0.5) * 2.0 * spreadAcross);
      const px = cx + tx * aOff + (-ty) * cOff;
      const py = cy + ty * aOff + tx * cOff;
      const kind = kinds[k % kinds.length];
      const sc = (k === 0 ? 1.38 : 1.18) + uRng() * 0.46;
      tryAddUnderstory(kind, px, py, sc, 0.48, 0.34, minAboveWater);
    }
  }

  // 9A-1) Continuous lush overlapping shoreline moss/grass/clover ribbon softening the ENTIRE cut-bank lip (X=8..210)
  for (let x = 8.0; x <= 210.0; x += 0.90) {
    for (const side of [-1, 1]) {
      const rx = x + (uRng() - 0.5) * 0.45;
      const hw = riverHalfWidthAtX(rx);
      // Inner wet bank-lip carpet (`shore` / `grass` merged tight along the clay cut-bank edge)
      const pInner = riverPoint(rx, side * (hw - 0.05 + uRng() * 0.72));
      const innerKind = uRng() < 0.68 ? "shore" : "grass";
      tryAddUnderstory(innerKind, pInner.cx, pInner.cy, 1.24 + uRng() * 0.46, 0.54, 0.38, -0.02);

      // Overlapping upper-lip shoulder carpet (`grass` / `clover`) welded directly behind inner lip
      if (uRng() < 0.84) {
        const pMid = riverPoint(rx + (uRng() - 0.5) * 0.55, side * (hw + 0.55 + uRng() * 0.90));
        const midKind = uRng() < 0.52 ? "grass" : "clover";
        tryAddUnderstory(midKind, pMid.cx, pMid.cy, 1.22 + uRng() * 0.48, 0.58, 0.40, 0.02);
      }
    }
  }

  // 9A-2) Damp mossy shoreline & clover cushions welded tightly to the land-side foot of every boulder & ledge
  for (const rk of existingRocks) {
    const q = queryMeander(dense, rk.cx, rk.cy);
    if (!q || Math.abs(q.signed) < q.hw * 0.65) continue;
    const bankSide = q.signed >= 0 ? 1 : -1;
    const nPads = rk.model === "river_bank_ledge" ? 4 : 3;
    for (let k = 0; k < nPads; k++) {
      const alongOff = (k - (nPads - 1) * 0.5) * Math.max(0.65, rk.w * 0.42) + (uRng() - 0.5) * 0.32;
      const landPush = rk.r * 0.56 + 0.16 + uRng() * 0.36;
      const tx = rk.cx + q.tx * alongOff + (-q.ty * bankSide) * landPush;
      const ty = rk.cy + q.ty * alongOff + (q.tx * bankSide) * landPush;
      const kind = k % 2 === 0 ? "shore" : (k === 1 ? "clover" : "grass");
      tryAddUnderstory(kind, tx, ty, 1.22 + uRng() * 0.44, 0.50, 0.36, -0.02);
    }
  }

  // 9B) Tightly merged root skirts (4-5 overlapping carpets) tucked directly under EVERY riverbank bush & tree base
  const woodyAnchors = placed.filter((p) => p.role === "shrub" || p.role === "tree");
  for (const w of woodyAnchors) {
    const nSkirts = w.role === "shrub" ? 4 : 5;
    const baseAng = uRng() * Math.PI * 2;
    for (let k = 0; k < nSkirts; k++) {
      const ang = baseAng + (k * Math.PI * 2) / nSkirts + (uRng() - 0.5) * 0.50;
      const rad = (w.role === "shrub" ? 0.42 : 0.52) + uRng() * (w.role === "shrub" ? 0.52 : 0.62);
      const tx = w.cx + Math.cos(ang) * rad;
      const ty = w.cy + Math.sin(ang) * rad;
      const kind = k % 3 === 0 ? "clover" : (k % 3 === 1 ? "grass" : "shore");
      tryAddUnderstory(kind, tx, ty, 1.24 + uRng() * 0.46, 0.50, 0.36, 0.02);
    }
  }

  // 9C) Merged botanical drifts weaving softly into the outer bank shoulder (+1.3..+3.8 m) — multi-carpet beds, zero lone dots!
  for (let x = 14.0; x <= 204.0; x += 4.6) {
    for (const side of [-1, 1]) {
      const wave = 0.5 + 0.5 * Math.sin(x * 0.17 + side * 1.3);
      if (uRng() > 0.52 + wave * 0.30) continue;
      const rx = x + (uRng() - 0.5) * 2.2;
      const hw = riverHalfWidthAtX(rx);
      const extra = 1.45 + uRng() * 1.95;
      const p = riverPoint(rx, side * (hw + extra));
      const nPieces = 3 + Math.floor(uRng() * 3); // 3..5 merged carpets per organic bed!
      const kinds = uRng() < 0.55 ? ["grass", "clover", "grass", "clover", "shore"] : ["clover", "grass", "clover", "shore", "grass"];
      stampUnderstoryDrift(p.cx, p.cy, p.tan.tx, p.tan.ty, nPieces, 1.15, 0.68, kinds, 0.06);
    }
  }

  // 9D) Handcrafted lush merged beds flanking Kalinov Bridge corners & Western Ford shoulders (strictly clear of roads/deck!)
  const cornerDrifts = [
    { x: 111.5, side:  1, extra: 1.1 }, { x: 112.8, side:  1, extra: 0.7 },
    { x: 127.4, side:  1, extra: 0.8 }, { x: 129.0, side:  1, extra: 1.3 },
    { x: 111.6, side: -1, extra: 1.1 }, { x: 112.9, side: -1, extra: 0.7 },
    { x: 127.5, side: -1, extra: 0.8 }, { x: 129.2, side: -1, extra: 1.4 },
    { x: 49.4,  side:  1, extra: 0.9 }, { x: 66.8,  side:  1, extra: 1.0 },
    { x: 49.6,  side: -1, extra: 0.9 }, { x: 66.8,  side: -1, extra: 1.0 },
  ];
  for (const cd of cornerDrifts) {
    const hw = riverHalfWidthAtX(cd.x);
    const p = riverPoint(cd.x, cd.side * (hw + cd.extra));
    stampUnderstoryDrift(p.cx, p.cy, p.tan.tx, p.tan.ty, 4, 0.95, 0.60, ["shore", "clover", "grass", "clover"], -0.02);
  }

  // 3) Write `games/byliny/scene.json` preserving `"wind"` and all non-river-flora objects
  const wind = Array.isArray(scene.wind) ? scene.wind : [1.4, 0.35];
  const allObjects = [...preserved, ...placed.map((p) => p.obj)];
  const lines = allObjects.map((o) => `    ${JSON.stringify(o)}`).join(",\n");
  writeFileSync(
    scenePath,
    `{\n  "wind": ${JSON.stringify(wind)},\n  "objects": [\n${lines}\n  ]\n}\n`,
    "utf8"
  );

  // 4) Write `river_flora_footprints.json` for soft ground darkening in `build_terrain_probe.mjs`
  writeFileSync(join(HERE, "river_flora_footprints.json"), JSON.stringify(footprints, null, 2) + "\n", "utf8");

  console.log(`Placed ${placed.length} river flora & detail objects (total scene objects: ${allObjects.length}, max_objects: ${game.max_objects}).`);
  console.log("By model:", JSON.stringify(counts, null, 2));
  if (skipped.length > 0) {
    console.log(`Skipped ${skipped.length} hero/prop candidates:\n  - ${skipped.join("\n  - ")}`);
  }
}

main();
