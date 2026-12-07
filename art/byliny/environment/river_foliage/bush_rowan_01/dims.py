# Shared dimensions and configuration for Byliny river foliage asset `bush_rowan_01`.
SCENE = "Byliny_BushRowan"
TIER = "prop"
ASSET_ID = "bush_rowan_01"
PREFIX = "BRW"
KIND = "shrub"
SIZE = {"x": 1.72, "y": 1.62, "z": 1.52}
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

TOTAL_W = 1.72
TOTAL_D = 1.62
TOTAL_H = 1.52

LOBES = [
    ("center_top", (0.02, 0.03, 1.06), 0.3, 0.32, 0.42),
    ("center_mid", (0.01, -0.06, 0.56), 0.39, 0.42, 0.36),
    ("left_upper", (-0.52, 0.07, 0.8), 0.33, 0.35, 0.32),
    ("right_upper", (0.52, 0.09, 0.82), 0.33, 0.35, 0.32),
    ("skirt_left", (-0.4, -0.28, 0.24), 0.4, 0.42, 0.23),
    ("skirt_right", (0.42, -0.26, 0.25), 0.4, 0.42, 0.23),
    ("skirt_back", (-0.02, 0.42, 0.27), 0.44, 0.4, 0.26),
]

# Tight UV bounding boxes measured automatically from foliage_rowan/tiles.json (Blender V=0 bottom, V=1 top)
ATLAS_TILES = {
    "dense_low":   (0.043, 0.4629, 0.0195, 0.4795),
    "airy_outer":  (0.5469, 0.9521, 0.0166, 0.4854),
    "mid_green":   (0.0459, 0.4648, 0.5166, 0.9854),
    "sunlit_gold": (0.5537, 0.9561, 0.5186, 0.9854),
}

FOLIAGE_ATLAS = r"c:\projects\kuznya-mirov\art\byliny\materials\fairytale_rus\foliage_rowan\color.png"
ROLE_COLOURS = {"bark": "#4a3b2c", "leaf": "#4e6331"}


def M(role):
    return mat(f"{SCENE}_{role}", ROLE_COLOURS.get(role, "#808080"), 0.85)


PARTS = {
    "main": {
        "what": "wild Slavic riverbank viburnum / rowan berry shrub (прибрежная калина / рябина)",
        "region": {"front": (-0.96, 0.96, 0.0, 1.61)},
        "size": {"x": 1.72, "y": 1.62, "z": 1.52},
        "touches": [],
        "need": 0.72,
    },
}
