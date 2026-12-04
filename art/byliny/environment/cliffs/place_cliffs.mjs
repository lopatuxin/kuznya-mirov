// Deterministically register the 6 modular cliff & boulder GLB models in `games/byliny/game.json`,
// compute exact terrain-sunk 3D placements along the West, East, SW, SE, river-mouth and
// chapel-hill zones of "Заросший тракт", verify route/river/test clearances, write
// `games/byliny/scene.json`, and export `cliff_footprints.json` for terrain contact shadows.
//
// Run:
//   node art/byliny/environment/cliffs/place_cliffs.mjs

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

function clamp(v, lo, hi) {
  return v < lo ? lo : v > hi ? hi : v;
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

// Each item: { id, model, cx, cy, rot, scale, sink, chain? }
// Coordinate reminders (verified against engine/src/core/building.rs):
//   +X = East, +Y = South (toward camera), -Y = North
//   rot =   0 -> hero cliff front faces SOUTH (+Y)
//   rot = 270 -> hero cliff front faces EAST  (+X, West wall facing valley!)
//   rot = 290 -> hero cliff front faces ESE   (+X, +Y, West wall angled toward camera!)
//   rot = 250 -> hero cliff front faces ENE   (+X, -Y, SW wall facing into clearing!)
//   rot =  90 -> hero cliff front faces WEST  (-X, East wall facing valley!)
//   rot =  70 -> hero cliff front faces WSW   (-X, +Y, East wall angled toward camera!)
//   rot = 110 -> hero cliff front faces WNW   (-X, -Y, SE wall facing into clearing!)
const LAYOUT = [
  // ============================================================================
  // 1. WEST CANYON WALL — NORTH OF RIVER (Y = 6..92, 100% overlapping chain!)
  // ============================================================================
  { id: "Скала СЗ-1",  model: "cliff_wall_wide_01",     cx: 27.0, cy:   6.5, rot: 348, scale: 1.00, sink: 0.90 },
  { id: "Скала ЗС-1",  model: "cliff_corner_01",        cx: 17.0, cy:  11.0, rot: 282, scale: 1.08, sink: 0.90, chain: "WN" },
  { id: "Скала ЗС-2",  model: "cliff_wall_wide_01",     cx: 16.5, cy:  22.0, rot: 274, scale: 1.06, sink: 0.90, chain: "WN" },
  { id: "Скала ЗС-3",  model: "cliff_crag_tall_01",     cx: 17.5, cy:  32.5, rot: 286, scale: 1.04, sink: 0.95, chain: "WN" },
  { id: "Скала ЗС-4",  model: "cliff_wall_wide_01",     cx: 16.5, cy:  43.0, rot: 272, scale: 1.06, sink: 0.90, chain: "WN" },
  { id: "Скала ЗС-5",  model: "cliff_corner_01",        cx: 17.0, cy:  54.5, rot: 288, scale: 1.06, sink: 0.90, chain: "WN" },
  { id: "Скала ЗС-6",  model: "cliff_wall_wide_01",     cx: 16.0, cy:  66.0, rot: 276, scale: 1.06, sink: 0.90, chain: "WN" },
  { id: "Скала ЗС-7",  model: "cliff_crag_tall_01",     cx: 15.5, cy:  76.5, rot: 292, scale: 1.04, sink: 0.95, chain: "WN" },
  { id: "Скала ЗС-8",  model: "cliff_corner_01",        cx: 14.5, cy:  84.5, rot: 312, scale: 1.04, sink: 0.90, chain: "WN" },
  { id: "Скала ЗС-9",  model: "cliff_corner_01",        cx: 13.5, cy:  91.0, rot: 334, scale: 0.98, sink: 0.90, chain: "WN" },
  // West North lower stepped shelves & river-mouth rock spur
  { id: "Уступ ЗС-1",  model: "cliff_ledge_mid_01",     cx: 21.5, cy:  41.0, rot: 280, scale: 0.94, sink: 0.65 },
  { id: "Уступ ЗС-2",  model: "cliff_outcrop_slope_01", cx: 22.5, cy:  91.0, rot: 338, scale: 0.96, sink: 0.60 },
  { id: "Скала ЗС-устье", model: "cliff_corner_01",     cx:  6.5, cy:  90.5, rot: 342, scale: 1.02, sink: 0.90, maxBaseZ: 0.30 },
  // West North rear backing massifs (anchored to Z <= 0.6 so tops merge flush with plateau!)
  { id: "Тыл ЗС-1",    model: "cliff_wall_wide_01",     cx: 10.5, cy:  33.0, rot: 270, scale: 1.04, sink: 0.90, maxBaseZ: 0.45 },
  { id: "Тыл ЗС-2",    model: "cliff_wall_wide_01",     cx: 10.5, cy:  60.0, rot: 270, scale: 1.04, sink: 0.90, maxBaseZ: 0.45 },
  { id: "Тыл ЗС-3",    model: "cliff_wall_wide_01",     cx: 10.0, cy:  82.0, rot: 278, scale: 1.00, sink: 0.90, maxBaseZ: 0.35 },

  // ============================================================================
  // 2. WEST CANYON WALL — SOUTH OF RIVER (Y = 114..224, 100% overlapping chain!)
  // ============================================================================
  { id: "Скала ЗЮ-устье", model: "cliff_corner_01",     cx:  6.5, cy: 112.5, rot: 235, scale: 1.02, sink: 0.90, maxBaseZ: 0.30 },
  { id: "Уступ ЗЮ-0",  model: "cliff_outcrop_slope_01", cx: 21.5, cy: 117.5, rot: 244, scale: 0.96, sink: 0.60 },
  { id: "Скала ЗЮ-0",  model: "cliff_corner_01",        cx: 14.5, cy: 115.5, rot: 248, scale: 1.04, sink: 0.90, chain: "WS" },
  { id: "Скала ЗЮ-1",  model: "cliff_crag_tall_01",     cx: 16.5, cy: 123.5, rot: 274, scale: 1.04, sink: 0.95, chain: "WS" },
  { id: "Скала ЗЮ-2",  model: "cliff_wall_wide_01",     cx: 16.5, cy: 134.0, rot: 272, scale: 1.08, sink: 0.90, chain: "WS" },
  { id: "Скала ЗЮ-3",  model: "cliff_corner_01",        cx: 17.5, cy: 146.0, rot: 284, scale: 1.06, sink: 0.90, chain: "WS" },
  { id: "Скала ЗЮ-4",  model: "cliff_wall_wide_01",     cx: 17.0, cy: 158.0, rot: 270, scale: 1.08, sink: 0.90, chain: "WS" },
  { id: "Скала ЗЮ-5",  model: "cliff_crag_tall_01",     cx: 17.5, cy: 168.5, rot: 284, scale: 1.06, sink: 0.95, chain: "WS" },
  { id: "Скала ЗЮ-6",  model: "cliff_wall_wide_01",     cx: 16.5, cy: 179.0, rot: 272, scale: 1.08, sink: 0.90, chain: "WS" },
  { id: "Скала ЗЮ-7",  model: "cliff_corner_01",        cx: 17.5, cy: 191.0, rot: 284, scale: 1.06, sink: 0.90, chain: "WS" },
  { id: "Скала ЗЮ-8",  model: "cliff_wall_wide_01",     cx: 17.5, cy: 203.0, rot: 276, scale: 1.08, sink: 0.90, chain: "WS" },
  { id: "Скала ЗЮ-9",  model: "cliff_crag_tall_01",     cx: 18.5, cy: 213.5, rot: 284, scale: 1.06, sink: 0.95, chain: "WS" },
  { id: "Скала ЗЮ-10", model: "cliff_corner_01",        cx: 19.5, cy: 221.5, rot: 266, scale: 1.06, sink: 0.90, chain: "WS" },
  // Stepped lower shelves along West canyon wall (classic overview_v1 two-tier look!)
  { id: "Уступ ЗЮ-1",  model: "cliff_ledge_mid_01",     cx: 21.5, cy: 141.0, rot: 278, scale: 0.92, sink: 0.65 },
  { id: "Уступ ЗЮ-2",  model: "cliff_ledge_mid_01",     cx: 21.5, cy: 176.0, rot: 284, scale: 0.94, sink: 0.65 },
  { id: "Уступ ЗЮ-3",  model: "cliff_ledge_mid_01",     cx: 22.5, cy: 207.5, rot: 288, scale: 0.96, sink: 0.65 },
  // West South rear backing massifs (tucked close behind front tier so zero inner seam shows!)
  { id: "Тыл ЗЮ-1",    model: "cliff_wall_wide_01",     cx: 11.5, cy: 145.0, rot: 270, scale: 1.06, sink: 0.90, maxBaseZ: 0.45 },
  { id: "Тыл ЗЮ-2",    model: "cliff_wall_wide_01",     cx: 11.5, cy: 173.0, rot: 270, scale: 1.06, sink: 0.90, maxBaseZ: 0.45 },
  { id: "Тыл ЗЮ-3",    model: "cliff_wall_wide_01",     cx: 12.0, cy: 201.0, rot: 272, scale: 1.06, sink: 0.90, maxBaseZ: 0.45 },

  // ============================================================================
  // 3. SOUTHWEST FOREGROUND SHOULDER (long wall aligned end-to-end along NW->SE curve!)
  //    rot = 210..248 aligns local +X right along the curve with zero comb-gaps!
  // ============================================================================
  { id: "Скала ЮЗ-1",  model: "cliff_corner_01",        cx: 23.0, cy: 228.5, rot: 244, scale: 1.06, sink: 0.90, chain: "SW", maxBaseZ: 0.25 },
  { id: "Скала ЮЗ-2",  model: "cliff_wall_wide_01",     cx: 31.5, cy: 234.5, rot: 222, scale: 1.06, sink: 0.90, chain: "SW", maxBaseZ: 0.25 },
  { id: "Скала ЮЗ-3",  model: "cliff_corner_01",        cx: 41.5, cy: 240.0, rot: 214, scale: 1.06, sink: 0.90, chain: "SW", maxBaseZ: 0.25 },
  { id: "Скала ЮЗ-4",  model: "cliff_wall_wide_01",     cx: 52.0, cy: 244.5, rot: 206, scale: 1.04, sink: 0.85, chain: "SW", maxBaseZ: 0.20 },
  { id: "Скала ЮЗ-5",  model: "cliff_corner_01",        cx: 62.5, cy: 248.5, rot: 202, scale: 1.00, sink: 0.80, chain: "SW", maxBaseZ: 0.15 },
  { id: "Отрог ЮЗ-1",  model: "cliff_outcrop_slope_01", cx: 69.5, cy: 250.5, rot: 350, scale: 0.98, sink: 0.55, chain: "SW", maxBaseZ: 0.00 },
  { id: "Уступ ЮЗ-1",  model: "cliff_ledge_mid_01",     cx: 38.0, cy: 232.0, rot: 224, scale: 0.94, sink: 0.65, maxBaseZ: 0.20 },
  // SW corner rear fill sealing bottom-left edge completely to Y=260
  { id: "Тыл ЮЗ-1",    model: "cliff_wall_wide_01",     cx: 20.0, cy: 245.5, rot: 230, scale: 1.08, sink: 0.85, maxBaseZ: 0.45 },
  { id: "Тыл ЮЗ-2",    model: "cliff_wall_wide_01",     cx: 35.0, cy: 252.0, rot: 212, scale: 1.08, sink: 0.85, maxBaseZ: 0.40 },
  { id: "Тыл ЮЗ-3",    model: "cliff_wall_wide_01",     cx: 51.0, cy: 255.0, rot: 202, scale: 1.06, sink: 0.85, maxBaseZ: 0.25 },
  { id: "Тыл ЮЗ-4",    model: "cliff_corner_01",        cx: 64.0, cy: 256.5, rot: 196, scale: 1.02, sink: 0.85, maxBaseZ: 0.10 },

  // ============================================================================
  // 4. SOUTHEAST FOREGROUND SHOULDER (long wall aligned end-to-end along SW->NE curve!)
  //    rot = 116..158 aligns local +X right along the curve with zero comb-gaps!
  // ============================================================================
  { id: "Отрог ЮВ-1",  model: "cliff_outcrop_slope_01", cx: 150.5, cy: 250.5, rot: 158, scale: 0.98, sink: 0.55, chain: "SE", maxBaseZ: 0.00 },
  { id: "Скала ЮВ-5",  model: "cliff_corner_01",        cx: 157.5, cy: 248.5, rot: 158, scale: 1.00, sink: 0.80, chain: "SE", maxBaseZ: 0.15 },
  { id: "Скала ЮВ-4",  model: "cliff_wall_wide_01",     cx: 168.0, cy: 244.5, rot: 154, scale: 1.04, sink: 0.85, chain: "SE", maxBaseZ: 0.20 },
  { id: "Скала ЮВ-3",  model: "cliff_corner_01",        cx: 178.5, cy: 240.0, rot: 146, scale: 1.06, sink: 0.90, chain: "SE", maxBaseZ: 0.25 },
  { id: "Скала ЮВ-2",  model: "cliff_wall_wide_01",     cx: 188.5, cy: 234.5, rot: 138, scale: 1.06, sink: 0.90, chain: "SE", maxBaseZ: 0.25 },
  { id: "Скала ЮВ-1",  model: "cliff_corner_01",        cx: 197.0, cy: 228.5, rot: 116, scale: 1.06, sink: 0.90, chain: "SE", maxBaseZ: 0.25 },
  { id: "Уступ ЮВ-1",  model: "cliff_ledge_mid_01",     cx: 182.0, cy: 232.0, rot: 136, scale: 0.94, sink: 0.65, maxBaseZ: 0.20 },
  // SE corner rear fill sealing bottom-right edge completely to Y=260
  { id: "Тыл ЮВ-1",    model: "cliff_wall_wide_01",     cx: 200.0, cy: 245.5, rot: 130, scale: 1.08, sink: 0.85, maxBaseZ: 0.45 },
  { id: "Тыл ЮВ-2",    model: "cliff_wall_wide_01",     cx: 185.0, cy: 252.0, rot: 148, scale: 1.08, sink: 0.85, maxBaseZ: 0.40 },
  { id: "Тыл ЮВ-3",    model: "cliff_wall_wide_01",     cx: 169.0, cy: 255.0, rot: 158, scale: 1.06, sink: 0.85, maxBaseZ: 0.25 },
  { id: "Тыл ЮВ-4",    model: "cliff_corner_01",        cx: 156.0, cy: 256.5, rot: 164, scale: 1.02, sink: 0.85, maxBaseZ: 0.10 },

  // ============================================================================
  // 5. EAST CANYON WALL — SOUTH OF RIVER (Y = 111..222, clear of (190,165) & chapel!)
  // ============================================================================
  { id: "Скала ВЮ-10", model: "cliff_corner_01",        cx: 200.5, cy: 221.5, rot:  94, scale: 1.06, sink: 0.90, chain: "ES" },
  { id: "Скала ВЮ-9",  model: "cliff_crag_tall_01",     cx: 201.5, cy: 213.5, rot:  76, scale: 1.06, sink: 0.95, chain: "ES" },
  { id: "Скала ВЮ-8",  model: "cliff_wall_wide_01",     cx: 202.5, cy: 203.0, rot:  84, scale: 1.08, sink: 0.90, chain: "ES" },
  { id: "Скала ВЮ-7",  model: "cliff_corner_01",        cx: 202.5, cy: 191.0, rot:  76, scale: 1.06, sink: 0.90, chain: "ES" },
  { id: "Скала ВЮ-6",  model: "cliff_wall_wide_01",     cx: 203.0, cy: 179.0, rot:  88, scale: 1.08, sink: 0.90, chain: "ES" },
  { id: "Скала ВЮ-5",  model: "cliff_crag_tall_01",     cx: 202.5, cy: 168.5, rot:  76, scale: 1.06, sink: 0.95, chain: "ES" },
  { id: "Скала ВЮ-4",  model: "cliff_wall_wide_01",     cx: 203.5, cy: 158.0, rot:  90, scale: 1.08, sink: 0.90, chain: "ES" },
  // Behind the chapel hill (X ~ 204.5..206 so chapel plateau 182..188 stays 100% open!)
  { id: "Скала ВЮ-3",  model: "cliff_corner_01",        cx: 204.5, cy: 146.0, rot:  78, scale: 1.06, sink: 0.90, chain: "ES" },
  { id: "Скала ВЮ-2",  model: "cliff_wall_wide_01",     cx: 205.5, cy: 134.0, rot:  86, scale: 1.08, sink: 0.90, chain: "ES" },
  { id: "Скала ВЮ-1",  model: "cliff_crag_tall_01",     cx: 205.0, cy: 123.5, rot:  84, scale: 1.04, sink: 0.95, chain: "ES" },
  { id: "Скала ВЮ-0",  model: "cliff_corner_01",        cx: 205.5, cy: 114.5, rot: 122, scale: 1.04, sink: 0.90, chain: "ES" },
  // East river-exit SOUTH canyon gorge extending cleanly to map border (X=215)
  { id: "Скала ВЮ-устье", model: "cliff_corner_01",     cx: 214.0, cy: 111.5, rot: 146, scale: 1.04, sink: 0.90, maxBaseZ: 0.25 },
  { id: "Уступ ВЮ-0",  model: "cliff_outcrop_slope_01", cx: 199.0, cy: 117.0, rot: 126, scale: 0.96, sink: 0.60 },
  { id: "Уступ ВЮ-3",  model: "cliff_ledge_mid_01",     cx: 197.5, cy: 207.5, rot:  72, scale: 0.94, sink: 0.65 },
  { id: "Уступ ВЮ-2",  model: "cliff_ledge_mid_01",     cx: 198.0, cy: 176.0, rot:  78, scale: 0.92, sink: 0.65 },
  // East South rear backing massifs (tucked tight behind front tier)
  { id: "Тыл ВЮ-1",    model: "cliff_wall_wide_01",     cx: 208.5, cy: 145.0, rot:  90, scale: 1.06, sink: 0.90, maxBaseZ: 0.45 },
  { id: "Тыл ВЮ-2",    model: "cliff_wall_wide_01",     cx: 208.5, cy: 173.0, rot:  90, scale: 1.06, sink: 0.90, maxBaseZ: 0.45 },
  { id: "Тыл ВЮ-3",    model: "cliff_wall_wide_01",     cx: 208.0, cy: 201.0, rot:  88, scale: 1.06, sink: 0.90, maxBaseZ: 0.45 },

  // ============================================================================
  // 6. EAST CANYON WALL — NORTH OF RIVER (Y = 6..92, framing East river gorge to X=215!)
  // ============================================================================
  { id: "Скала ВС-устье", model: "cliff_corner_01",     cx: 214.5, cy:  89.5, rot:  18, scale: 1.04, sink: 0.90, maxBaseZ: 0.30 },
  { id: "Уступ ВС-2",  model: "cliff_outcrop_slope_01", cx: 198.0, cy:  91.0, rot:  30, scale: 0.96, sink: 0.60 },
  { id: "Скала ВС-9",  model: "cliff_corner_01",        cx: 206.5, cy:  90.5, rot:  28, scale: 1.02, sink: 0.90, chain: "EN" },
  { id: "Скала ВС-8",  model: "cliff_corner_01",        cx: 205.5, cy:  84.0, rot:  48, scale: 1.04, sink: 0.90, chain: "EN" },
  { id: "Скала ВС-7",  model: "cliff_crag_tall_01",     cx: 204.5, cy:  76.0, rot:  68, scale: 1.04, sink: 0.95, chain: "EN" },
  { id: "Скала ВС-6",  model: "cliff_wall_wide_01",     cx: 203.5, cy:  66.0, rot:  84, scale: 1.06, sink: 0.90, chain: "EN" },
  { id: "Скала ВС-5",  model: "cliff_corner_01",        cx: 203.0, cy:  54.5, rot:  74, scale: 1.06, sink: 0.90, chain: "EN" },
  { id: "Скала ВС-4",  model: "cliff_wall_wide_01",     cx: 203.5, cy:  43.0, rot:  88, scale: 1.06, sink: 0.90, chain: "EN" },
  { id: "Скала ВС-3",  model: "cliff_crag_tall_01",     cx: 202.5, cy:  32.5, rot:  74, scale: 1.04, sink: 0.95, chain: "EN" },
  { id: "Скала ВС-2",  model: "cliff_wall_wide_01",     cx: 203.5, cy:  22.0, rot:  86, scale: 1.06, sink: 0.90, chain: "EN" },
  { id: "Скала ВС-1",  model: "cliff_corner_01",        cx: 203.0, cy:  11.0, rot:  78, scale: 1.08, sink: 0.90, chain: "EN" },
  { id: "Уступ ВС-1",  model: "cliff_ledge_mid_01",     cx: 198.0, cy:  41.0, rot:  80, scale: 0.92, sink: 0.65 },
  { id: "Скала СВ-1",  model: "cliff_wall_wide_01",     cx: 192.5, cy:   6.5, rot:  12, scale: 1.00, sink: 0.90 },
  // East North rear backing massifs (anchored flush with upper forest plateau!)
  { id: "Тыл ВС-1",    model: "cliff_wall_wide_01",     cx: 208.5, cy:  33.0, rot:  90, scale: 1.04, sink: 0.90, maxBaseZ: 0.45 },
  { id: "Тыл ВС-2",    model: "cliff_wall_wide_01",     cx: 208.5, cy:  60.0, rot:  90, scale: 1.04, sink: 0.90, maxBaseZ: 0.45 },
  { id: "Тыл ВС-3",    model: "cliff_wall_wide_01",     cx: 209.0, cy:  82.0, rot:  82, scale: 1.00, sink: 0.90, maxBaseZ: 0.35 },

  // ============================================================================
  // 7. SCATTERED BASE TALUS, RIVER-MOUTH FLANKERS & CHAPEL HILL BOULDERS
  // ============================================================================
  // South clearing & foreground cliff feet (visible right at hero spawn!)
  { id: "Валуны ЮЗ-1",  model: "boulder_cluster_01", cx:  76.5, cy: 252.5, rot:  24, scale: 0.98, sink: 0.30 },
  { id: "Валуны ЮЗ-3",  model: "boulder_cluster_01", cx:  73.5, cy: 256.5, rot: 112, scale: 1.02, sink: 0.30 },
  { id: "Валуны ЮЗ-2",  model: "boulder_cluster_01", cx:  58.5, cy: 238.5, rot: 145, scale: 1.02, sink: 0.35 },
  { id: "Валуны ЮВ-1",  model: "boulder_cluster_01", cx: 143.5, cy: 252.5, rot: 215, scale: 0.98, sink: 0.30 },
  { id: "Валуны ЮВ-3",  model: "boulder_cluster_01", cx: 146.5, cy: 256.5, rot: 288, scale: 1.02, sink: 0.30 },
  { id: "Валуны ЮВ-2",  model: "boulder_cluster_01", cx: 161.5, cy: 238.5, rot:  62, scale: 1.02, sink: 0.35 },
  // West wall foot talus & river entrance boulders (snug against cliff edge!)
  { id: "Валуны З-1",   model: "boulder_cluster_01", cx:  25.0, cy: 195.0, rot: 295, scale: 1.00, sink: 0.32 },
  { id: "Валуны З-2",   model: "boulder_cluster_01", cx:  25.0, cy: 153.5, rot:  40, scale: 0.94, sink: 0.30 },
  { id: "Валуны З-3",   model: "boulder_cluster_01", cx:  24.8, cy: 115.0, rot: 175, scale: 1.02, sink: 0.32 },
  { id: "Валуны З-6",   model: "boulder_cluster_01", cx:  28.5, cy:  95.5, rot:  28, scale: 0.96, sink: 0.32 },
  { id: "Валуны З-4",   model: "boulder_cluster_01", cx:  24.5, cy:  61.0, rot: 312, scale: 0.98, sink: 0.32 },
  { id: "Валуны З-5",   model: "boulder_cluster_01", cx:  25.0, cy:  32.5, rot: 118, scale: 0.95, sink: 0.30 },
  // East wall foot talus & river exit gorge guardian boulders
  { id: "Валуны В-1",   model: "boulder_cluster_01", cx: 194.0, cy: 196.0, rot:  82, scale: 1.00, sink: 0.32 },
  { id: "Валуны В-2",   model: "boulder_cluster_01", cx: 194.5, cy: 172.0, rot: 210, scale: 0.90, sink: 0.30 },
  { id: "Валуны В-5",   model: "boulder_cluster_01", cx: 205.5, cy: 108.0, rot: 130, scale: 1.04, sink: 0.32 },
  { id: "Валуны В-9",   model: "boulder_cluster_01", cx: 213.0, cy: 106.5, rot:  45, scale: 1.02, sink: 0.32 },
  { id: "Валуны В-6",   model: "boulder_cluster_01", cx: 193.0, cy: 114.5, rot: 260, scale: 0.98, sink: 0.32 },
  { id: "Валуны В-7",   model: "boulder_cluster_01", cx: 192.5, cy:  96.5, rot:  38, scale: 0.98, sink: 0.32 },
  { id: "Валуны В-8",   model: "boulder_cluster_01", cx: 205.5, cy:  94.5, rot: 192, scale: 1.00, sink: 0.32 },
  { id: "Валуны В-10",  model: "boulder_cluster_01", cx: 213.5, cy:  94.5, rot: 290, scale: 1.00, sink: 0.32 },
  { id: "Валуны В-3",   model: "boulder_cluster_01", cx: 195.0, cy:  59.0, rot:  55, scale: 0.98, sink: 0.32 },
  { id: "Валуны В-4",   model: "boulder_cluster_01", cx: 194.5, cy:  29.5, rot: 165, scale: 0.96, sink: 0.30 },
  // Chapel hill natural rocky slope boulders (overview_v1 right side — clear of walking loop!)
  { id: "Валуны Час-1", model: "boulder_cluster_01", cx: 172.5, cy: 152.0, rot:  32, scale: 0.88, sink: 0.32 },
  { id: "Валуны Час-2", model: "boulder_cluster_01", cx: 191.5, cy: 152.5, rot: 158, scale: 0.96, sink: 0.35 },
  { id: "Валуны Час-3", model: "boulder_cluster_01", cx: 193.5, cy: 132.5, rot: 280, scale: 0.92, sink: 0.35 },
];

// Protected points from `engine/tests/byliny_game.rs` (hero spawn, routes, bluff test starts, chapel, farm)
const PROTECTED = [
  { label: "spawn",     x: 103.6, y: 241.6, r: 16.0 },
  { label: "main1",     x: 114.0, y: 198.0, r: 10.0 },
  { label: "main2",     x: 120.0, y: 136.0, r: 10.0 },
  { label: "bridge",    x: 120.0, y: 124.0, r: 12.0 },
  { label: "ford",      x:  58.0, y: 120.5, r: 12.0 },
  { label: "farm",      x:  52.0, y: 165.0, r: 12.0 },
  { label: "west_test", x:  30.0, y: 165.0, r:  4.5 },
  { label: "east_test", x: 190.0, y: 165.0, r:  4.5 },
  { label: "chapel1",   x: 182.0, y: 138.0, r:  8.0 },
  { label: "chapel2",   x: 188.0, y: 144.0, r:  7.0 },
  { label: "east_loop", x: 164.0, y: 176.0, r:  8.0 },
  { label: "north1",    x: 110.0, y:  53.0, r: 12.0 },
  { label: "north2",    x: 110.0, y:  28.0, r: 12.0 },
  { label: "west_byp",  x:  68.0, y:  78.0, r: 10.0 },
  { label: "west_byp2", x:  82.0, y:  53.0, r: 10.0 },
];

function main() {
  const manifest = JSON.parse(readFileSync(MANIFEST_PATH, "utf8"));
  const heightAt = buildFinalHeightSampler(GAME_DIR);

  // 1) Register the 6 models in `games/byliny/game.json`
  const gamePath = join(GAME_DIR, "game.json");
  const game = JSON.parse(readFileSync(gamePath, "utf8"));
  for (const name of Object.keys(manifest)) {
    game.files.models[name] = {
      path: `models/${name}.glb`,
      solid: true,
      walkable: false,
    };
  }
  writeFileSync(gamePath, JSON.stringify(game, null, 2) + "\n", "utf8");

  // 2) Build terrain-sunk scene entries + contact-shadow footprints
  const scenePath = join(GAME_DIR, "scene.json");
  const scene = JSON.parse(readFileSync(scenePath, "utf8"));
  const cliffModelNames = new Set(Object.keys(manifest));
  const preserved = scene.objects.filter((o) => !cliffModelNames.has(o.model));

  const placedObjects = [];
  const footprints = [];

  for (const item of LAYOUT) {
    const info = manifest[item.model];
    if (!info) throw new Error(`Missing model in manifest: ${item.model}`);
    const [mw, md, mh] = info.size_blender;
    const w = +(mw * item.scale).toFixed(2);
    const d = +(md * item.scale).toFixed(2);
    const h = +(mh * item.scale).toFixed(2);
    const rad = (item.rot * Math.PI) / 180;
    const cos = Math.cos(rad);
    const sin = Math.sin(rad);

    // Sample terrain height across footprint perimeter + front toe so the cliff ALWAYS sinks cleanly
    // into the lowest meadow edge under its base (zero floating gaps!)
    let minZ = Infinity;
    let frontZ = Infinity;
    const sampleLocal = [
      [0, 0],
      [-0.45,  0.45], [0,  0.48], [0.45,  0.45], // front toe (local +Y)
      [-0.45,  0.00],             [0.45,  0.00],
      [-0.42, -0.38], [0, -0.40], [0.42, -0.38], // back
    ];
    for (let i = 0; i < sampleLocal.length; i++) {
      const [ux, uy] = sampleLocal[i];
      const lx = ux * w;
      const ly = uy * d;
      const wx = clamp(item.cx + cos * lx - sin * ly, 0, MAP_W);
      const wy = clamp(item.cy + sin * lx + cos * ly, 0, MAP_H);
      const z = heightAt(wx, wy);
      if (z < minZ) minZ = z;
      if (i >= 1 && i <= 3 && z < frontZ) frontZ = z;
    }

    // Clamp base_z cleanly below the lowest front/footprint terrain point (and optional maxBaseZ)
    const refZ = Math.min(minZ, frontZ);
    const rawBaseZ = refZ - item.sink;
    const baseZ = +(item.maxBaseZ !== undefined ? Math.min(rawBaseZ, item.maxBaseZ) : rawBaseZ).toFixed(2);

    // Verify safety clearance from protected test/route points (oriented box distance)
    for (const pt of PROTECTED) {
      const dx = pt.x - item.cx;
      const dy = pt.y - item.cy;
      const lx = dx * cos + dy * sin;
      const ly = -dx * sin + dy * cos;
      const ex = Math.max(0, Math.abs(lx) - w * 0.48);
      const ey = Math.max(0, Math.abs(ly) - d * 0.48);
      const dist = Math.hypot(ex, ey);
      if (dist < pt.r * 0.35) {
        console.warn(`WARNING: ${item.id} (${item.cx},${item.cy}) is close (${dist.toFixed(1)}m) to ${pt.label} (${pt.x},${pt.y})`);
      }
    }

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

    const isBoulder = item.model === "boulder_cluster_01";
    const hx = w * 0.46;
    const hy = d * 0.46;
    const skirt = isBoulder ? 1.8 : 3.2;
    footprints.push({
      cx: item.cx,
      cy: item.cy,
      hx,
      hy,
      cos,
      sin,
      skirt,
      strength: isBoulder ? 0.65 : 0.85,
      padR: Math.hypot(hx, hy) + skirt + 1.0,
    });
  }

  // 3) Automated oriented-box chain-overlap & perch check (projects actual rotated rock cores along pair vector!)
  const CORE_XY = {
    cliff_wall_wide_01: [7.2, 3.3],
    cliff_corner_01: [5.3, 3.2],
    cliff_crag_tall_01: [4.4, 3.6],
    cliff_outcrop_slope_01: [4.6, 2.7],
    cliff_ledge_mid_01: [4.3, 2.5],
  };
  const projHalf = (item, ux, uy) => {
    const [hx, hy] = CORE_XY[item.model] || [4, 3];
    const rad = (item.rot * Math.PI) / 180;
    const c = Math.cos(rad);
    const s = Math.sin(rad);
    // local X axis is (c, s), local Y axis is (-s, c)
    return Math.abs(ux * c + uy * s) * hx * item.scale + Math.abs(-ux * s + uy * c) * hy * item.scale;
  };
  const chains = {};
  for (const item of LAYOUT) {
    if (!item.chain) continue;
    (chains[item.chain] ??= []).push(item);
  }
  for (const [chName, list] of Object.entries(chains)) {
    for (let i = 0; i < list.length - 1; i++) {
      const a = list[i];
      const b = list[i + 1];
      const dx = b.cx - a.cx;
      const dy = b.cy - a.cy;
      const dist = Math.hypot(dx, dy);
      const ux = dx / dist;
      const uy = dy / dist;
      const overlap = projHalf(a, ux, uy) + projHalf(b, ux, uy) - dist;
      if (overlap < 0.8) {
        console.warn(`CHAIN GAP [${chName}]: ${a.id} -> ${b.id} dist=${dist.toFixed(1)}m oriented_overlap=${overlap.toFixed(1)}m`);
      }
    }
  }
  for (const obj of placedObjects) {
    if (obj.position[2] > 1.2 && !obj.name.startsWith("Тыл ")) {
      console.warn(`HIGH BASE: ${obj.name} baseZ=${obj.position[2]}m`);
    }
  }

  scene.objects = [...preserved, ...placedObjects];
  const lines = scene.objects.map((o) => `    ${JSON.stringify(o)}`).join(",\n");
  writeFileSync(scenePath, `{\n  "objects": [\n${lines}\n  ]\n}\n`, "utf8");
  writeFileSync(join(HERE, "cliff_footprints.json"), JSON.stringify(footprints, null, 2) + "\n", "utf8");
  console.log(`Placed ${placedObjects.length} cliff & boulder objects into games/byliny/scene.json and registered ${cliffModelNames.size} models in game.json.`);
}

main();
