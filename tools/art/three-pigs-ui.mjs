// Детали интерфейса «Трёх поросят» (стиль варианта 1: тёплое дерево + кованый чугун,
// образец — art/three-pigs/ui/concept-1-wood-iron.jpg).
// Уменьшает вырезанную рамку дома до игрового размера 1:1 (60 px/клетка при 1920×1080)
// и рисует с 8×-сглаживанием подложку, заливки, след потери и компактную полоску волков.
// Запуск из корня репозитория: node tools/art/three-pigs-ui.mjs

import { mkdir } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "./node_modules/sharp/lib/index.js";

const HERE = dirname(fileURLToPath(import.meta.url));
const KIT = resolve(HERE, "../../art/three-pigs/ui/kit");
const OUT = resolve(HERE, "../../games/three-pigs/images/ui");

const SS = 8; // 8× supersampling for razor-sharp cartoon ink edges

// 1. Рамка дома со щитом: исходник 1248×383 -> 306×94 (5.10 × 1.567 клеток при 60 px/клетку).
const HUT_FRAME_W = 306;
const HUT_FRAME_H = 94;

// Верхняя плашка волн с приклёпанной чугунной биркой уровня:
// исходник 1302×455 -> 400×140 (в экранных точках 1920×1080).
const WAVE_PLAQUE_W = 400;
const WAVE_PLAQUE_H = 140;

// Верхняя плашка монет справа:
// исходник 1216×487 -> 240×96 (в экранных точках 1920×1080).
const COIN_PLAQUE_W = 240;
const COIN_PLAQUE_H = 96;

// Круглая кнопка паузы / продолжения справа:
// исходник 950×950 -> 108×108 (в экранных точках 1920×1080).
const ROUND_BTN_SIZE = 108;

// Внутренняя полоска дома (подкладывается ровно под окно рамки с запасом 2–3 px под борта):
// в исходнике окно 307..1180 × 126..256 -> с нахлёстом 286..1190 × 118..264 = 904×146 -> 222×36 px.
const HUT_BAR_W = 222;
const HUT_BAR_H = 36;

// Полоска волка: компактная кованая капсула 90×15 px (1.50 × 0.25 клеток), без цифр и украшений.
const WOLF_BAR_W = 90;
const WOLF_BAR_H = 15;

async function svgToPng(svg, width, height, outPath) {
  await sharp(Buffer.from(svg))
    .resize(width, height, { kernel: "lanczos3" })
    .png()
    .toFile(outPath);
}

// Подложка полоски дома: глубокий тёплый тёмно-коричневый желобок с мягкой верхней тенью от рамки.
function hutBarBackSvg() {
  const w = HUT_BAR_W * SS;
  const h = HUT_BAR_H * SS;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}">
    <defs>
      <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#1e130d"/>
        <stop offset="0.28" stop-color="#302018"/>
        <stop offset="0.78" stop-color="#3e2a1f"/>
        <stop offset="1" stop-color="#2c1d15"/>
      </linearGradient>
    </defs>
    <rect x="0" y="0" width="${w}" height="${h}" fill="url(#bg)"/>
    <rect x="0" y="0" width="${w}" height="${5 * SS}" fill="#120b07" fill-opacity="0.45"/>
  </svg>`;
}

// Заливка полоски дома в мультяшном стиле: сочный верхний блик, матовое тело, тёплая тень снизу.
function hutBarFillSvg({ topGloss, mainTop, mainBot, bottomShade, edgeRim }) {
  const w = HUT_BAR_W * SS;
  const h = HUT_BAR_H * SS;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}">
    <defs>
      <linearGradient id="body" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="${mainTop}"/>
        <stop offset="0.62" stop-color="${mainBot}"/>
        <stop offset="1" stop-color="${bottomShade}"/>
      </linearGradient>
    </defs>
    <rect x="0" y="0" width="${w}" height="${h}" fill="url(#body)"/>
    <rect x="0" y="${4 * SS}" width="${w}" height="${7.5 * SS}" fill="${topGloss}" fill-opacity="0.52"/>
    <rect x="0" y="${5 * SS}" width="${w}" height="${2.5 * SS}" fill="#ffffff" fill-opacity="0.24"/>
    <rect x="0" y="${h - 6 * SS}" width="${w}" height="${6 * SS}" fill="#1a0f08" fill-opacity="0.22"/>
    <rect x="${w - 2 * SS}" y="0" width="${2 * SS}" height="${h}" fill="${edgeRim}" fill-opacity="0.45"/>
  </svg>`;
}

