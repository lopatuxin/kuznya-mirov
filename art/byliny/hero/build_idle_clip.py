r"""Build Dobrynya's living idle clip «Покой» (palitsa rested onto right shoulder, look around, lower back)
for `games/byliny/models/dobrynya_base.glb`.

Exports ONLY the «Покой» action to `art/byliny/hero/dobrynya_idle_clip.glb` (merge into
`dobrynya_base.glb` via `node art/byliny/hero/merge_clip.mjs`), measures exact mesh clearances
(palitsa vs shoulder/head/chest, shield vs torso/thigh, foot planting), and optionally renders
multi-angle preview sheets with palitsa and teardrop shield attached.

Run:
  "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --python art/byliny/hero/build_idle_clip.py -- [--render <dir>]
"""
import json
import math
import os
import sys
from typing import Any

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from arm_fit_common import frame_from_axes, frame_from_yx, quat_from_engine_euler  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(SCRIPT_DIR)))
GLB = os.path.join(ROOT, "games", "byliny", "models", "dobrynya_base.glb")
PALITSA_GLB = os.path.join(ROOT, "games", "byliny", "models", "palitsa.glb")
SHIELD_GLB = os.path.join(ROOT, "games", "byliny", "models", "shield_teardrop.glb")
MOTIONS = os.path.join(ROOT, "games", "byliny", "motions.json")
OUT_CLIP_GLB = os.path.join(SCRIPT_DIR, "dobrynya_idle_clip.glb")
CLIP_NAME = "Покой"
WALK_MOTION = "ходьба_нового_героя"

FPS = 30
DURATION = 9.0
STEPS = int(round(DURATION * FPS))  # 270 intervals -> frames 1..271 (271 == 1)

UP_W = Vector((0.0, 0.0, 1.0))
FWD_W = Vector((0.0, -1.0, 0.0))
LEFT_W = Vector((1.0, 0.0, 0.0))
RIGHT_W = Vector((-1.0, 0.0, 0.0))


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def s5(u: float) -> float:
    u = clamp01(u)
    return u * u * u * (u * (6.0 * u - 15.0) + 10.0)


def ramp(t: float, t0: float, t1: float) -> float:
    if t <= t0:
        return 0.0
    if t >= t1:
        return 1.0
    return s5((t - t0) / (t1 - t0))


def window(t: float, a0: float, a1: float, b0: float, b1: float) -> float:
    return ramp(t, a0, a1) * (1.0 - ramp(t, b0, b1))


def pulse(t: float, t0: float, t_peak: float, t1: float) -> float:
    if t <= t0 or t >= t1:
        return 0.0
    if t < t_peak:
        return s5((t - t0) / (t_peak - t0))
    return 1.0 - s5((t - t_peak) / (t1 - t_peak))


def lerp_v(a: Vector, b: Vector, u: float) -> Vector:
    return a * (1.0 - u) + b * u


def frame_from_zy(z_dir: Vector, y_hint: Vector) -> Matrix:
    z = z_dir.normalized()
    x = y_hint.cross(z).normalized()
    y = z.cross(x).normalized()
    return Matrix((x, y, z)).transposed()


def clear_scene() -> None:
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)


def first_turn_of(raw: Any, bone_name: str) -> list[float]:
    if isinstance(raw, list) and len(raw) == 3 and all(isinstance(x, (int, float)) for x in raw):
        return [float(x) for x in raw]
    if isinstance(raw, list) and raw and isinstance(raw[0], dict) and "turn" in raw[0]:
        return [float(x) for x in raw[0]["turn"]]
    raise RuntimeError(f"Нет поправки {bone_name} в {WALK_MOTION}")


def extract_approved_finger_locals(arm: Any, motions_data: dict[str, Any]) -> dict[str, Matrix]:
    walk_bones = motions_data.get(WALK_MOTION, {}).get("bones", {})
    walk_act = bpy.data.actions.get("Ходьба")
    if walk_act is None or not walk_bones:
        raise RuntimeError(f"Не удалось прочитать хват пальцев из {WALK_MOTION}")
    arm.animation_data.action = walk_act
    bpy.context.scene.frame_set(int(round(walk_act.frame_range[0])))
    bpy.context.view_layer.update()
    pb = arm.pose.bones
    desired_rel: dict[str, Matrix] = {}
    for side in ("Left", "Right"):
        for finger in ("Index", "Middle", "Ring", "Pinky", "Thumb"):
            for seg in ("1", "2", "3"):
                bn = f"mixamorig:{side}Hand{finger}{seg}"
                turn_m = quat_from_engine_euler(first_turn_of(walk_bones.get(bn), bn)).to_matrix()
                parent_bn = pb[bn].parent.name
                clip_rel = pb[parent_bn].matrix.to_3x3().inverted() @ pb[bn].matrix.to_3x3()
                desired_rel[bn] = clip_rel @ turn_m
    return desired_rel


