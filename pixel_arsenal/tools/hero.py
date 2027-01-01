"""
Clean-room 2.5D isometric protagonist sprite renderer (CC0).

Same 2:1 camera, light direction, 4-tone shading and 1px plum outline as weapons.py.
Local axes: +X = forward, -Y = right, +Z = up.
"""

import math
from iso_pixel import IsoCanvas, rot_z, v_add, v_sub, v_scale, v_dot
from weapons import Model, STEEL, GUNMETAL, POLYMER, RUBBER, OLIVE, TAN, WOOD, BRASS, ACCENT, GLASS, WHITE, DIRS

SKIN   = [(106, 68, 52), (152, 102, 78), (198, 146, 112), (234, 190, 154)]
HAIR   = [(24, 26, 40), (40, 44, 64), (62, 68, 92), (92, 100, 126)]
JACKET = [(26, 32, 42), (42, 50, 62), (62, 74, 88), (92, 106, 122)]
PANTS  = [(26, 32, 44), (42, 50, 66), (62, 72, 92), (88, 100, 120)]
BOOTS  = [(34, 26, 22), (58, 44, 36), (86, 66, 52), (118, 94, 72)]

CELL = 140
SCALE = 5.6
ORIGIN = (CELL * 0.5, CELL * 0.75)

RIGHT_HAND = (1.35, -0.82, 5.15)   # default weapon grip anchor in hero local space
LEFT_HAND  = (2.45, -0.18, 5.32)   # default support-hand anchor


def solve_2bone(hip, ankle, L1, L2):
    """Analytic 2-bone IK in the sagittal (X,Z) plane; knee bends forward (+X)."""
    dx, dz = ankle[0] - hip[0], ankle[2] - hip[2]
    d = math.hypot(dx, dz)
    d = min(max(d, abs(L1 - L2) + 0.01), L1 + L2 - 0.01)
    a = (L1 * L1 - L2 * L2 + d * d) / (2.0 * d)
    h = math.sqrt(max(0.0, L1 * L1 - a * a))
    ux, uz = dx / d, dz / d
    # Perpendicular candidates: (-uz, ux) and (uz, -ux); pick the one with larger X (knee forward)
    p1, p2 = (-uz, ux), (uz, -ux)
    px, pz = p1 if p1[0] >= p2[0] else p2
    return (hip[0] + a * ux + h * px, (hip[1] + ankle[1]) * 0.5, hip[2] + a * uz + h * pz)


def solve_arm(shoulder, hand, L1, L2, out_sign):
    """2-bone arm IK with a slight outward elbow bend for a natural silhouette."""
    sx, sy, sz = shoulder
    hx, hy, hz = hand
    dx, dy, dz = hx - sx, hy - sy, hz - sz
    d = math.sqrt(dx * dx + dy * dy + dz * dz)
    d = min(max(d, abs(L1 - L2) + 0.01), L1 + L2 - 0.01)
    a = (L1 * L1 - L2 * L2 + d * d) / (2.0 * d)
    h = math.sqrt(max(0.0, L1 * L1 - a * a))
    ux, uy, uz = dx / d, dy / d, dz / d
    # Elbow bends slightly downward and outward
    out = (0.0, out_sign * 0.9, -0.35)
    dot = out[0] * ux + out[1] * uy + out[2] * uz
    px, py, pz = out[0] - dot * ux, out[1] - dot * uy, out[2] - dot * uz
    pl = math.sqrt(px * px + py * py + pz * pz) or 1.0
    px, py, pz = px / pl, py / pl, pz / pl
    return (sx + a * ux + h * px, sy + a * uy + h * py, sz + a * uz + h * pz)


