// Графика начального экрана и окна настроек «Трёх поросят» (вариант 4 — герб с чугунком).
// Собирает готовые PNG 1:1 под ui_reference 1920×1080 в games/three-pigs/images/ui/.
// Запуск из корня репозитория: node tools/art/three-pigs-title.mjs

import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "./node_modules/sharp/lib/index.js";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "../..");
const KIT = resolve(ROOT, "art/three-pigs/ui/kit");
const OUT = resolve(ROOT, "games/three-pigs/images/ui");
const CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe";

const SS = 8;
const ROUND_BTN_SIZE = 104;

mkdirSync(OUT, { recursive: true });

function dataUri(relPath, mime) {
  const buf = readFileSync(resolve(ROOT, relPath));
  return `data:${mime};base64,${buf.toString("base64")}`;
}

const steamFrameBuf = await sharp(resolve(ROOT, "games/three-pigs/images/steam_puff.png"))
  .extract({ left: 0, top: 128, width: 128, height: 128 })
  .png()
  .toBuffer();

const assets = {
  font: dataUri("games/three-pigs/fonts/Rubik.ttf", "font/ttf"),
  clearing: dataUri("games/three-pigs/images/clearing_bg.png", "image/png"),
  cauldron: dataUri("art/three-pigs/cauldron/cauldron_boiling_cutout.png", "image/png"),
  steam: `data:image/png;base64,${steamFrameBuf.toString("base64")}`,
  pigShoot: dataUri("art/three-pigs/pig/pig_cutout.png", "image/png"),
  wolf: dataUri("art/three-pigs/wolf/wolf_cutout.png", "image/png"),
};

