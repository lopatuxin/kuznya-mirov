// Заменяет ноги и таз клипа «Бег» базовой модели врага на биомеханический бег по измерениям
// (Novacheck 1998, Askew 2012), параметризованный под сложение врага.
//
// Запуск:
//   node art/byliny/enemies/run_enemy_from_data.mjs <вход.glb> <выход.glb>
//     [--speed 2.4] [--cycle 0.74] [--ankle-x 0.13] [--bob 0.022] [--lean 14] [--unhunch 16] [--height 1.68]
import fs from 'fs';
import { loadGlb, globals, q, v } from '../hero/fit_walk/glb.mjs';

const rawArgs = process.argv.slice(2);
const opts = {};
const posArgs = [];
for (let i = 0; i < rawArgs.length; i++) {
  const a = rawArgs[i];
  if (a.startsWith('--')) {
    const val = Number(rawArgs[++i]);
    if (!Number.isFinite(val)) throw new Error('ожидалось число после ' + a);
    opts[a.slice(2)] = val;
  } else {
    posArgs.push(a);
  }
}
if (posArgs.length !== 2) {
  throw new Error('использование: node run_enemy_from_data.mjs <вход.glb> <выход.glb> [--speed ...]');
}
const [inPath, outPath] = posArgs;
const D2R = Math.PI / 180;
const R2D = 180 / Math.PI;
const P = {
  speed: opts.speed ?? 2.6,
  cycle: opts.cycle ?? 0.72,
  duty: opts.duty ?? 0.38,
  bob: opts.bob ?? 0.025,
  reach: 0.975,
  ahead: 0.42,
  ankleX: opts['ankle-x'] ?? 0.11,
  toeIn: 6,
  yaw: 5,
  roll: 3,
  sway: 0.012,
  lean: opts.lean ?? 12,
  unhunch: opts.unhunch ?? 14,
  upperDamp: 0.3,
  height: opts.height ?? 1.70,
};

const buf = fs.readFileSync(inPath);
const jl = buf.readUInt32LE(12);
const binStart = 20 + jl + 8;
const g = loadGlb(inPath);
const J = g.j;
const anim = J.animations.find((a) => a.name === 'Бег');
if (!anim) throw new Error('В GLB нет клипа «Бег»');

const accOf = (i) => {
  const a = J.accessors[i];
  const bv = J.bufferViews[a.bufferView];
  const n = { SCALAR: 1, VEC3: 3, VEC4: 4 }[a.type];
  const off = binStart + (bv.byteOffset || 0) + (a.byteOffset || 0);
  const read = () =>
    Array.from({ length: a.count }, (_, k) => {
      const e = Array.from({ length: n }, (_, c) => buf.readFloatLE(off + (k * n + c) * 4));
      return n === 1 ? e[0] : e;
    });
  const write = (rows) =>
    rows.forEach((e, k) => e.forEach((x, c) => buf.writeFloatLE(x, off + (k * n + c) * 4)));
  return { read, write, count: a.count };
};

const ch = {};
for (const c of anim.channels) {
  (ch[c.target.node] ??= {})[c.target.path] = {
    in: accOf(anim.samplers[c.sampler].input),
    out: accOf(anim.samplers[c.sampler].output),
  };
}
const id = (n) => g.idx('mixamorig:' + n);
const times = ch[id('Hips')].rotation.in.read();
const length = times.at(-1) - times[0];
const UPPER = ['Spine1', 'Spine2', 'Neck', 'Head', 'LeftShoulder', 'RightShoulder'];
for (const n of [
  'Hips',
  'Spine',
  ...UPPER,
  'LeftUpLeg',
  'LeftLeg',
  'LeftFoot',
  'LeftToeBase',
  'RightUpLeg',
  'RightLeg',
  'RightFoot',
  'RightToeBase',
]) {
  const c = ch[id(n)];
  if (!c?.rotation || c.rotation.in.read().length !== times.length) {
    throw new Error('у кости ' + n + ' нет поворота на всех ключах');
  }
}

