// Анимация кипения воды в чугунке и многослойного пара для «Трёх поросят»
// (стиль яркого 2D-мультфильма с чётким контуром #161211 и светлой водой-кипятком,
// как в art/three-pigs/concepts/concept-1-cartoon-2d.jpg и cauldron_boiling_cutout.png).
//
// Генерирует:
// - games/three-pigs/images/cauldron_boiling.png  — чистая база чугунка с водой внутри обода (без застывших пузырьков)
// - games/three-pigs/images/cauldron_boil.png     — 24-кадровый бесшовный лист кипения (перекатывающаяся пена, сочные лопающиеся пузыри, брызги, взлетающие пузырьки)
// - games/three-pigs/images/cauldron_fill.png     — 48-кадровый лист постепенного набора воды в чугунке за время перезарядки (подъём зеркала воды, рябь и прогрев до лёгкого закипания)
// - games/three-pigs/images/cauldron_steam.png    — 24-кадровый бесшовный лист волнистых полупрозрачных струй пара над котлом
// - games/three-pigs/images/steam_puff.png        — 16-кадровый анимированный цикл завивающегося и тающего клуба пара
//
// Запуск из корня репозитория: node tools/art/three-pigs-cauldron-fx.mjs

import { mkdir } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import sharp from "./node_modules/sharp/lib/index.js";

const HERE = dirname(fileURLToPath(import.meta.url));
const OUT = resolve(HERE, "../../games/three-pigs/images");
const CAULDRON_ART = resolve(HERE, "../../art/three-pigs/cauldron");

const INK = "#161211";
const TAU = Math.PI * 2;

// Координаты окна кипения внутри исходника cauldron_empty_cutout.png (760×635)
const BOIL_CROP = { x: 428, y: 64, w: 304, h: 204 };
const BOIL_FRAME_W = 228;
const BOIL_FRAME_H = 153;
const BOIL_COLS = 6;
const BOIL_ROWS = 4;
const BOIL_FRAMES = BOIL_COLS * BOIL_ROWS;

const FILL_COLS = 8;
const FILL_ROWS = 6;
const FILL_FRAMES = FILL_COLS * FILL_ROWS;

const STEAM_FRAME_W = 220;
const STEAM_FRAME_H = 280;
const STEAM_COLS = 6;
const STEAM_ROWS = 4;
const STEAM_FRAMES = STEAM_COLS * STEAM_ROWS;

const PUFF_FRAME = 128;
const PUFF_COLS = 4;
const PUFF_ROWS = 4;
const PUFF_FRAMES = PUFF_COLS * PUFF_ROWS;

function clamp(v, lo, hi) {
  return Math.max(lo, Math.min(hi, v));
}

function lerp(a, b, t) {
  return a + (b - a) * t;
}

function smoothstep(e0, e1, x) {
  const t = clamp((x - e0) / (e1 - e0), 0, 1);
  return t * t * (3 - 2 * t);
}

function easeOutQuad(t) {
  const u = clamp(t, 0, 1);
  return 1 - (1 - u) * (1 - u);
}

function easeOutCubic(t) {
  const u = clamp(t, 0, 1);
  return 1 - Math.pow(1 - u, 3);
}

function f(n) {
  return Number(n.toFixed(2));
}

function wrapPhase(phase, start) {
  let d = phase - start;
  while (d < 0) d += 1;
  while (d >= 1) d -= 1;
  return d;
}

/**
 * Извлекает точную линию переднего внутреннего обода чугунка и маску переднего плана
 * (передний край обода + левая ветвь дужки) прямо из cauldron_empty_cutout.png и cauldron_boiling_cutout.png.
 */
async function extractRimMask() {
  const empty = await sharp(join(CAULDRON_ART, "cauldron_empty_cutout.png"))
    .ensureAlpha()
    .raw()
    .toBuffer({ resolveWithObject: true });
  const boiling = await sharp(join(CAULDRON_ART, "cauldron_boiling_cutout.png"))
    .ensureAlpha()
    .raw()
    .toBuffer({ resolveWithObject: true });

  const W = empty.info.width;
  const H = empty.info.height;
  const BW = boiling.info.width;

  const rawBot = new Float64Array(W).fill(-1);
  for (let x = 447; x <= 713; x++) {
    if (x >= BW) continue;
    for (let y = 260; y >= 185; y--) {
      const ib = (y * BW + x) * 4;
      const luma = 0.299 * boiling.data[ib] + 0.587 * boiling.data[ib + 1] + 0.114 * boiling.data[ib + 2];
      if (boiling.data[ib + 3] > 200 && luma > 160) {
        rawBot[x] = y;
        break;
      }
    }
  }

  const frontLipY = new Float64Array(W).fill(220);
  for (let x = 0; x < W; x++) {
    let sum = 0;
    let wsum = 0;
    for (let dx = -4; dx <= 4; dx++) {
      const xx = x + dx;
      if (xx >= 449 && xx <= 711 && rawBot[xx] > 0) {
        const weight = 1 / (1 + dx * dx * 0.35);
        sum += rawBot[xx] * weight;
        wsum += weight;
      }
    }
    if (wsum > 0) {
      frontLipY[x] = sum / wsum;
    } else {
      const nx = clamp((x - 580) / 135, -1, 1);
      frontLipY[x] = 220 + 32 * Math.sqrt(Math.max(0, 1 - nx * nx));
    }
  }

  const boilMask = new Float32Array(W * H);
  const cavityMask = new Float32Array(W * H);
  for (let y = 0; y < H; y++) {
    for (let x = 0; x < W; x++) {
      let vis = 1.0;

      const lip = frontLipY[x];
      if (y > lip - 0.5) {
        vis *= 1 - smoothstep(lip - 0.5, lip + 1.4, y);
      }

      if ((x < 449 || x > 712) && y > 205) {
        const ie = (y * W + x) * 4;
        const ea = empty.data[ie + 3] / 255;
        vis *= 1 - smoothstep(0.25, 0.75, ea);
      }

      if (x < 466 && y >= 130 && y <= 245) {
        const ie = (y * W + x) * 4;
        const ea = empty.data[ie + 3] / 255;
        if (x < 454 || (x < 462 && y < 212)) {
          vis *= 1 - smoothstep(0.2, 0.75, ea);
        }
      }

      if (y < 145) {
        const ie = (y * W + x) * 4;
        const ea = empty.data[ie + 3] / 255;
        vis *= 1 - smoothstep(0.25, 0.8, ea);
      }

      const idx = y * W + x;
      boilMask[idx] = clamp(vis, 0, 1);

      // Точная маска тёмной внутренней чаши чугунка (для плавного подъёма воды внутри стенок котла):
      // ограничена спереди линией frontLipY, сзади — внутренним краем заднего обода эллипса (cx=580, cy=225, rx=132, ry=27)
      let cav = boilMask[idx];
      const nx = (x - 580) / 132.5;
      if (Math.abs(nx) >= 1.0) {
        cav = 0;
      } else {
        const backInnerY = 225 - 27.5 * Math.sqrt(Math.max(0, 1 - nx * nx));
        cav *= smoothstep(backInnerY - 1.2, backInnerY + 1.2, y);
        cav *= 1 - smoothstep(0.96, 1.0, Math.abs(nx));
      }
      cavityMask[idx] = clamp(cav, 0, 1);
    }
  }

  return { empty, W, H, boilMask, cavityMask };
}

/**
 * Создаёт чистую базу cauldron_boiling.png: чугунок из cauldron_empty_cutout.png
 * со спокойным светло-голубым зеркалом горячей воды внутри горловины (без застывших пузырьков).
 */
