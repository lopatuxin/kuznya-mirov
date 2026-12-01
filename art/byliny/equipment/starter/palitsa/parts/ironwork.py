# Ironwork of the starter oak palitsa: two 8-sided forged iron bands, two rings of 8 square
# pyramidal forged nail-studs (16 total), and a revolved domed forged iron top end-cap.
# Built by blender-part-builder; shared landmarks and WOOD_PROFILE come from dims.py.

import math
import bmesh
from mathutils import Vector

BAND_OUTER_PROUD = 0.0033      # iron band outer face proud of oak head facets (~3.3 mm)
BAND_INNER_EMBED = 0.0032      # inner wall embedded 3.2 mm into oak (zero corner gap, minimal buried UV)
BAND_INNER_CHAMFER = 0.0012    # 45-deg buried interior chamfer so angle bevel targets outer edges
BAND_CORNER_FILLET = 0.0080    # forged bend radius matching oak ridge chamfer (~3.1 mm proud at corners)
BAND_CORNER_STEPS = 3          # perimeter stations per rounded corner (3 * 8 = 24 stations)

STUD_BASE_W = 0.0114           # broad forged nail-stud base width at oak facet (11.4 mm)
STUD_TOP_W = 0.0058            # flat-topped pyramid tip width (5.8 mm)
STUD_PROTRUDE = 0.0023         # low forged protrusion proud of oak facet (2.3 mm, inside band span)
STUD_EMBED = 0.0025            # base embedded into oak wood (2.5 mm, zero floating)

# Measured octagonal oak head apothem (z_m, apothem_m) matching BP_body / ref/front.png in the
# ironwork zone (dims.py WOOD_PROFILE is 0.9-1.7 mm narrower here).
HEAD_WOOD_PROFILE = [
    (0.4620, 0.0422),
    (0.4900, 0.0445),
    (0.5450, 0.0478),
    (0.5800, 0.0490),
    (0.6220, 0.0487),
]

TOP_CAP_SEGMENTS = 20
TOP_CAP_RIM_R = 0.0308         # outer rim radius covering oak crown top cleanly (30.8 mm)
TOP_CAP_BASE_Z = 0.6630        # base embedded 3.5 mm into oak crown
TOP_CAP_APEX_Z = 0.6783        # low forged dome apex (~11-12 mm exposed cap height)


def _wood_radius_at(z):
    """Linearly interpolate oak head apothem (half-width across flat facets) at height z."""
    pts = HEAD_WOOD_PROFILE
    if z <= pts[0][0]:
        return pts[0][1]
    for (z0, r0), (z1, r1) in zip(pts, pts[1:]):
        if z <= z1:
            t = (z - z0) / (z1 - z0) if z1 > z0 else 0.0
            return r0 + t * (r1 - r0)
    return pts[-1][1]


def _wood_slope_at(z):
    """Local radial slope dr/dz of oak head facets at height z."""
    pts = HEAD_WOOD_PROFILE
    for (z0, r0), (z1, r1) in zip(pts, pts[1:]):
        if z <= z1:
            return (r1 - r0) / (z1 - z0) if z1 > z0 else 0.0
    return 0.0


def _rounded_octagon_ring(apothem, fillet_r, z, corner_steps=BAND_CORNER_STEPS):
    """2D rounded octagon in XY at height z: flat facets facing k*pi/4 (including -Y and +X),
    corners at (k+0.5)*pi/4 rounded with circular fillet radius `fillet_r`.
    Max X and Y extents equal `apothem` exactly."""
    n = FACET_COUNT
    step_ang = 2.0 * math.pi / n
    half_ang = step_ang / 2.0
    r_f = min(fillet_r, apothem * 0.45)
    d_center = (apothem - r_f) / math.cos(half_ang)
    pts = []
    for k in range(n):
        a0 = k * step_ang
        a_mid = a0 + half_ang
        cx = d_center * math.cos(a_mid)
        cy = d_center * math.sin(a_mid)
        for s in range(corner_steps):
            t = s / (corner_steps - 1) if corner_steps > 1 else 0.5
            ang = a0 + t * step_ang
            pts.append((cx + r_f * math.cos(ang), cy + r_f * math.sin(ang), z))
    return pts


