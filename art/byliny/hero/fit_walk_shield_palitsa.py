r"""Compute natural warrior walk arm poses (teardrop shield in left hand, oak palitsa in right hand)
for `ходьба_нового_героя` on `games/byliny/models/dobrynya_base.glb` and write to `games/byliny/motions.json`.

Run:
  "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python art/byliny/hero/fit_walk_shield_palitsa.py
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
    sample_stride_norm,
    solve_arm_chain,
)

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(SCRIPT_DIR)))
GLB = os.path.join(ROOT, "games", "byliny", "models", "dobrynya_base.glb")
MOTIONS = os.path.join(ROOT, "games", "byliny", "motions.json")
MOTION_NAME = "ходьба_нового_героя"
KEYS = 32
ARM_BONES = (
    "mixamorig:LeftArm",
    "mixamorig:LeftForeArm",
    "mixamorig:LeftHand",
    "mixamorig:RightArm",
    "mixamorig:RightForeArm",
    "mixamorig:RightHand",
)
FINGER_SPECS = {
    "Index": (58.0, 128.0, 174.0),
    "Middle": (62.0, 132.0, 180.0),
    "Ring": (64.0, 136.0, 184.0),
    "Pinky": (66.0, 138.0, 186.0),
}
THUMB_SPECS = ((14.0, -24.0), (20.0, -48.0), (12.0, -70.0))


def _missing_finger_bones(existing_bones: dict[str, Any]) -> list[str]:
    missing: list[str] = []
    for side in ("Left", "Right"):
        for finger in ("Index", "Middle", "Ring", "Pinky", "Thumb"):
            for seg in ("1", "2", "3"):
                bn = f"mixamorig:{side}Hand{finger}{seg}"
                if bn not in existing_bones:
                    missing.append(bn)
    return missing


def _rest_in_hand_map(arm: Any) -> dict[str, Matrix]:
    rest_bones = arm.data.bones
    rest_in_hand: dict[str, Matrix] = {}
    for side in ("Left", "Right"):
        hand_rest = (arm.matrix_world @ rest_bones[f"mixamorig:{side}Hand"].matrix_local).to_3x3()
        hand_rest_inv = hand_rest.inverted()
        for finger in ("Index", "Middle", "Ring", "Pinky", "Thumb"):
            for seg in ("1", "2", "3"):
                bn = f"mixamorig:{side}Hand{finger}{seg}"
                b_rest = (arm.matrix_world @ rest_bones[bn].matrix_local).to_3x3()
                rest_in_hand[bn] = hand_rest_inv @ b_rest
    return rest_in_hand


def _append_fallback_fingers(
    pb: Any,
    rest_in_hand: dict[str, Matrix],
    out_bones: dict[str, list[dict[str, Any]]],
    phase: float,
) -> None:
    for side in ("Left", "Right"):
        sign = 1.0 if side == "Right" else -1.0
        hand_bn = f"mixamorig:{side}Hand"
        for finger, curls in FINGER_SPECS.items():
            parent_bn = hand_bn
            parent_des = Matrix.Identity(3)
            for idx, curl_deg in enumerate(curls, start=1):
                bn = f"mixamorig:{side}Hand{finger}{idx}"
                clip_rel = pb[parent_bn].matrix.to_3x3().inverted() @ pb[bn].matrix.to_3x3()
                des_in_hand = Matrix.Rotation(sign * math.radians(curl_deg), 3, "Z") @ rest_in_hand[bn]
                turn = ((parent_des @ clip_rel).inverted() @ des_in_hand).to_quaternion()
                if bn in out_bones:
                    append_unwrapped(out_bones, bn, phase, turn)
                parent_bn = bn
                parent_des = des_in_hand

        parent_bn = hand_bn
        parent_des = Matrix.Identity(3)
        for idx, (rz_deg, rx_deg) in enumerate(THUMB_SPECS, start=1):
            bn = f"mixamorig:{side}HandThumb{idx}"
            clip_rel = pb[parent_bn].matrix.to_3x3().inverted() @ pb[bn].matrix.to_3x3()
            rot_thumb = (
                Matrix.Rotation(math.radians(rx_deg), 3, "X")
                @ Matrix.Rotation(sign * math.radians(rz_deg), 3, "Z")
            )
            des_in_hand = rot_thumb @ rest_in_hand[bn]
            turn = ((parent_des @ clip_rel).inverted() @ des_in_hand).to_quaternion()
            if bn in out_bones:
                append_unwrapped(out_bones, bn, phase, turn)
            parent_bn = bn
            parent_des = des_in_hand


def main() -> None:
    with open(MOTIONS, "r", encoding="utf-8", newline="") as f:
        text = f.read()
    crlf = "\r\n" in text
    data = json.loads(text)
    entry = data[MOTION_NAME]
    bones = entry.setdefault("bones", {})
    missing_fingers = _missing_finger_bones(bones)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 30
    bpy.ops.import_scene.gltf(filepath=GLB)
    arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    action = next(a for a in bpy.data.actions if "Ходьба" in a.name or a == arm.animation_data.action)
    arm.animation_data.action = action
    f0, f1 = action.frame_range
    dur = f1 - f0

    bpy.context.scene.frame_set(int(round(f0)))
    bpy.context.view_layer.update()
    pb = arm.pose.bones
    lfoot = (arm.matrix_world @ pb["mixamorig:LeftFoot"].matrix).translation
    ltoe = (arm.matrix_world @ pb["mixamorig:LeftToeBase"].matrix).translation
    fwd_sign = 1.0 if (ltoe.y - lfoot.y) > 0 else -1.0
    lsh = (arm.matrix_world @ pb["mixamorig:LeftArm"].matrix).translation
    left_sign = 1.0 if lsh.x > 0 else -1.0
    right_sign = -left_sign

    stride_norm, _, _ = sample_stride_norm(arm, f0, dur, fwd_sign, KEYS)
    out_bones: dict[str, list[dict[str, Any]]] = {bn: [] for bn in (*ARM_BONES, *missing_fingers)}
    rest_in_hand = _rest_in_hand_map(arm) if missing_fingers else {}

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

        l_upper_dir = (-up_w * 0.92 + left_w * 0.34 + fwd_w * (0.14 + 0.06 * sn)).normalized()
        l_upper_des = frame_from_yx(l_upper_dir, fwd_w * 0.88 - left_w * 0.42)
        l_fore_dir = (fwd_w * 0.94 - left_w * 0.25 + up_w * (-0.02 + 0.03 * sn)).normalized()
        l_fore_des = frame_from_axes(l_fore_dir, up_w + left_w * 0.08)
        l_hand_des = frame_from_axes(l_fore_dir, up_w + left_w * 0.08)
        for bn, qturn in solve_arm_chain(
            pb, arm.matrix_world,
            "mixamorig:LeftShoulder", "mixamorig:LeftArm", "mixamorig:LeftForeArm", "mixamorig:LeftHand",
            l_upper_des, l_fore_des, l_hand_des,
        ):
            append_unwrapped(out_bones, bn, phase, qturn)

        r_upper_dir = (-up_w * 0.92 + right_w * 0.30 + fwd_w * (0.04 - 0.14 * sn)).normalized()
        r_upper_des = frame_from_yx(r_upper_dir, fwd_w * 0.96 + right_w * 0.22)
        r_fore_dir = (fwd_w * (0.68 - 0.12 * sn) - up_w * (0.66 + 0.08 * sn) + right_w * 0.22).normalized()
        r_thumb_hint = (fwd_w * 0.65 + up_w * 0.74 + right_w * 0.16).normalized()
        r_hand_des = frame_from_axes(r_fore_dir, r_thumb_hint)
        r_fore_des = r_hand_des @ Matrix.Rotation(math.radians(-36.0), 3, "Y")
        for bn, qturn in solve_arm_chain(
            pb, arm.matrix_world,
            "mixamorig:RightShoulder", "mixamorig:RightArm", "mixamorig:RightForeArm", "mixamorig:RightHand",
            r_upper_des, r_fore_des, r_hand_des,
        ):
            append_unwrapped(out_bones, bn, phase, qturn)

        if missing_fingers:
            _append_fallback_fingers(pb, rest_in_hand, out_bones, phase)

    bones.update(collapse_and_validate_loop(out_bones, keep_keyed=set(ARM_BONES)))
    out_text = format_motions_json(data) + "\n"
    if crlf:
        out_text = out_text.replace("\n", "\r\n")
    with open(MOTIONS, "w", encoding="utf-8", newline="") as f:
        f.write(out_text)
    print("UPDATED", MOTION_NAME, "bones:", len(out_bones))


if __name__ == "__main__":
    main()
