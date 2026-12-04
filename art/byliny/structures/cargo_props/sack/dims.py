# Shared dimensions for Byliny burlap grain sack (burlap_sack.glb).
# Measured from cargo_sheet_v1.jpg front view (258x326 px, W/H = 0.7914), H = 0.92 m.

SCENE = "Byliny_Sack"
SIZE = {"x": 0.728, "y": 0.520, "z": 0.920}
CAMERA = {"elev": 55, "az": 0, "px_per_m": 60.0}
LIGHT = {
    "sun_az": -68, "sun_el": 34, "sun": 0.930, "sky": 0.48,
    "sun_color": "#ffe2b0", "sky_color": "#b0c8c6", "ground": "#4d5932",
}
BUDGET_TRIS = 8000

SACK_W = 0.728         # base slumped ear-to-ear width along X (0.7914 * 0.92)
SACK_D = 0.520         # front-to-back belly thickness along Y
TOTAL_H = 0.920        # height from flat ground base to ruffled cloth mouth
NECK_Z = 0.725         # pinched rope-tied neck height (~79% H)

ROLE_COLOURS = {"canvas": "#9c8f76", "burlap": "#9c8f76", "rope": "#8c7a5c"}

def M(role):
    return mat(f"{SCENE}_{role}", ROLE_COLOURS.get(role, "#808080"), 0.88)

PARTS = {
    "sack": {
        "what": "plump slouched burlap grain sack (0.728 x 0.520 x 0.920 m): heavy flat-seated base with slumped corner ears and natural lower gravity folds, rounded woven belly, pinched gathered neck at Z=0.725 m, double-walled flared ruffled burlap mouth up to Z=0.92 m, multi-wrap braided hemp rope neck tie with knot and two dangling rope tails",
        "region": {"front": (-0.39, 0.39, 0.00, 0.94)},
        "size": SIZE,
        "touches": [],
        "need": 0.90,
    }
}
