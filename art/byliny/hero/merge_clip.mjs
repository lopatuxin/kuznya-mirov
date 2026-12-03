// Переносит или заменяет именованный клип из модели-источника в целевую glb,
// не трогая остальные клипы, веса и узлы целевой модели и убирая неиспользуемые
// буферы заменённого клипа.
// Запуск из корня репозитория:
//   node art/byliny/hero/merge_clip.mjs <целевая.glb> <источник.glb> <имя_клипа> <выход.glb>
import fs from "fs";

const [dstPath, srcPath, clipName, outPath] = process.argv.slice(2);
if (!dstPath || !srcPath || !clipName || !outPath) {
  throw new Error("использование: node merge_clip.mjs <целевая.glb> <источник.glb> <имя_клипа> <выход.glb>");
}

const readGlb = (p) => {
  const buf = fs.readFileSync(p);
  const jl = buf.readUInt32LE(12);
  const binStart = 20 + jl + 8;
  const binLen = buf.readUInt32LE(20 + jl);
  return {
    J: JSON.parse(buf.subarray(20, 20 + jl).toString("utf8")),
    bin: buf.subarray(binStart, binStart + binLen),
  };
};

const A = readGlb(dstPath);
const B = readGlb(srcPath);
const anim = (B.J.animations || []).find((a) => a.name === clipName);
if (!anim) throw new Error(`в источнике нет клипа «${clipName}»`);

const dstByName = new Map();
for (let i = 0; i < (A.J.nodes || []).length; i++) {
  const name = A.J.nodes[i].name;
  if (typeof name === "string" && name.length > 0) dstByName.set(name, i);
}

const channelNodeMap = new Map();
for (const c of anim.channels) {
  const srcIdx = c.target.node;
  if (channelNodeMap.has(srcIdx)) continue;
  const srcName = B.J.nodes?.[srcIdx]?.name;
  if (typeof srcName !== "string" || srcName.length === 0) {
    throw new Error(`канал клипа «${clipName}» ссылается на безымянный узел ${srcIdx}`);
  }
  const dstIdx = dstByName.get(srcName);
  if (dstIdx === undefined) {
    throw new Error("в целевой модели нет узла " + srcName);
  }
  channelNodeMap.set(srcIdx, dstIdx);
}

// Drop any existing clip with the same name and compact A's accessors/bufferViews so re-runs never leak bytes.
A.J.animations = (A.J.animations || []).filter((a) => a.name !== clipName);

const align4 = (n) => (n + 3) & ~3;
const binParts = [];
let binLen = 0;
const newBufferViews = [];
const newAccessors = [];

const viewMapA = new Map();
const accMapA = new Map();

const keepViewA = (i) => {
  if (viewMapA.has(i)) return viewMapA.get(i);
  const bv = A.J.bufferViews[i];
  const off = align4(binLen);
  const bytes = A.bin.subarray(bv.byteOffset || 0, (bv.byteOffset || 0) + bv.byteLength);
  binParts.push(Buffer.alloc(off - binLen), bytes);
  binLen = off + bytes.length;
  const next = newBufferViews.length;
  viewMapA.set(i, next);
  newBufferViews.push({ ...bv, buffer: 0, byteOffset: off });
  return next;
};

const keepAccA = (i) => {
  if (accMapA.has(i)) return accMapA.get(i);
  const a = { ...A.J.accessors[i] };
  if (a.bufferView !== undefined) a.bufferView = keepViewA(a.bufferView);
  if (a.sparse) {
    a.sparse = {
      ...a.sparse,
      indices: { ...a.sparse.indices, bufferView: keepViewA(a.sparse.indices.bufferView) },
      values: { ...a.sparse.values, bufferView: keepViewA(a.sparse.values.bufferView) },
    };
  }
  const next = newAccessors.length;
  accMapA.set(i, next);
  newAccessors.push(a);
  return next;
};

