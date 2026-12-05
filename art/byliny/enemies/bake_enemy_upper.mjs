// Запекает чистые кватернионные дорожки рук, кистей, пальцев (и осанки упыря) прямо в клипы
// «Ходьба» и «Бег» GLB-модели врага — без потерь темпа/шва и без перескоков углов Эйлера.
// Записывает чистые записи движений в games/byliny/motions.json (model, clip, loop, speed).
//
// Запуск:
//   node art/byliny/enemies/bake_enemy_upper.mjs <вход.glb> <выход.glb>
//     --model enemy_bandit_stocky --style human_heavy
//     --walk-name ходьба_пузатого_разбойника --walk-cycle 1.28
//     --run-name бег_пузатого_разбойника --run-cycle 0.74
import fs from 'fs';
import path from 'path';
import { loadGlb, globals, q, v } from '../hero/fit_walk/glb.mjs';

const rawArgs = process.argv.slice(2);
const opts = {};
const posArgs = [];
for (let i = 0; i < rawArgs.length; i++) {
  const a = rawArgs[i];
  if (a.startsWith('--')) {
    opts[a.slice(2)] = rawArgs[++i];
  } else {
    posArgs.push(a);
  }
}
if (posArgs.length !== 2 || !opts.model || !opts.style || !opts['walk-name'] || !opts['run-name']) {
  throw new Error(
    'использование: node bake_enemy_upper.mjs <вход.glb> <выход.glb> --model <id> --style <human_heavy|human_lean|upyr> --walk-name <имя> --run-name <имя>'
  );
}

const [inPath, outPath] = posArgs;
const D2R = Math.PI / 180;
const R2D = 180 / Math.PI;
const SIDES = ['Left', 'Right'];
const FINGERS = ['Index', 'Middle', 'Ring', 'Pinky', 'Thumb'];
const TORSO_BONES = new Set(['mixamorig:Hips', 'mixamorig:Spine', 'mixamorig:Spine1', 'mixamorig:Spine2']);

const STYLES = {
  human_heavy: {
    walk: {
      amp: 17,
      flexBase: 14,
      flexFwd: 8,
      abdMin: 14,
      abdMax: 30,
      clearance: 0.052,
      palmTwistDeg: 90,
      spineHunchDeg: 0,
      headLiftDeg: 0,
      fingers: { Index: [24, 34, 18], Middle: [28, 38, 20], Ring: [32, 42, 22], Pinky: [36, 46, 24], Thumb: [14, 18, 16] },
    },
    run: {
      amp: 24,
      flexBase: 84,
      flexFwd: 10,
      abdMin: 14,
      abdMax: 26,
      clearance: 0.050,
      palmTwistDeg: 90,
      spineHunchDeg: 0,
      headLiftDeg: 0,
      fingers: { Index: [52, 72, 40], Middle: [58, 76, 44], Ring: [62, 80, 46], Pinky: [66, 82, 46], Thumb: [26, 36, 30] },
    },
  },
  human_lean: {
    walk: {
      amp: 18,
      flexBase: 11,
      flexFwd: 6,
      abdMin: 10,
      abdMax: 22,
      clearance: 0.036,
      palmTwistDeg: 90,
      spineHunchDeg: 0,
      headLiftDeg: 0,
      fingers: { Index: [22, 32, 16], Middle: [26, 36, 18], Ring: [30, 40, 20], Pinky: [34, 44, 22], Thumb: [12, 16, 14] },
    },
    run: {
      amp: 25,
      flexBase: 86,
      flexFwd: 10,
      abdMin: 10,
      abdMax: 18,
      clearance: 0.036,
      palmTwistDeg: 90,
      spineHunchDeg: 0,
      headLiftDeg: 0,
      fingers: { Index: [50, 70, 38], Middle: [56, 74, 42], Ring: [60, 78, 44], Pinky: [64, 80, 44], Thumb: [24, 34, 28] },
    },
  },
  upyr: {
    walk: {
      amp: 20,
      flexBase: 38,
      flexFwd: 14,
      abdMin: 11,
      abdMax: 20,
      clearance: 0.036,
      palmTwistDeg: 72,
      spineHunchDeg: 18,
      headLiftDeg: 10,
      fingers: { Index: [28, 62, 46], Middle: [32, 66, 50], Ring: [34, 66, 50], Pinky: [38, 64, 46], Thumb: [18, 30, 28] },
    },
    run: {
      amp: 28,
      flexBase: 74,
      flexFwd: 14,
      abdMin: 11,
      abdMax: 18,
      clearance: 0.036,
      palmTwistDeg: 72,
      spineHunchDeg: 0,
      headLiftDeg: 7,
      fingers: { Index: [28, 62, 46], Middle: [32, 66, 50], Ring: [34, 66, 50], Pinky: [38, 64, 46], Thumb: [18, 30, 28] },
    },
  },
};

