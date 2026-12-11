// Графика экрана поражения «Вы проиграли» и экрана-заглушки «Улучшения» для «Трёх поросят».
// Собирает готовые PNG 1:1 под ui_reference 1920×1080 в games/three-pigs/images/ui/
// строго по утверждённым наброскам art/three-pigs/defeat/mockup-defeat-v3.png
// и art/three-pigs/defeat/mockup-upgrades-stub-v3.png.
// Запуск из корня репозитория: node tools/art/three-pigs-defeat.mjs

import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "./node_modules/sharp/lib/index.js";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "../..");
const OUT = resolve(ROOT, "games/three-pigs/images/ui");
const CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe";

mkdirSync(OUT, { recursive: true });

function dataUri(relPath, mime) {
  const buf = readFileSync(resolve(ROOT, relPath));
  return `data:${mime};base64,${buf.toString("base64")}`;
}

const fontUri = dataUri("games/three-pigs/fonts/Rubik.ttf", "font/ttf");

function pigCoinSvg(size = 78) {
  const headPath = `M 0,-52 C 28,-52 51,-38 56,-12 C 61,14 52,44 25,53 C 11,58 -11,58 -25,53 C -52,44 -61,14 -56,-12 C -51,-38 -28,-52 0,-52 Z`;
  const earLeft = `M -44,-22 C -62,-32 -74,-52 -66,-68 C -52,-72 -28,-62 -16,-45 C -28,-40 -37,-32 -44,-22 Z`;
  const earRight = `M 44,-22 C 62,-32 74,-52 66,-68 C 52,-72 28,-62 16,-45 C 28,-40 37,-32 44,-22 Z`;
  const earLeftInner = `M -43,-32 C -54,-39 -60,-52 -55,-60 C -45,-61 -31,-54 -24,-43 Z`;
  const earRightInner = `M 43,-32 C 54,-39 60,-52 55,-60 C 45,-61 31,-54 24,-43 Z`;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="-120 -120 240 240" style="overflow:visible;">
    <defs>
      <linearGradient id="c_edge" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#f7be2e"/>
        <stop offset="1" stop-color="#a85609"/>
      </linearGradient>
      <radialGradient id="c_face" cx="38%" cy="30%" r="68%">
        <stop offset="0" stop-color="#fff4a8"/>
        <stop offset="0.45" stop-color="#ffd546"/>
        <stop offset="0.85" stop-color="#f0a81e"/>
        <stop offset="1" stop-color="#c9740c"/>
      </radialGradient>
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
    <circle cx="8" cy="10" r="102" fill="#140b06" fill-opacity="0.45"/>
    <circle cx="10" cy="4" r="98" fill="url(#c_edge)" stroke="#1b120e" stroke-width="11"/>
    <circle cx="-4" cy="0" r="98" fill="url(#c_face)" stroke="#1b120e" stroke-width="11"/>
    <circle cx="-4" cy="0" r="78" fill="none" stroke="#9e530a" stroke-width="7"/>
    <path d="M -56,-54 A 78,78 0 0 1 48,-54" fill="none" stroke="#fffbe0" stroke-width="8" stroke-linecap="round" stroke-opacity="0.72"/>
    <g transform="translate(-4,4) scale(0.82)">
      <g transform="translate(5,6)" fill="#8d4409" fill-opacity="0.75">
        <path d="${earLeft}"/><path d="${earRight}"/><path d="${headPath}"/>
      </g>
      <path d="${earLeft}" fill="url(#pig_gold)" stroke="#7c3806" stroke-width="7.5" stroke-linejoin="round"/>
      <path d="${earRight}" fill="url(#pig_gold)" stroke="#7c3806" stroke-width="7.5" stroke-linejoin="round"/>
      <path d="${earLeftInner}" fill="#c67213" fill-opacity="0.72"/>
      <path d="${earRightInner}" fill="#c67213" fill-opacity="0.72"/>
      <path d="${headPath}" fill="url(#pig_gold)" stroke="#7c3806" stroke-width="7.5" stroke-linejoin="round"/>
      <ellipse cx="-23.5" cy="-19" rx="7.2" ry="8.4" fill="#6f2f04"/>
      <ellipse cx="23.5" cy="-19" rx="7.2" ry="8.4" fill="#6f2f04"/>
      <ellipse cx="0" cy="17" rx="30" ry="21" fill="url(#snout_gold)" stroke="#7c3806" stroke-width="7"/>
      <ellipse cx="-10.5" cy="17.5" rx="5.2" ry="8.8" fill="#682b03"/>
      <ellipse cx="10.5" cy="17.5" rx="5.2" ry="8.8" fill="#682b03"/>
    </g>
  </svg>`;
}

function houseShieldSvg(size = 62) {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 120 128" style="overflow:visible;">
    <defs>
      <linearGradient id="sh_iron" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#6d7583"/>
        <stop offset="0.5" stop-color="#484f5c"/>
        <stop offset="1" stop-color="#292d35"/>
      </linearGradient>
      <linearGradient id="sh_wood" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#b56e38"/>
        <stop offset="0.6" stop-color="#8b4d22"/>
        <stop offset="1" stop-color="#613314"/>
      </linearGradient>
      <linearGradient id="sh_gold" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#fff09a"/>
        <stop offset="0.5" stop-color="#f7be38"/>
        <stop offset="1" stop-color="#cf7e15"/>
      </linearGradient>
    </defs>
    <path d="M 60 8 L 106 24 L 102 68 C 98 94 82 110 60 120 C 38 110 22 94 18 68 L 14 24 Z" fill="url(#sh_iron)" stroke="#1b120e" stroke-width="7" stroke-linejoin="round"/>
    <path d="M 60 20 L 94 32 L 91 66 C 88 86 76 99 60 107 C 44 99 32 86 29 66 L 26 32 Z" fill="url(#sh_wood)" stroke="#1b120e" stroke-width="5" stroke-linejoin="round"/>
    <path d="M 60 36 L 86 60 L 79 60 L 79 88 L 66 88 L 66 71 L 54 71 L 54 88 L 41 88 L 41 60 L 34 60 Z" fill="url(#sh_gold)" stroke="#1b120e" stroke-width="5.5" stroke-linejoin="round"/>
    <rect x="70" y="40" width="9" height="14" fill="url(#sh_gold)" stroke="#1b120e" stroke-width="4.5" stroke-linejoin="round"/>
  </svg>`;
}