def _pose(cycle, frame, weapon_anchors=None, yaw=0.0):
    """Return joint targets in hero-local coordinates for the requested cycle/frame."""
    ang = 2.0 * math.pi * (frame / 8.0) if cycle == "walk" else 0.0
    if cycle == "idle":
        breath = 0.5 - 0.5 * math.cos(2.0 * math.pi * (frame / 4.0))
        bob = 0.10 * breath
        r_fwd, l_fwd = 0.32, -0.32
        r_lift, l_lift = 0.0, 0.0
        lean = 0.0
        r_hand, l_hand = RIGHT_HAND, LEFT_HAND
        recoil = 0.0
        muzzle_flash = False
    elif cycle == "walk":
        stride = 1.35
        lift_amp = 0.72
        bob = 0.13 * math.cos(2.0 * ang)
        r_fwd, l_fwd = stride * math.cos(ang), -stride * math.cos(ang)
        r_lift, l_lift = lift_amp * max(0.0, math.sin(ang)), lift_amp * max(0.0, -math.sin(ang))
        lean = 4.0
        # Combat carry: weapon steady, hands barely sway
        sway = 0.09 * math.sin(ang)
        r_hand = (RIGHT_HAND[0], RIGHT_HAND[1], RIGHT_HAND[2] + sway)
        l_hand = (LEFT_HAND[0], LEFT_HAND[1], LEFT_HAND[2] + sway)
        recoil = 0.0
        muzzle_flash = False
    elif cycle == "aim":
        breath = 0.5 - 0.5 * math.cos(2.0 * math.pi * (frame / 4.0))
        bob = 0.06 * breath
        r_fwd, l_fwd = 0.42, -0.42
        r_lift = l_lift = 0.0
        lean = 2.0
        r_hand = (RIGHT_HAND[0], RIGHT_HAND[1], RIGHT_HAND[2] + 0.05 * breath)
        l_hand = (LEFT_HAND[0], LEFT_HAND[1], LEFT_HAND[2] + 0.05 * breath)
        recoil = 0.0
        muzzle_flash = False
    elif cycle == "fire":
        bob = 0.0
        r_fwd, l_fwd = 0.42, -0.42
        r_lift = l_lift = 0.0
        lean = -3.0 if frame == 0 else 1.5
        recoil = 0.28 if frame == 0 else (0.12 if frame == 1 else 0.0)
        r_hand = (RIGHT_HAND[0] - recoil, RIGHT_HAND[1], RIGHT_HAND[2] + 0.10 * recoil)
        l_hand = (LEFT_HAND[0] - recoil, LEFT_HAND[1], LEFT_HAND[2] + 0.10 * recoil)
        muzzle_flash = (frame == 0)
    else:
        raise ValueError(cycle)

    if weapon_anchors:
        g, s = weapon_anchors["grip"], weapon_anchors["support"]
        delta = rot_z(v_sub(s, g), yaw)
        l_hand = v_add(r_hand, delta)

    hip_z = 3.85 + bob
    right_hip = (0.0, -0.62, hip_z)
    left_hip = (0.0, 0.62, hip_z)
    right_ankle = (r_fwd, -0.70, 0.42 + r_lift)
    left_ankle = (l_fwd, 0.70, 0.42 + l_lift)
    return {
        "bob": bob, "lean": lean, "r_hand": r_hand, "l_hand": l_hand,
        "recoil": recoil, "muzzle_flash": muzzle_flash,
        "r_hip": right_hip, "l_hip": left_hip,
        "r_ankle": right_ankle, "l_ankle": left_ankle,
    }


def _capsule(m, a, b, r0, r1, ramp, pid=None, steps=8):
    for i in range(steps + 1):
        u = i / float(steps)
        p = (a[0] + (b[0] - a[0]) * u,
             a[1] + (b[1] - a[1]) * u,
             a[2] + (b[2] - a[2]) * u)
        r = r0 + (r1 - r0) * u
        m.ell(p, (r, r, r), ramp, pid=pid, rings=5, segs=7)


