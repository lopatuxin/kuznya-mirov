// Разбивает сетку любого базового тела врага (Mixamo 65 костей) на 9 именованных областей материалов
// (body_head, body_torso, body_upper_arms, body_forearms, body_hands, body_pelvis, body_thighs,
// body_calves, body_feet), вычисляя границы прямо из координат костей скелета в позе покоя.
//
// Запуск:
//   node art/byliny/enemies/split_enemy_regions.mjs <вход.glb> <выход.glb>
import fs from 'fs';
import { loadGlb, globals } from '../hero/fit_walk/glb.mjs';

const [srcPath, dstPath] = process.argv.slice(2);
if (!srcPath || !dstPath) {
  throw new Error('использование: node split_enemy_regions.mjs <вход.glb> <выход.glb>');
}

const REGIONS = [
  'body_head',
  'body_torso',
  'body_upper_arms',
  'body_forearms',
  'body_hands',
  'body_pelvis',
  'body_thighs',
  'body_calves',
  'body_feet',
];

const buf = fs.readFileSync(srcPath);
const jl = buf.readUInt32LE(12);
const J = JSON.parse(buf.subarray(20, 20 + jl).toString('utf8'));
const binStart = 20 + jl + 8;
const binLen0 = buf.readUInt32LE(20 + jl);
const bin0 = buf.subarray(binStart, binStart + binLen0);

// Compute world rest positions of key Mixamo bones (glTF Y = height, X = left/right)
const g = loadGlb(srcPath);
const root = g.idx('Armature');
const R = globals(g, g.rest, root);
const B = (name) => R[g.idx('mixamorig:' + name)].p;

const neckY = B('Neck')[1];
const spine2Y = B('Spine2')[1];
const hipsY = B('Hips')[1];
const spineY = B('Spine')[1];
const upLegY = (B('LeftUpLeg')[1] + B('RightUpLeg')[1]) / 2;
const kneeY = (B('LeftLeg')[1] + B('RightLeg')[1]) / 2;
const footY = (B('LeftFoot')[1] + B('RightFoot')[1]) / 2;
const armY = (B('LeftArm')[1] + B('RightArm')[1]) / 2;
const armX = (Math.abs(B('LeftArm')[0]) + Math.abs(B('RightArm')[0])) / 2;
const elbowX = (Math.abs(B('LeftForeArm')[0]) + Math.abs(B('RightForeArm')[0])) / 2;
const handX = (Math.abs(B('LeftHand')[0]) + Math.abs(B('RightHand')[0])) / 2;

const headCutY = neckY * 0.6 + spine2Y * 0.4;
const torsoBottomY = Math.max(hipsY + 0.04, (hipsY + spineY) / 2);
const pelvisBottomY = upLegY - 0.04;
const thighBottomY = kneeY - 0.04;
const calfBottomY = footY + 0.03;
const upperArmCutX = armX + 0.03;
const forearmCutX = elbowX;
const handCutX = handX - 0.02;

function readAccessor(idx) {
  const acc = J.accessors[idx];
  const bv = J.bufferViews[acc.bufferView];
  const offset = (bv.byteOffset || 0) + (acc.byteOffset || 0);
  const comps = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 }[acc.type];
  const elemSize = acc.componentType === 5126 ? 4 : acc.componentType === 5125 ? 4 : acc.componentType === 5123 ? 2 : 1;
  const stride = bv.byteStride || comps * elemSize;
  const out = new Array(acc.count);
  for (let i = 0; i < acc.count; i++) {
    const base = offset + i * stride;
    if (comps === 1) {
      if (acc.componentType === 5123) out[i] = bin0.readUInt16LE(base);
      else if (acc.componentType === 5125) out[i] = bin0.readUInt32LE(base);
      else if (acc.componentType === 5126) out[i] = bin0.readFloatLE(base);
      else out[i] = bin0.readUInt8(base);
    } else {
      const row = new Array(comps);
      for (let c = 0; c < comps; c++) {
        const p = base + c * elemSize;
        if (acc.componentType === 5126) row[c] = bin0.readFloatLE(p);
        else if (acc.componentType === 5123) row[c] = bin0.readUInt16LE(p);
        else if (acc.componentType === 5125) row[c] = bin0.readUInt32LE(p);
        else row[c] = bin0.readUInt8(p);
      }
      out[i] = row;
    }
  }
  return out;
}