def set_bone_world_rot(arm: Any, bone_name: str, world_rot: Matrix) -> None:
    pb = arm.pose.bones[bone_name]
    rest = pb.bone.matrix_local.to_3x3()
    arm_r = arm.matrix_world.to_3x3()
    target_arm = arm_r.inverted() @ world_rot
    if pb.parent is not None:
        parent_arm = pb.parent.matrix.to_3x3()
        parent_rest = pb.parent.bone.matrix_local.to_3x3()
        rest_rel = parent_rest.inverted() @ rest
        basis = (parent_arm @ rest_rel).inverted() @ target_arm
    else:
        basis = rest.inverted() @ target_arm
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = basis.to_quaternion()


def set_bone_rel_rot(arm: Any, bone_name: str, rel_rot: Matrix) -> None:
    pb = arm.pose.bones[bone_name]
    rest = pb.bone.matrix_local.to_3x3()
    parent_rest = pb.parent.bone.matrix_local.to_3x3()
    rest_rel = parent_rest.inverted() @ rest
    basis = rest_rel.inverted() @ rel_rot
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = basis.to_quaternion()


def solve_two_bone_ik(
    root: Vector,
    target: Vector,
    l1: float,
    l2: float,
    pole_hint: Vector,
) -> tuple[Vector, Vector]:
    to_t = target - root
    dist = to_t.length
    min_d = abs(l1 - l2) + 0.005
    max_d = (l1 + l2) - 0.002
    clamped = max(min_d, min(max_d, dist))
    axis = to_t.normalized() if dist > 1e-6 else Vector((0.0, 0.0, -1.0))
    along = (l1 * l1 - l2 * l2 + clamped * clamped) / (2.0 * clamped)
    rise = math.sqrt(max(0.0, l1 * l1 - along * along))
    pole = pole_hint - axis * pole_hint.dot(axis)
    if pole.length < 1e-5:
        pole = Vector((0.0, -1.0, 0.0)) - axis * (-axis.y)
    pole.normalize()
    mid = root + axis * along + pole * rise
    end = root + axis * clamped
    return mid, end


def rot_world_xyz(rx_deg: float, ry_deg: float, rz_deg: float) -> Matrix:
    return Euler((math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)), "XYZ").to_matrix()


