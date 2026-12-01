"""Compute natural warrior walk arm poses (teardrop shield in left hand, oak palitsa in right hand)
for `ходьба_нового_героя` on `games/byliny/models/dobrynya_base.glb` and write to `games/byliny/motions.json`.

Run:
  "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python art/byliny/hero/fit_walk_shield_palitsa.py
"""
import json
import math
import os

import bpy
from mathutils import Matrix, Quaternion, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
GLB = os.path.join(ROOT, "games", "byliny", "models", "dobrynya_base.glb")
MOTIONS = os.path.join(ROOT, "games", "byliny", "motions.json")
MOTION_NAME = "ходьба_нового_героя"
KEYS = 16


def euler_xyz_degrees(quat):
    """Engine-compatible intrinsic XYZ Euler (matches skeleton.rs::turn_after)."""
    m = quat.to_matrix()
    beta = math.asin(max(-1.0, min(1.0, -m[2][0])))
    alpha = math.atan2(m[2][1], m[2][2])
    gamma = math.atan2(m[1][0], m[0][0])
    return [round(math.degrees(a), 2) for a in (alpha, beta, gamma)]


def frame_from_axes(y_dir, z_hint):
    """Orthonormal 3x3 rotation matrix whose col1 is +Y (along bone) and col2 aligns with z_hint."""
    y = y_dir.normalized()
    x = y.cross(z_hint).normalized()
    z = x.cross(y).normalized()
    return Matrix((x, y, z)).transposed()


