// Нарезает анимацию опрокидывания чугунка с кипятком из `art/three-pigs/cauldron/raw/cauldron_pour_v2.mp4`
// поверх статичного фона `cauldron_pour_v3_plate.png` в прозрачный лист спрайтов `games/three-pigs/images/cauldron_pour.png`
// (42 кадра, сетка 7×6, ровно в игровом масштабе для привязки top_left в game.json).
//
// Запуск из корня репозитория: node tools/art/three-pigs-cauldron-pour.mjs

import { spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import ffmpegPath from "./node_modules/ffmpeg-static/index.js";
import sharp from "./node_modules/sharp/lib/index.js";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "../..");
const ART = resolve(ROOT, "art/three-pigs/cauldron");
const GAME_IMAGES = resolve(ROOT, "games/three-pigs/images");

const VIDEO_PATH = join(ART, "raw/cauldron_pour_v2.mp4");
const PLATE_PATH = join(ART, "cauldron_pour_v3_plate.png");
const META_PATH = join(ART, "cauldron_pour_v3_meta.json");
const EMPTY_CUTOUT_PATH = join(ART, "cauldron_empty_cutout.png");
const HUT_PATH = join(GAME_IMAGES, "straw_hut.png");
const OUT_PATH = join(GAME_IMAGES, "cauldron_pour.png");

const SRC_FIRST = 51;
const SRC_LAST = 199;
const FRAMES = 42;
const COLS = 7;
const ROWS = Math.ceil(FRAMES / COLS);
const SCALE = 0.42;
const MARGIN = 4;

// Позиция объекта чугунка в games/three-pigs/scene.json
const CAULDRON_OBJ_X = 13.1;
const CAULDRON_OBJ_Y = 2.5305;

function sampleSourceIndices() {
  const indices = [];
  for (let i = 0; i < FRAMES; i++) {
    indices.push(Math.round(SRC_FIRST + (i * (SRC_LAST - SRC_FIRST)) / (FRAMES - 1)));
  }
  return indices;
}

async function buildHutDilatedMask(meta) {
  const { width: W, height: H, view, ppu } = meta;
  const hutLeft = Math.round((6.7 - view.x) * ppu);
  const hutTop = Math.round((1.99 - view.y) * ppu);
  const hutW = Math.round(10.0 * ppu);
  const hutH = Math.round(8.05 * ppu);

  const hutScaled = await sharp(HUT_PATH)
    .resize(hutW, hutH, { fit: "fill" })
    .ensureAlpha()
    .raw()
    .toBuffer({ resolveWithObject: true });

  const mask = new Uint8Array(W * H);
  for (let y = 0; y < hutH; y++) {
    const dy = hutTop + y;
    if (dy < 0 || dy >= H) continue;
    for (let x = 0; x < hutW; x++) {
      const dx = hutLeft + x;
      if (dx < 0 || dx >= W) continue;
      if (hutScaled.data[(y * hutW + x) * 4 + 3] > 20) {
        mask[dy * W + dx] = 1;
      }
    }
  }

  const dilated = new Uint8Array(W * H);
  const R = 2;
  for (let y = 0; y < H; y++) {
    const y0 = Math.max(0, y - R);
    const y1 = Math.min(H - 1, y + R);
    for (let x = 0; x < W; x++) {
      const x0 = Math.max(0, x - R);
      const x1 = Math.min(W - 1, x + R);
      let hit = 0;
      for (let ny = y0; ny <= y1 && !hit; ny++) {
        const row = ny * W;
        for (let nx = x0; nx <= x1; nx++) {
          if (mask[row + nx]) {
            hit = 1;
            break;
          }
        }
      }
      dilated[y * W + x] = hit;
    }
  }
  return { exact: mask, dilated };
}

