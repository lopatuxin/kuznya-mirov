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
const CAULDRON_ART = resolve(HERE, "../../art/three-pigs/cauldron");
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

// Главная круглая кнопка котла в правом нижнем углу (как на concept-1-wood-iron.jpg):
const CAULDRON_BTN_SIZE = 186;
const CAULDRON_CD_W = 148;
const CAULDRON_CD_H = 20;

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

// Чеканная золотая эмблема поросёнка поверх чистой золотой монеты плашки (в системе координат
// исходника 1216×487: центр поля монеты (257.3, 238.1), сдвиг вниз до y=250 оптически выравнивает
// высокие ушки, наклон +14° совпадает с внутренним ободком, сжатие по X 0.84 задаёт перспективу).
function coinPigEmblemSvg(w, h) {
  // Рисуем в координатах -100..100 с тем же верхне-левым светом и тёплой бронзой, что у ободка
  // монеты (kit/coin_plaque.png): обводка штампа #7c3806, тень #8d4409, золото #ffd84d -> #f5b324,
  // верхний блик #fff6b3 / #fff29a.
  const headPath = `
    M 0,-52
    C 28,-52 51,-38 56,-12
    C 61,14 52,44 25,53
    C 11,58 -11,58 -25,53
    C -52,44 -61,14 -56,-12
    C -51,-38 -28,-52 0,-52 Z
  `;
  // Характерные широкие треугольно-заострённые поросячьи ушки с лёгким загибом кончика (как в pig_cutout.png)
  const earLeft = `
    M -44,-22
    C -62,-32 -74,-52 -66,-68
    C -52,-72 -28,-62 -16,-45
    C -28,-40 -37,-32 -44,-22 Z
  `;
  const earRight = `
    M 44,-22
    C 62,-32 74,-52 66,-68
    C 52,-72 28,-62 16,-45
    C 28,-40 37,-32 44,-22 Z
  `;
  const earLeftInner = `M -43,-32 C -54,-39 -60,-52 -55,-60 C -45,-61 -31,-54 -24,-43 Z`;
  const earRightInner = `M 43,-32 C 54,-39 60,-52 55,-60 C 45,-61 31,-54 24,-43 Z`;

  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 1216 487">
    <defs>
      <linearGradient id="pig_gold" x1="0.15" y1="0.05" x2="0.85" y2="0.95">
        <stop offset="0" stop-color="#fff29a"/>
        <stop offset="0.32" stop-color="#ffd84d"/>
        <stop offset="0.78" stop-color="#f5b324"/>
        <stop offset="1" stop-color="#dd9014"/>
      </linearGradient>
      <linearGradient id="snout_gold" x1="0.2" y1="0" x2="0.8" y2="1">
        <stop offset="0" stop-color="#fff7b8"/>
        <stop offset="0.45" stop-color="#ffde59"/>
        <stop offset="1" stop-color="#e9a11b"/>
      </linearGradient>
    </defs>
    <g transform="translate(256.5,250) rotate(14) scale(0.84,1) scale(0.91)">
      <!-- Отброшенная чеканная тень вниз-вправо (создаёт живой барельеф в золоте) -->
      <g transform="translate(5.5,6.5)" fill="#8d4409" fill-opacity="0.78">
        <path d="${earLeft}"/>
        <path d="${earRight}"/>
        <path d="${headPath}"/>
      </g>

      <!-- Верхне-левый светлый блик кромки рельефа -->
      <g transform="translate(-3.5,-3.5)" fill="#fff6b3" fill-opacity="0.86">
        <path d="${earLeft}"/>
        <path d="${earRight}"/>
        <path d="${headPath}"/>
      </g>

      <!-- Уши и голова с чёткой тёплой бронзовой обводкой штампа -->
      <path d="${earLeft}" fill="url(#pig_gold)" stroke="#7c3806" stroke-width="6.5" stroke-linejoin="round"/>
      <path d="${earRight}" fill="url(#pig_gold)" stroke="#7c3806" stroke-width="6.5" stroke-linejoin="round"/>
      <path d="${earLeftInner}" fill="#c67213" fill-opacity="0.72"/>
      <path d="${earRightInner}" fill="#c67213" fill-opacity="0.72"/>

      <path d="${headPath}" fill="url(#pig_gold)" stroke="#7c3806" stroke-width="6.8" stroke-linejoin="round"/>

      <!-- Верхний золотой блик на лбу -->
      <path d="M -25,-37 C -9,-45 11,-45 25,-35"
        fill="none" stroke="#fff8c4" stroke-width="6.2" stroke-linecap="round" stroke-opacity="0.88"/>

      <!-- Выразительные глазки с чистым зазором над пятачком -->
      <ellipse cx="-23.5" cy="-19" rx="7.2" ry="8.4" fill="#6f2f04"/>
      <ellipse cx="23.5" cy="-19" rx="7.2" ry="8.4" fill="#6f2f04"/>
      <circle cx="-25.7" cy="-21.8" r="2.5" fill="#fff4aa" fill-opacity="0.85"/>
      <circle cx="21.3" cy="-21.8" r="2.5" fill="#fff4aa" fill-opacity="0.85"/>

      <!-- Выпуклый пятачок (главный узнаваемый акцент монетки!) -->
      <ellipse cx="3.5" cy="20.5" rx="31" ry="22" fill="#8b4208" fill-opacity="0.72"/>
      <ellipse cx="0" cy="17" rx="30" ry="21" fill="url(#snout_gold)" stroke="#7c3806" stroke-width="6.2"/>
      <path d="M -16,4 C -6,-2 6,-2 16,4"
        fill="none" stroke="#fffad0" stroke-width="4.5" stroke-linecap="round" stroke-opacity="0.90"/>

      <!-- Две чёткие вертикальные ноздри -->
      <ellipse cx="-10.5" cy="17.5" rx="5.2" ry="8.8" fill="#682b03"/>
      <ellipse cx="10.5" cy="17.5" rx="5.2" ry="8.8" fill="#682b03"/>
    </g>
  </svg>`;
}

async function buildCoinPlaque(outPath) {
  const srcPath = join(KIT, "coin_plaque.png");
  const meta = await sharp(srcPath).metadata();
  const emblemBuf = await sharp(Buffer.from(coinPigEmblemSvg(meta.width, meta.height)))
    .png()
    .toBuffer();

  const fullBuf = await sharp(srcPath)
    .composite([{ input: emblemBuf, left: 0, top: 0 }])
    .png()
    .toBuffer();

  await sharp(fullBuf)
    .resize(COIN_PLAQUE_W, COIN_PLAQUE_H, { kernel: "lanczos3" })
    .png()
    .toFile(outPath);
}

await mkdir(OUT, { recursive: true });

// 1. Рамка дома со щитом
await sharp(join(KIT, "house_bar_frame.png"))
  .resize(HUT_FRAME_W, HUT_FRAME_H, { kernel: "lanczos3" })
  .png()
  .toFile(join(OUT, "hut_bar_frame.png"));

// 1б. Верхняя плашка волн и уровня (из обновлённого исходника wave_plaque_v2.png с единым кованым металлом)
{
  const srcPath = join(KIT, "wave_plaque_v2.png");
  const { data, info } = await sharp(srcPath).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  let minX = info.width;
  let maxX = -1;
  let minY = info.height;
  let maxY = -1;
  for (let y = 0; y < info.height; y++) {
    for (let x = 0; x < info.width; x++) {
      if (data[(y * info.width + x) * 4 + 3] >= 12) {
        if (x < minX) minX = x;
        if (x > maxX) maxX = x;
        if (y < minY) minY = y;
        if (y > maxY) maxY = y;
      }
    }
  }
  const left = Math.max(0, minX - 2);
  const top = Math.max(0, minY - 2);
  const right = Math.min(info.width - 1, maxX + 2);
  const bottom = Math.min(info.height - 1, maxY + 2);
  const resized = await sharp(srcPath)
    .extract({ left, top, width: right - left + 1, height: bottom - top + 1 })
    .resize(WAVE_PLAQUE_W, WAVE_PLAQUE_H, { fit: "inside", kernel: "lanczos3" })
    .png()
    .toBuffer();
  const meta = await sharp(resized).metadata();
  await sharp({
    create: {
      width: WAVE_PLAQUE_W,
      height: WAVE_PLAQUE_H,
      channels: 4,
      background: { r: 0, g: 0, b: 0, alpha: 0 },
    },
  })
    .composite([
      {
        input: resized,
        left: Math.round((WAVE_PLAQUE_W - meta.width) / 2),
        top: Math.round((WAVE_PLAQUE_H - meta.height) / 2),
      },
    ])
    .png()
    .toFile(join(OUT, "wave_plaque.png"));
}

// 1в. Верхняя плашка монет (с чеканной эмблемой поросёнка на золотой монете)
await buildCoinPlaque(join(OUT, "coin_plaque.png"));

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

// 4. Главная круглая чугунная кнопка котла (правый нижний угол, как на concept-1-wood-iron.jpg).
function cauldronButtonBaseSvg({ ready, hover = false, pressed = false }) {
  const s = CAULDRON_BTN_SIZE * SS;
  const cx = s / 2;
  const cy = s / 2;
  const ink = 3.2 * SS;
  const outerR = s / 2 - ink;
  const innerR = outerR - 18.5 * SS;
  const innerRingR = innerR - 4.5 * SS;
  const rivetDist = (outerR + innerR) / 2;
  const rivetR = 4.6 * SS;

  let rivets = "";
  for (let i = 0; i < 8; i++) {
    const a = (i * Math.PI) / 4 + Math.PI / 8;
    const rx = cx + Math.cos(a) * rivetDist;
    const ry = cy + Math.sin(a) * rivetDist;
    rivets += `
      <circle cx="${rx}" cy="${ry + 1.2 * SS}" r="${rivetR}" fill="#17191f" fill-opacity="0.65"/>
      <circle cx="${rx}" cy="${ry}" r="${rivetR}" fill="${ready ? "#7c8594" : "#565c67"}" stroke="#1b120e" stroke-width="${2.0 * SS}"/>
      <circle cx="${rx - 1.3 * SS}" cy="${ry - 1.3 * SS}" r="${1.6 * SS}" fill="#d6dfec" fill-opacity="${ready ? 0.65 : 0.35}"/>
    `;
  }

  let fieldStops;
  if (!ready) {
    fieldStops = `
      <stop offset="0" stop-color="#695d53"/>
      <stop offset="0.58" stop-color="#4e443d"/>
      <stop offset="1" stop-color="#362f2a"/>
    `;
  } else if (pressed) {
    fieldStops = `
      <stop offset="0" stop-color="#e5b340"/>
      <stop offset="0.58" stop-color="#c98520"/>
      <stop offset="1" stop-color="#9e5e11"/>
    `;
  } else if (hover) {
    fieldStops = `
      <stop offset="0" stop-color="#fff09c"/>
      <stop offset="0.55" stop-color="#f9c846"/>
      <stop offset="1" stop-color="#d98b1e"/>
    `;
  } else {
    fieldStops = `
      <stop offset="0" stop-color="#ffe57f"/>
      <stop offset="0.58" stop-color="#f0b234"/>
      <stop offset="1" stop-color="#c97b18"/>
    `;
  }

  const shiftY = pressed ? 2.5 * SS : 0;
  const arrowOpacity = ready ? 0.96 : 0;
  const arrows = ready
    ? `
      <g transform="translate(0,${shiftY})" stroke="#1b120e" stroke-width="${4.2 * SS}" stroke-linecap="round" stroke-linejoin="round" fill="none" opacity="${arrowOpacity}">
        <line x1="${cx - 21 * SS}" y1="${cy - 48 * SS}" x2="${cx - 21 * SS}" y2="${cy - 25 * SS}"/>
        <polyline points="${cx - 29 * SS},${cy - 33 * SS} ${cx - 21 * SS},${cy - 24 * SS} ${cx - 13 * SS},${cy - 33 * SS}"/>
        <line x1="${cx}" y1="${cy - 53 * SS}" x2="${cx}" y2="${cy - 22 * SS}"/>
        <polyline points="${cx - 9 * SS},${cy - 31 * SS} ${cx},${cy - 21 * SS} ${cx + 9 * SS},${cy - 31 * SS}"/>
        <line x1="${cx + 21 * SS}" y1="${cy - 48 * SS}" x2="${cx + 21 * SS}" y2="${cy - 25 * SS}"/>
        <polyline points="${cx + 13 * SS},${cy - 33 * SS} ${cx + 21 * SS},${cy - 24 * SS} ${cx + 29 * SS},${cy - 33 * SS}"/>
      </g>
    `
    : "";

  return `<svg xmlns="http://www.w3.org/2000/svg" width="${s}" height="${s}">
    <defs>
      <linearGradient id="rim" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="${ready ? "#6c7482" : "#515762"}"/>
        <stop offset="0.48" stop-color="${ready ? "#474d58" : "#383d46"}"/>
        <stop offset="1" stop-color="#262930"/>
      </linearGradient>
      <radialGradient id="fld" cx="50%" cy="35%" r="65%">
        ${fieldStops}
      </radialGradient>
    </defs>
    <circle cx="${cx}" cy="${cy}" r="${outerR}" fill="url(#rim)" stroke="#1b120e" stroke-width="${ink * 1.15}"/>
    <circle cx="${cx}" cy="${cy}" r="${outerR - 3 * SS}" fill="none" stroke="#9aa4b5" stroke-width="${1.8 * SS}" stroke-opacity="${ready ? 0.35 : 0.18}"/>
    <circle cx="${cx}" cy="${cy}" r="${innerR}" fill="#2b1a0c" stroke="#1b120e" stroke-width="${ink}"/>
    <circle cx="${cx}" cy="${cy}" r="${innerRingR}" fill="url(#fld)" stroke="#1b120e" stroke-width="${2.2 * SS}"/>
    <path d="M ${cx - innerRingR * 0.68},${cy - innerRingR * 0.42} A ${innerRingR * 0.8},${innerRingR * 0.8} 0 0 1 ${cx + innerRingR * 0.68},${cy - innerRingR * 0.42}"
      fill="none" stroke="#ffffff" stroke-width="${5.5 * SS}" stroke-linecap="round" stroke-opacity="${ready ? 0.32 : 0.08}"/>
    ${rivets}
    ${arrows}
  </svg>`;
}

// Чистый мультяшный значок чугунка для круглой кнопки (без обрезанной дужки и верёвки).
function cauldronIconSvg({ ready, shiftY = 0 }) {
  const s = CAULDRON_BTN_SIZE * SS;
  const cx = s / 2;
  const cy = (ready ? 114 : 96) * SS + shiftY * SS;
  const ink = 3.2 * SS;
  const bodyTop = ready ? "#606774" : "#494e58";
  const bodyMid = ready ? "#3d424d" : "#32363e";
  const bodyBot = ready ? "#22252c" : "#1d2026";
  const rimCol = ready ? "#6d7584" : "#505560";

  const water = ready
    ? `
      <ellipse cx="${cx}" cy="${cy - 19 * SS}" rx="${32 * SS}" ry="${8.5 * SS}" fill="#b7e7ff"/>
      <path d="M ${cx - 28 * SS},${cy - 18 * SS}
        Q ${cx - 22 * SS},${cy - 27 * SS} ${cx - 12 * SS},${cy - 22 * SS}
        Q ${cx - 4 * SS},${cy - 30 * SS} ${cx + 6 * SS},${cy - 23 * SS}
        Q ${cx + 16 * SS},${cy - 29 * SS} ${cx + 26 * SS},${cy - 20 * SS}
        Q ${cx + 28 * SS},${cy - 15 * SS} ${cx + 18 * SS},${cy - 13 * SS}
        Q ${cx},${cy - 11 * SS} ${cx - 20 * SS},${cy - 13 * SS} Z"
        fill="#ffffff" stroke="#1b120e" stroke-width="${2.0 * SS}" stroke-linejoin="round"/>
      <ellipse cx="${cx}" cy="${cy - 16.5 * SS}" rx="${22 * SS}" ry="${4.5 * SS}" fill="#d6f2ff" fill-opacity="0.72"/>
      <circle cx="${cx - 10 * SS}" cy="${cy - 21 * SS}" r="${3.2 * SS}" fill="#ffffff"/>
      <circle cx="${cx + 8 * SS}" cy="${cy - 22 * SS}" r="${2.8 * SS}" fill="#ffffff"/>
    `
    : `
      <ellipse cx="${cx}" cy="${cy - 19 * SS}" rx="${32 * SS}" ry="${8.5 * SS}" fill="#1f2228"/>
    `;

  return `<svg xmlns="http://www.w3.org/2000/svg" width="${s}" height="${s}">
    <defs>
      <radialGradient id="pot_body" cx="38%" cy="38%" r="65%">
        <stop offset="0" stop-color="${bodyTop}"/>
        <stop offset="0.58" stop-color="${bodyMid}"/>
        <stop offset="1" stop-color="${bodyBot}"/>
      </radialGradient>
    </defs>
    <!-- Боковые ушки -->
    <circle cx="${cx - 38 * SS}" cy="${cy - 15 * SS}" r="${6.5 * SS}" fill="none" stroke="#1b120e" stroke-width="${ink * 1.1}"/>
    <circle cx="${cx - 38 * SS}" cy="${cy - 15 * SS}" r="${5.2 * SS}" fill="none" stroke="${rimCol}" stroke-width="${2.2 * SS}"/>
    <circle cx="${cx + 38 * SS}" cy="${cy - 15 * SS}" r="${6.5 * SS}" fill="none" stroke="#1b120e" stroke-width="${ink * 1.1}"/>
    <circle cx="${cx + 38 * SS}" cy="${cy - 15 * SS}" r="${5.2 * SS}" fill="none" stroke="${rimCol}" stroke-width="${2.2 * SS}"/>
    <!-- Пузатый корпус чугунка -->
    <path d="M ${cx - 34 * SS},${cy - 16 * SS}
      C ${cx - 46 * SS},${cy + 4 * SS} ${cx - 36 * SS},${cy + 34 * SS} ${cx},${cy + 36 * SS}
      C ${cx + 36 * SS},${cy + 34 * SS} ${cx + 46 * SS},${cy + 4 * SS} ${cx + 34 * SS},${cy - 16 * SS} Z"
      fill="url(#pot_body)" stroke="#1b120e" stroke-width="${ink}" stroke-linejoin="round"/>
    <!-- Блик на боку чугунка -->
    <path d="M ${cx - 26 * SS},${cy - 4 * SS} C ${cx - 28 * SS},${cy + 8 * SS} ${cx - 21 * SS},${cy + 18 * SS} ${cx - 12 * SS},${cy + 22 * SS}"
      fill="none" stroke="#9ea8b8" stroke-width="${4.2 * SS}" stroke-linecap="round" stroke-opacity="${ready ? 0.34 : 0.16}"/>
    <circle cx="${cx + 22 * SS}" cy="${cy + 2 * SS}" r="${5.2 * SS}" fill="#8e98a8" fill-opacity="${ready ? 0.28 : 0.12}"/>
    <!-- Ободок горлышка -->
    <ellipse cx="${cx}" cy="${cy - 18 * SS}" rx="${37 * SS}" ry="${11 * SS}" fill="${rimCol}" stroke="#1b120e" stroke-width="${ink}"/>
    ${water}
    <!-- Передняя кромка ободка -->
    <path d="M ${cx - 36.5 * SS},${cy - 18 * SS} A ${36.5 * SS},${10.8 * SS} 0 0 0 ${cx + 36.5 * SS},${cy - 18 * SS}"
      fill="none" stroke="#1b120e" stroke-width="${ink}" stroke-linecap="round"/>
  </svg>`;
}

async function buildCauldronButtonVariant(opts, outPath) {
  const baseBuf = await sharp(Buffer.from(cauldronButtonBaseSvg(opts)))
    .resize(CAULDRON_BTN_SIZE, CAULDRON_BTN_SIZE, { kernel: "lanczos3" })
    .png()
    .toBuffer();

  const shiftY = opts.pressed ? 3 : 0;
  const iconBuf = await sharp(Buffer.from(cauldronIconSvg({ ready: opts.ready, shiftY })))
    .resize(CAULDRON_BTN_SIZE, CAULDRON_BTN_SIZE, { kernel: "lanczos3" })
    .png()
    .toBuffer();

  await sharp(baseBuf)
    .composite([{ input: iconBuf, left: 0, top: 0 }])
    .png()
    .toFile(outPath);
}

await buildCauldronButtonVariant({ ready: true }, join(OUT, "cauldron_btn.png"));
await buildCauldronButtonVariant({ ready: true, hover: true }, join(OUT, "cauldron_btn_hover.png"));
await buildCauldronButtonVariant({ ready: true, pressed: true }, join(OUT, "cauldron_btn_pressed.png"));
await buildCauldronButtonVariant({ ready: false }, join(OUT, "cauldron_btn_cd.png"));

// Компактная кованая полоска перезарядки котла (под кнопкой).
function cauldronCdBackSvg() {
  const w = CAULDRON_CD_W * SS;
  const h = CAULDRON_CD_H * SS;
  const r = h / 2;
  const ink = 2.0 * SS;
  const rim = 1.6 * SS;
  const innerInset = ink + rim;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}">
    <defs>
      <linearGradient id="cb_iron" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#606773"/>
        <stop offset="0.45" stop-color="#3c414b"/>
        <stop offset="1" stop-color="#272a31"/>
      </linearGradient>
      <linearGradient id="cb_trough" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#191311"/>
        <stop offset="0.55" stop-color="#2b201c"/>
        <stop offset="1" stop-color="#362823"/>
      </linearGradient>
    </defs>
    <rect x="0" y="0" width="${w}" height="${h}" rx="${r}" fill="#1b120e"/>
    <rect x="${ink}" y="${ink}" width="${w - 2 * ink}" height="${h - 2 * ink}" rx="${r - ink}" fill="url(#cb_iron)"/>
    <rect x="${innerInset}" y="${innerInset}" width="${w - 2 * innerInset}" height="${h - 2 * innerInset}" rx="${Math.max(1, r - innerInset)}" fill="url(#cb_trough)"/>
  </svg>`;
}

