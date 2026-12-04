# Shared dimensions for Byliny oak barrel (oak_barrel.glb).
# Measured from cargo_sheet_v1.jpg front view (252x319 px, W/H = 0.7900), H = 0.90 m.

SCENE = "Byliny_Barrel"
SIZE = {"x": 0.71, "y": 0.71, "z": 0.90}
CAMERA = {"elev": 55, "az": 0, "px_per_m": 60.0}
LIGHT = {
    "sun_az": -68, "sun_el": 34, "sun": 0.930, "sky": 0.48,
    "sun_color": "#ffe2b0", "sky_color": "#b0c8c6", "ground": "#4d5932",
}
BUDGET_TRIS = 5000

TOTAL_H = 0.900
R_END = 0.302          # outer stave radius at top/bottom chime (diam 0.604 m)
R_BELLY = 0.355        # max belly radius at mid-height (diam 0.710 m)
STAVE_COUNT = 18
STAVE_THICK = 0.030
HEAD_RECESS = 0.042    # top & bottom circular plank lids recessed inside chime
HOOP_Z_FRACS = [0.085, 0.305, 0.695, 0.915]  # 4 iron hoops measured on front.png

ROLE_COLOURS = {"plank": "#7d715f", "timber": "#6c6152", "iron": "#323336"}

def M(role):
    return mat(f"{SCENE}_{role}", ROLE_COLOURS.get(role, "#808080"), 0.88)

PARTS = {
    "barrel": {
        "what": "18 curved beveled oak staves forming bulged barrel (H=0.90 m, belly diam 0.71 m, end diam 0.604 m), recessed planked top and bottom heads with protruding wooden bung plug on top head, 4 forged iron hoops with dome rivets, lower damp/mossy staves",
        "region": {"front": (-0.38, 0.38, 0.00, 0.92)},
        "size": SIZE,
        "touches": [],
        "need": 0.92,
    }
}
