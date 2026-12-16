// Графика окна настроек «Трёх поросят» в едином стиле окон победы/поражения и дерева улучшений
// (утверждённый образец: art/three-pigs/settings/concept-1-parchment-settings.jpg).
// Убирает внешний белый фон исходников, собирает чистые PNG 1:1 под ui_reference 1920×1080
// в games/three-pigs/images/ui/, печатает точные координаты для screens.json и строит превью.
// Запуск из корня репозитория: node tools/art/three-pigs-settings.mjs

import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "./node_modules/sharp/lib/index.js";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "../..");
const OUT = resolve(ROOT, "games/three-pigs/images/ui");
const SETTINGS_ART = resolve(ROOT, "art/three-pigs/settings");
const SETTINGS_KIT = resolve(SETTINGS_ART, "kit");
const TREE_KIT = resolve(ROOT, "art/three-pigs/tree/kit");
const CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe";

mkdirSync(OUT, { recursive: true });
mkdirSync(SETTINGS_KIT, { recursive: true });

function dataUri(absPath, mime) {
  return `data:${mime};base64,${readFileSync(absPath).toString("base64")}`;
}

function bufDataUri(buf, mime = "image/png") {
  return `data:${mime};base64,${buf.toString("base64")}`;
}

const fontUri = dataUri(resolve(ROOT, "games/three-pigs/fonts/Rubik.ttf"), "font/ttf");

/**
 * Убирает внешний белый фон (#FFFFFF) заливкой от краёв изображения.
 * Пограничные сглаженные пиксели с белой примесью корректно де-маттятся:
 * если пиксель лежит на границе с фоном, восстанавливаем альфу и исходный цвет
 * (без белой каймы на тёмном фоне поляны).
 */
async function removeOuterWhiteBg(filePath, { whiteDist = 26, featherDist = 92 } = {}) {
  const { data, info } = await sharp(filePath).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  const { width: w, height: h } = info;
  const out = Buffer.from(data);

  // Если картинка уже с прозрачным углом — ничего не трогаем
  if (out[3] < 16) {
    return sharp(out, { raw: { width: w, height: h, channels: 4 } }).png().toBuffer();
  }

  const total = w * h;
  const bg = new Uint8Array(total);
  const queue = new Int32Array(total);
  let head = 0;
  let tail = 0;

  function distFromWhite(idx) {
    const p = idx * 4;
    const dr = 255 - out[p];
    const dg = 255 - out[p + 1];
    const db = 255 - out[p + 2];
    return Math.max(dr, dg, db);
  }

  function trySeed(x, y) {
    const idx = y * w + x;
    if (bg[idx]) return;
    if (distFromWhite(idx) <= whiteDist) {
      bg[idx] = 1;
      queue[tail++] = idx;
    }
  }

  for (let x = 0; x < w; x++) {
    trySeed(x, 0);
    trySeed(x, h - 1);
  }
  for (let y = 0; y < h; y++) {
    trySeed(0, y);
    trySeed(w - 1, y);
  }

  while (head < tail) {
    const cur = queue[head++];
    const x = cur % w;
    const y = (cur - x) / w;
    if (x > 0) trySeed(x - 1, y);
    if (x + 1 < w) trySeed(x + 1, y);
    if (y > 0) trySeed(x, y - 1);
    if (y + 1 < h) trySeed(x, y + 1);
  }

  // Полностью обнуляем альфу у залитых фоновых пикселей
  for (let i = 0; i < total; i++) {
    if (bg[i]) {
      out[i * 4 + 3] = 0;
    }
  }

  // Де-маттинг 2-пиксельного ореола вдоль внешней границы с белым фоном:
  // у мультяшной графики внешний контур тёмный (#1b120e) или насыщенный зелёный,
  // поэтому серовато-белые пограничные пиксели (r≈g≈b > 120) — это антиалиасинг с #FFFFFF.
  let frontier = new Uint8Array(total);
  for (let y = 1; y < h - 1; y++) {
    for (let x = 1; x < w - 1; x++) {
      const idx = y * w + x;
      if (bg[idx]) continue;
      if (bg[idx - 1] || bg[idx + 1] || bg[idx - w] || bg[idx + w]) {
        frontier[idx] = 1;
      }
    }
  }
  // Вторая ступень (на случай 2px антиалиасинга)
  const frontier2 = new Uint8Array(total);
  for (let y = 1; y < h - 1; y++) {
    for (let x = 1; x < w - 1; x++) {
      const idx = y * w + x;
      if (bg[idx] || frontier[idx]) continue;
      if (frontier[idx - 1] || frontier[idx + 1] || frontier[idx - w] || frontier[idx + w]) {
        frontier2[idx] = 1;
      }
    }
  }

  function demattePixel(idx, strength) {
    const p = idx * 4;
    const r = out[p];
    const g = out[p + 1];
    const b = out[p + 2];
    const minC = Math.min(r, g, b);
    const maxC = Math.max(r, g, b);
    const sat = maxC - minC;
    const dWhite = 255 - minC;

    // Почти белый пограничный пиксель убираем в полупрозрачность
    if (dWhite <= featherDist && sat <= 40) {
      // Предполагаем смешение тёмного контура (27,18,14) с белым (255,255,255)
      const lum = (r + g + b) / 3;
      const alphaF = Math.max(0, Math.min(1, (255 - lum) / (255 - 24)));
      const a = Math.round(alphaF * 255 * strength);
      if (a <= 4) {
        out[p + 3] = 0;
      } else {
        const af = a / 255;
        out[p] = Math.max(0, Math.min(255, Math.round((r - 255 * (1 - af)) / af)));
        out[p + 1] = Math.max(0, Math.min(255, Math.round((g - 255 * (1 - af)) / af)));
        out[p + 2] = Math.max(0, Math.min(255, Math.round((b - 255 * (1 - af)) / af)));
        out[p + 3] = a;
      }
    } else if (minC > 130 && sat <= 90) {
      // Светлая примесь белого на цветном краю (например зелёная полоска без тёмного контура)
      const alphaF = Math.max(0, Math.min(1, (255 - minC) / 145));
      const a = Math.round(alphaF * 255);
      if (a <= 6) {
        out[p + 3] = 0;
      } else if (a < 250) {
        const af = a / 255;
        out[p] = Math.max(0, Math.min(255, Math.round((r - 255 * (1 - af)) / af)));
        out[p + 1] = Math.max(0, Math.min(255, Math.round((g - 255 * (1 - af)) / af)));
        out[p + 2] = Math.max(0, Math.min(255, Math.round((b - 255 * (1 - af)) / af)));
        out[p + 3] = a;
      }
    }
  }

  for (let i = 0; i < total; i++) {
    if (frontier[i]) demattePixel(i, 1.0);
  }
  for (let i = 0; i < total; i++) {
    if (frontier2[i]) demattePixel(i, 1.0);
  }

  return sharp(out, { raw: { width: w, height: h, channels: 4 } }).png().toBuffer();
}

