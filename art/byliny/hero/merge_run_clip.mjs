// Переносит клип «Бег» из модели-источника в целевую glb, не трогая её ходьбу, веса и узлы.
// Нужно потому, что повторный экспорт ходьбы через Blender сжимает её темп (сетка fps импорта),
// а веса подола правятся hem.mjs поверх готового файла: целевая модель остаётся байт-в-байт,
// к ней лишь дописывается анимация бега с переиндексацией узлов по именам.
// Запуск из корня репозитория:
//   node art/byliny/hero/merge_run_clip.mjs <целевая.glb> <источник.glb> <выход.glb>
import fs from "fs";

const [dstPath, srcPath, outPath] = process.argv.slice(2);
const read = (p) => {
  const buf = fs.readFileSync(p);
  const jl = buf.readUInt32LE(12);
  const binStart = 20 + jl + 8;
  const binLen = buf.readUInt32LE(20 + jl);
  return { buf, J: JSON.parse(buf.subarray(20, 20 + jl).toString("utf8")), bin: buf.subarray(binStart, binStart + binLen) };
};
const A = read(dstPath);
const B = read(srcPath);
const anim = B.J.animations.find((a) => a.name === "Бег");
if (!anim) throw new Error("в источнике нет клипа «Бег»");
if (A.J.animations.some((a) => a.name === "Бег")) throw new Error("в целевой модели уже есть «Бег»");

const nodeMap = B.J.nodes.map((n) => {
  const i = A.J.nodes.findIndex((m) => m.name === n.name);
  if (i < 0) throw new Error("в целевой модели нет узла " + n.name);
  return i;
});

const align4 = (n) => (n + 3) & ~3;
const binParts = [A.bin];
let binLen = A.bin.length;
const viewMap = new Map();
const accMap = new Map();
const copyAcc = (i) => {
  if (accMap.has(i)) return accMap.get(i);
  const a = B.J.accessors[i];
  const bv = B.J.bufferViews[a.bufferView];
  if (!viewMap.has(a.bufferView)) {
    const off = align4(binLen);
    const bytes = B.bin.subarray(bv.byteOffset || 0, (bv.byteOffset || 0) + bv.byteLength);
    binParts.push(Buffer.alloc(off - binLen), bytes);
    binLen = off + bytes.length;
    viewMap.set(a.bufferView, A.J.bufferViews.length);
    A.J.bufferViews.push({ buffer: 0, byteOffset: off, byteLength: bv.byteLength, ...(bv.byteStride ? { byteStride: bv.byteStride } : {}) });
  }
  const na = { ...a, bufferView: viewMap.get(a.bufferView) };
  accMap.set(i, A.J.accessors.length);
  A.J.accessors.push(na);
  return accMap.get(i);
};
const samplers = anim.samplers.map((s) => ({ input: copyAcc(s.input), output: copyAcc(s.output), interpolation: s.interpolation }));
const channels = anim.channels.map((c) => ({ sampler: c.sampler, target: { node: nodeMap[c.target.node], path: c.target.path } }));
A.J.animations.push({ name: "Бег", samplers, channels });

const bin = Buffer.concat(binParts);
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
console.log(JSON.stringify({
  nodes: A.J.nodes.length,
  animations: A.J.animations.map((a) => a.name),
  runChannels: channels.length,
  runKeys: anim.samplers.length ? B.J.accessors[anim.samplers[0].input].count : 0,
}));
