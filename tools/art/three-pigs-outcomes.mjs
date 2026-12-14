// Графика окон победы «Уровень пройден!» и поражения «Вы проиграли» в едином стиле
// дерева улучшений (образец: art/three-pigs/victory/concept-1-parchment-scroll.jpg).
// Собирает чистые PNG в games/three-pigs/images/ui/ из рисованных исходников
// art/three-pigs/victory/kit/ и art/three-pigs/tree/kit/, печатает точные координаты иконок
// и сохраняет превью на фоне поляны в art/three-pigs/victory/preview_*.png.
// Запуск из корня репозитория: node tools/art/three-pigs-outcomes.mjs

import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "./node_modules/sharp/lib/index.js";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "../..");
const OUT = resolve(ROOT, "games/three-pigs/images/ui");
const VICTORY_ART = resolve(ROOT, "art/three-pigs/victory");
const VICTORY_KIT = resolve(VICTORY_ART, "kit");
const TREE_KIT = resolve(ROOT, "art/three-pigs/tree/kit");
const CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe";

mkdirSync(OUT, { recursive: true });
mkdirSync(VICTORY_ART, { recursive: true });

function dataUri(absPath, mime) {
  return `data:${mime};base64,${readFileSync(absPath).toString("base64")}`;
}

function bufDataUri(buf, mime = "image/png") {
  return `data:${mime};base64,${buf.toString("base64")}`;
}

const fontUri = dataUri(resolve(ROOT, "games/three-pigs/fonts/Rubik.ttf"), "font/ttf");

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

async function sliceSheetByRows(filePath, expectedColsPerRow, { rowGap = 24, colGap = 32, alphaMin = 12 } = {}) {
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
    throw new Error(`${filePath}: expected ${expectedColsPerRow.length} rows, got ${yBands.length}`);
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
      throw new Error(`${filePath} row ${r}: expected ${expectedColsPerRow[r]} cols, got ${xBands.length}`);
    }
    for (const [x0, x1] of xBands) {
      const left = Math.max(0, x0 - 4);
      const top = Math.max(0, y0 - 4);
      const right = Math.min(w - 1, x1 + 4);
      const bottom = Math.min(h - 1, y1 + 4);
      const cell = await sharp(filePath)
        .extract({ left, top, width: right - left + 1, height: bottom - top + 1 })
        .png()
        .toBuffer();
      items.push(await tightTrim(cell, alphaMin, 2));
    }
  }
  return items;
}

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