const root = g.idx('Armature');
const R = globals(g, g.rest, root);
const W = (n) => R[id(n)];
const legLen = {};
for (const s of ['Left', 'Right']) {
  legLen[s] = [
    v.len(v.sub(W(s + 'Leg').p, W(s + 'UpLeg').p)),
    v.len(v.sub(W(s + 'Foot').p, W(s + 'Leg').p)),
  ];
}
const ballRest = {};
const toBall = {};
for (const s of ['Left', 'Right']) {
  ballRest[s] = W(s + 'ToeBase').p;
  toBall[s] = v.sub(W(s + 'Foot').p, W(s + 'ToeBase').p);
}
const BALL_Y = (ballRest.Left[1] + ballRest.Right[1]) / 2;

const sweep = P.speed * P.duty * P.cycle;
const smooth = (x) => {
  x = Math.min(1, Math.max(0, x));
  return x * x * (3 - 2 * x);
};
const cr = (p0, p1, p2, p3, t) =>
  p1.map(
    (_, k) =>
      0.5 *
      (2 * p1[k] +
        (-p0[k] + p2[k]) * t +
        (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t * t +
        (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t * t * t)
  );

function stancePath(u) {
  const zc = sweep * P.ahead;
  const s = u / P.duty;
  return [zc - sweep * s, BALL_Y, 40 * smooth((s - 0.62) / 0.38)];
}

const SWING = [
  [0.12, -9, 50],
  [0.30, 6, 85],
  [0.45, 18, 98],
  [0.60, 28, 92],
  [0.75, 35, 70],
  [0.88, 35, 42],
];
const swingPitch = (w) =>
  w < 0.2
    ? 40 + 5 * smooth(w / 0.2)
    : w < 0.5
      ? 45 - 20 * smooth((w - 0.2) / 0.3)
      : 25 * (1 - smooth((w - 0.5) / 0.4));
const yawOf = (ph) => -P.yaw * Math.cos(2 * Math.PI * ph);
const pelvisLocal = (ph) => {
  const Ry = q.axis([0, 1, 0], yawOf(ph) * D2R);
  const Rr = q.axis([0, 0, 1], P.roll * Math.cos(2 * Math.PI * (ph - P.duty / 2)) * D2R);
  return q.mul(Ry, Rr);
};
const hipsBase = W('Hips');
const hipsRot = (ph) => q.mul(pelvisLocal(ph), hipsBase.r);
const hipJoint = (s, ph, y) => {
  const r = q.mul(hipsRot(ph), q.inv(hipsBase.r));
  const x = P.sway * Math.cos(2 * Math.PI * (ph - P.duty / 2));
  return v.add([hipsBase.p[0] + x, y, hipsBase.p[2]], q.rot(r, v.sub(W(s + 'UpLeg').p, hipsBase.p)));
};
const legs = { Left: 0, Right: 0.5 };
const phaseOf = (s, ph) => ((ph - legs[s]) % 1 + 1) % 1;
const ankleTarget = (s, ph) => {
  const u = phaseOf(s, ph);
  const [z, y, pitch] = stancePath(Math.min(u, P.duty));
  const side = s === 'Left' ? 1 : -1;
  const ball = [side * (P.ankleX + 0.04), y, z + ballRest[s][2]];
  const Rp = q.mul(
    q.axis([0, 1, 0], yawOf(ph) * D2R * 0.5),
    q.mul(q.axis([0, 1, 0], -side * P.toeIn * D2R), q.axis([1, 0, 0], pitch * D2R))
  );
  return { ankle: v.add(ball, q.rot(Rp, toBall[s])), ball, pitch, u };
};

const bobOf = (ph) => -P.bob * Math.cos(4 * Math.PI * (ph - P.duty / 2));
let y0 = hipsBase.p[1];
for (let it = 0; it < 60; it++) {
  let worst = 0;
  for (let k = 0; k < 200; k++) {
    const ph = k / 200;
    for (const s of ['Left', 'Right']) {
      const a = ankleTarget(s, ph);
      if (a.u >= P.duty) continue;
      const d = v.len(v.sub(a.ankle, hipJoint(s, ph, y0 + bobOf(ph))));
      worst = Math.max(worst, d / (legLen[s][0] + legLen[s][1]));
    }
  }
  y0 -= (worst - P.reach) * (legLen.Left[0] + legLen.Left[1]);
}

function solveLeg(s, ph, hy, target) {
  const [a, b] = legLen[s];
  const H = hipJoint(s, ph, hy);
  const fwd = q.rot(q.axis([0, 1, 0], yawOf(ph) * D2R), [0, 0, 1]);
  const d = v.sub(target, H);
  const dl = Math.min(v.len(d), (a + b) * 0.999);
  const u = v.norm(d);
  const ankle = v.add(H, v.scale(u, dl));
  const pole = v.norm(v.sub(fwd, v.scale(u, v.dot(fwd, u))));
  const alpha = Math.acos(Math.max(-1, Math.min(1, (a * a + dl * dl - b * b) / (2 * a * dl))));
  const knee = v.add(H, v.add(v.scale(u, a * Math.cos(alpha)), v.scale(pole, a * Math.sin(alpha))));
  const kneeFlex = Math.acos(v.dot(v.norm(v.sub(knee, H)), v.norm(v.sub(ankle, knee)))) * R2D;
  const thigh = Math.atan2(v.dot(v.sub(knee, H), fwd), -(knee[1] - H[1])) * R2D;
  return { H, knee, ankle, kneeFlex, thigh, reach: v.len(d) / (a + b), fwd };
}
function swingAnkle(s, ph, hy, thigh, kneeFlex) {
  const [a, b] = legLen[s];
  const H = hipJoint(s, ph, hy);
  const fwd = q.rot(q.axis([0, 1, 0], yawOf(ph) * D2R), [0, 0, 1]);
  const t = thigh * D2R;
  const sh = (thigh - kneeFlex) * D2R;
  const side = s === 'Left' ? 1 : -1;
  const sag = v.add(
    v.scale(fwd, a * Math.sin(t) + b * Math.sin(sh)),
    [0, -(a * Math.cos(t) + b * Math.cos(sh)), 0]
  );
  return v.add([side * P.ankleX, H[1], H[2]], sag);
}
const hyOf = (ph) => y0 + bobOf(ph);
const stanceAngles = (s, u) => {
  const ph = ((u + legs[s]) % 1 + 1) % 1;
  const L = solveLeg(s, ph, hyOf(ph), ankleTarget(s, ph).ankle);
  return [L.thigh, L.kneeFlex];
};
function swingAngles(s, w) {
  const dw = 0.05;
  const du = dw * (1 - P.duty);
  const keys = [
    [-dw, ...stanceAngles(s, P.duty - du)],
    [0, ...stanceAngles(s, P.duty - 1e-6)],
    ...SWING,
    [1, ...stanceAngles(s, 0)],
    [1 + dw, ...stanceAngles(s, du)],
  ];
  let k = 1;
  while (k < keys.length - 3 && w > keys[k + 1][0]) k++;
  const t = (w - keys[k][0]) / (keys[k + 1][0] - keys[k][0]);
  const [th, kn] = cr(
    keys[k - 1].slice(1),
    keys[k].slice(1),
    keys[k + 1].slice(1),
    keys[k + 2].slice(1),
    t
  );
  return [th, kn];
}

function pose(ph) {
  const out = {};
  const hy = hyOf(ph);
  const sway = P.sway * Math.cos(2 * Math.PI * (ph - P.duty / 2));
  out.hipsT = [hipsBase.p[0] + sway, hy, hipsBase.p[2]];
  out.hipsR = hipsRot(ph);
  const stats = {};
  for (const s of ['Left', 'Right']) {
    const side = s === 'Left' ? 1 : -1;
    const u = phaseOf(s, ph);
    let target, pitch;
    if (u < P.duty) {
      const T = ankleTarget(s, ph);
      target = T.ankle;
      pitch = T.pitch;
    } else {
      const w = (u - P.duty) / (1 - P.duty);
      const [th, kn] = swingAngles(s, w);
      target = swingAnkle(s, ph, hy, th, kn);
      pitch = swingPitch(w);
    }
    const L = solveLeg(s, ph, hy, target);
    const { H, knee, ankle } = L;
    const thR = v.sub(W(s + 'Leg').p, W(s + 'UpLeg').p);
    const shR = v.sub(W(s + 'Foot').p, W(s + 'Leg').p);
    const Rt = q.between(thR, v.sub(knee, H));
    const Rs = q.mul(q.between(q.rot(Rt, shR), v.sub(ankle, knee)), Rt);
    const Rin = q.axis([0, 1, 0], -side * P.toeIn * D2R);
    const Ryaw = q.axis([0, 1, 0], yawOf(ph) * D2R * 0.5);
    const Rf = q.mul(Ryaw, q.mul(Rin, q.axis([1, 0, 0], pitch * D2R)));
    const toeLift =
      u < P.duty
        ? 0
        : Math.min(pitch, 20) * smooth((u - P.duty) / 0.1) * (1 - smooth((u - 0.85) / 0.15));
    const Rtoe = q.mul(Ryaw, q.mul(Rin, q.axis([1, 0, 0], toeLift * D2R)));
    out[s] = {
      UpLeg: q.mul(Rt, W(s + 'UpLeg').r),
      Leg: q.mul(Rs, W(s + 'Leg').r),
      Foot: q.mul(Rf, W(s + 'Foot').r),
      ToeBase: q.mul(Rtoe, W(s + 'ToeBase').r),
    };
    stats[s] = {
      knee: L.kneeFlex,
      thigh: L.thigh,
      ankleY: ankle[1],
      ankleZ: ankle[2] - H[2],
      u,
      reach: L.reach,
    };
  }
  return { out, stats };
}

if (g.parent[id('Hips')] !== root || Math.abs(g.rest[root].r[3] - 1) > 1e-4) {
  throw new Error('таз не прямо под Armature без поворота');
}

const tracks = {};
const push = (n, path, val) => ((tracks[n] ??= {})[path] ??= []).push(val);
const rows = [];
times.forEach((t) => {
  const ph = (t - times[0]) / length;
  const { out, stats } = pose(ph);
  push('Hips', 'translation', out.hipsT);
  push('Hips', 'rotation', out.hipsR);
  for (const s of ['Left', 'Right']) {
    const w = out[s];
    push(s + 'UpLeg', 'rotation', q.mul(q.inv(out.hipsR), w.UpLeg));
    push(s + 'Leg', 'rotation', q.mul(q.inv(w.UpLeg), w.Leg));
    push(s + 'Foot', 'rotation', q.mul(q.inv(w.Leg), w.Foot));
    push(s + 'ToeBase', 'rotation', q.mul(q.inv(w.Foot), w.ToeBase));
  }
  rows.push({
    ph: +ph.toFixed(3),
    hipsY: +out.hipsT[1].toFixed(3),
    Left: stats.Left,
    Right: stats.Right,
  });
});

const damp = (vals, f) => {
  const first = vals[0];
  const aligned = vals.map((x) =>
    x[0] * first[0] + x[1] * first[1] + x[2] * first[2] + x[3] * first[3] < 0
      ? x.map((c) => -c)
      : x
  );
  const mean = q.norm(aligned.reduce((m, x) => m.map((c, i) => c + x[i]), [0, 0, 0, 0]));
  return aligned.map((x) => q.norm(q.mul(mean, q.slerp([0, 0, 0, 1], q.mul(q.inv(mean), x), f))));
};

const spineCh = damp(ch[id('Spine')].rotation.out.read(), P.upperDamp);
const upper = Object.fromEntries(
  UPPER.map((n) => [n, damp(ch[id(n)].rotation.out.read(), P.upperDamp)])
);
const poseGlobalsAt = (k, spineR) => {
  const loc = g.rest.map((r) => ({ ...r }));
  loc[id('Hips')] = { t: tracks.Hips.translation[k], r: tracks.Hips.rotation[k], s: [1, 1, 1] };
  loc[id('Spine')] = { ...loc[id('Spine')], r: spineR };
  for (const [n, vals] of Object.entries(upper)) {
    if (vals) loc[id(n)] = { ...loc[id(n)], r: vals[k] };
  }
  return globals(g, loc, root);
};
const pitchBoneWorld = (boneName, deltaDeg) => {
  if (deltaDeg === 0) return;
  const Rdelta = q.axis([1, 0, 0], deltaDeg * D2R);
  const parentId = g.parent[id(boneName)];
  times.forEach((_, k) => {
    const parentW = poseGlobalsAt(k, spineCh[k])[parentId].r;
    upper[boneName][k] = q.mul(q.inv(parentW), q.mul(Rdelta, q.mul(parentW, upper[boneName][k])));
  });
};
if (P.unhunch !== 0) {
  pitchBoneWorld('Spine1', -P.unhunch * 0.45);
  pitchBoneWorld('Spine2', -P.unhunch * 0.55);
}
for (const [n, vals] of Object.entries(upper)) for (const x of vals) push(n, 'rotation', x);
const trunkAt = (k, spineR) => {
  const G = poseGlobalsAt(k, spineR);
  const dv = v.sub(G[id('Neck')].p, G[id('Spine')].p);
  return Math.atan2(dv[2], dv[1]) * R2D;
};
const leanBefore = times.reduce((sum, _, k) => sum + trunkAt(k, spineCh[k]), 0) / times.length;
const Rfix = q.axis([1, 0, 0], (P.lean - leanBefore) * D2R);
times.forEach((_, k) => {
  const hipsW = tracks.Hips.rotation[k];
  push('Spine', 'rotation', q.mul(q.inv(hipsW), q.mul(Rfix, q.mul(hipsW, spineCh[k]))));
});
const leanAfter =
  times.reduce((sum, _, k) => sum + trunkAt(k, tracks.Spine.rotation[k]), 0) / times.length;

for (const [n, paths] of Object.entries(tracks)) {
  for (const [p, vals] of Object.entries(paths)) {
    const c = ch[id(n)][p];
    const fixed = vals.map((x) => x.slice());
    if (p === 'rotation') {
      for (let k = 1; k < fixed.length; k++) {
        const a = fixed[k - 1];
        const b = fixed[k];
        if (a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3] < 0) fixed[k] = b.map((x) => -x);
      }
    }
    c.out.write(fixed);
  }
}
fs.writeFileSync(outPath, buf);

const H = P.height;
const steps = 96;
const dt = length / steps;
const smp = Array.from({ length: steps + 1 }, (_, k) => pose(k / steps).stats);
const moves = [];
for (const s of ['Left', 'Right']) {
  const low = Math.min(...smp.map((x) => x[s].ankleY));
  for (let k = 0; k < steps; k++) {
    const a = smp[k][s];
    const b = smp[k + 1][s];
    if (a.ankleY - low < 0.03 * H && b.ankleY - low < 0.03 * H) {
      moves.push({ s, k, sp: (b.ankleZ - a.ankleZ) / dt });
    }
  }
}
const med = moves.map((m) => m.sp).sort((x, y) => x - y)[moves.length >> 1];
const bad = moves
  .filter((m) => Math.abs(m.sp - med) > 0.1 * H)
  .map((m) => `${m.s[0]}${(m.k / steps).toFixed(2)}:${(m.sp - med).toFixed(2)}`);

console.log(
  'RUN_DATA_JSON ' +
    JSON.stringify({
      outPath,
      params: P,
      clipLength: +length.toFixed(4),
      motionSpeed: +(length / P.cycle).toFixed(3),
      leanBefore: +leanBefore.toFixed(1),
      leanAfter: +leanAfter.toFixed(1),
      slipGround: +med.toFixed(2),
      slipBadCount: bad.length,
    })
);