function woodPlaqueSvg({ w, h, r = 24, variant = "wood", ironCorners = true, id = "p", brightness = 1, shadow = true }) {
  const palettes = {
    wood: { top: "#be7a42", mid: "#9e5c2b", bot: "#733e1b", grain: "#5b2f12", hl: "#e3a567" },
    darkWood: { top: "#8d5227", mid: "#6d3b19", bot: "#4d270f", grain: "#3a1c0a", hl: "#b57440" },
    green: { top: "#7de049", mid: "#4fb82c", bot: "#2f8218", grain: "#266b12", hl: "#b8f78f" },
  };
  const c = palettes[variant] || palettes.wood;
  const cornerLen = Math.min(44, Math.round(h * 0.36));
  const rivetR = Math.max(4.5, Math.min(6.5, h * 0.055));
  const bw = 6;
  const padX = shadow ? 14 : 0;
  const padTop = shadow ? 8 : 0;
  const padBot = shadow ? 18 : 0;

  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="${-padX} ${-padTop} ${w + padX * 2} ${h + padTop + padBot}" style="overflow:visible;${brightness !== 1 ? `filter:brightness(${brightness});` : ""}">
    <defs>
      <linearGradient id="${id}_body" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="${c.top}"/>
        <stop offset="58%" stop-color="${c.mid}"/>
        <stop offset="100%" stop-color="${c.bot}"/>
      </linearGradient>
      <linearGradient id="${id}_iron" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#68707d"/>
        <stop offset="45%" stop-color="#484f5b"/>
        <stop offset="100%" stop-color="#2c3038"/>
      </linearGradient>
      <clipPath id="${id}_clip">
        <rect x="${bw}" y="${bw}" width="${w - bw * 2}" height="${h - bw * 2}" rx="${r - 3}" ry="${r - 3}"/>
      </clipPath>
      ${
        shadow
          ? `<filter id="${id}_shadow" x="-10%" y="-10%" width="120%" height="135%">
              <feDropShadow dx="0" dy="8" stdDeviation="5" flood-color="#140b06" flood-opacity="0.50"/>
            </filter>`
          : ""
      }
    </g_dummy>
    </defs>
    <g ${shadow ? `filter="url(#${id}_shadow)"` : ""}>
      <rect x="2" y="2" width="${w - 4}" height="${h - 4}" rx="${r}" ry="${r}" fill="#1b120e"/>
      <rect x="${bw}" y="${bw}" width="${w - bw * 2}" height="${h - bw * 2}" rx="${r - 3}" ry="${r - 3}" fill="url(#${id}_body)"/>

      <g clip-path="url(#${id}_clip)">
        <rect x="${bw}" y="${bw}" width="${w - bw * 2}" height="${Math.round(h * 0.14)}" fill="${c.hl}" fill-opacity="0.34"/>
        <rect x="${bw}" y="${h - bw - Math.round(h * 0.15)}" width="${w - bw * 2}" height="${Math.round(h * 0.15)}" fill="#1b120e" fill-opacity="0.22"/>
        ${
          variant === "green"
            ? `
          <rect x="${bw + 24}" y="${bw + 8}" width="${w - bw * 2 - 48}" height="${Math.round(h * 0.13)}" rx="${Math.round(h * 0.065)}" fill="#ffffff" fill-opacity="0.26"/>
          <rect x="${bw + 10}" y="${bw + 10}" width="${w - bw * 2 - 20}" height="${h - bw * 2 - 20}" rx="${r - 9}" fill="none" stroke="#d8ffaa" stroke-opacity="0.30" stroke-width="3"/>
        `
            : `
          <path d="M ${bw} ${Math.round(h * 0.28)} Q ${Math.round(w * 0.35)} ${Math.round(h * 0.24)}, ${Math.round(w * 0.68)} ${Math.round(h * 0.30)} T ${w - bw} ${Math.round(h * 0.27)}" fill="none" stroke="${c.grain}" stroke-opacity="0.35" stroke-width="3"/>
          <path d="M ${bw} ${Math.round(h * 0.56)} Q ${Math.round(w * 0.42)} ${Math.round(h * 0.61)}, ${Math.round(w * 0.78)} ${Math.round(h * 0.54)} T ${w - bw} ${Math.round(h * 0.58)}" fill="none" stroke="${c.grain}" stroke-opacity="0.32" stroke-width="3.5"/>
          <path d="M ${bw} ${Math.round(h * 0.79)} Q ${Math.round(w * 0.3)} ${Math.round(h * 0.75)}, ${Math.round(w * 0.62)} ${Math.round(h * 0.81)} T ${w - bw} ${Math.round(h * 0.78)}" fill="none" stroke="${c.grain}" stroke-opacity="0.28" stroke-width="2.5"/>
          <polygon points="${Math.round(w * 0.78)},${bw} ${Math.round(w * 0.805)},${bw + 11} ${Math.round(w * 0.82)},${bw}" fill="#1b120e"/>
          <polygon points="${Math.round(w * 0.22)},${h - bw} ${Math.round(w * 0.24)},${h - bw - 10} ${Math.round(w * 0.255)},${h - bw}" fill="#1b120e"/>
        `
        }
      </g>

      ${
        ironCorners
          ? [
              { d: `M 2 ${r} Q 2 2 ${r} 2 L ${cornerLen} 2 L ${cornerLen} ${Math.round(cornerLen * 0.65)} Q ${Math.round(cornerLen * 0.55)} ${Math.round(cornerLen * 0.55)} ${Math.round(cornerLen * 0.65)} ${cornerLen} L 2 ${cornerLen} Z`, rx: 18, ry: 18 },
              { d: `M ${w - 2} ${r} Q ${w - 2} 2 ${w - r} 2 L ${w - cornerLen} 2 L ${w - cornerLen} ${Math.round(cornerLen * 0.65)} Q ${w - Math.round(cornerLen * 0.55)} ${Math.round(cornerLen * 0.55)} ${w - Math.round(cornerLen * 0.65)} ${cornerLen} L ${w - 2} ${cornerLen} Z`, rx: w - 18, ry: 18 },
              { d: `M 2 ${h - r} Q 2 ${h - 2} ${r} ${h - 2} L ${cornerLen} ${h - 2} L ${cornerLen} ${h - Math.round(cornerLen * 0.65)} Q ${Math.round(cornerLen * 0.55)} ${h - Math.round(cornerLen * 0.55)} ${Math.round(cornerLen * 0.65)} ${h - cornerLen} L 2 ${h - cornerLen} Z`, rx: 18, ry: h - 18 },
              { d: `M ${w - 2} ${h - r} Q ${w - 2} ${h - 2} ${w - r} ${h - 2} L ${w - cornerLen} ${h - 2} L ${w - cornerLen} ${h - Math.round(cornerLen * 0.65)} Q ${w - Math.round(cornerLen * 0.55)} ${h - Math.round(cornerLen * 0.55)} ${w - Math.round(cornerLen * 0.65)} ${h - cornerLen} L ${w - 2} ${h - cornerLen} Z`, rx: w - 18, ry: h - 18 },
            ]
              .map(
                (b) => `
          <path d="${b.d}" fill="url(#${id}_iron)" stroke="#1b120e" stroke-width="5" stroke-linejoin="round"/>
          <circle cx="${b.rx}" cy="${b.ry}" r="${rivetR}" fill="#7c8594" stroke="#1b120e" stroke-width="3"/>
          <circle cx="${b.rx - 1.5}" cy="${b.ry - 1.5}" r="${rivetR * 0.35}" fill="#cfd6e2"/>
        `
              )
              .join("")
          : ""
      }
    </g>
  </svg>`.replace("</g_dummy>", "");
}

function cartoonTextSvg({ text, w, h, fontSize, y = null, fillTop = "#fffdf2", fillBot = "#ffe184", strokeW = 14, id = "t", letterSpacing = 2 }) {
  const cy = y !== null ? y : Math.round(h * 0.66);
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" style="overflow:visible">
    <defs>
      <linearGradient id="${id}_grad" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="${fillTop}"/>
        <stop offset="55%" stop-color="${fillTop}"/>
        <stop offset="100%" stop-color="${fillBot}"/>
      </linearGradient>
    </defs>
    <text x="${w / 2}" y="${cy + 5}" text-anchor="middle" font-family="RubikGame, sans-serif" font-weight="800" font-size="${fontSize}" letter-spacing="${letterSpacing}" fill="#1c1008" stroke="#1c1008" stroke-width="${strokeW}" stroke-linejoin="round" paint-order="stroke fill">${text}</text>
    <text x="${w / 2}" y="${cy}" text-anchor="middle" font-family="RubikGame, sans-serif" font-weight="800" font-size="${fontSize}" letter-spacing="${letterSpacing}" fill="url(#${id}_grad)" stroke="#1c1008" stroke-width="${strokeW}" stroke-linejoin="round" paint-order="stroke fill">${text}</text>
  </svg>`;
}

