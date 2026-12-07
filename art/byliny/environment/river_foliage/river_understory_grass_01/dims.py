# Shared dimensions and configuration for Byliny river foliage asset `river_understory_grass_01`.
SCENE = "Byliny_UnderstoryGrass"
TIER = "prop"
ASSET_ID = "river_understory_grass_01"
PREFIX = "RUG"
KIND = "understory"
SIZE = {"x": 0.96, "y": 0.92, "z": 0.24}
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
TOTAL_H = 0.24

# Tight UV bounding boxes measured automatically from foliage_understory_grass/tiles.json (Blender V=0 bottom, V=1 top)
ATLAS_TILES = {
    "dense_low":   (0.0186, 0.4795, 0.1201, 0.3799),
    "airy_outer":  (0.5205, 0.9766, 0.1211, 0.376),
    "mid_green":   (0.0205, 0.4824, 0.627, 0.8799),
    "sunlit_gold": (0.5215, 0.9756, 0.6143, 0.8809),
}

FOLIAGE_ATLAS = r"c:\projects\kuznya-mirov\art\byliny\materials\fairytale_rus\foliage_understory_grass\color.png"
ROLE_COLOURS = {"leaf": "#4e6331"}


def M(role):
    return mat(f"{SCENE}_{role}", ROLE_COLOURS.get(role, "#808080"), 0.85)


PARTS = {
    "main": {
        "what": "low spreading Slavic riverbank fine-grass understory carpet (мелкий травяной подшёрсток)",
        "region": {"front": (-0.54, 0.54, 0.0, 0.25)},
        "size": {"x": 0.96, "y": 0.92, "z": 0.24},
        "touches": [],
        "need": 0.72,
    },
}