const mesh = J.meshes[0];
const sharedAttrs = mesh.primitives[0].attributes;
const pos = readAccessor(sharedAttrs.POSITION);
const joints = readAccessor(sharedAttrs.JOINTS_0);
const weights = readAccessor(sharedAttrs.WEIGHTS_0);
const jointNames = J.skins[0].joints.map((i) => J.nodes[i].name);

const allIndices = [];
for (const prim of mesh.primitives) {
  const idx = readAccessor(prim.indices);
  for (let i = 0; i < idx.length; i++) allIndices.push(idx[i]);
}

function isArmBone(name) {
  return (
    name.includes('Arm') ||
    name.includes('Hand') ||
    name.includes('Index') ||
    name.includes('Middle') ||
    name.includes('Ring') ||
    name.includes('Pinky') ||
    name.includes('Thumb')
  );
}

function classifyTriangle(i0, i1, i2) {
  const cx = (pos[i0][0] + pos[i1][0] + pos[i2][0]) / 3;
  const cy = (pos[i0][1] + pos[i1][1] + pos[i2][1]) / 3;
  const ax = Math.abs(cx);

  const score = new Map();
  for (const vi of [i0, i1, i2]) {
    const js = joints[vi];
    const ws = weights[vi];
    for (let k = 0; k < 4; k++) {
      if (ws[k] <= 0) continue;
      const bn = jointNames[js[k]];
      score.set(bn, (score.get(bn) || 0) + ws[k]);
    }
  }
  let topBone = '';
  let topWeight = -1;
  for (const [bn, w] of score.entries()) {
    if (w > topWeight) {
      topWeight = w;
      topBone = bn;
    }
  }

  if (
    topBone === 'mixamorig:Head' ||
    topBone === 'mixamorig:Neck' ||
    topBone === 'mixamorig:HeadTop_End' ||
    (cy >= neckY && ax < armX * 0.55) ||
    (cy >= headCutY && ax < armX * 0.45)
  ) {
    return 'body_head';
  }

  if (cy >= armY - 0.25 && (ax > upperArmCutX || isArmBone(topBone))) {
    if (ax > handCutX || topBone.includes('Hand')) return 'body_hands';
    if (ax > forearmCutX || topBone.includes('ForeArm')) return 'body_forearms';
    if (ax > upperArmCutX || topBone.includes('Arm')) return 'body_upper_arms';
  }

  if (cy >= torsoBottomY) return 'body_torso';
  if (cy >= pelvisBottomY) return 'body_pelvis';
  if (cy >= thighBottomY) return 'body_thighs';
  if (cy >= calfBottomY) return 'body_calves';
  return 'body_feet';
}

const buckets = new Map(REGIONS.map((r) => [r, []]));
for (let t = 0; t < allIndices.length; t += 3) {
  const i0 = allIndices[t];
  const i1 = allIndices[t + 1];
  const i2 = allIndices[t + 2];
  buckets.get(classifyTriangle(i0, i1, i2)).push(i0, i1, i2);
}

const baseMat = structuredClone(J.materials[0]);
const newMaterials = [];
const newPrimitives = [];

const align4 = (n) => (n + 3) & ~3;
const binParts = [];
let binLen = 0;
const newBufferViews = [];
const newAccessors = [];
const viewMap = new Map();
const accMap = new Map();

const keepView = (i) => {
  if (viewMap.has(i)) return viewMap.get(i);
  const bv = J.bufferViews[i];
  const off = align4(binLen);
  const bytes = bin0.subarray(bv.byteOffset || 0, (bv.byteOffset || 0) + bv.byteLength);
  binParts.push(Buffer.alloc(off - binLen), bytes);
  binLen = off + bytes.length;
  const next = newBufferViews.length;
  viewMap.set(i, next);
  newBufferViews.push({ ...bv, buffer: 0, byteOffset: off });
  return next;
};