def build_idle(arm: Any, approved_fingers: dict[str, Matrix]) -> bpy.types.Action:
    pb = arm.pose.bones
    arm_w = arm.matrix_world
    arm_r = arm_w.to_3x3()

    arm.animation_data.action = None
    for b in pb:
        b.rotation_mode = "QUATERNION"
        b.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
        b.location = Vector((0.0, 0.0, 0.0))
        b.scale = Vector((1.0, 1.0, 1.0))
    bpy.context.view_layer.update()

    rest_w: dict[str, Matrix] = {}
    rest_pos: dict[str, Vector] = {}
    for b in pb:
        m = arm_w @ b.matrix
        rest_w[b.name] = m.to_3x3().copy()
        rest_pos[b.name] = m.translation.copy()

    # Measure limb segment lengths in rest pose
    l_thigh_len = (rest_pos["mixamorig:LeftLeg"] - rest_pos["mixamorig:LeftUpLeg"]).length
    l_shin_len = (rest_pos["mixamorig:LeftFoot"] - rest_pos["mixamorig:LeftLeg"]).length
    r_thigh_len = (rest_pos["mixamorig:RightLeg"] - rest_pos["mixamorig:RightUpLeg"]).length
    r_shin_len = (rest_pos["mixamorig:RightFoot"] - rest_pos["mixamorig:RightLeg"]).length

    r_upper_len = (rest_pos["mixamorig:RightForeArm"] - rest_pos["mixamorig:RightArm"]).length
    r_fore_len = (rest_pos["mixamorig:RightHand"] - rest_pos["mixamorig:RightForeArm"]).length

    # Planted foot targets (heroic warrior stance: wide, left foot slightly forward, toes out)
    foot_z = rest_pos["mixamorig:LeftFoot"].z
    l_ankle_target = Vector((0.185, -0.055, foot_z))
    r_ankle_target = Vector((-0.185, 0.060, foot_z))
    l_foot_yaw = math.radians(10.0)   # outward left
    r_foot_yaw = math.radians(-18.0)  # outward right
    l_foot_rot_w = Matrix.Rotation(l_foot_yaw, 3, "Z") @ rest_w["mixamorig:LeftFoot"]
    r_foot_rot_w = Matrix.Rotation(r_foot_yaw, 3, "Z") @ rest_w["mixamorig:RightFoot"]
    l_toe_rot_w = Matrix.Rotation(l_foot_yaw, 3, "Z") @ rest_w["mixamorig:LeftToeBase"]
    r_toe_rot_w = Matrix.Rotation(r_foot_yaw, 3, "Z") @ rest_w["mixamorig:RightToeBase"]

    l_knee_pole = Vector((math.sin(l_foot_yaw), -math.cos(l_foot_yaw), 0.0)).normalized()
    r_knee_pole = Vector((math.sin(r_foot_yaw), -math.cos(r_foot_yaw), 0.0)).normalized()

    # Rest local directions of leg bones so IK maps rest bone vector -> solved vector cleanly
    def bone_aim_rot(bn: str, rest_child_bn: str, target_dir: Vector, pole_dir: Vector) -> Matrix:
        # Build rotation mapping rest bone axis (from bn to child) onto target_dir while keeping bend plane aligned
        target_dir = target_dir.normalized()
        r_dir = (rest_pos[rest_child_bn] - rest_pos[bn]).normalized()
        q_align = r_dir.rotation_difference(target_dir)
        # Refine twist around target_dir so front (-Y in rest) aligns with pole_dir
        r_front = (q_align @ FWD_W)
        r_front_p = r_front - target_dir * r_front.dot(target_dir)
        pole_p = pole_dir - target_dir * pole_dir.dot(target_dir)
        if r_front_p.length > 1e-4 and pole_p.length > 1e-4:
            r_front_p.normalize()
            pole_p.normalize()
            cos_a = max(-1.0, min(1.0, r_front_p.dot(pole_p)))
            sin_a = target_dir.dot(r_front_p.cross(pole_p))
            twist = Quaternion(target_dir, math.atan2(sin_a, cos_a))
            q_align = twist @ q_align
        return q_align.to_matrix() @ rest_w[bn]

    hips_rest_mat = arm.data.bones["mixamorig:Hips"].matrix_local.to_3x3()

    action = bpy.data.actions.new(CLIP_NAME)
    arm.animation_data.action = action
    bpy.context.scene.render.fps = FPS

    animated_bones = [
        "mixamorig:Hips",
        "mixamorig:Spine",
        "mixamorig:Spine1",
        "mixamorig:Spine2",
        "mixamorig:Neck",
        "mixamorig:Head",
        "mixamorig:LeftShoulder",
        "mixamorig:LeftArm",
        "mixamorig:LeftForeArm",
        "mixamorig:LeftHand",
        "mixamorig:RightShoulder",
        "mixamorig:RightArm",
        "mixamorig:RightForeArm",
        "mixamorig:RightHand",
        "mixamorig:LeftUpLeg",
        "mixamorig:LeftLeg",
        "mixamorig:LeftFoot",
        "mixamorig:LeftToeBase",
        "mixamorig:RightUpLeg",
        "mixamorig:RightLeg",
        "mixamorig:RightFoot",
        "mixamorig:RightToeBase",
    ]
    for side in ("Left", "Right"):
        for finger in ("Index", "Middle", "Ring", "Pinky", "Thumb"):
            for seg in ("1", "2", "3"):
                animated_bones.append(f"mixamorig:{side}Hand{finger}{seg}")

    for k in range(STEPS + 1):
        frame = 1 + k
        t = (k % STEPS) / FPS  # k == STEPS wraps exactly to t == 0.0 -> 0.0 deg loop seam!
        bpy.context.scene.frame_set(frame)

        # --- Phase curves ---
        breath = 0.5 - 0.5 * math.cos(2.0 * math.pi * t / 3.0)  # 3 full smooth breaths in 9.0 s
        breath_sin = math.sin(2.0 * math.pi * t / 3.0)

        # Weight shifts onto right leg slightly before arm lift, returns smoothly with lower
        w_shift = window(t, 1.15, 2.55, 6.25, 7.75)

        # Palitsa on shoulder envelope
        p_rest = window(t, 1.35, 2.75, 6.35, 7.75)
        lift_arc = pulse(t, 1.35, 2.05, 2.75)
        lower_arc = pulse(t, 6.35, 7.05, 7.75)
        # Subtle weight settle right after palitsa lands on shoulder (~2.75s)
        impact = pulse(t, 2.60, 2.86, 3.30)
        # Subtle upward unseat just as he takes palitsa off shoulder
        unseat = pulse(t, 6.20, 6.52, 6.95)
        # Subtle weight settle when palitsa comes back down
        low_settle = pulse(t, 7.60, 7.90, 8.35)

        # Look around while resting with palitsa on shoulder
        # Positive yaw = look LEFT (+Z rotation in Blender), negative = look RIGHT
        look_l = window(t, 3.05, 3.85, 4.15, 4.85)
        look_r = window(t, 4.65, 5.40, 5.65, 6.35)
        look_yaw = 32.0 * look_l - 27.0 * look_r + 1.5 * math.sin(2.0 * math.pi * t / 9.0)
        look_pitch = 4.0 * look_l + 3.0 * look_r - 1.5 * impact

        # --- 1. Pelvis (Hips) ---
        hips_dx = 0.014 * (1.0 - w_shift) - 0.044 * w_shift + 0.003 * breath_sin
        hips_dy = 0.008 * (1.0 - w_shift) + 0.036 * w_shift
        hips_dz = -0.026 + 0.005 * w_shift + 0.004 * breath - 0.006 * impact - 0.004 * low_settle

        hips_yaw = -11.0 * (1.0 - w_shift) - 5.0 * w_shift + 0.08 * look_yaw
        hips_roll = -1.2 * (1.0 - w_shift) + 2.6 * w_shift - 0.8 * impact
        hips_pitch = 1.5 * (1.0 - w_shift) - 0.8 * w_shift + 0.6 * breath

        hips_pb = pb["mixamorig:Hips"]
        hips_offset_w = Vector((hips_dx, hips_dy, hips_dz))
        hips_pb.location = hips_rest_mat.inverted() @ (arm_r.inverted() @ hips_offset_w)
        hips_rot_w = rot_world_xyz(hips_pitch, hips_roll, hips_yaw) @ rest_w["mixamorig:Hips"]
        set_bone_world_rot(arm, "mixamorig:Hips", hips_rot_w)
        bpy.context.view_layer.update()

        # --- 2. Spine, Chest, Neck, Head ---
        # Distribute upright proud posture, counter-tilt, breath expansion, and subtle look follow
        chest_yaw = -6.0 * (1.0 - w_shift) - 2.0 * w_shift + 0.20 * look_yaw
        chest_pitch = -2.2 + 2.4 * breath - 1.4 * impact + 0.8 * unseat - 0.6 * low_settle
        chest_roll = 0.8 * (1.0 - w_shift) - 2.2 * w_shift - 1.2 * impact

        for bn, wy, wp, wr in (
            ("mixamorig:Spine", 0.30, 0.28, 0.35),
            ("mixamorig:Spine1", 0.35, 0.36, 0.35),
            ("mixamorig:Spine2", 0.35, 0.36, 0.30),
        ):
            y_a = hips_yaw + (chest_yaw - hips_yaw) * wy
            p_a = hips_pitch + chest_pitch * wp
            r_a = hips_roll * (1.0 - wr) + chest_roll * wr
            set_bone_world_rot(arm, bn, rot_world_xyz(p_a, r_a, y_a) @ rest_w[bn])
            bpy.context.view_layer.update()

        # Neck & Head: counter-turn to look straight ahead in stance, then scan left & right
        neck_yaw = chest_yaw * 0.5 + 0.42 * look_yaw
        neck_pitch = 1.5 + 0.40 * look_pitch - 0.6 * breath
        neck_roll = -0.5 * chest_roll + 0.06 * look_yaw
        set_bone_world_rot(arm, "mixamorig:Neck", rot_world_xyz(neck_pitch, neck_roll, neck_yaw) @ rest_w["mixamorig:Neck"])
        bpy.context.view_layer.update()

        head_yaw = look_yaw
        head_pitch = 1.5 + look_pitch - 0.8 * breath
        head_roll = 0.08 * look_yaw - 0.4 * impact
        set_bone_world_rot(arm, "mixamorig:Head", rot_world_xyz(head_pitch, head_roll, head_yaw) @ rest_w["mixamorig:Head"])
        bpy.context.view_layer.update()

        # --- 3. Clavicles (Shoulders) ---
        l_sh_elev = 1.5 * breath - 2.5 * p_rest
        r_sh_elev = 1.5 * breath + 4.5 * p_rest + 2.5 * lift_arc - 2.8 * impact + 2.0 * unseat
        l_sh_rot = rot_world_xyz(0.0, -l_sh_elev, chest_yaw * 0.6) @ rest_w["mixamorig:LeftShoulder"]
        r_sh_rot = rot_world_xyz(0.0, r_sh_elev, chest_yaw * 0.6) @ rest_w["mixamorig:RightShoulder"]
        set_bone_world_rot(arm, "mixamorig:LeftShoulder", l_sh_rot)
        set_bone_world_rot(arm, "mixamorig:RightShoulder", r_sh_rot)
        bpy.context.view_layer.update()

        # --- 4. Legs (2-bone IK to planted feet) ---
        l_hip = (arm_w @ pb["mixamorig:LeftUpLeg"].matrix).translation
        l_knee, _ = solve_two_bone_ik(l_hip, l_ankle_target, l_thigh_len, l_shin_len, l_knee_pole)
        set_bone_world_rot(
            arm,
            "mixamorig:LeftUpLeg",
            bone_aim_rot("mixamorig:LeftUpLeg", "mixamorig:LeftLeg", l_knee - l_hip, l_knee_pole),
        )
        bpy.context.view_layer.update()
        l_knee_actual = (arm_w @ pb["mixamorig:LeftLeg"].matrix).translation
        set_bone_world_rot(
            arm,
            "mixamorig:LeftLeg",
            bone_aim_rot("mixamorig:LeftLeg", "mixamorig:LeftFoot", l_ankle_target - l_knee_actual, l_knee_pole),
        )
        bpy.context.view_layer.update()
        set_bone_world_rot(arm, "mixamorig:LeftFoot", l_foot_rot_w)
        bpy.context.view_layer.update()
        set_bone_world_rot(arm, "mixamorig:LeftToeBase", l_toe_rot_w)
        bpy.context.view_layer.update()

        r_hip = (arm_w @ pb["mixamorig:RightUpLeg"].matrix).translation
        r_knee, _ = solve_two_bone_ik(r_hip, r_ankle_target, r_thigh_len, r_shin_len, r_knee_pole)
        set_bone_world_rot(
            arm,
            "mixamorig:RightUpLeg",
            bone_aim_rot("mixamorig:RightUpLeg", "mixamorig:RightLeg", r_knee - r_hip, r_knee_pole),
        )
        bpy.context.view_layer.update()
        r_knee_actual = (arm_w @ pb["mixamorig:RightLeg"].matrix).translation
        set_bone_world_rot(
            arm,
            "mixamorig:RightLeg",
            bone_aim_rot("mixamorig:RightLeg", "mixamorig:RightFoot", r_ankle_target - r_knee_actual, r_knee_pole),
        )
        bpy.context.view_layer.update()
        set_bone_world_rot(arm, "mixamorig:RightFoot", r_foot_rot_w)
        bpy.context.view_layer.update()
        set_bone_world_rot(arm, "mixamorig:RightToeBase", r_toe_rot_w)
        bpy.context.view_layer.update()

        # --- 5. Left Arm (Teardrop Shield) ---
        # Ready guard matches ходьба_нового_героя neutral pose; during shoulder rest, relaxes slightly lower/open
        l_upper_dir = (
            -UP_W * (0.89 + 0.03 * p_rest)
            + LEFT_W * (0.41 + 0.04 * p_rest)
            + FWD_W * (0.16 - 0.08 * p_rest + 0.02 * breath_sin)
        ).normalized()
        l_upper_des = frame_from_yx(l_upper_dir, FWD_W * 0.88 - LEFT_W * 0.42)

        l_fore_dir = (
            FWD_W * (0.94 - 0.04 * p_rest)
            - LEFT_W * (0.13 - 0.14 * p_rest)
            + UP_W * (0.00 - 0.10 * p_rest + 0.025 * breath)
        ).normalized()
        l_z_hint = (UP_W + LEFT_W * (0.14 + 0.05 * p_rest) + FWD_W * (-0.04 * p_rest)).normalized()
        l_fore_des = frame_from_axes(l_fore_dir, l_z_hint)
        l_hand_des = frame_from_axes(l_fore_dir, l_z_hint)

        set_bone_world_rot(arm, "mixamorig:LeftArm", l_upper_des)
        bpy.context.view_layer.update()
        set_bone_world_rot(arm, "mixamorig:LeftForeArm", l_fore_des)
        bpy.context.view_layer.update()
        set_bone_world_rot(arm, "mixamorig:LeftHand", l_hand_des)
        bpy.context.view_layer.update()

        # --- 6. Right Arm (Oak Palitsa -> Right Shoulder -> Ready) ---
        r_sh_pos = (arm_w @ pb["mixamorig:RightArm"].matrix).translation

        # Wrist position relative to live RightArm shoulder joint (Blender: -X right, -Y forward, +Z up)
        wrist_ready = Vector((-0.115, -0.155, -0.350 + 0.010 * breath - 0.012 * low_settle))
        wrist_rest = Vector((-0.078, -0.188, -0.065 + 0.005 * breath - 0.008 * impact + 0.035 * unseat))

        wrist_rel = lerp_v(wrist_ready, wrist_rest, p_rest)
        # Compact powerful outward-forward arc during lift & lower so palitsa clears thigh, chest, and shoulder
        wrist_rel += Vector((-0.075, -0.110, 0.025)) * lift_arc
        wrist_rel += Vector((-0.070, -0.125, 0.050)) * lower_arc
        wrist_target = r_sh_pos + wrist_rel

        # Elbow pole direction: keeps elbow naturally down-back-out (never flipping up/inward!)
        elbow_pole_ready = Vector((-0.38, 0.85, -0.35)).normalized()
        elbow_pole_rest = Vector((-0.52, 0.25, -0.82)).normalized()
        elbow_pole = lerp_v(elbow_pole_ready, elbow_pole_rest, p_rest).normalized()
        elbow_pole = (elbow_pole + Vector((-0.25, 0.0, -0.25)) * (lift_arc + lower_arc)).normalized()

        r_elbow, r_wrist_actual = solve_two_bone_ik(
            r_sh_pos, wrist_target, r_upper_len, r_fore_len, elbow_pole
        )
        r_upper_dir = (r_elbow - r_sh_pos).normalized()
        r_fore_dir = (r_wrist_actual - r_elbow).normalized()

        # Upper arm frame: +Y along upper arm, +X roughly forward-out
        r_upper_x_hint = lerp_v(
            (FWD_W * 0.96 + RIGHT_W * 0.22).normalized(),
            (FWD_W * 0.72 + RIGHT_W * 0.68).normalized(),
            p_rest,
        )
        r_upper_des = frame_from_yx(r_upper_dir, r_upper_x_hint)

        # Exact palitsa shaft direction (+Z of RightHand in Blender bone space!)
        # palitsa.glb tilts ~9 deg toward hand +Y, so z = 0.13 kisses the top of the right deltoid with zero clipping!
        shaft_ready = Vector((-0.16, -0.65, 0.74 - 0.04 * low_settle)).normalized()
        shaft_arc = Vector((-0.42, -0.04, 0.91)).normalized()
        shaft_rest = Vector((-0.22, 0.96, 0.13 - 0.03 * impact + 0.16 * unseat)).normalized()

        if p_rest < 0.001:
            shaft_dir = shaft_ready
        elif p_rest > 0.999:
            shaft_dir = shaft_rest
        else:
            base_s = lerp_v(shaft_ready, shaft_rest, p_rest)
            arc_w = 0.55 * (lift_arc + lower_arc)
            shaft_dir = (base_s * (1.0 - arc_w) + shaft_arc * arc_w).normalized()

        # Lock exact shaft_dir (+Z) when resting/lifting, while hand +Y follows forearm naturally!
        r_hand_ready = frame_from_axes(r_fore_dir, shaft_dir)
        r_hand_shoulder = frame_from_zy(shaft_dir, r_fore_dir)
        q_hand = r_hand_ready.to_quaternion().slerp(r_hand_shoulder.to_quaternion(), p_rest)
        r_hand_des = q_hand.to_matrix()
        r_fore_roll = -34.0 * (1.0 - p_rest) - 6.0 * p_rest
        r_fore_des = frame_from_axes(r_fore_dir, shaft_dir) @ Matrix.Rotation(math.radians(r_fore_roll), 3, "Y")

        set_bone_world_rot(arm, "mixamorig:RightArm", r_upper_des)
        bpy.context.view_layer.update()
        set_bone_world_rot(arm, "mixamorig:RightForeArm", r_fore_des)
        bpy.context.view_layer.update()
        set_bone_world_rot(arm, "mixamorig:RightHand", r_hand_des)
        bpy.context.view_layer.update()

        # --- 7. Fingers (approved clenched fist grip) ---
        for side in ("Left", "Right"):
            for finger in ("Index", "Middle", "Ring", "Pinky", "Thumb"):
                for seg in ("1", "2", "3"):
                    bn = f"mixamorig:{side}Hand{finger}{seg}"
                    set_bone_rel_rot(arm, bn, approved_fingers[bn])

        # Keyframe all animated bones
        hips_pb.keyframe_insert("location", frame=frame)
        for bn in animated_bones:
            pb[bn].keyframe_insert("rotation_quaternion", frame=frame)

    return action


