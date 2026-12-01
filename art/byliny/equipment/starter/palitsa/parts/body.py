# Sculpted oak club body of the starter palitsa: smooth flared pommel, deeply recessed wood core
# under the leather grip, smooth circular shaft taper morphing into an 8-faceted octagonal club head
# with worn-oak arris bevels and a smoothly scalloped 8-sided chamfer crown.
# Built by blender-part-builder; shared dimensions come from dims.py.

import math
import bmesh

SEGS_PER_FACET = 5
RING_VERTS = FACET_COUNT * SEGS_PER_FACET  # 40 verts: ridge apex + 2 bevel shoulders + 2 flat-arch points
ARRIS_BEVEL_FRAC = 0.11  # ~2.2 mm worn-oak chamfer setback on each side of the 8 head ridges
FLAT_ARCH_U = 0.35  # symmetric interior facet stations at +/-35% half-width for smooth parabolic crown arch

# Measured (z_m, radius_or_apothem_m, oct_blend, arch_dz_m) from butt (Z=0.008) to top crown (Z=0.666).
# Under the leather grip (Z=0.058..0.208), oak core recesses to 0.0155..0.0168 m (inside BP_grip_wrap seams).
BODY_STATIONS = [
    (0.0080, 0.0185, 0.00, 0.0000),  # recessed inside butt iron cap (BUTT_CAP_Z1=0.011, R=0.0205)
    (0.0096, 0.0228, 0.00, 0.0000),  # smooth pommel underside transition 1
    (0.0116, 0.0264, 0.00, 0.0000),  # smooth pommel underside transition 2
    (0.0140, 0.0286, 0.00, 0.0000),  # pommel lower bulb shoulder
    (0.0168, 0.0293, 0.00, 0.0000),  # pommel peak
    (0.0205, 0.0283, 0.00, 0.0000),  # pommel upper roll
    (0.0265, 0.0255, 0.00, 0.0000),  # pommel neck taper
    (0.0365, 0.0222, 0.00, 0.0000),  # upper pommel neck
    (0.0500, 0.0196, 0.00, 0.0000),  # bare oak just below leather wrap
    (0.0545, 0.0180, 0.00, 0.0000),  # stepping under bottom edge of BP_grip_wrap (GRIP_Z0=0.0545)
    (0.0580, 0.0155, 0.00, 0.0000),  # recessed oak core lower (safely inside BP_grip_wrap seams)
    (0.2050, 0.0162, 0.00, 0.0000),  # recessed oak core upper-mid (inside r_min=0.0164)
    (0.2080, 0.0168, 0.00, 0.0000),  # recessed oak core upper (inside top wrap r_min=0.0177)
    (0.2115, 0.0188, 0.00, 0.0000),  # emerging from under top edge of BP_grip_wrap (GRIP_Z1=0.2110)
    (0.2170, 0.0199, 0.00, 0.0000),  # bare lower shaft above wrap
    (0.2750, 0.0226, 0.00, 0.0000),  # bare lower-mid shaft
    (0.3400, 0.0269, 0.00, 0.0000),  # bare mid-upper shaft
    (0.4020, 0.0322, 0.00, 0.0000),  # end of pure circular cross-section
    (0.4250, 0.0357, 0.30, 0.0000),  # 8 facets emerging smoothly
    (0.4450, 0.0396, 0.76, 0.0000),  # 8 facets sharpening (HEAD_FACET_Z0=0.445)
    (0.4640, 0.0424, 1.00, 0.0000),  # full octagonal head starts
    (0.5050, 0.0454, 1.00, 0.0000),  # lower head through stud row 1 (STUD_ROW1_Z=0.500)
    (0.5600, 0.0484, 1.00, 0.0000),  # mid head between bands (STUD_ROW2_Z=0.572)
    (0.6210, 0.0488, 1.00, 0.0000),  # top of upper iron band (BAND2_Z1=0.621)
    (0.6380, 0.0478, 1.00, 0.0014),  # start of smooth scalloped crown shoulder bevel
    (0.6435, 0.0460, 0.95, 0.0011),  # mid of smooth scalloped crown shoulder bevel
    (0.6485, 0.0432, 0.90, 0.0006),  # top of shoulder roll -> tapered 8-sided crown facet
    (0.6650, 0.0315, 0.78, 0.0000),  # tightened top oak crown rim (r=0.0315)
    (0.6660, 0.0284, 0.35, 0.0000),  # tucked seat inside top iron cap (BP_iron_top_cap r=0.0289)
]