def _add_forged_band(bm, z0, z1, outer_proud=BAND_OUTER_PROUD, inner_embed=BAND_INNER_EMBED,
                     outer_max=None):
    """Closed manifold hollow 8-faceted forged iron band wrapping WOOD_PROFILE from z0 to z1.
    Pure quad topology (closed toroidal sweep), zero ngons. Buried inner corners use 45-deg
    chamfers so angle-limited bevel (55 deg) rounds only the visible forged outer top/bottom lips."""
    r_w0 = _wood_radius_at(z0)
    r_w1 = _wood_radius_at(z1)

    r_out0 = r_w0 + outer_proud
    r_out1 = r_w1 + outer_proud
    if outer_max is not None:
        scale = min(1.0, outer_max / max(r_out0, r_out1))
        r_out0 *= scale
        r_out1 *= scale

    ch = BAND_INNER_CHAMFER
    r_in0 = r_w0 - inner_embed
    r_in1 = r_w1 - inner_embed
    fillet_in = BAND_CORNER_FILLET * 0.75

    # Closed 6-vertex cross-section swept around the rounded octagon perimeter
    ring_specs = [
        (r_in0 + ch, fillet_in, z0),
        (r_out0, BAND_CORNER_FILLET, z0),
        (r_out1, BAND_CORNER_FILLET, z1),
        (r_in1 + ch, fillet_in, z1),
        (r_in1, fillet_in, z1 - ch),
        (r_in0, fillet_in, z0 + ch),
    ]
    loops = [
        [bm.verts.new(p) for p in _rounded_octagon_ring(a, rf, z)]
        for a, rf, z in ring_specs
    ]
    n_prof = len(loops)
    n_perim = len(loops[0])
    faces = []
    for p in range(n_prof):
        a = loops[p]
        b = loops[(p + 1) % n_prof]
        for i in range(n_perim):
            j = (i + 1) % n_perim
            faces.append(bm.faces.new((a[i], a[j], b[j], b[i])))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _add_stud_ring(bm, z_center):
    """Ring of 8 forged square-based flat-topped pyramidal nail-studs centered on each flat facet
    (normals along k * pi / 4, matching -Y front center and +X right center)."""
    r_wood = _wood_radius_at(z_center)
    slope = _wood_slope_at(z_center)

    # Single clean tapered square frustum: width equals STUD_BASE_W right at the oak facet
    # and STUD_TOP_W at the exposed flat tip, extending STUD_EMBED inside the oak.
    w_in = STUD_BASE_W + (STUD_BASE_W - STUD_TOP_W) * (STUD_EMBED / STUD_PROTRUDE)
    h_in = w_in / 2.0
    h_top = STUD_TOP_W / 2.0

    for k in range(FACET_COUNT):
        ang = 2.0 * math.pi * k / FACET_COUNT
        radial = Vector((math.cos(ang), math.sin(ang), 0.0))
        tang = Vector((-math.sin(ang), math.cos(ang), 0.0))
        # Outward facet normal accounts for the slight taper dr/dz of the oak head
        nrm = Vector((radial.x, radial.y, -slope)).normalized()
        up = nrm.cross(tang).normalized()

        surf = Vector((radial.x * r_wood, radial.y * r_wood, z_center))
        c_in = surf - nrm * STUD_EMBED
        c_top = surf + nrm * STUD_PROTRUDE

        def _sq(center, half):
            return [
                bm.verts.new(center - tang * half - up * half),
                bm.verts.new(center + tang * half - up * half),
                bm.verts.new(center + tang * half + up * half),
                bm.verts.new(center - tang * half + up * half),
            ]

        v_in = _sq(c_in, h_in)
        v_top = _sq(c_top, h_top)

        faces = [
            bm.faces.new(list(reversed(v_in))),
            bm.faces.new(v_top),
        ]
        for i in range(4):
            j = (i + 1) % 4
            faces.append(bm.faces.new((v_in[i], v_in[j], v_top[j], v_top[i])))
        bmesh.ops.recalc_face_normals(bm, faces=faces)


def _build_top_cap_bm():
    """Revolved low-domed hand-forged iron top end-cap seated into the chamfered oak crown.
    Short forged rim skirt (~2.2 mm exposed) plus gently convex dome rising to TOP_CAP_APEX_Z.
    Closed to pole vertices at bottom and apex so there are zero ngons."""
    r = TOP_CAP_RIM_R
    z0 = TOP_CAP_BASE_Z   # 0.6630 (embedded below oak crown top at ~0.6655)
    z1 = TOP_CAP_APEX_Z   # 0.6783 (low dome apex)
    profile = [
        (0.0, z0),
        (r * 0.97, z0),
        (r, 0.6658),
        (r, 0.6682),
        (r * 0.90, 0.6708),
        (r * 0.72, 0.6736),
        (r * 0.48, 0.6761),
        (r * 0.22, 0.6776),
        (0.0, z1),
    ]
    return revolve(profile, segments=TOP_CAP_SEGMENTS)


def build(sc, col):
    iron_mat = [M("iron")]

    # 1. Two 8-faceted forged iron bands wrapping the oak head
    bm_bands = bmesh.new()
    _add_forged_band(bm_bands, BAND1_Z0, BAND1_Z1, outer_proud=0.0032)
    _add_forged_band(bm_bands, BAND2_Z0, BAND2_Z1, outer_proud=0.0033, outer_max=0.0520)
    o_bands = obj_from_bm("BP_iron_bands", bm_bands, col, iron_mat)
    add_bevel(o_bands, width=0.0014, segments=2, limit='ANGLE', angle_deg=55)
    finish_shading(o_bands, angle_deg=35)

    # 2. Two rings of 8 broad low square pyramidal forged iron studs (16 total)
    bm_studs = bmesh.new()
    _add_stud_ring(bm_studs, STUD_ROW1_Z)
    _add_stud_ring(bm_studs, STUD_ROW2_Z)
    o_studs = obj_from_bm("BP_iron_studs", bm_studs, col, iron_mat)
    add_bevel(o_studs, width=0.0005, segments=1, limit='ANGLE', angle_deg=35)
    finish_shading(o_studs, angle_deg=35)

    # 3. Revolved low-domed forged iron top end-cap
    bm_cap = _build_top_cap_bm()
    o_cap = obj_from_bm("BP_iron_top_cap", bm_cap, col, iron_mat)
    add_bevel(o_cap, width=0.0007, segments=2, limit='ANGLE', angle_deg=40)
    finish_shading(o_cap, angle_deg=35)
