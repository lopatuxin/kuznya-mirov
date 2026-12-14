// Графика экрана дерева развития «Трёх поросят» (вариант 2 — чертёж строителя на верстаке,
// образец: art/three-pigs/tree/concept-2-workbench-blueprint.jpg).
// Нарезает и собирает готовые PNG 1:1 под ui_reference 1920×1080 в games/three-pigs/images/ui/
// из рисованных листов art/three-pigs/tree/kit/ и сохраняет лист проверки art/three-pigs/tree/kit_preview_v2.png.
// Запуск из корня репозитория: node tools/art/three-pigs-tree.mjs

import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "./node_modules/sharp/lib/index.js";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "../..");
const OUT = resolve(ROOT, "games/three-pigs/images/ui");
const TREE_ART = resolve(ROOT, "art/three-pigs/tree");
const KIT = resolve(TREE_ART, "kit");
const CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe";

mkdirSync(OUT, { recursive: true });

function dataUri(absPath, mime) {
  return `data:${mime};base64,${readFileSync(absPath).toString("base64")}`;
}

function bufDataUri(buf, mime = "image/png") {
  return `data:${mime};base64,${buf.toString("base64")}`;
}

const fontUri = dataUri(resolve(ROOT, "games/three-pigs/fonts/Rubik.ttf"), "font/ttf");

/**
 * Находит полосы (диапазоны) по оси, объединяя внутренние просветы меньше `mergeGap`
 * (чтобы искорки, капли и клубы пара не отрывались от своей иконки, но соседние ячейки
 * листа с широким прозрачным полем делились точно).
 */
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

/**
 * Плотно обрезает прозрачную рамку вокруг фрагмента PNG (`alpha >= alphaThreshold`).
 */
async function tightTrim(buf, alphaThreshold = 12, pad = 2) {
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
  if (maxX < minX || maxY < minY) {
    throw new Error("Пустой фрагмент при обрезке по альфе");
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

/**
 * Нарезает прозрачный лист на ряды и колонки с проверкой точного числа элементов в каждом ряду.
 */
async function sliceSheetByRows(fileName, expectedColsPerRow, { rowGap = 24, colGap = 32, alphaMin = 12 } = {}) {
  const filePath = join(KIT, fileName);
  const { data, info } = await sharp(filePath).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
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
    throw new Error(
      `${fileName}: ожидалось рядов ${expectedColsPerRow.length}, найдено ${yBands.length}: ${JSON.stringify(yBands)}`,
    );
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
      throw new Error(
        `${fileName} ряд ${r}: ожидалось элементов ${expectedColsPerRow[r]}, найдено ${xBands.length}: ${JSON.stringify(xBands)}`,
      );
    }
    for (const [x0, x1] of xBands) {
      const pad = 4;
      const left = Math.max(0, x0 - pad);
      const top = Math.max(0, y0 - pad);
      const right = Math.min(w - 1, x1 + pad);
      const bottom = Math.min(h - 1, y1 + pad);
      const cell = await sharp(filePath)
        .extract({ left, top, width: right - left + 1, height: bottom - top + 1 })
        .png()
        .toBuffer();
      items.push(await tightTrim(cell, alphaMin, 2));
    }
  }
  return items;
}

/**
 * Вписывает вырезанный элемент в целевой прозрачный холст с сохранением пропорций и отступами.
 */
async function fitOnCanvas(buf, canvasW, canvasH, { padX = 0, padY = 0, shiftY = 0, brightness = 1, saturation = 1 } = {}) {
  const maxW = Math.max(1, canvasW - padX * 2);
  const maxH = Math.max(1, canvasH - padY * 2);
  let pipeline = sharp(buf).resize(maxW, maxH, { fit: "inside", kernel: "lanczos3" });
  if (brightness !== 1 || saturation !== 1) {
    pipeline = pipeline.modulate({ brightness, saturation });
  }
  const resized = await pipeline.png().toBuffer();
  const meta = await sharp(resized).metadata();
  const left = Math.round((canvasW - meta.width) / 2);
  const top = Math.max(0, Math.min(canvasH - meta.height, Math.round((canvasH - meta.height) / 2 + shiftY)));
  return sharp({
    create: { width: canvasW, height: canvasH, channels: 4, background: { r: 0, g: 0, b: 0, alpha: 0 } },
  })
    .composite([{ input: resized, left, top }])
    .png()
    .toBuffer();
}