async function buildHandleCorridorMask(meta) {
  const { width: W, height: H, cauldronRect } = meta;
  const cEmpty = await sharp(EMPTY_CUTOUT_PATH)
    .resize(cauldronRect.width, cauldronRect.height, { fit: "fill" })
    .ensureAlpha()
    .raw()
    .toBuffer({ resolveWithObject: true });

  // Берём только саму дужку (выше горловины чугунка, y < 228) и расширяем на 7px —
  // туда целиком попадает дужка на всех 42 кадрах, но НЕ попадают контуры ветки слева, сверху и в просвете под веткой.
  const archMaxLocalY = Math.min(cauldronRect.height, Math.max(0, 228 - cauldronRect.top));
  const rawArch = new Uint8Array(W * H);
  for (let y = 0; y < archMaxLocalY; y++) {
    const dy = cauldronRect.top + y;
    if (dy < 0 || dy >= H) continue;
    for (let x = 0; x < cauldronRect.width; x++) {
      const dx = cauldronRect.left + x;
      if (dx < 0 || dx >= W) continue;
      if (cEmpty.data[(y * cauldronRect.width + x) * 4 + 3] > 60) {
        rawArch[dy * W + dx] = 1;
      }
    }
  }

  const corridor = new Uint8Array(W * H);
  const R = 9;
  const r2 = R * R;
  for (let y = Math.max(0, cauldronRect.top - R); y < Math.min(H, 238); y++) {
    for (let x = Math.max(0, cauldronRect.left + 180); x < Math.min(W, cauldronRect.left + cauldronRect.width + R); x++) {
      let hit = 0;
      for (let dy = -R; dy <= R && !hit; dy++) {
        const ny = y + dy;
        if (ny < 0 || ny >= H) continue;
        const row = ny * W;
        for (let dx = -R; dx <= R; dx++) {
          const nx = x + dx;
          if (dx * dx + dy * dy <= r2 && nx >= 0 && nx < W && rawArch[row + nx]) {
            hit = 1;
            break;
          }
        }
      }
      corridor[y * W + x] = hit;
    }
  }
  return corridor;
}