const styleCfg = STYLES[opts.style];
if (!styleCfg) throw new Error('неизвестный стиль: ' + opts.style);
const walkCycle = Number(opts['walk-cycle'] ?? 1.2);
const runCycle = Number(opts['run-cycle'] ?? 0.72);

const buf = fs.readFileSync(inPath);
const jl = buf.readUInt32LE(12);
const binStart = 20 + jl + 8;
const g = loadGlb(inPath);
const J = g.j;
const root = g.idx('Armature');
const R = globals(g, g.rest, root);
const id = (n) => g.idx('mixamorig:' + n);
const W = (n) => R[id(n)];

function readAccessorAny(accIdx) {
  const a = J.accessors[accIdx];
  const bv = J.bufferViews[a.bufferView];
  const comps = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 }[a.type];
  const elemSize = a.componentType === 5126 ? 4 : a.componentType === 5125 ? 4 : a.componentType === 5123 ? 2 : 1;
  const stride = bv.byteStride || comps * elemSize;
  const base0 = binStart + (bv.byteOffset || 0) + (a.byteOffset || 0);
  const out = new Array(a.count);
  for (let i = 0; i < a.count; i++) {
    const off = base0 + i * stride;
    const row = new Array(comps);
    for (let c = 0; c < comps; c++) {
      const p = off + c * elemSize;
      if (a.componentType === 5126) row[c] = buf.readFloatLE(p);
      else if (a.componentType === 5125) row[c] = buf.readUInt32LE(p);
      else if (a.componentType === 5123) row[c] = buf.readUInt16LE(p);
      else row[c] = buf.readUInt8(p);
    }
    out[i] = comps === 1 ? row[0] : row;
  }
  return out;
}

// Measure real torso half-width directly from rest mesh vertices weighted to Hips/Spine*
function measureTorsoHalfWidth() {
  const prim = J.meshes[0].primitives[0];
  const pos = readAccessorAny(prim.attributes.POSITION);
  const joints = readAccessorAny(prim.attributes.JOINTS_0);
  const weights = readAccessorAny(prim.attributes.WEIGHTS_0);
  const jointNames = J.skins[0].joints.map((i) => J.nodes[i].name);
  let maxX = 0;
  for (let i = 0; i < pos.length; i++) {
    let bestW = 0;
    let bestN = '';
    for (let k = 0; k < 4; k++) {
      if (weights[i][k] > bestW) {
        bestW = weights[i][k];
        bestN = jointNames[joints[i][k]];
      }
    }
    if (TORSO_BONES.has(bestN)) {
      maxX = Math.max(maxX, Math.abs(pos[i][0]));
    }
  }
  return maxX;
}

const torsoHalf = measureTorsoHalfWidth();
const shoulderX = Math.min(Math.abs(W('LeftArm').p[0]), Math.abs(W('RightArm').p[0]));
const elbowLen = v.len(v.sub(W('LeftForeArm').p, W('LeftArm').p));
const sideSign = {
  Left: W('LeftArm').p[0] >= 0 ? 1 : -1,
  Right: W('RightArm').p[0] >= 0 ? 1 : -1,
};

function accRw(accIdx) {
  const a = J.accessors[accIdx];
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
}

function alignSignLoop(vals) {
  const fixed = vals.map((x) => q.norm(x));
  // Enforce exact cyclic loop closure
  fixed[fixed.length - 1] = fixed[0].slice();
  for (let k = 1; k < fixed.length; k++) {
    const a = fixed[k - 1];
    const b = fixed[k];
    if (a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3] < 0) {
      fixed[k] = b.map((c) => -c);
    }
  }
  return fixed;
}