function findBands(hasPixel, mergeGap) {
  const raw = [];
  for (let i = 0; i < hasPixel.length; i++) {
    if (hasPixel[i] && (i === 0 || !hasPixel[i - 1])) {
      raw.push([i, i]);
    } else if (hasPixel[i]) {
      raw[raw.length - 1][1] = i;
    }
  }
  const merged = [];
  for (const band of raw) {
    if (merged.length > 0 && band[0] - merged[merged.length - 1][1] <= mergeGap) {
      merged[merged.length - 1][1] = band[1];
    } else {
      merged.push([...band]);
    }
  }
  return merged.filter(([a, b]) => b - a >= 12);
}

async function tightTrim(buf, alphaThreshold = 16, pad = 2) {
  const { data, info } = await sharp(buf).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  const { width: w, height: h } = info;
  let minX = w;
  let maxX = -1;
  let minY = h;
  let maxY = -1;
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      if (data[(y * w + x) * 4 + 3] >= alphaThreshold) {
        if (x < minX) minX = x;
        if (x > maxX) maxX = x;
        if (y < minY) minY = y;
        if (y > maxY) maxY = y;
      }
    }
  }
  const left = Math.max(0, minX - pad);
  const top = Math.max(0, minY - pad);
  const right = Math.min(w - 1, maxX + pad);
  const bottom = Math.min(h - 1, maxY + pad);
  return sharp(buf)
    .extract({ left, top, width: right - left + 1, height: bottom - top + 1 })
    .png()
    .toBuffer();
}

async function sliceSheetByRows(bufOrPath, expectedColsPerRow, { rowGap = 24, colGap = 32, alphaMin = 16 } = {}) {
  const { data, info } = await sharp(bufOrPath).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  const { width: w, height: h } = info;
  const rowHas = new Uint8Array(h);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      if (data[(y * w + x) * 4 + 3] >= alphaMin) {
        rowHas[y] = 1;
        break;
      }
    }
  }
  const yBands = findBands(rowHas, rowGap);
  if (yBands.length !== expectedColsPerRow.length) {
    throw new Error(`expected ${expectedColsPerRow.length} rows, got ${yBands.length}`);
  }
  const items = [];
  for (let r = 0; r < yBands.length; r++) {
    const [y0, y1] = yBands[r];
    const colHas = new Uint8Array(w);
    for (let x = 0; x < w; x++) {
      for (let y = y0; y <= y1; y++) {
        if (data[(y * w + x) * 4 + 3] >= alphaMin) {
          colHas[x] = 1;
          break;
        }
      }
    }
    const xBands = findBands(colHas, colGap);
    if (xBands.length !== expectedColsPerRow[r]) {
      throw new Error(`row ${r}: expected ${expectedColsPerRow[r]} cols, got ${xBands.length}`);
    }
    for (const [x0, x1] of xBands) {
      const left = Math.max(0, x0 - 4);
      const top = Math.max(0, y0 - 4);
      const right = Math.min(w - 1, x1 + 4);
      const bottom = Math.min(h - 1, y1 + 4);
      const cell = await sharp(bufOrPath)
        .extract({ left, top, width: right - left + 1, height: bottom - top + 1 })
        .png()
        .toBuffer();
      items.push(await tightTrim(cell, alphaMin, 2));
    }
  }
  return items;
}

