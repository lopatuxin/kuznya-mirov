# Shared dimensions and parts for the Byliny farmstead wooden barn ("Разорённый хутор", Заросший тракт).
# Measured directly from ref/front.png (sil 453x306), ref/right.png (sil 327x303), ref/back.png (sil 440x307)
# scaled to FINIAL_H = 5.10 m (ppm = 60.0 px/m).
# Front long wall with burned roof hole faces -Y; wide double barn doorway gable faces +X (right.png); +Y back wall faces back.png.

SCENE = "Byliny_FarmsteadBarn"
SIZE = {"x": 8.12, "y": 5.45, "z": 5.10}  # 7.55 m roof span + swung-open +X barn doors per hero_3q.png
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
BUDGET_TRIS = 32000

# Overall extents & heights (metres, ppm = 60.0 px/m)
FINIAL_H = 5.100            # crossed bargeboard peak (306 px / 60.0)
RIDGE_H = 4.680             # roof ridge plank/pole top (0.918 * 5.10)
EAVES_HALF_X = 3.740        # roof eaves X span -3.74..+3.74 (bargeboard outer face +-3.775)
EAVES_HALF_Y = 2.725        # roof eaves Y span -2.725..+2.725 (5.45 m)

# Stone foundation (подклад)
FOUND_Z_BOT = 0.000
FOUND_Z_TOP = 0.280         # cobblestone plinth height (5.5% of 5.10 m)
FOUND_HALF_X = 3.430        # stone plinth X half-width (6.86 m matching front 0.905*7.55)
FOUND_HALF_Y = 2.250        # stone plinth Y half-depth (4.50 m matching right 0.822*5.45)

# Horizontal round-log walls (сруб) + vertical plank upper gable triangles
WALL_HALF_X = 3.160         # centerlines of -X and +X gable walls
WALL_HALF_Y = 2.020         # centerlines of -Y and +Y long log walls
LOG_PROTRUDE_X = 0.300      # corner ends reach +-3.46 m along X (6.92 m matching front 0.914*7.55)
LOG_PROTRUDE_Y = 0.260      # corner ends reach +-2.28 m along Y (4.56 m matching right 0.834*5.45)
LOG_R = 0.118               # standard wall log radius (diam 0.236 m)
SILL_LOG_R = 0.128          # bottom sill log radius
COURSE_STEP = 0.224         # vertical center-to-center step
WALL_COURSES = 9            # 9 exterior courses from Z=0.28 to Z=2.34 m
WALL_TOP_Z = 2.340          # visible eave-line log wall top
WALL_UPPER_Z = 2.740        # under-eave plate courses meeting 44.7-deg roof underside cleanly (Z=2.76 at |Y|=2.02)

# Roof plane geometry (measured from right.png w_profile: slope 0.989 = 44.68 deg)
ROOF_RIDGE_Z = 4.680        # outer plank ridge top at Y=0
ROOF_EAVES_Z = 2.060        # outer plank eaves at |Y|=2.725 (bargeboard tips dip to 2.02 m)
ROOF_SLOPE = (ROOF_RIDGE_Z - ROOF_EAVES_Z) / EAVES_HALF_Y  # 0.9615 (~43.9 deg)
ROOF_DECK_THICK = 0.048
PURLIN_R = 0.095

# Wide double barn doorway (+X gable wall, centered at Y=0; plinth stops at jambs, sill seated on ground)
DOOR_Y0 = -1.240            # outer left (-Y) timber jamb
DOOR_Y1 = 1.240             # outer right (+Y) timber jamb
DOOR_OPEN_Y0 = -1.080       # clear doorway opening left (-Y)
DOOR_OPEN_Y1 = 1.080        # clear doorway opening right (+Y, 2.16 m wide)
DOOR_Z0 = 0.160             # low rough timber threshold sill top seated directly on ground
DOOR_OPEN_Z1 = 2.020        # clear doorway opening top (1.86 m tall, doors clear ground by ~17 cm)
DOOR_FRAME_Z1 = 2.240       # heavy doorway lintel beam top

# Upper square hayloft loading hatch (+X vertical-plank gable, compact square matching ref/right.png)
LOFT_Y0 = -0.350
LOFT_Y1 = 0.350
LOFT_Z0 = 2.860
LOFT_Z1 = 3.560