function cauldronCdFillSvg() {
  const w = CAULDRON_CD_W * SS;
  const h = CAULDRON_CD_H * SS;
  const inset = 3.6 * SS;
  const iw = w - 2 * inset;
  const ih = h - 2 * inset;
  const ir = ih / 2;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}">
    <defs>
      <linearGradient id="cf" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#a8e6ff"/>
        <stop offset="0.55" stop-color="#58b8eb"/>
        <stop offset="1" stop-color="#2f7cb3"/>
      </linearGradient>
      <clipPath id="cf_clip">
        <rect x="${inset}" y="${inset}" width="${iw}" height="${ih}" rx="${ir}"/>
      </clipPath>
    </defs>
    <g clip-path="url(#cf_clip)">
      <rect x="${inset}" y="${inset}" width="${iw}" height="${ih}" fill="url(#cf)"/>
      <rect x="${inset}" y="${inset + 0.8 * SS}" width="${iw}" height="${3.2 * SS}" fill="#ffffff" fill-opacity="0.55"/>
    </g>
  </svg>`;
}

await svgToPng(cauldronCdBackSvg(), CAULDRON_CD_W, CAULDRON_CD_H, join(OUT, "cauldron_cd_back.png"));
await svgToPng(cauldronCdFillSvg(), CAULDRON_CD_W, CAULDRON_CD_H, join(OUT, "cauldron_cd_fill.png"));

console.log("Generated UI bar assets in", OUT);