function keyFrameAgainstPlate(rgb, plateRgb, hutMasks, handleCorridor, W, H) {
  const { exact: hutExact, dilated: hutDil } = hutMasks;
  const X0 = 540;
  const X1 = 1645;
  const Y0 = 40;
  const Y1 = 1070;

  let s0 = 0;
  let s1 = 0;
  let s2 = 0;
  let bn = 0;
  for (let y = 400; y < 900; y += 8) {
    for (let x = 1650; x < 1880; x += 8) {
      const i = (y * W + x) * 3;
      s0 += rgb[i] - plateRgb[i];
      s1 += rgb[i + 1] - plateRgb[i + 1];
      s2 += rgb[i + 2] - plateRgb[i + 2];
      bn++;
    }
  }
  const b0 = Math.round(s0 / bn);
  const b1 = Math.round(s1 / bn);
  const b2 = Math.round(s2 / bn);

  const CLEAR_OPEN = 28;
  const SOLID_OPEN = 62;
  const CLEAR_HUT = 42;
  const SOLID_HUT = 82;
  const diff = new Float32Array(W * H);
  const hutFlag = new Uint8Array(W * H);

  for (let y = Y0; y < Y1; y++) {
    for (let x = X0; x < X1; x++) {
      // Деревянная жердь слева от дужки слегка пружинит при рывке верёвки — она статична в straw_hut.png.
      // Ниже y=205 на x=900..945 заходит левый бок наклоняющегося чугунка (#56..#60), выше него — только ветка.
      if (x < 900 && y < 260) continue;
      if (x < 960 && y < 205) continue;
      // Левее узла верёвки на стене/крыше могут появляться только светлые клубы пара
      if (x < 715) {
        if (y < 340 || y > 840) continue;
        const i = (y * W + x) * 3;
        const luma = (rgb[i] + rgb[i + 1] + rgb[i + 2]) / 3;
        if (luma < 160) continue;
      }

      const p = y * W + x;
      const i = p * 3;
      const r = rgb[i] - b0;
      const g = rgb[i + 1] - b1;
      const b = rgb[i + 2] - b2;
      const luma = (r + g + b) / 3;
      const chroma = Math.max(r, g, b) - Math.min(r, g, b);

      // Подавляем прогиб коричневой ветки в верхней зоне (y < 235), не трогая тёмно-серую железную дужку.
      const isWarmWood = r > g + 10 && r > b + 18;
      if (y < 235 && x >= 900 && x < 1155 && isWarmWood) {
        continue;
      }

      const inRopeKnot = x >= 742 && x <= 812 && y >= 340 && y <= 475;
      const inHandleCorridor = handleCorridor[p] === 1;
      const isDarkIron = chroma <= 26 && luma < 135;

      // В верхней зоне ветки (y < 228) любые сдвинутые контуры и просветы неба вокруг ветки вне узкого
      // коридора самой дужки убираем широким сравнением с фоном (R=9), чтобы вокруг ветки не появлялись
      // лишние линии при её прогибе.
      const inUpperBranchZone = y < 228 && x >= 900 && x < 1165 && !inHandleCorridor;
      if (inUpperBranchZone) {
        let bestBranch = 1e9;
        const R = 9;
        const ny0 = Math.max(0, y - R);
        const ny1 = Math.min(H - 1, y + R);
        const nx0 = Math.max(0, x - R);
        const nx1 = Math.min(W - 1, x + R);
        for (let ny = ny0; ny <= ny1; ny++) {
          let pi = (ny * W + nx0) * 3;
          for (let nx = nx0; nx <= nx1; nx++, pi += 3) {
            const d = Math.abs(r - plateRgb[pi]) + Math.abs(g - plateRgb[pi + 1]) + Math.abs(b - plateRgb[pi + 2]);
            if (d < bestBranch) {
              bestBranch = d;
              if (bestBranch <= CLEAR_HUT) break;
            }
          }
          if (bestBranch <= CLEAR_HUT) break;
        }
        if (bestBranch <= CLEAR_HUT) continue;
        hutFlag[p] = 1;
        diff[p] = bestBranch;
        continue;
      }

      // Над чистой травой рядом с краем крыши (где верёвка выходит от окна) не расширяем маску хижины.
      const inRopeBand = x >= 742 && x <= 940 && y >= 340 && y <= 480;
      const onHutBase = inRopeBand ? hutExact[p] === 1 : hutDil[p] === 1;
      const onHut = onHutBase && !inRopeKnot && !(inHandleCorridor && isDarkIron);
      if (onHut) hutFlag[p] = 1;

      const R = inHandleCorridor && isDarkIron ? 0 : onHut ? 5 : 1;
      const clearThr = onHut ? CLEAR_HUT : CLEAR_OPEN;

      let best = 1e9;
      const ny0 = Math.max(0, y - R);
      const ny1 = Math.min(H - 1, y + R);
      const nx0 = Math.max(0, x - R);
      const nx1 = Math.min(W - 1, x + R);
      for (let ny = ny0; ny <= ny1; ny++) {
        let pi = (ny * W + nx0) * 3;
        for (let nx = nx0; nx <= nx1; nx++, pi += 3) {
          const d = Math.abs(r - plateRgb[pi]) + Math.abs(g - plateRgb[pi + 1]) + Math.abs(b - plateRgb[pi + 2]);
          if (d < best) {
            best = d;
            if (best <= clearThr) break;
          }
        }
        if (best <= clearThr) break;
      }
      // Тонкий жёлто-зелёный контур тени котла на траве перед ударом воды не должен вылезать отдельным кольцом
      if (y > 760 && best < 110 && g > b + 28 && r > b + 22) {
        continue;
      }
      // Одиночное пятнышко на линии горизонта справа далеко от котла (не брызги и не пар)
      if (x > 1320 && y < 420 && best < 95 && g > b + 15) {
        continue;
      }
      diff[p] = best;
    }
  }

  const rgba = Buffer.alloc(W * H * 4);
  for (let y = Y0; y < Y1; y++) {
    for (let x = X0; x < X1; x++) {
      const p = y * W + x;
      const onHut = hutFlag[p] === 1;
      const clearThr = onHut ? CLEAR_HUT : CLEAR_OPEN;
      const solidThr = onHut ? SOLID_HUT : SOLID_OPEN;
      const d0 = diff[p];
      if (d0 <= clearThr) continue;
      let sum = 0;
      for (let dy = -1; dy <= 1; dy++) {
        const row = (y + dy) * W;
        for (let dx = -1; dx <= 1; dx++) sum += diff[row + x + dx];
      }
      const level = Math.min(d0, sum / 9);
      if (level <= clearThr) continue;
      const alpha = Math.round(255 * Math.min(1, (level - clearThr) / (solidThr - clearThr)));
      const i3 = p * 3;
      const i4 = p * 4;
      rgba[i4] = Math.min(255, Math.max(0, rgb[i3] - b0));
      rgba[i4 + 1] = Math.min(255, Math.max(0, rgb[i3 + 1] - b1));
      rgba[i4 + 2] = Math.min(255, Math.max(0, rgb[i3 + 2] - b2));
      rgba[i4 + 3] = alpha;
    }
  }

  // В просвете под веткой между левой и правой ветвями дужки (x=1015..1095, y=165..222) вертикальным
  // открытием снимаем тонкие 2–3px горизонтальные «усики» от прогибающегося контура ветки.
  const bY0 = 165;
  const bY1 = 222;
  const bX0 = 1015;
  const bX1 = 1095;
  const vCore = new Uint8Array(W * H);
  for (let y = bY0; y < bY1; y++) {
    for (let x = bX0; x < bX1; x++) {
      let allOpaque = 1;
      for (let dy = -2; dy <= 2; dy++) {
        if (rgba[((y + dy) * W + x) * 4 + 3] < 80) {
          allOpaque = 0;
          break;
        }
      }
      vCore[y * W + x] = allOpaque;
    }
  }
  for (let y = bY0; y < bY1; y++) {
    for (let x = bX0; x < bX1; x++) {
      const p = y * W + x;
      if (rgba[p * 4 + 3] === 0) continue;
      const luma = (rgba[p * 4] + rgba[p * 4 + 1] + rgba[p * 4 + 2]) / 3;
      if (luma > 145) continue;
      let nearCore = 0;
      for (let dy = -2; dy <= 2; dy++) {
        if (vCore[(y + dy) * W + x]) {
          nearCore = 1;
          break;
        }
      }
      if (!nearCore) rgba[p * 4 + 3] = 0;
    }
  }

  // Внутри узкого коридора дужки замыкаем (дилатация 4px -> эрозия 4px) узкие 2–4px выемки,
  // возникающие там, где чёрная дужка пересекает чёрный контур ветки на фоне (|чёрный - чёрный| ≈ 0),
  // восстанавливая исходные тёмно-серые пиксели железа из этого же кадра видео.
  const cY0 = 115;
  const cY1 = 235;
  const cX0 = 945;
  const cX1 = 1165;
  const closeR = 4;
  const cDil = new Uint8Array(W * H);
  for (let y = cY0; y < cY1; y++) {
    for (let x = cX0; x < cX1; x++) {
      let hit = 0;
      for (let dy = -closeR; dy <= closeR && !hit; dy++) {
        const row = (y + dy) * W;
        for (let dx = -closeR; dx <= closeR; dx++) {
          if (dx * dx + dy * dy <= closeR * closeR && rgba[(row + x + dx) * 4 + 3] >= 100) {
            hit = 1;
            break;
          }
        }
      }
      cDil[y * W + x] = hit;
    }
  }
  for (let y = cY0; y < cY1; y++) {
    for (let x = cX0; x < cX1; x++) {
      const p = y * W + x;
      if (handleCorridor[p] !== 1 || rgba[p * 4 + 3] >= 200) continue;
      const i3 = p * 3;
      const r = rgb[i3] - b0;
      const g = rgb[i3 + 1] - b1;
      const b = rgb[i3 + 2] - b2;
      const luma = (r + g + b) / 3;
      const chroma = Math.max(r, g, b) - Math.min(r, g, b);
      if (chroma > 26 || luma >= 135) continue;
      let allDil = 1;
      for (let dy = -closeR; dy <= closeR && allDil; dy++) {
        const row = (y + dy) * W;
        for (let dx = -closeR; dx <= closeR; dx++) {
          if (dx * dx + dy * dy <= closeR * closeR && !cDil[row + x + dx]) {
            allDil = 0;
            break;
          }
        }
      }
      if (allDil) {
        const i4 = p * 4;
        rgba[i4] = Math.min(255, Math.max(0, r));
        rgba[i4 + 1] = Math.min(255, Math.max(0, g));
        rgba[i4 + 2] = Math.min(255, Math.max(0, b));
        rgba[i4 + 3] = 255;
      }
    }
  }

  // Убираем мелкую пыль (< 35 точек), сохраняя все брызги и капли
  const seen = new Uint8Array(W * H);
  const queue = new Int32Array(W * H);
  for (let y = Y0; y < Y1; y++) {
    for (let x = X0; x < X1; x++) {
      const start = y * W + x;
      if (seen[start] || rgba[start * 4 + 3] < 24) continue;
      let head = 0;
      let tail = 0;
      queue[tail++] = start;
      seen[start] = 1;
      while (head < tail) {
        const cur = queue[head++];
        const cx = cur % W;
        const cy = (cur - cx) / W;
        const nbs = [
          cx > X0 ? cur - 1 : -1,
          cx < X1 - 1 ? cur + 1 : -1,
          cy > Y0 ? cur - W : -1,
          cy < Y1 - 1 ? cur + W : -1,
        ];
        for (const nb of nbs) {
          if (nb >= 0 && !seen[nb] && rgba[nb * 4 + 3] >= 24) {
            seen[nb] = 1;
            queue[tail++] = nb;
          }
        }
      }
      if (tail < 35) {
        for (let k = 0; k < tail; k++) rgba[queue[k] * 4 + 3] = 0;
      }
    }
  }

  // Заливаем внутренние дырки (< 900 точек), где тёмный чугунок совпал с линией горизонта на фоне
  const seenH = new Uint8Array(W * H);
  for (let y = Y0; y < Y1; y++) {
    for (let x = X0; x < X1; x++) {
      const start = y * W + x;
      if (seenH[start] || rgba[start * 4 + 3] >= 24) continue;
      let head = 0;
      let tail = 0;
      let touchesBorder = false;
      queue[tail++] = start;
      seenH[start] = 1;
      while (head < tail) {
        const cur = queue[head++];
        const cx = cur % W;
        const cy = (cur - cx) / W;
        if (cx === X0 || cx === X1 - 1 || cy === Y0 || cy === Y1 - 1) touchesBorder = true;
        const nbs = [
          cx > X0 ? cur - 1 : -1,
          cx < X1 - 1 ? cur + 1 : -1,
          cy > Y0 ? cur - W : -1,
          cy < Y1 - 1 ? cur + W : -1,
        ];
        for (const nb of nbs) {
          if (nb >= 0 && !seenH[nb] && rgba[nb * 4 + 3] < 24) {
            seenH[nb] = 1;
            queue[tail++] = nb;
          }
        }
      }
      if (!touchesBorder && tail < 900) {
        for (let k = 0; k < tail; k++) {
          const p = queue[k];
          const i3 = p * 3;
          const i4 = p * 4;
          rgba[i4] = Math.min(255, Math.max(0, rgb[i3] - b0));
          rgba[i4 + 1] = Math.min(255, Math.max(0, rgb[i3 + 1] - b1));
          rgba[i4 + 2] = Math.min(255, Math.max(0, rgb[i3 + 2] - b2));
          rgba[i4 + 3] = 255;
        }
      }
    }
  }

  return rgba;
}

