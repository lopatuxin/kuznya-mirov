// Спрайты разлетающихся щепок и соломинок от ударов волков по хижине в «Трёх поросятах»
// (стиль яркого 2D-мультфильма с тёмным контуром #1b120e, как в straw_hut.png и three-pigs-ui.mjs).
// Каждый лист — 12 кадров поворота (шаг 30°, сетка 6×2, кадр 48×48 с 8×-сглаживанием), чтобы
// щепки плавно крутились в полёте в плоской сцене движка.
// Запуск из корня репозитория: node tools/art/three-pigs-fx.mjs

import { mkdir } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "./node_modules/sharp/lib/index.js";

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

// Пухлый мультяшный клубок белого пара (над кипящим чугунком и при всплеске кипятка).
async function renderSteamPuff() {
  const size = 96;
  const hi = size * SS;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${hi}" height="${hi}">
    <defs>
      <radialGradient id="sp_fill" cx="44%" cy="38%" r="58%">
        <stop offset="0" stop-color="#ffffff" stop-opacity="0.96"/>
        <stop offset="0.58" stop-color="#edf8ff" stop-opacity="0.90"/>
        <stop offset="1" stop-color="#cbe4f5" stop-opacity="0.82"/>
      </radialGradient>
    </defs>
    <g transform="translate(${hi / 2},${hi / 2}) scale(${SS})">
      <path d="M -26,10 C -34,6 -35,-7 -25,-12 C -24,-24 -10,-30 1,-24 C 11,-32 28,-24 27,-10 C 36,-4 34,11 22,14 C 16,24 -2,25 -10,18 C -18,22 -27,18 -26,10 Z"
        fill="url(#sp_fill)" stroke="#5b7385" stroke-width="2.8" stroke-linejoin="round" stroke-opacity="0.72"/>
      <path d="M -17,-8 C -14,-16 -5,-19 2,-15"
        fill="none" stroke="#ffffff" stroke-width="3.2" stroke-linecap="round" stroke-opacity="0.92"/>
      <path d="M 9,-15 C 16,-16 20,-10 19,-4"
        fill="none" stroke="#ffffff" stroke-width="2.6" stroke-linecap="round" stroke-opacity="0.85"/>
    </g>
  </svg>`;
  const outPath = join(OUT, "steam_puff.png");
  await sharp(Buffer.from(svg)).resize(size, size, { kernel: "lanczos3" }).png().toFile(outPath);
  console.log("Generated", outPath, `${size}x${size}`);
}

// Широкий пенный всплеск кипятка на земле в момент удара.
async function renderSplashRing() {
  const w = 320;
  const h = 128;
  const hiW = w * SS;
  const hiH = h * SS;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${hiW}" height="${hiH}">
    <defs>
      <radialGradient id="sr_fill" cx="50%" cy="46%" r="54%">
        <stop offset="0" stop-color="#ffffff" stop-opacity="0.92"/>
        <stop offset="0.48" stop-color="#d4f0ff" stop-opacity="0.86"/>
        <stop offset="0.84" stop-color="#8ccff2" stop-opacity="0.78"/>
        <stop offset="1" stop-color="#68b3dc" stop-opacity="0.65"/>
      </radialGradient>
    </defs>
    <g transform="scale(${SS})">
      <path d="M 38,68 C 16,58 22,42 52,38 C 68,24 102,22 126,28 C 148,14 190,14 212,28 C 242,22 276,30 286,44 C 306,52 302,74 276,82 C 266,98 228,108 194,102 C 166,114 124,112 102,100 C 66,106 34,94 34,78 C 28,74 32,70 38,68 Z"
        fill="url(#sr_fill)" stroke="${INK}" stroke-width="3.4" stroke-linejoin="round"/>
      <ellipse cx="160" cy="64" rx="88" ry="24" fill="#ffffff" fill-opacity="0.58"/>
      <path d="M 88,52 Q 134,36 184,42" fill="none" stroke="#ffffff" stroke-width="4.2" stroke-linecap="round" stroke-opacity="0.9"/>
      <circle cx="24" cy="40" r="6" fill="#e6f7ff" stroke="${INK}" stroke-width="2.4"/>
      <circle cx="298" cy="36" r="7" fill="#e6f7ff" stroke="${INK}" stroke-width="2.4"/>
      <circle cx="288" cy="96" r="5" fill="#e6f7ff" stroke="${INK}" stroke-width="2.2"/>
      <circle cx="46" cy="100" r="5.5" fill="#e6f7ff" stroke="${INK}" stroke-width="2.2"/>
    </g>
  </svg>`;
  const outPath = join(OUT, "splash_ring.png");
  await sharp(Buffer.from(svg)).resize(w, h, { kernel: "lanczos3" }).png().toFile(outPath);
  console.log("Generated", outPath, `${w}x${h}`);
}

await renderSteamPuff();
await renderSplashRing();

// Чистые спрайты чугунка (полный с кипятком и пустой) в чётком игровом разрешении.
await sharp(join(CAULDRON_ART, "cauldron_boiling_cutout.png"))
  .resize(448, 375, { kernel: "lanczos3" })
  .png()
  .toFile(join(OUT, "cauldron_boiling.png"));
await sharp(join(CAULDRON_ART, "cauldron_empty_cutout.png"))
  .resize(448, 375, { kernel: "lanczos3" })
  .png()
  .toFile(join(OUT, "cauldron_empty.png"));
console.log("Updated cauldron_boiling.png and cauldron_empty.png");