function wrapHtml(w, h, body, bg = "transparent") {
  return `<!doctype html>
<html>
<head>
<meta charset="utf-8"/>
<style>
  @font-face {
    font-family: "RubikGame";
    src: url("${assets.font}") format("truetype");
    font-weight: 800;
    font-style: normal;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body { width: ${w}px; height: ${h}px; overflow: hidden; background: ${bg}; font-family: "RubikGame", sans-serif; }
  .stage { position: relative; width: ${w}px; height: ${h}px; overflow: hidden; background: ${bg}; }
  img { display: block; user-select: none; }
</style>
</head>
<body><div class="stage">${body}</div></body>
</html>`;
}

const workDir = mkdtempSync(join(tmpdir(), "three-pigs-title-"));

async function renderChrome(name, w, h, html, outPath, transparent = true) {
  const winW = Math.max(w, 640);
  const winH = Math.max(h, 400);
  const htmlPath = join(workDir, `${name}.html`);
  const rawPath = join(workDir, `${name}_raw.png`);
  const profileDir = join(workDir, `prof-${name}`);
  mkdirSync(profileDir, { recursive: true });
  writeFileSync(htmlPath, html, "utf8");
  const args = [
    "--headless=new",
    "--disable-gpu",
    "--no-sandbox",
    "--hide-scrollbars",
    "--force-device-scale-factor=1",
    `--window-size=${winW},${winH}`,
    `--user-data-dir=${profileDir}`,
  ];
  if (transparent) {
    args.push("--default-background-color=00000000");
  }
  args.push(`--screenshot=${rawPath}`, `file:///${htmlPath.replace(/\\/g, "/")}`);
  execFileSync(CHROME, args, { stdio: "ignore" });
  if (winW !== w || winH !== h) {
    await sharp(rawPath).extract({ left: 0, top: 0, width: w, height: h }).png().toFile(outPath);
  } else {
    await sharp(rawPath).png().toFile(outPath);
  }
}

