"""Подгоняет мах руками клипа «Бег» под размеченный видео-референс jog-бега.

Референс: art/byliny/animations/hero-run/reference.json (бегун у Аракавы, вид сбоку).
Замер: локоть согнут ~85-100° весь цикл, мах ±20-25° в противофазе одноимённой ноге,
кисть в переднем махе у пояса-низа груди, в заднем у бедра, цикл ~0.8 с. Разрешение
субъекта ~240 px — углы качественные, ±5°; темп цикла ±0.1 с.
Руки приведены к висячему положению тем же расчётом, что в ходьбе: развал от полуширины
корпуса в позе клипа (0.95-1.45 м) с запасом 3 см, 10-16°: согнутое предплечье уходит
наружу ровно на этот угол; сторона — из знака X rest-плеча
(имена Left/Right у Tripo-рига зеркальны относительно вида). Ладони к бёдрам доворотом
вокруг оси руки на ±90° плюс кадр кисти. Пальцы — расслабленная чашечка: явный сгиб от прямой кисти
покоя вокруг оси сгиба пальцев (FINGER_FLEX); доля кулака клипа гнула их у этой модели вбок.

Поправки считаются в локальных осях костей движок-совместимо: движок right-умножает
euler XYZ (градусы) на локальный поворот клипа, а канал GLB хранит rest_local * basis,
поэтому поправка = base^-1 * rest_local^-1 * desired_local.
Желаемый поворот задаётся в мировых осях: rest-направление кости доводится кратчайшим
поворотом до висячего, мах вокруг мировой X (сагиттальная плоскость, герой смотрит в -Y).
Сгиб локтя 85° + 10° при махе вперёд: в переднем махе предплечье уходит выше горизонтали
и кисть поднимается к груди, в заднем опускается к бедру — как в референсе.

Запуск:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup --python art/byliny/hero/fit_run_arms.py
"""

import bpy
import json
import math
import os
from mathutils import Matrix, Quaternion, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
GLB = os.path.join(ROOT, "games", "byliny", "models", "dobrynya.glb")
MOTIONS = os.path.join(ROOT, "games", "byliny", "motions.json")

AMP = 24.0
FLEX_BASE = 85.0
FLEX_FWD = 10.0
REF_CYCLE = 0.72  # круг бега из run_from_data.mjs (ноги по измерениям бега), с
KEYS = 8
SAMPLES = 32
HANG_ABD_MIN = 10.0
HANG_ABD_MAX = 16.0  # согнутое предплечье уходит наружу ровно на угол отведения плеча
TORSO_CLEARANCE = 0.03
# Расслабленная кисть бегуна: сгиб каждого сустава от прямой кисти покоя вокруг оси сгиба пальцев, градусы
# (основание, средний, кончик). Кулак клипа и его половина у этой модели гнут пальцы вбок, а не к ладони.
FINGER_FLEX = {"Index": (25, 40, 20), "Middle": (30, 45, 25), "Ring": (35, 50, 25), "Pinky": (40, 50, 25),
               "Thumb": (10, 15, 15)}
FINGERS = ("Index", "Middle", "Ring", "Pinky", "Thumb")

SIDES = ("Left", "Right")
ARM_BONES = {
    "shoulder": "{}Arm",
    "elbow": "{}ForeArm",
    "wrist": "{}Hand",
}
LEG_BONES = {"hip": "{}UpLeg", "knee": "{}Leg"}


def swing(matrix_hip, matrix_knee):
    v = matrix_knee.translation - matrix_hip.translation
    return math.degrees(math.atan2(-v.y, -v.z))


def rot_x(radians, axis):
    return Matrix.Rotation(radians, 4, axis).to_quaternion()


def palm_frame(fore, palm, palm_local):
    """Поворот кисти, ставящий ось Y вдоль предплечья, а нормаль ладони — к бедру."""
    up = Vector((0, 1, 0))
    src = Matrix((up, palm_local, up.cross(palm_local))).transposed()
    dst = Matrix((fore, palm, fore.cross(palm))).transposed()
    return (dst @ src.inverted()).to_quaternion()


