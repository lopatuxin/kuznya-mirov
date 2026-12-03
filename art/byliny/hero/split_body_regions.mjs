// Разбивает сетку базового тела Добрыни (dobrynya_base.glb) на именованные области материалов
// (body_head, body_torso, body_upper_arms, body_forearms, body_hands, body_pelvis, body_thighs,
// body_calves, body_feet), чтобы сменная одежда скрывала закрытые участки тела ключом `hide`
// (Фаза 67). Все вершины, нормали, UV, веса костей, текстуры и все клипы анимаций сохраняются
// без изменений и без переэкспорта из Blender.
//
// Запуск:
//   node art/byliny/hero/split_body_regions.mjs <вход.glb> <выход.glb>
import fs from "fs";

const [srcPath, dstPath] = process.argv.slice(2);
if (!srcPath || !dstPath) {
  throw new Error("использование: node split_body_regions.mjs <вход.glb> <выход.glb>");
}

const REGIONS = [
  "body_head",
  "body_torso",
  "body_upper_arms",
  "body_forearms",
  "body_hands",
  "body_pelvis",
  "body_thighs",
  "body_calves",
  "body_feet",
];

const buf = fs.readFileSync(srcPath);
const jl = buf.readUInt32LE(12);
const J = JSON.parse(buf.subarray(20, 20 + jl).toString("utf8"));
const binStart = 20 + jl + 8;
const binLen0 = buf.readUInt32LE(20 + jl);
const bin0 = buf.subarray(binStart, binStart + binLen0);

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
// Merge all existing primitive indices if the file was already split before (idempotent re-run).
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
    name.includes("Arm") ||
    name.includes("Hand") ||
    name.includes("Index") ||
    name.includes("Middle") ||
    name.includes("Ring") ||
    name.includes("Pinky") ||
    name.includes("Thumb")
  );
}

function classifyTriangle(i0, i1, i2) {
  const cx = (pos[i0][0] + pos[i1][0] + pos[i2][0]) / 3;
  const cy = (pos[i0][1] + pos[i1][1] + pos[i2][1]) / 3; // glTF Y = height
  const ax = Math.abs(cx);

  // Accumulate joint weights across the 3 vertices of the triangle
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
  let topBone = "";
  let topWeight = -1;
  for (const [bn, w] of score.entries()) {
    if (w > topWeight) {
      topWeight = w;
      topBone = bn;
    }
  }

  // Head & visible neck down to inside front collarbone line (Z >= 1.415 near neck centerline, >= 1.455 on shoulders)
  if ((cy >= 1.455 && (topBone === "mixamorig:Head" || topBone === "mixamorig:Neck" || topBone === "mixamorig:HeadTop_End" || ax < 0.115)) ||
      (cy >= 1.415 && ax < 0.095)) {
    return "body_head";
  }

  // Arms & hands (separated cleanly by X along T-pose arm axis)
  if (cy >= 1.15 && (ax > 0.25 || isArmBone(topBone))) {
    if (ax > 0.605 || topBone.includes("Hand")) return "body_hands";
    if (ax > 0.45) return "body_forearms";
    if (ax > 0.25) return "body_upper_arms";
  }

  // Torso (chest, back, shoulders, waist down to 0.96 m)
  if (cy >= 0.96) {
    return "body_torso";
  }

  // Pelvis / hips (0.80 .. 0.96 m)
  if (cy >= 0.80) {
    return "body_pelvis";
  }

  // Thighs & knees (0.40 .. 0.80 m)
  if (cy >= 0.40) {
    return "body_thighs";
  }

  // Calves / lower shins (0.12 .. 0.40 m)
  if (cy >= 0.12) {
    return "body_calves";
  }

  // Ankles & feet (< 0.12 m)
  return "body_feet";
}

const buckets = new Map(REGIONS.map((r) => [r, []]));
for (let t = 0; t < allIndices.length; t += 3) {
  const i0 = allIndices[t];
  const i1 = allIndices[t + 1];
  const i2 = allIndices[t + 2];
  const region = classifyTriangle(i0, i1, i2);
  buckets.get(region).push(i0, i1, i2);
}

// Base material template (all regions share the exact same texture/factors so zero extra GPU texture memory)
const baseMat = structuredClone(J.materials[0]);
const newMaterials = [];
const newPrimitives = [];

// Rebuild binary buffer cleanly, keeping all existing views except old index views, and appending new index views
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
    type: "SCALAR",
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

const jsonBuf0 = Buffer.from(JSON.stringify(J), "utf8");
const padJson = align4(jsonBuf0.length) - jsonBuf0.length;
const jsonBuf = padJson > 0 ? Buffer.concat([jsonBuf0, Buffer.alloc(padJson, 0x20)]) : jsonBuf0;
const binBuf = Buffer.concat(binParts);

const totalLen = 12 + 8 + jsonBuf.length + 8 + binBuf.length;
const header = Buffer.alloc(12);
header.write("glTF", 0, "ascii");
header.writeUInt32LE(2, 4);
header.writeUInt32LE(totalLen, 8);

const jHdr = Buffer.alloc(8);
jHdr.writeUInt32LE(jsonBuf.length, 0);
jHdr.write("JSON", 4, "ascii");

const bHdr = Buffer.alloc(8);
bHdr.writeUInt32LE(binBuf.length, 0);
bHdr.write("BIN\0", 4, "ascii");

fs.writeFileSync(dstPath, Buffer.concat([header, jHdr, jsonBuf, bHdr, binBuf]));
console.log("SPLIT_JSON " + JSON.stringify({ regions: summary, total_tris: allIndices.length / 3 }));