const work = mkdtempSync(join(tmpdir(), "three-pigs-outcomes-"));
const profileDir = join(work, "chrome-profile");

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
  // 1. Панели победы и поражения (1020×840) — одинаковая высота 824px с сохранением естественных пропорций
  const PANEL_W = 1020;
  const PANEL_H = 840;
  const vicTrim = await tightTrim(readFileSync(join(VICTORY_KIT, "victory_panel_base.png")), 16, 2);
  const defTrim = await tightTrim(readFileSync(join(VICTORY_KIT, "defeat_panel_base.png")), 16, 2);

  const vicPanelBuf = await fitOnCanvas(vicTrim, PANEL_W, PANEL_H, { padX: 8, padY: 8 });
  const defPanelBuf = await fitOnCanvas(defTrim, PANEL_W, PANEL_H, { padX: 8, padY: 8 });

  await sharp(vicPanelBuf).png().toFile(join(OUT, "victory_panel.png"));
  await sharp(defPanelBuf).png().toFile(join(OUT, "defeat_panel.png"));

  // 2. Бейдж «+1 КЛЫК» (300×120) из рисованного клыка дерева улучшений с золотистым свечением на пергаменте
  const controls = await sliceSheetByRows(join(TREE_KIT, "raw_controls_sheet.png"), [4, 3], { rowGap: 24, colGap: 28 });
  const miniFangRaw = controls[1];
  const fangSized = await fitOnCanvas(miniFangRaw, 96, 108, { padX: 2, padY: 2 });
  const fangUri = bufDataUri(fangSized);

  await renderHtmlPng(
    "victory_fang_badge",
    300,
    120,
    wrapHtml(
      300,
      120,
      `<div style="
         position:absolute;left:4px;top:6px;width:108px;height:108px;border-radius:50%;
         background:radial-gradient(circle, rgba(255,214,82,0.88) 0%, rgba(255,198,64,0.42) 48%, rgba(255,198,64,0) 74%);
       "></div>
       <img src="${fangUri}" style="position:absolute;left:10px;top:6px;width:96px;height:108px;filter:drop-shadow(0 3px 5px rgba(84,42,10,0.35));"/>
       <div style="
         position:absolute;left:110px;top:0;width:186px;height:120px;
         display:flex;align-items:center;justify-content:flex-start;
         font-size:38px;font-weight:800;letter-spacing:0.6px;color:#4a260c;
         text-shadow:0 1px 0 rgba(255,248,224,0.8);
       ">+1 КЛЫК</div>`,
    ),
    join(OUT, "victory_fang_badge.png"),
  );

  // 3. Бейдж «НОВЫЙ РЕКОРД» (260×56) в тёплом пергаментно-золотом стиле
  await renderHtmlPng(
    "defeat_record_badge",
    260,
    56,
    wrapHtml(
      260,
      56,
      `<div style="
         position:absolute;left:4px;top:4px;width:252px;height:48px;border-radius:24px;
         background:linear-gradient(180deg, #ffe275 0%, #e5a024 100%);
         border:4px solid #3c1e0b;
         box-shadow:0 3px 0 rgba(40,18,6,0.42), inset 0 2px 0 rgba(255,250,210,0.75);
         display:flex;align-items:center;justify-content:center;
         font-size:21px;font-weight:800;letter-spacing:0.8px;color:#3c1e0b;
       ">★ НОВЫЙ РЕКОРД</div>`,
    ),
    join(OUT, "defeat_record_badge.png"),
  );

  // 4. Кнопки из единого набора дерева улучшений (raw_buttons_sheet_v3.png)
  const buttons = await sliceSheetByRows(join(TREE_KIT, "raw_buttons_sheet_v3.png"), [2, 2], { rowGap: 28, colGap: 32 });
  const [, buyGoldRaw, , wideGreenRaw] = buttons;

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
             display:flex;align-items:center;justify-content:center;gap:12px;
             padding:0 28px;
           ">
             ${iconSvg}
             <span style="
               font-size:${fontSize}px;font-weight:800;letter-spacing:1.2px;color:#fffdf2;
               -webkit-text-stroke:6px #1c1008;paint-order:stroke fill;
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

  const retryIconSvg = `<svg width="30" height="30" viewBox="0 0 32 32" style="flex-shrink:0;overflow:visible;">
    <path d="M 24 16 A 8.5 8.5 0 1 1 20.5 9" fill="none" stroke="#1c1008" stroke-width="8.5" stroke-linecap="round"/>
    <path d="M 24 16 A 8.5 8.5 0 1 1 20.5 9" fill="none" stroke="#fffdf2" stroke-width="4" stroke-linecap="round"/>
    <polygon points="21,4 27,11.5 17.5,12" fill="#fffdf2" stroke="#1c1008" stroke-width="3" stroke-linejoin="round"/>
  </svg>`;

  const upArrowSvg = `<svg width="30" height="30" viewBox="0 0 32 32" style="flex-shrink:0;overflow:visible;">
    <polygon points="16,3 28,15 21,15 21,28 11,28 11,15 4,15" fill="#fffdf2" stroke="#1c1008" stroke-width="4.2" stroke-linejoin="round"/>
  </svg>`;

  await renderActionBtn("victory_next_btn", buyGoldRaw, 300, 94, playIconSvg, "ДАЛЬШЕ", 31);
  await renderActionBtn("defeat_retry_btn", buyGoldRaw, 300, 94, retryIconSvg, "ЕЩЁ РАЗ", 30);
  await renderActionBtn("defeat_upgrades_btn", wideGreenRaw, 420, 102, upArrowSvg, "УЛУЧШЕНИЯ", 29);

  // 5. Измеряем точные координаты 3 иконок в итоговых 1020×840 панелях (от центра 510, 420)
  async function measureFinal(buf, name) {
    const { data, info } = await sharp(buf).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
    const w = info.width;
    const h = info.height;
    const rowDark = [];
    for (let y = 210; y <= 690; y++) {
      let cnt = 0;
      let sumX = 0;
      let minX = w;
      let maxX = 0;
      for (let x = 150; x <= 440; x++) {
        const i = (y * w + x) * 4;
        if (data[i + 3] < 200) continue;
        const r = data[i];
        const g = data[i + 1];
        const b = data[i + 2];
        if (!(r > 210 && g > 185 && b > 140)) {
          cnt++;
          sumX += x;
          if (x < minX) minX = x;
          if (x > maxX) maxX = x;
        }
      }
      if (cnt > 10) rowDark.push({ y, cnt, avgX: sumX / cnt, minX, maxX });
    }
    const bands = [];
    for (const r of rowDark) {
      if (!bands.length || r.y > bands[bands.length - 1].y1 + 8) {
        bands.push({ y0: r.y, y1: r.y, minX: r.minX, maxX: r.maxX });
      } else {
        const b = bands[bands.length - 1];
        b.y1 = r.y;
        b.minX = Math.min(b.minX, r.minX);
        b.maxX = Math.max(b.maxX, r.maxX);
      }
    }
    console.log(name, "final 1020x840 icon bands (offset from center [510,420]):");
    for (const b of bands) {
      if (b.y1 - b.y0 < 15) continue;
      const cy = Math.round((b.y0 + b.y1) / 2);
      console.log(" ", {
        xRange: [b.minX, b.maxX],
        yRange: [b.y0, b.y1],
        rightEdgeOffsetX: b.maxX - 510,
        centerOffsetY: cy - 420,
      });
    }
  }
  await measureFinal(vicPanelBuf, "victory_panel");
  await measureFinal(defPanelBuf, "defeat_panel");

  // 6. Превью-сборка обоих окон поверх поляны 1920×1080 по точным координатам screens.json
  const bgUri = dataUri(resolve(ROOT, "games/three-pigs/images/clearing_bg.png"), "image/png");
  const vicUri = bufDataUri(vicPanelBuf);
  const defUri = bufDataUri(defPanelBuf);
  const fangBadgeUri = dataUri(join(OUT, "victory_fang_badge.png"), "image/png");
  const recBadgeUri = dataUri(join(OUT, "defeat_record_badge.png"), "image/png");
  const nextBtnUri = dataUri(join(OUT, "victory_next_btn.png"), "image/png");
  const retryBtnUri = dataUri(join(OUT, "defeat_retry_btn.png"), "image/png");
  const upgBtnUri = dataUri(join(OUT, "defeat_upgrades_btn.png"), "image/png");

  function centeredImg(uri, cxOff, cyOff, w, h) {
    const left = Math.round(960 + cxOff - w / 2);
    const top = Math.round(540 + cyOff - h / 2);
    return `<img src="${uri}" style="position:absolute;left:${left}px;top:${top}px;width:${w}px;height:${h}px;"/>`;
  }
  function centeredText(text, cxOff, cyOff, w, h, fontSize, color, stroke = "") {
    const left = Math.round(960 + cxOff - w / 2);
    const top = Math.round(540 + cyOff - h / 2);
    return `<div style="position:absolute;left:${left}px;top:${top}px;width:${w}px;height:${h}px;display:flex;align-items:center;justify-content:flex-start;font-size:${fontSize}px;font-weight:800;color:${color};${stroke}">${text}</div>`;
  }

  const coinsStroke = "-webkit-text-stroke:4px #2f1608;paint-order:stroke fill;text-shadow:0 2px 0 #2f1608;";
  await renderHtmlPng(
    "preview_victory",
    1920,
    1080,
    wrapHtml(
      1920,
      1080,
      `<img src="${bgUri}" style="position:absolute;left:0;top:0;width:1920px;height:1080px;object-fit:cover;"/>
       <div style="position:absolute;inset:0;background:rgba(20,11,6,0.6);"></div>
       ${centeredImg(vicUri, 0, -10, 1020, 840)}
       ${centeredText("+295", -74, -116, 240, 68, 58, "#e39522", coinsStroke)}
       ${centeredText("Всего в копилке: 320", -42, -64, 300, 32, 22, "#4a2810")}
       ${centeredImg(fangBadgeUri, 210, -98, 300, 120)}
       ${centeredText("Пройден уровень: 1", 116, 100, 500, 48, 33, "#3b200c")}
       ${centeredText("Побеждено волков: 56", 116, 210, 500, 48, 33, "#3b200c")}
       ${centeredImg(nextBtnUri, -215, 358, 300, 94)}
       ${centeredImg(upgBtnUri, 165, 358, 420, 102)}`,
    ),
    join(VICTORY_ART, "preview_victory.png"),
  );

  await renderHtmlPng(
    "preview_defeat",
    1920,
    1080,
    wrapHtml(
      1920,
      1080,
      `<img src="${bgUri}" style="position:absolute;left:0;top:0;width:1920px;height:1080px;object-fit:cover;"/>
       <div style="position:absolute;inset:0;background:rgba(20,11,6,0.6);"></div>
       ${centeredImg(defUri, 0, -10, 1020, 840)}
       ${centeredText("+145", -74, -116, 240, 68, 58, "#e39522", coinsStroke)}
       ${centeredText("Всего в копилке: 320", -42, -64, 300, 32, 22, "#4a2810")}
       ${centeredImg(recBadgeUri, 204, -98, 260, 56)}
       ${centeredText("Уровень 1 · Волна 3 / 5", 116, 100, 500, 48, 33, "#3b200c")}
       ${centeredText("Побеждено волков: 28", 116, 210, 500, 48, 33, "#3b200c")}
       ${centeredImg(retryBtnUri, -215, 358, 300, 94)}
       ${centeredImg(upgBtnUri, 165, 358, 420, 102)}`,
    ),
    join(VICTORY_ART, "preview_defeat.png"),
  );

  console.log("Outcome UI kit assembled in", OUT);
} finally {
  rmSync(work, { recursive: true, force: true });
}