def euler_xyz_degrees(quat):
    m = quat.to_matrix()
    beta = math.asin(max(-1.0, min(1.0, -m[2][0])))
    alpha = math.atan2(m[2][1], m[2][2])
    gamma = math.atan2(m[1][0], m[0][0])
    return [round(math.degrees(a), 2) for a in (alpha, beta, gamma)]


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 30
    bpy.ops.import_scene.gltf(filepath=GLB)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    arm.animation_data.action = bpy.data.actions["Бег"]
    action = arm.animation_data.action
    end = action.frame_range[1]

    bones = {}
    for side in SIDES:
        for role, pattern in ARM_BONES.items():
            bones[(side, role)] = arm.pose.bones["mixamorig:" + pattern.format(side)]
        for role, pattern in LEG_BONES.items():
            bones[(side, role)] = arm.pose.bones["mixamorig:" + pattern.format(side)]

    rest_local = {
        key: (pb.parent.bone.matrix_local.inverted() @ pb.bone.matrix_local).to_quaternion()
        for key, pb in bones.items()
        if key[1] not in ("hip", "knee")
    }
    mesh = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    world = mesh.matrix_world
    bpy.context.scene.frame_set(int(action.frame_range[0]))
    depsgraph = bpy.context.evaluated_depsgraph_get()
    posed = mesh.evaluated_get(depsgraph)
    posed_mesh = posed.to_mesh()
    torso_half = max(
        abs((world @ v.co).x)
        for v in posed_mesh.vertices
        if 0.95 <= (world @ v.co).z <= 1.45
    )
    posed.to_mesh_clear()
    side_sign = {
        side: (1.0 if bones[(side, "shoulder")].bone.matrix_local.translation.x >= 0 else -1.0)
        for side in SIDES
    }
    shoulder_x = min(
        abs(bones[(side, "shoulder")].bone.matrix_local.translation.x) for side in SIDES
    )
    elbow_len = (
        bones[("Left", "elbow")].bone.matrix_local.translation
        - bones[("Left", "shoulder")].bone.matrix_local.translation
    ).length
    need = (torso_half + TORSO_CLEARANCE - shoulder_x) / elbow_len
    hang_abd = math.degrees(
        math.asin(min(max(need, math.sin(math.radians(HANG_ABD_MIN))), math.sin(math.radians(HANG_ABD_MAX))))
    )
    hang = {
        side: Vector(
            (side_sign[side] * math.sin(math.radians(hang_abd)), 0, -math.cos(math.radians(hang_abd)))
        )
        for side in SIDES
    }
    twist_q = {
        side: Quaternion(Vector((0, 1, 0)), math.radians(90.0 * side_sign[side])) for side in SIDES
    }
    align = {}
    for key, pb in bones.items():
        if key[1] in ("hip", "knee"):
            continue
        rest_dir = pb.bone.matrix_local.to_quaternion() @ Vector((0, 1, 0))
        align[key] = rest_dir.rotation_difference(hang[key[0]])

    leg_angles = {side: [] for side in SIDES}
    base = {}
    rest = {}
    parent_world = {}
    for i in range(SAMPLES):
        phase = i / SAMPLES
        frame = action.frame_range[0] + phase * (end - action.frame_range[0])
        bpy.context.scene.frame_set(int(frame), subframe=frame - int(frame))
        for side in SIDES:
            leg_angles[side].append(
                swing(bones[(side, "hip")].matrix, bones[(side, "knee")].matrix)
            )
        for key, pb in bones.items():
            if key[1] in ("hip", "knee"):
                continue
            base[(phase, key)] = pb.rotation_quaternion.copy()
            rest[key] = pb.bone.matrix_local.to_quaternion()
            parent_world[(phase, key)] = pb.parent.matrix.to_quaternion()

    amp_leg = {
        side: max(abs(a) for a in leg_angles[side]) for side in SIDES
    }

    leg_phase = {}
    for side in SIDES:
        re = sum(a * math.cos(2 * math.pi * i / SAMPLES) for i, a in enumerate(leg_angles[side]))
        im = -sum(a * math.sin(2 * math.pi * i / SAMPLES) for i, a in enumerate(leg_angles[side]))
        leg_phase[side] = math.atan2(im, re)

    def desired(phase, side):
        theta = -AMP * math.cos(2 * math.pi * phase + leg_phase[side])
        flex = FLEX_BASE + FLEX_FWD * max(0.0, theta / AMP)
        return theta, flex

    turns = {}
    report = {}
    report_palm = {}
    for side in SIDES:
        for role in ("shoulder", "elbow", "wrist"):
            marks = []
            for k in range(KEYS):
                phase = k / KEYS
                theta, flex = desired(phase, side)
                key = (side, role)
                pb = bones[key]
                sh = (side, "shoulder")
                el = (side, "elbow")
                dw_sh = rot_x(math.radians(-theta), "X") @ align[sh] @ rest[sh] @ twist_q[side]
                dw_el = rot_x(math.radians(-theta - flex), "X") @ align[el] @ rest[el] @ twist_q[side]
                if role == "shoulder":
                    dw = dw_sh
                    dl = parent_world[(phase, key)].inverted() @ dw
                elif role == "elbow":
                    dw = dw_el
                    dl = dw_sh.inverted() @ dw
                else:
                    palm_local = rest[key].inverted() @ Vector((0, -1, 0))
                    fore = dw_el @ Vector((0, 1, 0))
                    medial = Vector((-side_sign[side], 0, 0))
                    palm = (medial - fore * medial.dot(fore)).normalized()
                    dw = palm_frame(fore, palm, palm_local)
                    dl = dw_el.inverted() @ dw
                    if k == 0:
                        report_palm[side] = [round(v, 2) for v in (dw @ palm_local)]
                corr = base[(phase, key)].inverted() @ rest_local[key].inverted() @ dl
                turn = euler_xyz_degrees(corr)
                if marks:
                    # Движок ведёт каждый угол между ключами отдельно: скачок через ±180° он прошёл бы
                    # полным оборотом, поэтому угол берётся ближайшим к прошлому ключу.
                    turn = [round(a + 360.0 * round((p - a) / 360.0), 2) for a, p in zip(turn, marks[-1]["turn"])]
                marks.append({"at": round(phase, 4), "turn": turn})
            turns["mixamorig:" + ARM_BONES[role].format(side)] = marks
        thetas = [desired(k / KEYS, side)[0] for k in range(KEYS)]
        report[side] = {
            "leg_amplitude_deg": round(amp_leg[side], 1),
            "leg_phase_deg": round(math.degrees(leg_phase[side]), 1),
            "leg_swing_deg": [round(a, 1) for a in leg_angles[side]],
            "arm_swing_deg": [round(t, 1) for t in thetas],
            "palm_dir_phase0": report_palm.get(side),
        }

    bpy.context.scene.frame_set(int(action.frame_range[0]))
    for side in SIDES:
        head = lambda n: arm.data.bones["mixamorig:%sHand%s" % (side, n)].head_local
        hand = arm.data.bones["mixamorig:%sHand" % side].head_local
        across = (head("Index1") - head("Pinky1")).normalized()
        along = (head("Middle1") - hand).normalized()
        palm_n = along.cross(across).normalized()
        if palm_n.dot(head("Thumb3") - hand) < 0:
            palm_n = -palm_n
        thumb_dir = (head("Thumb2") - head("Thumb1")).normalized()
        for finger in FINGERS:
            hinge_w = across if finger != "Thumb" else thumb_dir.cross(palm_n).normalized()
            for joint, flex in zip((1, 2, 3), FINGER_FLEX[finger]):
                name = "mixamorig:%sHand%s%d" % (side, finger, joint)
                bone = arm.data.bones[name]
                rest_m = bone.matrix_local.to_3x3().normalized()
                hinge = (rest_m.inverted() @ hinge_w).normalized()
                bend = Quaternion(hinge, math.radians(flex))
                tip = rest_m @ (bend @ Vector((0, 1, 0)))
                if tip.dot(palm_n) < (rest_m @ Vector((0, 1, 0))).dot(palm_n):
                    bend = Quaternion(hinge, -math.radians(flex))
                corr = arm.pose.bones[name].rotation_quaternion.inverted() @ bend
                turns[name] = euler_xyz_degrees(corr)

    with open(MOTIONS, encoding="utf-8") as f:
        motions = json.load(f)
    entry = motions.setdefault("бег_героя", {"model": "hero", "clip": "Бег", "loop": True})
    entry["speed"] = round((end - action.frame_range[0]) / 30.0 / REF_CYCLE, 3)
    entry["bones"] = turns
    with open(MOTIONS, "w", encoding="utf-8") as f:
        json.dump(motions, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(
        "FIT_JSON "
        + json.dumps(
            {
                "speed": entry["speed"],
                "clip_frames": end,
                "hang_abd_deg": round(hang_abd, 1),
                "torso_half_m": round(torso_half, 3),
                "side_sign": side_sign,
                "twist_deg": {side: 90.0 * side_sign[side] for side in SIDES},
                "finger_flex_deg": FINGER_FLEX,
                "sides": report,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()