const meta = JSON.parse(readFileSync(META_PATH, "utf8"));
const { width: W, height: H, view, ppu } = meta;
const plateData = await sharp(PLATE_PATH).removeAlpha().raw().toBuffer({ resolveWithObject: true });
if (plateData.info.width !== W || plateData.info.height !== H) {
  throw new Error(`Размер фона ${plateData.info.width}x${plateData.info.height} не совпадает с метаданными ${W}x${H}`);
}
const plateRgb = plateData.data;
const hutMask = await buildHutDilatedMask(meta);
const handleCorridor = await buildHandleCorridorMask(meta);

const tempDir = mkdtempSync(join(tmpdir(), "cauldron-pour-"));
try {
  const ff = spawnSync(
    ffmpegPath,
    ["-y", "-v", "error", "-i", VIDEO_PATH, "-vsync", "0", join(tempDir, "f_%04d.png")],
    { encoding: "utf8" }
  );
  if (ff.error) {
    throw new Error(`ffmpeg не запустился: ${ff.error.message}`);
  }
  if (ff.status !== 0) {
    throw new Error(`ffmpeg завершился с ошибкой (код ${ff.status}, сигнал ${ff.signal}): ${ff.stderr || ""}`);
  }

  const indices = sampleSourceIndices();
  const keyedFrames = [];
  let minX = W;
  let minY = H;
  let maxX = -1;
  let maxY = -1;

  for (let i = 0; i < indices.length; i++) {
    const srcIdx = indices[i];
    const frameData = await sharp(join(tempDir, `f_${String(srcIdx).padStart(4, "0")}.png`))
      .removeAlpha()
      .raw()
      .toBuffer({ resolveWithObject: true });
    if (frameData.info.width !== W || frameData.info.height !== H) {
      throw new Error(`Размер кадра #${srcIdx} (${frameData.info.width}x${frameData.info.height}) не совпадает с фоном ${W}x${H}`);
    }
    const rgb = frameData.data;
    const rgba = keyFrameAgainstPlate(rgb, plateRgb, hutMask, handleCorridor, W, H);
    keyedFrames.push(rgba);

    for (let y = 0; y < H; y++) {
      const row = y * W;
      for (let x = 0; x < W; x++) {
        if (rgba[(row + x) * 4 + 3] >= 26) {
          if (x < minX) minX = x;
          if (x > maxX) maxX = x;
          if (y < minY) minY = y;
          if (y > maxY) maxY = y;
        }
      }
    }
  }

  if (maxX < minX || maxY < minY) {
    throw new Error("После вычитания фона не осталось видимых точек");
  }

  const left = Math.max(0, minX - MARGIN);
  const top = Math.max(0, minY - MARGIN);
  const right = Math.min(W - 1, maxX + MARGIN);
  const bottom = Math.min(H - 1, maxY + MARGIN);
  const boxW = right - left + 1;
  const boxH = bottom - top + 1;

  const cellW = Math.round(boxW * SCALE);
  const cellH = Math.round(boxH * SCALE);
  const sheetW = cellW * COLS;
  const sheetH = cellH * ROWS;

  const composites = [];
  for (let i = 0; i < keyedFrames.length; i++) {
    const cellBuf = await sharp(keyedFrames[i], { raw: { width: W, height: H, channels: 4 } })
      .extract({ left, top, width: boxW, height: boxH })
      .resize(cellW, cellH, { fit: "fill", kernel: "lanczos3" })
      .png()
      .toBuffer();
    composites.push({
      input: cellBuf,
      left: (i % COLS) * cellW,
      top: Math.floor(i / COLS) * cellH,
    });
  }

  await sharp({
    create: { width: sheetW, height: sheetH, channels: 4, background: { r: 0, g: 0, b: 0, alpha: 0 } },
  })
    .composite(composites)
    .png({ compressionLevel: 9 })
    .toFile(OUT_PATH);

  const worldLeft = view.x + left / ppu;
  const worldTop = view.y + top / ppu;
  const worldW = boxW / ppu;
  const worldH = boxH / ppu;
  const offsetX = worldLeft - CAULDRON_OBJ_X;
  const offsetY = worldTop - CAULDRON_OBJ_Y;

  console.log("Generated", OUT_PATH);
  console.log("Source range:", `${SRC_FIRST}-${SRC_LAST}`, "sampled:", FRAMES, "frames", `(${COLS}x${ROWS})`);
  console.log("Union box (1920x1080):", { left, top, width: boxW, height: boxH });
  console.log("Cell size:", `${cellW}x${cellH}`, "Sheet size:", `${sheetW}x${sheetH}`);
  console.log("game.json placement:", {
    frames: FRAMES,
    columns: COLS,
    frame_by: "anim_frame",
    size: [Number(worldW.toFixed(4)), Number(worldH.toFixed(4))],
    anchor: "top_left",
    offset: [Number(offsetX.toFixed(4)), Number(offsetY.toFixed(4))],
  });
} finally {
  rmSync(tempDir, { recursive: true, force: true });
}