// 1. Солнечный фон заставки (2640×1080 — с запасом под широкие мониторы)
await renderChrome(
  "title_bg",
  2640,
  1080,
  wrapHtml(
    2640,
    1080,
    `
    <img src="${assets.clearing}" style="position:absolute;left:0;top:0;width:2640px;height:1080px;filter:blur(3px) saturate(1.06);transform:scale(1.02);"/>
    <svg width="2640" height="1080" viewBox="0 0 2640 1080" style="position:absolute;inset:0;opacity:0.46;">
      <defs>
        <radialGradient id="sunHalo" cx="50%" cy="40%" r="36%">
          <stop offset="0%" stop-color="#fff8c4" stop-opacity="1"/>
          <stop offset="50%" stop-color="#ffe07d" stop-opacity="0.45"/>
          <stop offset="100%" stop-color="#ffe07d" stop-opacity="0"/>
        </radialGradient>
        <radialGradient id="beamFade" cx="50%" cy="40%" r="34%">
          <stop offset="0%" stop-color="#ffffff" stop-opacity="1"/>
          <stop offset="55%" stop-color="#ffffff" stop-opacity="0.55"/>
          <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
        </radialGradient>
        <mask id="beamMask">
          <rect width="2640" height="1080" fill="url(#beamFade)"/>
        </mask>
      </defs>
      <rect width="2640" height="1080" fill="url(#sunHalo)"/>
      <g transform="translate(1320,420)" fill="#fffbe0" fill-opacity="0.48" mask="url(#beamMask)">
        ${Array.from({ length: 14 }, (_, i) => {
          const a = i * (360 / 14);
          return `<polygon points="0,0 -48,-950 48,-950" transform="rotate(${a.toFixed(1)})"/>`;
        }).join("")}
      </g>
    </svg>
    <div style="position:absolute;inset:0;background:radial-gradient(ellipse 72% 82% at 50% 48%, transparent 56%, rgba(22,34,14,0.44) 100%);"></div>
    `,
    "#273a1e",
  ),
  join(OUT, "title_bg.png"),
  false,
);

// 2. Центральный герб «ТРИ ПОРОСЁНКА» (1160×690, прозрачный PNG)
await renderChrome(
  "title_emblem",
  1160,
  690,
  wrapHtml(
    1160,
    690,
    `
    <svg width="560" height="560" viewBox="0 0 560 560" style="position:absolute;left:300px;top:14px;filter:drop-shadow(0 14px 16px rgba(20,11,6,0.48));">
      <defs>
        <radialGradient id="crestBg" cx="50%" cy="38%" r="58%">
          <stop offset="0%" stop-color="#fff4b8"/>
          <stop offset="70%" stop-color="#f0bd56"/>
          <stop offset="100%" stop-color="#c98126"/>
        </radialGradient>
        <linearGradient id="crestRim" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#69717e"/>
          <stop offset="50%" stop-color="#454c57"/>
          <stop offset="100%" stop-color="#282c34"/>
        </linearGradient>
      </defs>
      <circle cx="280" cy="280" r="264" fill="url(#crestRim)" stroke="#1b120e" stroke-width="10"/>
      <circle cx="280" cy="280" r="228" fill="url(#crestBg)" stroke="#1b120e" stroke-width="8"/>
      ${Array.from({ length: 12 }, (_, i) => {
        const ang = (i * 30 * Math.PI) / 180;
        const rx = 280 + Math.cos(ang) * 246;
        const ry = 280 + Math.sin(ang) * 246;
        return `<circle cx="${rx.toFixed(1)}" cy="${ry.toFixed(1)}" r="7" fill="#8b94a3" stroke="#1b120e" stroke-width="3"/>`;
      }).join("")}
    </svg>

    <img src="${assets.wolf}" style="position:absolute;left:118px;top:270px;width:270px;transform:scaleX(-1) rotate(-6deg);filter:drop-shadow(0 10px 8px rgba(20,11,6,0.45));"/>
    <img src="${assets.wolf}" style="position:absolute;right:118px;top:270px;width:270px;transform:rotate(-6deg);filter:drop-shadow(0 10px 8px rgba(20,11,6,0.45));"/>
    <img src="${assets.pigShoot}" style="position:absolute;left:436px;top:36px;width:306px;filter:drop-shadow(0 8px 6px rgba(20,11,6,0.35));"/>

    <div style="position:absolute;left:406px;top:222px;width:348px;height:368px;overflow:hidden;filter:drop-shadow(0 14px 10px rgba(20,11,6,0.46));">
      <img src="${assets.cauldron}" style="position:absolute;left:-206px;top:-6px;width:552px;"/>
    </div>
    <img src="${assets.steam}" style="position:absolute;left:670px;top:228px;width:72px;opacity:0.78;"/>
    <img src="${assets.steam}" style="position:absolute;left:420px;top:240px;width:62px;opacity:0.72;"/>

    <div style="position:absolute;left:120px;top:492px;width:920px;height:168px;">
      ${woodPlaqueSvg({ w: 920, h: 168, r: 30, variant: "darkWood", ironCorners: true, id: "emblem_plaque" })}
      <svg width="140" height="32" viewBox="0 0 140 32" style="position:absolute;top:-12px;left:50%;transform:translateX(-50%);">
        <rect x="3" y="3" width="134" height="26" rx="10" fill="#4b515c" stroke="#1b120e" stroke-width="5"/>
        <circle cx="24" cy="16" r="5" fill="#8c95a3" stroke="#1b120e" stroke-width="2.5"/>
        <circle cx="116" cy="16" r="5" fill="#8c95a3" stroke="#1b120e" stroke-width="2.5"/>
      </svg>
      <div style="position:absolute;inset:0;">
        ${cartoonTextSvg({ text: "ТРИ ПОРОСЁНКА", w: 920, h: 168, fontSize: 80, y: 113, fillTop: "#fffef5", fillBot: "#ffd45c", strokeW: 16, id: "emblem_txt", letterSpacing: 2 })}
      </div>
    </div>
    `,
  ),
  join(OUT, "title_emblem.png"),
);

