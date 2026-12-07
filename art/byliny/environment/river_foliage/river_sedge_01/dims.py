# Shared dimensions and configuration for Byliny river foliage asset `river_sedge_01`.
SCENE = "Byliny_RiverSedge"
TIER = "prop"
ASSET_ID = "river_sedge_01"
PREFIX = "RSG"
KIND = "clump"
SIZE = {"x": 1.05, "y": 1, "z": 0.76}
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
BUDGET_TRIS = 600
KIT_LIBS = [r"..\..\..\_lib\foliage_kit.py"]

TOTAL_W = 1.05
TOTAL_D = 1
TOTAL_H = 0.76

# Tight UV bounding boxes measured automatically from foliage_sedge/tiles.json (Blender V=0 bottom, V=1 top)
ATLAS_TILES = {
    "dense_low":   (0.0107, 0.4893, 0.0488, 0.458),
    "airy_outer":  (0.5107, 0.9805, 0.0488, 0.4453),
    "mid_green":   (0.0156, 0.4932, 0.5557, 0.9268),
    "sunlit_gold": (0.5322, 0.9727, 0.5371, 0.9678),
}

FOLIAGE_ATLAS = r"c:\projects\kuznya-mirov\art\byliny\materials\fairytale_rus\foliage_sedge\color.png"
ROLE_COLOURS = {"leaf": "#4e6331"}


def M(role):
    return mat(f"{SCENE}_{role}", ROLE_COLOURS.get(role, "#808080"), 0.85)


PARTS = {
    "main": {
        "what": "Slavic riverbank cascading sedge tussock (береговая осока)",
        "region": {"front": (-0.59, 0.59, 0.0, 0.81)},
        "size": {"x": 1.05, "y": 1, "z": 0.76},
        "touches": [],
        "need": 0.72,
    },
}
