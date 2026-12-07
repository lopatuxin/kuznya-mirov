// Generate canonical `brief.md`, `dims.py`, `<asset_id>.py`, and `materials.py` for all 12
// Byliny AAA river foliage & understory assets under `art/byliny/environment/river_foliage/`.
// Reads exact measured UV bounding boxes from each atlas's `tiles.json`.

import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const REPO = resolve(HERE, "../../../..");
const MAT_ROOT = join(REPO, "art/byliny/materials/fairytale_rus");

const ASSETS = [
  {
    id: "river_willow_bush_01",
    scene: "Byliny_RiverWillowBush",
    prefix: "RWB",
    kind: "shrub",
    atlas: "foliage_willow_bush",
    size: [2.05, 1.95, 1.85],
    budget: 1800,
    hasBark: true,
    label: "wild Slavic riverbank osier willow shrub (прибрежный ивняк)",
    silhouette: "graceful cascading fountain silhouette of 6 asymmetric weeping willow lobes, narrow lance-shaped silvery-olive leaves with warm golden tips, crooked brown-olive willow canes visible in inner clefts, and 360-deg ground-draping drooping shoots",
    matCfg: {
      hue: 0.495, sat: 0.95, val: 1.04,
      leaf_rough: [0.58, 0.76], rim_rough: 0.84, vein_bump: 0.64, undul_bump: 0.24,
      bark_color: "#87745c", bark_moss: "#4f6331", bark_scale: 0.34, bark_seed: 21,
      normal_strength: 0.65, sss_weight: 0.16,
    },
    lobes: [
      ["center_top",  [ 0.02,  0.04, 1.32], 0.34, 0.34, 0.48],
      ["center_mid",  [ 0.00, -0.06, 0.72], 0.44, 0.46, 0.42],
      ["left_upper",  [-0.60,  0.08, 1.00], 0.38, 0.40, 0.38],
      ["right_upper", [ 0.62,  0.10, 0.96], 0.38, 0.40, 0.38],
      ["skirt_left",  [-0.50, -0.30, 0.32], 0.46, 0.46, 0.30],
      ["skirt_right", [ 0.52, -0.28, 0.30], 0.46, 0.46, 0.30],
      ["skirt_back",  [-0.02,  0.48, 0.36], 0.50, 0.44, 0.32],
    ],
  },
  {
    id: "bush_rowan_01",
    scene: "Byliny_BushRowan",
    prefix: "BRW",
    kind: "shrub",
    atlas: "foliage_rowan",
    size: [1.72, 1.62, 1.52],
    budget: 1800,
    hasBark: true,
    label: "wild Slavic riverbank viburnum / rowan berry shrub (прибрежная калина / рябина)",
    silhouette: "5 asymmetric billowing lobes with serrated olive-green and bronze-blushed leaves accented by natural ruby-crimson berry clusters across upper/outer crowns, crooked dark canes in clefts, and lush leafy green 360-deg lower skirt",
    matCfg: {
      hue: 0.498, sat: 0.96, val: 1.05,
      leaf_rough: [0.52, 0.74], rim_rough: 0.82, vein_bump: 0.68, undul_bump: 0.24,
      bark_color: "#806b56", bark_moss: "#4d6130", bark_scale: 0.34, bark_seed: 29,
      normal_strength: 0.65, sss_weight: 0.15,
    },
    lobes: [
      ["center_top",  [ 0.02,  0.03, 1.06], 0.30, 0.32, 0.42],
      ["center_mid",  [ 0.01, -0.06, 0.56], 0.39, 0.42, 0.36],
      ["left_upper",  [-0.52,  0.07, 0.80], 0.33, 0.35, 0.32],
      ["right_upper", [ 0.52,  0.09, 0.82], 0.33, 0.35, 0.32],
      ["skirt_left",  [-0.40, -0.28, 0.24], 0.40, 0.42, 0.23],
      ["skirt_right", [ 0.42, -0.26, 0.25], 0.40, 0.42, 0.23],
      ["skirt_back",  [-0.02,  0.42, 0.27], 0.44, 0.40, 0.26],
    ],
  },
  {
    id: "bush_autumn_01",
    scene: "Byliny_BushAutumn",
    prefix: "BAU",
    kind: "shrub",
    atlas: "foliage_autumn_bush",
    size: [1.62, 1.54, 1.32],
    budget: 1800,
    hasBark: true,
    label: "low spreading Slavic early-autumn riverbank shrub (осенний береговой куст)",
    silhouette: "wide grounded low-spreading asymmetric multi-lobe dome transitioning from deep mossy-olive 360-deg lower skirts into warm amber-gold, honey-ochre, and copper-russet upper crown shoots with dark crooked canes visible in clefts",
    matCfg: {
      hue: 0.496, sat: 0.93, val: 1.04,
      leaf_rough: [0.58, 0.76], rim_rough: 0.84, vein_bump: 0.66, undul_bump: 0.24,
      bark_color: "#8a745b", bark_moss: "#546733", bark_scale: 0.34, bark_seed: 37,
      normal_strength: 0.65, sss_weight: 0.16,
    },
    lobes: [
      ["center_top",  [-0.03,  0.04, 0.92], 0.34, 0.34, 0.36],
      ["center_mid",  [ 0.00, -0.06, 0.48], 0.40, 0.42, 0.32],
      ["left_upper",  [-0.46,  0.06, 0.68], 0.34, 0.35, 0.29],
      ["right_upper", [ 0.48,  0.10, 0.62], 0.31, 0.33, 0.27],
      ["skirt_left",  [-0.42, -0.24, 0.22], 0.40, 0.42, 0.21],
      ["skirt_right", [ 0.44, -0.22, 0.22], 0.40, 0.42, 0.21],
      ["skirt_back",  [ 0.00,  0.38, 0.24], 0.44, 0.38, 0.23],
    ],
  },
  {
    id: "river_cattails_01",
    scene: "Byliny_RiverCattails",
    prefix: "RCT",
    kind: "clump",
    atlas: "foliage_cattails",
    size: [1.15, 1.10, 1.62],
    budget: 750,
    hasBark: false,
    label: "Slavic river cattails and tall riparian reeds (рогоз и камыш)",
    silhouette: "natural asymmetrical emerging reed stand with arching sword-like olive & straw blades fanning outward from a compact base, punctuated by tall dark-velvet cylindrical cattail heads and feathery tan reed plumes",
    matCfg: {
      hue: 0.494, sat: 0.94, val: 1.05,
      leaf_rough: [0.64, 0.84], rim_rough: 0.88, vein_bump: 0.60, undul_bump: 0.20,
      normal_strength: 0.60, sss_weight: 0.14,
    },
  },
  {
    id: "river_sedge_01",
    scene: "Byliny_RiverSedge",
    prefix: "RSG",
    kind: "clump",
    atlas: "foliage_sedge",
    size: [1.05, 1.00, 0.76],
    budget: 600,
    hasBark: false,
    label: "Slavic riverbank cascading sedge tussock (береговая осока)",
    silhouette: "graceful fountain-like tussock of long ribbon sedge blades arching upward and cascading outward to kiss the riverbank lip on all sides, mixing deep damp river-emerald, warm olive, straw tips, and slender seed spikes",
    matCfg: {
      hue: 0.494, sat: 0.95, val: 1.05,
      leaf_rough: [0.62, 0.80], rim_rough: 0.86, vein_bump: 0.58, undul_bump: 0.20,
      normal_strength: 0.60, sss_weight: 0.15,
    },
  },
  {
    id: "river_fern_cluster_01",
    scene: "Byliny_RiverFern",
    prefix: "RFN",
    kind: "clump",
    atlas: "foliage_fern",
    size: [1.25, 1.20, 0.66],
    budget: 650,
    hasBark: false,
    label: "Slavic shaded riverbank woodland fern rosette (прибрежный папоротник)",
    silhouette: "lush 3-tier radiating rosette of deeply pinnate arched fern fronds curving outward from a shadowed central crown with warm autumn-tipped upper fronds and curling young inner fronds",
    matCfg: {
      hue: 0.492, sat: 0.93, val: 1.06,
      leaf_rough: [0.60, 0.78], rim_rough: 0.84, vein_bump: 0.64, undul_bump: 0.22,
      normal_strength: 0.62, sss_weight: 0.16,
    },
  },
  {
    id: "grass_tuft_autumn",
    scene: "Byliny_GrassAutumn",
    prefix: "GTA",
    kind: "clump",
    atlas: "foliage_meadow_grass",
    size: [0.95, 0.90, 0.54],
    budget: 500,
    hasBark: false,
    label: "Slavic early-autumn riverside meadow grass clump (осенняя луговая трава)",
    silhouette: "soft tousled radiating clump of fine curving olive-green and warm straw-gold grass blades with airy wheat-gold seed panicles rising lightly above the blades",
    matCfg: {
      hue: 0.495, sat: 0.92, val: 1.04,
      leaf_rough: [0.66, 0.84], rim_rough: 0.88, vein_bump: 0.54, undul_bump: 0.18,
      normal_strength: 0.55, sss_weight: 0.15,
    },
  },
  {
    id: "weed_clump_tall",
    scene: "Byliny_WeedTall",
    prefix: "WCT",
    kind: "clump",
    atlas: "foliage_river_herbs",
    size: [1.08, 1.02, 0.82],
    budget: 650,
    hasBark: false,
    label: "wild Slavic riverbank broadleaf herb & tall weed clump (прибрежное разнотравье: лопух, таволга, полынь)",
    silhouette: "wide ground-hugging rosette of ribbed broad burdock/butterbur leaves with feathery tall wild meadowsweet, wormwood, and sorrel herb stalks rising organically through the center",
    matCfg: {
      hue: 0.495, sat: 0.94, val: 1.05,
      leaf_rough: [0.62, 0.80], rim_rough: 0.86, vein_bump: 0.66, undul_bump: 0.22,
      normal_strength: 0.62, sss_weight: 0.14,
    },
  },
  {
    id: "river_lily_pads_01",
    scene: "Byliny_RiverLilies",
    prefix: "RLP",
    kind: "aquatic",
    atlas: "foliage_lily_pads",
    size: [1.75, 1.45, 0.14],
    budget: 480,
    hasBark: false,
    label: "Slavic river floating water-lily pads & yellow pond-lilies (кувшинки и кубышки)",
    silhouette: "natural elongated drift of cupped notched river-emerald and bronze-rimmed lily pads of varied sizes with curled rims and delicate yellow Nuphar and creamy-white Nymphaea blossoms",
    matCfg: {
      hue: 0.496, sat: 0.95, val: 1.06,
      leaf_rough: [0.44, 0.66], rim_rough: 0.72, vein_bump: 0.70, undul_bump: 0.20,
      normal_strength: 0.70, sss_weight: 0.10,
    },
  },
  {
    id: "river_understory_grass_01",
    scene: "Byliny_UnderstoryGrass",
    prefix: "RUG",
    kind: "understory",
    atlas: "foliage_understory_grass",
    size: [0.96, 0.92, 0.24],
    budget: 380,
    hasBark: false,
    label: "low spreading Slavic riverbank fine-grass understory carpet (мелкий травяной подшёрсток)",
    silhouette: "low 4:1 ground-hugging multi-tuft carpet of 7 irregular fine soft riverbank grass & moss cushions with terrain-blended upward normals and natural airy breaks (zero square tile edges)",
    matCfg: {
      hue: 0.492, sat: 0.90, val: 1.02,
      leaf_rough: [0.68, 0.86], rim_rough: 0.90, vein_bump: 0.52, undul_bump: 0.18,
      normal_strength: 0.50, sss_weight: 0.14,
    },
  },
  {
    id: "river_understory_clover_01",
    scene: "Byliny_UnderstoryClover",
    prefix: "RUC",
    kind: "understory",
    atlas: "foliage_understory_clover",
    size: [0.96, 0.92, 0.20],
    budget: 380,
    hasBark: false,
    label: "low creeping Slavic riverbank clover & broadleaf groundcover understory (прибрежный подшёрсток с клевером и мать-и-мачехой)",
    silhouette: "irregular 5:1 ground-hugging mat of overlapping three-leaf clover, wood-sorrel, coltsfoot/strawberry leaves, creeping ground-ivy, and sparse tiny muted creamy-ochre wildflowers nesting around bush roots and boulders",
    matCfg: {
      hue: 0.494, sat: 0.92, val: 1.03,
      leaf_rough: [0.62, 0.80], rim_rough: 0.84, vein_bump: 0.62, undul_bump: 0.22,
      normal_strength: 0.56, sss_weight: 0.14,
    },
  },
  {
    id: "river_understory_shore_01",
    scene: "Byliny_UnderstoryShore",
    prefix: "RUS",
    kind: "understory",
    atlas: "foliage_understory_shore",
    size: [0.92, 0.88, 0.26],
    budget: 380,
    hasBark: false,
    label: "damp Slavic waterline riverbank understory carpet (влажный береговой подшёрсток у воды)",
    silhouette: "low 3.5:1 damp bank-edge carpet blending dark mossy cushions, curled amber fallen autumn leaves, baby sedge shoots, tiny young fernlets, and overhanging wet-shore grass draping over clay lips and cobbles",
    matCfg: {
      hue: 0.494, sat: 0.92, val: 1.03,
      leaf_rough: [0.60, 0.82], rim_rough: 0.86, vein_bump: 0.62, undul_bump: 0.22,
      normal_strength: 0.58, sss_weight: 0.14,
    },
  },
];