def draw_hero(cv, yaw, cycle="idle", frame=0, weapon=None, weapon_anchors=None,
              muzzle_world=None, pid_base=1):
    """Draw the protagonist (and optionally a held weapon) into an IsoCanvas."""
    # When a weapon is specified, resolve its anchors locally first
    w_offset = None
    if weapon is not None:
        from weapons import Model as WModel, WEAPONS, render_weapon
        spec = next(s for s in WEAPONS if s[0] == weapon)
        _, _, _, _, builder, _, _ = spec
        # Anchors are pure geometry; capture them from a tiny throwaway canvas
        probe = IsoCanvas(16, 16, scale=1.0)
        w_anchors = builder(WModel(probe, yaw=0.0, offset=(0, 0, 0)))
        pose = _pose(cycle, frame, w_anchors, yaw)
        grip_world = rot_z(w_anchors["grip"], yaw)
        w_offset = v_sub(pose["r_hand"], grip_world)
        muzzle_world = v_add(rot_z(w_anchors["muzzle"], yaw), w_offset)
    else:
        pose = _pose(cycle, frame, weapon_anchors, yaw)
        muzzle_world = None

    pid = pid_base
    def nid():
        nonlocal pid
        pid += 1
        return pid

    m = Model(cv, yaw=yaw, offset=(0, 0, 0), pid_base=pid)
    bob = pose["bob"]
    lean = pose["lean"]
    hip_z = 3.85 + bob

    # --- Legs (2-bone IK) ---
    L1, L2 = 2.02, 1.86
    for side, hip, ankle, trot, boot in (
        (-1, pose["r_hip"], pose["r_ankle"], PANTS, BOOTS),
        (+1, pose["l_hip"], pose["l_ankle"], PANTS, BOOTS),
    ):
        knee = solve_2bone(hip, ankle, L1, L2)
        toe = (ankle[0] + 0.62, ankle[1], 0.20 + max(0.0, ankle[2] - 0.42))
        _capsule(m, hip, knee, 0.52, 0.44, trot, pid=nid())
        _capsule(m, knee, ankle, 0.44, 0.33, trot, pid=nid())
        m.box(knee, (0.62, 0.58, 0.44), OLIVE, pid=nid())  # knee pad
        m.box((ankle[0] + 0.22, ankle[1], max(0.25, ankle[2] - 0.12)),
              (0.95, 0.62, 0.52), boot, pid=nid())
        m.box((ankle[0] + 0.12, ankle[1], max(0.18, ankle[2] - 0.40)),
              (1.05, 0.68, 0.16), RUBBER, pid=nid())  # sole

    # --- Backpack (behind torso, -X) ---
    m.box((-1.12, 0, 5.35 + bob), (0.72, 1.55, 1.85), TAN, pid=nid())
    m.box((-1.50, 0, 5.55 + bob), (0.18, 1.30, 0.95), OLIVE, pid=nid())
    m.cyl((-1.35, 0.55, 6.20 + bob), (-1.35, 0.55, 7.55 + bob), 0.06, 0.04, STEEL, sides=6, pid=nid())

    # --- Torso / tactical jacket ---
    m.ell((0, 0, 5.45 + bob), (0.85, 1.15, 1.28), JACKET, pid=nid())
    m.box((0.42, 0, 5.55 + bob), (0.72, 1.58, 1.55), OLIVE, pitch=lean, pid=nid())  # chest plate
    m.box((0.50, 0, 6.10 + bob), (0.50, 1.25, 0.26), GUNMETAL, pid=nid())  # collar/pauldron rim
    # Diagonal amber bandolier + pouches
    m.box((0.35, 0, 5.55 + bob), (0.95, 0.28, 1.85), ACCENT, roll=28, pid=nid())
    m.box((0.05, 0, 4.45 + bob), (1.10, 1.65, 0.46), WOOD, pid=nid())  # belt
    m.box((0.20, 0, 4.45 + bob), (0.42, 0.55, 0.52), BRASS, pid=nid())  # buckle
    for sy in (-0.92, 0.92):
        m.box((-0.05, sy, 4.35 + bob), (0.62, 0.42, 0.62), TAN, pid=nid())
    # Shoulder pads
    for sy in (-1.05, 1.05):
        m.box((0.02, sy, 6.10 + bob), (1.05, 0.72, 0.58), OLIVE, pitch=lean, pid=nid())

    # --- Head, hair, headband, eyes ---
    m.cyl((0, 0, 6.35 + bob), (0, 0, 6.75 + bob), 0.34, 0.34, SKIN, sides=8, pid=nid())
    head_c = (0.10 + 0.025 * lean, 0, 7.55 + bob)
    m.ell(head_c, (0.92, 0.86, 0.98), SKIN, pid=nid())
    m.ell((head_c[0] - 0.16, 0, head_c[2] + 0.30), (0.94, 0.90, 0.80), HAIR, pid=nid())
    m.box((head_c[0] + 0.18, 0, head_c[2] + 0.36), (0.55, 1.72, 0.24), GUNMETAL, pid=nid())  # headband/goggles
    m.box((head_c[0] + 0.48, 0, head_c[2] + 0.36), (0.10, 1.40, 0.18), ACCENT, pid=nid())  # amber visor stripe
    m.box((head_c[0] - 0.10, -0.90, head_c[2] + 0.10), (0.35, 0.18, 0.42), GLASS, pid=nid())  # earpiece

    # --- Arms (2-bone IK to grip & support hands) ---
    r_sh = (-0.05, -1.05, 6.02 + bob)
    l_sh = (-0.05, 1.05, 6.02 + bob)
    r_el = solve_arm(r_sh, pose["r_hand"], 1.60, 1.42, -1)
    l_el = solve_arm(l_sh, pose["l_hand"], 1.60, 1.42, +1)
    for sh, el, hand in ((r_sh, r_el, pose["r_hand"]), (l_sh, l_el, pose["l_hand"])):
        _capsule(m, sh, el, 0.46, 0.38, JACKET, pid=nid())
        _capsule(m, el, hand, 0.38, 0.31, JACKET, pid=nid())
        m.ell(el, (0.40, 0.40, 0.40), OLIVE, pid=nid())  # elbow pad
        m.ell(hand, (0.36, 0.36, 0.34), RUBBER, pid=nid())  # glove

    # --- Weapon (rendered into the same Z-buffer for true depth interleaving) ---
    if weapon is not None:
        from weapons import render_weapon
        render_weapon(weapon, dir_name=dir_name_for_yaw(yaw),
                      scale=weapon_render_scale(weapon), cv=cv,
                      offset=w_offset)

    # --- Eyes / face pixels (deterministic, ZERO on back views N/NE/NW) ---
    img = cv.finish()
    dir_code = int(((yaw % 360) + 22.5) // 45) % 8
    if dir_code in (0, 1, 2, 7):  # SE, S, SW, E -> visible face
        hx, hy, _ = cv.project(m.T(head_c))
        cx, cy = int(round(hx - 0.5)), int(round(hy - 0.5))
        # Eye offsets in screen pixels per direction
        eye_map = {
            0: [(cx + 1, cy + 1), (cx + 3, cy + 0)],   # SE: two eyes on right-facing cheek
            1: [(cx - 1, cy + 1), (cx + 2, cy + 1)],   # S: front-facing pair
            2: [(cx - 3, cy + 0), (cx - 1, cy + 1)],   # SW
            7: [(cx + 3, cy + 0)],                     # E: profile eye
        }
        for ex, ey in eye_map[dir_code]:
            if 2 <= ex < cv.w - 2 and 2 <= ey < cv.h - 2:
                if img.getpixel((ex, ey))[3] > 0:
                    px = img.getpixel((ex, ey))[:3]
                    # Only draw on skin/hair pixels, not on the visor stripe
                    if px[0] > 100 and px[1] > 60:
                        img.putpixel((ex, ey), (24, 20, 30, 255))

    # --- Muzzle position + expressive 1-frame muzzle flash ---
    muzzle_px = None
    if muzzle_world is not None:
        mx, my, _ = cv.project(muzzle_world)
        muzzle_px = (int(round(mx)), int(round(my)))
        if pose["muzzle_flash"]:
            draw_muzzle_flash(img, muzzle_px[0], muzzle_px[1], yaw)

    return img, muzzle_px


def dir_name_for_yaw(yaw):
    return {deg: name for name, deg in DIRS}[int(yaw) % 360]


def weapon_render_scale(weapon):
    from weapons import WEAPONS
    return next(s[5] for s in WEAPONS if s[0] == weapon)


def draw_muzzle_flash(img, cx, cy, yaw):
    """Small crisp pixel-art muzzle flash in warm amber/white with dark plum outline."""
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    length = 6 if yaw in (135, 315) else (8 if yaw in (0, 45) else 7)
    dx = 1 if yaw in (0, 315) else (0 if yaw in (45, 225) else -1)
    dy = 1 if yaw in (0, 45, 90) else (0 if yaw in (135, 315) else -1)
    pts = []
    for i in range(12):
        a = 2 * math.pi * i / 12
        r = length if i % 3 == 0 else (length * 0.45 if i % 2 == 0 else length * 0.28)
        pts.append((cx + dx * (2 + r * math.cos(a)) + dy * (2 + r * math.cos(a)) * 0.4,
                    cy + dy * (2 + r * math.sin(a)) + dx * (2 + r * math.sin(a)) * 0.2))
    d.polygon(pts, fill=(252, 174, 76, 255), outline=(26, 21, 34, 255))
    d.ellipse((cx - 2, cy - 2, cx + 2, cy + 2), fill=(255, 246, 214, 255))


def render_hero(dir_name="SE", cycle="idle", frame=0, weapon=None):
    yaw = dict(DIRS)[dir_name]
    cv = IsoCanvas(CELL, CELL, scale=SCALE, origin=ORIGIN)
    return draw_hero(cv, yaw, cycle, frame, weapon=weapon)
