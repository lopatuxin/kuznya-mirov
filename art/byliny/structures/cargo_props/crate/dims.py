# Shared dimensions for Byliny wooden supply crate (wooden_crate.glb).
# Measured from cargo_sheet_v1.jpg front view (337x240 px, W/H = 1.4042), H = 0.68 m.

SCENE = "Byliny_Crate"
SIZE = {"x": 0.955, "y": 0.680, "z": 0.680}
CAMERA = {"elev": 55, "az": 0, "px_per_m": 60.0}
LIGHT = {
    "sun_az": -68, "sun_el": 34, "sun": 0.930, "sky": 0.48,
    "sun_color": "#ffe2b0", "sky_color": "#b0c8c6", "ground": "#4d5932",
}
BUDGET_TRIS = 5000

CRATE_W = 0.955        # length along X (front.png aspect 1.4042 * 0.68)
CRATE_D = 0.680        # depth along Y (matches hero_3q square short end)
TOTAL_H = 0.680        # height along Z
FRAME_T = 0.070        # perimeter timber batten thickness & width
PLANK_INSET = 0.024    # recessed inner plank wall inset from outer frame face

ROLE_COLOURS = {"plank": "#7d715f", "timber": "#6c6152", "iron": "#323336"}

def M(role):
    return mat(f"{SCENE}_{role}", ROLE_COLOURS.get(role, "#808080"), 0.88)

PARTS = {
    "crate": {
        "what": "sturdy timber-framed wooden cargo crate (0.955 x 0.680 x 0.680 m): recessed horizontal oak wall planks and top lid planks, chamfered perimeter frame battens and corner posts, single diagonal brace on long front/back faces, X-brace on short left/right ends, 8 forged iron corner L-brackets with rivets",
        "region": {"front": (-0.50, 0.50, 0.00, 0.70)},
        "size": SIZE,
        "touches": [],
        "need": 0.92,
    }
}