const keepAcc = (i) => {
  if (accMap.has(i)) return accMap.get(i);
  const a = structuredClone(J.accessors[i]);
  if (a.bufferView !== undefined) a.bufferView = keepView(a.bufferView);
  const next = newAccessors.length;
  accMap.set(i, next);
  newAccessors.push(a);
  return next;
};

for (const img of J.images || []) {
  if (img.bufferView !== undefined) img.bufferView = keepView(img.bufferView);
}
const remappedAttrs = {};
for (const [k, accIdx] of Object.entries(sharedAttrs)) {
  remappedAttrs[k] = keepAcc(accIdx);
}
for (const skin of J.skins || []) {
  if (skin.inverseBindMatrices !== undefined) {
    skin.inverseBindMatrices = keepAcc(skin.inverseBindMatrices);
  }
}
for (const anim of J.animations || []) {
  for (const s of anim.samplers || []) {
    s.input = keepAcc(s.input);
    s.output = keepAcc(s.output);
  }
}

const useU32 = pos.length > 65535;
const summary = {};
for (const region of REGIONS) {
  const idxs = buckets.get(region);
  summary[region] = idxs.length / 3;
  if (idxs.length === 0) continue;
  const matIdx = newMaterials.length;
  newMaterials.push({ ...structuredClone(baseMat), name: region });

  const byteLen = idxs.length * (useU32 ? 4 : 2);
  const idxBuf = Buffer.alloc(byteLen);
  let minIdx = Infinity;
  let maxIdx = -Infinity;
  for (let i = 0; i < idxs.length; i++) {
    const v = idxs[i];
    if (v < minIdx) minIdx = v;
    if (v > maxIdx) maxIdx = v;
    if (useU32) idxBuf.writeUInt32LE(v, i * 4);
    else idxBuf.writeUInt16LE(v, i * 2);
  }
  const off = align4(binLen);
  binParts.push(Buffer.alloc(off - binLen), idxBuf);
  binLen = off + byteLen;
  const bvIdx = newBufferViews.length;
  newBufferViews.push({ buffer: 0, byteOffset: off, byteLength: byteLen, target: 34963 });
  const accIdx = newAccessors.length;
  newAccessors.push({
    bufferView: bvIdx,
    componentType: useU32 ? 5125 : 5123,
    count: idxs.length,
    type: 'SCALAR',
    min: [minIdx],
    max: [maxIdx],
  });
  newPrimitives.push({
    attributes: { ...remappedAttrs },
    indices: accIdx,
    material: matIdx,
  });
}

J.materials = newMaterials;
J.meshes[0].primitives = newPrimitives;
J.bufferViews = newBufferViews;
J.accessors = newAccessors;
const padBin = align4(binLen) - binLen;
if (padBin > 0) {
  binParts.push(Buffer.alloc(padBin));
  binLen += padBin;
}
J.buffers = [{ byteLength: binLen }];

const jsonBuf0 = Buffer.from(JSON.stringify(J), 'utf8');
const padJson = align4(jsonBuf0.length) - jsonBuf0.length;
const jsonBuf = padJson > 0 ? Buffer.concat([jsonBuf0, Buffer.alloc(padJson, 0x20)]) : jsonBuf0;
const binBuf = Buffer.concat(binParts);

const totalLen = 12 + 8 + jsonBuf.length + 8 + binBuf.length;
const header = Buffer.alloc(12);
header.write('glTF', 0, 'ascii');
header.writeUInt32LE(2, 4);
header.writeUInt32LE(totalLen, 8);

const jHdr = Buffer.alloc(8);
jHdr.writeUInt32LE(jsonBuf.length, 0);
jHdr.write('JSON', 4, 'ascii');

const bHdr = Buffer.alloc(8);
bHdr.writeUInt32LE(binBuf.length, 0);
bHdr.write('BIN\0', 4, 'ascii');

fs.writeFileSync(dstPath, Buffer.concat([header, jHdr, jsonBuf, bHdr, binBuf]));
console.log('SPLIT_JSON ' + JSON.stringify({ regions: summary, total_tris: allIndices.length / 3 }));
