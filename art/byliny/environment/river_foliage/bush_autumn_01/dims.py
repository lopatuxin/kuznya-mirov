# Shared dimensions and configuration for Byliny river foliage asset `bush_autumn_01`.
SCENE = "Byliny_BushAutumn"
TIER = "prop"
ASSET_ID = "bush_autumn_01"
PREFIX = "BAU"
KIND = "shrub"
SIZE = {"x": 1.62, "y": 1.54, "z": 1.32}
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

TOTAL_W = 1.62
TOTAL_D = 1.54
TOTAL_H = 1.32

LOBES = [
    ("center_top", (-0.03, 0.04, 0.92), 0.34, 0.34, 0.36),
    ("center_mid", (0, -0.06, 0.48), 0.4, 0.42, 0.32),
    ("left_upper", (-0.46, 0.06, 0.68), 0.34, 0.35, 0.29),
    ("right_upper", (0.48, 0.1, 0.62), 0.31, 0.33, 0.27),
    ("skirt_left", (-0.42, -0.24, 0.22), 0.4, 0.42, 0.21),
    ("skirt_right", (0.44, -0.22, 0.22), 0.4, 0.42, 0.21),
    ("skirt_back", (0, 0.38, 0.24), 0.44, 0.38, 0.23),
]

# Tight UV bounding boxes measured automatically from foliage_autumn_bush/tiles.json (Blender V=0 bottom, V=1 top)
ATLAS_TILES = {
    "dense_low":   (0.0527, 0.4492, 0.0195, 0.4795),
    "airy_outer":  (0.5586, 0.9414, 0.0166, 0.4854),
    "mid_green":   (0.0527, 0.4482, 0.5166, 0.9854),
    "sunlit_gold": (0.5947, 0.9092, 0.5186, 0.9844),
}

FOLIAGE_ATLAS = r"c:\projects\kuznya-mirov\art\byliny\materials\fairytale_rus\foliage_autumn_bush\color.png"
ROLE_COLOURS = {"bark": "#4a3b2c", "leaf": "#4e6331"}


def M(role):
    return mat(f"{SCENE}_{role}", ROLE_COLOURS.get(role, "#808080"), 0.85)


PARTS = {
    "main": {
        "what": "low spreading Slavic early-autumn riverbank shrub (осенний береговой куст)",
        "region": {"front": (-0.91, 0.91, 0.0, 1.40)},
        "size": {"x": 1.62, "y": 1.54, "z": 1.32},
        "touches": [],
        "need": 0.72,
    },
}