for (const a of ASSETS) {
  const dir = join(HERE, a.id);
  mkdirSync(join(dir, "parts"), { recursive: true });
  mkdirSync(join(dir, "work"), { recursive: true });
  mkdirSync(join(dir, "review"), { recursive: true });

  const tilesJson = JSON.parse(readFileSync(join(MAT_ROOT, a.atlas, "tiles.json"), "utf8"));
  const t = tilesJson.tiles;
  const atlasPath = join(MAT_ROOT, a.atlas, "color.png");

  // 1) brief.md
  const brief = `ASSET       ${a.id}, ${a.label}, TIER prop (AAA river foliage kit following bush_hazel_01 standard)
VIEWS       ref/front.png (orthographic front elevation, primary silhouette reference); ref/top3q.png (elevated 3/4 view, detail_only=True)
SIZE        X = ${a.size[0]} m, Y = ${a.size[1]} m, Z = ${a.size[2]} m (calibrated to 1.74 m Dobrynya and 1.38 m approved bush_hazel_01)
PROPORTIONS
- overall width x depth x height: ${a.size[0]} m x ${a.size[1]} m x ${a.size[2]} m
- grounded cleanly at Z = 0.0 m with 360-deg organic silhouette so instances rotate freely on slopes & banks
- readable individual leaves/blades/fronds at 60 px/m orthographic 55-deg game camera
PARTS
- main: cohesive single-part botanical model using art/byliny/_lib/foliage_kit.py (${a.hasBark ? "multi-stem woody canes + sculpted 6-tri trimmed sprig cards + per-lobe dome custom normals + COLOR_0 occlusion" : "sculpted curved/arched/domed botanical cards + custom dome/ground split normals + root-to-tip COLOR_0 occlusion"})
SILHOUETTE
- ${a.silhouette}
MATERIALS
- ${a.hasBark ? "bark: layered mossy Slavic bark (512x512 Color+Normal+ORM, doubleSided: false, OPAQUE)\n- " : ""}leaf: 2x2 botanical RGBA atlas (${atlasPath}) baked via foliage_mat.py + Colab GPU into 1024x1024 Color+Normal+ORM (alphaMode: MASK, alphaCutoff: 0.42, doubleSided: true)
TARGET      Kuznya Mirov WebGPU/WebGL2 glTF 2.0 (.glb), orthographic camera elev 55 deg, px_per_m 60.0; budget <= ${a.budget} tris
INFERRED    3D depth around Y axis so every 360-deg rotation holds full volume and grounds cleanly on riverbanks.
`;
  writeFileSync(join(dir, "brief.md"), brief, "utf8");

  // 2) dims.py
  const lobesPy = a.lobes
    ? `\nLOBES = [\n${a.lobes.map(([nm, c, rx, ry, rz]) => `    (${JSON.stringify(nm)}, (${c[0]}, ${c[1]}, ${c[2]}), ${rx}, ${ry}, ${rz}),`).join("\n")}\n]\n`
    : "";
  const roleCols = a.hasBark
    ? `{"bark": "#4a3b2c", "leaf": "#4e6331"}`
    : `{"leaf": "#4e6331"}`;

  const dims = `# Shared dimensions and configuration for Byliny river foliage asset \`${a.id}\`.
SCENE = "${a.scene}"
TIER = "prop"
ASSET_ID = "${a.id}"
PREFIX = "${a.prefix}"
KIND = "${a.kind}"
SIZE = {"x": ${a.size[0]}, "y": ${a.size[1]}, "z": ${a.size[2]}}
CAMERA = {"elev": 55, "az": 0, "px_per_m": 60.0}
LIGHT = {
    "sun_az": -68,
    "sun_el": 34,
    "sun": 0.930,
    "sky": 0.48,
    "sun_color": "#ffe2b0",
    "sky_color": "#b0c8c6",
    "ground": "#4d5932",
}
BUDGET_TRIS = ${a.budget}
KIT_LIBS = [r"..\\..\\..\\_lib\\foliage_kit.py"]

TOTAL_W = ${a.size[0]}
TOTAL_D = ${a.size[1]}
TOTAL_H = ${a.size[2]}
${lobesPy}
# Tight UV bounding boxes measured automatically from ${a.atlas}/tiles.json (Blender V=0 bottom, V=1 top)
ATLAS_TILES = {
    "dense_low":   (${t.bottom_left.uv.join(", ")}),
    "airy_outer":  (${t.bottom_right.uv.join(", ")}),
    "mid_green":   (${t.top_left.uv.join(", ")}),
    "sunlit_gold": (${t.top_right.uv.join(", ")}),
}

FOLIAGE_ATLAS = r"${atlasPath}"
ROLE_COLOURS = ${roleCols}


def M(role):
    return mat(f"{SCENE}_{role}", ROLE_COLOURS.get(role, "#808080"), 0.85)


PARTS = {
    "main": {
        "what": ${JSON.stringify(a.label)},
        "region": {"front": (${(-a.size[0] * 0.56).toFixed(2)}, ${(a.size[0] * 0.56).toFixed(2)}, 0.0, ${(a.size[2] * 1.06).toFixed(2)})},
        "size": {"x": ${a.size[0]}, "y": ${a.size[1]}, "z": ${a.size[2]}},
        "touches": [],
        "need": 0.72,
    },
}
`;
  writeFileSync(join(dir, "dims.py"), dims, "utf8");

  // 3) Master script `<asset_id>.py`
  const master = `# Master script for Byliny river foliage asset \`${a.id}\`.
import os
import bpy
import bmesh
from mathutils import Vector, Matrix

ASSET = r"${dir}"
load_dims(ASSET)


def setup():
    sc = scene_for(SCENE)
    clear(coll(sc, "REF"))
    add_ref_view(
        sc, f"{SCENE}_ref_front", os.path.join(ASSET, "ref", "front.png"),
        "front", real=TOTAL_H, measure="height", anchor="base", tol=0.08, detail_only=False,
    )
    add_ref_view(
        sc, f"{SCENE}_ref_top3q", os.path.join(ASSET, "ref", "top3q.png"),
        "right", real=TOTAL_H, measure="height", anchor="bottom", tol=0.08, detail_only=True,
    )
    add_ruler(sc, max(1.0, TOTAL_H * 1.25), x=max(0.85, TOTAL_W * 0.75), step=0.5)
    return sc


def blockout(sc):
    for pid in PARTS:
        clear(blockout_coll(sc, pid))
    c_main = blockout_coll(sc, "main")
    bm = bmesh.new()
    if KIND == "shrub":
        bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=True, segments=8,
            radius1=0.14, radius2=0.20, depth=0.38,
            matrix=Matrix.Translation((0.0, 0.0, 0.19)),
        )
        for _, (cx, cy, cz), rx, ry, rz in LOBES:
            beam(bm, (0.0, 0.0, 0.14), (cx, cy, cz), 0.05, 0.05)
            res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
            for v in res["verts"]:
                v.co = Vector((v.co.x * rx + cx, v.co.y * ry + cy, max(0.01, v.co.z * rz + cz)))
    else:
        res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        rx, ry, rz = TOTAL_W * 0.48, TOTAL_D * 0.48, TOTAL_H * 0.50
        for v in res["verts"]:
            v.co = Vector((v.co.x * rx, v.co.y * ry, max(0.0, v.co.z * rz + rz)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm(f"{PREFIX}_blk_main", bm, c_main, [M("leaf")])


def build(stage="parts"):
    sc = setup()
    blockout(sc)
    out = os.path.join(ASSET, "review")
    if stage == "blockout":
        for pid in PARTS:
            show_blockout(sc, pid)
        save_scene_copy(sc, os.path.join(ASSET, "work", "calib.blend"))
        return whole_gates(sc, out, need=0.65)
    for pid in PARTS:
        if os.path.exists(os.path.join(ASSET, "parts", pid + ".py")):
            build_part(sc, ASSET, pid)
    save_scene_copy(sc, os.path.join(ASSET, "work", "calib.blend"))
    return whole_gates(sc, out, budget_tris=BUDGET_TRIS)
`;
  writeFileSync(join(dir, `${a.id}.py`), master, "utf8");

  // 4) materials.py (delegates to promoted `art/byliny/_lib/foliage_mat.py` with 3-stage Colab GPU bake!)
  const matScript = `# Layered Blender PBR materials & 3-stage Colab GPU bake config for \`${a.id}\`.
import os

_MAT_LIB = r"${join(REPO, "art/byliny/_lib/foliage_mat.py")}"
exec(open(_MAT_LIB, encoding="utf-8").read())

MAT_CFG = {
    "scene": SCENE,
    "asset_id": ASSET_ID,
    "glb_name": "${a.id}.glb",
    "foliage_src_path": FOLIAGE_ATLAS,
    "foliage_obj": "${a.prefix}_foliage",
    "stems_obj": ${a.hasBark ? `"${a.prefix}_stems"` : "None"},
    "leaf_mat_name": f"{SCENE}_leaf",
    "bark_mat_name": ${a.hasBark ? `f"{SCENE}_bark"` : "None"},
    "leaf_prefix": "${a.id}_leaf",
    "bark_prefix": ${a.hasBark ? `"${a.id}_bark"` : "None"},
    "leaf_size": 1024,
    "bark_size": 512,
    "alpha_cutoff": 0.42,
    "samples": 16,
    "ao_samples": 16,
    "ao_dist": 0.55,
    "budget_tris": BUDGET_TRIS,
    "hue": ${a.matCfg.hue},
    "sat": ${a.matCfg.sat},
    "val": ${a.matCfg.val},
    "leaf_rough": (${a.matCfg.leaf_rough[0]}, ${a.matCfg.leaf_rough[1]}),
    "rim_rough": ${a.matCfg.rim_rough},
    "vein_bump": ${a.matCfg.vein_bump},
    "undul_bump": ${a.matCfg.undul_bump},
    ${a.hasBark ? `"bark_color": "${a.matCfg.bark_color}",
    "bark_moss": "${a.matCfg.bark_moss}",
    "bark_scale": ${a.matCfg.bark_scale},
    "bark_seed": ${a.matCfg.bark_seed},` : ""}
    "normal_strength": ${a.matCfg.normal_strength},
    "sss_weight": ${a.matCfg.sss_weight},
}

if "OUT" in globals() and OUT and "_mat_path" not in globals():
    result = run_foliage_materials(sc, names, OUT, MAT_CFG)
`;
  writeFileSync(join(dir, "materials.py"), matScript, "utf8");
}

console.log(`Scaffolded ${ASSETS.length} river foliage & understory assets.`);