// 3. Главная кнопка «▶ ИГРАТЬ» (510×138 — обычная / наведение / нажатие)
async function renderPlayBtn(fileName, { brightness = 1, shiftY = 0, arrowFill = "#ffe97a", id = "pb" }) {
  const w = 510;
  const h = 138;
  const cy = Math.round(h * 0.67) + shiftY;
  const textX = Math.round(w * 0.55);
  const triX = Math.round(w * 0.55 - 6 * 62 * 0.34 - 44);
  const triY = Math.round(h * 0.5 - 22) + shiftY;
  await renderChrome(
    fileName,
    w,
    h,
    wrapHtml(
      w,
      h,
      `
      ${woodPlaqueSvg({ w, h, r: 28, variant: "green", ironCorners: true, id, brightness })}
      <svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" style="position:absolute;inset:0;overflow:visible">
        <defs>
          <linearGradient id="${id}_tg" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#ffffff"/>
            <stop offset="60%" stop-color="#f7ffea"/>
            <stop offset="100%" stop-color="#d6ffa8"/>
          </linearGradient>
        </defs>
        <g transform="translate(${triX}, ${triY})">
          <polygon points="4,8 34,25 4,42" fill="#1c1008" stroke="#1c1008" stroke-width="7" stroke-linejoin="round"/>
          <polygon points="4,4 34,21 4,38" fill="${arrowFill}" stroke="#1c1008" stroke-width="6" stroke-linejoin="round"/>
        </g>
        <text x="${textX}" y="${cy + 5}" text-anchor="middle" font-family="RubikGame, sans-serif" font-weight="800" font-size="62" letter-spacing="3" fill="#1c1008" stroke="#1c1008" stroke-width="13" stroke-linejoin="round" paint-order="stroke fill">ИГРАТЬ</text>
        <text x="${textX}" y="${cy}" text-anchor="middle" font-family="RubikGame, sans-serif" font-weight="800" font-size="62" letter-spacing="3" fill="url(#${id}_tg)" stroke="#1c1008" stroke-width="13" stroke-linejoin="round" paint-order="stroke fill">ИГРАТЬ</text>
      </svg>
      `,
    ),
    join(OUT, fileName),
  );
}

await renderPlayBtn("menu_play_btn.png", { brightness: 1, shiftY: 0, arrowFill: "#ffe97a", id: "pb_norm" });
await renderPlayBtn("menu_play_btn_hover.png", { brightness: 1.11, shiftY: -1, arrowFill: "#fff5ad", id: "pb_hov" });
await renderPlayBtn("menu_play_btn_pressed.png", { brightness: 0.87, shiftY: 3, arrowFill: "#e8ca58", id: "pb_prs" });

// 4. Кнопка «НАЗАД» для окна настроек (340×94 — обычная / наведение / нажатие)
async function renderBackBtn(fileName, { brightness = 1, shiftY = 0, id = "bb" }) {
  const w = 340;
  const h = 94;
  await renderChrome(
    fileName,
    w,
    h,
    wrapHtml(
      w,
      h,
      `
      ${woodPlaqueSvg({ w, h, r: 22, variant: "wood", ironCorners: true, id, brightness })}
      <div style="position:absolute;inset:0;">
        ${cartoonTextSvg({ text: "НАЗАД", w, h, fontSize: 40, y: Math.round(h * 0.66) + shiftY, fillTop: "#fff9eb", fillBot: "#f5d593", strokeW: 11, id: id + "_t", letterSpacing: 2 })}
      </div>
      `,
    ),
    join(OUT, fileName),
  );
}

await renderBackBtn("menu_back_btn.png", { brightness: 1, shiftY: 0, id: "bb_norm" });
await renderBackBtn("menu_back_btn_hover.png", { brightness: 1.12, shiftY: -1, id: "bb_hov" });
await renderBackBtn("menu_back_btn_pressed.png", { brightness: 0.87, shiftY: 3, id: "bb_prs" });

