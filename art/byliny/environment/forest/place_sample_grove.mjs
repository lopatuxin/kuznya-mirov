// Temporarily register `spruce_tall_01.glb` in `games/byliny/game.json`, copy the sample GLB,
// set gentle forest wind `[1.4, 0.35]` in `games/byliny/scene.json`, and place a showcase grove
// of 9 hero spruces perched on the SW & West cliffs near hero spawn so both the alpha-cutout
// foliage look and live 3D wind sway can be inspected directly in the running game!
//
// Run:
//   node art/byliny/environment/forest/place_sample_grove.mjs

import { copyFileSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const REPO = resolve(HERE, "../../../..");
const GAME_DIR = join(REPO, "games/byliny");
const SAMPLE_GLB = join(HERE, "work/sample/spruce_v3/spruce_tall_01.glb");
const MODEL_OUT = join(GAME_DIR, "models/spruce_tall_01.glb");

// Sample grove perched on the SW foreground cliff shoulder & adjacent West cliffs right near spawn (104, 242)
// Exact cliff tops in SW (Скала ЮЗ-2..5, Тыл ЮЗ-2..4): Z ~ 5.8..6.8 m, sunk ~0.75 m so roots seat solidly!
const SAMPLE_GROVE = [
  { name: "Ель-образец ЮЗ-1", cx: 61.5, cy: 249.5, z: 5.55, height: 10.6, rot:  24, sway: 0.24 },
  { name: "Ель-образец ЮЗ-2", cx: 55.0, cy: 246.0, z: 5.75, height: 11.8, rot: 142, sway: 0.22 },
  { name: "Ель-образец ЮЗ-3", cx: 51.0, cy: 252.5, z: 5.70, height: 12.6, rot: 268, sway: 0.20 },
  { name: "Ель-образец ЮЗ-4", cx: 44.5, cy: 242.5, z: 5.85, height: 11.2, rot:  86, sway: 0.24 },
  { name: "Ель-образец ЮЗ-5", cx: 39.5, cy: 249.5, z: 5.85, height: 12.4, rot: 198, sway: 0.21 },
  { name: "Ель-образец ЮЗ-6", cx: 65.5, cy: 254.0, z: 5.30, height:  8.8, rot: 315, sway: 0.28 },
  // Couple on SE cliff shoulder right across the road (X ~ 156..167, Y ~ 244..254) for stereo framing at spawn!
  { name: "Ель-образец ЮВ-1", cx: 158.0, cy: 249.0, z: 5.50, height: 10.2, rot:  62, sway: 0.25 },
  { name: "Ель-образец ЮВ-2", cx: 165.0, cy: 245.5, z: 5.75, height: 12.0, rot: 175, sway: 0.22 },
  { name: "Ель-образец ЮВ-3", cx: 162.0, cy: 254.5, z: 5.45, height: 11.2, rot: 294, sway: 0.24 },
];

function main() {
  copyFileSync(SAMPLE_GLB, MODEL_OUT);

  const gamePath = join(GAME_DIR, "game.json");
  const game = JSON.parse(readFileSync(gamePath, "utf8"));
  game.files.models.spruce_tall_01 = {
    path: "models/spruce_tall_01.glb",
  };
  writeFileSync(gamePath, JSON.stringify(game, null, 2) + "\n", "utf8");

  const scenePath = join(GAME_DIR, "scene.json");
  const scene = JSON.parse(readFileSync(scenePath, "utf8"));
  const preserved = scene.objects.filter(
    (o) => !(o.name && o.name.startsWith("Ель-образец "))
  );
  const placed = SAMPLE_GROVE.map((t) => {
    const footprint = 1.2;
    return {
      name: t.name,
      model: "spruce_tall_01",
      position: [+(t.cx - footprint / 2).toFixed(2), +(t.cy - footprint / 2).toFixed(2), t.z],
      size: [footprint, footprint],
      height: t.height,
      rotation: t.rot,
      sway: t.sway,
    };
  });
  const all = [...preserved, ...placed];
  const lines = all.map((o) => `    ${JSON.stringify(o)}`).join(",\n");
  writeFileSync(
    scenePath,
    `{\n  "wind": [1.4, 0.35],\n  "objects": [\n${lines}\n  ]\n}\n`,
    "utf8"
  );
  console.log(`Copied spruce_tall_01.glb and placed ${placed.length} sample spruces with wind [1.4, 0.35].`);
}

main();
