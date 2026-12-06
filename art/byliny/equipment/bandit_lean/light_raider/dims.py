# Shared measurements, dynamic bone specification, and role definitions
# for the lean bandit's Light Raider outfit (bandit_lean_light_raider).
# Upper-case names and M only (loaded by bm_parts.load_dims).

SCENE = "Byliny_Bandit_Lean_Raider"
TIER = "standard"
BASE_GLB = r"c:\projects\kuznya-mirov\games\byliny\models\enemy_bandit_lean_base.glb"
OUT_DIR = r"c:\projects\kuznya-mirov\games\byliny\models"
LIB = r"c:\projects\kuznya-mirov\art\transport\textures"

SIZE = {"x": 1.67, "y": 0.36, "z": 1.76}
BUDGET_TRIS = 11000

# Game camera & lighting from games/byliny/game.json
CAMERA = {"elev": 55, "az": 0, "px_per_m": 40.0}
LIGHT = {
    "sun_az": -68,
    "sun_el": 34,
    "sun": 0.52 / 0.5592,
    "sky": 0.48,
    "sun_color": "#ffe2b0",
    "sky_color": "#b0c8c6",
    "ground": "#5d7470",
}

# Measured landmarks of games/byliny/models/enemy_bandit_lean_base.glb (height 1.720 m)
HEIGHT = 1.720
HEAD_CENTER_Z = 1.615
HEAD_TOP_Z = 1.720
HEADBAND_BOT_Z = 1.612
HEADBAND_TOP_Z = 1.652
NECK_Z = 1.448

SHIRT_NECK_Z = 1.448
SHIRT_V_BOT_Z = 1.355
SHIRT_SLEEVE_END_X = 0.468     # rolled cuff just past elbow (LeftForeArm head 0.427)
WRAP_START_X = 0.452           # tucks cleanly under rolled shirt sleeve
WRAP_END_X = 0.642             # overlaps body_forearms/body_hands seam (0.634)

VEST_TOP_Z = 1.442
VEST_BOT_Z = 0.945             # tucked right under waist belt

BELT_CENTER_Z = 0.950
BELT_HALF_H = 0.025
BELT_TAIL_BOT_Z = 0.785

HEM_Z = 0.695
HEM_SLIT_TOP_Z = 0.785

PORTKI_TOP_Z = 1.005           # tucked safely inside shirt & belt
PORTKI_CROTCH_Z = 0.840
PORTKI_CUFF_Z = 0.405          # 2.9 cm below body_thighs boundary (0.4336)

ONUCHI_BOT_Z = 0.042
ONUCHI_TOP_Z = 0.468           # tucked 6.3 cm inside portki cuff, covers body_calves boundary
LAPTI_SOLE_Z = 0.000
LAPTI_RIM_Z = 0.082
OBORY_TOP_Z = 0.422

# Body regions hidden by each modular garment in engine (matches split_enemy_regions.mjs)
HIDE_MAP = {
    "head": [],
    "upper": ["body_torso", "body_upper_arms", "body_forearms"],
    "portki": ["body_pelvis", "body_thighs"],
    "lapti": ["body_calves", "body_feet"],
}