function bakeClip(clipName, cfg, targetCycle) {
  const anim = J.animations.find((a) => a.name === clipName);
  if (!anim) throw new Error('В GLB нет клипа ' + clipName);

  const ch = {};
  for (const c of anim.channels) {
    (ch[c.target.node] ??= {})[c.target.path] = {
      in: accRw(anim.samplers[c.sampler].input),
      out: accRw(anim.samplers[c.sampler].output),
    };
  }
  const times = ch[id('Hips')].rotation.in.read();
  const N = times.length;
  const length = times.at(-1) - times[0];

  // Read all existing node local tracks at each key k
  const frameLocs = Array.from({ length: N }, (_, k) =>
    g.rest.map((r, ni) => {
      const c = ch[ni];
      if (!c) return { t: r.t.slice(), r: r.r.slice(), s: r.s.slice() };
      return {
        t: c.translation ? c.translation.out.read()[k] : r.t.slice(),
        r: c.rotation ? c.rotation.out.read()[k] : r.r.slice(),
        s: c.scale ? c.scale.out.read()[k] : r.s.slice(),
      };
    })
  );
  // Pre-read cache properly (avoid re-reading buffer N times!)
  const rawTrack = {};
  for (const [niStr, paths] of Object.entries(ch)) {
    const ni = Number(niStr);
    rawTrack[ni] = {};
    for (const [p, rw] of Object.entries(paths)) {
      rawTrack[ni][p] = rw.out.read();
    }
  }
  for (let k = 0; k < N; k++) {
    for (const [niStr, paths] of Object.entries(rawTrack)) {
      const ni = Number(niStr);
      if (paths.translation) frameLocs[k][ni].t = paths.translation[k].slice();
      if (paths.rotation) frameLocs[k][ni].r = paths.rotation[k].slice();
      if (paths.scale) frameLocs[k][ni].s = paths.scale[k].slice();
    }
  }

  // Optional spine hunch & head lift baked directly into quaternion tracks
  const modifiedNodes = new Set();
  const pitchBoneAllFrames = (boneName, deg) => {
    if (Math.abs(deg) < 1e-4) return;
    const ni = id(boneName);
    const pid = g.parent[ni];
    const Rdelta = q.axis([1, 0, 0], deg * D2R);
    for (let k = 0; k < N; k++) {
      const G = globals(g, frameLocs[k], root);
      const pw = G[pid].r;
      const cw = G[ni].r;
      const nw = q.norm(q.mul(Rdelta, cw));
      frameLocs[k][ni].r = q.norm(q.mul(q.inv(pw), nw));
    }
    modifiedNodes.add(ni);
  };

  if (cfg.spineHunchDeg) {
    pitchBoneAllFrames('Spine1', cfg.spineHunchDeg * 0.45);
    pitchBoneAllFrames('Spine2', cfg.spineHunchDeg * 0.55);
  }
  if (cfg.headLiftDeg) {
    pitchBoneAllFrames('Head', -cfg.headLiftDeg);
  }

  // Extract leg swing phase over the clip (exclude duplicated last frame N-1 from harmonic sum)
  const M = N - 1;
  const legAngles = { Left: [], Right: [] };
  for (let k = 0; k < M; k++) {
    const G = globals(g, frameLocs[k], root);
    for (const s of SIDES) {
      const hip = G[id(s + 'UpLeg')].p;
      const knee = G[id(s + 'Leg')].p;
      const dv = v.sub(knee, hip);
      legAngles[s].push(Math.atan2(dv[2], -dv[1]) * R2D);
    }
  }
  const legPhase = {};
  for (const s of SIDES) {
    let re = 0;
    let im = 0;
    for (let k = 0; k < M; k++) {
      const a = legAngles[s][k];
      re += a * Math.cos((2 * Math.PI * k) / M);
      im -= a * Math.sin((2 * Math.PI * k) / M);
    }
    legPhase[s] = Math.atan2(im, re);
  }

  // Compute hang abduction from measured torso half-width
  const need = (torsoHalf + cfg.clearance - shoulderX) / elbowLen;
  const hangAbd =
    Math.asin(
      Math.min(Math.max(need, Math.sin(cfg.abdMin * D2R)), Math.sin(cfg.abdMax * D2R))
    ) * R2D;

  // Precompute rest alignment for Arm, ForeArm, Hand
  const armSetup = {};
  for (const s of SIDES) {
    const ss = sideSign[s];
    const hangDir = v.norm([ss * Math.sin(hangAbd * D2R), -Math.cos(hangAbd * D2R), 0]);
    const qTwist = q.axis(hangDir, ss * cfg.palmTwistDeg * D2R);
    const shDir = v.norm(v.sub(W(s + 'ForeArm').p, W(s + 'Arm').p));
    const elDir = v.norm(v.sub(W(s + 'Hand').p, W(s + 'ForeArm').p));
    const handDir = v.norm(v.sub(W(s + 'HandMiddle1').p, W(s + 'Hand').p));
    armSetup[s] = {
      shHangR: q.norm(q.mul(qTwist, q.mul(q.between(shDir, hangDir), W(s + 'Arm').r))),
      elHangR: q.norm(q.mul(qTwist, q.mul(q.between(elDir, hangDir), W(s + 'ForeArm').r))),
      handHangR: q.norm(q.mul(qTwist, q.mul(q.between(handDir, hangDir), W(s + 'Hand').r))),
    };
  }

  // Solve Arm, ForeArm, Hand quaternions at every frame k
  for (let k = 0; k < N; k++) {
    const ph = (times[k] - times[0]) / length;
    const G = globals(g, frameLocs[k], root);
    for (const s of SIDES) {
      const theta = -cfg.amp * Math.cos(2 * Math.PI * ph + legPhase[s]);
      const flex = cfg.flexBase + cfg.flexFwd * Math.max(0, theta / cfg.amp);
      const Rsh = q.axis([1, 0, 0], -theta * D2R);
      const Rel = q.axis([1, 0, 0], -(theta + flex) * D2R);
      const dwSh = q.norm(q.mul(Rsh, armSetup[s].shHangR));
      const dwEl = q.norm(q.mul(Rel, armSetup[s].elHangR));
      const dwHand = q.norm(q.mul(Rel, armSetup[s].handHangR));

      const iArm = id(s + 'Arm');
      const iFore = id(s + 'ForeArm');
      const iHand = id(s + 'Hand');
      const pShW = G[g.parent[iArm]].r;

      frameLocs[k][iArm].r = q.norm(q.mul(q.inv(pShW), dwSh));
      frameLocs[k][iFore].r = q.norm(q.mul(q.inv(dwSh), dwEl));
      frameLocs[k][iHand].r = q.norm(q.mul(q.inv(dwEl), dwHand));
      modifiedNodes.add(iArm);
      modifiedNodes.add(iFore);
      modifiedNodes.add(iHand);
    }
  }

  // Solve explicit finger curl in rest hand space around Index1 -> Pinky1 hinge
  for (const s of SIDES) {
    const pHand = W(s + 'Hand').p;
    const pIdx1 = W(s + 'HandIndex1').p;
    const pPnk1 = W(s + 'HandPinky1').p;
    const pMid1 = W(s + 'HandMiddle1').p;
    const across = v.norm(v.sub(pIdx1, pPnk1));
    const along = v.norm(v.sub(pMid1, pHand));
    let palmN = v.norm(v.cross(along, across));
    if (v.dot(palmN, [0, 0, 1]) < 0) palmN = v.scale(palmN, -1);
    const thumbDir = v.norm(v.sub(W(s + 'HandThumb2').p, W(s + 'HandThumb1').p));

    for (const finger of FINGERS) {
      const hingeW = finger !== 'Thumb' ? across : v.norm(v.cross(thumbDir, palmN));
      const flexes = cfg.fingers[finger];
      for (let j = 1; j <= 3; j++) {
        const bName = `${s}Hand${finger}${j}`;
        const ni = id(bName);
        if (!ch[ni]?.rotation) continue;
        const pid = g.parent[ni];
        const bPos = W(bName).p;
        const nextName = j < 3 ? `${s}Hand${finger}${j + 1}` : `${s}Hand${finger}4`;
        let dirW;
        if (g.names.includes('mixamorig:' + nextName)) {
          dirW = v.norm(v.sub(W(nextName).p, bPos));
        } else {
          dirW = v.norm(v.sub(bPos, R[pid].p));
        }
        const flexDeg = flexes[j - 1];
        const qPos = q.axis(hingeW, flexDeg * D2R);
        const qNeg = q.axis(hingeW, -flexDeg * D2R);
        const dPos = v.dot(q.rot(qPos, dirW), palmN);
        const dNeg = v.dot(q.rot(qNeg, dirW), palmN);
        const qBendW = dPos >= dNeg ? qPos : qNeg;

        // Relative rotation to rest parent: R_parent_rest^-1 * (qBendW * R_bone_rest)
        const desiredW = q.norm(q.mul(qBendW, W(bName).r));
        const localR = q.norm(q.mul(q.inv(R[pid].r), desiredW));
        for (let k = 0; k < N; k++) {
          frameLocs[k][ni].r = localR.slice();
        }
        modifiedNodes.add(ni);
      }
    }
  }

  // Write modified rotation tracks back to GLB buffer with exact loop closure and sign continuity
  for (const ni of modifiedNodes) {
    if (!ch[ni]?.rotation) continue;
    const vals = alignSignLoop(frameLocs.map((f) => f[ni].r));
    ch[ni].rotation.out.write(vals);
  }

  // Check actual minimum hand-to-torso clearance across the cycle (horizontal X gap)
  let minHandAbsX = Infinity;
  for (let k = 0; k < M; k++) {
    const G = globals(g, frameLocs[k], root);
    for (const s of SIDES) {
      minHandAbsX = Math.min(minHandAbsX, Math.abs(G[id(s + 'Hand')].p[0]));
    }
  }

  const speed = +(length / targetCycle).toFixed(3);
  return {
    clip: clipName,
    clipLength: +length.toFixed(4),
    speed,
    hangAbdDeg: +hangAbd.toFixed(1),
    torsoHalfM: +torsoHalf.toFixed(3),
    shoulderXM: +shoulderX.toFixed(3),
    minHandAbsXM: +minHandAbsX.toFixed(3),
    handClearanceM: +(minHandAbsX - torsoHalf).toFixed(3),
  };
}

