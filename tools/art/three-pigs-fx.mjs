// Спрайты разлетающихся щепок и соломинок от ударов волков по хижине в «Трёх поросятах»
// (стиль яркого 2D-мультфильма с тёмным контуром #1b120e, как в straw_hut.png и three-pigs-ui.mjs).
// Каждый лист — 12 кадров поворота (шаг 30°, сетка 6×2, кадр 48×48 с 8×-сглаживанием), чтобы
// щепки плавно крутились в полёте в плоской сцене движка.
// Запуск из корня репозитория: node tools/art/three-pigs-fx.mjs

import { mkdir } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "./node_modules/sharp/lib/index.js";
import { generateCauldronFx } from "./three-pigs-cauldron-fx.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const OUT = resolve(HERE, "../../games/three-pigs/images");
const CAULDRON_ART = resolve(HERE, "../../art/three-pigs/cauldron");

const FRAME = 48;
const COLS = 6;
const ROWS = 2;
const FRAMES = COLS * ROWS;
const SS = 8;

const INK = "#1b120e";

// Вытянутая острая деревянная щепка с зазубриной (тёплый кедр двери хижины).
function woodSplinterAInner() {
  return `
    <defs>
      <linearGradient id="wa_body" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#e8ab68"/>
        <stop offset="0.32" stop-color="#c87e3e"/>
        <stop offset="0.78" stop-color="#9b5723"/>
        <stop offset="1" stop-color="#763e16"/>
      </linearGradient>
    </defs>
    <path d="M -18,-1.2 L -11,-5.8 L 4,-4.4 L 18.5,-1.5 L 13,2.2 L 17.5,4.2 L 2,5.6 L -12.5,4.4 L -18,-1.2 Z"
      fill="url(#wa_body)" stroke="${INK}" stroke-width="2.7" stroke-linejoin="round"/>
    <path d="M -10.5,-3.8 L 4.5,-2.7 L 14.5,-0.9"
      fill="none" stroke="#f5cb8d" stroke-width="1.5" stroke-linecap="round" stroke-opacity="0.88"/>
    <path d="M -11,1.6 L 2.5,2.2 L 10.5,1.2"
      fill="none" stroke="#5b2d0d" stroke-width="1.2" stroke-linecap="round" stroke-opacity="0.65"/>
  `;
}

// Более широкая асимметричная щепка-откол от доски (дуб/тёмная доска двери).
function woodSplinterBInner() {
  return `
    <defs>
      <linearGradient id="wb_body" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#dc9652"/>
        <stop offset="0.38" stop-color="#ad6630"/>
        <stop offset="0.82" stop-color="#7c4119"/>
        <stop offset="1" stop-color="#5b2d0f"/>
      </linearGradient>
    </defs>
    <path d="M -16.5,2.5 L -12.5,-6.2 L 1,-5.5 L 6.5,-7.2 L 17,-1.2 L 8.5,2.4 L 11.5,5.2 L -5.5,6.8 L -11,4.6 L -16.5,2.5 Z"
      fill="url(#wb_body)" stroke="${INK}" stroke-width="2.7" stroke-linejoin="round"/>
    <path d="M -10.5,-4.0 L 1.2,-3.5 L 6.2,-4.8 L 12.2,-1.6"
      fill="none" stroke="#efb87c" stroke-width="1.55" stroke-linecap="round" stroke-opacity="0.85"/>
    <path d="M -8.5,1.8 L 3.8,2.6"
      fill="none" stroke="#472209" stroke-width="1.3" stroke-linecap="round" stroke-opacity="0.68"/>
  `;
}

// Золотистый обломок соломы с лёгким изгибом и расщеплённым концом (со стен соломенной хижины).
function strawSplinterInner() {
  return `
    <defs>
      <linearGradient id="st_body" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#ffef94"/>
        <stop offset="0.38" stop-color="#f5c43a"/>
        <stop offset="0.82" stop-color="#d48c1a"/>
        <stop offset="1" stop-color="#a8650d"/>
      </linearGradient>
    </defs>
    <path d="M -19,3.2 Q -4,-5.5 18.5,-2.2 L 14,1.2 L 17.5,3.4 Q -2,-0.2 -16,5.8 L -14.2,3.4 L -19,3.2 Z"
      fill="url(#st_body)" stroke="${INK}" stroke-width="2.5" stroke-linejoin="round"/>
    <path d="M -13.5,1.8 Q -1,-3.0 13.5,-1.2"
      fill="none" stroke="#fff7c2" stroke-width="1.35" stroke-linecap="round" stroke-opacity="0.9"/>
  `;
}

async function renderSheet(innerFn, outName) {
  const sheetW = FRAME * COLS;
  const sheetH = FRAME * ROWS;
  const hiW = sheetW * SS;
  const hiH = sheetH * SS;

  let cells = "";
  for (let i = 0; i < FRAMES; i++) {
    const col = i % COLS;
    const row = Math.floor(i / COLS);
    const cx = (col + 0.5) * FRAME * SS;
    const cy = (row + 0.5) * FRAME * SS;
    const deg = i * (360 / FRAMES);
    cells += `<g transform="translate(${cx},${cy}) scale(${SS}) rotate(${deg})">${innerFn()}</g>`;
  }

  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${hiW}" height="${hiH}">${cells}</svg>`;
  const outPath = join(OUT, outName);
  await sharp(Buffer.from(svg))
    .resize(sheetW, sheetH, { kernel: "lanczos3" })
    .png()
    .toFile(outPath);
  console.log("Generated", outPath, `${sheetW}x${sheetH}`);
}

