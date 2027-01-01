"""
Pure-2D side-view Scout sprite renderer (CC0) — "They Are Coming"-style.

Profile orthographic camera via SideCanvas; same 4-tone ramps, plum outline.
Facing RIGHT (+X). Left-facing = engine mirror. Poses: idle/run/jump/fall/
kick + per-weapon fire cycles (reuses FIRE_ANIM recoil curves & FX timing).
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from iso_pixel import rot_z, v_add, v_sub
from side_pixel import SideCanvas
from weapons import Model, STEEL, GUNMETAL, POLYMER, RUBBER, OLIVE, TAN, WOOD, BRASS, ACCENT, GLASS
from hero import (SKIN, HAIR, JACKET, PANTS, BOOTS, RIGHT_HAND, LEFT_HAND,
                  FIRE_ANIM, solve_2bone, draw_muzzle_flash, facing_vec)

CELL_W, CELL_H = 132, 96
SCALE = 5.6
ORIGIN = (50, CELL_H - 18)          # ground pivot inside the cell
GROUND_PIVOT = (50, CELL_H - 18)

HAND_GRIP = (0.62, 0.0, 5.05)       # where the weapon grip sits relative to body
HAND_SUP = (1.75, 0.0, 5.35)        # support-hand position on the fore-end


def _capsule(m, a, b, r0, r1, ramp, pid=None, steps=7):
    for i in range(steps + 1):
        u = i / float(steps)
        p = (a[0] + (b[0] - a[0]) * u,
             a[1] + (b[1] - a[1]) * u,
             a[2] + (b[2] - a[2]) * u)
        r = r0 + (r1 - r0) * u
        m.ell(p, (r, r, r), ramp, pid=pid, rings=4, segs=6)


def _legs(m, hip_z, front, ph, pid_base):
    """Profile run-cycle legs. front=True draws the +y leg in front."""
    stride = 0.95 * math.cos(ph)
    lift = 0.62 * max(0.0, math.sin(ph if front else ph + math.pi))
    hip = (0.0, 0.55 if front else -0.55, hip_z)
    ankle = (stride + (0.30 if front else -0.10), hip[1], 0.42 + lift)
    knee = solve_2bone(hip, ankle, 2.02, 1.86)
    pid = pid_base
    _capsule(m, hip, knee, 0.50, 0.42, PANTS, pid=pid)
    _capsule(m, knee, ankle, 0.42, 0.32, PANTS, pid=pid + 1)
    m.box(knee, (0.55, 0.52, 0.40), OLIVE, pid=pid + 2)
    m.box((ankle[0] + 0.18, ankle[1], max(0.24, ankle[2] - 0.10)), (0.92, 0.55, 0.48),
          BOOTS, pid=pid + 3)
    return pid + 4


def _body(m, bob, lean, pose_kind="stand", ph=0.0):
    """Torso + head + backpack in profile. Returns head center & pid next."""
    pid = 500
    hip_z = 3.85 + bob
    # backpack (behind, -x)
    m.box((-1.05 + 0.05 * lean, 0.0, 5.30 + bob), (0.66, 1.30, 1.75), TAN, pid=pid)
    m.box((-1.42 + 0.05 * lean, 0.0, 5.50 + bob), (0.16, 1.10, 0.90), OLIVE, pid=pid + 1)
    # torso
    m.ell((0, 0, 5.45 + bob), (0.98, 1.02, 1.26), JACKET, pid=pid + 2)
    m.box((0.30, 0, 5.55 + bob), (0.62, 1.42, 1.50), OLIVE, pitch=lean, pid=pid + 3)
    m.box((0.18, 0, 5.50 + bob), (0.90, 0.24, 1.80), ACCENT, pitch=20, pid=pid + 4)  # bandolier
    m.box((0.05, 0, 4.45 + bob), (1.05, 1.50, 0.44), WOOD, pid=pid + 5)              # belt
    m.box((0.28, 0, 4.42 + bob), (0.40, 0.50, 0.50), BRASS, pid=pid + 6)             # buckle
    # neck + head (profile)
    m.cyl((0, 0, 6.35 + bob), (0, 0, 6.70 + bob), 0.32, 0.32, SKIN, sides=8, pid=pid + 7)
    hc = (0.14 + 0.02 * lean, 0.0, 7.50 + bob)
    m.ell(hc, (0.90, 0.82, 0.94), SKIN, pid=pid + 8)
    m.ell((hc[0] - 0.30, 0, hc[2] + 0.26), (0.72, 0.86, 0.78), HAIR, pid=pid + 9)     # hair back
    m.box((hc[0] + 0.22, 0, hc[2] + 0.32), (0.52, 1.62, 0.22), GUNMETAL, pid=pid + 10)  # goggles band
    m.box((hc[0] + 0.50, 0, hc[2] + 0.32), (0.10, 1.30, 0.16), ACCENT, pid=pid + 11)    # amber lens
    m.box((hc[0] - 0.18, -0.72, hc[2] + 0.05), (0.30, 0.16, 0.38), GLASS, pid=pid + 12) # earpiece
    return hc, pid + 13


def _arms(m, bob, lean, r_hand, l_hand, pid0):
    """Profile arms: back arm (-y) then front arm (+y)."""
    pid = pid0
    for side, hand in ((-1, l_hand), (+1, r_hand)):
        sh = (-0.10, 0.95 * side, 6.00 + bob)
        dx, dz = hand[0] - sh[0], hand[2] - sh[2]
        d = math.hypot(dx, dz) or 0.001
        d = min(max(d, 0.6), 2.9)
        a = (1.60 ** 2 - 1.42 ** 2 + d * d) / (2 * d)
        h = math.sqrt(max(0.0, 1.60 ** 2 - a * a))
        ux, uz = dx / d, dz / d
        # elbow: slight downward bend
        px, pz = uz, -ux
        if px < 0:
            px, pz = -px, -pz
        el = (sh[0] + a * ux + h * px, 0.95 * side, sh[2] + a * uz + h * pz)
        _capsule(m, sh, el, 0.44, 0.37, JACKET, pid=pid)
        _capsule(m, el, hand, 0.37, 0.30, JACKET, pid=pid + 1)
        m.ell(el, (0.38, 0.38, 0.38), OLIVE, pid=pid + 2)
        m.ell(hand, (0.34, 0.34, 0.32), RUBBER, pid=pid + 3)
        pid += 4
    return pid


def _hand_positions(cycle, frame, weapon, spec):
    """Return (r_hand, l_hand, recoil, flash, w_offset_mode)."""
    if weapon is None:
        if cycle == "run":
            ph = 2 * math.pi * frame / 8.0
            return ((0.35, -0.6, 5.1 + 0.15 * math.sin(ph)),
                    (0.45, 0.6, 5.1 - 0.15 * math.sin(ph)), 0.0, False)
        if cycle == "kick":
            return ((0.5, -0.7, 5.6), (0.9, 0.7, 5.3), 0.0, False)
        breath = 0.5 - 0.5 * math.cos(2 * math.pi * frame / 4.0)
        return ((HAND_GRIP[0], HAND_GRIP[1], HAND_GRIP[2] + 0.06 * breath),
                (HAND_SUP[0], HAND_SUP[1], HAND_SUP[2] + 0.06 * breath), 0.0, False)

    from weapons import Model, WEAPONS
    builder = next(s for s in WEAPONS if s[0] == weapon)[4]
    probe = SideCanvas(8, 8, scale=1.0, origin=(4, 4))
    w_anchors = builder(Model(probe, yaw=0.0, offset=(0, 0, 0)))
    one_hand = weapon in ("pistol", "smg")

    if cycle == "fire" and spec is not None:
        n = spec["n"]
        f = frame % n
        rec = spec["recoil"][f]
        flash = spec["flash"][f]
        mode = spec["pose"]
        grip = (HAND_GRIP[0] - rec, HAND_GRIP[1], HAND_GRIP[2] + 0.10 * rec)
        sup = (HAND_SUP[0] - rec, HAND_SUP[1], HAND_SUP[2] + 0.10 * rec)
        if mode == "pump":  # support hand racks the fore-end
            rack = {0: 0.0, 1: 0.0, 2: -0.75, 3: -0.10, 4: 0.0}[f]
            sup = (HAND_SUP[0] - rec + rack, HAND_SUP[1], HAND_SUP[2] - 0.06)
        elif mode == "bolt":  # grip hand lifts to cycle the bolt
            bolt = {0: 0.0, 1: 0.0, 2: -0.5, 3: -0.75, 4: -0.45, 5: 0.0}[f]
            grip = (HAND_GRIP[0] - rec + bolt * 0.6, HAND_GRIP[1],
                    HAND_GRIP[2] + 0.10 * rec + abs(bolt) * 0.7)
            sup = (HAND_SUP[0] - rec, HAND_SUP[1], HAND_SUP[2] + 0.10 * rec)
        elif mode == "atgm":  # both hands brace the tube on the shoulder
            grip = (0.05 - rec, HAND_GRIP[1], 5.90 + 0.10 * rec)
            sup = (1.55 - rec, HAND_SUP[1], 5.75 + 0.10 * rec)
        if one_hand:  # pistol/smg: both hands stacked on the grip
            return (grip, (grip[0] + 0.22, -grip[1], grip[2] - 0.12), rec, flash)
        return (grip, sup, rec, flash)

    # aim / jump / kick / idle-with-weapon
    breath = 0.5 - 0.5 * math.cos(2 * math.pi * frame / 4.0)
    grip = (HAND_GRIP[0], HAND_GRIP[1], HAND_GRIP[2] + 0.05 * breath)
    sup = (HAND_SUP[0], HAND_SUP[1], HAND_SUP[2] + 0.05 * breath)
    if one_hand:
        return (grip, (grip[0] + 0.22, -grip[1], grip[2] - 0.12), 0.0, False)
    return (grip, sup, 0.0, False)


def draw_side_hero(cv, cycle="idle", frame=0, weapon=None):
    """Render one profile pose. Returns (image, info)."""
    spec = FIRE_ANIM.get(weapon) if (cycle == "fire" and weapon) else None
    r_hand, l_hand, rec, flash = _hand_positions(cycle, frame, weapon, spec)

    m = Model(cv, yaw=0.0, offset=(0, 0, 0), pid_base=1)
    if cycle == "run":
        ph = 2 * math.pi * frame / 8.0
        bob = 0.12 * math.cos(2 * ph)
        lean = 5.0
        pid = _legs(m, 3.85 + bob, False, ph + math.pi, 100)
        hc, pid2 = _body(m, bob, lean)
        pid3 = _legs(m, 3.85 + bob, True, ph, pid2)
    elif cycle in ("jump", "fall"):
        bob = 0.0
        lean = -3.0 if cycle == "jump" else 3.0
        # tucked legs
        for side, ax, az in ((-1, -0.25, 1.05), (1, 0.45, 0.85)):
            hip = (0.0, 0.55 * side, 3.85)
            ankle = (ax, 0.55 * side, az)
            knee = solve_2bone(hip, ankle, 2.02, 1.86)
            _capsule(m, hip, knee, 0.50, 0.42, PANTS, pid=400 + side)
            _capsule(m, knee, ankle, 0.42, 0.32, PANTS, pid=402 + side)
            m.box((ankle[0] + 0.18, ankle[1], ankle[2] - 0.12), (0.92, 0.55, 0.48),
                  BOOTS, pid=404 + side)
        hc, pid2 = _body(m, bob, lean)
        pid3 = pid2
    elif cycle == "kick":
        bob, lean = 0.05, -6.0
        pid = _legs(m, 3.85, False, math.pi, 100)          # back leg planted
        hc, pid2 = _body(m, bob, lean)
        # front leg extended kick
        hip = (0.0, 0.55, 3.85)
        ankle = (2.30, 0.55, 1.55)
        knee = solve_2bone(hip, ankle, 2.02, 1.86)
        _capsule(m, hip, knee, 0.52, 0.44, PANTS, pid=pid2)
        _capsule(m, knee, ankle, 0.44, 0.34, PANTS, pid=pid2 + 1)
        m.box((ankle[0] + 0.15, ankle[1], ankle[2] - 0.12), (0.95, 0.58, 0.50), BOOTS, pid=pid2 + 2)
        pid3 = pid2 + 3
    else:  # idle / aim / fire stance
        bob = 0.10 * (0.5 - 0.5 * math.cos(2 * math.pi * frame / 4.0))
        lean = -3.0 if cycle == "fire" else 2.0
        pid = _legs(m, 3.85 + bob, False, math.pi, 100)
        hc, pid2 = _body(m, bob, lean)
        pid3 = _legs(m, 3.85 + bob, True, 0.0, pid2)

    # arms (front over torso, back behind)
    _arms(m, bob, lean, (r_hand[0], -0.85, r_hand[2]), (l_hand[0], 0.85, l_hand[2]), pid3)

    # weapon at the grip hand
    info = {"muzzle": None, "receiver": None, "flash": flash}
    if weapon is not None:
        from weapons import WEAPONS, render_weapon
        wspec = next(s for s in WEAPONS if s[0] == weapon)
        w_anchors_probe = None
        builder = wspec[4]
        probe = SideCanvas(8, 8, scale=1.0, origin=(4, 4))
        w_anchors = builder(Model(probe, yaw=0.0, offset=(0, 0, 0)))
        w_offset = v_sub(r_hand, w_anchors["grip"])
        render_weapon(weapon, dir_name="SE", scale=wspec[5], cv=cv, offset=w_offset)
        muz = v_add(w_anchors["muzzle"], w_offset)
        mx, my, _ = cv.project(muz)
        info["muzzle"] = (int(round(mx)), int(round(my)))
        gx, gy, _ = cv.project(v_add(w_anchors["grip"], w_offset))
        info["receiver"] = (int(round(gx)), int(round(gy)))

    img = cv.finish()

    # profile eye (one, on the visible cheek)
    hx, hy, _ = cv.project((0.42, 0.45, 7.52 + bob))
    ex, ey = int(round(hx)), int(round(hy))
    if 2 <= ex < img.width - 2 and 2 <= ey < img.height - 2 and img.getpixel((ex, ey))[3] > 0:
        px = img.getpixel((ex, ey))[:3]
        if px[0] > 100 and px[1] > 60:
            img.putpixel((ex, ey), (24, 20, 30, 255))

    # baked fire FX
    if info["flash"] and info["muzzle"]:
        draw_muzzle_flash(img, info["muzzle"][0], info["muzzle"][1], 0,
                          size=(spec["flash_s"] if spec else 1.0))
    if spec and "casing" in spec["fx"] and info["receiver"] and (frame % spec["n"]) <= 2:
        from PIL import ImageDraw
        d = ImageDraw.Draw(img)
        f = frame % spec["n"]
        cx, cy = info["receiver"][0] - 2, info["receiver"][1] - 6 - f * 4
        d.point((cx, cy), fill=(212, 168, 84, 255))
        d.point((cx + 1, cy), fill=(160, 122, 56, 255))
    if spec and "heat" in spec["fx"] and info["receiver"] and info["muzzle"] and (frame % spec["n"]) >= 2:
        from PIL import ImageDraw
        d = ImageDraw.Draw(img)
        t = 0.6
        hx2 = info["receiver"][0] + (info["muzzle"][0] - info["receiver"][0]) * t
        hy2 = info["receiver"][1] + (info["muzzle"][1] - info["receiver"][1]) * t
        d.point((hx2, hy2), fill=(252, 174, 76, 210))
    if spec and spec["pose"] == "atgm" and info["receiver"] and (frame % spec["n"]) == 0:
        from PIL import ImageDraw
        d = ImageDraw.Draw(img)
        rx, ry = info["receiver"][0] - 26, info["receiver"][1] + 4
        for rr, col, al in ((10, (232, 228, 240), 170), (5, (255, 246, 214), 200)):
            d.ellipse((rx - rr, ry - rr, rx + rr, ry + rr), fill=col + (al,))

    return img, info


def render_side(cycle="idle", frame=0, weapon=None):
    cv = SideCanvas(CELL_W, CELL_H, scale=SCALE, origin=ORIGIN)
    return draw_side_hero(cv, cycle, frame, weapon)