def attach_prop(arm: Any, glb_path: str, bone_name: str, name: str) -> Any:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glb_path)
    added = [o for o in bpy.data.objects if o not in before]
    mesh_obj = next(o for o in added if o.type == "MESH")
    mesh_obj.name = name
    # Engine hold_item maps glTF item vertices directly into glTF hand bone space;
    # Blender's glTF importer rotated the prop +90 deg around X, so -90 deg X restores exact engine alignment.
    mesh_obj.parent = arm
    mesh_obj.parent_type = "BONE"
    mesh_obj.parent_bone = bone_name
    # Bone parenting in Blender puts origin at bone TAIL; shift back by -bone.length along bone Y to put at HEAD (joint origin)!
    bone_len = arm.data.bones[bone_name].length
    mesh_obj.matrix_parent_inverse = Matrix.Translation((0.0, -bone_len, 0.0))
    mesh_obj.location = (0.0, 0.0, 0.0)
    mesh_obj.rotation_mode = "XYZ"
    mesh_obj.rotation_euler = (-math.pi / 2.0, 0.0, 0.0)
    mesh_obj.scale = (1.0, 1.0, 1.0)
    return mesh_obj


def measure_animation(arm: Any, hero_mesh: Any, palitsa_obj: Any, shield_obj: Any) -> dict[str, Any]:
    pb = arm.pose.bones
    deps = bpy.context.evaluated_depsgraph_get()
    arm_w = arm.matrix_world

    # Sample key frames across the entire 9s cycle
    l_foot_ref = None
    r_foot_ref = None
    max_l_drift = 0.0
    max_r_drift = 0.0
    min_foot_z = 999.0
    max_foot_z = -999.0

    # Measure palitsa head/shaft clearance vs head & right shoulder during rest (t=2.8..6.3) and full cycle
    rest_shoulder_gaps = []
    min_head_gap = 999.0
    min_head_gap_t = 0.0
    min_chest_gap = 999.0
    min_chest_gap_t = 0.0
    min_shield_thigh_gap = 999.0
    min_shield_thigh_t = 0.0

    # Pre-sample palitsa mesh vertices (subsample for speed)
    p_verts_local = [v.co.copy() for i, v in enumerate(palitsa_obj.data.vertices) if i % 8 == 0]
    s_verts_local = [v.co.copy() for i, v in enumerate(shield_obj.data.vertices) if i % 12 == 0]

    for k in range(0, STEPS + 1, 5):
        frame = 1 + k
        t = k / FPS
        bpy.context.scene.frame_set(frame)
        bpy.context.view_layer.update()

        lf = (arm_w @ pb["mixamorig:LeftFoot"].matrix).translation.copy()
        rf = (arm_w @ pb["mixamorig:RightFoot"].matrix).translation.copy()
        if l_foot_ref is None:
            l_foot_ref, r_foot_ref = lf, rf
        max_l_drift = max(max_l_drift, (lf - l_foot_ref).length)
        max_r_drift = max(max_r_drift, (rf - r_foot_ref).length)

        em = hero_mesh.evaluated_get(deps)
        h_verts = [em.matrix_world @ v.co for i, v in enumerate(em.data.vertices) if i % 6 == 0]
        min_z = min(v.z for v in h_verts)
        min_foot_z = min(min_foot_z, min_z)
        max_foot_z = max(max_foot_z, min_z)

        pm = palitsa_obj.matrix_world
        p_world = [pm @ v for v in p_verts_local]
        sm = shield_obj.matrix_world
        s_world = [sm @ v for v in s_verts_local]

        head_pos = (arm_w @ pb["mixamorig:Head"].matrix).translation
        rsh_pos = (arm_w @ pb["mixamorig:RightArm"].matrix).translation
        # Head vertices: above neck
        head_vs = [v for v in h_verts if v.z > head_pos.z - 0.05]
        # Chest front/center vertices
        chest_vs = [v for v in h_verts if 1.05 < v.z < 1.44 and -0.14 < v.x < 0.14 and v.y < -0.02]
        # Right shoulder/trapezius top vertices
        rsh_vs = [v for v in h_verts if (rsh_pos.x - 0.08) < v.x < (rsh_pos.x + 0.13) and abs(v.y - rsh_pos.y) < 0.10 and v.z > rsh_pos.z + 0.02 and v.z < 1.54]
        # Left thigh/hip vertices
        lthigh_vs = [v for v in h_verts if 0.55 < v.z < 1.15 and v.x > 0.04]

        if head_vs:
            d_head = min((pv - hv).length for pv in p_world for hv in head_vs)
            if d_head < min_head_gap:
                min_head_gap = d_head
                min_head_gap_t = t
        if chest_vs:
            d_chest = min((pv - cv).length for pv in p_world for cv in chest_vs)
            if d_chest < min_chest_gap:
                min_chest_gap = d_chest
                min_chest_gap_t = t
        if rsh_vs and 2.8 <= t <= 6.3:
            # Signed vertical clearance directly over the shoulder top (y near rsh_pos.y)
            near_p = [pv for pv in p_world if (rsh_pos.x - 0.08) < pv.x < (rsh_pos.x + 0.10) and abs(pv.y - rsh_pos.y) < 0.05]
            if near_p:
                d_sh = min(pv.z for pv in near_p) - max(sv.z for sv in rsh_vs)
                rest_shoulder_gaps.append(d_sh)
        if lthigh_vs:
            d_sh_th = min((sv - tv).length for sv in s_world for tv in lthigh_vs)
            if d_sh_th < min_shield_thigh_gap:
                min_shield_thigh_gap = d_sh_th
                min_shield_thigh_t = t

    return {
        "max_left_foot_drift_m": round(max_l_drift, 5),
        "max_right_foot_drift_m": round(max_r_drift, 5),
        "mesh_bottom_z_range_m": [round(min_foot_z, 4), round(max_foot_z, 4)],
        "min_palitsa_head_gap_m": round(min_head_gap, 4),
        "min_palitsa_head_gap_t": round(min_head_gap_t, 2),
        "min_palitsa_chest_gap_m": round(min_chest_gap, 4),
        "min_palitsa_chest_gap_t": round(min_chest_gap_t, 2),
        "rest_palitsa_on_shoulder_dz_m": (
            [round(min(rest_shoulder_gaps), 4), round(max(rest_shoulder_gaps), 4)]
            if rest_shoulder_gaps
            else None
        ),
        "min_shield_thigh_gap_m": round(min_shield_thigh_gap, 4),
        "min_shield_thigh_gap_t": round(min_shield_thigh_t, 2),
    }


