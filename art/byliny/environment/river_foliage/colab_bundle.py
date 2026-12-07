# Pack all 12 prepared Byliny river foliage Colab jobs into one zip for Google Drive upload,
# and unpack the baked PNG maps + `bake_result.json` returned from Colab back into `work/mat/r1/`.
#
# Usage:
#   python art/byliny/environment/river_foliage/colab_bundle.py pack
#   python art/byliny/environment/river_foliage/colab_bundle.py unpack <path-to-baked-zip>

import json
import os
import sys
import zipfile

ROOT = r"c:\projects\kuznya-mirov\art\byliny\environment\river_foliage"
BAKE_SCRIPT = r"c:\projects\kuznya-mirov\art\byliny\_lib\colab_foliage_bake.py"
OUT_ZIP = os.path.join(ROOT, "byliny_river_foliage_colab.zip")

ALL_IDS = [
    "river_willow_bush_01",
    "bush_rowan_01",
    "bush_autumn_01",
    "river_cattails_01",
    "river_sedge_01",
    "river_fern_cluster_01",
    "grass_tuft_autumn",
    "weed_clump_tall",
    "river_lily_pads_01",
    "river_understory_grass_01",
    "river_understory_clover_01",
    "river_understory_shore_01",
]


def cmd_pack(ids, out_zip):
    missing = []
    files = [(BAKE_SCRIPT, "colab_foliage_bake.py")]
    manifest = []
    for aid in ids:
        r1 = os.path.join(ROOT, aid, "work", "mat", "r1")
        jp = os.path.join(r1, "colab_bake_job.json")
        if not os.path.exists(jp):
            missing.append(f"{aid}: missing colab_bake_job.json")
            continue
        job = json.load(open(jp, encoding="utf-8"))
        bp = os.path.join(r1, job["blend"])
        if not os.path.exists(bp):
            missing.append(f"{aid}: missing {job['blend']}")
            continue
        files.append((jp, f"jobs/{aid}/colab_bake_job.json"))
        files.append((bp, f"jobs/{aid}/{job['blend']}"))
        manifest.append({"asset_id": aid, "blend": job["blend"]})

    if missing:
        raise RuntimeError("Cannot pack Colab bundle; missing prepared files:\n  " + "\n  ".join(missing))

    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.writestr("manifest.json", json.dumps(manifest, indent=2))
        for src, arc in files:
            zf.write(src, arc)

    mb = os.path.getsize(out_zip) / (1024 * 1024)
    print(f"PACKED {out_zip} ({mb:.2f} MB, {len(manifest)} jobs)")


def cmd_unpack(zip_path, expected_ids):
    if not os.path.exists(zip_path):
        raise FileNotFoundError(zip_path)
    extracted = {}
    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            parts = info.filename.replace("\\", "/").strip("/").split("/")
            if parts and parts[0] in ("out", "baked"):
                parts = parts[1:]
            if len(parts) < 2:
                continue
            aid, fname = parts[0], parts[-1]
            if aid not in ALL_IDS:
                continue
            dst_dir = os.path.join(ROOT, aid, "work", "mat", "r1")
            os.makedirs(dst_dir, exist_ok=True)
            dst = os.path.join(dst_dir, fname)
            with zf.open(info, "r") as src_f, open(dst, "wb") as dst_f:
                dst_f.write(src_f.read())
            extracted.setdefault(aid, []).append(fname)

    print("UNPACKED:", json.dumps({k: sorted(v) for k, v in sorted(extracted.items())}, indent=2))
    missing = [a for a in expected_ids if a not in extracted]
    if missing:
        raise RuntimeError(f"Missing assets in baked zip: {missing}")


if __name__ == "__main__":
    args = sys.argv[1:]
    ids = ALL_IDS
    out_zip = OUT_ZIP
    pos = []
    i = 0
    while i < len(args):
        if args[i] == "--ids" and i + 1 < len(args):
            ids = [s.strip() for s in args[i + 1].split(",") if s.strip()]
            i += 2
        elif args[i] == "--out" and i + 1 < len(args):
            out_zip = args[i + 1]
            i += 2
        else:
            pos.append(args[i])
            i += 1
    if not pos or pos[0] not in ("pack", "unpack"):
        print("Usage: colab_bundle.py pack [--ids a,b] [--out path] | unpack <zip_path> [--ids a,b]")
        sys.exit(2)
    if pos[0] == "pack":
        cmd_pack(ids, out_zip)
    else:
        cmd_unpack(pos[1], ids)