// Подложка полоски волка: тёмный чернильный контур, тонкий чугунный ободок с бликом, тёмный желобок.
function wolfBarBackSvg() {
  const w = WOLF_BAR_W * SS;
  const h = WOLF_BAR_H * SS;
  const r = h / 2;
  const ink = 1.6 * SS;
  const rim = 1.2 * SS;
  const innerInset = ink + rim;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}">
    <defs>
      <linearGradient id="iron" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#606773"/>
        <stop offset="0.45" stop-color="#3c414b"/>
        <stop offset="1" stop-color="#272a31"/>
      </linearGradient>
      <linearGradient id="trough" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#1b1210"/>
        <stop offset="0.55" stop-color="#2d1e1b"/>
        <stop offset="1" stop-color="#382622"/>
      </linearGradient>
    </defs>
    <rect x="0" y="0" width="${w}" height="${h}" rx="${r}" fill="#1b120e"/>
    <rect x="${ink}" y="${ink}" width="${w - 2 * ink}" height="${h - 2 * ink}" rx="${r - ink}" fill="url(#iron)"/>
    <rect x="${innerInset}" y="${innerInset}" width="${w - 2 * innerInset}" height="${h - 2 * innerInset}" rx="${Math.max(1, r - innerInset)}" fill="url(#trough)"/>
  </svg>`;
}

// Заливка / след полоски волка: прозрачные поля под контур и ободок, скруглённая капсула с бликом.
function wolfBarFillSvg({ topGloss, mainTop, mainBot, bottomShade }) {
  const w = WOLF_BAR_W * SS;
  const h = WOLF_BAR_H * SS;
  const inset = 2.8 * SS;
  const iw = w - 2 * inset;
  const ih = h - 2 * inset;
  const ir = ih / 2;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}">
    <defs>
      <linearGradient id="wf" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="${mainTop}"/>
        <stop offset="0.65" stop-color="${mainBot}"/>
        <stop offset="1" stop-color="${bottomShade}"/>
      </linearGradient>
      <clipPath id="clip">
        <rect x="${inset}" y="${inset}" width="${iw}" height="${ih}" rx="${ir}"/>
      </clipPath>
    </defs>
    <g clip-path="url(#clip)">
      <rect x="${inset}" y="${inset}" width="${iw}" height="${ih}" fill="url(#wf)"/>
      <rect x="${inset}" y="${inset + 0.6 * SS}" width="${iw}" height="${2.8 * SS}" fill="${topGloss}" fill-opacity="0.48"/>
      <rect x="${inset}" y="${inset + ih - 2.0 * SS}" width="${iw}" height="${2.0 * SS}" fill="#220806" fill-opacity="0.22"/>
    </g>
  </svg>`;
}

