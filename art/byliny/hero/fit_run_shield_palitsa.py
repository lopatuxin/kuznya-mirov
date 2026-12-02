r"""Compute natural warrior run arm poses (teardrop shield in left hand, oak palitsa in right hand)
for `бег_нового_героя` on `games/byliny/models/dobrynya_base.glb` and write to `games/byliny/motions.json`.

Preserves the exact clenched-fist finger grip approved on `ходьба_нового_героя` by transferring each
finger's hand-local orientation from the walk clip + walk turns onto the run clip.

Run:
  "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python art/byliny/hero/fit_run_shield_palitsa.py
"""
import json
import math
import os
import sys
from typing import Any

import bpy
from mathutils import Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from arm_fit_common import (  # noqa: E402
    append_unwrapped,
    collapse_and_validate_loop,
    format_motions_json,
    frame_from_axes,
    frame_from_yx,
    quat_from_engine_euler,
    sample_stride_norm,
    solve_arm_chain,
)

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(SCRIPT_DIR)))
GLB = os.path.join(ROOT, "games", "byliny", "models", "dobrynya_base.glb")
MOTIONS = os.path.join(ROOT, "games", "byliny", "motions.json")
WALK_MOTION = "ходьба_нового_героя"
MOTION_NAME = "бег_нового_героя"
REF_CYCLE = 0.72
KEYS = 28


def first_turn_of(raw: Any, bone_name: str) -> list[float]:
    if isinstance(raw, list) and len(raw) == 3 and all(isinstance(x, (int, float)) for x in raw):
        return [float(x) for x in raw]
    if isinstance(raw, list) and raw and isinstance(raw[0], dict) and "turn" in raw[0]:
        return [float(x) for x in raw[0]["turn"]]
    raise RuntimeError(f"Отсутствует корректная поправка кости {bone_name} в {WALK_MOTION}")


def extract_approved_finger_locals(arm: Any, motions_data: dict[str, Any]) -> dict[str, Matrix]:
    walk_bones = motions_data.get(WALK_MOTION, {}).get("bones", {})
    walk_act = bpy.data.actions.get("Ходьба")
    if walk_act is None or not walk_bones:
        raise RuntimeError(f"Не удалось прочитать позы пальцев из {WALK_MOTION}")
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


