import { execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
function resolveFfmpegPath() {
  try {
    const candidate = require("../../tools/art/node_modules/ffmpeg-static/index.js");
    if (typeof candidate === "string" && candidate.length > 0) {
      return candidate;
    }
  } catch {
    // Fallback to system ffmpeg on PATH when tools/art dependencies are absent.
  }
  return "ffmpeg";
}
const ffmpegPath = resolveFfmpegPath();

// Звуки «Трёх поросят»: натяжение и выстрел — из `pig_shoot_v4.mp4` и `pig_bow_far_v1.mp4`,
// глухой удар по волку — из сухого импульса `wolf_run.mp4`, удары волков по хижине — живые
// удары по дереву и огню из `brute_attack_v3.mp4`, `brute_attack.mp4` и `wolf_torch_attack.mp4`,
// вдох и порыв ветра босса — из `boss_blow.mp4`, кипение и опрокидывание котла — из
// `cauldron_pour_v2.mp4`, обрушение соломенной хижины — из `hut_collapse_v1.mp4`, фанфары победы
// и поражения — из `music/level_win_raw.mp3` и `music/level_lose_raw.mp3`.
// Запуск: `node art/three-pigs/sounds.mjs` из корня репозитория.

const RATE = 44100;
const MAX_WAV_SEC = 5;
const MAX_WAV_SAMPLES = MAX_WAV_SEC * RATE;
const here = dirname(fileURLToPath(import.meta.url));
const pigVideo = resolve(here, "pig/raw/pig_shoot_v4.mp4");
const pigBowVideo = resolve(here, "pig/raw/pig_bow_far_v1.mp4");
const wolfRunVideo = resolve(here, "wolf/raw/wolf_run.mp4");
const bruteHitLightVideo = resolve(here, "wolf-brute/raw/brute_attack_v3.mp4");
const bruteHitHeavyVideo = resolve(here, "wolf-brute/raw/brute_attack.mp4");
const torchAttackVideo = resolve(here, "wolf-torch/raw/wolf_torch_attack.mp4");
const bossBlowVideo = resolve(here, "boss/raw/boss_blow.mp4");
const cauldronPourVideo = resolve(here, "cauldron/raw/cauldron_pour_v2.mp4");
const hutCollapseVideo = resolve(here, "straw-hut/raw/hut_collapse_v1.mp4");
const levelWinAudio = resolve(here, "music/level_win_raw.mp3");
const levelLoseAudio = resolve(here, "music/level_lose_raw.mp3");
const outDir = resolve(here, "../../games/three-pigs/sounds");

function makeRng(seed) {
  let state = seed >>> 0;
  return () => {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    return state / 0x80000000 - 1;
  };
}

function extractMonoFloat(videoPath, extraArgs = []) {
  const pcm = execFileSync(
    ffmpegPath,
    ["-v", "error", "-i", videoPath, ...extraArgs, "-vn", "-ac", "1", "-ar", String(RATE), "-f", "s16le", "pipe:1"],
    { maxBuffer: 64 * 1024 * 1024 },
  );
  const count = Math.floor(pcm.length / 2);
  if (count === 0) {
    throw new Error(`ffmpeg вернул пустую звуковую дорожку для ${videoPath}`);
  }
  const out = new Float64Array(count);
  for (let i = 0; i < count; i++) {
    out[i] = pcm.readInt16LE(i * 2) / 32768;
  }
  return out;
}

function highpass(input, hz) {
  const out = new Float64Array(input.length);
  const rc = 1 / (2 * Math.PI * hz);
  const dt = 1 / RATE;
  const alpha = rc / (rc + dt);
  let prevY = 0;
  let prevX = 0;
  for (let i = 0; i < input.length; i++) {
    const x = input[i];
    const y = alpha * (prevY + x - prevX);
    out[i] = y;
    prevX = x;
    prevY = y;
  }
  return out;
}

function biquadBandpass(input, hz, q) {
  const out = new Float64Array(input.length);
  const w = (2 * Math.PI * hz) / RATE;
  const alpha = Math.sin(w) / (2 * q);
  const a0 = 1 + alpha;
  const b0 = alpha / a0;
  const b2 = -alpha / a0;
  const a1 = (-2 * Math.cos(w)) / a0;
  const a2 = (1 - alpha) / a0;
  let x1 = 0;
  let x2 = 0;
  let y1 = 0;
  let y2 = 0;
  for (let i = 0; i < input.length; i++) {
    const x = input[i];
    const y = b0 * x + b2 * x2 - a1 * y1 - a2 * y2;
    x2 = x1;
    x1 = x;
    y2 = y1;
    y1 = y;
    out[i] = y;
  }
  return out;
}

function biquadLowpass(input, hz, q = 0.707) {
  const out = new Float64Array(input.length);
  const w = (2 * Math.PI * hz) / RATE;
  const cosw = Math.cos(w);
  const alpha = Math.sin(w) / (2 * q);
  const a0 = 1 + alpha;
  const b0 = ((1 - cosw) / 2) / a0;
  const b1 = (1 - cosw) / a0;
  const b2 = b0;
  const a1 = (-2 * cosw) / a0;
  const a2 = (1 - alpha) / a0;
  let x1 = 0;
  let x2 = 0;
  let y1 = 0;
  let y2 = 0;
  for (let i = 0; i < input.length; i++) {
    const x = input[i];
    const y = b0 * x + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2;
    x2 = x1;
    x1 = x;
    y2 = y1;
    y1 = y;
    out[i] = y;
  }
  return out;
}

function sliceAudio(source, startSec, endSec) {
  const a = Math.max(0, Math.round(startSec * RATE));
  const b = Math.min(source.length, Math.round(endSec * RATE));
  return source.slice(a, b);
}

function resampleRate(input, ratio) {
  const outLen = Math.max(1, Math.round(input.length / ratio));
  const out = new Float64Array(outLen);
  for (let i = 0; i < outLen; i++) {
    const srcPos = i * ratio;
    const idx = Math.floor(srcPos);
    const frac = srcPos - idx;
    const a = input[Math.min(idx, input.length - 1)];
    const b = input[Math.min(idx + 1, input.length - 1)];
    out[i] = a + (b - a) * frac;
  }
  return out;
}

function makeNoiseBurst({ dur, attack, decay, seed }) {
  const rng = makeRng(seed);
  const count = Math.round(dur * RATE);
  const out = new Float64Array(count);
  for (let i = 0; i < count; i++) {
    const t = i / RATE;
    out[i] = rng() * Math.min(1, t / attack) * Math.exp(-t / decay);
  }
  return out;
}

function addLowThump(out, { at = 0, dur, fStart, fEnd, curve, amp, decay, attack = 0.004 }) {
  const start = Math.round(at * RATE);
  const count = Math.min(out.length - start, Math.round(dur * RATE));
  let phase = 0;
  for (let i = 0; i < count; i++) {
    const t = i / RATE;
    const u = t / dur;
    const freq = fEnd + (fStart - fEnd) * Math.exp(-curve * u);
    phase += (2 * Math.PI * freq) / RATE;
    const env = Math.min(1, t / attack) * Math.exp(-t / decay);
    out[start + i] += amp * env * Math.sin(phase);
  }
}

function mixInto(out, layer, atSec, gain) {
  const start = Math.round(atSec * RATE);
  for (let i = 0; i < layer.length && start + i < out.length; i++) {
    out[start + i] += layer[i] * gain;
  }
}

function applyFades(samples, fadeInSec, fadeOutSec) {
  const out = Float64Array.from(samples);
  const fadeIn = Math.round(fadeInSec * RATE);
  const fadeOut = Math.round(fadeOutSec * RATE);
  for (let i = 0; i < out.length; i++) {
    let g = 1;
    if (i < fadeIn) g *= i / fadeIn;
    const tail = out.length - 1 - i;
    if (tail < fadeOut) g *= tail / fadeOut;
    out[i] *= g;
  }
  return out;
}

function shapeAndNormalize(samples, { peak, fadeInSec, fadeOutSec, softClip = 0 }) {
  const out = new Float64Array(samples.length);
  let maxAbs = 0;
  for (let i = 0; i < samples.length; i++) {
    const s = softClip > 0 ? Math.tanh(samples[i] * softClip) : samples[i];
    out[i] = s;
    const a = Math.abs(s);
    if (a > maxAbs) maxAbs = a;
  }
  if (maxAbs === 0) {
    throw new Error("Нельзя нормализовать тишину: выбранный фрагмент не содержит сигнала");
  }
  const scale = peak / maxAbs;
  for (let i = 0; i < out.length; i++) {
    out[i] *= scale;
  }
  return applyFades(out, fadeInSec, fadeOutSec);
}

function trimAndNormalize(mediaPath, { start, end, highpassHz, atempo = 0, peak, fadeInSec, fadeOutSec }) {
  const filters = [`atrim=start=${start}:end=${end}`, "asetpts=PTS-STARTPTS"];
  if (atempo > 0) {
    filters.push(`atempo=${atempo}`);
  }
  filters.push(`highpass=f=${highpassHz}`);
  const raw = extractMonoFloat(mediaPath, ["-af", filters.join(",")]);
  return shapeAndNormalize(raw, { peak, fadeInSec, fadeOutSec });
}

function makeSlingshotStretch(track) {
  // Третий дубль в pig_shoot_v4.mp4: чистый нарастающий скрип натянутой резинки (~0.385 с),
  // совпадает по длине с кадрами натяжения 7..15 анимации поросёнка при 21 кадр/с (0.381 с).
  const raw = highpass(sliceAudio(track, 4.93, 5.315), 90);
  return shapeAndNormalize(raw, { peak: 0.72, fadeInSec: 0.012, fadeOutSec: 0.028, softClip: 1.8 });
}

function makeSlingshotShoot(track) {
  // Третий дубль в pig_shoot_v4.mp4: плотный щелчок резинки и свист выпуска без фонового шума.
  const raw = highpass(sliceAudio(track, 5.442, 5.71), 65);
  return shapeAndNormalize(raw, { peak: 0.85, fadeInSec: 0.003, fadeOutSec: 0.035 });
}

function makeBowDraw(track) {
  // Третий дубль в pig_bow_far_v1.mp4: чистый нарастающий скрип дерева и натяжения тетивы (~0.32 с).
  const raw = highpass(sliceAudio(track, 3.12, 3.44), 90);
  return shapeAndNormalize(raw, { peak: 0.68, fadeInSec: 0.012, fadeOutSec: 0.025, softClip: 1.4 });
}

function makeBowShoot(track) {
  // Первый дубль в pig_bow_far_v1.mp4: чёткий звонкий спуск тетивы и свист стрелы без лишнего удара.
  const raw = highpass(sliceAudio(track, 1.065, 1.25), 75);
  return shapeAndNormalize(raw, { peak: 0.85, fadeInSec: 0.002, fadeOutSec: 0.03 });
}

function makeWolfHit(runTrack) {
  // Короткий глухой несильный удар без звонкого хвоста: чистый сухой импульс из wolf_run.mp4,
  // чуть пониженный по тону (0.76x) с двойным срезом верхов (480 Гц) и мягким затуханием.
  const raw = resampleRate(sliceAudio(runTrack, 1.332, 1.400), 0.76);
  const dull = biquadLowpass(biquadLowpass(highpass(raw, 50), 480), 480);
  return shapeAndNormalize(dull, { peak: 0.36, fadeInSec: 0.005, fadeOutSec: 0.035 });
}

function makeHutHit(videoPath) {
  // Живой плотный удар обычного волка по деревянной стене хижины из `brute_attack_v3.mp4`
  // (чистый деревянный удар без рычания, 1.04..1.42 с).
  return trimAndNormalize(videoPath, {
    start: 1.04,
    end: 1.42,
    highpassHz: 50,
    peak: 0.74,
    fadeInSec: 0.004,
    fadeOutSec: 0.055,
  });
}

function makeHutHitHeavy(videoPath) {
  // Живой тяжёлый сокрушительный удар большого волка и таранщика по дому с треском щепок
  // из `brute_attack.mp4` (чистый удар без рычания, 1.08..1.72 с).
  return trimAndNormalize(videoPath, {
    start: 1.08,
    end: 1.72,
    highpassHz: 42,
    peak: 0.84,
    fadeInSec: 0.004,
    fadeOutSec: 0.09,
  });
}

function makeHutHitFire(videoPath) {
  // Живой огненный замах и треск факела волка-поджигателя из `wolf_torch_attack.mp4`
  // (0.78..1.34 с, без голоса).
  return trimAndNormalize(videoPath, {
    start: 0.78,
    end: 1.34,
    highpassHz: 75,
    peak: 0.74,
    fadeInSec: 0.006,
    fadeOutSec: 0.07,
  });
}

function makeBossInhale(videoPath) {
  // Живой глубокий вдох Волка-Сдувателя из `boss_blow.mp4` (0.58..1.86 с, ~1.28 с — в такт
  // 1.33-секундной анимации вдоха босса).
  return trimAndNormalize(videoPath, {
    start: 0.58,
    end: 1.86,
    highpassHz: 60,
    peak: 0.70,
    fadeInSec: 0.04,
    fadeOutSec: 0.08,
  });
}

function makeBossBlow(videoPath) {
  // Живой мощный порыв ветра Волка-Сдувателя из `boss_blow.mp4` (1.96..3.76 с, ускорен на 1.2x
  // до ~1.50 с — ровно в темпе 1.52-секундной анимации дутья).
  return trimAndNormalize(videoPath, {
    start: 1.96,
    end: 3.76,
    atempo: 1.2,
    highpassHz: 45,
    peak: 0.82,
    fadeInSec: 0.02,
    fadeOutSec: 0.14,
  });
}

function applyEqualPowerFades(samples, fadeInSec, fadeOutSec) {
  const out = Float64Array.from(samples);
  const fadeIn = Math.round(fadeInSec * RATE);
  const fadeOut = Math.round(fadeOutSec * RATE);
  for (let i = 0; i < out.length; i++) {
    let g = 1;
    if (i < fadeIn) g *= Math.sin((i / fadeIn) * Math.PI * 0.5);
    const tail = out.length - 1 - i;
    if (tail < fadeOut) g *= Math.sin((tail / fadeOut) * Math.PI * 0.5);
    out[i] *= g;
  }
  return out;
}

function makeCauldronBoil(videoPath) {
  // Чистое бульканье кипятка из начала `cauldron_pour_v2.mp4` (0.10..1.00 с — с запасом до скрипа
  // верёвки, который начинается на ~1.05 с). Двойной срез низов (<160 Гц) и верхов (>1250 Гц) до
  // обрезки убирает фоновое шипение, гул и верхний треск, оставляя только пузырьки кипятка.
  // Равномощные края по 0.15 с бесшовно перекрываются при повторе раз в 0.75 с.
  const raw = extractMonoFloat(videoPath, [
    "-af",
    "highpass=f=160,highpass=f=160,lowpass=f=1250,lowpass=f=1250,atrim=start=0.10:end=1.00,asetpts=PTS-STARTPTS",
  ]);
  const normalized = shapeAndNormalize(raw, { peak: 0.055, fadeInSec: 0, fadeOutSec: 0 });
  return applyEqualPowerFades(normalized, 0.15, 0.15);
}

function makeCauldronPour(videoPath) {
  // Живой звук опрокидывания и выливания кипятка из `cauldron_pour_v2.mp4` (кадры 51..202:
  // рывок верёвки -> густой плеск и шипение пара -> возвратный стук пустого чугунка),
  // ускоренный ровно вдвое (`atempo=2.0` без сдвига тона) в такт 3-секундной игровой анимации.
  const raw = extractMonoFloat(videoPath, [
    "-af",
    "atrim=start=2.083:end=8.40,asetpts=PTS-STARTPTS,atempo=2.0,highpass=f=45",
  ]);
  return shapeAndNormalize(raw, { peak: 0.85, fadeInSec: 0.015, fadeOutSec: 0.14 });
}

function makeHutCollapse(videoPath) {
  // Живой звук обрушения соломенной хижины из `hut_collapse_v1.mp4` (кадры 22..75:
  // треск стропил -> испуганный визг поросёнка -> обвал соломы и досок + глухой удар чугунка -> шорох оседания)
  // ровно в темпе 2.25-секундной анимации с мягким хвостом оседания.
  const raw = extractMonoFloat(videoPath, [
    "-af",
    "atrim=start=0.875:end=3.25,asetpts=PTS-STARTPTS,highpass=f=40",
  ]);
  return shapeAndNormalize(raw, { peak: 0.88, fadeInSec: 0.015, fadeOutSec: 0.18 });
}

function makeUpgradeBuy() {
  // Короткий тёплый отклик покупки улучшения: плотный деревянный стук + двойной звон золотой монеты.
  const len = Math.round(RATE * 0.28);
  const out = new Float64Array(len);
  const rng = makeRng(20261210);
  for (let i = 0; i < len; i++) {
    const t = i / RATE;
    const woodEnv = Math.exp(-t * 52) * Math.min(1, t / 0.002);
    const wood = (Math.sin(2 * Math.PI * 240 * t) * 0.65 + Math.sin(2 * Math.PI * 410 * t) * 0.35 + rng() * 0.14) * woodEnv;
    const chime1Env = t >= 0.015 ? Math.exp(-(t - 0.015) * 18) * Math.min(1, (t - 0.015) / 0.003) : 0;
    const chime1 = (Math.sin(2 * Math.PI * 1046.5 * t) * 0.6 + Math.sin(2 * Math.PI * 2093 * t) * 0.28) * chime1Env;
    const chime2Env = t >= 0.075 ? Math.exp(-(t - 0.075) * 14) * Math.min(1, (t - 0.075) / 0.003) : 0;
    const chime2 = (Math.sin(2 * Math.PI * 1318.5 * t) * 0.65 + Math.sin(2 * Math.PI * 2637 * t) * 0.3) * chime2Env;
    out[i] = wood * 0.55 + chime1 * 0.42 + chime2 * 0.52;
  }
  return shapeAndNormalize(out, { peak: 0.65, fadeInSec: 0.002, fadeOutSec: 0.04 });
}

function makeLevelWin(audioPath) {
  // Классическая трубная фанфара победы из `music/level_win_raw.mp3` (финальная каденция
  // 16.46..21.15 с, 4.69 с — укладывается в лимит 5 с для WAV).
  return trimAndNormalize(audioPath, {
    start: 16.46,
    end: 21.15,
    highpassHz: 45,
    peak: 0.78,
    fadeInSec: 0.008,
    fadeOutSec: 0.15,
  });
}

function makeLevelLose(audioPath) {
  // Классическая медная отбивка поражения из `music/level_lose_raw.mp3` (нисходящая финальная
  // фраза 32.42..36.95 с, 4.53 с — укладывается в лимит 5 с для WAV).
  return trimAndNormalize(audioPath, {
    start: 32.42,
    end: 36.95,
    highpassHz: 45,
    peak: 0.78,
    fadeInSec: 0.02,
    fadeOutSec: 0.15,
  });
}

function makeTrapSnap() {
  // Резкий металлический щелчок захлопнувшегося капкана: удар стальных челюстей + короткий звон пружины.
  const len = Math.round(RATE * 0.24);
  const out = new Float64Array(len);
  const impact = biquadBandpass(makeNoiseBurst({ dur: 0.06, attack: 0.0005, decay: 0.012, seed: 20261215 }), 1850, 1.4);
  mixInto(out, impact, 0, 1.3);
  const clack = biquadBandpass(makeNoiseBurst({ dur: 0.045, attack: 0.0005, decay: 0.009, seed: 20261216 }), 3400, 2.2);
  mixInto(out, clack, 0.004, 1.0);
  addLowThump(out, { at: 0, dur: 0.09, fStart: 220, fEnd: 85, curve: 6.5, amp: 0.45, decay: 0.025, attack: 0.001 });
  const freqs = [620, 1140, 1790, 2520];
  for (let i = 0; i < len; i++) {
    const t = i / RATE;
    const env = Math.min(1, t / 0.0015) * Math.exp(-t / 0.055);
    let metal = 0;
    for (let k = 0; k < freqs.length; k++) {
      metal += Math.sin(2 * Math.PI * freqs[k] * t) * (0.28 / (k + 1));
    }
    out[i] += metal * env;
  }
  return shapeAndNormalize(biquadLowpass(out, 5600), { peak: 0.74, fadeInSec: 0.001, fadeOutSec: 0.045 });
}

function makeCritHit(runTrack) {
  // Плотный удар камня + короткий яркий звонкий отклик меткого выстрела.
  const len = Math.round(RATE * 0.19);
  const out = new Float64Array(len);
  const base = resampleRate(sliceAudio(runTrack, 1.332, 1.400), 0.9);
  mixInto(out, biquadLowpass(highpass(base, 65), 1100), 0, 1.15);
  addLowThump(out, { at: 0, dur: 0.08, fStart: 190, fEnd: 80, curve: 5.0, amp: 0.32, decay: 0.022, attack: 0.002 });
  for (let i = 0; i < len; i++) {
    const t = i / RATE;
    const env = Math.min(1, t / 0.002) * Math.exp(-t / 0.048);
    const ping = Math.sin(2 * Math.PI * 1180 * t) * 0.5 + Math.sin(2 * Math.PI * 1770 * t) * 0.3;
    out[i] += ping * env * 0.55;
  }
  return shapeAndNormalize(biquadLowpass(out, 4800), { peak: 0.62, fadeInSec: 0.002, fadeOutSec: 0.04 });
}

function encodeWav(samples) {
  const data = Buffer.alloc(samples.length * 2);
  for (let i = 0; i < samples.length; i++) {
    const clamped = Math.max(-1, Math.min(1, samples[i]));
    data.writeInt16LE(Math.round(clamped * 32767), i * 2);
  }
  const head = Buffer.alloc(44);
  head.write("RIFF", 0);
  head.writeUInt32LE(36 + data.length, 4);
  head.write("WAVE", 8);
  head.write("fmt ", 12);
  head.writeUInt32LE(16, 16);
  head.writeUInt16LE(1, 20);
  head.writeUInt16LE(1, 22);
  head.writeUInt32LE(RATE, 24);
  head.writeUInt32LE(RATE * 2, 28);
  head.writeUInt16LE(2, 32);
  head.writeUInt16LE(16, 34);
  head.write("data", 36);
  head.writeUInt32LE(data.length, 40);
  return Buffer.concat([head, data]);
}

const pigTrack = extractMonoFloat(pigVideo);
const pigBowTrack = extractMonoFloat(pigBowVideo);
const runTrack = extractMonoFloat(wolfRunVideo);

const files = {
  "slingshot_stretch.wav": makeSlingshotStretch(pigTrack),
  "slingshot_shoot.wav": makeSlingshotShoot(pigTrack),
  "bow_draw.wav": makeBowDraw(pigBowTrack),
  "bow_shoot.wav": makeBowShoot(pigBowTrack),
  "wolf_hit.wav": makeWolfHit(runTrack),
  "hut_hit.wav": makeHutHit(bruteHitLightVideo),
  "hut_hit_heavy.wav": makeHutHitHeavy(bruteHitHeavyVideo),
  "hut_hit_fire.wav": makeHutHitFire(torchAttackVideo),
  "boss_inhale.wav": makeBossInhale(bossBlowVideo),
  "boss_blow.wav": makeBossBlow(bossBlowVideo),
  "cauldron_boil.wav": makeCauldronBoil(cauldronPourVideo),
  "cauldron_pour.wav": makeCauldronPour(cauldronPourVideo),
  "hut_collapse.wav": makeHutCollapse(hutCollapseVideo),
  "upgrade_buy.wav": makeUpgradeBuy(),
  "level_win.wav": makeLevelWin(levelWinAudio),
  "level_lose.wav": makeLevelLose(levelLoseAudio),
  "trap_snap.wav": makeTrapSnap(),
  "crit_hit.wav": makeCritHit(runTrack),
};

mkdirSync(outDir, { recursive: true });
for (const [name, samples] of Object.entries(files)) {
  if (samples.length > MAX_WAV_SAMPLES) {
    throw new Error(
      `${name}: длительность ${(samples.length / RATE).toFixed(3)}с превышает лимит движка ${MAX_WAV_SEC}с`,
    );
  }
  const wav = encodeWav(samples);
  writeFileSync(resolve(outDir, name), wav);
  console.log(`${name}: ${(samples.length / RATE).toFixed(3)}s, ${wav.length} bytes`);
}