async function buildCleanBoilingBase(rim) {
  const { empty, W, H, boilMask } = rim;

  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}">
    <defs>
      <radialGradient id="water_base" cx="48%" cy="44%" r="58%">
        <stop offset="0" stop-color="#f2fbff"/>
        <stop offset="0.48" stop-color="#cef0fc"/>
        <stop offset="0.82" stop-color="#9ad5f2"/>
        <stop offset="1" stop-color="#76bde2"/>
      </radialGradient>
    </defs>
    <ellipse cx="580" cy="222" rx="134" ry="34" fill="url(#water_base)"/>
    <ellipse cx="580" cy="216" rx="112" ry="18" fill="#ffffff" fill-opacity="0.34"/>
  </svg>`;

  const waterBuf = await sharp(Buffer.from(svg)).ensureAlpha().raw().toBuffer();
  const composed = Buffer.from(empty.data);

  for (let y = 180; y < 262; y++) {
    for (let x = 445; x < 716; x++) {
      const idx = y * W + x;
      const i = idx * 4;
      const wa = (waterBuf[i + 3] / 255) * boilMask[idx];
      const nx = clamp((x - 580) / 133, -1, 1);
      const backRimY = 221 - 24 * Math.sqrt(Math.max(0, 1 - nx * nx));
      const inBack = smoothstep(backRimY - 1.5, backRimY + 2.0, y);
      const alpha = wa * inBack;
      if (alpha > 0.004) {
        composed[i] = Math.round(lerp(composed[i], waterBuf[i], alpha));
        composed[i + 1] = Math.round(lerp(composed[i + 1], waterBuf[i + 1], alpha));
        composed[i + 2] = Math.round(lerp(composed[i + 2], waterBuf[i + 2], alpha));
        composed[i + 3] = Math.max(composed[i + 3], Math.round(alpha * 255));
      }
    }
  }

  await sharp(composed, { raw: { width: W, height: H, channels: 4 } })
    .resize(448, 375, { kernel: "lanczos3" })
    .png()
    .toFile(join(OUT, "cauldron_boiling.png"));

  console.log("Updated clean base", join(OUT, "cauldron_boiling.png"), "448x375");
}

// =============================================================================
// 1. АНИМАЦИЯ КИПЕНИЯ В КОТЛЕ (cauldron_boil.png — 24 бесшовных кадра)
// =============================================================================

// Неравномерная живая гряда пены по заднему краю (разные размеры и сильный вертикальный перекат,
// чтобы силуэт заметно «дышал» и бурлил даже в обычном масштабе игры)
const BACK_MOUNDS = [
  { x: 463, baseY: 215, rx: 17, ry: 13, amp: 4.5, freq: 1, ph: 0.3 },
  { x: 486, baseY: 204, rx: 27, ry: 21, amp: 8.5, freq: 1, ph: 1.6 },
  { x: 516, baseY: 199, rx: 21, ry: 16, amp: 7.0, freq: 2, ph: 3.1 },
  { x: 545, baseY: 195, rx: 30, ry: 23, amp: 9.5, freq: 1, ph: 0.8 },
  { x: 579, baseY: 198, rx: 22, ry: 17, amp: 7.5, freq: 2, ph: 4.2 },
  { x: 612, baseY: 194, rx: 29, ry: 22, amp: 9.2, freq: 1, ph: 2.5 },
  { x: 645, baseY: 200, rx: 23, ry: 17, amp: 7.6, freq: 2, ph: 5.1 },
  { x: 674, baseY: 206, rx: 25, ry: 18, amp: 7.2, freq: 1, ph: 1.2 },
  { x: 699, baseY: 217, rx: 17, ry: 13, amp: 4.4, freq: 1, ph: 3.9 },
];

// Асимметричные живые группы пены у переднего обода (две-три разноразмерные грозди с открытой водой посередине,
// без ровной «кружевной» цепочки — точно по почерку cauldron_boiling_cutout.png)
const FRONT_CLUSTERS = [
  // Левая гроздь (крупный горб + малый боковой)
  {
    parts: [
      { dx: -17, dy: 4, r: 10.5 },
      { dx: 0,   dy: -2, r: 17.5 },
      { dx: 18,  dy: 5, r: 11.5 },
    ],
    x: 498, y: 238, amp: 4.2, ph: 0.5,
  },
  // Правая гроздь (два сцепленных бугорка)
  {
    parts: [
      { dx: -14, dy: 4, r: 11.0 },
      { dx: 4,   dy: -1, r: 15.5 },
      { dx: 20,  dy: 3, r: 11.5 },
    ],
    x: 654, y: 236, amp: 4.0, ph: 2.8,
  },
  // Небольшой блуждающий клочок пены ближе к центру-праву
  {
    parts: [
      { dx: -8, dy: 3, r: 9.5 },
      { dx: 7,  dy: -1, r: 12.0 },
    ],
    x: 590, y: 243, amp: 3.4, ph: 4.9,
  },
];

// 8 крупных, хорошо читаемых пузырей-куполов на поверхности кипятка (надуваются, вытягиваются, лопаются)
const SURFACE_BLISTERS = [
  { x: 500, y: 210, maxR: 23.0, start: 0.00, dur: 0.44, depth: 0, burstSeed: 1.1 },
  { x: 576, y: 205, maxR: 26.5, start: 0.16, dur: 0.46, depth: 0, burstSeed: 2.4 },
  { x: 646, y: 209, maxR: 22.0, start: 0.30, dur: 0.42, depth: 0, burstSeed: 3.7 },
  { x: 534, y: 220, maxR: 21.5, start: 0.42, dur: 0.44, depth: 1, burstSeed: 4.9 },
  { x: 618, y: 216, maxR: 24.5, start: 0.54, dur: 0.46, depth: 1, burstSeed: 0.6 },
  { x: 476, y: 221, maxR: 16.5, start: 0.66, dur: 0.40, depth: 1, burstSeed: 5.4 },
  { x: 678, y: 219, maxR: 17.5, start: 0.76, dur: 0.42, depth: 1, burstSeed: 1.9 },
  { x: 562, y: 230, maxR: 20.0, start: 0.86, dur: 0.42, depth: 2, burstSeed: 3.2 },
];

// 8 взлетающих и лопающихся в просвете дужки пузырьков (с запасом до верхнего края BOIL_CROP.y=64)
const RISING_BUBBLES = [
  { x0: 510, y0: 192, rise: 78, r: 12.2, sway: 9.5, drift: -4, start: 0.03, dur: 0.50 },
  { x0: 568, y0: 186, rise: 84, r: 9.8,  sway: 11,  drift: 6,  start: 0.17, dur: 0.56 },
  { x0: 628, y0: 192, rise: 80, r: 12.8, sway: 8.5, drift: 4,  start: 0.29, dur: 0.52 },
  { x0: 540, y0: 190, rise: 68, r: 8.6,  sway: 7.5, drift: -3, start: 0.43, dur: 0.46 },
  { x0: 598, y0: 188, rise: 82, r: 11.4, sway: 10,  drift: 4,  start: 0.55, dur: 0.54 },
  { x0: 492, y0: 198, rise: 62, r: 9.0,  sway: 6.5, drift: 5,  start: 0.67, dur: 0.44 },
  { x0: 652, y0: 197, rise: 66, r: 9.4,  sway: 7.0, drift: -5, start: 0.79, dur: 0.46 },
  { x0: 556, y0: 189, rise: 76, r: 11.5, sway: 8.5, drift: 3,  start: 0.91, dur: 0.48 },
];

function renderBlisterSvg(b, phase) {
  const dt = wrapPhase(phase, b.start);
  if (dt >= b.dur) return { ripple: "", body: "", pop: "" };
  const u = dt / b.dur;

  const cx = b.x;
  const cy = b.y;

  // 1. Надувание и натяжение пузыря перед хлопком (u: 0.00 -> 0.64)
  if (u < 0.64) {
    const g = u / 0.64;
    const grow = easeOutQuad(Math.min(1, g * 1.38));
    const tension = smoothstep(0.52, 1.0, g);
    const rx = b.maxR * grow * (1.08 - 0.14 * tension);
    const ry = b.maxR * grow * (0.64 + 0.44 * tension);
    const topY = cy - ry * 0.44;

    if (rx < 2.2) return { ripple: "", body: "", pop: "" };

    const ripple = `<ellipse cx="${f(cx)}" cy="${f(cy + 2.5)}" rx="${f(rx * 1.18)}" ry="${f(rx * 0.30)}" fill="#82c4e6" fill-opacity="${f(0.36 * grow)}"/>`;

    const hlX = cx - rx * 0.28;
    const hlY = topY - ry * 0.26;
    const hlRx = Math.max(2.2, rx * 0.36);
    const hlRy = Math.max(1.5, ry * 0.25);

    const body = `
      <g>
        <ellipse cx="${f(cx)}" cy="${f(topY)}" rx="${f(rx)}" ry="${f(ry)}"
          fill="url(#blister_grad)" stroke="${INK}" stroke-width="4.2"/>
        <path d="M ${f(cx - rx * 0.72)},${f(topY + ry * 0.18)}
                 A ${f(rx * 0.78)},${f(ry * 0.72)} 0 0 0 ${f(cx + rx * 0.78)},${f(topY + ry * 0.06)}"
          fill="none" stroke="#80c4e8" stroke-width="${f(Math.max(2.4, rx * 0.22))}" stroke-linecap="round" stroke-opacity="0.76"/>
        <ellipse cx="${f(hlX)}" cy="${f(hlY)}" rx="${f(hlRx)}" ry="${f(hlRy)}"
          transform="rotate(-24 ${f(hlX)} ${f(hlY)})"
          fill="#ffffff" fill-opacity="0.98"/>
        <circle cx="${f(cx + rx * 0.28)}" cy="${f(topY - ry * 0.30)}" r="${f(Math.max(1.3, rx * 0.11))}"
          fill="#ffffff" fill-opacity="0.90"/>
      </g>`;
    return { ripple, body, pop: "" };
  }

  // 2. Лопание пузыря (u: 0.64 -> 1.00): расходящееся кольцо + разорванная корона + капли-брызги
  const p = (u - 0.64) / 0.36;
  const ringR = b.maxR * (0.95 + 1.02 * easeOutQuad(p));
  const ringOp = (1 - p) * 0.94;

  const ripple = `
    <ellipse cx="${f(cx)}" cy="${f(cy + 1)}" rx="${f(ringR)}" ry="${f(ringR * 0.28)}"
      fill="none" stroke="#ffffff" stroke-width="${f(lerp(4.8, 1.6, p))}" stroke-opacity="${f(ringOp)}"/>
    <ellipse cx="${f(cx)}" cy="${f(cy + 2.5)}" rx="${f(ringR * 0.72)}" ry="${f(ringR * 0.20)}"
      fill="none" stroke="#76bfe4" stroke-width="${f(lerp(2.8, 1.0, p))}" stroke-opacity="${f(ringOp * 0.78)}"/>
  `;

  let pop = "";
  if (p < 0.45) {
    const cp = p / 0.45;
    const cr = b.maxR * (1.02 + 0.44 * cp);
    const cOp = 1 - smoothstep(0.32, 1.0, cp);
    const arcs = [
      [-156, -110],
      [-84, -44],
      [-22, 10],
    ];
    for (const [a0, a1] of arcs) {
      const r0 = (a0 * Math.PI) / 180;
      const r1 = (a1 * Math.PI) / 180;
      const x1 = cx + Math.cos(r0) * cr;
      const y1 = cy - 7 + Math.sin(r0) * cr * 0.78;
      const x2 = cx + Math.cos(r1) * cr;
      const y2 = cy - 7 + Math.sin(r1) * cr * 0.78;
      pop += `<path d="M ${f(x1)},${f(y1)} A ${f(cr)},${f(cr * 0.78)} 0 0 1 ${f(x2)},${f(y2)}"
        fill="none" stroke="${INK}" stroke-width="${f(lerp(4.0, 1.8, cp))}" stroke-linecap="round" stroke-opacity="${f(cOp)}"/>`;
    }
  }

  // 4 разноразмерные капли-брызги вылетают по дуге
  const drops = [
    { ang: -2.42, spd: 1.55, sz: 4.5 },
    { ang: -1.85, spd: 1.92, sz: 3.6 },
    { ang: -1.26, spd: 1.78, sz: 4.1 },
    { ang: -0.68, spd: 1.48, sz: 3.3 },
  ];
  for (let k = 0; k < drops.length; k++) {
    const d = drops[k];
    const ang = d.ang + Math.sin(b.burstSeed + k * 2.1) * 0.14;
    const speed = b.maxR * d.spd;
    const dx = Math.cos(ang) * speed * easeOutQuad(p);
    const dy = Math.sin(ang) * speed * 1.18 * easeOutQuad(p) + 28 * p * p;
    const dr = lerp(d.sz, 1.5, p) * (b.maxR / 21);
    const dOp = 1 - smoothstep(0.56, 1.0, p);
    if (dOp > 0.04 && dr > 0.9) {
      pop += `<circle cx="${f(cx + dx)}" cy="${f(cy - 9 + dy)}" r="${f(dr)}"
        fill="#eaf8ff" stroke="${INK}" stroke-width="${f(Math.max(1.9, dr * 0.62))}" opacity="${f(dOp)}"/>`;
    }
  }

  return { ripple, body: "", pop };
}

function renderRisingBubbleSvg(rb, phase) {
  const dt = wrapPhase(phase, rb.start);
  if (dt >= rb.dur) return "";
  const u = dt / rb.dur;

  const popAt = 0.78;
  const flyU = Math.min(1, u / popAt);
  const easedFly = easeOutCubic(flyU);

  const bx = rb.x0 + rb.drift * flyU + Math.sin(flyU * TAU * 1.2 + rb.start * 10) * rb.sway * Math.sin(flyU * Math.PI);
  const by = rb.y0 - rb.rise * easedFly;

  if (u < popAt) {
    const born = smoothstep(0.0, 0.14, flyU);
    const wobble = Math.sin(flyU * TAU * 2.4);
    const rx = rb.r * born * (1 + 0.12 * wobble);
    const ry = rb.r * born * (1 - 0.11 * wobble);
    if (rx < 1.8) return "";

    const hlX = bx - rx * 0.30;
    const hlY = by - ry * 0.28;
    return `
      <g>
        <ellipse cx="${f(bx)}" cy="${f(by)}" rx="${f(rx)}" ry="${f(ry)}"
          fill="url(#air_bubble_grad)" stroke="${INK}" stroke-width="3.6"/>
        <ellipse cx="${f(hlX)}" cy="${f(hlY)}" rx="${f(Math.max(1.6, rx * 0.36))}" ry="${f(Math.max(1.2, ry * 0.25))}"
          transform="rotate(-28 ${f(hlX)} ${f(hlY)})"
          fill="#ffffff" fill-opacity="0.98"/>
      </g>`;
  }

  // Мультяшный хлопок пузырька: 3 неровные разорванные дуги кольца + 3 живые капельки (без «снежинки»)
  const p = (u - popAt) / (1 - popAt);
  const pr = rb.r * (1.05 + 0.72 * easeOutQuad(p));
  const op = 1 - smoothstep(0.28, 1.0, p);
  if (op <= 0.03) return "";

  const rotOff = rb.start * 5.1;
  const burstArcs = [
    [0.2, 1.1],
    [2.1, 3.0],
    [4.2, 5.2],
  ];
  let out = `<g opacity="${f(op)}">`;
  for (const [a0, a1] of burstArcs) {
    const r0 = a0 + rotOff;
    const r1 = a1 + rotOff;
    out += `<path d="M ${f(bx + Math.cos(r0) * pr)},${f(by + Math.sin(r0) * pr)}
                     A ${f(pr)},${f(pr)} 0 0 1 ${f(bx + Math.cos(r1) * pr)},${f(by + Math.sin(r1) * pr)}"
      fill="none" stroke="${INK}" stroke-width="${f(lerp(3.2, 1.5, p))}" stroke-linecap="round"/>`;
  }
  const sprayAngles = [rotOff - 0.4, rotOff + 1.65, rotOff + 3.6];
  const spraySizes = [3.0, 2.3, 2.7];
  for (let k = 0; k < sprayAngles.length; k++) {
    const a = sprayAngles[k];
    const dist = pr * (1.28 + 0.35 * p);
    const dr = lerp(spraySizes[k], 1.1, p);
    out += `<circle cx="${f(bx + Math.cos(a) * dist)}" cy="${f(by + Math.sin(a) * dist + 4 * p * p)}"
      r="${f(dr)}" fill="#eaf8ff" stroke="${INK}" stroke-width="1.6"/>`;
  }
  out += `</g>`;
  return out;
}

function renderBoilFrameSvg(frameIndex) {
  const phase = frameIndex / BOIL_FRAMES;
  const theta = phase * TAU;

  const waveShift = Math.sin(theta) * 2.5 + Math.cos(2 * theta + 0.8) * 1.2;

  // Задняя гряда кипящей пены (единый контур + объёмная светло-голубая тень)
  let backInk = "";
  let backFill = "";
  let backShade = "";
  for (const m of BACK_MOUNDS) {
    const dy = Math.sin(theta * m.freq + m.ph) * m.amp + Math.cos(theta * 2 + m.ph * 1.7) * (m.amp * 0.32);
    const sx = 1 + Math.cos(theta * m.freq + m.ph) * 0.10;
    const sy = 1 - Math.cos(theta * m.freq + m.ph) * 0.08;
    const cy = m.baseY + dy;
    const rx = m.rx * sx;
    const ry = m.ry * sy;
    backInk += `<ellipse cx="${f(m.x)}" cy="${f(cy)}" rx="${f(rx + 4.2)}" ry="${f(ry + 4.2)}" fill="${INK}"/>`;
    backFill += `<ellipse cx="${f(m.x)}" cy="${f(cy)}" rx="${f(rx)}" ry="${f(ry)}" fill="#ffffff"/>`;
    backShade += `<ellipse cx="${f(m.x + 2)}" cy="${f(cy + ry * 0.45)}" rx="${f(rx * 0.94)}" ry="${f(ry * 0.62)}" fill="#c5eafb"/>`;
  }

  // Переливающиеся световые пятна и рябь на воде
  let ripplesSvg = "";
  for (let i = 0; i < 4; i++) {
    const rx = 26 + i * 16 + Math.sin(theta + i * 1.7) * 7;
    const ry = 4.8 + i * 2.0 + Math.cos(theta + i * 1.3) * 1.2;
    const cx = 515 + i * 44 + Math.sin(theta + i * 2.1) * 14;
    const cy = 224 + (i % 2) * 8 + Math.cos(theta * 2 + i) * 2.2;
    ripplesSvg += `<ellipse cx="${f(cx)}" cy="${f(cy)}" rx="${f(rx)}" ry="${f(ry)}" fill="#ffffff" fill-opacity="0.50"/>`;
  }

  // Пузыри-купола по слоям глубины
  const blisterLayers = [[], [], []];
  let allRipples = "";
  let allPops = "";
  for (const b of SURFACE_BLISTERS) {
    const res = renderBlisterSvg(b, phase);
    if (res.ripple) allRipples += res.ripple;
    if (res.body) blisterLayers[b.depth].push(res.body);
    if (res.pop) allPops += res.pop;
  }

  // Асимметричные передние грозди пены: мягкая пена + открытые верхние С-дуги контура (без заплаток по воде)
  let frontClustersSvg = "";
  for (const cl of FRONT_CLUSTERS) {
    const dy = Math.sin(theta + cl.ph) * cl.amp + Math.cos(2 * theta + cl.ph) * (cl.amp * 0.35);
    const pulse = 0.93 + 0.11 * Math.sin(theta + cl.ph + 0.9);
    let clFill = "";
    let clArcs = "";
    for (const p of cl.parts) {
      const px = cl.x + p.dx;
      const py = cl.y + p.dy + dy;
      const r = p.r * pulse;
      const rx = r * 1.08;
      const ry = r * 0.78;
      clFill += `<ellipse cx="${f(px)}" cy="${f(py + 3)}" rx="${f(rx)}" ry="${f(ry)}" fill="#effaff"/>`;
      clFill += `<ellipse cx="${f(px - r * 0.16)}" cy="${f(py - r * 0.06)}" rx="${f(r * 0.68)}" ry="${f(r * 0.44)}" fill="#ffffff"/>`;
      // Открытая верхняя дуга от -162° до -18° — классический штрих мультяшной пены
      const a0 = (-162 * Math.PI) / 180;
      const a1 = (-18 * Math.PI) / 180;
      const x1 = px + Math.cos(a0) * rx;
      const y1 = py + 2.5 + Math.sin(a0) * ry;
      const x2 = px + Math.cos(a1) * rx;
      const y2 = py + 2.5 + Math.sin(a1) * ry;
      clArcs += `<path d="M ${f(x1)},${f(y1)} A ${f(rx)},${f(ry)} 0 0 1 ${f(x2)},${f(y2)}"
        fill="none" stroke="${INK}" stroke-width="3.6" stroke-linecap="round"/>`;
    }
    frontClustersSvg += `<g>${clFill}${clArcs}</g>`;
  }

  // Взлетающие и лопающиеся в воздухе пузырьки
  let airBubbles = "";
  for (const rb of RISING_BUBBLES) {
    airBubbles += renderRisingBubbleSvg(rb, phase);
  }

  const SS = 2;
  const svgW = BOIL_CROP.w * SS;
  const svgH = BOIL_CROP.h * SS;

  return `<svg xmlns="http://www.w3.org/2000/svg" width="${svgW}" height="${svgH}">
    <defs>
      <radialGradient id="water_surface" cx="48%" cy="42%" r="58%">
        <stop offset="0" stop-color="#f5fcff"/>
        <stop offset="0.45" stop-color="#cef0fc"/>
        <stop offset="0.80" stop-color="#98d5f2"/>
        <stop offset="1" stop-color="#76bde2"/>
      </radialGradient>
      <radialGradient id="blister_grad" cx="36%" cy="30%" r="68%">
        <stop offset="0" stop-color="#ffffff"/>
        <stop offset="0.50" stop-color="#dcf4ff"/>
        <stop offset="0.84" stop-color="#a5daf6"/>
        <stop offset="1" stop-color="#82c5ea"/>
      </radialGradient>
      <radialGradient id="air_bubble_grad" cx="34%" cy="28%" r="70%">
        <stop offset="0" stop-color="#ffffff"/>
        <stop offset="0.52" stop-color="#d5f2ff"/>
        <stop offset="1" stop-color="#94d3f2"/>
      </radialGradient>
    </defs>
    <g transform="scale(${SS}) translate(${-BOIL_CROP.x},${-BOIL_CROP.y})">
      ${backInk}
      <ellipse cx="580" cy="${f(223 + waveShift * 0.4)}" rx="135" ry="34" fill="url(#water_surface)"/>
      ${backFill}
      ${backShade}

      <ellipse cx="580" cy="${f(227 + waveShift * 0.5)}" rx="126" ry="26" fill="url(#water_surface)" fill-opacity="0.88"/>
      ${ripplesSvg}
      ${allRipples}

      ${blisterLayers[0].join("")}
      ${blisterLayers[1].join("")}

      ${frontClustersSvg}

      ${blisterLayers[2].join("")}

      ${allPops}
      ${airBubbles}
    </g>
  </svg>`;
}

async function composeGridSheet({ frames, cols, rows, frameW, frameH, outName, renderFrame }) {
  const sheetW = frameW * cols;
  const sheetH = frameH * rows;
  const composites = [];

  for (let i = 0; i < frames; i++) {
    const framePng = await renderFrame(i);
    composites.push({
      input: framePng,
      left: (i % cols) * frameW,
      top: Math.floor(i / cols) * frameH,
    });
  }

  const outPath = join(OUT, outName);
  await sharp({
    create: {
      width: sheetW,
      height: sheetH,
      channels: 4,
      background: { r: 0, g: 0, b: 0, alpha: 0 },
    },
  })
    .composite(composites)
    .png()
    .toFile(outPath);

  console.log("Generated", outPath, `${sheetW}x${sheetH} (${frames} frames)`);
}

async function buildBoilingSheet(rim) {
  const { W, boilMask } = rim;
  await composeGridSheet({
    frames: BOIL_FRAMES,
    cols: BOIL_COLS,
    rows: BOIL_ROWS,
    frameW: BOIL_FRAME_W,
    frameH: BOIL_FRAME_H,
    outName: "cauldron_boil.png",
    renderFrame: async (i) => {
      const svg = renderBoilFrameSvg(i);
      const raw = await sharp(Buffer.from(svg))
        .resize(BOIL_CROP.w, BOIL_CROP.h, { kernel: "lanczos3" })
        .ensureAlpha()
        .raw()
        .toBuffer();

      for (let ly = 0; ly < BOIL_CROP.h; ly++) {
        const sy = BOIL_CROP.y + ly;
        for (let lx = 0; lx < BOIL_CROP.w; lx++) {
          const sx = BOIL_CROP.x + lx;
          const vis = boilMask[sy * W + sx];
          if (vis < 0.999) {
            const p = (ly * BOIL_CROP.w + lx) * 4;
            raw[p + 3] = Math.round(raw[p + 3] * vis);
          }
        }
      }

      return sharp(raw, {
        raw: { width: BOIL_CROP.w, height: BOIL_CROP.h, channels: 4 },
      })
        .resize(BOIL_FRAME_W, BOIL_FRAME_H, { kernel: "lanczos3" })
        .png()
        .toBuffer();
    },
  });
}

// =============================================================================
// 1б. ПОСТЕПЕННЫЙ НАБОР ВОДЫ ВО ВРЕМЯ ПЕРЕЗАРЯДКИ (cauldron_fill.png — 48 кадров)
// =============================================================================

function lerpHex(c0, c1, t) {
  const u = clamp(t, 0, 1);
  const r = Math.round(lerp(c0[0], c1[0], u));
  const g = Math.round(lerp(c0[1], c1[1], u));
  const b = Math.round(lerp(c0[2], c1[2], u));
  return `rgb(${r},${g},${b})`;
}

// Небольшие пузырьки предзакипания на последних 30% набора воды (когда котёл уже почти полон и прогревается)
const SIMMER_BLISTERS = [
  { x: 522, yOff: -4, maxR: 11.5, start: 0.68, dur: 0.16 },
  { x: 604, yOff: -6, maxR: 13.0, start: 0.73, dur: 0.17 },
  { x: 558, yOff: 2,  maxR: 12.5, start: 0.78, dur: 0.16 },
  { x: 642, yOff: -2, maxR: 11.0, start: 0.82, dur: 0.16 },
  { x: 500, yOff: 1,  maxR: 10.5, start: 0.86, dur: 0.15 },
  { x: 584, yOff: -5, maxR: 14.5, start: 0.89, dur: 0.15 },
];

function renderFillWaterSvg(u, sloshTheta, waterCy, waterRx, waterRy) {
  const heat = smoothstep(0.45, 1.0, u);
  const colCore = lerpHex([204, 240, 255], [245, 252, 255], heat);
  const colMid = lerpHex([132, 202, 238], [206, 240, 252], heat);
  const colDeep = lerpHex([84, 158, 206], [152, 213, 242], heat);
  const colEdge = lerpHex([58, 126, 178], [118, 189, 226], heat);

  const segs = 28;
  const topPts = [];
  for (let k = 0; k <= segs; k++) {
    const s = k / segs;
    const x = 580 + (s * 2 - 1) * waterRx;
    const nx = (x - 580) / waterRx;
    const arcY = waterCy - waterRy * Math.sqrt(Math.max(0, 1 - nx * nx));
    const wave =
      (Math.sin(s * Math.PI * 3.0 + sloshTheta) * 1.65 +
        Math.cos(s * Math.PI * 5.0 - sloshTheta * 1.4) * 0.75) *
      Math.sin(s * Math.PI);
    topPts.push([x, arcY + wave]);
  }

  let meniscusPath = `M ${f(topPts[0][0])},${f(topPts[0][1])}`;
  for (let i = 1; i < topPts.length; i++) {
    const prev = topPts[i - 1];
    const curr = topPts[i];
    meniscusPath += ` Q ${f(prev[0])},${f(prev[1])} ${f((prev[0] + curr[0]) * 0.5)},${f((prev[1] + curr[1]) * 0.5)}`;
  }
  const lastTop = topPts[topPts.length - 1];
  meniscusPath += ` L ${f(lastTop[0])},${f(lastTop[1])}`;
  const fillPath = `${meniscusPath} L ${f(lastTop[0])},268 L ${f(topPts[0][0])},268 Z`;

  let ripples = "";
  const rippleVis = smoothstep(0.08, 0.28, u);
  if (rippleVis > 0.02) {
    for (let r = 0; r < 3; r++) {
      const rp = (u * 3.8 + r / 3) % 1;
      const rRx = lerp(16, 78, rp);
      const rRy = rRx * 0.19;
      const rCx = 580 + Math.sin(r * 2.3 + sloshTheta * 0.4) * 34;
      const rCy = Math.min(249, waterCy + 3 + (r - 1) * 5);
      const rOp = Math.sin(rp * Math.PI) * 0.48 * rippleVis;
      ripples += `<ellipse cx="${f(rCx)}" cy="${f(rCy)}" rx="${f(rRx)}" ry="${f(rRy)}"
        fill="none" stroke="#ffffff" stroke-width="${f(lerp(3.2, 1.4, rp))}" stroke-opacity="${f(rOp)}"/>`;
    }
    const sheenX = 576 + Math.sin(sloshTheta * 0.7) * 18;
    const sheenY = Math.min(247, waterCy - 1);
    ripples += `<ellipse cx="${f(sheenX)}" cy="${f(sheenY)}" rx="${f(46 + 14 * u)}" ry="7.5"
      fill="#ffffff" fill-opacity="${f(0.32 * rippleVis)}"/>`;
  }

  const simmer = smoothstep(0.66, 1.0, u);
  const appearOp = smoothstep(0.0, 0.06, u);
  const meniscusInkOp = lerp(0.72, 0.92, smoothstep(0.0, 0.55, u)) * (1 - smoothstep(0.68, 0.92, u));
  const SS = 2;

  return `<svg xmlns="http://www.w3.org/2000/svg" width="${BOIL_CROP.w * SS}" height="${BOIL_CROP.h * SS}">
    <defs>
      <radialGradient id="fill_water" cx="48%" cy="42%" r="60%">
        <stop offset="0" stop-color="${colCore}"/>
        <stop offset="0.48" stop-color="${colMid}"/>
        <stop offset="0.82" stop-color="${colDeep}"/>
        <stop offset="1" stop-color="${colEdge}"/>
      </radialGradient>
    </defs>
    <g transform="scale(${SS}) translate(${-BOIL_CROP.x},${-BOIL_CROP.y})" opacity="${f(lerp(0.35, 1.0, appearOp))}">
      <path d="${fillPath}" fill="url(#fill_water)"/>
      ${ripples}
      <path d="${meniscusPath}" fill="none" stroke="#e9f9ff" stroke-width="4.2" stroke-linecap="round" stroke-opacity="${f(0.72 * (1 - simmer * 0.65))}" transform="translate(0,2.2)"/>
      <path d="${meniscusPath}" fill="none" stroke="${INK}" stroke-width="3.2" stroke-linecap="round" stroke-opacity="${f(meniscusInkOp)}"/>
    </g>
  </svg>`;
}

function renderFillSimmerParts(u, sloshTheta, waterCy) {
  const simmer = smoothstep(0.66, 1.0, u);
  if (simmer <= 0.02) return null;

  const foamVis = smoothstep(0.0, 0.35, simmer);
  let foamInk = "";
  let foamFill = "";
  let foamShade = "";
  for (let i = 0; i < BACK_MOUNDS.length; i++) {
    const m = BACK_MOUNDS[i];
    const scale = lerp(0.32, 0.94, simmer) * (0.86 + 0.14 * Math.sin(sloshTheta + m.ph));
    const rx = m.rx * scale;
    const ry = m.ry * 0.84 * scale;
    if (rx < 2.2) continue;
    const cy = lerp(waterCy - 8, m.baseY + 4, simmer) + Math.sin(sloshTheta + m.ph) * 3.0 * simmer;
    foamInk += `<ellipse cx="${f(m.x)}" cy="${f(cy)}" rx="${f(rx + 3.8)}" ry="${f(ry + 3.8)}" fill="${INK}" fill-opacity="${f(foamVis)}"/>`;
    foamFill += `<ellipse cx="${f(m.x)}" cy="${f(cy)}" rx="${f(rx)}" ry="${f(ry)}" fill="#ffffff" fill-opacity="${f(foamVis)}"/>`;
    foamShade += `<ellipse cx="${f(m.x + 1.5)}" cy="${f(cy + ry * 0.44)}" rx="${f(rx * 0.94)}" ry="${f(ry * 0.62)}" fill="#c5eafb" fill-opacity="${f(foamVis)}"/>`;
  }

  let simmerBubbles = "";
  for (const sb of SIMMER_BLISTERS) {
    if (u < sb.start || u >= sb.start + sb.dur) continue;
    const bu = (u - sb.start) / sb.dur;
    const by = waterCy + sb.yOff;
    if (bu < 0.70) {
      const g = easeOutQuad(bu / 0.70);
      const rx = sb.maxR * g;
      const ry = sb.maxR * g * 0.78;
      if (rx < 2.0) continue;
      simmerBubbles += `
        <g>
          <ellipse cx="${f(sb.x)}" cy="${f(by - ry * 0.35)}" rx="${f(rx)}" ry="${f(ry)}"
            fill="url(#fill_blister)" stroke="${INK}" stroke-width="3.4"/>
          <ellipse cx="${f(sb.x - rx * 0.28)}" cy="${f(by - ry * 0.58)}" rx="${f(Math.max(1.5, rx * 0.34))}" ry="${f(Math.max(1.1, ry * 0.24))}"
            transform="rotate(-24 ${f(sb.x - rx * 0.28)} ${f(by - ry * 0.58)})" fill="#ffffff" fill-opacity="0.96"/>
        </g>`;
    } else {
      const p = (bu - 0.70) / 0.30;
      const rr = sb.maxR * (0.9 + 0.9 * p);
      simmerBubbles += `<ellipse cx="${f(sb.x)}" cy="${f(by)}" rx="${f(rr)}" ry="${f(rr * 0.26)}"
        fill="none" stroke="#ffffff" stroke-width="${f(lerp(3.6, 1.3, p))}" stroke-opacity="${f(1 - p)}"/>`;
    }
  }

  const SS = 2;
  const wrap = (body) => `<svg xmlns="http://www.w3.org/2000/svg" width="${BOIL_CROP.w * SS}" height="${BOIL_CROP.h * SS}">
    <defs>
      <radialGradient id="fill_blister" cx="36%" cy="30%" r="68%">
        <stop offset="0" stop-color="#ffffff"/>
        <stop offset="0.55" stop-color="#dcf4ff"/>
        <stop offset="1" stop-color="#8ecceb"/>
      </radialGradient>
    </defs>
    <g transform="scale(${SS}) translate(${-BOIL_CROP.x},${-BOIL_CROP.y})">${body}</g>
  </svg>`;

  return {
    inkSvg: wrap(foamInk),
    foamSvg: wrap(`${foamFill}${foamShade}`),
    bubblesSvg: simmerBubbles ? wrap(simmerBubbles) : null,
  };
}

function blendOver(dst, src, mask, W) {
  for (let ly = 0; ly < BOIL_CROP.h; ly++) {
    const sy = BOIL_CROP.y + ly;
    for (let lx = 0; lx < BOIL_CROP.w; lx++) {
      const sx = BOIL_CROP.x + lx;
      const p = (ly * BOIL_CROP.w + lx) * 4;
      const sa = (src[p + 3] / 255) * mask[sy * W + sx];
      if (sa <= 0.001) continue;
      const da = dst[p + 3] / 255;
      const outA = sa + da * (1 - sa);
      if (outA <= 0.001) continue;
      dst[p] = Math.round((src[p] * sa + dst[p] * da * (1 - sa)) / outA);
      dst[p + 1] = Math.round((src[p + 1] * sa + dst[p + 1] * da * (1 - sa)) / outA);
      dst[p + 2] = Math.round((src[p + 2] * sa + dst[p + 2] * da * (1 - sa)) / outA);
      dst[p + 3] = Math.round(outA * 255);
    }
  }
}

async function rasterFillLayer(svg) {
  return sharp(Buffer.from(svg))
    .resize(BOIL_CROP.w, BOIL_CROP.h, { kernel: "lanczos3" })
    .ensureAlpha()
    .raw()
    .toBuffer();
}

async function buildFillSheet(rim) {
  const { W, boilMask, cavityMask } = rim;
  await composeGridSheet({
    frames: FILL_FRAMES,
    cols: FILL_COLS,
    rows: FILL_ROWS,
    frameW: BOIL_FRAME_W,
    frameH: BOIL_FRAME_H,
    outName: "cauldron_fill.png",
    renderFrame: async (i) => {
      const u = i / (FILL_FRAMES - 1);
      const sloshTheta = u * TAU * 4.5;
      const waterCy = lerp(277, 222, u);
      const waterRx = lerp(124, 136, smoothstep(0.0, 0.75, u));
      const waterRy = 27.5;

      const composed = Buffer.alloc(BOIL_CROP.w * BOIL_CROP.h * 4);
      const simmerParts = renderFillSimmerParts(u, sloshTheta, waterCy);

      // 1. Контур задней гряды пены (boilMask: цельный, без «разрезания» по задней стенке обода)
      if (simmerParts) {
        blendOver(composed, await rasterFillLayer(simmerParts.inkSvg), boilMask, W);
      }

      // 2. Само зеркало воды строго внутри чаши (cavityMask: вода никогда не вылезает на серый чугунный обод)
      const waterRaw = await rasterFillLayer(renderFillWaterSvg(u, sloshTheta, waterCy, waterRx, waterRy));
      blendOver(composed, waterRaw, cavityMask, W);

      // 3. Белая гряда пены поверх контура и с мягким слиянием нижней кромки в воду (boilMask)
      if (simmerParts) {
        blendOver(composed, await rasterFillLayer(simmerParts.foamSvg), boilMask, W);
        // Поверх нижней части пены внутри чаши кладём лёгкую полупрозрачную воду, чтобы пена плавно входила в зеркало
        const simmer = smoothstep(0.66, 1.0, u);
        const mergeWater = Buffer.from(waterRaw);
        for (let ly = 0; ly < BOIL_CROP.h; ly++) {
          const sy = BOIL_CROP.y + ly;
          const fade = smoothstep(waterCy - 2, waterCy + 10, sy) * 0.85 * simmer;
          for (let lx = 0; lx < BOIL_CROP.w; lx++) {
            const p = (ly * BOIL_CROP.w + lx) * 4;
            mergeWater[p + 3] = Math.round(mergeWater[p + 3] * fade);
          }
        }
        blendOver(composed, mergeWater, cavityMask, W);

        if (simmerParts.bubblesSvg) {
          blendOver(composed, await rasterFillLayer(simmerParts.bubblesSvg), boilMask, W);
        }
      }

      return sharp(composed, {
        raw: { width: BOIL_CROP.w, height: BOIL_CROP.h, channels: 4 },
      })
        .resize(BOIL_FRAME_W, BOIL_FRAME_H, { kernel: "lanczos3" })
        .png()
        .toBuffer();
    },
  });
}

// =============================================================================
// 2. НЕПРЕРЫВНЫЕ ВОЛНИСТЫЕ СТРУИ ПАРА НАД КОТЛОМ (cauldron_steam.png — 24 кадра)
// =============================================================================

function buildSteamRibbonPath(cfg, phase, offsetX = 0, offsetY = 0, widthScale = 1.0) {
  const steps = 30;
  const leftPts = [];
  const rightPts = [];

  for (let k = 0; k <= steps; k++) {
    const s = k / steps;
    const y = lerp(cfg.yStart, cfg.yEnd, s) + offsetY;

    // Бегущая вверх волна с лёгким веерным расхождением и сносом по ветерку вправо
    const wave1 = Math.sin(TAU * (s * cfg.cycles - phase) + cfg.ph1);
    const wave2 = Math.sin(TAU * (s * cfg.cycles2 - phase * 2) + cfg.ph2);
    const amp = cfg.amp * (0.18 + 0.92 * Math.pow(s, 0.78));
    const fan = cfg.fan * Math.pow(s, 1.15);
    const breeze = cfg.breeze * Math.pow(s, 1.55);
    const cx = cfg.xBase + fan + breeze + wave1 * amp + wave2 * (amp * 0.22) + offsetX;

    // Органические наплывы толщины, бегущие вверх, и плавное истончение вверху
    const birth = smoothstep(0.0, 0.20, s);
    const tipFade = 1 - smoothstep(0.52, 1.0, s);
    const billow = 0.68 + 0.32 * Math.sin(TAU * (s * 1.4 - phase) + cfg.wPh);
    const halfW = cfg.maxHalfW * widthScale * birth * (0.10 + 0.90 * tipFade) * billow;

    leftPts.push([cx - halfW, y]);
    rightPts.push([cx + halfW, y]);
  }

  let d = `M ${f(leftPts[0][0])},${f(leftPts[0][1])}`;
  for (let i = 1; i < leftPts.length; i++) {
    const prev = leftPts[i - 1];
    const curr = leftPts[i];
    d += ` Q ${f(prev[0])},${f(prev[1])} ${f((prev[0] + curr[0]) * 0.5)},${f((prev[1] + curr[1]) * 0.5)}`;
  }
  const topL = leftPts[leftPts.length - 1];
  const topR = rightPts[rightPts.length - 1];
  d += ` Q ${f((topL[0] + topR[0]) * 0.5)},${f(topL[1] - 4)} ${f(topR[0])},${f(topR[1])}`;
  for (let i = rightPts.length - 2; i >= 0; i--) {
    const prev = rightPts[i + 1];
    const curr = rightPts[i];
    d += ` Q ${f(prev[0])},${f(prev[1])} ${f((prev[0] + curr[0]) * 0.5)},${f((prev[1] + curr[1]) * 0.5)}`;
  }
  d += " Z";
  return { d, leftPts, rightPts };
}

function buildAccentCurlPath(pts, fromIdx, toIdx) {
  if (toIdx <= fromIdx + 1) return "";
  let d = `M ${f(pts[fromIdx][0])},${f(pts[fromIdx][1])}`;
  for (let i = fromIdx + 1; i <= toIdx; i++) {
    const prev = pts[i - 1];
    const curr = pts[i];
    d += ` Q ${f(prev[0])},${f(prev[1])} ${f((prev[0] + curr[0]) * 0.5)},${f((prev[1] + curr[1]) * 0.5)}`;
  }
  return d;
}

// Три разновысокие расходящиеся веером ленты пара (не параллельные — живой поток!)
const STEAM_RIBBONS = [
  {
    xBase: 76, yStart: 248, yEnd: 62,
    maxHalfW: 15.0, amp: 15, cycles: 1.25, cycles2: 2.0,
    ph1: 0.4, ph2: 1.7, wPh: 0.9, fan: -14, breeze: 22, opacity: 0.66,
  },
  {
    xBase: 100, yStart: 252, yEnd: 22,
    maxHalfW: 19.5, amp: 18, cycles: 1.45, cycles2: 2.1,
    ph1: 2.3, ph2: 0.5, wPh: 2.7, fan: 0, breeze: 32, opacity: 0.78,
  },
  {
    xBase: 122, yStart: 246, yEnd: 74,
    maxHalfW: 14.0, amp: 14, cycles: 1.2, cycles2: 1.9,
    ph1: 4.5, ph2: 3.1, wPh: 4.6, fan: 16, breeze: 26, opacity: 0.62,
  },
];

// Лёгкие отрывающиеся воздушные завитки пара у вершин струй (тонкие тающие серпы-вихри, не «камушки»)
const DETACHED_WISPS = [
  { x0: 94,  y0: 108, rise: 66, drift: 26, scale: 1.0,  start: 0.04, dur: 0.48, flip: 1 },
  { x0: 126, y0: 118, rise: 62, drift: 28, scale: 0.88, start: 0.30, dur: 0.46, flip: -1 },
  { x0: 146, y0: 126, rise: 56, drift: 24, scale: 0.82, start: 0.56, dur: 0.46, flip: 1 },
  { x0: 110, y0: 96,  rise: 70, drift: 30, scale: 0.94, start: 0.78, dur: 0.48, flip: -1 },
];

function renderDetachedWispSvg(w, phase) {
  const dt = wrapPhase(phase, w.start);
  if (dt >= w.dur) return "";
  const u = dt / w.dur;
  const cx = w.x0 + w.drift * easeOutQuad(u) + Math.sin(u * Math.PI * 1.5) * 6 * w.flip;
  const cy = w.y0 - w.rise * easeOutQuad(u);
  const scX = w.scale * (0.65 + 0.55 * easeOutQuad(u)) * w.flip;
  const scY = w.scale * (0.60 + 0.45 * easeOutQuad(u));
  const rot = (u * 22 - 12) * w.flip;
  const op = smoothstep(0.0, 0.22, u) * (1 - smoothstep(0.36, 1.0, u)) * 0.62;
  if (op <= 0.02) return "";

  // Вытянутый воздушный язычок-вихор пара (с утолщением в середине и тающими кончиками)
  const wispD = "M -20,10 C -14,2 -10,-9 2,-10 C 12,-11 19,-5 22,1 C 15,-2 8,-2 2,2 C -6,6 -12,13 -20,10 Z";
  return `
    <g transform="translate(${f(cx)},${f(cy)}) rotate(${f(rot)}) scale(${f(scX)},${f(scY)})" opacity="${f(op)}">
      <path d="${wispD}" fill="#a8d4eb" fill-opacity="0.48" transform="translate(2.0,2.5)"/>
      <path d="${wispD}" fill="#ffffff" fill-opacity="0.92"/>
    </g>`;
}

function renderSteamWispFrameSvg(frameIndex) {
  const phase = frameIndex / STEAM_FRAMES;
  const theta = phase * TAU;
  const SS = 2;
  const w = STEAM_FRAME_W * SS;
  const h = STEAM_FRAME_H * SS;

  // У самой поверхности воды (низ кадра) пар мягкий и полупрозрачный, чтобы не глушить чёткие пузыри кипения!
  const basePulse = 0.90 + 0.10 * Math.sin(theta * 2);
  let ribbonsSvg = "";
  for (const cfg of STEAM_RIBBONS) {
    const shadow = buildSteamRibbonPath(cfg, phase, 3.0, 3.2, 1.04);
    const main = buildSteamRibbonPath(cfg, phase, 0, 0, 1.0);
    const core = buildSteamRibbonPath(cfg, phase, -1.6, -1.4, 0.54);
    const curlAccent = buildAccentCurlPath(main.rightPts, 6, 22);

    ribbonsSvg += `
      <g opacity="${f(cfg.opacity)}">
        <path d="${shadow.d}" fill="url(#steam_shadow_grad)"/>
        <path d="${main.d}" fill="url(#steam_body_grad)"/>
        <path d="${core.d}" fill="url(#steam_core_grad)"/>
        <path d="${curlAccent}" fill="none" stroke="#6c98b5" stroke-width="1.8" stroke-linecap="round" stroke-opacity="0.34"/>
      </g>`;
  }

  let wispsSvg = "";
  for (const dw of DETACHED_WISPS) {
    wispsSvg += renderDetachedWispSvg(dw, phase);
  }

  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}">
    <defs>
      <linearGradient id="steam_body_grad" x1="0" y1="1" x2="0.15" y2="0">
        <stop offset="0" stop-color="#ffffff" stop-opacity="0"/>
        <stop offset="0.16" stop-color="#f2fbff" stop-opacity="0.42"/>
        <stop offset="0.36" stop-color="#ffffff" stop-opacity="0.82"/>
        <stop offset="0.72" stop-color="#ffffff" stop-opacity="0.62"/>
        <stop offset="1" stop-color="#ffffff" stop-opacity="0"/>
      </linearGradient>
      <linearGradient id="steam_shadow_grad" x1="0" y1="1" x2="0.15" y2="0">
        <stop offset="0" stop-color="#9ccbe6" stop-opacity="0"/>
        <stop offset="0.18" stop-color="#9ccbe6" stop-opacity="0.28"/>
        <stop offset="0.40" stop-color="#aed7ee" stop-opacity="0.48"/>
        <stop offset="0.78" stop-color="#c6e5f5" stop-opacity="0.24"/>
        <stop offset="1" stop-color="#cde8f7" stop-opacity="0"/>
      </linearGradient>
      <linearGradient id="steam_core_grad" x1="0" y1="1" x2="0.1" y2="0">
        <stop offset="0" stop-color="#ffffff" stop-opacity="0"/>
        <stop offset="0.22" stop-color="#ffffff" stop-opacity="0.52"/>
        <stop offset="0.48" stop-color="#ffffff" stop-opacity="0.88"/>
        <stop offset="0.76" stop-color="#ffffff" stop-opacity="0.45"/>
        <stop offset="1" stop-color="#ffffff" stop-opacity="0"/>
      </linearGradient>
      <radialGradient id="mouth_haze" cx="50%" cy="55%" r="50%">
        <stop offset="0" stop-color="#ffffff" stop-opacity="0.32"/>
        <stop offset="0.60" stop-color="#dff4ff" stop-opacity="0.16"/>
        <stop offset="1" stop-color="#ffffff" stop-opacity="0"/>
      </radialGradient>
    </defs>
    <g transform="scale(${SS})">
      <ellipse cx="100" cy="242" rx="${f(52 * basePulse)}" ry="${f(16 * basePulse)}" fill="url(#mouth_haze)"/>
      ${ribbonsSvg}
      ${wispsSvg}
    </g>
  </svg>`;
}