const walkMeta = bakeClip('Ходьба', styleCfg.walk, walkCycle);
const runMeta = bakeClip('Бег', styleCfg.run, runCycle);

fs.writeFileSync(outPath, buf);

function formatMotionsJson(value, indent = '') {
  if (Array.isArray(value)) {
    if (value.length === 0) return '[]';
    const flat = value.every((x) => x === null || typeof x !== 'object');
    if (flat && indent.length >= 4) {
      const inline = '[' + value.map((x) => JSON.stringify(x)).join(', ') + ']';
      if (inline.length <= 100) return inline;
    }
    const inner = indent + '  ';
    return '[\n' + value.map((x) => inner + formatMotionsJson(x, inner)).join(',\n') + '\n' + indent + ']';
  }
  if (value && typeof value === 'object') {
    const entries = Object.entries(value);
    if (entries.length === 0) return '{}';
    const flat = entries.every(([, x]) => x === null || typeof x !== 'object' || (Array.isArray(x) && x.every((y) => y === null || typeof y !== 'object')));
    if (flat && indent.length >= 4) {
      const inline = '{ ' + entries.map(([k, val]) => `${JSON.stringify(k)}: ${formatMotionsJson(val, indent + '  ')}`).join(', ') + ' }';
      if (inline.length <= 100) return inline;
    }
    const inner = indent + '  ';
    return '{\n' + entries.map(([k, val]) => `${inner}${JSON.stringify(k)}: ${formatMotionsJson(val, inner)}`).join(',\n') + '\n' + indent + '}';
  }
  return JSON.stringify(value);
}

// Update games/byliny/motions.json with clean entries (preserving all other motions!)
const motionsPath = path.resolve(path.dirname(outPath), '..', 'motions.json');
const motions = JSON.parse(fs.readFileSync(motionsPath, 'utf8'));
motions[opts['walk-name']] = {
  model: opts.model,
  clip: 'Ходьба',
  loop: true,
  speed: walkMeta.speed,
};
motions[opts['run-name']] = {
  model: opts.model,
  clip: 'Бег',
  loop: true,
  speed: runMeta.speed,
};
fs.writeFileSync(motionsPath, formatMotionsJson(motions) + '\n', 'utf8');

console.log('BAKE_UPPER_JSON ' + JSON.stringify({ model: opts.model, walk: walkMeta, run: runMeta }));