async function fitOnCanvas(buf, canvasW, canvasH, { padX = 0, padY = 0, shiftY = 0 } = {}) {
  const maxW = Math.max(1, canvasW - padX * 2);
  const maxH = Math.max(1, canvasH - padY * 2);
  const resized = await sharp(buf).resize(maxW, maxH, { fit: "inside", kernel: "lanczos3" }).png().toBuffer();
  const meta = await sharp(resized).metadata();
  const left = Math.round((canvasW - meta.width) / 2);
  const top = Math.round((canvasH - meta.height) / 2 + shiftY);
  return sharp({
    create: { width: canvasW, height: canvasH, channels: 4, background: { r: 0, g: 0, b: 0, alpha: 0 } },
  })
    .composite([{ input: resized, left, top }])
    .png()
    .toBuffer();
}

async function fitButton9Slice(buf, canvasW, canvasH, { padX = 2, padY = 2, shiftY = 0, brightness = 1, capRatio = 0.25 } = {}) {
  const maxW = Math.max(1, canvasW - padX * 2);
  const maxH = Math.max(1, canvasH - padY * 2);
  let basePipe = sharp(buf).resize({ height: maxH, kernel: "lanczos3" });
  if (brightness !== 1) {
    basePipe = basePipe.modulate({ brightness });
  }
  const byH = await basePipe.png().toBuffer();
  const meta = await sharp(byH).metadata();
  let finalBuf;
  if (meta.width >= maxW) {
    finalBuf = await sharp(byH).resize(maxW, maxH, { fit: "inside", kernel: "lanczos3" }).png().toBuffer();
  } else {
    const cap = Math.min(Math.floor(meta.width * capRatio), Math.floor(maxW / 2) - 2);
    const midSrcW = meta.width - cap * 2;
    const midDstW = maxW - cap * 2;
    const leftPart = await sharp(byH).extract({ left: 0, top: 0, width: cap, height: meta.height }).png().toBuffer();
    const midPart = await sharp(byH)
      .extract({ left: cap, top: 0, width: midSrcW, height: meta.height })
      .resize(midDstW, meta.height, { fit: "fill", kernel: "lanczos3" })
      .png()
      .toBuffer();
    const rightPart = await sharp(byH)
      .extract({ left: meta.width - cap, top: 0, width: cap, height: meta.height })
      .png()
      .toBuffer();
    finalBuf = await sharp({
      create: { width: maxW, height: meta.height, channels: 4, background: { r: 0, g: 0, b: 0, alpha: 0 } },
    })
      .composite([
        { input: leftPart, left: 0, top: 0 },
        { input: midPart, left: cap, top: 0 },
        { input: rightPart, left: cap + midDstW, top: 0 },
      ])
      .png()
      .toBuffer();
  }
  const fMeta = await sharp(finalBuf).metadata();
  const left = Math.round((canvasW - fMeta.width) / 2);
  const top = Math.round((canvasH - fMeta.height) / 2 + shiftY);
  return sharp({
    create: { width: canvasW, height: canvasH, channels: 4, background: { r: 0, g: 0, b: 0, alpha: 0 } },
  })
    .composite([{ input: finalBuf, left, top }])
    .png()
    .toBuffer();
}

const work = mkdtempSync(join(tmpdir(), "three-pigs-settings-"));

function wrapHtml(w, h, body) {
  return `<!doctype html>
<html>
<head>
<meta charset="utf-8"/>
<style>
  @font-face {
    font-family: "RubikUI";
    src: url("${fontUri}") format("truetype");
    font-weight: 800;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    width: ${w}px; height: ${h}px; overflow: hidden;
    background: transparent;
    font-family: "RubikUI", sans-serif;
    font-variant-numeric: tabular-nums;
    -webkit-font-smoothing: antialiased;
  }
  .root { position: relative; width: ${w}px; height: ${h}px; }
</style>
</head>
<body><div class="root">${body}</div></body>
</html>`;
}