// 5. Деревянная доска настроек (860×580, прозрачный PNG)
await renderChrome(
  "settings_panel",
  860,
  580,
  wrapHtml(
    860,
    580,
    `
    ${woodPlaqueSvg({ w: 860, h: 580, r: 34, variant: "darkWood", ironCorners: true, id: "set_panel" })}
    <!-- Врезной заголовок -->
    <svg width="780" height="106" viewBox="0 0 780 106" style="position:absolute;left:40px;top:36px;">
      <rect x="3" y="3" width="774" height="100" rx="20" fill="#2c190e" fill-opacity="0.72" stroke="#1b120e" stroke-width="5"/>
      <rect x="10" y="10" width="760" height="86" rx="14" fill="none" stroke="#c8894c" stroke-opacity="0.28" stroke-width="3"/>
    </svg>
    <div style="position:absolute;left:40px;top:36px;width:780px;height:106px;">
      ${cartoonTextSvg({ text: "НАСТРОЙКИ", w: 780, h: 106, fontSize: 56, y: 74, fillTop: "#fffef5", fillBot: "#ffd45c", strokeW: 13, id: "set_hdr", letterSpacing: 3 })}
    </div>
    <!-- Кованый разделитель -->
    <svg width="780" height="22" viewBox="0 0 780 22" style="position:absolute;left:40px;top:162px;">
      <rect x="2" y="4" width="776" height="14" rx="7" fill="#464d59" stroke="#1b120e" stroke-width="4"/>
      <circle cx="24" cy="11" r="4.5" fill="#8b94a3" stroke="#1b120e" stroke-width="2.5"/>
      <circle cx="756" cy="11" r="4.5" fill="#8b94a3" stroke="#1b120e" stroke-width="2.5"/>
    </svg>
    `,
  ),
  join(OUT, "settings_panel.png"),
);

