# Shared dimensions and parts for the Byliny farmstead wooden yard gate ("Разорённый хутор", Заросший тракт).
# Measured directly from ref/front.png (sil 474x344), ref/right.png (sil 273x342), ref/back.png (sil 472x344)
# scaled to TOTAL_H = 4.21 m (ppm = 81.71 px/m -> total width 5.80 m, clear opening between posts 3.91 m).
# Portal faces -Y (front.png); +X looks along archway with -Y post on image left and +Y open wing on image right (right.png).

SCENE = "Byliny_FarmsteadGate"
SIZE = {"x": 5.80, "y": 3.35, "z": 4.21}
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
BUDGET_TRIS = 16000

TOTAL_H = 4.210             # peak of lintel rain cap (344 px / 81.71)
TOTAL_W = 5.800             # outer X span of rain cap (-2.90..+2.90)
TOTAL_D = 3.340             # Y span from rain cap front (-1.67) to open gate wing tip (+1.67)

# Portal plane Y center (derived from right.png where post sits at v=0.095..0.220 of -1.67..+1.67)
PORTAL_Y = -1.144
POST_CX = 2.165             # left post at X=-2.165, right post at X=+2.165 (clear opening 3.91 m)
POST_W = 0.420              # stout rough-hewn timber post cross-section (~0.42 x 0.42 m)
POST_Z0 = 0.000
POST_Z1 = 3.600             # seats cleanly into overhead lintel beam

# Fieldstone collars at both post bases
STONE_R_X = 0.480
STONE_R_Y = 0.440
STONE_H = 0.440

# Overhead lintel beam & narrow two-slope wooden rain cap
LINTEL_HALF_X = 2.740       # spans -2.74..+2.74 m
LINTEL_Z0 = 3.410           # clear headroom under lintel (0.811 * 4.21)
LINTEL_Z1 = 3.850           # top of heavy lintel beam
LINTEL_THICK_Y = 0.480

CAP_HALF_X = 2.890          # overhanging rain-cap boards (-2.89..+2.89 m)
CAP_HALF_Y = 0.515          # eaves at PORTAL_Y +- 0.515 (-1.659..-0.629)
CAP_EAVES_Z = 3.830
CAP_PEAK_Z = 4.210          # ridge peak (FINIAL/TOTAL_H)

# Symmetric diagonal timber knee-braces (mortised into posts and lintel underside)
BRACE_POST_X = 1.970        # meets inner post face at |X|=1.955
BRACE_POST_Z = 2.480        # lower anchor height on post
BRACE_LINTEL_X = 1.120      # upper anchor on lintel underside
BRACE_LINTEL_Z = 3.430      # seats cleanly into lintel underside

# Open battered gate wing swung 90 deg backward (+Y) behind LEFT post (X=-2.165)
WING_X = -1.910             # mounted on inner-rear edge of left post so archway stays 3.91 m wide
WING_Y0 = -0.940            # hinge edge right against left post back face
WING_Y1 = 1.650             # far end of open gate wing (+2.59 m span matching right.png)
WING_Z0 = 0.280             # bottom of pickets near hinge (sags ~0.08 m downward toward WING_Y1)
WING_Z1 = 1.910             # top of pickets near hinge (sags ~0.10 m downward toward WING_Y1)
WING_SAG = 0.095            # rustic downward sag across length of gate wing

ROLE_COLOURS = {
    "log": "#7d7261",
    "log_end": "#948874",
    "plank": "#857a69",
    "timber": "#6b6153",
    "char_wood": "#292624",
    "iron": "#323336",
    "stone": "#6e6c65",
}


def M(role):
    return mat(f"{SCENE}_{role}", ROLE_COLOURS.get(role, "#808080"), 0.88)


PARTS = {
    "frame": {
        "what": "two mossy rough grey fieldstone base collars (Z=0..0.44 m around X=+-2.165, Y=-1.144), two stout rough-hewn weathered vertical timber gateposts (0.42x0.42 m, Z=0..3.60 m), two pegged diagonal wooden knee-braces (from |X|=1.97, Z=2.48 up to |X|=1.12, Z=3.43), one massive rough-hewn horizontal overhead lintel beam (X=-2.74..+2.74, Z=3.41..3.85), and a narrow two-slope overhanging weathered plank rain cap with ridge board (X=-2.89..+2.89, Y=-1.66..-0.63, Z=3.83..4.21) matching front.png, right.png and back.png",
        "region": {
            "front": (-2.92, 2.92, 0.00, 4.22),
            "right": (-1.70, -0.58, 0.00, 4.22),
            "back": (-2.92, 2.92, 0.00, 4.22),
        },
        "size": {"x": 5.80, "y": 1.06, "z": 4.21},
        "touches": ["leaf"],
        "need": 0.90,
    },
    "leaf": {
        "what": "battered weathered vertical-picket wooden gate wing swung 90 deg backward behind the left post (X=-1.91, Y=-0.94..+1.65, Z=0.22..1.91 with rustic ~0.095 m sag toward +Y): 12 uneven vertical pickets, top and bottom horizontal rails, diagonal Z-brace, and two long forged-iron strap hinges bolted across the outer face wrapping onto the left post; plus two bent forged-iron pintle hinges and a small splintered wood chip on the inner face of the right post (X=+1.95, Z=0.45 and Z=1.55)",
        "region": {
            "right": (-0.98, 1.68, 0.15, 1.96),
        },
        "size": {"x": 4.02, "y": 2.65, "z": 1.78},
        "touches": ["frame"],
        "need": 0.85,
    },
}