def main() -> None:
    with open(MOTIONS, "r", encoding="utf-8", newline="") as f:
        text = f.read()
    crlf = "\r\n" in text
    motions_data = json.loads(text)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 30
    bpy.ops.import_scene.gltf(filepath=GLB)
    arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    pb = arm.pose.bones

    approved_fingers = extract_approved_finger_locals(arm, motions_data)

    action = bpy.data.actions["Бег"]
    arm.animation_data.action = action
    f0, f1 = action.frame_range
    dur = f1 - f0

    bpy.context.scene.frame_set(int(round(f0)))
    bpy.context.view_layer.update()
    lfoot = (arm.matrix_world @ pb["mixamorig:LeftFoot"].matrix).translation
    ltoe = (arm.matrix_world @ pb["mixamorig:LeftToeBase"].matrix).translation
    fwd_sign = 1.0 if (ltoe.y - lfoot.y) > 0 else -1.0
    lsh = (arm.matrix_world @ pb["mixamorig:LeftArm"].matrix).translation
    left_sign = 1.0 if lsh.x > 0 else -1.0
    right_sign = -left_sign

    stride_norm, s_min, s_max = sample_stride_norm(arm, f0, dur, fwd_sign, KEYS)

    out_bones: dict[str, list[dict[str, Any]]] = {
        bn: []
        for bn in (
            "mixamorig:LeftArm",
            "mixamorig:LeftForeArm",
            "mixamorig:LeftHand",
            "mixamorig:RightArm",
            "mixamorig:RightForeArm",
            "mixamorig:RightHand",
        )
    }
    for side in ("Left", "Right"):
        for finger in ("Index", "Middle", "Ring", "Pinky", "Thumb"):
            for seg in ("1", "2", "3"):
                out_bones[f"mixamorig:{side}Hand{finger}{seg}"] = []

    up_w = Vector((0.0, 0.0, 1.0))
    fwd_w = Vector((0.0, fwd_sign, 0.0))
    left_w = Vector((left_sign, 0.0, 0.0))
    right_w = Vector((right_sign, 0.0, 0.0))

    for k in range(KEYS):
        phase = k / KEYS
        frame = f0 + dur * phase
        bpy.context.scene.frame_set(int(math.floor(frame)), subframe=frame - math.floor(frame))
        bpy.context.view_layer.update()
        sn = stride_norm[k]
        bounce = -math.cos(4.0 * math.pi * (phase - 0.19))

        l_upper_dir = (-up_w * 0.85 + left_w * 0.38 + fwd_w * (0.28 + 0.10 * sn)).normalized()
        l_upper_des = frame_from_yx(l_upper_dir, fwd_w * 0.84 - left_w * 0.46)
        l_fore_dir = (fwd_w * 0.89 - left_w * 0.31 + up_w * (0.17 + 0.05 * sn + 0.02 * bounce)).normalized()
        l_z_hint = (up_w + left_w * 0.12 + fwd_w * 0.06).normalized()
        l_fore_des = frame_from_axes(l_fore_dir, l_z_hint)
        l_hand_des = frame_from_axes(l_fore_dir, l_z_hint)
        for bn, qturn in solve_arm_chain(
            pb, arm.matrix_world,
            "mixamorig:LeftShoulder", "mixamorig:LeftArm", "mixamorig:LeftForeArm", "mixamorig:LeftHand",
            l_upper_des, l_fore_des, l_hand_des,
        ):
            append_unwrapped(out_bones, bn, phase, qturn)

        r_upper_dir = (-up_w * 0.87 + right_w * 0.36 + fwd_w * (-0.08 - 0.24 * sn)).normalized()
        r_upper_des = frame_from_yx(r_upper_dir, fwd_w * 0.94 + right_w * 0.28)
        flex_deg = 72.0 - 8.0 * sn
        r_bend_plane_fwd = (fwd_w * 0.95 + right_w * 0.24).normalized()
        r_elbow_axis = r_upper_dir.cross(r_bend_plane_fwd).normalized()
        r_fore_dir = (Matrix.Rotation(math.radians(flex_deg), 3, r_elbow_axis) @ r_upper_dir).normalized()
        r_thumb_hint = (up_w * 0.68 + fwd_w * (0.64 - 0.10 * sn) + right_w * 0.28).normalized()
        r_hand_des = frame_from_axes(r_fore_dir, r_thumb_hint)
        r_fore_des = r_hand_des @ Matrix.Rotation(math.radians(-36.0), 3, "Y")
        for bn, qturn in solve_arm_chain(
            pb, arm.matrix_world,
            "mixamorig:RightShoulder", "mixamorig:RightArm", "mixamorig:RightForeArm", "mixamorig:RightHand",
            r_upper_des, r_fore_des, r_hand_des,
        ):
            append_unwrapped(out_bones, bn, phase, qturn)

        for side in ("Left", "Right"):
            for finger in ("Index", "Middle", "Ring", "Pinky", "Thumb"):
                for seg in ("1", "2", "3"):
                    bn = f"mixamorig:{side}Hand{finger}{seg}"
                    parent_bn = pb[bn].parent.name
                    clip_rel = pb[parent_bn].matrix.to_3x3().inverted() @ pb[bn].matrix.to_3x3()
                    append_unwrapped(out_bones, bn, phase, (clip_rel.inverted() @ approved_fingers[bn]).to_quaternion())

    bones_json = collapse_and_validate_loop(out_bones)
    speed = round((dur / 30.0) / REF_CYCLE, 3)
    motions_data[MOTION_NAME] = {
        "model": "hero_base",
        "clip": "Бег",
        "hold": ["palitsa", "shield_teardrop"],
        "loop": True,
        "speed": speed,
        "bones": bones_json,
    }

    out_text = format_motions_json(motions_data) + "\n"
    if crlf:
        out_text = out_text.replace("\n", "\r\n")
    with open(MOTIONS, "w", encoding="utf-8", newline="") as f:
        f.write(out_text)

    print(
        "FIT_RUN_SHIELD_PALITSA_OK "
        + json.dumps(
            {
                "motion": MOTION_NAME,
                "speed": speed,
                "bones": len(bones_json),
                "stride_range_deg": [round(math.degrees(s_min), 1), round(math.degrees(s_max), 1)],
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
