"""
Export pure-2D side-view Scout sets (CC0).

  out/side/hero/<cycle>/f00.png ...   facing right; ground pivot (50, 78)
  out/side/weapons/<id>/profile.png   weapon in side view (muzzle anchor JSON)
  out/side/meta.json                  frame counts, pivots, muzzle px per frame
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PIL import Image

from side_hero import render_side, GROUND_PIVOT, CELL_W, CELL_H
from hero import FIRE_ANIM
from weapons import WEAPONS
from side_pixel import SideCanvas
from weapons import Model

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "out", "side")

SETS = [("idle", 4, None), ("run", 8, "assault_rifle"), ("jump", 2, "assault_rifle"),
        ("kick", 2, None)]


def save(img, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path, optimize=True)


def main():
    meta = {"pivot": list(GROUND_PIVOT), "cell": [CELL_W, CELL_H], "sets": {},
            "weapons": {}}
    for cyc, n, weapon in SETS:
        tag = cyc if weapon is None or cyc != "run" else cyc
        frames = []
        for f in range(n):
            img, info = render_side(cyc, f, weapon)
            save(img, os.path.join(OUT, "hero", tag, "f%02d.png" % f))
            frames.append({"muzzle": info["muzzle"], "receiver": info["receiver"]})
        meta["sets"][tag] = {"frames": n, "weapon": weapon, "per_frame": frames}
        print("side", tag, n, "frames")

    for wid, *_ in WEAPONS:
        n = FIRE_ANIM[wid]["n"]
        frames = []
        for f in range(n):
            img, info = render_side("fire", f, wid)
            save(img, os.path.join(OUT, "hero", "fire_%s" % wid, "f%02d.png" % f))
            frames.append({"muzzle": info["muzzle"], "receiver": info["receiver"]})
        meta["sets"]["fire_%s" % wid] = {"frames": n, "weapon": wid, "per_frame": frames}
        print("side fire", wid, n, "frames")

    # side-profile weapon renders for HUD/shop
    for wid, label, desc, length, builder, scale, cell in WEAPONS:
        cv = SideCanvas(cell, cell, scale=scale, origin=(cell * 0.5, cell * 0.62))
        anchors = builder(Model(cv, yaw=0.0, offset=(0, 0, 0)))
        img = cv.finish()
        save(img, os.path.join(OUT, "weapons", wid + ".png"))
        mx, my, _ = cv.project(anchors["muzzle"])
        meta["weapons"][wid] = {"muzzle_px": [int(round(mx)), int(round(my))],
                                "length_m": length}
        print("side weapon", wid)

    with open(os.path.join(OUT, "meta.json"), "w") as fh:
        json.dump(meta, fh, indent=1)
    print("side meta written")


if __name__ == "__main__":
    main()