async function buildSteamWispSheet() {
  await composeGridSheet({
    frames: STEAM_FRAMES,
    cols: STEAM_COLS,
    rows: STEAM_ROWS,
    frameW: STEAM_FRAME_W,
    frameH: STEAM_FRAME_H,
    outName: "cauldron_steam.png",
    renderFrame: (i) =>
      sharp(Buffer.from(renderSteamWispFrameSvg(i)))
        .resize(STEAM_FRAME_W, STEAM_FRAME_H, { kernel: "lanczos3" })
        .png()
        .toBuffer(),
  });
}

// =============================================================================
// 3. МНОГОКАДРОВЫЕ ПУШИСТЫЕ КЛУБЫ ПАРА (steam_puff.png — 16 кадров цикла)
// =============================================================================

/**
 * Рисует матовый, по-настоящему пушистый мультяшный клуб пара (с выразительными
 * кучевыми завитками по краю и мягкой прохладной тенью снизу, БЕЗ «глянцевого боба»
 * и БЕЗ тяжёлой обводки): рождается плотным клубом, клубится вверх-вправо, затем
 * вытягивается в лёгкий тающий вихор-кольцо и растворяется.
 */
function renderSteamPuffFrameSvg(frameIndex) {
  const u = frameIndex / (PUFF_FRAMES - 1);
  const SS = 4;
  const hi = PUFF_FRAME * SS;

  // Первый кадр уже читается (0.55), пик на u=0.2..0.55, плавное таяние к 15-му кадру
  const fade = lerp(0.62, 0.94, smoothstep(0.0, 0.16, u)) * (1 - smoothstep(0.52, 1.0, u) * 0.94);
  const grow = 0.64 + 0.44 * easeOutQuad(Math.min(1, u / 0.50));
  const spread = lerp(0.76, 1.0, smoothstep(0.0, 0.25, u));
  const shear = smoothstep(0.30, 1.0, u);
  const erode = smoothstep(0.54, 1.0, u);

  // 7 тесно перекрывающихся мягких долей образуют ОДИН выразительный фигурный кучевой клуб с завитками,
  // а при вытягивании (shear) плавно выстраиваются в изящную диагональную струю-серп
  const puffSpecs = [
    // Верхняя большая макушка
    { x: lerp(-3, 2, shear) * spread,     y: lerp(-12, -16, shear) * spread, rx: 19.0, ry: 16.0, shrink: 0.42 },
    // Правый завиток-гребень (вытягивается вправо-вверх по ветерку)
    { x: lerp(13, 24, shear) * spread,    y: lerp(-5, -13, shear) * spread,  rx: 15.5, ry: 13.5, shrink: 0.46 },
    // Левый пухлый бочок
    { x: lerp(-17, -19, shear) * spread,  y: lerp(-1, 2, shear) * spread,    rx: 15.0, ry: 13.0, shrink: 0.48 },
    // Правый нижний завиток
    { x: lerp(14, 17, shear) * spread,    y: lerp(8, 3, shear) * spread,     rx: 13.0, ry: 10.6, shrink: 0.65 },
    // Левый нижний подхват
    { x: lerp(-11, -18, shear) * spread,  y: lerp(10, 13, shear) * spread,   rx: 12.5, ry: 10.2, shrink: 0.55 },
    // Внутренний мягкий центр (объединяет доли без дырок и без «глаз», истончается мягко)
    { x: lerp(0, 3, shear) * spread,      y: lerp(2, -3, shear) * spread,    rx: 18.5, ry: 14.5, shrink: 0.52 },
    // Маленький верхний кучевой барашек (добавляет асимметричный «дымчатый» силуэт)
    { x: lerp(-11, -7, shear) * spread,   y: lerp(-15, -18, shear) * spread, rx: 11.0, ry: 10.0, shrink: 0.50 },
  ];

  // 1) Слой мягкой прохладной нижней тени (сдвинут вниз-вправо — даёт чёткую объёмную форму на кремовом небе!)
  let shadowLayer = "";
  // 2) Слой плотного чистого матового белого тела пара (сливает все доли в один единый кучевой силуэт!)
  let bodyLayer = "";
  // 3) Слой светлого верхнего объёма (чистый белый поверх голубоватого низа)
  let topLitLayer = "";

  for (const p of puffSpecs) {
    const rx = p.rx * grow * (1 - erode * p.shrink);
    const ry = p.ry * grow * (1 - erode * (p.shrink + 0.08));
    if (rx < 1.5 || ry < 1.5) continue;
    shadowLayer += `<ellipse cx="${f(p.x + 2.8)}" cy="${f(p.y + 3.6)}" rx="${f(rx * 1.03)}" ry="${f(ry * 0.98)}" fill="#9ecce5"/>`;
    bodyLayer += `<ellipse cx="${f(p.x)}" cy="${f(p.y)}" rx="${f(rx)}" ry="${f(ry)}" fill="#dff3fc"/>`;
    topLitLayer += `<ellipse cx="${f(p.x - 1.4)}" cy="${f(p.y - 2.0)}" rx="${f(rx * 0.88)}" ry="${f(ry * 0.82)}" fill="#ffffff"/>`;
  }

  // Тонкие полупрозрачные внутренние завитки-складки (мультяшная графика пара, без внешней рамки-контура!)
  const creaseOp = (1 - smoothstep(0.42, 0.95, u)) * 0.42;
  let creases = "";
  if (creaseOp > 0.03) {
    creases = `
      <path d="M ${f(-11 * grow - shear * 3)},${f(4 * grow)}
               C ${f(-3 * grow)},${f(10 * grow - shear * 4)} ${f(10 * grow + shear * 4)},${f(9 * grow - shear * 6)} ${f(16 * grow + shear * 7)},${f(1 * grow - shear * 6)}"
        fill="none" stroke="#85b5d1" stroke-width="${f(lerp(2.4, 1.2, u))}" stroke-linecap="round" stroke-opacity="${f(creaseOp)}"/>
      <path d="M ${f(6 * grow + shear * 5)},${f(-10 * grow - shear * 4)}
               C ${f(14 * grow + shear * 8)},${f(-14 * grow - shear * 6)} ${f(21 * grow + shear * 10)},${f(-6 * grow - shear * 6)} ${f(17 * grow + shear * 8)},${f(0 - shear * 4)}"
        fill="none" stroke="#8ab8d4" stroke-width="${f(lerp(2.0, 1.0, u))}" stroke-linecap="round" stroke-opacity="${f(creaseOp * 0.85)}"/>
    `;
  }

  // На излёте отделяется мягкий хвостик-завиток позади клуба
  let wispTail = "";
  if (u > 0.34) {
    const tu = (u - 0.34) / 0.66;
    const tOp = Math.sin(tu * Math.PI) * 0.72;
    const tx = -24 - tu * 15;
    const ty = 13 + tu * 9;
    const sc = lerp(0.95, 0.40, tu);
    wispTail = `
      <g transform="translate(${f(tx)},${f(ty)}) rotate(-20) scale(${f(sc)})" opacity="${f(tOp)}">
        <path d="M -12,4 C -10,-4 0,-8 9,-5 C 14,-3 14,3 8,5 C 1,6 -7,8 -12,4 Z" fill="#a2cfe8" fill-opacity="0.55" transform="translate(1.8,2.2)"/>
        <path d="M -12,4 C -10,-4 0,-8 9,-5 C 14,-3 14,3 8,5 C 1,6 -7,8 -12,4 Z" fill="#ffffff"/>
      </g>`;
  }

  const rot = lerp(-7, 9, u);

  return `<svg xmlns="http://www.w3.org/2000/svg" width="${hi}" height="${hi}">
    <g transform="translate(${hi / 2},${hi / 2}) scale(${SS}) rotate(${f(rot)})" opacity="${f(fade)}">
      ${wispTail}
      <g opacity="0.56">${shadowLayer}</g>
      <g opacity="0.94">${bodyLayer}</g>
      <g opacity="0.96">${topLitLayer}</g>
      ${creases}
    </g>
  </svg>`;
}

async function buildSteamPuffSheet() {
  await composeGridSheet({
    frames: PUFF_FRAMES,
    cols: PUFF_COLS,
    rows: PUFF_ROWS,
    frameW: PUFF_FRAME,
    frameH: PUFF_FRAME,
    outName: "steam_puff.png",
    renderFrame: (i) =>
      sharp(Buffer.from(renderSteamPuffFrameSvg(i)))
        .resize(PUFF_FRAME, PUFF_FRAME, { kernel: "lanczos3" })
        .png()
        .toBuffer(),
  });
}

export async function generateCauldronFx() {
  await mkdir(OUT, { recursive: true });
  const rim = await extractRimMask();
  await buildCleanBoilingBase(rim);
  await buildBoilingSheet(rim);
  await buildFillSheet(rim);
  await buildSteamWispSheet();
  await buildSteamPuffSheet();
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  await generateCauldronFx();
}