function wolfBadgeSvg(size = 64) {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 120 120" style="overflow:visible;">
    <defs>
      <linearGradient id="wb_iron" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#6a7280"/>
        <stop offset="0.5" stop-color="#454c57"/>
        <stop offset="1" stop-color="#282c34"/>
      </linearGradient>
      <radialGradient id="wb_bg" cx="50%" cy="38%" r="60%">
        <stop offset="0" stop-color="#b6703a"/>
        <stop offset="1" stop-color="#6c3917"/>
      </radialGradient>
    </defs>
    <circle cx="60" cy="60" r="52" fill="url(#wb_iron)" stroke="#1b120e" stroke-width="7"/>
    <circle cx="60" cy="60" r="41" fill="url(#wb_bg)" stroke="#1b120e" stroke-width="4.5"/>
    <path d="M 35 28 L 48 42 C 55 40 65 40 72 42 L 85 28 L 83 52 L 91 58 L 83 68 L 87 74 L 74 82 L 66 92 L 60 95 L 54 92 L 46 82 L 33 74 L 37 68 L 29 58 L 37 52 Z"
      fill="#2e1d13" stroke="#1b120e" stroke-width="4" stroke-linejoin="round"/>
    <polygon points="42,57 55,61 48,66" fill="#fff099" stroke="#1b120e" stroke-width="2" stroke-linejoin="round"/>
    <polygon points="78,57 65,61 72,66" fill="#fff099" stroke="#1b120e" stroke-width="2" stroke-linejoin="round"/>
  </svg>`;
}

function woodPlaqueSvg({ w, h, r = 24, variant = "wood", ironCorners = true, cornerMax = 44, id = "p", brightness = 1 }) {
  const palettes = {
    wood: { top: "#be7a42", mid: "#9e5c2b", bot: "#733e1b", grain: "#5b2f12", hl: "#e3a567" },
    darkWood: { top: "#8d5227", mid: "#6d3b19", bot: "#4d270f", grain: "#3a1c0a", hl: "#b57440" },
    green: { top: "#7de049", mid: "#4fb82c", bot: "#2f8218", grain: "#266b12", hl: "#b8f78f" },
  };
  const c = palettes[variant] || palettes.wood;
  const cornerLen = Math.min(cornerMax, Math.round(h * 0.34));
  const rivetInset = Math.round(cornerLen * 0.42);
  const rivetR = Math.max(4.2, Math.min(6.2, cornerLen * 0.145));
  const bw = 6;

  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" style="overflow:visible;${brightness !== 1 ? `filter:brightness(${brightness});` : ""}">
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
    </defs>
    <g>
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
              { d: `M 2 ${r} Q 2 2 ${r} 2 L ${cornerLen} 2 L ${cornerLen} ${Math.round(cornerLen * 0.65)} Q ${Math.round(cornerLen * 0.55)} ${Math.round(cornerLen * 0.55)} ${Math.round(cornerLen * 0.65)} ${cornerLen} L 2 ${cornerLen} Z`, rx: rivetInset, ry: rivetInset },
              { d: `M ${w - 2} ${r} Q ${w - 2} 2 ${w - r} 2 L ${w - cornerLen} 2 L ${w - cornerLen} ${Math.round(cornerLen * 0.65)} Q ${w - Math.round(cornerLen * 0.55)} ${Math.round(cornerLen * 0.55)} ${w - Math.round(cornerLen * 0.65)} ${cornerLen} L ${w - 2} ${cornerLen} Z`, rx: w - rivetInset, ry: rivetInset },
              { d: `M 2 ${h - r} Q 2 ${h - 2} ${r} ${h - 2} L ${cornerLen} ${h - 2} L ${cornerLen} ${h - Math.round(cornerLen * 0.65)} Q ${Math.round(cornerLen * 0.55)} ${h - Math.round(cornerLen * 0.55)} ${Math.round(cornerLen * 0.65)} ${h - cornerLen} L 2 ${h - cornerLen} Z`, rx: rivetInset, ry: h - rivetInset },
              { d: `M ${w - 2} ${h - r} Q ${w - 2} ${h - 2} ${w - r} ${h - 2} L ${w - cornerLen} ${h - 2} L ${w - cornerLen} ${h - Math.round(cornerLen * 0.65)} Q ${w - Math.round(cornerLen * 0.55)} ${h - Math.round(cornerLen * 0.55)} ${w - Math.round(cornerLen * 0.65)} ${h - cornerLen} L ${w - 2} ${h - cornerLen} Z`, rx: w - rivetInset, ry: h - rivetInset },
            ]
              .map(
                (b) => `
          <path d="${b.d}" fill="url(#${id}_iron)" stroke="#1b120e" stroke-width="5" stroke-linejoin="round"/>
          <circle cx="${b.rx}" cy="${b.ry}" r="${rivetR}" fill="#7c8594" stroke="#1b120e" stroke-width="3"/>
          <circle cx="${b.rx - 1.3}" cy="${b.ry - 1.3}" r="${rivetR * 0.35}" fill="#cfd6e2"/>
        `,
              )
              .join("")
          : ""
      }
    </g>
  </svg>`;
}

