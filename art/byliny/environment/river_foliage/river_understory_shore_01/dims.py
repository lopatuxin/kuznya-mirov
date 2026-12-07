# Shared dimensions and configuration for Byliny river foliage asset `river_understory_shore_01`.
SCENE = "Byliny_UnderstoryShore"
TIER = "prop"
ASSET_ID = "river_understory_shore_01"
PREFIX = "RUS"
KIND = "understory"
SIZE = {"x": 0.92, "y": 0.88, "z": 0.26}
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

TOTAL_W = 0.92
TOTAL_D = 0.88
TOTAL_H = 0.26

# Tight UV bounding boxes measured automatically from foliage_understory_shore/tiles.json (Blender V=0 bottom, V=1 top)
ATLAS_TILES = {
    "dense_low":   (0.0205, 0.4795, 0.0811, 0.416),
    "airy_outer":  (0.5264, 0.9756, 0.0537, 0.4512),
    "mid_green":   (0.0449, 0.4746, 0.5898, 0.9102),
    "sunlit_gold": (0.5244, 0.9766, 0.6201, 0.8809),
}

FOLIAGE_ATLAS = r"c:\projects\kuznya-mirov\art\byliny\materials\fairytale_rus\foliage_understory_shore\color.png"
ROLE_COLOURS = {"leaf": "#4e6331"}


def M(role):
    return mat(f"{SCENE}_{role}", ROLE_COLOURS.get(role, "#808080"), 0.85)


PARTS = {
    "main": {
        "what": "damp Slavic waterline riverbank understory carpet (влажный береговой подшёрсток у воды)",
        "region": {"front": (-0.52, 0.52, 0.0, 0.28)},
        "size": {"x": 0.92, "y": 0.88, "z": 0.26},
        "touches": [],
        "need": 0.72,
    },
}
