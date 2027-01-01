"""
Batch exporter for the 2.5D pixel arsenal.

Renders all 8 weapons x 8 compass directions and the protagonist's
idle/walk/aim/fire cycles (equipped with every weapon class) into:
  out/weapons/<id>.png          - one-row direction sheet (SE,S,SW,W,NW,N,NE,E)
  out/weapons/<id>/<dir>.png    - individual frames
  out/hero/<cycle>_<weapon>.png - sheet: row per direction, column per frame
  out/hero/<cycle>_<weapon>/<dir>_<frame>.png - individual frames
  out/manifest.json             - cells, pivots, anchors, palettes, license

Everything is deterministic CC0 clean-room pixel art.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PIL import Image

from weapons import WEAPONS, DIRS, RAMP_NAMES, render_weapon
from iso_pixel import rot_z
from hero import CELL, render_hero, FIRE_ANIM
from hero import SKIN, HAIR, JACKET, PANTS, BOOTS

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "out")

DIR_ORDER = [name for name, _ in DIRS]
GROUND_PIVOT = (CELL // 2, int(CELL * 0.75))  # project(0,0,0) in the hero cell


def save(img, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path, optimize=True)


def hexify(ramp):
    return ["#%02x%02x%02x" % (c[0], c[1], c[2]) for c in ramp]


def bbox(img):
    bb = img.getchannel("A").getbbox()
    return list(bb) if bb else None


def export_weapons(meta):
    for wid, label, desc, length, _builder, scale, cell in WEAPONS:
        sheet = Image.new("RGBA", (cell * len(DIR_ORDER), cell), (0, 0, 0, 0))
        anchors_out, frames = {}, {}
        for i, dname in enumerate(DIR_ORDER):
            yaw = dict(DIRS)[dname]
            img, anchors, cv = render_weapon(wid, dir_name=dname)
            sheet.paste(img, (i * cell, 0))
            save(img, os.path.join(OUT, "weapons", wid, dname + ".png"))
            frames[dname] = {"bbox": bbox(img)}
            anchors_out[dname] = {
                k: {"px": [int(round(cv.project(rot_z(a, yaw))[0])),
                           int(round(cv.project(rot_z(a, yaw))[1]))],
                    "model_units": [round(v, 3) for v in a]}
                for k, a in anchors.items()
            }
        save(sheet, os.path.join(OUT, "weapons", wid + ".png"))
        meta["weapons"][wid] = {
            "label": label, "description": desc, "length_m": length,
            "cell": [cell, cell], "scale": scale,
            "directions": DIR_ORDER, "sheet": "weapons/%s.png" % wid,
            "frames": frames, "anchors": anchors_out,
        }
        print("weapon", wid, "done")


def export_hero(meta, cycles, weapons, tag):
    """cycles: list of (cycle_name, frame_count). weapons: list of weapon id or None."""
    for weapon in weapons:
        wtag = weapon or "unarmed"
        for cyc, n in cycles:
            sheet = Image.new("RGBA", (CELL * n, CELL * len(DIR_ORDER)), (0, 0, 0, 0))
            frames = {}
            for r, dname in enumerate(DIR_ORDER):
                for f in range(n):
                    img, fx = render_hero(dname, cyc, f, weapon)
                    sheet.paste(img, (f * CELL, r * CELL))
                    name = "%s_%02d.png" % (dname, f)
                    save(img, os.path.join(OUT, "hero", "%s_%s" % (cyc, wtag), name))
                    frames["%s_%d" % (dname, f)] = {
                        "bbox": bbox(img),
                        "muzzle_px": fx["muzzle_px"] if fx else None,
                        "receiver_px": fx["receiver_px"] if fx else None,
                    }
            sheet_name = "hero_%s_%s.png" % (cyc, wtag)
            save(sheet, os.path.join(OUT, "hero", sheet_name))
            meta["hero"]["%s_%s" % (cyc, wtag)] = {
                "cycle": cyc, "weapon": weapon, "frames_per_dir": n,
                "cell": [CELL, CELL], "pivot_ground_px": list(GROUND_PIVOT),
                "directions": DIR_ORDER, "sheet": "hero/" + sheet_name,
                "frames": frames,
            }
            print("hero", cyc, wtag, "done")


def main():
    meta = {
        "license": "CC0 1.0 - clean-room procedural pixel art, no upstream source",
        "camera": {
            "projection": "2:1 dimetric isometric",
            "note": "orthographic 2:1 iso, light from upper-left, 1px plum outline",
            "directions": DIR_ORDER,
            "direction_yaw_deg": {name: deg for name, deg in DIRS},
        },
        "palette": {
            "outline": "#%02x%02x%02x" % (26, 21, 34),
            "weapons": {name: hexify(ramp) for name, ramp in RAMP_NAMES.items()},
            "hero": {
                "skin": hexify(SKIN), "hair": hexify(HAIR),
                "jacket": hexify(JACKET), "pants": hexify(PANTS),
                "boots": hexify(BOOTS),
            },
        },
        "weapons": {},
        "hero": {},
    }

    export_weapons(meta)

    # Core cycles with the assault rifle equipped, plus unarmed idle
    export_hero(meta, [("idle", 4), ("walk", 8), ("aim", 2)], ["assault_rifle"], "")
    export_hero(meta, [("idle", 4)], [None, "pistol", "sniper_rifle", "lmg",
                                      "shotgun", "smg", "grenade_launcher",
                                      "missile_launcher"], "")
    # Per-weapon fire animations (frame counts differ per weapon class)
    for wid, _label, _desc, _ln, _b, _s, _c in WEAPONS:
        export_hero(meta, [("fire", FIRE_ANIM[wid]["n"])], [wid], "")

    with open(os.path.join(OUT, "manifest.json"), "w") as fh:
        json.dump(meta, fh, indent=1)
    print("manifest written")


if __name__ == "__main__":
    main()