# Interior floor & loft level
FLOOR_Z = 0.360
LOFT_FLOOR_Z = 2.420

# Burned roof breach on FRONT (-Y) slope (measured from front.png: hole X=+0.15..+2.58, Z=2.18..4.58)
HOLE_F_X0 = 0.220
HOLE_F_X1 = 2.520
HOLE_F_Z0 = 2.180           # jagged lower breach dips almost to front eave around X=+1.25..+1.70
HOLE_F_Z1 = 4.620

# Matching charred ridge notch on BACK (+Y) slope (measured from back.png: X=+0.55..+1.75, Z=4.15..4.68)
NOTCH_B_X0 = 0.550
NOTCH_B_X1 = 1.750
NOTCH_B_Z0 = 4.150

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
    "walls": {
        "what": "cobblestone plinth (Z=0..0.28, +-3.43 x +-2.25), 9+2 courses of notched round horizontal logs (WALL_HALF_X=3.16, WALL_HALF_Y=2.02, protruding corners to +-3.46 / +-2.28) with solid windowless -Y and +Y long walls, intact -X gable lower logs, and +X gable logs cleanly split around wide double doorway (Y=-1.16..+1.16, Z=0.24..2.20); vertical weathered wooden plank gable triangles from Z=2.34 to Z=4.58 at both -X (solid) and +X (with square hayloft hatch cutout Y=-0.46..+0.46, Z=2.86..3.64) framed by horizontal tie-beam at Z=2.34",
        "region": {
            "front": (-3.50, 3.50, 0.00, 2.36),
            "right": (-2.32, 2.32, 0.00, 4.62),
            "back": (-3.50, 3.50, 0.00, 2.36),
        },
        "size": {"x": 6.94, "y": 4.58, "z": 4.60},
        "touches": ["openings", "interior", "roof"],
        "need": 0.90,
    },
    "openings": {
        "what": "wide double barn doorway timber frame at +X gable (Y=-1.24..+1.24, Z=0.24..2.26) with heavy lintel and low threshold sill; two vertical-plank Z-braced barn doors with dark forged iron strap hinges & pull rings swung outward ~68 deg (following hero_3q.png, leaving full 2.16 m opening clear); square hayloft hatch timber frame at +X (Y=-0.46..+0.46, Z=2.86..3.64) with crooked Z-braced shutter swung open outward on +Y iron hinges",
        "region": {
            "right": (-1.30, 1.30, 0.22, 3.70),
        },
        "size": {"x": 1.40, "y": 2.65, "z": 3.45},
        "touches": ["walls", "interior"],
        "need": 0.85,
    },
    "interior": {
        "what": "dark weathered timber barn floor (Z=0.36 inside X=-3.02..+3.02, Y=-1.88..+1.88) + sealed subfloor below Z=0.26; heavy inner timber corner/wall posts, overhead loft cross-beams at Z=2.42, partial dark loft floorboards (burned open under the front roof breach X=+0.1..+2.5), and shadowed charred debris on the barn floor visible through the wide open doorway and burned roof hole",
        "region": {},
        "size": {"x": 6.06, "y": 3.78, "z": 2.40},
        "touches": ["walls", "openings"],
        "need": 0.0,
    },
    "roof": {
        "what": "full-length steep 44-deg vertical weathered plank gable roof (X=-3.74..+3.74, Y=-2.725..+2.725, Z=2.06..4.68) with ridge beam, 6 purlins, and heavy crossed bargeboards at both -X and +X gable peaks reaching FINIAL_H=5.10 m; large irregular jagged burned-through fire hole in the front -Y roof slope (X=+0.22..+2.52, dipping to eave around X=+1.35..+1.75) exposing 3–4 blackened charred rafters and horizontal purlins; matching jagged charred ridge notch in the back +Y slope (X=+0.55..+1.75, Z=4.15..4.68) so sky peeks through the upper hole matching front.png, back.png and hero_3q.png",
        "region": {
            "front": (-3.78, 3.78, 2.02, 5.12),
            "right": (-2.76, 2.76, 2.02, 5.12),
            "back": (-3.78, 3.78, 2.02, 5.12),
        },
        "size": {"x": 7.56, "y": 5.46, "z": 3.10},
        "touches": ["walls"],
        "need": 0.88,
    },
}
