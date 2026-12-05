# Shared dimensions and parts for the Byliny main burned log izba ("Разорённый хутор", Заросший тракт).
# Measured directly from ref/front.png (sil 435x282), ref/right.png (sil 305x286), ref/back.png (sil 416x282)
# scaled to RIDGE_H = 5.10 m (ppm = 55.294 px/m; right finial = 5.16 m).
# Front long wall faces -Y; +X gable faces right.png; +Y back long wall faces back.png.

SCENE = "Byliny_BurntIzba"
SIZE = {"x": 7.87, "y": 5.52, "z": 5.16}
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
BUDGET_TRIS = 36000

# Overall extents & heights (metres, ppm = 55.294 px/m)
RIDGE_H = 5.100             # ridge pole top in front/back views (282 px / 55.294)
FINIAL_H = 5.150            # crossed bargeboard peak in right view (286 px / 55.294)
EAVES_HALF_X = 3.920        # roof eaves X span -3.92..+3.92 (7.84 m, bargeboard outer face 3.935)
EAVES_HALF_Y = 2.750        # roof eaves Y span -2.75..+2.75 (5.50 m)

# Stone foundation (подклад)
FOUND_Z_BOT = 0.000
FOUND_Z_TOP = 0.220         # top of stone foundation (12 px)
FOUND_HALF_X = 3.560        # stone course X half-width
FOUND_HALF_Y = 2.080        # stone course Y half-depth

# Notched round-log walls (сруб в обло)
WALL_HALF_X = 3.220         # centerlines of left (-X) and right (+X) gable log walls
WALL_HALF_Y = 1.780         # centerlines of front (-Y) and back (+Y) long log walls
LOG_PROTRUDE_X = 0.370      # protruding corner ends reach +-3.59 m along X (sill +-3.67 m)
LOG_PROTRUDE_Y = 0.355      # protruding corner ends reach +-2.135 m along Y matching ref/right.png (sill +-2.18 m)
LOG_R = 0.140               # standard wall log radius (diam 0.28 m matching bridge logs)
SILL_LOG_R = 0.155          # thicker bottom sill log radius (diam 0.31 m)
COURSE_STEP = 0.265         # vertical center-to-center step (0.946 * diam -> notched overlap)
WALL_COURSES = 9            # 9 visible exterior courses up to eaves line (Z=2.64)
WALL_TOP_Z = 2.640          # visible eaves-line wall height at protruding corners
WALL_UPPER_Z = 3.240        # upper wall plate height (2 interior/under-eaves courses up to roof underside Z=3.29 at |Y|=1.78)

# Roof plane geometry (verified against diff_front.png & diff_right.png: slope 42.1 deg)
ROOF_RIDGE_Z = 4.970        # roof plank upper surface peak at Y=0 (ridge cap rises to 5.06 m)
ROOF_EAVES_Z = 2.480        # roof plank upper surface at |Y| = EAVES_HALF_Y (bargeboard tips dip to 2.34 m)
ROOF_SLOPE = (ROOF_RIDGE_Z - ROOF_EAVES_Z) / EAVES_HALF_Y  # 0.9055 (42.16 deg)
ROOF_DECK_THICK = 0.048     # rough-hewn roof board thickness
PURLIN_R = 0.105            # round purlin (слега) radius
# Purlin Y offsets and Z centers measured directly on right.png (6 side purlins + 1 ridge pole)
PURLIN_STATIONS = [
    (0.000, 4.660),
    (-0.440, 4.140),
    (0.440, 4.140),
    (-0.900, 3.700),
    (0.900, 3.700),
    (-1.400, 3.200),
    (1.400, 3.200),
]

# Front doorway (-Y wall, left of center)
DOOR_X0 = -2.260            # outer left jamb
DOOR_X1 = -0.610            # outer right jamb
DOOR_OPEN_X0 = -2.030       # clear doorway left
DOOR_OPEN_X1 = -0.850       # clear doorway right (1.18 m wide)
DOOR_Z0 = 0.450             # threshold top (matches stoop top)
DOOR_OPEN_Z1 = 2.130        # clear opening top (1.68 m tall)
DOOR_FRAME_Z1 = 2.350       # top of heavy lintel beam
STOOP_X0 = -2.330
STOOP_X1 = -0.560
STOOP_Y_FRONT = -2.470      # 2-step timber stoop projects 0.56 m past outer log face (-1.91 m)
STOOP_Z_TOP = 0.450

# Windows (all 3 windows share Z ~1.05..2.10 m)
WIN_F_X0 = 1.090            # front boarded window (-Y wall, +X side)
WIN_F_X1 = 2.040
WIN_F_Z0 = 1.050
WIN_F_Z1 = 2.100

WIN_R_Y0 = -0.470           # right gable 4-pane window (+X wall, centered)
WIN_R_Y1 = 0.470
WIN_R_Z0 = 1.050
WIN_R_Z1 = 2.080

