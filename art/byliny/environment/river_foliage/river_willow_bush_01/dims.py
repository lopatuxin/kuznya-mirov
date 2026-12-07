# Shared dimensions and configuration for Byliny river foliage asset `river_willow_bush_01`.
SCENE = "Byliny_RiverWillowBush"
TIER = "prop"
ASSET_ID = "river_willow_bush_01"
PREFIX = "RWB"
KIND = "shrub"
SIZE = {"x": 2.05, "y": 1.95, "z": 1.85}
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
BUDGET_TRIS = 1800
KIT_LIBS = [r"..\..\..\_lib\foliage_kit.py"]

TOTAL_W = 2.05
TOTAL_D = 1.95
TOTAL_H = 1.85

LOBES = [
    ("center_top", (0.02, 0.04, 1.32), 0.34, 0.34, 0.48),
    ("center_mid", (0, -0.06, 0.72), 0.44, 0.46, 0.42),
    ("left_upper", (-0.6, 0.08, 1), 0.38, 0.4, 0.38),
    ("right_upper", (0.62, 0.1, 0.96), 0.38, 0.4, 0.38),
    ("skirt_left", (-0.5, -0.3, 0.32), 0.46, 0.46, 0.3),
    ("skirt_right", (0.52, -0.28, 0.3), 0.46, 0.46, 0.3),
    ("skirt_back", (-0.02, 0.48, 0.36), 0.5, 0.44, 0.32),
]

# Tight UV bounding boxes measured automatically from foliage_willow_bush/tiles.json (Blender V=0 bottom, V=1 top)
ATLAS_TILES = {
    "dense_low":   (0.0332, 0.4854, 0.0166, 0.4844),
    "airy_outer":  (0.5537, 0.9521, 0.0166, 0.4834),
    "mid_green":   (0.0596, 0.4521, 0.5166, 0.9775),
    "sunlit_gold": (0.584, 0.9141, 0.5186, 0.9805),
}

FOLIAGE_ATLAS = r"c:\projects\kuznya-mirov\art\byliny\materials\fairytale_rus\foliage_willow_bush\color.png"
ROLE_COLOURS = {"bark": "#4a3b2c", "leaf": "#4e6331"}


def M(role):
    return mat(f"{SCENE}_{role}", ROLE_COLOURS.get(role, "#808080"), 0.85)


PARTS = {
    "main": {
        "what": "wild Slavic riverbank osier willow shrub (прибрежный ивняк)",
        "region": {"front": (-1.15, 1.15, 0.0, 1.96)},
        "size": {"x": 2.05, "y": 1.95, "z": 1.85},
        "touches": [],
        "need": 0.72,
    },
}