await mkdir(OUT, { recursive: true });
await renderSheet(woodSplinterAInner, "splinter_wood_a.png");
await renderSheet(woodSplinterBInner, "splinter_wood_b.png");
await renderSheet(strawSplinterInner, "splinter_straw.png");

// Капля кипятка для брызг при выливании котла (12 кадров поворота, как щепки).
function waterDropInner() {
  return `
    <defs>
      <linearGradient id="wd_body" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#ffffff"/>
        <stop offset="0.32" stop-color="#d8f2ff"/>
        <stop offset="0.78" stop-color="#8fd0f2"/>
        <stop offset="1" stop-color="#5ca8d6"/>
      </linearGradient>
    </defs>
    <path d="M -17,0 Q -6,-10.5 7.5,-8.5 Q 17.5,-6.5 18,0 Q 17.5,6.5 7.5,8.5 Q -6,10.5 -17,0 Z"
      fill="url(#wd_body)" stroke="${INK}" stroke-width="2.6" stroke-linejoin="round"/>
    <path d="M -6,-3.8 Q 3,-5.4 11,-2.2"
      fill="none" stroke="#ffffff" stroke-width="2.1" stroke-linecap="round" stroke-opacity="0.95"/>
  `;
}

await renderSheet(waterDropInner, "water_drop.png");

// Язык мультяшного огня для поджога стены хижины волками-поджигателями (12 кадров цикла, 6×2, кадр 96×112).
async function renderWallFireSheet() {
  const fw = 96;
  const fh = 112;
  const cols = 6;
  const rows = 2;
  const count = cols * rows;
  const ss = 4;
  const sheetW = fw * cols;
  const sheetH = fh * rows;
  const hiW = sheetW * ss;
  const hiH = sheetH * ss;

  let cells = "";
  for (let i = 0; i < count; i++) {
    const col = i % cols;
    const row = Math.floor(i / cols);
    const ox = col * fw * ss;
    const oy = row * fh * ss;
    const a = (i / count) * Math.PI * 2;
    const sway1 = Math.sin(a) * 7.5;
    const sway2 = Math.cos(a * 2 + 0.5) * 4.5;
    const stretch = Math.sin(a * 2) * 5.0;
    const tipX = 48 + sway1;
    const tipY = 12 - stretch;
    const leftTipX = 24 + sway2 * 0.8;
    const leftTipY = 44 + Math.sin(a + 1.4) * 5.0;
    const rightTipX = 72 - sway2 * 0.7;
    const rightTipY = 42 + Math.cos(a + 0.9) * 5.0;
    const innerTipX = 48 + sway1 * 0.55;
    const innerTipY = 38 - stretch * 0.6;
    const coreTipX = 48 + sway1 * 0.25;
    const coreTipY = 60 - stretch * 0.3;

    const outerPath = `M 48,100 C 20,100 10,82 16,60 C 18,52 17,46 ${leftTipX.toFixed(1)},${leftTipY.toFixed(1)} C 24,52 29,56 32,48 C 33,32 39,24 ${tipX.toFixed(1)},${tipY.toFixed(1)} C 56,26 62,36 63,50 C 66,55 70,50 ${rightTipX.toFixed(1)},${rightTipY.toFixed(1)} C 79,52 84,64 80,80 C 75,94 64,100 48,100 Z`;
    const midPath = `M 48,96 C 28,96 22,82 26,66 C 29,56 35,54 38,44 C 41,38 45,${(innerTipY + 4).toFixed(1)} ${innerTipX.toFixed(1)},${innerTipY.toFixed(1)} C 54,44 60,52 64,62 C 70,74 68,96 48,96 Z`;
    const corePath = `M 48,93 C 36,93 33,83 36,73 C 39,65 44,${(coreTipY + 4).toFixed(1)} ${coreTipX.toFixed(1)},${coreTipY.toFixed(1)} C 53,66 58,72 59,80 C 60,88 55,93 48,93 Z`;

    cells += `
      <g transform="translate(${ox},${oy}) scale(${ss})">
        <path d="${outerPath}" fill="url(#wf_outer)" stroke="${INK}" stroke-width="3.6" stroke-linejoin="round"/>
        <path d="${midPath}" fill="url(#wf_mid)"/>
        <path d="${corePath}" fill="#fff7b8"/>
      </g>
    `;
  }

  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${hiW}" height="${hiH}">
    <defs>
      <linearGradient id="wf_outer" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#ff6a14"/>
        <stop offset="0.55" stop-color="#ff8c1a"/>
        <stop offset="1" stop-color="#e84b0c"/>
      </linearGradient>
      <linearGradient id="wf_mid" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#ffe14a"/>
        <stop offset="0.65" stop-color="#ffb624"/>
        <stop offset="1" stop-color="#ff8a18"/>
      </linearGradient>
    </defs>
    ${cells}
  </svg>`;
  const outPath = join(OUT, "wall_fire.png");
  await sharp(Buffer.from(svg))
    .resize(sheetW, sheetH, { kernel: "lanczos3" })
    .png()
    .toFile(outPath);
  console.log("Generated", outPath, `${sheetW}x${sheetH}`);
}

await renderWallFireSheet();

// Пустой чугунок в игровом разрешении; кипящая база, лист кипения и пар собираются в three-pigs-cauldron-fx.mjs.
await sharp(join(CAULDRON_ART, "cauldron_empty_cutout.png"))
  .resize(448, 375, { kernel: "lanczos3" })
  .png()
  .toFile(join(OUT, "cauldron_empty.png"));
await generateCauldronFx();
console.log("Updated cauldron_empty.png and cauldron boiling/steam FX sheets");