WIN_B_X0 = 0.800            # back shuttered window (+Y wall, +X side)
WIN_B_X1 = 1.760
WIN_B_Z0 = 1.030
WIN_B_Z1 = 2.080

# Interior floor level
FLOOR_Z = 0.420

# Burned roof breach X extents (measured on front.png & back.png)
BREACH_F_EAVES_X0 = -0.420  # front slope eaves gap left edge
BREACH_F_EAVES_X1 = 2.100   # front slope eaves gap right edge
BREACH_F_RIDGE_X0 = -1.400  # front slope ridge gap left edge
BREACH_F_RIDGE_X1 = 1.850   # front slope ridge gap right edge

BREACH_B_EAVES_X0 = -0.750  # back slope full-depth eaves breach left (-X)
BREACH_B_EAVES_X1 = -0.080  # back slope full-depth eaves breach right
BREACH_B_RIDGE_X0 = -1.750  # back slope ridge gap left (-X)
BREACH_B_RIDGE_X1 = 2.100   # back slope ridge gap right (+X)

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
        "what": "stone rubble foundation base (Z=0..0.22 m, +-3.53 x +-2.06 m), 9 courses of notched round horizontal logs (сруб в обло, diam 0.28 m, sill 0.31 m, wall axes X=+-3.20 m, Y=+-1.77 m, protruding corner ends to +-3.56 / +-2.14 m with slight course-to-course length variation) cleanly split around the front doorway and all 3 windows, plus two stepped triangular round-log gable walls (самцовые фронтоны) at X=+-3.20 m rising from Z=2.64 m to Z=4.82 m under the 42.1-deg roof pitch",
        "region": {
            "front": (-3.65, 3.65, 0.00, 2.66),
            "right": (-2.22, 2.22, 0.00, 4.90),
            "back": (-3.65, 3.65, 0.00, 2.66),
        },
        "size": {"x": 7.22, "y": 4.38, "z": 4.86},
        "touches": ["openings", "interior", "roof"],
        "need": 0.90,
    },
    "openings": {
        "what": "front doorway heavy timber frame (колода, X=-2.26..-0.61, Z=0.45..2.35) proud of log wall, plank door swung ~24 deg inward with 2 forged-iron strap hinges and pull ring, 2-step weathered timber porch stoop (X=-2.33..-0.56, Y=-2.47..-1.80, Z=0..0.45), front boarded-up square window (X=1.09..2.04, Z=1.05..2.10) with vertical boards and diagonal nailed plank, right gable 4-pane dark timber window (Y=-0.47..0.47, Z=1.05..2.08), and back shuttered square window (X=0.80..1.76, Z=1.03..2.08) with 2 cross battens and iron ring",
        "region": {
            "front": (-2.38, -0.52, 0.00, 2.40),
            "right": (-0.52, 0.52, 1.00, 2.12),
            "back": (-1.82, -0.74, 1.00, 2.12),
        },
        "size": {"x": 5.73, "y": 4.46, "z": 2.36},
        "touches": ["walls", "interior"],
        "need": 0.85,
    },
    "interior": {
        "what": "interior charred timber plank floor on joists (Z=0.42 m inside walls X=-3.06..+3.06, Y=-1.63..+1.63), ruined masonry/stone corner stove base (печь) in the rear-left corner (-X, +Y), and fallen charred roof beams, broken rafters and scorched plank debris piled across the burned central floor so the open roof cavity has rich depth from the 55-deg camera",
        "region": {},
        "size": {"x": 6.12, "y": 3.26, "z": 1.65},
        "touches": ["walls", "openings"],
        "need": 0.0,
    },
    "roof": {
        "what": "steep 42.1-deg gable roof (Z=2.37..5.165 m, X=-3.935..+3.935, Y=-2.755..+2.755): 7 longitudinal round purlins (слеги + ridge pole конь) projecting cleanly through gables and charred/broken across the burned central gap, surviving charred rafters and cross-battens spanning/leaning in the open cavity matching front.png and back.png, vertical rough-hewn plank roof slopes intact on outer -X and +X caps with jagged burnt-off plank ends around the large central collapse hole (front eaves gap X=-0.42..+2.10 with one hanging plank at X=+1.55, back eaves narrow breach X=-0.75..-0.08 with stepped charred lower boards), plus heavy gable bargeboards (причелины) crossing at peaks to Z=5.165 m and eaves trim tabs",
        "region": {
            "front": (-3.96, 3.96, 2.36, 5.14),
            "right": (-2.78, 2.78, 2.36, 5.18),
            "back": (-3.96, 3.96, 2.36, 5.14),
        },
        "size": {"x": 7.87, "y": 5.51, "z": 2.80},
        "touches": ["walls"],
        "need": 0.88,
    },
}