function cartoonTextSvg({ text, w, h, fontSize, y = null, x = null, anchor = "middle", fillTop = "#fffdf2", fillBot = "#ffe184", strokeW = 12, id = "t", letterSpacing = 1.5 }) {
  const cy = y !== null ? y : Math.round(h * 0.66);
  const cx = x !== null ? x : w / 2;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" style="overflow:visible">
    <defs>
      <linearGradient id="${id}_grad" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="${fillTop}"/>
        <stop offset="55%" stop-color="${fillTop}"/>
        <stop offset="100%" stop-color="${fillBot}"/>
      </linearGradient>
    </defs>
    <text x="${cx}" y="${cy + 4}" text-anchor="${anchor}" font-family="RubikGame, sans-serif" font-weight="800" font-size="${fontSize}" letter-spacing="${letterSpacing}" fill="#1c1008" stroke="#1c1008" stroke-width="${strokeW}" stroke-linejoin="round" paint-order="stroke fill">${text}</text>
    <text x="${cx}" y="${cy}" text-anchor="${anchor}" font-family="RubikGame, sans-serif" font-weight="800" font-size="${fontSize}" letter-spacing="${letterSpacing}" fill="url(#${id}_grad)" stroke="#1c1008" stroke-width="${strokeW}" stroke-linejoin="round" paint-order="stroke fill">${text}</text>
  </svg>`;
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
  .txt {
    font-family: "RubikGame", sans-serif;
    font-weight: 800;
    color: #fff8e8;
    text-shadow:
      -2.5px -2.5px 0 #1c1008,
       2.5px -2.5px 0 #1c1008,
      -2.5px  2.5px 0 #1c1008,
       2.5px  2.5px 0 #1c1008,
       0px    4px   0 #1c1008;
  }
</style>
</head>
<body><div class="stage">${body}</div></body>
</html>`;
}

const workDir = mkdtempSync(join(tmpdir(), "three-pigs-defeat-ui-"));