// Значок паузы (||) или продолжения (▶) поверх деревянно-чугунной круглой кнопки.
function roundButtonIconSvg(kind, { topColor, botColor, shiftY = 0 }) {
  const s = ROUND_BTN_SIZE * SS;
  const cx = s / 2;
  const cy = s / 2 + shiftY * SS;
  const ink = 3.4 * SS;

  let shape;
  if (kind === "pause") {
    const bw = 13.5 * SS;
    const bh = 38 * SS;
    const gap = 9 * SS;
    const rx = 4.2 * SS;
    const lx = cx - gap / 2 - bw;
    const rxBar = cx + gap / 2;
    const ty = cy - bh / 2;
    shape = `
      <rect x="${lx}" y="${ty}" width="${bw}" height="${bh}" rx="${rx}" fill="url(#ic)" stroke="#1b120e" stroke-width="${ink}" stroke-linejoin="round"/>
      <rect x="${rxBar}" y="${ty}" width="${bw}" height="${bh}" rx="${rx}" fill="url(#ic)" stroke="#1b120e" stroke-width="${ink}" stroke-linejoin="round"/>
      <rect x="${lx + 2.5 * SS}" y="${ty + 2.5 * SS}" width="${bw - 5 * SS}" height="${5 * SS}" rx="${2 * SS}" fill="#ffffff" fill-opacity="0.35"/>
      <rect x="${rxBar + 2.5 * SS}" y="${ty + 2.5 * SS}" width="${bw - 5 * SS}" height="${5 * SS}" rx="${2 * SS}" fill="#ffffff" fill-opacity="0.35"/>
    `;
  } else {
    // Оптически выровненный скруглённый треугольник «Играть» (▶), чуть сдвинут вправо
    const ox = cx + 3.0 * SS;
    const x1 = ox - 15.5 * SS;
    const x2 = ox + 17.5 * SS;
    const yTop = cy - 19 * SS;
    const yBot = cy + 19 * SS;
    const r = 4.5 * SS;
    // Скруглённые углы треугольника через квадратичные дуги
    const dx = x2 - x1;
    const dy = cy - yTop;
    const len = Math.hypot(dx, dy);
    const ux = dx / len;
    const uy = dy / len;
    const d = [
      `M ${x1} ${yTop + r}`,
      `Q ${x1} ${yTop} ${x1 + ux * r} ${yTop + uy * r}`,
      `L ${x2 - ux * r} ${cy - uy * r}`,
      `Q ${x2} ${cy} ${x2 - ux * r} ${cy + uy * r}`,
      `L ${x1 + ux * r} ${yBot - uy * r}`,
      `Q ${x1} ${yBot} ${x1} ${yBot - r}`,
      "Z",
    ].join(" ");
    shape = `
      <path d="${d}" fill="url(#ic)" stroke="#1b120e" stroke-width="${ink}" stroke-linejoin="round" stroke-linecap="round"/>
    `;
  }

  return `<svg xmlns="http://www.w3.org/2000/svg" width="${s}" height="${s}">
    <defs>
      <linearGradient id="ic" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="${topColor}"/>
        <stop offset="0.72" stop-color="${botColor}"/>
        <stop offset="1" stop-color="#d2b46b"/>
      </linearGradient>
    </defs>
    ${shape}
  </svg>`;
}

async function buildRoundButtonVariant(kind, { brightness = 1, topColor = "#fff3c8", botColor = "#f1d791", shiftY = 0 }, outPath) {
  const iconPng = await sharp(Buffer.from(roundButtonIconSvg(kind, { topColor, botColor, shiftY })))
    .resize(ROUND_BTN_SIZE, ROUND_BTN_SIZE, { kernel: "lanczos3" })
    .png()
    .toBuffer();

  let base = sharp(join(KIT, "round_button.png"))
    .resize(ROUND_BTN_SIZE, ROUND_BTN_SIZE, { kernel: "lanczos3" });
  if (brightness !== 1) {
    base = base.modulate({ brightness });
  }
  const baseBuf = await base.png().toBuffer();

  await sharp(baseBuf)
    .composite([{ input: iconPng, left: 0, top: 0 }])
    .png()
    .toFile(outPath);
}

await mkdir(OUT, { recursive: true });

// 1. Рамка дома со щитом
await sharp(join(KIT, "house_bar_frame.png"))
  .resize(HUT_FRAME_W, HUT_FRAME_H, { kernel: "lanczos3" })
  .png()
  .toFile(join(OUT, "hut_bar_frame.png"));

// 1б. Верхняя плашка волн и уровня
await sharp(join(KIT, "wave_plaque.png"))
  .resize(WAVE_PLAQUE_W, WAVE_PLAQUE_H, { kernel: "lanczos3" })
  .png()
  .toFile(join(OUT, "wave_plaque.png"));