def render_previews(render_dir: str) -> None:
    os.makedirs(render_dir, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "TEXTURE"
    scene.render.resolution_x = 560
    scene.render.resolution_y = 560
    scene.render.image_settings.file_format = "PNG"

    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_obj = bpy.data.objects.new("PreviewCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    target = Vector((0.0, 0.0, 0.92))
    views = {
        "front": Vector((0.0, -3.1, 1.05)),
        "3q_right": Vector((-2.1, -2.3, 1.25)),
        "right": Vector((-3.0, -0.1, 1.15)),
        "game55": Vector((0.0, -2.2, 3.15)),
    }
    key_times = [0.0, 2.0, 3.0, 4.0, 5.5, 7.0]

    for t in key_times:
        frame = 1 + int(round(t * FPS))
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        for vname, pos in views.items():
            cam_obj.location = pos
            direction = target - pos
            cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
            out_path = os.path.join(render_dir, f"t{t:04.1f}_{vname}.png")
            scene.render.filepath = out_path
            bpy.ops.render.render(write_still=True)


def main() -> None:
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    render_dir = None
    if "--render" in args:
        idx = args.index("--render")
        if idx + 1 >= len(args):
            raise RuntimeError("после --render нужно указать папку")
        render_dir = args[idx + 1]

    with open(MOTIONS, "r", encoding="utf-8") as f:
        motions_data = json.load(f)

    clear_scene()
    bpy.ops.import_scene.gltf(filepath=GLB)
    arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    hero_mesh = next(o for o in bpy.context.scene.objects if o.type == "MESH" and o.parent == arm)

    approved_fingers = extract_approved_finger_locals(arm, motions_data)

    # Remove imported walk/run actions so ONLY «Покой» gets exported to OUT_CLIP_GLB
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)

    idle_action = build_idle(arm, approved_fingers)
    arm.animation_data.action = idle_action

    # Export ONLY the armature + hero mesh + «Покой» clip
    for o in bpy.context.scene.objects:
        o.select_set(o in (arm, hero_mesh))
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.gltf(
        filepath=OUT_CLIP_GLB,
        use_selection=True,
        export_format="GLB",
        export_yup=True,
        export_animations=True,
        export_animation_mode="ACTIONS",
        export_force_sampling=True,
        export_optimize_animation_size=False,
        export_skins=True,
        export_def_bones=False,
        export_tangents=True,
        export_image_format="AUTO",
    )

    # Now attach palitsa & shield for exact clearance measurements and visual previews
    palitsa_obj = attach_prop(arm, PALITSA_GLB, "mixamorig:RightHand", "Palitsa")
    shield_obj = attach_prop(arm, SHIELD_GLB, "mixamorig:LeftHand", "Shield")
    metrics = measure_animation(arm, hero_mesh, palitsa_obj, shield_obj)
    print("IDLE_METRICS " + json.dumps(metrics, ensure_ascii=False))

    if render_dir:
        render_previews(render_dir)
        print("RENDERED_TO", render_dir)


if __name__ == "__main__":
    main()
