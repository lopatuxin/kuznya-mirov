# Shared dimensions and configuration for Byliny river foliage asset `river_understory_clover_01`.
SCENE = "Byliny_UnderstoryClover"
TIER = "prop"
ASSET_ID = "river_understory_clover_01"
PREFIX = "RUC"
KIND = "understory"
SIZE = {"x": 0.96, "y": 0.92, "z": 0.2}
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
BUDGET_TRIS = 380
KIT_LIBS = [r"..\..\..\_lib\foliage_kit.py"]

TOTAL_W = 0.96
TOTAL_D = 0.92
TOTAL_H = 0.2

# Tight UV bounding boxes measured automatically from foliage_understory_clover/tiles.json (Blender V=0 bottom, V=1 top)
ATLAS_TILES = {
    "dense_low":   (0.0313, 0.4707, 0.0498, 0.4492),
    "airy_outer":  (0.5342, 0.9639, 0.0459, 0.4805),
    "mid_green":   (0.0273, 0.4658, 0.5322, 0.9336),
    "sunlit_gold": (0.5303, 0.9717, 0.5527, 0.9355),
}

FOLIAGE_ATLAS = r"c:\projects\kuznya-mirov\art\byliny\materials\fairytale_rus\foliage_understory_clover\color.png"
ROLE_COLOURS = {"leaf": "#4e6331"}


def M(role):
    return mat(f"{SCENE}_{role}", ROLE_COLOURS.get(role, "#808080"), 0.85)


PARTS = {
    "main": {
        "what": "low creeping Slavic riverbank clover & broadleaf groundcover understory (прибрежный подшёрсток с клевером и мать-и-мачехой)",
        "region": {"front": (-0.54, 0.54, 0.0, 0.21)},
        "size": {"x": 0.96, "y": 0.92, "z": 0.2},
        "touches": [],
        "need": 0.72,
    },
}
