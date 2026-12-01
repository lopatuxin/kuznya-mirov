"""Export baked starter palitsa and teardrop shield oriented for Dobrynya's hands.

Origin (0, 0, 0) in each exported GLB attaches directly to mixamorig:RightHand (palitsa)
and mixamorig:LeftHand (shield_teardrop) via engine/src/core/skeleton.rs::hold_item.

Run: blender --background --factory-startup --python export_for_game.py
"""
import json
import math
import os
import sys

import bpy
from mathutils import Euler, Matrix, Vector

BM = r"C:\Users\lopat\.gemini\config\plugins\blender-modeling\scripts"
exec(open(BM + "/bm.py", encoding="utf-8").read())

ROOT = r"c:\projects\kuznya-mirov"
STARTER = os.path.join(ROOT, "art", "byliny", "equipment", "starter")
OUT_DIR = os.path.join(ROOT, "games", "byliny", "models")

# Right-hand grip placement in Blender axes mapped to mixamorig:RightHand:
# +X -> out of back of hand, -Y -> up along thumb, +Z -> along fingers from wrist.
# Knuckles are at RHand Y=0.134; closed fist hollow center is at RHand (-0.036, 0.118, 0.0).
PALITSA_GRIP_Z = 0.133
PALITSA_TILT_DEG = 10.0
PALITSA_PALM_OFFSET = Vector((-0.039, 0.0, 0.121))

# Left-hand shield placement in Blender axes mapped to mixamorig:LeftHand:
# +X -> out of palm, -Y -> up along thumb, +Z -> along fingers from wrist.
# Rotation maps shield (sx, sy, sz) -> (sy, -sz, -sx):
#   front (-sy) -> -X (outward from back of forearm),
#   top (+sz)   -> -Y (up along thumb),
#   forearm->grip (-sx) -> +Z (elbow toward fingers).
# An 8 deg yaw around +Y swings the rear curved rim outward to clear Dobrynya's
# muscular forearm (-0.059 m in LHand X) while keeping the iron grip inside his fist.
SHIELD_GRIP_LOCAL = Vector((-0.086, 0.056, 0.538))
SHIELD_PALM_OFFSET = Vector((-0.026, 0.035, 0.116))
SHIELD_YAW_DEG = 8.0


def export_baked_oriented(blend_path, obj_name, matrix, out_path):
    bpy.ops.wm.open_mainfile(filepath=blend_path)
    obj = bpy.data.objects[obj_name]
    sc = obj.users_scene[0]
    bpy.context.window.scene = sc
    mesh = obj.data
    for v in mesh.vertices:
        v.co = matrix @ v.co
    mesh.update()
    obj.matrix_world = Matrix.Identity(4)
    for o in sc.objects:
        o.select_set(o == obj)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        use_selection=True,
        use_active_scene=True,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_animations=False,
        export_materials="EXPORT",
        export_vertex_color="NONE",
    )
    return glb_report(out_path)


palitsa_mat = (
    Matrix.Translation(PALITSA_PALM_OFFSET)
    @ Euler((math.radians(90.0 - PALITSA_TILT_DEG), 0.0, 0.0), "XYZ").to_matrix().to_4x4()
    @ Matrix.Translation((0.0, 0.0, -PALITSA_GRIP_Z))
)

shield_rot = Matrix((
    (0.0, 1.0, 0.0, 0.0),
    (0.0, 0.0, -1.0, 0.0),
    (-1.0, 0.0, 0.0, 0.0),
    (0.0, 0.0, 0.0, 1.0),
))
shield_yaw = Matrix.Rotation(math.radians(SHIELD_YAW_DEG), 4, "Y")
shield_mat = (
    Matrix.Translation(SHIELD_PALM_OFFSET)
    @ shield_yaw
    @ shield_rot
    @ Matrix.Translation(-SHIELD_GRIP_LOCAL)
)

rep_p = export_baked_oriented(
    os.path.join(STARTER, "palitsa", "work", "mat", "r2", "Byliny_Palitsa_baked.blend"),
    "Byliny_Palitsa_baked",
    palitsa_mat,
    os.path.join(OUT_DIR, "palitsa.glb"),
)
rep_s = export_baked_oriented(
    os.path.join(STARTER, "shield_teardrop", "work", "mat", "r2", "Byliny_Shield_Teardrop_baked.blend"),
    "Byliny_Shield_Teardrop_baked",
    shield_mat,
    os.path.join(OUT_DIR, "shield_teardrop.glb"),
)
print("EXPORT_JSON " + json.dumps({"palitsa": rep_p, "shield_teardrop": rep_s}))