async function renderPng(name, w, h, html, outFile) {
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

// 1. Главная доска поражения (952×760: тело 920×724 + тень 16px сбоку, 10px сверху, 26px снизу)
{
  const PAD_X = 16;
  const PAD_TOP = 10;
  const PAD_BOT = 26;
  const BW = 920;
  const BH = 724;
  const W = BW + PAD_X * 2;
  const H = BH + PAD_TOP + PAD_BOT;

  await renderPng(
    "defeat_panel",
    W,
    H,
    wrapHtml(
      W,
      H,
      `
      <div style="position:absolute;left:${PAD_X}px;top:${PAD_TOP}px;width:${BW}px;height:${BH}px;filter:drop-shadow(0 12px 10px rgba(20,11,6,0.56));">
        ${woodPlaqueSvg({ w: BW, h: BH, r: 34, variant: "darkWood", ironCorners: true, id: "def_board" })}

        <!-- Врезной заголовок ВЫ ПРОИГРАЛИ -->
        <svg width="840" height="108" viewBox="0 0 840 108" style="position:absolute;left:40px;top:36px;">
          <defs>
            <linearGradient id="hdr_bg" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#4d1a14"/>
              <stop offset="100%" stop-color="#2c100c"/>
            </linearGradient>
          </defs>
          <rect x="3" y="3" width="834" height="102" rx="20" fill="url(#hdr_bg)" stroke="#1b120e" stroke-width="5"/>
          <rect x="10" y="10" width="820" height="88" rx="14" fill="none" stroke="#e06b50" stroke-opacity="0.34" stroke-width="3"/>
        </svg>
        <div style="position:absolute;left:40px;top:36px;width:840px;height:108px;">
          ${cartoonTextSvg({ text: "ВЫ ПРОИГРАЛИ", w: 840, h: 108, fontSize: 56, y: 74, fillTop: "#fffaf0", fillBot: "#ffb085", strokeW: 13, id: "def_hdr", letterSpacing: 2.5 })}
        </div>

        <!-- Кованый разделитель -->
        <svg width="840" height="22" viewBox="0 0 840 22" style="position:absolute;left:40px;top:160px;">
          <rect x="2" y="4" width="836" height="14" rx="7" fill="#464d59" stroke="#1b120e" stroke-width="4"/>
          <circle cx="24" cy="11" r="4.5" fill="#8b94a3" stroke="#1b120e" stroke-width="2.5"/>
          <circle cx="816" cy="11" r="4.5" fill="#8b94a3" stroke="#1b120e" stroke-width="2.5"/>
        </svg>

        <!-- Строка 1 (главная): Добыто монет -->
        <div style="position:absolute;left:60px;top:200px;width:800px;height:122px;">
          <svg width="800" height="122" viewBox="0 0 800 122" style="position:absolute;inset:0;">
            <defs>
              <linearGradient id="coin_row_bg" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stop-color="#3c2210"/>
                <stop offset="100%" stop-color="#29160a"/>
              </linearGradient>
            </defs>
            <rect x="3" y="3" width="794" height="116" rx="20" fill="url(#coin_row_bg)" stroke="#1b120e" stroke-width="5"/>
            <rect x="9" y="9" width="782" height="104" rx="15" fill="none" stroke="#f5c23b" stroke-opacity="0.50" stroke-width="3"/>
          </svg>
          <div style="position:absolute;left:26px;top:22px;width:78px;height:78px;">${pigCoinSvg(78)}</div>
          <div class="txt" style="position:absolute;left:122px;top:22px;font-size:34px;line-height:1.15;color:#fff8e8;">Добыто монет</div>
        </div>

        <!-- Строка 2: Дошли до -->
        <div style="position:absolute;left:60px;top:352px;width:800px;height:86px;">
          <svg width="800" height="86" viewBox="0 0 800 86" style="position:absolute;inset:0;">
            <rect x="3" y="3" width="794" height="80" rx="18" fill="#2b170c" fill-opacity="0.88" stroke="#1b120e" stroke-width="4.5"/>
            <rect x="8.5" y="8.5" width="783" height="69" rx="13" fill="none" stroke="#b97b42" stroke-opacity="0.24" stroke-width="2.5"/>
          </svg>
          <div style="position:absolute;left:34px;top:11px;width:62px;height:66px;">${houseShieldSvg(62)}</div>
          <div class="txt" style="position:absolute;left:122px;top:24px;font-size:30px;color:#f5e6cc;">Результат</div>
        </div>

        <!-- Строка 3: Побеждено волков -->
        <div style="position:absolute;left:60px;top:454px;width:800px;height:86px;">
          <svg width="800" height="86" viewBox="0 0 800 86" style="position:absolute;inset:0;">
            <rect x="3" y="3" width="794" height="80" rx="18" fill="#2b170c" fill-opacity="0.88" stroke="#1b120e" stroke-width="4.5"/>
            <rect x="8.5" y="8.5" width="783" height="69" rx="13" fill="none" stroke="#b97b42" stroke-opacity="0.24" stroke-width="2.5"/>
          </svg>
          <div style="position:absolute;left:33px;top:11px;width:64px;height:64px;">${wolfBadgeSvg(64)}</div>
          <div class="txt" style="position:absolute;left:122px;top:24px;font-size:30px;color:#f5e6cc;">Побеждено волков</div>
        </div>
      </div>
      `,
    ),
    "defeat_panel.png",
  );
}

// 1б. Главная доска победы в раунде (952×760: тело 920×724 + тень)
{
  const PAD_X = 16;
  const PAD_TOP = 10;
  const PAD_BOT = 26;
  const BW = 920;
  const BH = 724;
  const W = BW + PAD_X * 2;
  const H = BH + PAD_TOP + PAD_BOT;

  await renderPng(
    "victory_panel",
    W,
    H,
    wrapHtml(
      W,
      H,
      `
      <div style="position:absolute;left:${PAD_X}px;top:${PAD_TOP}px;width:${BW}px;height:${BH}px;filter:drop-shadow(0 12px 10px rgba(20,11,6,0.56));">
        ${woodPlaqueSvg({ w: BW, h: BH, r: 34, variant: "darkWood", ironCorners: true, id: "vic_board" })}

        <!-- Врезной заголовок УРОВЕНЬ ПРОЙДЕН! -->
        <svg width="840" height="108" viewBox="0 0 840 108" style="position:absolute;left:40px;top:36px;">
          <defs>
            <linearGradient id="vic_hdr_bg" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#35721d"/>
              <stop offset="100%" stop-color="#1d4411"/>
            </linearGradient>
          </defs>
          <rect x="3" y="3" width="834" height="102" rx="20" fill="url(#vic_hdr_bg)" stroke="#1b120e" stroke-width="5"/>
          <rect x="10" y="10" width="820" height="88" rx="14" fill="none" stroke="#f5d259" stroke-opacity="0.48" stroke-width="3"/>
        </svg>
        <div style="position:absolute;left:40px;top:36px;width:840px;height:108px;">
          ${cartoonTextSvg({ text: "УРОВЕНЬ ПРОЙДЕН!", w: 840, h: 108, fontSize: 50, y: 72, fillTop: "#fffef4", fillBot: "#ffe074", strokeW: 13, id: "vic_hdr", letterSpacing: 2 })}
        </div>

        <!-- Кованый разделитель -->
        <svg width="840" height="22" viewBox="0 0 840 22" style="position:absolute;left:40px;top:160px;">
          <rect x="2" y="4" width="836" height="14" rx="7" fill="#464d59" stroke="#1b120e" stroke-width="4"/>
          <circle cx="24" cy="11" r="4.5" fill="#8b94a3" stroke="#1b120e" stroke-width="2.5"/>
          <circle cx="816" cy="11" r="4.5" fill="#8b94a3" stroke="#1b120e" stroke-width="2.5"/>
        </svg>

        <!-- Строка 1 (главная): Добыто монет -->
        <div style="position:absolute;left:60px;top:200px;width:800px;height:122px;">
          <svg width="800" height="122" viewBox="0 0 800 122" style="position:absolute;inset:0;">
            <defs>
              <linearGradient id="vic_coin_row_bg" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stop-color="#3c2210"/>
                <stop offset="100%" stop-color="#29160a"/>
              </linearGradient>
            </defs>
            <rect x="3" y="3" width="794" height="116" rx="20" fill="url(#vic_coin_row_bg)" stroke="#1b120e" stroke-width="5"/>
            <rect x="9" y="9" width="782" height="104" rx="15" fill="none" stroke="#f5c23b" stroke-opacity="0.50" stroke-width="3"/>
          </svg>
          <div style="position:absolute;left:26px;top:22px;width:78px;height:78px;">${pigCoinSvg(78)}</div>
          <div class="txt" style="position:absolute;left:122px;top:22px;font-size:34px;line-height:1.15;color:#fff8e8;">Добыто монет</div>
        </div>

        <!-- Строка 2: Пройден уровень -->
        <div style="position:absolute;left:60px;top:352px;width:800px;height:86px;">
          <svg width="800" height="86" viewBox="0 0 800 86" style="position:absolute;inset:0;">
            <rect x="3" y="3" width="794" height="80" rx="18" fill="#2b170c" fill-opacity="0.88" stroke="#1b120e" stroke-width="4.5"/>
            <rect x="8.5" y="8.5" width="783" height="69" rx="13" fill="none" stroke="#b97b42" stroke-opacity="0.24" stroke-width="2.5"/>
          </svg>
          <div style="position:absolute;left:34px;top:11px;width:62px;height:66px;">${houseShieldSvg(62)}</div>
          <div class="txt" style="position:absolute;left:122px;top:24px;font-size:30px;color:#f5e6cc;">Пройден уровень</div>
        </div>

        <!-- Строка 3: Побеждено волков -->
        <div style="position:absolute;left:60px;top:454px;width:800px;height:86px;">
          <svg width="800" height="86" viewBox="0 0 800 86" style="position:absolute;inset:0;">
            <rect x="3" y="3" width="794" height="80" rx="18" fill="#2b170c" fill-opacity="0.88" stroke="#1b120e" stroke-width="4.5"/>
            <rect x="8.5" y="8.5" width="783" height="69" rx="13" fill="none" stroke="#b97b42" stroke-opacity="0.24" stroke-width="2.5"/>
          </svg>
          <div style="position:absolute;left:33px;top:11px;width:64px;height:64px;">${wolfBadgeSvg(64)}</div>
          <div class="txt" style="position:absolute;left:122px;top:24px;font-size:30px;color:#f5e6cc;">Побеждено волков</div>
        </div>
      </div>
      `,
    ),
    "victory_panel.png",
  );
}

// 2б. Значок трофея «+1 КЛЫК» на экране победы (176×44 с тенью)
await renderPng(
  "victory_fang_badge",
  176,
  44,
  wrapHtml(
    176,
    44,
    `
    <div style="position:absolute;left:4px;top:2px;width:168px;height:36px;filter:drop-shadow(0 3px 3px rgba(20,11,6,0.52));">
      <svg width="168" height="36" viewBox="0 0 168 36" style="overflow:visible;">
        <defs>
          <linearGradient id="fg_bg" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#ffe159"/>
            <stop offset="100%" stop-color="#e39414"/>
          </linearGradient>
        </defs>
        <rect x="2" y="2" width="164" height="32" rx="16" fill="url(#fg_bg)" stroke="#1b120e" stroke-width="4"/>
        <path d="M 20 8 C 28 8 33 15 30 28 C 25 24 20 19 18 11 Z" fill="#fffdf2" stroke="#1b120e" stroke-width="2.6" stroke-linejoin="round"/>
        <text x="98" y="24.5" text-anchor="middle" font-family="RubikGame, sans-serif" font-weight="800" font-size="18" letter-spacing="1" fill="#fffdf0" stroke="#1c1008" stroke-width="5.5" stroke-linejoin="round" paint-order="stroke fill">+1 КЛЫК</text>
      </svg>
    </div>
    `,
  ),
  "victory_fang_badge.png",
);

// 3б. Второстепенная кнопка «ДАЛЬШЕ» на экране победы (316×122)
async function renderNextBtn(fileName, { brightness = 1, shiftY = 0, id = "nb" }) {
  const bw = 296;
  const bh = 102;
  const px = 10;
  const pt = 6;
  const pb = 14;
  const w = bw + px * 2;
  const h = bh + pt + pb;
  await renderPng(
    id,
    w,
    h,
    wrapHtml(
      w,
      h,
      `
      <div style="position:absolute;left:${px}px;top:${pt + shiftY}px;width:${bw}px;height:${bh}px;filter:drop-shadow(0 ${Math.max(2, 8 - shiftY)}px 5px rgba(20,11,6,0.52));">
        ${woodPlaqueSvg({ w: bw, h: bh, r: 22, variant: "wood", ironCorners: true, cornerMax: 30, id, brightness })}
        <svg width="${bw}" height="${bh}" viewBox="0 0 ${bw} ${bh}" style="position:absolute;inset:0;overflow:visible;">
          <g transform="translate(46, 33)">
            <polygon points="2,6 26,20 2,34" fill="#1c1008" stroke="#1c1008" stroke-width="6.5" stroke-linejoin="round"/>
            <polygon points="2,2 26,16 2,30" fill="#ffe599" stroke="#1c1008" stroke-width="4.5" stroke-linejoin="round"/>
          </g>
          <text x="168" y="66" text-anchor="middle" font-family="RubikGame, sans-serif" font-weight="800" font-size="34" letter-spacing="1.2" fill="#1c1008" stroke="#1c1008" stroke-width="9.5" stroke-linejoin="round" paint-order="stroke fill">ДАЛЬШЕ</text>
          <text x="168" y="62" text-anchor="middle" font-family="RubikGame, sans-serif" font-weight="800" font-size="34" letter-spacing="1.2" fill="#fff7e2" stroke="#1c1008" stroke-width="9.5" stroke-linejoin="round" paint-order="stroke fill">ДАЛЬШЕ</text>
        </svg>
      </div>
      `,
    ),
    fileName,
  );
}

await renderNextBtn("victory_next_btn.png", { brightness: 1, shiftY: 0, id: "nb_norm" });
await renderNextBtn("victory_next_btn_hover.png", { brightness: 1.12, shiftY: -1, id: "nb_hov" });
await renderNextBtn("victory_next_btn_pressed.png", { brightness: 0.87, shiftY: 3, id: "nb_prs" });

// 2. Значок «★ РЕКОРД!» (162×44 с тенью)
await renderPng(
  "defeat_record_badge",
  162,
  44,
  wrapHtml(
    162,
    44,
    `
    <div style="position:absolute;left:4px;top:2px;width:154px;height:36px;filter:drop-shadow(0 3px 3px rgba(20,11,6,0.52));">
      <svg width="154" height="36" viewBox="0 0 154 36" style="overflow:visible;">
        <defs>
          <linearGradient id="rec_g" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#ffe159"/>
            <stop offset="100%" stop-color="#e39414"/>
          </linearGradient>
        </defs>
        <rect x="2" y="2" width="150" height="32" rx="16" fill="url(#rec_g)" stroke="#1b120e" stroke-width="4"/>
        <polygon points="24,9 26.8,14.7 33,15.6 28.5,20 29.6,26.2 24,23.2 18.4,26.2 19.5,20 15,15.6 21.2,14.7" fill="#fffdf0" stroke="#1b120e" stroke-width="2.2" stroke-linejoin="round"/>
        <text x="89" y="24.5" text-anchor="middle" font-family="RubikGame, sans-serif" font-weight="800" font-size="18" letter-spacing="1" fill="#fffdf0" stroke="#1c1008" stroke-width="5.5" stroke-linejoin="round" paint-order="stroke fill">РЕКОРД!</text>
      </svg>
    </div>
    `,
  ),
  "defeat_record_badge.png",
);

// 3. Второстепенная кнопка «ЕЩЁ РАЗ» (316×122: тело 296×102 + тень 10px сбоку, 6px сверху, 14px снизу)
async function renderRetryBtn(fileName, { brightness = 1, shiftY = 0, id = "rb" }) {
  const bw = 296;
  const bh = 102;
  const px = 10;
  const pt = 6;
  const pb = 14;
  const w = bw + px * 2;
  const h = bh + pt + pb;
  await renderPng(
    id,
    w,
    h,
    wrapHtml(
      w,
      h,
      `
      <div style="position:absolute;left:${px}px;top:${pt + shiftY}px;width:${bw}px;height:${bh}px;filter:drop-shadow(0 ${Math.max(2, 8 - shiftY)}px 5px rgba(20,11,6,0.52));">
        ${woodPlaqueSvg({ w: bw, h: bh, r: 22, variant: "wood", ironCorners: true, cornerMax: 30, id, brightness })}
        <svg width="${bw}" height="${bh}" viewBox="0 0 ${bw} ${bh}" style="position:absolute;inset:0;overflow:visible;">
          <g transform="translate(38, 30)">
            <path d="M 30 15 A 12.5 12.5 0 1 0 28 26" fill="none" stroke="#1c1008" stroke-width="10" stroke-linecap="round"/>
            <path d="M 30 15 A 12.5 12.5 0 1 0 28 26" fill="none" stroke="#ffe599" stroke-width="5" stroke-linecap="round"/>
            <polygon points="32,6 35,19 21,16" fill="#ffe599" stroke="#1c1008" stroke-width="3.8" stroke-linejoin="round"/>
          </g>
          <text x="172" y="66" text-anchor="middle" font-family="RubikGame, sans-serif" font-weight="800" font-size="33" letter-spacing="1" fill="#1c1008" stroke="#1c1008" stroke-width="9.5" stroke-linejoin="round" paint-order="stroke fill">ЕЩЁ РАЗ</text>
          <text x="172" y="62" text-anchor="middle" font-family="RubikGame, sans-serif" font-weight="800" font-size="33" letter-spacing="1" fill="#fff7e2" stroke="#1c1008" stroke-width="9.5" stroke-linejoin="round" paint-order="stroke fill">ЕЩЁ РАЗ</text>
        </svg>
      </div>
      `,
    ),
    fileName,
  );
}

await renderRetryBtn("defeat_retry_btn.png", { brightness: 1, shiftY: 0, id: "rb_norm" });
await renderRetryBtn("defeat_retry_btn_hover.png", { brightness: 1.12, shiftY: -1, id: "rb_hov" });
await renderRetryBtn("defeat_retry_btn_pressed.png", { brightness: 0.87, shiftY: 3, id: "rb_prs" });

// 4. Главная зелёная кнопка «УЛУЧШЕНИЯ» (500×130: тело 480×110 + тень 10px сбоку, 6px сверху, 14px снизу)
async function renderUpgradesBtn(fileName, { brightness = 1, shiftY = 0, arrowFill = "#ffe97a", id = "ub" }) {
  const bw = 480;
  const bh = 110;
  const px = 10;
  const pt = 6;
  const pb = 14;
  const w = bw + px * 2;
  const h = bh + pt + pb;
  await renderPng(
    id,
    w,
    h,
    wrapHtml(
      w,
      h,
      `
      <div style="position:absolute;left:${px}px;top:${pt + shiftY}px;width:${bw}px;height:${bh}px;filter:drop-shadow(0 ${Math.max(2, 8 - shiftY)}px 5px rgba(20,11,6,0.52));">
        ${woodPlaqueSvg({ w: bw, h: bh, r: 24, variant: "green", ironCorners: true, cornerMax: 32, id, brightness })}
        <svg width="${bw}" height="${bh}" viewBox="0 0 ${bw} ${bh}" style="position:absolute;inset:0;overflow:visible;">
          <defs>
            <linearGradient id="${id}_tg" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#ffffff"/>
              <stop offset="60%" stop-color="#f7ffea"/>
              <stop offset="100%" stop-color="#d6ffa8"/>
            </linearGradient>
          </defs>
          <g transform="translate(50, 32)">
            <polygon points="19,3 35,21 26,21 26,41 12,41 12,21 3,21" fill="#1c1008" stroke="#1c1008" stroke-width="6.5" stroke-linejoin="round" transform="translate(0,4)"/>
            <polygon points="19,3 35,21 26,21 26,41 12,41 12,21 3,21" fill="${arrowFill}" stroke="#1c1008" stroke-width="5" stroke-linejoin="round"/>
          </g>
          <text x="266" y="73" text-anchor="middle" font-family="RubikGame, sans-serif" font-weight="800" font-size="42" letter-spacing="1.5" fill="#1c1008" stroke="#1c1008" stroke-width="11" stroke-linejoin="round" paint-order="stroke fill">УЛУЧШЕНИЯ</text>
          <text x="266" y="68" text-anchor="middle" font-family="RubikGame, sans-serif" font-weight="800" font-size="42" letter-spacing="1.5" fill="url(#${id}_tg)" stroke="#1c1008" stroke-width="11" stroke-linejoin="round" paint-order="stroke fill">УЛУЧШЕНИЯ</text>
        </svg>
      </div>
      `,
    ),
    fileName,
  );
}

await renderUpgradesBtn("defeat_upgrades_btn.png", { brightness: 1, shiftY: 0, arrowFill: "#ffe97a", id: "ub_norm" });
await renderUpgradesBtn("defeat_upgrades_btn_hover.png", { brightness: 1.11, shiftY: -1, arrowFill: "#fff5ad", id: "ub_hov" });
await renderUpgradesBtn("defeat_upgrades_btn_pressed.png", { brightness: 0.87, shiftY: 3, arrowFill: "#e8ca58", id: "ub_prs" });

// 5. Вывеска заголовка экрана улучшений «УЛУЧШЕНИЯ» (624×126: тело 600×104 + тень)
await renderPng(
  "upgrades_header",
  624,
  126,
  wrapHtml(
    624,
    126,
    `
    <div style="position:absolute;left:12px;top:6px;width:600px;height:104px;filter:drop-shadow(0 8px 6px rgba(20,11,6,0.52));">
      ${woodPlaqueSvg({ w: 600, h: 104, r: 26, variant: "darkWood", ironCorners: true, cornerMax: 32, id: "upg_hdr_pl" })}
      <div style="position:absolute;inset:0;">
        ${cartoonTextSvg({ text: "УЛУЧШЕНИЯ", w: 600, h: 104, fontSize: 52, y: 70, fillTop: "#fffef5", fillBot: "#ffd45c", strokeW: 13, id: "upg_hdr_t", letterSpacing: 3 })}
      </div>
    </div>
    `,
  ),
  "upgrades_header.png",
);

// 6. Центральная карточка-заглушка «ДЕРЕВО РАЗВИТИЯ» (852×394: тело 820×360 + тень)
await renderPng(
  "upgrades_stub_panel",
  852,
  394,
  wrapHtml(
    852,
    394,
    `
    <div style="position:absolute;left:16px;top:10px;width:820px;height:360px;filter:drop-shadow(0 12px 10px rgba(20,11,6,0.56));">
      ${woodPlaqueSvg({ w: 820, h: 360, r: 34, variant: "darkWood", ironCorners: true, id: "upg_stub" })}
      <svg width="740" height="280" viewBox="0 0 740 280" style="position:absolute;left:40px;top:40px;">
        <rect x="4" y="4" width="732" height="272" rx="22" fill="#29160b" fill-opacity="0.72" stroke="#1b120e" stroke-width="4.5"/>
        <rect x="14" y="14" width="712" height="252" rx="16" fill="none" stroke="#c8894c" stroke-opacity="0.34" stroke-width="3" stroke-dasharray="14 10"/>
      </svg>
      <div style="position:absolute;left:40px;top:98px;width:740px;text-align:center;">
        ${cartoonTextSvg({ text: "ДЕРЕВО РАЗВИТИЯ", w: 740, h: 64, fontSize: 42, y: 46, fillTop: "#fffdf2", fillBot: "#ffe082", strokeW: 10, id: "stub_t1", letterSpacing: 2 })}
      </div>
      <div class="txt" style="position:absolute;left:90px;top:186px;width:640px;text-align:center;font-size:28px;line-height:1.45;color:#f3dfc0;">
        Здесь появится дерево улучшений<br/>домика, котла и обороны
      </div>
    </div>
    `,
  ),
  "upgrades_stub_panel.png",
);

// 7. Кнопка «▶ В БОЙ» на экране улучшений (440×134: тело 420×114 + тень)
async function renderBattleBtn(fileName, { brightness = 1, shiftY = 0, arrowFill = "#ffe97a", id = "btl" }) {
  const bw = 420;
  const bh = 114;
  const px = 10;
  const pt = 6;
  const pb = 14;
  const w = bw + px * 2;
  const h = bh + pt + pb;
  await renderPng(
    id,
    w,
    h,
    wrapHtml(
      w,
      h,
      `
      <div style="position:absolute;left:${px}px;top:${pt + shiftY}px;width:${bw}px;height:${bh}px;filter:drop-shadow(0 ${Math.max(2, 8 - shiftY)}px 5px rgba(20,11,6,0.52));">
        ${woodPlaqueSvg({ w: bw, h: bh, r: 26, variant: "green", ironCorners: true, cornerMax: 34, id, brightness })}
        <svg width="${bw}" height="${bh}" viewBox="0 0 ${bw} ${bh}" style="position:absolute;inset:0;overflow:visible;">
          <defs>
            <linearGradient id="${id}_tg" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#ffffff"/>
              <stop offset="60%" stop-color="#f7ffea"/>
              <stop offset="100%" stop-color="#d6ffa8"/>
            </linearGradient>
          </defs>
          <g transform="translate(88, 35)">
            <polygon points="4,8 34,25 4,42" fill="#1c1008" stroke="#1c1008" stroke-width="7" stroke-linejoin="round"/>
            <polygon points="4,4 34,21 4,38" fill="${arrowFill}" stroke="#1c1008" stroke-width="6" stroke-linejoin="round"/>
          </g>
          <text x="234" y="79" text-anchor="middle" font-family="RubikGame, sans-serif" font-weight="800" font-size="54" letter-spacing="3" fill="#1c1008" stroke="#1c1008" stroke-width="13" stroke-linejoin="round" paint-order="stroke fill">В БОЙ</text>
          <text x="234" y="74" text-anchor="middle" font-family="RubikGame, sans-serif" font-weight="800" font-size="54" letter-spacing="3" fill="url(#${id}_tg)" stroke="#1c1008" stroke-width="13" stroke-linejoin="round" paint-order="stroke fill">В БОЙ</text>
        </svg>
      </div>
      `,
    ),
    fileName,
  );
}

await renderBattleBtn("upgrades_battle_btn.png", { brightness: 1, shiftY: 0, arrowFill: "#ffe97a", id: "btl_norm" });
await renderBattleBtn("upgrades_battle_btn_hover.png", { brightness: 1.11, shiftY: -1, arrowFill: "#fff5ad", id: "btl_hov" });
await renderBattleBtn("upgrades_battle_btn_pressed.png", { brightness: 0.87, shiftY: 3, arrowFill: "#e8ca58", id: "btl_prs" });

rmSync(workDir, { recursive: true, force: true });
console.log("Defeat & upgrades stub UI assets built in", OUT);