// 1в. Верхняя плашка монет
await sharp(join(KIT, "coin_plaque.png"))
  .resize(COIN_PLAQUE_W, COIN_PLAQUE_H, { kernel: "lanczos3" })
  .png()
  .toFile(join(OUT, "coin_plaque.png"));

// 1г. Круглые кнопки паузы и продолжения (обычная / наведение / нажатие)
await buildRoundButtonVariant("pause", {}, join(OUT, "pause_btn.png"));
await buildRoundButtonVariant(
  "pause",
  { brightness: 1.12, topColor: "#fff9e0", botColor: "#f7e2a4" },
  join(OUT, "pause_btn_hover.png"),
);
await buildRoundButtonVariant(
  "pause",
  { brightness: 0.88, topColor: "#ead89e", botColor: "#d9bc73", shiftY: 1.8 },
  join(OUT, "pause_btn_pressed.png"),
);

await buildRoundButtonVariant("play", {}, join(OUT, "play_btn.png"));
await buildRoundButtonVariant(
  "play",
  { brightness: 1.12, topColor: "#fff9e0", botColor: "#f7e2a4" },
  join(OUT, "play_btn_hover.png"),
);
await buildRoundButtonVariant(
  "play",
  { brightness: 0.88, topColor: "#ead89e", botColor: "#d9bc73", shiftY: 1.8 },
  join(OUT, "play_btn_pressed.png"),
);

// 2. Подложка и заливки полоски дома
await svgToPng(hutBarBackSvg(), HUT_BAR_W, HUT_BAR_H, join(OUT, "hut_bar_back.png"));

await svgToPng(
  hutBarFillSvg({
    topGloss: "#b7f67a",
    mainTop: "#6ed440",
    mainBot: "#4cb42a",
    bottomShade: "#33891b",
    edgeRim: "#d4ff9c",
  }),
  HUT_BAR_W,
  HUT_BAR_H,
  join(OUT, "hut_bar_green.png"),
);

await svgToPng(
  hutBarFillSvg({
    topGloss: "#ffe27a",
    mainTop: "#f4aa28",
    mainBot: "#d97b14",
    bottomShade: "#a3530b",
    edgeRim: "#ffeb99",
  }),
  HUT_BAR_W,
  HUT_BAR_H,
  join(OUT, "hut_bar_amber.png"),
);

await svgToPng(
  hutBarFillSvg({
    topGloss: "#ff9b8c",
    mainTop: "#ec5342",
    mainBot: "#d23225",
    bottomShade: "#9c1e16",
    edgeRim: "#ffbdb3",
  }),
  HUT_BAR_W,
  HUT_BAR_H,
  join(OUT, "hut_bar_red.png"),
);

await svgToPng(
  hutBarFillSvg({
    topGloss: "#ffe680",
    mainTop: "#f5c23b",
    mainBot: "#e09a1e",
    bottomShade: "#b57210",
    edgeRim: "#ffef9e",
  }),
  HUT_BAR_W,
  HUT_BAR_H,
  join(OUT, "hut_bar_trail.png"),
);

// 3. Полоска волка
await svgToPng(wolfBarBackSvg(), WOLF_BAR_W, WOLF_BAR_H, join(OUT, "wolf_bar_back.png"));

await svgToPng(
  wolfBarFillSvg({
    topGloss: "#ff998c",
    mainTop: "#f04c3d",
    mainBot: "#d53125",
    bottomShade: "#9b1c15",
  }),
  WOLF_BAR_W,
  WOLF_BAR_H,
  join(OUT, "wolf_bar_fill.png"),
);

await svgToPng(
  wolfBarFillSvg({
    topGloss: "#fff1a8",
    mainTop: "#f9cb4e",
    mainBot: "#e59e28",
    bottomShade: "#bd7314",
  }),
  WOLF_BAR_W,
  WOLF_BAR_H,
  join(OUT, "wolf_bar_trail.png"),
);

console.log("Generated UI bar assets in", OUT);