async function fitButton9Slice(buf, canvasW, canvasH, { padX = 2, padY = 3, shiftY = 0, brightness = 1, capRatio = 0.26 } = {}) {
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
  const top = Math.max(0, Math.min(canvasH - fMeta.height, Math.round((canvasH - fMeta.height) / 2 + shiftY)));
  return sharp({
    create: { width: canvasW, height: canvasH, channels: 4, background: { r: 0, g: 0, b: 0, alpha: 0 } },
  })
    .composite([{ input: finalBuf, left, top }])
    .png()
    .toBuffer();
}

async function svgToBuffer(svg, w, h) {
  return sharp(Buffer.from(svg), { density: 288 })
    .resize(w, h, { kernel: "lanczos3" })
    .png()
    .toBuffer();
}

function wrapHtml(w, h, body) {
  return `<!doctype html>
<html>
<head>
<meta charset="utf-8"/>
<style>
  @font-face {
    font-family: "RubikGame";
    src: url("${fontUri}") format("truetype");
    font-weight: 800;
    font-style: normal;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body { width: ${w}px; height: ${h}px; overflow: hidden; background: transparent; font-family: "RubikGame", sans-serif; }
  .stage { position: relative; width: ${w}px; height: ${h}px; overflow: hidden; background: transparent; }
</style>
</head>
<body><div class="stage">${body}</div></body>
</html>`;
}

const workDir = mkdtempSync(join(tmpdir(), "three-pigs-tree-ui-"));

async function renderHtmlPng(name, w, h, html, outFile) {
  const winW = Math.max(w, 640);
  const winH = Math.max(h, 400);
  const htmlPath = join(workDir, `${name}.html`);
  const rawPath = join(workDir, `${name}_raw.png`);
  const profileDir = join(workDir, `prof-${name}`);
  mkdirSync(profileDir, { recursive: true });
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
      `--user-data-dir=${profileDir}`,
      "--default-background-color=00000000",
      `--screenshot=${rawPath}`,
      `file:///${htmlPath.replace(/\\/g, "/")}`,
    ],
    { stdio: "ignore" },
  );
  if (winW !== w || winH !== h) {
    await sharp(rawPath).extract({ left: 0, top: 0, width: w, height: h }).png().toFile(join(OUT, outFile));
  } else {
    await sharp(rawPath).png().toFile(join(OUT, outFile));
  }
}