for (const img of A.J.images || []) {
  if (img.bufferView !== undefined) img.bufferView = keepViewA(img.bufferView);
}
for (const mesh of A.J.meshes || []) {
  for (const prim of mesh.primitives || []) {
    if (prim.indices !== undefined) prim.indices = keepAccA(prim.indices);
    for (const key of Object.keys(prim.attributes || {})) {
      prim.attributes[key] = keepAccA(prim.attributes[key]);
    }
    for (const target of prim.targets || []) {
      for (const key of Object.keys(target)) target[key] = keepAccA(target[key]);
    }
  }
}
for (const skin of A.J.skins || []) {
  if (skin.inverseBindMatrices !== undefined) {
    skin.inverseBindMatrices = keepAccA(skin.inverseBindMatrices);
  }
}
for (const keptAnim of A.J.animations) {
  for (const s of keptAnim.samplers || []) {
    s.input = keepAccA(s.input);
    s.output = keepAccA(s.output);
  }
}

const viewMapB = new Map();
const accMapB = new Map();
const copyAccB = (i) => {
  if (accMapB.has(i)) return accMapB.get(i);
  const a = B.J.accessors[i];
  const bv = B.J.bufferViews[a.bufferView];
  if (!viewMapB.has(a.bufferView)) {
    const off = align4(binLen);
    const bytes = B.bin.subarray(bv.byteOffset || 0, (bv.byteOffset || 0) + bv.byteLength);
    binParts.push(Buffer.alloc(off - binLen), bytes);
    binLen = off + bytes.length;
    viewMapB.set(a.bufferView, newBufferViews.length);
    newBufferViews.push({
      buffer: 0,
      byteOffset: off,
      byteLength: bv.byteLength,
      ...(bv.byteStride ? { byteStride: bv.byteStride } : {}),
    });
  }
  const na = { ...a, bufferView: viewMapB.get(a.bufferView) };
  accMapB.set(i, newAccessors.length);
  newAccessors.push(na);
  return accMapB.get(i);
};

const samplers = anim.samplers.map((s) => ({
  input: copyAccB(s.input),
  output: copyAccB(s.output),
  interpolation: s.interpolation,
}));
const channels = anim.channels.map((c) => ({
  sampler: c.sampler,
  target: { node: channelNodeMap.get(c.target.node), path: c.target.path },
}));

A.J.bufferViews = newBufferViews;
A.J.accessors = newAccessors;
A.J.animations.push({ name: clipName, samplers, channels });

const bin = Buffer.concat(binParts);
if (A.J.buffers && A.J.buffers[0]) {
  A.J.buffers[0].byteLength = bin.length;
}
const jsb0 = Buffer.from(JSON.stringify(A.J));
const jsb = Buffer.concat([jsb0, Buffer.alloc((4 - (jsb0.length % 4)) % 4, 0x20)]);
const binPad = Buffer.alloc((4 - (bin.length % 4)) % 4);
const head = Buffer.alloc(20);
head.writeUInt32LE(0x46546c67, 0);
head.writeUInt32LE(2, 4);
head.writeUInt32LE(20 + jsb.length + 8 + bin.length + binPad.length, 8);
head.writeUInt32LE(jsb.length, 12);
head.writeUInt32LE(0x4e4f534a, 16);
const binHead = Buffer.alloc(8);
binHead.writeUInt32LE(bin.length + binPad.length, 0);
binHead.writeUInt32LE(0x004e4942, 4);
fs.writeFileSync(outPath, Buffer.concat([head, jsb, binHead, bin, binPad]));

console.log(
  JSON.stringify({
    nodes: A.J.nodes.length,
    animations: A.J.animations.map((a) => a.name),
    mergedClip: clipName,
    channels: channels.length,
    keys: anim.samplers.length ? B.J.accessors[anim.samplers[0].input].count : 0,
    bytes: 20 + jsb.length + 8 + bin.length + binPad.length,
  })
);
