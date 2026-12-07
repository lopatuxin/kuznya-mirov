# Shared dimensions and configuration for Byliny river foliage asset `river_lily_pads_01`.
SCENE = "Byliny_RiverLilies"
TIER = "prop"
ASSET_ID = "river_lily_pads_01"
PREFIX = "RLP"
KIND = "aquatic"
SIZE = {"x": 1.75, "y": 1.45, "z": 0.14}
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
BUDGET_TRIS = 480
KIT_LIBS = [r"..\..\..\_lib\foliage_kit.py"]

TOTAL_W = 1.75
TOTAL_D = 1.45
TOTAL_H = 0.14

# Tight UV bounding boxes measured automatically from foliage_lily_pads/tiles.json (Blender V=0 bottom, V=1 top)
ATLAS_TILES = {
    "dense_low":   (0.0313, 0.4775, 0.0322, 0.4678),
    "airy_outer":  (0.5254, 0.9736, 0.04, 0.4023),
    "mid_green":   (0.0381, 0.4668, 0.5381, 0.9619),
    "sunlit_gold": (0.5322, 0.9678, 0.5303, 0.9678),
}

FOLIAGE_ATLAS = r"c:\projects\kuznya-mirov\art\byliny\materials\fairytale_rus\foliage_lily_pads\color.png"
ROLE_COLOURS = {"leaf": "#4e6331"}


def M(role):
    return mat(f"{SCENE}_{role}", ROLE_COLOURS.get(role, "#808080"), 0.85)


PARTS = {
    "main": {
        "what": "Slavic river floating water-lily pads & yellow pond-lilies (кувшинки и кубышки)",
        "region": {"front": (-0.98, 0.98, 0.0, 0.15)},
        "size": {"x": 1.75, "y": 1.45, "z": 0.14},
        "touches": [],
        "need": 0.72,
    },
}
