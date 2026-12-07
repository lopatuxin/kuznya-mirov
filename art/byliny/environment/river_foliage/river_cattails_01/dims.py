# Shared dimensions and configuration for Byliny river foliage asset `river_cattails_01`.
SCENE = "Byliny_RiverCattails"
TIER = "prop"
ASSET_ID = "river_cattails_01"
PREFIX = "RCT"
KIND = "clump"
SIZE = {"x": 1.15, "y": 1.1, "z": 1.62}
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
BUDGET_TRIS = 750
KIT_LIBS = [r"..\..\..\_lib\foliage_kit.py"]

TOTAL_W = 1.15
TOTAL_D = 1.1
TOTAL_H = 1.62

# Tight UV bounding boxes measured automatically from foliage_cattails/tiles.json (Blender V=0 bottom, V=1 top)
ATLAS_TILES = {
    "dense_low":   (0.04, 0.4668, 0.0186, 0.4775),
    "airy_outer":  (0.5586, 0.9424, 0.0186, 0.4834),
    "mid_green":   (0.127, 0.3955, 0.5166, 0.9814),
    "sunlit_gold": (0.5742, 0.9258, 0.5176, 0.9824),
}

FOLIAGE_ATLAS = r"c:\projects\kuznya-mirov\art\byliny\materials\fairytale_rus\foliage_cattails\color.png"
ROLE_COLOURS = {"leaf": "#4e6331"}


def M(role):
    return mat(f"{SCENE}_{role}", ROLE_COLOURS.get(role, "#808080"), 0.85)


PARTS = {
    "main": {
        "what": "Slavic river cattails and tall riparian reeds (рогоз и камыш)",
        "region": {"front": (-0.64, 0.64, 0.0, 1.72)},
        "size": {"x": 1.15, "y": 1.1, "z": 1.62},
        "touches": [],
        "need": 0.72,
    },
}
