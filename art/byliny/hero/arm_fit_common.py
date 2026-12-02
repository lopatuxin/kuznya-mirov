import json
import math
from typing import Any

import bpy
from mathutils import Matrix, Quaternion, Vector


def euler_xyz_degrees(quat: Quaternion) -> list[float]:
    m = quat.to_matrix()
    m20 = m[2][0]
    if abs(m20) > 0.99999:
        alpha = math.atan2(-m[1][2], m[1][1])
        beta = math.asin(-1.0 if m20 > 0.0 else 1.0)
        gamma = 0.0
    else:
        beta = math.asin(max(-1.0, min(1.0, -m20)))
        alpha = math.atan2(m[2][1], m[2][2])
        gamma = math.atan2(m[1][0], m[0][0])
    return [round(math.degrees(a), 2) for a in (alpha, beta, gamma)]


def quat_from_engine_euler(deg: list[float]) -> Quaternion:
    rx, ry, rz = [math.radians(a) for a in deg]
    return (
        Quaternion(Vector((0.0, 0.0, 1.0)), rz)
        @ Quaternion(Vector((0.0, 1.0, 0.0)), ry)
        @ Quaternion(Vector((1.0, 0.0, 0.0)), rx)
    )


def unwrap_euler(turn: list[float], prev: list[float]) -> list[float]:
    return [round(a + 360.0 * round((p - a) / 360.0), 2) for a, p in zip(turn, prev)]


def append_unwrapped(
    out_bones: dict[str, list[dict[str, Any]]], bone_name: str, phase: float, quat: Quaternion
) -> None:
    angles = euler_xyz_degrees(quat)
    if out_bones[bone_name]:
        angles = unwrap_euler(angles, out_bones[bone_name][-1]["turn"])
    out_bones[bone_name].append({"at": round(phase, 4), "turn": angles})


def frame_from_axes(y_dir: Vector, z_hint: Vector) -> Matrix:
    y = y_dir.normalized()
    x = y.cross(z_hint).normalized()
    z = x.cross(y).normalized()
    return Matrix((x, y, z)).transposed()


def frame_from_yx(y_dir: Vector, x_hint: Vector) -> Matrix:
    y = y_dir.normalized()
    z = x_hint.cross(y).normalized()
    x = y.cross(z).normalized()
    return Matrix((x, y, z)).transposed()


def sample_stride_norm(
    arm: Any, f0: float, dur: float, fwd_sign: float, keys: int
) -> tuple[list[float], float, float]:
    pb = arm.pose.bones
    leg_swings: list[float] = []
    for k in range(keys):
        frame = f0 + dur * (k / keys)
        bpy.context.scene.frame_set(int(math.floor(frame)), subframe=frame - math.floor(frame))
        bpy.context.view_layer.update()
        rhip = (arm.matrix_world @ pb["mixamorig:RightUpLeg"].matrix).translation
        rknee = (arm.matrix_world @ pb["mixamorig:RightLeg"].matrix).translation
        vec = rknee - rhip
        leg_swings.append(math.atan2(fwd_sign * vec.y, -vec.z))
    a1 = sum(s * math.cos(2.0 * math.pi * k / keys) for k, s in enumerate(leg_swings)) * (2.0 / keys)
    b1 = sum(s * math.sin(2.0 * math.pi * k / keys) for k, s in enumerate(leg_swings)) * (2.0 / keys)
    amp = max(1e-6, math.hypot(a1, b1))
    smooth = [
        (a1 * math.cos(2.0 * math.pi * k / keys) + b1 * math.sin(2.0 * math.pi * k / keys)) / amp
        for k in range(keys)
    ]
    return smooth, min(leg_swings), max(leg_swings)