try {
  // 0. Широкий фон верстака и пергамента (2640×1080 — с запасом по +360px с каждого края под широкие окна)
  // Центральный лист пергамента из workbench_blueprint_bg_raw.jpg остаётся точно в своих прежних координатах 1920×1080.
  {
    const W = 2640;
    const H = 1080;
    const PAD_X = 360;
    const orig = await sharp(join(TREE_ART, "workbench_blueprint_bg_raw.jpg"))
      .resize(1920, H, { fit: "fill", kernel: "lanczos3" })
      .ensureAlpha()
      .raw()
      .toBuffer({ resolveWithObject: true });
    const wideRef = await sharp(join(TREE_ART, "workbench_blueprint_bg_wide_raw.jpg"))
      .resize(1920, H, { fit: "fill", kernel: "lanczos3" })
      .ensureAlpha()
      .raw()
      .toBuffer({ resolveWithObject: true });

    // Чистая полоса горизонтальных дубовых досок без пергамента и без уголков из wideRef (x=1265..1765, ширина 500px)
    const plankX0 = 1265;
    const plankW = 500;
    const out = Buffer.alloc(W * H * 4);

    // Заполняем весь холст 2640×1080 бесшовными горизонтальными досками с плавным перехлёстом (без зеркальной симметрии!)
    const tileStep = 400; // перекрытие 100px для плавного кроссфейда
    const overlap = plankW - tileStep;
    const samplePlank = (x, y) => {
      const k = Math.floor(x / tileStep);
      const local = x - k * tileStep;
      const sx1 = plankX0 + local;
      const si1 = (y * 1920 + sx1) * 4;
      if (local < overlap && k > 0) {
        const t = local / overlap;
        const sx0 = plankX0 + tileStep + local;
        const si0 = (y * 1920 + sx0) * 4;
        return [
          Math.round(wideRef.data[si0] * (1 - t) + wideRef.data[si1] * t),
          Math.round(wideRef.data[si0 + 1] * (1 - t) + wideRef.data[si1 + 1] * t),
          Math.round(wideRef.data[si0 + 2] * (1 - t) + wideRef.data[si1 + 2] * t),
        ];
      }
      return [wideRef.data[si1], wideRef.data[si1 + 1], wideRef.data[si1 + 2]];
    };

    for (let y = 0; y < H; y++) {
      for (let x = 0; x < W; x++) {
        const [r, g, b] = samplePlank(x, y);
        const di = (y * W + x) * 4;
        out[di] = r;
        out[di + 1] = g;
        out[di + 2] = b;
        out[di + 3] = 255;
      }
    }

    // Определяем маску старых 4 железных уголков в orig (только в угловых квадратах 160×160, не трогая пергамент)
    const cornerMask = new Uint8Array(1920 * H);
    const isCornerIronOrEdge = (r, g, b) => {
      if (r > 175 && g > 155 && b > 115) return false;
      const chroma = Math.max(r, g, b) - Math.min(r, g, b);
      return chroma < 24 && r < 160;
    };
    const qx = new Int32Array(1920 * H);
    const qy = new Int32Array(1920 * H);
    let qh = 0;
    let qt = 0;
    const seedCorner = (cx, cy) => {
      const idx = cy * 1920 + cx;
      if (!cornerMask[idx]) {
        cornerMask[idx] = 1;
        qx[qt] = cx;
        qy[qt] = cy;
        qt++;
      }
    };
    seedCorner(0, 0);
    seedCorner(1919, 0);
    seedCorner(0, H - 1);
    seedCorner(1919, H - 1);
    const dirs = [
      [1, 0],
      [-1, 0],
      [0, 1],
      [0, -1],
    ];
    while (qh < qt) {
      const x = qx[qh];
      const y = qy[qh];
      qh++;
      const inTL = x < 155 && y < 155;
      const inTR = x >= 1920 - 155 && y < 155;
      const inBL = x < 155 && y >= H - 155;
      const inBR = x >= 1920 - 155 && y >= H - 155;
      if (!inTL && !inTR && !inBL && !inBR) continue;
      for (const [dx, dy] of dirs) {
        const nx = x + dx;
        const ny = y + dy;
        if (nx < 0 || nx >= 1920 || ny < 0 || ny >= H) continue;
        const nInCorner =
          (nx < 155 && ny < 155) ||
          (nx >= 1920 - 155 && ny < 155) ||
          (nx < 155 && ny >= H - 155) ||
          (nx >= 1920 - 155 && ny >= H - 155);
        if (!nInCorner) continue;
        const nidx = ny * 1920 + nx;
        if (cornerMask[nidx]) continue;
        const ni = nidx * 4;
        if (isCornerIronOrEdge(orig.data[ni], orig.data[ni + 1], orig.data[ni + 2])) {
          cornerMask[nidx] = 1;
          qx[qt] = nx;
          qy[qt] = ny;
          qt++;
        }
      }
    }

    // Расширим маску левых уголков с захватом их тени (~14px), но строго не залезая на светлый пергамент и его контур
    const cornerShadow = new Uint8Array(cornerMask);
    for (let pass = 0; pass < 14; pass++) {
      const prev = new Uint8Array(cornerShadow);
      for (let y = 1; y < H - 1; y++) {
        for (let x = 1; x < 1919; x++) {
          const idx = y * 1920 + x;
          if (prev[idx]) continue;
          if (prev[idx - 1] || prev[idx + 1] || prev[idx - 1920] || prev[idx + 1920]) {
            const oi = idx * 4;
            const r = orig.data[oi];
            const g = orig.data[oi + 1];
            // Не залезаем на пергамент и его близкую границу (пергамент начинается с x>=42, y>=44..1034)
            const insidePaperBox = x >= 40 && x <= 1375 && y >= 42 && y <= 1038;
            if (!insidePaperBox && r < 165 && g < 130) {
              cornerShadow[idx] = 1;
            }
          }
        }
      }
    }

    // Накладываем центральную часть orig только до x=1460 (пергамент кончается на x=1365, правые старые уголки на x=1790 полностью исчезают!)
    // с мягким переходом на доски по левому краю (x=0..38) и правому краю (x=1395..1475).
    const rightCutStart = 1395;
    const rightCutEnd = 1475;
    for (let y = 0; y < H; y++) {
      for (let x = 0; x < rightCutEnd; x++) {
        const idx = y * 1920 + x;
        if (cornerShadow[idx]) continue;
        let alpha = 1.0;
        if (x < 36) {
          alpha = x / 36;
        } else if (x >= rightCutStart) {
          alpha = 1.0 - (x - rightCutStart) / (rightCutEnd - rightCutStart);
        }
        const si = idx * 4;
        const di = (y * W + (x + PAD_X)) * 4;
        out[di] = Math.round(out[di] * (1 - alpha) + orig.data[si] * alpha);
        out[di + 1] = Math.round(out[di + 1] * (1 - alpha) + orig.data[si + 1] * alpha);
        out[di + 2] = Math.round(out[di + 2] * (1 - alpha) + orig.data[si + 2] * alpha);
        out[di + 3] = 255;
      }
    }

    // Переносим 4 кованых уголка из orig на новые дальние углы 2640×1080
    for (let y = 0; y < H; y++) {
      for (let x = 0; x < 1920; x++) {
        const idx = y * 1920 + x;
        if (!cornerMask[idx]) continue;
        const destX = x < 960 ? x : x + PAD_X * 2;
        const si = idx * 4;
        const di = (y * W + destX) * 4;
        out[di] = orig.data[si];
        out[di + 1] = orig.data[si + 1];
        out[di + 2] = orig.data[si + 2];
        out[di + 3] = 255;
      }
    }

    await sharp(out, { raw: { width: W, height: H, channels: 4 } })
      .png()
      .toFile(join(OUT, "tree_workbench_bg.png"));
  }

  // 1. Правая деревянная карточка описания (504×756) из чистой рисованной панели досок (как на референсе)
  {
    const trimmed = await tightTrim(readFileSync(join(KIT, "raw_detail_panel.png")), 12, 2);
    await sharp(trimmed)
      .resize(504, 756, { fit: "fill", kernel: "lanczos3" })
      .png()
      .toFile(join(OUT, "tree_detail_panel.png"));
  }

  // 1б. Верхняя деревянная табличка «УЛУЧШЕНИЯ» (496×100) из рисованной плашки raw_upgrades_header_v2.png
  {
    const trimmed = await tightTrim(readFileSync(join(KIT, "raw_upgrades_header_v2.png")), 12, 2);
    const fitted = await fitButton9Slice(trimmed, 496, 100, { padX: 4, padY: 3, capRatio: 0.16 });
    const bgUri = bufDataUri(fitted);
    await renderHtmlPng(
      "upgrades_header",
      496,
      100,
      wrapHtml(
        496,
        100,
        `<img src="${bgUri}" style="position:absolute;left:0;top:0;width:496px;height:100px;"/>
         <div style="
           position:absolute;left:0;top:-1px;width:496px;height:100px;
           display:flex;align-items:center;justify-content:center;
           font-size:44px;font-weight:800;letter-spacing:1.4px;color:#fff8e8;
           -webkit-text-stroke:7px #1c1008;paint-order:stroke fill;
           text-shadow:0 3px 0 #1c1008;
         ">УЛУЧШЕНИЯ</div>`,
      ),
      "upgrades_header.png",
    );
  }

  // 2. Плашка клыков, мини-иконки цены, капсулы уровня и круглые кованые кнопки +, −, ⌖
  const controls = await sliceSheetByRows("raw_controls_sheet.png", [4, 3], { rowGap: 24, colGap: 28 });
  const [fangPlaqueRaw, miniFangRaw, miniCoinRaw, levelPillRaw, zoomInRaw, zoomOutRaw, centerBtnRaw] = controls;

  await sharp(await fitOnCanvas(fangPlaqueRaw, 224, 92, { padX: 2, padY: 2 }))
    .png()
    .toFile(join(OUT, "tree_fang_plaque.png"));
  await sharp(await fitOnCanvas(miniFangRaw, 48, 48, { padX: 2, padY: 2 }))
    .png()
    .toFile(join(OUT, "tree_mini_fang.png"));
  await sharp(await fitOnCanvas(miniCoinRaw, 48, 48, { padX: 2, padY: 2 }))
    .png()
    .toFile(join(OUT, "tree_mini_coin.png"));
  await sharp(levelPillRaw)
    .resize(72, 30, { fit: "fill", kernel: "lanczos3" })
    .png()
    .toFile(join(OUT, "tree_level_pill.png"));
  await sharp(await fitOnCanvas(levelPillRaw, 116, 46, { padX: 2, padY: 1 }))
    .png()
    .toFile(join(OUT, "tree_detail_level_pill.png"));

  for (const [baseName, rawBuf] of [
    ["tree_zoom_in_btn", zoomInRaw],
    ["tree_zoom_out_btn", zoomOutRaw],
    ["tree_center_btn", centerBtnRaw],
  ]) {
    await sharp(await fitOnCanvas(rawBuf, 78, 78, { padX: 2, padY: 2 })).png().toFile(join(OUT, `${baseName}.png`));
    await sharp(await fitOnCanvas(rawBuf, 78, 78, { padX: 2, padY: 2, brightness: 1.12, shiftY: -1 }))
      .png()
      .toFile(join(OUT, `${baseName}_hover.png`));
    await sharp(await fitOnCanvas(rawBuf, 78, 78, { padX: 2, padY: 2, brightness: 0.86, shiftY: 2 }))
      .png()
      .toFile(join(OUT, `${baseName}_pressed.png`));
  }

  // 3. Кнопки КУПИТЬ / ИЗУЧЕНО (332×102) и В БОЙ (432×114) из единого набора raw_buttons_sheet_v3.png
  const buttons = await sliceSheetByRows("raw_buttons_sheet_v3.png", [2, 2], { rowGap: 28, colGap: 32 });
  const [buyGreenRaw, buyGoldRaw, buyLockedRaw, battleGreenRaw] = buttons;

  async function renderLabeledButton(outFile, rawBtn, label, { textColor = "#fffdf2", brightness = 1, shiftY = 0 }) {
    const fitted = await fitButton9Slice(rawBtn, 332, 102, { padX: 2, padY: 3, brightness, shiftY, capRatio: 0.26 });
    const bgUri = bufDataUri(fitted);
    await renderHtmlPng(
      outFile.replace(".png", ""),
      332,
      102,
      wrapHtml(
        332,
        102,
        `<img src="${bgUri}" style="position:absolute;left:0;top:0;width:332px;height:102px;"/>
         <div style="
           position:absolute;left:0;width:332px;top:${Math.round(shiftY - 1)}px;height:102px;
           display:flex;align-items:center;justify-content:center;
           font-size:36px;font-weight:800;letter-spacing:1.4px;color:${textColor};
           -webkit-text-stroke:6px #1c1008;paint-order:stroke fill;
           text-shadow:0 3px 0 #1c1008;
         ">${label}</div>`,
      ),
      outFile,
    );
  }

  await renderLabeledButton("tree_buy_btn.png", buyGreenRaw, "КУПИТЬ", { brightness: 1.0, shiftY: 0 });
  await renderLabeledButton("tree_buy_btn_hover.png", buyGreenRaw, "КУПИТЬ", { brightness: 1.11, shiftY: -1 });
  await renderLabeledButton("tree_buy_btn_pressed.png", buyGreenRaw, "КУПИТЬ", { brightness: 0.87, shiftY: 2 });
  await renderLabeledButton("tree_buy_btn_locked.png", buyLockedRaw, "КУПИТЬ", {
    textColor: "#d9d6cf",
    brightness: 0.96,
    shiftY: 0,
  });
  await renderLabeledButton("tree_buy_btn_maxed.png", buyGoldRaw, "ИЗУЧЕНО", {
    textColor: "#fff8de",
    brightness: 1.0,
    shiftY: 0,
  });

  async function renderBattleButton(outFile, { brightness = 1, shiftY = 0 }) {
    const w = 432;
    const h = 114;
    const fitted = await fitButton9Slice(battleGreenRaw, w, h, { padX: 2, padY: 3, brightness, shiftY, capRatio: 0.24 });
    const bgUri = bufDataUri(fitted);
    await renderHtmlPng(
      outFile.replace(".png", ""),
      w,
      h,
      wrapHtml(
        w,
        h,
        `<img src="${bgUri}" style="position:absolute;left:0;top:0;width:${w}px;height:${h}px;"/>
         <svg width="34" height="34" viewBox="0 0 36 36" style="position:absolute;left:86px;top:${Math.round(40 + shiftY)}px;overflow:visible;">
           <polygon points="6,4 31,18 6,32" fill="#fffdf2" stroke="#1c1008" stroke-width="5.2" stroke-linejoin="round"/>
         </svg>`,
      ),
      outFile,
    );
  }

  await renderBattleButton("tree_battle_btn.png", { brightness: 1.0, shiftY: 0 });
  await renderBattleButton("tree_battle_btn_hover.png", { brightness: 1.11, shiftY: -1 });
  await renderBattleButton("tree_battle_btn_pressed.png", { brightness: 0.87, shiftY: 2 });

  // 4. Медальоны всех веток и трофейные щиты с лентами (224×224 без мыла в правой карточке и при зуме)
  const frames = await sliceSheetByRows("raw_frames_sheet.png", [3, 3, 3], { rowGap: 24, colGap: 4 });
  const [
    fCenterRaw,
    fHouseRaw,
    fCauldronRaw,
    fSlingshotRaw,
    fLootRaw,
    fLockedRaw,
    shieldLockedRaw,
    shieldReadyRaw,
    shieldMaxRaw,
  ] = frames;

  const goldAuraCircle = await svgToBuffer(
    `<svg xmlns="http://www.w3.org/2000/svg" width="448" height="448" viewBox="0 0 224 224">
      <defs>
        <radialGradient id="ga" cx="50%" cy="50%" r="50%">
          <stop offset="58%" stop-color="#ffd54f" stop-opacity="0.72"/>
          <stop offset="82%" stop-color="#f7b229" stop-opacity="0.34"/>
          <stop offset="100%" stop-color="#f7b229" stop-opacity="0"/>
        </radialGradient>
      </defs>
      <circle cx="112" cy="112" r="109" fill="url(#ga)"/>
    </svg>`,
    224,
    224,
  );

  const goldAuraShield = await svgToBuffer(
    `<svg xmlns="http://www.w3.org/2000/svg" width="448" height="448" viewBox="0 0 224 224">
      <defs>
        <radialGradient id="gas" cx="50%" cy="48%" r="50%">
          <stop offset="52%" stop-color="#ffd752" stop-opacity="0.76"/>
          <stop offset="82%" stop-color="#f5a61d" stop-opacity="0.32"/>
          <stop offset="100%" stop-color="#f5a61d" stop-opacity="0"/>
        </radialGradient>
      </defs>
      <ellipse cx="112" cy="109" rx="109" ry="106" fill="url(#gas)"/>
    </svg>`,
    224,
    224,
  );

  async function writeMedallion(outFile, rawBuf, { brightness = 1, saturation = 1, aura = false } = {}) {
    const fitted = await fitOnCanvas(rawBuf, 224, 224, { padX: 16, padY: 16, brightness, saturation });
    if (!aura) {
      await sharp(fitted).png().toFile(join(OUT, outFile));
      return;
    }
    await sharp(goldAuraCircle)
      .composite([{ input: fitted, left: 0, top: 0 }])
      .png()
      .toFile(join(OUT, outFile));
  }

  await writeMedallion("node_frame_center_ready.png", fCenterRaw, { brightness: 1.03, aura: true });
  await writeMedallion("node_frame_center_max.png", fCenterRaw, { brightness: 1.06, aura: true });
  await writeMedallion("node_frame_locked.png", fLockedRaw, { brightness: 1.0, saturation: 0.96, aura: false });

  for (const [branch, rawBuf] of [
    ["house", fHouseRaw],
    ["cauldron", fCauldronRaw],
    ["slingshot", fSlingshotRaw],
    ["loot", fLootRaw],
  ]) {
    await writeMedallion(`node_frame_${branch}_ready.png`, rawBuf, { brightness: 1.05, saturation: 1.05, aura: false });
    await writeMedallion(`node_frame_${branch}_bought.png`, rawBuf, { brightness: 0.92, saturation: 0.9, aura: false });
    await writeMedallion(`node_frame_${branch}_max.png`, rawBuf, { brightness: 1.04, saturation: 1.08, aura: true });
  }

  async function writeShield(outFile, rawBuf, { brightness = 1, aura = false } = {}) {
    const fitted = await fitOnCanvas(rawBuf, 224, 224, { padX: 5, padY: 10, brightness });
    if (!aura) {
      await sharp(fitted).png().toFile(join(OUT, outFile));
      return;
    }
    await sharp(goldAuraShield)
      .composite([{ input: fitted, left: 0, top: 0 }])
      .png()
      .toFile(join(OUT, outFile));
  }

  await writeShield("node_shield_locked.png", shieldLockedRaw, { brightness: 1.0, aura: false });
  await writeShield("node_shield_ready.png", shieldReadyRaw, { brightness: 1.04, aura: true });
  await writeShield("node_shield_max.png", shieldMaxRaw, { brightness: 1.06, aura: true });

  // 5. Ореол выделения и аккуратная подсветка наведения (только ободок, без засветки иконки в центре!)
  await sharp(
    await svgToBuffer(
      `<svg xmlns="http://www.w3.org/2000/svg" width="376" height="376" viewBox="0 0 188 188">
        <defs>
          <radialGradient id="hc" cx="50%" cy="50%" r="50%">
            <stop offset="56%" stop-color="#ffe97a" stop-opacity="0.95"/>
            <stop offset="76%" stop-color="#ffd24d" stop-opacity="0.62"/>
            <stop offset="92%" stop-color="#f7b229" stop-opacity="0.22"/>
            <stop offset="100%" stop-color="#f7b229" stop-opacity="0"/>
          </radialGradient>
        </defs>
        <circle cx="94" cy="94" r="90" fill="url(#hc)"/>
        <circle cx="94" cy="94" r="68" fill="none" stroke="#fff7c2" stroke-width="5" stroke-opacity="0.92"/>
      </svg>`,
      188,
      188,
    ),
  )
    .png()
    .toFile(join(OUT, "tree_halo_circle.png"));

  await sharp(
    await svgToBuffer(
      `<svg xmlns="http://www.w3.org/2000/svg" width="392" height="408" viewBox="0 0 196 204">
        <defs>
          <radialGradient id="hs" cx="50%" cy="48%" r="50%">
            <stop offset="54%" stop-color="#fff094" stop-opacity="0.95"/>
            <stop offset="76%" stop-color="#ffcf42" stop-opacity="0.62"/>
            <stop offset="92%" stop-color="#f5a61d" stop-opacity="0.22"/>
            <stop offset="100%" stop-color="#f5a61d" stop-opacity="0"/>
          </radialGradient>
        </defs>
        <ellipse cx="98" cy="100" rx="94" ry="96" fill="url(#hs)"/>
      </svg>`,
      196,
      204,
    ),
  )
    .png()
    .toFile(join(OUT, "tree_halo_shield.png"));

  await sharp({
    create: { width: 64, height: 64, channels: 4, background: { r: 0, g: 0, b: 0, alpha: 0 } },
  })
    .png()
    .toFile(join(OUT, "tree_node_hit.png"));

  await sharp(
    await svgToBuffer(
      `<svg xmlns="http://www.w3.org/2000/svg" width="264" height="264" viewBox="0 0 132 132">
        <circle cx="66" cy="66" r="59" fill="none" stroke="#fff7cc" stroke-width="5" stroke-opacity="0.72"/>
        <circle cx="66" cy="66" r="62" fill="none" stroke="#ffd859" stroke-width="2.5" stroke-opacity="0.45"/>
      </svg>`,
      132,
      132,
    ),
  )
    .png()
    .toFile(join(OUT, "tree_node_hover.png"));

  await sharp(
    await svgToBuffer(
      `<svg xmlns="http://www.w3.org/2000/svg" width="264" height="264" viewBox="0 0 132 132">
        <circle cx="66" cy="66" r="56" fill="#1c1008" fill-opacity="0.16"/>
      </svg>`,
      132,
      132,
    ),
  )
    .png()
    .toFile(join(OUT, "tree_node_pressed.png"));

  // 6. Все 32 рисованные иконки улучшений из 4 листов (112×112 прозрачный PNG)
  const iconSheets = [
    {
      file: "raw_icons_sheet_1.png",
      names: [
        "ico_straw_hut",
        "ico_brick_wall",
        "ico_repair_hammer",
        "ico_wood_house",
        "ico_door_spikes",
        "ico_brick_house",
        "ico_battle_repair",
        "ico_stone_fort",
      ],
    },
    {
      file: "raw_icons_sheet_2.png",
      names: [
        "ico_stakes",
        "ico_bear_trap",
        "ico_club",
        "ico_cleave",
        "ico_stun",
        "ico_smith_hammer",
        "ico_heavy_bricks",
        "ico_fast_throw",
      ],
    },
    {
      file: "raw_icons_sheet_3.png",
      names: [
        "ico_cannon",
        "ico_explosive_shell",
        "ico_boil",
        "ico_hearth",
        "ico_splash",
        "ico_tar",
        "ico_crowd_heat",
        "ico_siege_cauldron",
      ],
    },
    {
      file: "raw_icons_sheet_4.png",
      names: [
        "ico_stones",
        "ico_slingshot",
        "ico_pushback",
        "ico_bounce",
        "ico_fan_volley",
        "ico_piggy_bank",
        "ico_wall_rush",
        "ico_boss_loot",
      ],
    },
  ];

  const allIconNames = [];
  for (const sheet of iconSheets) {
    const sliced = await sliceSheetByRows(sheet.file, [4, 4], { rowGap: 20, colGap: 36, alphaMin: 12 });
    for (let i = 0; i < sheet.names.length; i++) {
      const name = sheet.names[i];
      allIconNames.push(name);
      const fitted = await fitOnCanvas(sliced[i], 112, 112, { padX: 5, padY: 5 });
      await sharp(fitted).png().toFile(join(OUT, `${name}.png`));
    }
  }

  // 7. Контрольный лист kit_preview_v2.png — все рамки, щиты, иконки и собранные образцы медальонов
  {
    const frameFiles = [
      "node_frame_center_max.png",
      "node_frame_house_ready.png",
      "node_frame_cauldron_ready.png",
      "node_frame_slingshot_ready.png",
      "node_frame_loot_ready.png",
      "node_frame_locked.png",
      "node_shield_locked.png",
      "node_shield_ready.png",
      "node_shield_max.png",
    ];
    const cols = 8;
    const cell = 132;
    const W = cols * cell;
    const H = 7 * cell;
    const composites = [];

    // Ряд 0–1: рамки и щиты + примеры собранных медальонов
    for (let i = 0; i < frameFiles.length; i++) {
      const buf = await sharp(join(OUT, frameFiles[i])).resize(116, 116).toBuffer();
      composites.push({ input: buf, left: (i % cols) * cell + 8, top: Math.floor(i / cols) * cell + 8 });
    }
    const samples = [
      ["node_frame_center_max.png", "ico_straw_hut.png"],
      ["node_frame_house_ready.png", "ico_brick_wall.png"],
      ["node_shield_ready.png", "ico_wood_house.png"],
      ["node_frame_cauldron_ready.png", "ico_boil.png"],
      ["node_shield_locked.png", "ico_tar.png"],
      ["node_frame_slingshot_ready.png", "ico_stones.png"],
      ["node_frame_loot_ready.png", "ico_piggy_bank.png"],
    ];
    for (let i = 0; i < samples.length; i++) {
      const slot = 9 + i;
      const frameBuf = await sharp(join(OUT, samples[i][0])).resize(116, 116).toBuffer();
      const iconBuf = await sharp(join(OUT, samples[i][1])).resize(68, 68).toBuffer();
      composites.push({ input: frameBuf, left: (slot % cols) * cell + 8, top: Math.floor(slot / cols) * cell + 8 });
      composites.push({ input: iconBuf, left: (slot % cols) * cell + 32, top: Math.floor(slot / cols) * cell + 30 });
    }

    // Ряды 2–5: все 32 иконки
    for (let i = 0; i < allIconNames.length; i++) {
      const buf = await sharp(join(OUT, `${allIconNames[i]}.png`)).resize(104, 104).toBuffer();
      composites.push({
        input: buf,
        left: (i % cols) * cell + 14,
        top: (2 + Math.floor(i / cols)) * cell + 14,
      });
    }

    // Ряд 6: кнопки и плашки
    const fangP = await sharp(join(OUT, "tree_fang_plaque.png")).resize(168, 69).toBuffer();
    const buyG = await sharp(join(OUT, "tree_buy_btn.png")).resize(240, 62).toBuffer();
    const buyL = await sharp(join(OUT, "tree_buy_btn_locked.png")).resize(240, 62).toBuffer();
    const buyM = await sharp(join(OUT, "tree_buy_btn_maxed.png")).resize(240, 62).toBuffer();
    const zIn = await sharp(join(OUT, "tree_zoom_in_btn.png")).resize(64, 64).toBuffer();
    composites.push(
      { input: fangP, left: 16, top: 6 * cell + 32 },
      { input: buyG, left: 204, top: 6 * cell + 35 },
      { input: buyL, left: 460, top: 6 * cell + 35 },
      { input: buyM, left: 716, top: 6 * cell + 35 },
      { input: zIn, left: 974, top: 6 * cell + 34 },
    );

    await sharp({
      create: { width: W, height: H, channels: 4, background: { r: 242, g: 229, b: 204, alpha: 1 } },
    })
      .composite(composites)
      .png()
      .toFile(join(TREE_ART, "kit_preview_v2.png"));
  }
} finally {
  rmSync(workDir, { recursive: true, force: true });
}

console.log("Illustrated Tree UI kit & 32 icons assembled in", OUT, "and preview in", join(TREE_ART, "kit_preview_v2.png"));
