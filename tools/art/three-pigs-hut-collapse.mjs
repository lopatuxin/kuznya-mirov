// Нарезает анимацию разрушения соломенной хижины из `art/three-pigs/straw-hut/raw/hut_collapse_v1.mp4`
// на чистом зелёном фоне в прозрачный лист спрайтов `games/three-pigs/images/straw_hut_collapse.png`
// ровно в игровом масштабе для привязки top_left в game.json.
//
// Запуск из корня репозитория: node tools/art/three-pigs-hut-collapse.mjs

import { spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import ffmpegPath from "./node_modules/ffmpeg-static/index.js";
import sharp from "./node_modules/sharp/lib/index.js";
import { colorEdgesFromFigure, keyGreen } from "./sheet.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "../..");
const ART = resolve(ROOT, "art/three-pigs/straw-hut");
const GAME_IMAGES = resolve(ROOT, "games/three-pigs/images");

const VIDEO_PATH = join(ART, "raw/hut_collapse_v1.mp4");
const META_PATH = join(ART, "hut_collapse_meta.json");
const OUT_PATH = join(GAME_IMAGES, "straw_hut_collapse.png");

const SRC_FIRST = 22;
const SRC_LAST = 75;
const FRAMES = 42;
const COLS = 7;
const ROWS = Math.ceil(FRAMES / COLS);
const MAX_SHEET_DIM = 4096;
const MARGIN = 4;

// Позиция объекта соломенной хижины в games/three-pigs/scene.json
const HUT_OBJ_X = 6.7;
const HUT_OBJ_Y = 2.24;

function sampleSourceIndices() {
  const indices = [];
  for (let i = 0; i < FRAMES; i++) {
    indices.push(Math.round(SRC_FIRST + (i * (SRC_LAST - SRC_FIRST)) / (FRAMES - 1)));
  }
  return indices;
}

function removeTinySpecks(rgba, W, H, minArea = 16) {
  const seen = new Uint8Array(W * H);
  const queue = new Int32Array(W * H);
  for (let y = 0; y < H; y++) {
    for (let x = 0; x < W; x++) {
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
          cx > 0 ? cur - 1 : -1,
          cx < W - 1 ? cur + 1 : -1,
          cy > 0 ? cur - W : -1,
          cy < H - 1 ? cur + W : -1,
        ];
        for (const nb of nbs) {
          if (nb >= 0 && !seen[nb] && rgba[nb * 4 + 3] >= 24) {
            seen[nb] = 1;
            queue[tail++] = nb;
          }
        }
      }
      if (tail < minArea) {
        for (let k = 0; k < tail; k++) {
          rgba[queue[k] * 4 + 3] = 0;
        }
      }
    }
  }
}

const meta = JSON.parse(readFileSync(META_PATH, "utf8"));
const { width: W, height: H, view, ppu } = meta;

const tempDir = mkdtempSync(join(tmpdir(), "hut-collapse-"));
try {
  const ff = spawnSync(
    ffmpegPath,
    ["-y", "-v", "error", "-i", VIDEO_PATH, "-vsync", "0", join(tempDir, "f_%04d.png")],
    { encoding: "utf8" },
  );
  if (ff.error) {
    throw new Error(`ffmpeg не запустился: ${ff.error.message}`);
  }
  if (ff.status !== 0) {
    throw new Error(`ffmpeg завершился с ошибкой (код ${ff.status}): ${ff.stderr || ""}`);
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
      throw new Error(`Размер кадра #${srcIdx} (${frameData.info.width}x${frameData.info.height}) не совпадает с ${W}x${H}`);
    }
    const rgba = keyGreen(frameData.data);
    colorEdgesFromFigure(rgba, W, H);
    removeTinySpecks(rgba, W, H, 16);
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
    throw new Error("После удаления зелёного фона не осталось видимых точек");
  }

  const left = Math.max(0, minX - MARGIN);
  const top = Math.max(0, minY - MARGIN);
  const right = Math.min(W - 1, maxX + MARGIN);
  const bottom = Math.min(H - 1, maxY + MARGIN);
  const boxW = right - left + 1;
  const boxH = bottom - top + 1;

  const scale = Math.min(0.45, Math.floor((MAX_SHEET_DIM / COLS) * 1000 / boxW) / 1000, Math.floor((MAX_SHEET_DIM / ROWS) * 1000 / boxH) / 1000);
  const cellW = Math.round(boxW * scale);
  const cellH = Math.round(boxH * scale);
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
  const offsetX = worldLeft - HUT_OBJ_X;
  const offsetY = worldTop - HUT_OBJ_Y;

  console.log("Generated", OUT_PATH);
  console.log("Source range:", `${SRC_FIRST}-${SRC_LAST}`, "sampled:", FRAMES, "frames", `(${COLS}x${ROWS})`);
  console.log("Union box (1920x1080):", { left, top, width: boxW, height: boxH });
  console.log("Scale:", scale, "Cell size:", `${cellW}x${cellH}`, "Sheet size:", `${sheetW}x${sheetH}`);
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