// 6. Круглые кованые кнопки звука (вкл / выкл) и настроек (обычная / наведение / нажатие) через sharp 8×
function roundIconSvg(kind, { topColor = "#fff8e8", botColor = "#ffe394", shiftY = 0 }) {
  const s = ROUND_BTN_SIZE * SS;
  const scale = (ROUND_BTN_SIZE * 0.58 * SS) / 100;
  const ox = (s - 100 * scale) / 2;
  const oy = (s - 100 * scale) / 2 + shiftY * SS;

  let inner = "";
  if (kind === "sound_on") {
    inner = `
      <path d="M18 39 H34 L54 22 V78 L34 61 H18 Z" fill="url(#ic)" stroke="#1b120e" stroke-width="7.5" stroke-linejoin="round"/>
      <path d="M66 36 C74 43 74 57 66 64" fill="none" stroke="#1b120e" stroke-width="14.5" stroke-linecap="round"/>
      <path d="M66 36 C74 43 74 57 66 64" fill="none" stroke="${topColor}" stroke-width="7.5" stroke-linecap="round"/>
      <path d="M77 25 C90 38 90 62 77 75" fill="none" stroke="#1b120e" stroke-width="14.5" stroke-linecap="round"/>
      <path d="M77 25 C90 38 90 62 77 75" fill="none" stroke="${botColor}" stroke-width="7.5" stroke-linecap="round"/>
    `;
  } else if (kind === "sound_off") {
    inner = `
      <path d="M18 39 H34 L54 22 V78 L34 61 H18 Z" fill="#cfc3ab" stroke="#1b120e" stroke-width="7.5" stroke-linejoin="round"/>
      <line x1="64" y1="36" x2="88" y2="64" stroke="#1b120e" stroke-width="15" stroke-linecap="round"/>
      <line x1="88" y1="36" x2="64" y2="64" stroke="#1b120e" stroke-width="15" stroke-linecap="round"/>
      <line x1="64" y1="36" x2="88" y2="64" stroke="#f05a48" stroke-width="8" stroke-linecap="round"/>
      <line x1="88" y1="36" x2="64" y2="64" stroke="#f05a48" stroke-width="8" stroke-linecap="round"/>
    `;
  } else {
    inner = `
      <path d="M42 12 H58 L61 23 C65 24 68 26 71 28 L82 23 L90 36 L81 44 C82 48 82 52 81 56 L90 64 L82 77 L71 72 C68 74 65 76 61 77 L58 88 H42 L39 77 C35 76 32 74 29 72 L18 77 L10 64 L19 56 C18 52 18 48 19 44 L10 36 L18 23 L29 28 C32 26 35 24 39 23 Z" fill="url(#ic)" stroke="#1b120e" stroke-width="7.5" stroke-linejoin="round"/>
      <circle cx="50" cy="50" r="14" fill="#7c4620" stroke="#1b120e" stroke-width="7.5"/>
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
    <g transform="translate(${ox.toFixed(1)}, ${oy.toFixed(1)}) scale(${scale.toFixed(4)})">${inner}</g>
  </svg>`;
}

async function buildRoundBtn(kind, opts, outFile) {
  const iconPng = await sharp(Buffer.from(roundIconSvg(kind, opts)))
    .resize(ROUND_BTN_SIZE, ROUND_BTN_SIZE, { kernel: "lanczos3" })
    .png()
    .toBuffer();

  let base = sharp(join(KIT, "round_button.png")).resize(ROUND_BTN_SIZE, ROUND_BTN_SIZE, { kernel: "lanczos3" });
  if (opts.brightness && opts.brightness !== 1) {
    base = base.modulate({ brightness: opts.brightness });
  }
  const baseBuf = await base.png().toBuffer();

  await sharp(baseBuf)
    .composite([{ input: iconPng, left: 0, top: 0 }])
    .png()
    .toFile(join(OUT, outFile));
}

await buildRoundBtn("sound_on", { brightness: 1 }, "sound_on_btn.png");
await buildRoundBtn("sound_off", { brightness: 0.80 }, "sound_off_btn.png");
await buildRoundBtn("settings", { brightness: 1 }, "settings_btn.png");
await buildRoundBtn("settings", { brightness: 1.12, topColor: "#fffbe6", botColor: "#f8e2a0" }, "settings_btn_hover.png");
await buildRoundBtn("settings", { brightness: 0.88, topColor: "#ebd79b", botColor: "#d9bc73", shiftY: 2.0 }, "settings_btn_pressed.png");

// 7. Ползунок громкости и переключатель «Во весь экран» для окна настроек (sharp 8×)
async function svgToPng(svg, w, h, outFile) {
  await sharp(Buffer.from(svg))
    .resize(w, h, { kernel: "lanczos3" })
    .png()
    .toFile(join(OUT, outFile));
}

const SLIDER_W = 360;
const SLIDER_H = 34;

await svgToPng(
  `<svg xmlns="http://www.w3.org/2000/svg" width="${SLIDER_W * SS}" height="${SLIDER_H * SS}">
    <defs>
      <linearGradient id="rim" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#606875"/>
        <stop offset="0.5" stop-color="#3f4550"/>
        <stop offset="1" stop-color="#272b33"/>
      </linearGradient>
      <linearGradient id="trough" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#19100b"/>
        <stop offset="0.55" stop-color="#2d1e15"/>
        <stop offset="1" stop-color="#3a281d"/>
      </linearGradient>
    </defs>
    <rect x="${2 * SS}" y="${2 * SS}" width="${(SLIDER_W - 4) * SS}" height="${(SLIDER_H - 4) * SS}" rx="${(SLIDER_H - 4) * 0.5 * SS}" fill="url(#rim)" stroke="#1b120e" stroke-width="${3.2 * SS}"/>
    <rect x="${6.5 * SS}" y="${6.5 * SS}" width="${(SLIDER_W - 13) * SS}" height="${(SLIDER_H - 13) * SS}" rx="${(SLIDER_H - 13) * 0.5 * SS}" fill="url(#trough)" stroke="#1b120e" stroke-width="${1.8 * SS}"/>
  </svg>`,
  SLIDER_W,
  SLIDER_H,
  "settings_slider_back.png",
);

await svgToPng(
  `<svg xmlns="http://www.w3.org/2000/svg" width="${SLIDER_W * SS}" height="${SLIDER_H * SS}">
    <defs>
      <linearGradient id="fill" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#7ce04a"/>
        <stop offset="0.62" stop-color="#4cb42a"/>
        <stop offset="1" stop-color="#318519"/>
      </linearGradient>
      <clipPath id="fc">
        <rect x="${6.5 * SS}" y="${6.5 * SS}" width="${(SLIDER_W - 13) * SS}" height="${(SLIDER_H - 13) * SS}" rx="${(SLIDER_H - 13) * 0.5 * SS}"/>
      </clipPath>
    </defs>
    <g clip-path="url(#fc)">
      <rect x="${6.5 * SS}" y="${6.5 * SS}" width="${(SLIDER_W - 13) * SS}" height="${(SLIDER_H - 13) * SS}" fill="url(#fill)"/>
      <rect x="${6.5 * SS}" y="${8.5 * SS}" width="${(SLIDER_W - 13) * SS}" height="${4.5 * SS}" fill="#c6ff92" fill-opacity="0.52"/>
    </g>
  </svg>`,
  SLIDER_W,
  SLIDER_H,
  "settings_slider_fill.png",
);

const KNOB = 52;
await svgToPng(
  `<svg xmlns="http://www.w3.org/2000/svg" width="${KNOB * SS}" height="${KNOB * SS}">
    <defs>
      <linearGradient id="krim" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#778090"/>
        <stop offset="0.5" stop-color="#49505c"/>
        <stop offset="1" stop-color="#2a2e36"/>
      </linearGradient>
      <radialGradient id="kgold" cx="42%" cy="32%" r="60%">
        <stop offset="0" stop-color="#fff4b0"/>
        <stop offset="0.55" stop-color="#f2ba36"/>
        <stop offset="1" stop-color="#b87314"/>
      </radialGradient>
    </defs>
    <circle cx="${26 * SS}" cy="${26 * SS}" r="${23 * SS}" fill="url(#krim)" stroke="#1b120e" stroke-width="${3.6 * SS}"/>
    <circle cx="${26 * SS}" cy="${26 * SS}" r="${14.5 * SS}" fill="url(#kgold)" stroke="#1b120e" stroke-width="${3.0 * SS}"/>
    <circle cx="${21.5 * SS}" cy="${20.5 * SS}" r="${3.6 * SS}" fill="#ffffff" fill-opacity="0.55"/>
  </svg>`,
  KNOB,
  KNOB,
  "settings_slider_knob.png",
);

const SW = 64;
await svgToPng(
  `<svg xmlns="http://www.w3.org/2000/svg" width="${SW * SS}" height="${SW * SS}">
    <defs>
      <linearGradient id="srim" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#666f7d"/>
        <stop offset="1" stop-color="#2e333c"/>
      </linearGradient>
      <linearGradient id="sgreen" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#7be049"/>
        <stop offset="0.65" stop-color="#4ab329"/>
        <stop offset="1" stop-color="#2e7f17"/>
      </linearGradient>
    </defs>
    <rect x="${3 * SS}" y="${3 * SS}" width="${58 * SS}" height="${58 * SS}" rx="${14 * SS}" fill="url(#srim)" stroke="#1b120e" stroke-width="${4 * SS}"/>
    <rect x="${9 * SS}" y="${9 * SS}" width="${46 * SS}" height="${46 * SS}" rx="${9 * SS}" fill="url(#sgreen)" stroke="#1b120e" stroke-width="${3 * SS}"/>
    <path d="M ${18 * SS} ${33 * SS} L ${28 * SS} ${43 * SS} L ${47 * SS} ${22 * SS}" fill="none" stroke="#1b120e" stroke-width="${10 * SS}" stroke-linecap="round" stroke-linejoin="round"/>
    <path d="M ${18 * SS} ${33 * SS} L ${28 * SS} ${43 * SS} L ${47 * SS} ${22 * SS}" fill="none" stroke="#fff9e8" stroke-width="${5.5 * SS}" stroke-linecap="round" stroke-linejoin="round"/>
  </svg>`,
  SW,
  SW,
  "settings_switch_on.png",
);

await svgToPng(
  `<svg xmlns="http://www.w3.org/2000/svg" width="${SW * SS}" height="${SW * SS}">
    <defs>
      <linearGradient id="srim2" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#666f7d"/>
        <stop offset="1" stop-color="#2e333c"/>
      </linearGradient>
      <linearGradient id="sdark" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#1b110c"/>
        <stop offset="1" stop-color="#352319"/>
      </linearGradient>
    </defs>
    <rect x="${3 * SS}" y="${3 * SS}" width="${58 * SS}" height="${58 * SS}" rx="${14 * SS}" fill="url(#srim2)" stroke="#1b120e" stroke-width="${4 * SS}"/>
    <rect x="${9 * SS}" y="${9 * SS}" width="${46 * SS}" height="${46 * SS}" rx="${9 * SS}" fill="url(#sdark)" stroke="#1b120e" stroke-width="${3 * SS}"/>
  </svg>`,
  SW,
  SW,
  "settings_switch_off.png",
);

rmSync(workDir, { recursive: true, force: true });
console.log("Title & settings UI assets built in", OUT);