# Dynamic spring-bone chains attached to Mixamo parent bones.
# Each entry: parent Mixamo bone, ordered list of joint positions (head0, head1, ..., tip_tail),
# and spring parameters (stiffness, damping, wind, max_deg) used by Blender preview & future engine.
DYN_CHAINS = {
    # Two frayed headband ribbon tails behind the nape
    "dyn_band_L": {
        "garment": "head",
        "parent": "mixamorig:Head",
        "bones": ["dyn_band_L_01", "dyn_band_L_02", "dyn_band_L_03"],
        "pts": [
            (0.018, 0.118, 1.608),
            (0.032, 0.130, 1.548),
            (0.044, 0.140, 1.488),
            (0.052, 0.148, 1.428),
        ],
        "stiffness": 22.0,
        "damping": 4.8,
        "wind": 0.85,
        "max_deg": 24.0,
    },
    "dyn_band_R": {
        "garment": "head",
        "parent": "mixamorig:Head",
        "bones": ["dyn_band_R_01", "dyn_band_R_02", "dyn_band_R_03"],
        "pts": [
            (-0.012, 0.118, 1.608),
            (-0.026, 0.130, 1.548),
            (-0.038, 0.140, 1.488),
            (-0.046, 0.148, 1.428),
        ],
        "stiffness": 20.0,
        "damping": 4.5,
        "wind": 0.92,
        "max_deg": 26.0,
    },
    # Hanging central belt strap tail
    "dyn_belt_tail": {
        "garment": "upper",
        "parent": "mixamorig:Hips",
        "bones": ["dyn_belt_tail_01", "dyn_belt_tail_02"],
        "pts": [
            (-0.015, -0.152, 0.935),
            (-0.022, -0.162, 0.858),
            (-0.028, -0.170, 0.780),
        ],
        "stiffness": 28.0,
        "damping": 5.5,
        "wind": 0.55,
        "max_deg": 28.0,
    },
    # Four flexible lower shirt hem edges (front, back, left, right)
    "dyn_hem_F": {
        "garment": "upper",
        "parent": "mixamorig:Hips",
        "bones": ["dyn_hem_F_01", "dyn_hem_F_02"],
        "pts": [
            (0.003, -0.135, 0.880),
            (0.003, -0.155, 0.785),
            (0.003, -0.172, 0.692),
        ],
        "stiffness": 34.0,
        "damping": 6.0,
        "wind": 0.40,
        "max_deg": 18.0,
    },
    "dyn_hem_B": {
        "garment": "upper",
        "parent": "mixamorig:Hips",
        "bones": ["dyn_hem_B_01", "dyn_hem_B_02"],
        "pts": [
            (0.003, 0.165, 0.880),
            (0.003, 0.185, 0.785),
            (0.003, 0.200, 0.692),
        ],
        "stiffness": 32.0,
        "damping": 5.8,
        "wind": 0.50,
        "max_deg": 20.0,
    },
    "dyn_hem_L": {
        "garment": "upper",
        "parent": "mixamorig:Hips",
        "bones": ["dyn_hem_L_01", "dyn_hem_L_02"],
        "pts": [
            (0.185, 0.015, 0.880),
            (0.205, 0.015, 0.785),
            (0.222, 0.015, 0.692),
        ],
        "stiffness": 32.0,
        "damping": 6.0,
        "wind": 0.45,
        "max_deg": 22.0,
    },
    "dyn_hem_R": {
        "garment": "upper",
        "parent": "mixamorig:Hips",
        "bones": ["dyn_hem_R_01", "dyn_hem_R_02"],
        "pts": [
            (-0.178, 0.015, 0.880),
            (-0.198, 0.015, 0.785),
            (-0.215, 0.015, 0.692),
        ],
        "stiffness": 32.0,
        "damping": 6.0,
        "wind": 0.45,
        "max_deg": 22.0,
    },
    # Hanging hip pouch (side-right hip, pivot right at belt bottom hinge) and sheathed knife (outer left hip)
    "dyn_pouch": {
        "garment": "upper",
        "parent": "mixamorig:Hips",
        "bones": ["dyn_pouch_01"],
        "pts": [
            (-0.168, -0.078, 0.924),
            (-0.184, -0.088, 0.838),
        ],
        "stiffness": 50.0,
        "damping": 8.5,
        "wind": 0.10,
        "max_deg": 8.0,
    },
    "dyn_sheath": {
        "garment": "upper",
        "parent": "mixamorig:Hips",
        "bones": ["dyn_sheath_01"],
        "pts": [
            (0.195, -0.012, 0.924),
            (0.242,  0.020, 0.730),
        ],
        "stiffness": 48.0,
        "damping": 8.0,
        "wind": 0.10,
        "max_deg": 10.0,
    },
}

ROLE_COLOURS = {
    "hair": "#2c221b",
    "headband": "#4f504c",
    "linen_shirt": "#c4bba8",
    "leather_vest": "#4b3324",
    "leather_patch": "#5c3f2c",
    "leather_gear": "#3b281d",
    "iron": "#4a4d50",
    "wood_handle": "#74573b",
    "portki": "#3d3b37",
    "onuchi": "#a8a194",
    "obory": "#3b2a1f",
    "lapti": "#8b633b",
}


def M(role):
    """Material by role; blender-material-artist rebuilds all roles into multi-layer PBR."""
    if "mat" in globals():
        return mat(f"{SCENE}_{role}", ROLE_COLOURS.get(role, "#808080"), 0.85)
    import bpy
    name = f"{SCENE}_{role}"
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = next((n for n in m.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None)
    if bsdf:
        h = ROLE_COLOURS.get(role, "#808080").lstrip("#")
        srgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
        lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
        bsdf.inputs["Base Color"].default_value = (lin[0], lin[1], lin[2], 1.0)
        bsdf.inputs["Roughness"].default_value = 0.85
    return m


PARTS = {
    "head": {
        "what": "messy dark hair, weathered cloth headband, rear knot, and two flexible ribbon tails",
        "touches": [],
        "need": 0.85,
    },
    "upper": {
        "what": "coarse linen shirt with rolled cuffs & frayed hem, laced dark leather vest with patches, spiral leather forearm wraps, waist belt with iron buckle, hanging strap tail, right-hip pouch, and left-hip sheathed knife",
        "touches": ["portki"],
        "need": 0.85,
    },
    "portki": {
        "what": "coarse dark charcoal-grey homespun trousers tucked under shirt and bloused over onuchi",
        "touches": ["upper", "lapti"],
        "need": 0.85,
    },
    "lapti": {
        "what": "woven warm-tan bast shoes grounded at Z=0, spiral light-grey linen onuchi, and 3D criss-cross dark obory cords",
        "touches": ["portki"],
        "need": 0.85,
    },
}