def frame_from_yx(y_dir, x_hint):
    """Orthonormal 3x3 rotation matrix whose col1 is +Y (along bone) and col0 aligns with x_hint."""
    y = y_dir.normalized()
    z = x_hint.cross(y).normalized()
    x = y.cross(z).normalized()
    return Matrix((x, y, z)).transposed()


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 30
    bpy.ops.import_scene.gltf(filepath=GLB)
    arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    action = next(a for a in bpy.data.actions if "Ходьба" in a.name or a == arm.animation_data.action)
    arm.animation_data.action = action
    f0, f1 = action.frame_range
    dur = f1 - f0

    # Hero facing in Blender space after gltf import: check LeftToeBase - LeftFoot at f0
    bpy.context.scene.frame_set(int(round(f0)))
    bpy.context.view_layer.update()
    pb = arm.pose.bones
    lfoot = (arm.matrix_world @ pb["mixamorig:LeftFoot"].matrix).translation
    ltoe = (arm.matrix_world @ pb["mixamorig:LeftToeBase"].matrix).translation
    fwd_sign = 1.0 if (ltoe.y - lfoot.y) > 0 else -1.0
    # In Blender import of dobrynya_base.glb:
    # check side X of LeftShoulder vs RightShoulder
    lsh = (arm.matrix_world @ pb["mixamorig:LeftArm"].matrix).translation
    rsh = (arm.matrix_world @ pb["mixamorig:RightArm"].matrix).translation
    left_sign = 1.0 if lsh.x > 0 else -1.0
    right_sign = -left_sign
    print(f"IMPORTED: f0={f0} f1={f1} fwd_sign={fwd_sign} left_sign={left_sign} lsh={tuple(round(c,3) for c in lsh)} rsh={tuple(round(c,3) for c in rsh)}")

    # Check clip's native finger curl angles in Blender
    print("FINGER_CHECK LeftHandMiddle1 basis euler deg:", [round(math.degrees(a), 1) for a in pb["mixamorig:LeftHandMiddle1"].rotation_quaternion.to_euler()])

    # Engine applies bone correction `turn` on the RIGHT of the clip's local rotation:
    #   global_desired = parent_global * rest_local * clip_basis * turn
    # Wait: in Blender PoseBone:
    #   pb.matrix = parent.matrix * (rest_parent^-1 * rest_bone) * basis_matrix
    # So:
    #   turn = (parent_global_3x3 * rest_local_3x3 * clip_basis_3x3)^-1 * desired_global_3x3
    #        = (pb.matrix.to_3x3())^-1 * desired_global_3x3   (when parent has ALREADY been updated to its desired_global!)
    #
    # Note: for a bone whose parent was rotated to desired_parent,
    #   current_after_parent = desired_parent * (pb_parent.matrix.to_3x3()^-1 * pb.matrix.to_3x3())
    #   turn = current_after_parent^-1 * desired_bone

    # Measure leg stride phase to drive subtle natural counter-swing on both arms
    leg_swings = []
    for k in range(KEYS):
        frame = f0 + dur * (k / KEYS)
        bpy.context.scene.frame_set(int(math.floor(frame)), subframe=frame - math.floor(frame))
        bpy.context.view_layer.update()
        rhip = (arm.matrix_world @ pb["mixamorig:RightUpLeg"].matrix).translation
        rknee = (arm.matrix_world @ pb["mixamorig:RightLeg"].matrix).translation
        v = rknee - rhip
        # positive when right leg swings forward
        leg_swings.append(math.atan2(fwd_sign * v.y, -v.z))
    s_min, s_max = min(leg_swings), max(leg_swings)
    s_mid = 0.5 * (s_min + s_max)
    s_amp = max(1e-4, 0.5 * (s_max - s_min))
    stride_norm = [(s - s_mid) / s_amp for s in leg_swings]  # +1 when right leg forward, -1 when left leg forward

    out_bones = {
        "mixamorig:LeftArm": [],
        "mixamorig:LeftForeArm": [],
        "mixamorig:LeftHand": [],
        "mixamorig:RightArm": [],
        "mixamorig:RightForeArm": [],
        "mixamorig:RightHand": [],
    }
    finger_specs = {
        "Index": (58.0, 128.0, 174.0),
        "Middle": (62.0, 132.0, 180.0),
        "Ring": (64.0, 136.0, 184.0),
        "Pinky": (66.0, 138.0, 186.0),
    }
    # Thumb cumulative rotations in Hand local frame (around Z into palm, around X down across index finger)
    thumb_specs = [
        (14.0, -24.0),
        (20.0, -48.0),
        (12.0, -70.0),
    ]
    for side in ("Left", "Right"):
        for finger in ("Index", "Middle", "Ring", "Pinky", "Thumb"):
            for seg in ("1", "2", "3"):
                out_bones[f"mixamorig:{side}Hand{finger}{seg}"] = []

    rest_bones = arm.data.bones
    rest_in_hand = {}
    for side in ("Left", "Right"):
        hand_rest = (arm.matrix_world @ rest_bones[f"mixamorig:{side}Hand"].matrix_local).to_3x3()
        hand_rest_inv = hand_rest.inverted()
        for finger in ("Index", "Middle", "Ring", "Pinky", "Thumb"):
            for seg in ("1", "2", "3"):
                bn = f"mixamorig:{side}Hand{finger}{seg}"
                b_rest = (arm.matrix_world @ rest_bones[bn].matrix_local).to_3x3()
                rest_in_hand[bn] = hand_rest_inv @ b_rest

    up_w = Vector((0.0, 0.0, 1.0))
    fwd_w = Vector((0.0, fwd_sign, 0.0))
    left_w = Vector((left_sign, 0.0, 0.0))
    right_w = Vector((right_sign, 0.0, 0.0))

    # Recall our Blender-space <-> Engine-space sign:
    # In Blender import of glTF: Blender X = glTF X, Blender Y = -glTF Z, Blender Z = glTF Y.
    # In engine (swap_yz): Engine X = glTF X, Engine Y = glTF Z = -Blender Y, Engine Z = glTF Y = Blender Z!
    # Wait: let's verify local axes of LeftHand and RightHand directly from arm.data.bones (rest pose)!
    # In T-pose of dobrynya_base.glb (verified by our probe):
    #   LeftHand:  +X = out of palm (inward/toward chest when forearm points forward!), +Y = along fingers, +Z = thumb UP
    #   RightHand: +X = out of back of hand, +Y = along fingers, +Z = thumb UP
    # Verify on imported rest bones:
    for bname in ("mixamorig:LeftHand", "mixamorig:RightHand"):
        rm = (arm.matrix_world @ arm.data.bones[bname].matrix_local).to_3x3()
        print(f"REST {bname}: X={tuple(round(c,3) for c in rm.col[0])} Y={tuple(round(c,3) for c in rm.col[1])} Z={tuple(round(c,3) for c in rm.col[2])}")

    for k in range(KEYS):
        phase = k / KEYS
        frame = f0 + dur * phase
        bpy.context.scene.frame_set(int(math.floor(frame)), subframe=frame - math.floor(frame))
        bpy.context.view_layer.update()
        sn = stride_norm[k]  # +1 right leg fwd, -1 left leg fwd

        # --- LEFT ARM: holding teardrop shield upright on left-front ---
        # Left upper arm hangs down, abducted ~18 deg outward (+left_w), slight counter-swing (+sn = right leg fwd -> left arm slightly fwd)
        l_sh_parent = (arm.matrix_world @ pb["mixamorig:LeftShoulder"].matrix).to_3x3()
        l_arm_clip_rel = pb["mixamorig:LeftShoulder"].matrix.to_3x3().inverted() @ pb["mixamorig:LeftArm"].matrix.to_3x3()
        l_fore_clip_rel = pb["mixamorig:LeftArm"].matrix.to_3x3().inverted() @ pb["mixamorig:LeftForeArm"].matrix.to_3x3()
        l_hand_clip_rel = pb["mixamorig:LeftForeArm"].matrix.to_3x3().inverted() @ pb["mixamorig:LeftHand"].matrix.to_3x3()

        l_upper_dir = (
            -up_w * 0.92
            + left_w * 0.34
            + fwd_w * (0.14 + 0.06 * sn)
        ).normalized()
        # LeftArm +X is biceps (forward), +Z is outward-left (+left_w) in both rest & native walk.
        # Aim biceps along the elbow bend plane (forward and slightly inward toward the shield grip).
        l_upper_des = frame_from_yx(l_upper_dir, fwd_w * 0.88 - left_w * 0.42)

        # Left forearm: nearly horizontal forward (+fwd_w), angled ~15 deg inward toward front-center
        # so the shield sits comfortably on left-front quadrant with clean clearance from chest & beard!
        l_fore_dir = (
            fwd_w * 0.94
            - left_w * 0.25
            + up_w * (-0.02 + 0.03 * sn)
        ).normalized()
        # LeftHand +Z is thumb UP (+up_w); LeftHand +Y is along forearm/fingers (l_fore_dir);
        # LeftHand +X = Y x Z = (fwd - 0.34*left) x up = -0.92*left - 0.34*fwd (pointing INWARD toward chest!)
        # Therefore -X (shield front normal!) points +0.92*left + 0.34*fwd (OUTWARD LEFT-FRONT!)
        l_fore_des = frame_from_axes(l_fore_dir, up_w + left_w * 0.08)
        l_hand_des = frame_from_axes(l_fore_dir, up_w + left_w * 0.08)

        l_arm_cur = l_sh_parent @ l_arm_clip_rel
        l_arm_turn = (l_arm_cur.inverted() @ l_upper_des).to_quaternion()

        l_fore_cur = l_upper_des @ l_fore_clip_rel
        l_fore_turn = (l_fore_cur.inverted() @ l_fore_des).to_quaternion()

        l_hand_cur = l_fore_des @ l_hand_clip_rel
        l_hand_turn = (l_hand_cur.inverted() @ l_hand_des).to_quaternion()

        out_bones["mixamorig:LeftArm"].append({"at": round(phase, 4), "turn": euler_xyz_degrees(l_arm_turn)})
        out_bones["mixamorig:LeftForeArm"].append({"at": round(phase, 4), "turn": euler_xyz_degrees(l_fore_turn)})
        out_bones["mixamorig:LeftHand"].append({"at": round(phase, 4), "turn": euler_xyz_degrees(l_hand_turn)})

        # --- RIGHT ARM: carrying heavy oak palitsa at the ready ---
        # Right upper arm hangs down, abducted ~20 deg outward (+right_w), counter-swing (-sn = left leg fwd -> right arm fwd)
        r_sh_parent = (arm.matrix_world @ pb["mixamorig:RightShoulder"].matrix).to_3x3()
        r_arm_clip_rel = pb["mixamorig:RightShoulder"].matrix.to_3x3().inverted() @ pb["mixamorig:RightArm"].matrix.to_3x3()
        r_fore_clip_rel = pb["mixamorig:RightArm"].matrix.to_3x3().inverted() @ pb["mixamorig:RightForeArm"].matrix.to_3x3()
        r_hand_clip_rel = pb["mixamorig:RightForeArm"].matrix.to_3x3().inverted() @ pb["mixamorig:RightHand"].matrix.to_3x3()

        r_upper_dir = (
            -up_w * 0.92
            + right_w * 0.30
            + fwd_w * (0.04 - 0.14 * sn)
        ).normalized()
        # RightArm +X is biceps (forward in rest & native walk), +Z is inward toward ribs (-right_w).
        # Aim biceps forward along the elbow bend plane so the upper arm has zero 90-deg shoulder twist.
        r_upper_des = frame_from_yx(r_upper_dir, fwd_w * 0.96 + right_w * 0.22)

        # Right forearm: bent ~48 deg forward and slightly outward so palitsa clears thigh completely
        r_fore_dir = (
            fwd_w * (0.68 - 0.12 * sn)
            - up_w * (0.66 + 0.08 * sn)
            + right_w * 0.22
        ).normalized()
        # RightHand +Z is thumb/palitsa-shaft direction! Pointing +Z forward-upward-slightly-outward:
        # When forearm goes fwd-down, thumb (+Z) naturally points fwd-UP (+0.65*fwd + 0.74*up + 0.16*right)!
        r_thumb_hint = (fwd_w * 0.65 + up_w * 0.74 + right_w * 0.16).normalized()
        r_hand_des = frame_from_axes(r_fore_dir, r_thumb_hint)
        # Keep RightForeArm at its natural rest roll relative to RightHand (~36 deg around bone +Y)
        # so the wrist doesn't suffer candy-wrapper twist.
        r_fore_des = r_hand_des @ Matrix.Rotation(math.radians(-36.0), 3, "Y")

        r_arm_cur = r_sh_parent @ r_arm_clip_rel
        r_arm_turn = (r_arm_cur.inverted() @ r_upper_des).to_quaternion()

        r_fore_cur = r_upper_des @ r_fore_clip_rel
        r_fore_turn = (r_fore_cur.inverted() @ r_fore_des).to_quaternion()

        r_hand_cur = r_fore_des @ r_hand_clip_rel
        r_hand_turn = (r_hand_cur.inverted() @ r_hand_des).to_quaternion()

        out_bones["mixamorig:RightArm"].append({"at": round(phase, 4), "turn": euler_xyz_degrees(r_arm_turn)})
        out_bones["mixamorig:RightForeArm"].append({"at": round(phase, 4), "turn": euler_xyz_degrees(r_fore_turn)})
        out_bones["mixamorig:RightHand"].append({"at": round(phase, 4), "turn": euler_xyz_degrees(r_hand_turn)})

        # --- FINGERS (both hands): clean anatomical clenched fists cancelling clip sideways twist ---
        # RightHand: palm is -X, pure flexion is +angle around Hand +Z (+Y -> -X).
        # LeftHand:  palm is +X, pure flexion is -angle around Hand +Z (+Y -> +X).
        for side in ("Left", "Right"):
            sign = 1.0 if side == "Right" else -1.0
            hand_bn = f"mixamorig:{side}Hand"
            for finger, curls in finger_specs.items():
                parent_bn = hand_bn
                parent_des = Matrix.Identity(3)
                for idx, curl_deg in enumerate(curls, start=1):
                    bn = f"mixamorig:{side}Hand{finger}{idx}"
                    clip_rel = pb[parent_bn].matrix.to_3x3().inverted() @ pb[bn].matrix.to_3x3()
                    des_in_hand = Matrix.Rotation(sign * math.radians(curl_deg), 3, "Z") @ rest_in_hand[bn]
                    cur_in_hand = parent_des @ clip_rel
                    turn = (cur_in_hand.inverted() @ des_in_hand).to_quaternion()
                    out_bones[bn].append({"at": round(phase, 4), "turn": euler_xyz_degrees(turn)})
                    parent_bn = bn
                    parent_des = des_in_hand

            parent_bn = hand_bn
            parent_des = Matrix.Identity(3)
            for idx, (rz_deg, rx_deg) in enumerate(thumb_specs, start=1):
                bn = f"mixamorig:{side}HandThumb{idx}"
                clip_rel = pb[parent_bn].matrix.to_3x3().inverted() @ pb[bn].matrix.to_3x3()
                rot_thumb = (
                    Matrix.Rotation(math.radians(rx_deg), 3, "X")
                    @ Matrix.Rotation(sign * math.radians(rz_deg), 3, "Z")
                )
                des_in_hand = rot_thumb @ rest_in_hand[bn]
                cur_in_hand = parent_des @ clip_rel
                turn = (cur_in_hand.inverted() @ des_in_hand).to_quaternion()
                out_bones[bn].append({"at": round(phase, 4), "turn": euler_xyz_degrees(turn)})
                parent_bn = bn
                parent_des = des_in_hand

    # Preserve existing legs and update arms + tight closed-fist fingers on ходьба_нового_героя
    with open(MOTIONS, "r", encoding="utf-8") as f:
        text = f.read()
    crlf = "\r\n" in text
    data = json.loads(text)
    entry = data[MOTION_NAME]
    bones = entry.setdefault("bones", {})
    for bname, marks in out_bones.items():
        # Collapse constant bones (e.g. if clip keeps a finger static) to a single [rx, ry, rz]
        turns = [m["turn"] for m in marks]
        spread = max(
            max(t[ax] for t in turns) - min(t[ax] for t in turns)
            for ax in range(3)
        )
        if spread < 0.5 and "Arm" not in bname and not bname.endswith("Hand"):
            bones[bname] = [round(sum(t[ax] for t in turns) / len(turns), 2) for ax in range(3)]
        else:
            bones[bname] = marks

    out_text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if crlf:
        out_text = out_text.replace("\n", "\r\n")
    with open(MOTIONS, "w", encoding="utf-8", newline="") as f:
        f.write(out_text)
    print("UPDATED", MOTION_NAME, "bones:", len(out_bones))


if __name__ == "__main__":
    main()