async function renderHtmlPng(name, w, h, html, outAbsPath) {
  const winW = Math.max(w, 640);
  const winH = Math.max(h, 400);
  const htmlPath = join(work, `${name}.html`);
  const rawPath = join(work, `${name}.png`);
  const prof = join(work, `prof-${name}`);
  mkdirSync(prof, { recursive: true });
  writeFileSync(htmlPath, html, "utf8");
  execFileSync(
    CHROME,
    [
      "--headless=new",
      "--disable-gpu",
      "--no-sandbox",
      "--hide-scrollbars",
      "--force-device-scale-factor=1",
      `--window-size=${winW},${winH}`,
      `--user-data-dir=${prof}`,
      "--default-background-color=00000000",
      `--screenshot=${rawPath}`,
      `file:///${htmlPath.replace(/\\/g, "/")}`,
    ],
    { stdio: "ignore" },
  );
  if (winW !== w || winH !== h) {
    await sharp(rawPath).extract({ left: 0, top: 0, width: w, height: h }).png().toFile(outAbsPath);
  } else {
    await sharp(rawPath).png().toFile(outAbsPath);
  }
}

try {
  // 1. Очистка внешнего белого фона и сохранение чистых исходников с альфой
  const panelClean = await removeOuterWhiteBg(join(SETTINGS_KIT, "settings_panel_base_raw.png"));
  await sharp(panelClean).png().toFile(join(SETTINGS_KIT, "settings_panel_base.png"));

  const controlsClean = await removeOuterWhiteBg(join(SETTINGS_KIT, "settings_controls_sheet_raw.png"));
  await sharp(controlsClean).png().toFile(join(SETTINGS_KIT, "settings_controls_sheet.png"));

  // 2. Панель настроек (1020×840 — ровно в масштабе victory_panel / defeat_panel!)
  const PANEL_W = 1020;
  const PANEL_H = 840;
  const panelTrim = await tightTrim(panelClean, 16, 2);
  const panelTrimMeta = await sharp(panelTrim).metadata();
  console.log("panel trimmed:", panelTrimMeta.width, "x", panelTrimMeta.height);

  const panelBuf = await fitOnCanvas(panelTrim, PANEL_W, PANEL_H, { padX: 8, padY: 8 });
  await sharp(panelBuf).png().toFile(join(OUT, "settings_panel.png"));

  // Измеряем точные границы пергамента и 3 иконок в итоговой панели 1020×840
  async function measurePanel(buf) {
    const { data, info } = await sharp(buf).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
    const w = info.width;
    const h = info.height;

    // Ищем границы светлого пергамента по центральной горизонтали (y = 380) и вертикали (x = 550, ниже ленты y >= 180)
    let parchMinX = w;
    let parchMaxX = 0;
    for (let x = 0; x < w; x++) {
      const i = (380 * w + x) * 4;
      if (data[i + 3] > 200 && data[i] > 215 && data[i + 1] > 195 && data[i + 2] > 150) {
        if (x < parchMinX) parchMinX = x;
        if (x > parchMaxX) parchMaxX = x;
      }
    }
    let parchMinY = h;
    let parchMaxY = 0;
    for (let y = 180; y < h; y++) {
      const i = (y * w + 550) * 4;
      if (data[i + 3] > 200 && data[i] > 215 && data[i + 1] > 195 && data[i + 2] > 150) {
        if (y < parchMinY) parchMinY = y;
        if (y > parchMaxY) parchMaxY = y;
      }
    }
    console.log("parchment box:", {
      x: [parchMinX, parchMaxX],
      y: [parchMinY, parchMaxY],
      offsetXFromCenter: [parchMinX - PANEL_W / 2, parchMaxX - PANEL_W / 2],
      offsetYFromCenter: [parchMinY - PANEL_H / 2, parchMaxY - PANEL_H / 2],
    });

    // Ищем 3 иконки в левой колонке пергамента
    const searchX0 = parchMinX + 40;
    const searchX1 = parchMinX + 200;
    const rowDark = [];
    for (let y = parchMinY + 35; y <= parchMaxY - 35; y++) {
      let cnt = 0;
      let minX = w;
      let maxX = 0;
      for (let x = searchX0; x <= searchX1; x++) {
        const i = (y * w + x) * 4;
        if (data[i + 3] < 200) continue;
        const r = data[i];
        const g = data[i + 1];
        const b = data[i + 2];
        if (!(r > 210 && g > 190 && b > 145)) {
          cnt++;
          if (x < minX) minX = x;
          if (x > maxX) maxX = x;
        }
      }
      if (cnt > 6) rowDark.push({ y, minX, maxX });
    }
    const bands = [];
    for (const r of rowDark) {
      if (!bands.length || r.y > bands[bands.length - 1].y1 + 10) {
        bands.push({ y0: r.y, y1: r.y, minX: r.minX, maxX: r.maxX });
      } else {
        const b = bands[bands.length - 1];
        b.y1 = r.y;
        b.minX = Math.min(b.minX, r.minX);
        b.maxX = Math.max(b.maxX, r.maxX);
      }
    }
    const iconInfos = bands
      .filter((b) => b.y1 - b.y0 >= 25)
      .map((b) => {
        const cy = Math.round((b.y0 + b.y1) / 2);
        return {
          xRange: [b.minX, b.maxX],
          yRange: [b.y0, b.y1],
          rightEdgeOffsetX: b.maxX - PANEL_W / 2,
          centerOffsetY: cy - PANEL_H / 2,
        };
      });
    console.log("settings_panel icon bands (offset from center [510,420]):", iconInfos);

    // Ищем нижний край деревянной рамы (для позиционирования кнопки поверх нижней кромки)
    let frameMaxY = 0;
    for (let y = h - 1; y >= 0; y--) {
      const i = (y * w + Math.round(w / 2)) * 4;
      if (data[i + 3] > 200) {
        frameMaxY = y;
        break;
      }
    }
    console.log("bottom frame Y:", frameMaxY, "offset from center:", frameMaxY - PANEL_H / 2);
    return { parchMinX, parchMaxX, parchMinY, parchMaxY, iconInfos, frameMaxY };
  }

  const metrics = await measurePanel(panelBuf);

  // 3. Нарезка 5 деталей контролов (3 строки: [1, 1, 3])
  const [trackRaw, fillRaw, knobRaw, switchOffRaw, switchOnRaw] = await sliceSheetByRows(controlsClean, [1, 1, 3], {
    rowGap: 24,
    colGap: 32,
    alphaMin: 16,
  });

  for (const [label, buf] of [
    ["trackRaw", trackRaw],
    ["fillRaw", fillRaw],
    ["knobRaw", knobRaw],
    ["switchOffRaw", switchOffRaw],
    ["switchOnRaw", switchOnRaw],
  ]) {
    const m = await sharp(buf).metadata();
    console.log(label, m.width, "x", m.height);
  }

  // Ползунок: 288×38 (желобок с 9-slice, зелёная заливка точно внутри тёмного углубления!)
  const SLIDER_W = 288;
  const SLIDER_H = 38;
  const trackResized = await sharp(trackRaw).resize(SLIDER_W, SLIDER_H, { fit: "fill", kernel: "lanczos3" }).png().toBuffer();
  await sharp(trackResized).png().toFile(join(OUT, "settings_slider_back.png"));

  // Заполняем внутреннее тёмное углубление плотно и аккуратно (отступ на толщину кованого ободка 7px)
  const padTop = 7;
  const padBot = 8;
  const padSide = 8;
  const fillInnerH = SLIDER_H - padTop - padBot;
  const fillInnerW = SLIDER_W - padSide * 2;
  console.log("slider trough inset:", { padTop, padBot, padSide, fillInnerW, fillInnerH });

  const fillInnerBuf = await sharp(fillRaw).resize(fillInnerW, fillInnerH, { fit: "fill", kernel: "lanczos3" }).png().toBuffer();
  const fillCanvasBuf = await sharp({
    create: { width: SLIDER_W, height: SLIDER_H, channels: 4, background: { r: 0, g: 0, b: 0, alpha: 0 } },
  })
    .composite([{ input: fillInnerBuf, left: padSide, top: padTop }])
    .png()
    .toBuffer();
  await sharp(fillCanvasBuf).png().toFile(join(OUT, "settings_slider_fill.png"));

  // Бегунок: 56×56
  const KNOB_SIZE = 56;
  const knobBuf = await fitOnCanvas(knobRaw, KNOB_SIZE, KNOB_SIZE, { padX: 1, padY: 1 });
  await sharp(knobBuf).png().toFile(join(OUT, "settings_slider_knob.png"));

  // Чекбоксы: 72×72, выровненные по квадратной чугунной рамке пиксел-в-пиксел!
  // У switchOnRaw галочка выступает вверх и вправо за пределы чугунной рамки.
  // Найдём левую/нижнюю границы рамки (они идентичны по пропорциям у обоих!) и отмасштабируем так,
  // чтобы квадратная рамка была ровно 62×62 у обоих на холсте 72×72 (left=3, top=7),
  // а выступающий хвостик галочки спокойно ложился в правые/верхние 7px поля.
  const SW_CANVAS = 72;
  const SW_BOX = 62;
  const SW_BOX_LEFT = 3;
  const SW_BOX_TOP = 7;

  const offMeta = await sharp(switchOffRaw).metadata();
  const onMeta = await sharp(switchOnRaw).metadata();
  // Определяем реальный размер квадратной рамки в switchOnRaw по левому нижнему углу (где нет галочки)
  const { data: onData } = await sharp(switchOnRaw).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  // Высота рамки в switchOnRaw: по левому краю (x = 12% ширины) ищем самую верхнюю непрозрачную точку рамки
  const probeX = Math.round(onMeta.width * 0.16);
  let onFrameTop = 0;
  for (let y = 0; y < onMeta.height; y++) {
    if (onData[(y * onMeta.width + probeX) * 4 + 3] > 200) {
      onFrameTop = y;
      break;
    }
  }
  const onFrameH = onMeta.height - onFrameTop;
  // Масштаб для switchOnRaw такой же, чтобы его рамка высотой onFrameH стала SW_BOX!
  const onScale = SW_BOX / onFrameH;
  const onScaledW = Math.min(SW_CANVAS - SW_BOX_LEFT, Math.round(onMeta.width * onScale));
  const onScaledH = Math.min(SW_CANVAS, Math.round(onMeta.height * onScale));
  const onTop = Math.max(0, Math.round(SW_BOX_TOP - onFrameTop * onScale));

  const switchOffScaled = await sharp(switchOffRaw).resize(SW_BOX, SW_BOX, { fit: "fill", kernel: "lanczos3" }).png().toBuffer();
  const switchOffCanvas = await sharp({
    create: { width: SW_CANVAS, height: SW_CANVAS, channels: 4, background: { r: 0, g: 0, b: 0, alpha: 0 } },
  })
    .composite([{ input: switchOffScaled, left: SW_BOX_LEFT, top: SW_BOX_TOP }])
    .png()
    .toBuffer();
  await sharp(switchOffCanvas).png().toFile(join(OUT, "settings_switch_off.png"));

  const switchOnScaled = await sharp(switchOnRaw).resize(onScaledW, onScaledH, { fit: "fill", kernel: "lanczos3" }).png().toBuffer();
  const switchOnCanvas = await sharp({
    create: { width: SW_CANVAS, height: SW_CANVAS, channels: 4, background: { r: 0, g: 0, b: 0, alpha: 0 } },
  })
    .composite([{ input: switchOnScaled, left: SW_BOX_LEFT, top: onTop }])
    .png()
    .toBuffer();
  await sharp(switchOnCanvas).png().toFile(join(OUT, "settings_switch_on.png"));
  console.log("switch alignment:", { offSize: [offMeta.width, offMeta.height], onSize: [onMeta.width, onMeta.height], onFrameTop, onFrameH, onScaledW, onScaledH, onTop });

  // 4. Кнопки из единого рисованного набора raw_buttons_sheet_v3.png (зелёная кнопка с чугунными уголками)
  const buttons = await sliceSheetByRows(join(TREE_KIT, "raw_buttons_sheet_v3.png"), [2, 2], { rowGap: 28, colGap: 32 });
  const [, , , wideGreenRaw] = buttons;

  async function renderActionBtn(baseName, rawBtn, w, h, iconSvg, label, fontSize) {
    for (const [suffix, brightness, shiftY] of [
      ["", 1.0, 0],
      ["_hover", 1.11, -1],
      ["_pressed", 0.87, 2],
    ]) {
      const fitted = await fitButton9Slice(rawBtn, w, h, { padX: 2, padY: 2, brightness, shiftY, capRatio: 0.25 });
      const bgUri = bufDataUri(fitted);
      await renderHtmlPng(
        `${baseName}${suffix}`,
        w,
        h,
        wrapHtml(
          w,
          h,
          `<img src="${bgUri}" style="position:absolute;left:0;top:0;width:${w}px;height:${h}px;"/>
           <div style="
             position:absolute;left:0;width:${w}px;top:${Math.round(shiftY - 1)}px;height:${h}px;
             display:flex;align-items:center;justify-content:center;gap:14px;
             padding:0 28px;
           ">
             ${iconSvg}
             <span style="
               font-size:${fontSize}px;font-weight:800;letter-spacing:1.4px;color:#fffdf2;
               -webkit-text-stroke:7px #1c1008;paint-order:stroke fill;
               text-shadow:0 3px 0 #1c1008;
               white-space:nowrap;
             ">${label}</span>
           </div>`,
        ),
        join(OUT, `${baseName}${suffix}.png`),
      );
    }
  }

  const playIconSvg = `<svg width="28" height="28" viewBox="0 0 28 28" style="flex-shrink:0;overflow:visible;">
    <polygon points="5,3 25,14 5,25" fill="#fffdf2" stroke="#1c1008" stroke-width="4.5" stroke-linejoin="round"/>
  </svg>`;

  const backIconSvg = `<svg width="30" height="28" viewBox="0 0 32 28" style="flex-shrink:0;overflow:visible;">
    <polygon points="4,14 17,3 17,9.5 28,9.5 28,18.5 17,18.5 17,25" fill="#fffdf2" stroke="#1c1008" stroke-width="4.2" stroke-linejoin="round"/>
  </svg>`;

  await renderActionBtn("settings_continue_btn", wideGreenRaw, 380, 96, playIconSvg, "ПРОДОЛЖИТЬ", 30);
  await renderActionBtn("menu_back_btn", wideGreenRaw, 340, 94, backIconSvg, "НАЗАД", 32);

  // 5. Вычисляем раскладку элементов в координатах screens.json (от центра 1920×1080)
  // Панель стоит на offset [0, -10] размером [1020, 840], точно как victory_panel / defeat_panel
  const PANEL_CY = -10;
  const rowY = metrics.iconInfos.map((ic) => ic.centerOffsetY + PANEL_CY);
  const iconRightX = Math.max(...metrics.iconInfos.map((ic) => ic.rightEdgeOffsetX));
  const parchRightX = metrics.parchMaxX - PANEL_W / 2;

  const layout = {
    panelOffset: [0, PANEL_CY],
    panelSize: [PANEL_W, PANEL_H],
    rowY,
    labelLeftEdge: iconRightX + 22,
    parchRightX,
    btnOffsetY: metrics.frameMaxY - PANEL_H / 2 + PANEL_CY - 28,
  };
  console.log("COMPUTED LAYOUT:", layout);

  // Точные координаты для screens.json
  const labelLeftEdge = iconRightX + 20;
  const labelW = 166;
  const labelCenterX = Math.round(labelLeftEdge + labelW / 2); // left-aligned от labelLeftEdge
  const fullLabelW = 340;
  const fullLabelCenterX = Math.round(labelLeftEdge + fullLabelW / 2);

  const numW = 84;
  const numRightEdge = parchRightX - 44;
  const numCenterX = Math.round(numRightEdge - numW / 2);

  const sliderRightEdge = numRightEdge - numW - 14;
  const sliderCenterX = Math.round(sliderRightEdge - SLIDER_W / 2);
  // Выравниваем правый край кованой рамки чекбокса (left=3, w=62 -> right=65 на холсте 72) ровно по numRightEdge
  const switchCenterX = Math.round(numRightEdge - (SW_BOX_LEFT + SW_BOX - SW_CANVAS / 2));
  const btnY = 358; // в одну линию с кнопками victory_panel / defeat_panel

  console.log("SCREENS.JSON COORDS:", {
    panel: { offset: [0, PANEL_CY], size: [PANEL_W, PANEL_H] },
    musicRowY: rowY[0],
    soundRowY: rowY[1],
    fullRowY: rowY[2],
    label: { x: labelCenterX, w: labelW },
    fullLabel: { x: fullLabelCenterX, w: fullLabelW },
    slider: { x: sliderCenterX, size: [SLIDER_W, SLIDER_H], knobSize: [KNOB_SIZE, KNOB_SIZE] },
    num: { x: numCenterX, w: numW },
    switch: { x: switchCenterX, size: [SW_CANVAS, SW_CANVAS] },
    btnY,
  });

  // 6. Собираем превью поверх поляны (1920×1080) по точным формулам движка!
  const bgUri = dataUri(resolve(ROOT, "games/three-pigs/images/clearing_bg.png"), "image/png");
  const panelUri = bufDataUri(panelBuf);
  const trackUri = bufDataUri(trackResized);
  const fillUri = bufDataUri(fillCanvasBuf);
  const knobUri = bufDataUri(knobBuf);
  const swOnUri = bufDataUri(switchOnCanvas);
  const swOffUri = bufDataUri(switchOffCanvas);
  const contBtnUri = dataUri(join(OUT, "settings_continue_btn.png"), "image/png");
  const backBtnUri = dataUri(join(OUT, "menu_back_btn.png"), "image/png");

  function centeredImg(uri, cxOff, cyOff, w, h) {
    const left = Math.round(960 + cxOff - w / 2);
    const top = Math.round(540 + cyOff - h / 2);
    return `<img src="${uri}" style="position:absolute;left:${left}px;top:${top}px;width:${w}px;height:${h}px;"/>`;
  }
  function centeredText(text, cxOff, cyOff, w, h, fontSize, color, align = "left") {
    const left = Math.round(960 + cxOff - w / 2);
    const top = Math.round(540 + cyOff - h / 2);
    const jc = align === "right" ? "flex-end" : align === "center" ? "center" : "flex-start";
    return `<div style="position:absolute;left:${left}px;top:${top}px;width:${w}px;height:${h}px;display:flex;align-items:center;justify-content:${jc};font-size:${fontSize}px;font-weight:800;color:${color};">${text}</div>`;
  }
  function sliderHtml(cxOff, cyOff, volume) {
    const left = Math.round(960 + cxOff - SLIDER_W / 2);
    const top = Math.round(540 + cyOff - SLIDER_H / 2);
    const travel = SLIDER_W - KNOB_SIZE;
    const knobCenterX = left + KNOB_SIZE / 2 + (travel * volume) / 100;
    const fillW = Math.round(knobCenterX - left);
    const knobLeft = Math.round(knobCenterX - KNOB_SIZE / 2);
    const knobTop = Math.round(top + (SLIDER_H - KNOB_SIZE) / 2);
    return `
      <img src="${trackUri}" style="position:absolute;left:${left}px;top:${top}px;width:${SLIDER_W}px;height:${SLIDER_H}px;"/>
      <div style="position:absolute;left:${left}px;top:${top}px;width:${fillW}px;height:${SLIDER_H}px;overflow:hidden;">
        <img src="${fillUri}" style="position:absolute;left:0;top:0;width:${SLIDER_W}px;height:${SLIDER_H}px;"/>
      </div>
      <img src="${knobUri}" style="position:absolute;left:${knobLeft}px;top:${knobTop}px;width:${KNOB_SIZE}px;height:${KNOB_SIZE}px;"/>
    `;
  }

  // Превью 1: как в бою (80 / 100, Во весь экран вкл, кнопка «ПРОДОЛЖИТЬ»)
  await renderHtmlPng(
    "preview_settings",
    1920,
    1080,
    wrapHtml(
      1920,
      1080,
      `<img src="${bgUri}" style="position:absolute;left:0;top:0;width:1920px;height:1080px;object-fit:cover;"/>
       <div style="position:absolute;inset:0;background:rgba(20,11,6,0.6);"></div>
       ${centeredImg(panelUri, 0, PANEL_CY, PANEL_W, PANEL_H)}
       ${centeredText("Музыка", labelCenterX, rowY[0], labelW, 48, 34, "#3b200c", "left")}
       ${sliderHtml(sliderCenterX, rowY[0], 80)}
       ${centeredText("80", numCenterX, rowY[0], numW, 48, 34, "#3b200c", "right")}
       ${centeredText("Звуки", labelCenterX, rowY[1], labelW, 48, 34, "#3b200c", "left")}
       ${sliderHtml(sliderCenterX, rowY[1], 100)}
       ${centeredText("100", numCenterX, rowY[1], numW, 48, 34, "#3b200c", "right")}
       ${centeredText("Во весь экран", fullLabelCenterX, rowY[2], fullLabelW, 48, 34, "#3b200c", "left")}
       ${centeredImg(swOnUri, switchCenterX, rowY[2], SW_CANVAS, SW_CANVAS)}
       ${centeredImg(contBtnUri, 0, btnY, 380, 96)}`,
    ),
    join(SETTINGS_ART, "preview_settings.png"),
  );

  // Превью 2: граничный случай (0 / 50, Во весь экран выкл, кнопка «НАЗАД»)
  await renderHtmlPng(
    "preview_settings_edge",
    1920,
    1080,
    wrapHtml(
      1920,
      1080,
      `<img src="${bgUri}" style="position:absolute;left:0;top:0;width:1920px;height:1080px;object-fit:cover;"/>
       <div style="position:absolute;inset:0;background:rgba(20,11,6,0.6);"></div>
       ${centeredImg(panelUri, 0, PANEL_CY, PANEL_W, PANEL_H)}
       ${centeredText("Музыка", labelCenterX, rowY[0], labelW, 48, 34, "#3b200c", "left")}
       ${sliderHtml(sliderCenterX, rowY[0], 0)}
       ${centeredText("0", numCenterX, rowY[0], numW, 48, 34, "#3b200c", "right")}
       ${centeredText("Звуки", labelCenterX, rowY[1], labelW, 48, 34, "#3b200c", "left")}
       ${sliderHtml(sliderCenterX, rowY[1], 50)}
       ${centeredText("50", numCenterX, rowY[1], numW, 48, 34, "#3b200c", "right")}
       ${centeredText("Во весь экран", fullLabelCenterX, rowY[2], fullLabelW, 48, 34, "#3b200c", "left")}
       ${centeredImg(swOffUri, switchCenterX, rowY[2], SW_CANVAS, SW_CANVAS)}
       ${centeredImg(backBtnUri, 0, btnY, 340, 94)}`,
    ),
    join(SETTINGS_ART, "preview_settings_edge.png"),
  );

  console.log("Settings UI kit assembled in", OUT);
} finally {
  rmSync(work, { recursive: true, force: true });
}