def solve_arm_chain(
    pb: Any,
    arm_world: Matrix,
    shoulder_bn: str,
    arm_bn: str,
    fore_bn: str,
    hand_bn: str,
    upper_des: Matrix,
    fore_des: Matrix,
    hand_des: Matrix,
) -> list[tuple[str, Quaternion]]:
    sh_parent = (arm_world @ pb[shoulder_bn].matrix).to_3x3()
    arm_clip_rel = pb[shoulder_bn].matrix.to_3x3().inverted() @ pb[arm_bn].matrix.to_3x3()
    fore_clip_rel = pb[arm_bn].matrix.to_3x3().inverted() @ pb[fore_bn].matrix.to_3x3()
    hand_clip_rel = pb[fore_bn].matrix.to_3x3().inverted() @ pb[hand_bn].matrix.to_3x3()
    return [
        (arm_bn, ((sh_parent @ arm_clip_rel).inverted() @ upper_des).to_quaternion()),
        (fore_bn, ((upper_des @ fore_clip_rel).inverted() @ fore_des).to_quaternion()),
        (hand_bn, ((fore_des @ hand_clip_rel).inverted() @ hand_des).to_quaternion()),
    ]


def max_cyclic_euler_jump(marks: list[dict[str, Any]]) -> float:
    count = len(marks)
    if count < 2:
        return 0.0
    worst = 0.0
    for i in range(count):
        cur = marks[i]["turn"]
        nxt = marks[(i + 1) % count]["turn"]
        worst = max(worst, max(abs(a - b) for a, b in zip(cur, nxt)))
    return worst


def collapse_and_validate_loop(
    out_bones: dict[str, list[dict[str, Any]]],
    keep_keyed: set[str] | None = None,
) -> dict[str, Any]:
    loop_jumps: dict[str, float] = {}
    for bn, marks in out_bones.items():
        jump = max_cyclic_euler_jump(marks)
        if jump > 90.0:
            loop_jumps[bn] = round(jump, 1)
    if loop_jumps:
        raise RuntimeError(f"Разрыв углов Эйлера внутри или на стыке цикла: {json.dumps(loop_jumps)}")

    bones_json: dict[str, Any] = {}
    pinned = keep_keyed or set()
    for bname, marks in out_bones.items():
        turns = [m["turn"] for m in marks]
        spread = max(max(t[ax] for t in turns) - min(t[ax] for t in turns) for ax in range(3))
        if spread < 0.8 and bname not in pinned:
            bones_json[bname] = [round(sum(t[ax] for t in turns) / len(turns), 2) for ax in range(3)]
        else:
            bones_json[bname] = marks
    return bones_json


def _is_flat_collection(values: list[Any]) -> bool:
    return all(
        not isinstance(item, dict)
        and not (isinstance(item, list) and any(isinstance(p, (dict, list)) for p in item))
        for item in values
    )


def format_motions_json(value: Any, indent: str = "") -> str:
    if isinstance(value, list):
        if not value:
            return "[]"
        if _is_flat_collection(value) and len(indent) >= 4:
            inline = "[" + ", ".join(json.dumps(item, ensure_ascii=False) for item in value) + "]"
            if len(inline) <= 100:
                return inline
        inner = indent + "  "
        items = [inner + format_motions_json(item, inner) for item in value]
        return "[\n" + ",\n".join(items) + "\n" + indent + "]"
    if isinstance(value, dict):
        if not value:
            return "{}"
        if _is_flat_collection(list(value.values())) and len(indent) >= 4:
            inline = (
                "{ "
                + ", ".join(
                    f"{json.dumps(k, ensure_ascii=False)}: {format_motions_json(v, indent + '  ')}"
                    for k, v in value.items()
                )
                + " }"
            )
            if len(inline) <= 100:
                return inline
        inner = indent + "  "
        items = [
            f"{inner}{json.dumps(k, ensure_ascii=False)}: {format_motions_json(v, inner)}"
            for k, v in value.items()
        ]
        return "{\n" + ",\n".join(items) + "\n" + indent + "}"
    return json.dumps(value, ensure_ascii=False)