BOTTOM_POLE_Z = 0.0080
TOP_POLE_Z = 0.6660


def _body_ring(z, r, oct_blend, arch_dz):
    """Return 40 (x, y, z) points blending a circle of radius `r` into a bevelled octagon of
    apothem `r` whose flat faces point directly to -Y (front), +X (right), +Y (back), -X (left)."""
    step = 2.0 * math.pi / FACET_COUNT
    half_step = step * 0.5
    cos_h = math.cos(half_step)
    tan_h = math.tan(half_step)
    half_w = r * tan_h
    r_apex = (r / cos_h) * (1.0 - ARRIS_BEVEL_FRAC * (1.0 - cos_h))

    # Parabolic scalloped arch profile (1 - 2*u^2) at u = (-1.0, -0.89, -0.35, +0.35, +0.89):
    # smooth rounded arch across the two flat-face stations with zero V-tent kink and zero ridge pinch.
    sub_dz = (-1.00, -0.78, 0.76, 0.76, -0.78)

    pts = []
    for k in range(FACET_COUNT):
        ridge_ang = (k + 0.5) * step
        facet_ang = (k + 1.0) * step
        nx, ny = math.cos(facet_ang), math.sin(facet_ang)
        tx, ty = -ny, nx

        shoulder_t = half_w * (1.0 - ARRIS_BEVEL_FRAC)
        arch_t = half_w * FLAT_ARCH_U
        oct_xy = (
            (r_apex * math.cos(ridge_ang), r_apex * math.sin(ridge_ang)),
            (r * nx - shoulder_t * tx, r * ny - shoulder_t * ty),
            (r * nx - arch_t * tx, r * ny - arch_t * ty),
            (r * nx + arch_t * tx, r * ny + arch_t * ty),
            (r * nx + shoulder_t * tx, r * ny + shoulder_t * ty),
        )

        for sub in range(SEGS_PER_FACET):
            ang_c = ridge_ang + sub * (step / SEGS_PER_FACET)
            cx = r * math.cos(ang_c)
            cy = r * math.sin(ang_c)
            ox, oy = oct_xy[sub]
            x = cx * (1.0 - oct_blend) + ox * oct_blend
            y = cy * (1.0 - oct_blend) + oy * oct_blend
            pz = z + arch_dz * sub_dz[sub]
            pts.append((x, y, pz))
    return pts


def build(sc, col):
    bm = bmesh.new()
    sections = [_body_ring(z, r, ob, adz) for z, r, ob, adz in BODY_STATIONS]
    loops = [[bm.verts.new(p) for p in s] for s in sections]

    # Quad side strips along Z
    for a, b in zip(loops, loops[1:]):
        for i in range(RING_VERTS):
            j = (i + 1) % RING_VERTS
            bm.faces.new((a[i], a[j], b[j], b[i])).material_index = 0

    # Clean triangle fans to pole vertices at bottom and top (zero ngons, watertight manifold)
    v_bot = bm.verts.new((0.0, 0.0, BOTTOM_POLE_Z))
    for i in range(RING_VERTS):
        j = (i + 1) % RING_VERTS
        bm.faces.new((loops[0][j], loops[0][i], v_bot)).material_index = 0

    v_top = bm.verts.new((0.0, 0.0, TOP_POLE_Z))
    for i in range(RING_VERTS):
        j = (i + 1) % RING_VERTS
        bm.faces.new((loops[-1][i], loops[-1][j], v_top)).material_index = 0

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm("BP_body", bm, col, materials=[M("wood")])
    finish_shading(obj, angle_deg=35)
    return obj
