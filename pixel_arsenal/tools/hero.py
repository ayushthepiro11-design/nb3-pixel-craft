"""
Clean-room 2.5D isometric protagonist sprite renderer (CC0).

Same 2:1 camera, light direction, 4-tone shading and 1px plum outline as weapons.py.
Local axes: +X = forward, -Y = right, +Z = up.

Fire animations are per-weapon (FIRE_ANIM): recoil curves, flash timing, hand
poses (pump / bolt / drum / ATGM) and baked muzzle FX (casings, backblast,
rocket + smoke trail, heat shimmer, thump ring).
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

# --------------------------------------------------------------------------
# Per-weapon fire animation specs
#   n         frames in the cycle
#   recoil    backward kick (model units) per frame
#   flash     muzzle flash visible per frame
#   flash_s   flash size multiplier
#   pose      special hand choreography: slide | pump | bolt | drum | atgm
#   fx        baked effects: casing, heat, backblast, rocket, smoke, thump
# --------------------------------------------------------------------------
FIRE_ANIM = {
    "pistol":           dict(n=3, recoil=(0.34, 0.12, 0.0),  flash=(True, False, False),
                             flash_s=0.8, pose="slide", fx=("casing",)),
    "smg":              dict(n=4, recoil=(0.16, 0.16, 0.14, 0.12), flash=(True, False, True, False),
                             flash_s=0.7, pose="slide", fx=("casing",)),
    "shotgun":          dict(n=5, recoil=(0.50, 0.26, 0.10, 0.0, 0.0), flash=(True, True, False, False, False),
                             flash_s=1.25, pose="pump", fx=("casing",)),
    "assault_rifle":    dict(n=3, recoil=(0.30, 0.16, 0.06), flash=(True, False, False),
                             flash_s=0.9, pose="slide", fx=("casing",)),
    "sniper_rifle":     dict(n=6, recoil=(0.62, 0.42, 0.24, 0.10, 0.0, 0.0), flash=(True, False, False, False, False, False),
                             flash_s=1.5, pose="bolt", fx=("casing",)),
    "lmg":              dict(n=4, recoil=(0.22, 0.22, 0.20, 0.18), flash=(True, False, True, False),
                             flash_s=0.8, pose="slide", fx=("casing", "heat")),
    "grenade_launcher": dict(n=4, recoil=(0.55, 0.32, 0.12, 0.0), flash=(True, False, False, False),
                             flash_s=1.1, pose="drum", fx=("thump",)),
    "missile_launcher": dict(n=6, recoil=(0.70, 0.52, 0.38, 0.26, 0.16, 0.10), flash=(True, False, False, False, False, False),
                             flash_s=1.3, pose="atgm", fx=("backblast", "smoke")),
}

# Screen-space facing vector (normalized-ish) for a compass yaw
def facing_vec(yaw):
    r = math.radians(yaw)
    return (math.cos(r) - math.sin(r), (math.cos(r) + math.sin(r)) * 0.5)


def solve_2bone(hip, ankle, L1, L2):
    """Analytic 2-bone IK in the sagittal (X,Z) plane; knee bends forward (+X)."""
    dx, dz = ankle[0] - hip[0], ankle[2] - hip[2]
    d = math.hypot(dx, dz)
    d = min(max(d, abs(L1 - L2) + 0.01), L1 + L2 - 0.01)
    a = (L1 * L1 - L2 * L2 + d * d) / (2.0 * d)
    h = math.sqrt(max(0.0, L1 * L1 - a * a))
    ux, uz = dx / d, dz / d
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
    out = (0.0, out_sign * 0.9, -0.35)
    dot = out[0] * ux + out[1] * uy + out[2] * uz
    px, py, pz = out[0] - dot * ux, out[1] - dot * uy, out[2] - dot * uz
    pl = math.sqrt(px * px + py * py + pz * pz) or 1.0
    px, py, pz = px / pl, py / pl, pz / pl
    return (sx + a * ux + h * px, sy + a * uy + h * py, sz + a * uz + h * pz)


def _pose(cycle, frame, weapon_anchors=None, yaw=0.0):
    """Joint targets for idle / walk / aim (fire is handled by _fire_pose)."""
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
        ang = 2.0 * math.pi * (frame / 8.0)
        stride = 1.35
        lift_amp = 0.72
        bob = 0.13 * math.cos(2.0 * ang)
        r_fwd, l_fwd = stride * math.cos(ang), -stride * math.cos(ang)
        r_lift, l_lift = lift_amp * max(0.0, math.sin(ang)), lift_amp * max(0.0, -math.sin(ang))
        lean = 4.0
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
    else:
        raise ValueError(cycle)

    hip_z = 3.85 + bob
    return {
        "bob": bob, "lean": lean, "r_hand": r_hand, "l_hand": l_hand,
        "recoil": recoil, "muzzle_flash": muzzle_flash, "attach": "r",
        "r_hip": (0.0, -0.62, hip_z), "l_hip": (0.0, 0.62, hip_z),
        "r_ankle": (r_fwd, -0.70, 0.42 + r_lift),
        "l_ankle": (l_fwd, 0.70, 0.42 + l_lift),
    }


def _fire_pose(frame, w_anchors, yaw, weapon, spec):
    """Per-weapon fire stance: recoil curve + hand choreography."""
    n = spec["n"]
    f = frame % n
    rec = spec["recoil"][f]
    mode = spec["pose"]
    fxv = facing_vec(yaw)

    bob = 0.0
    r_fwd, l_fwd = 0.46, -0.46
    r_lift = l_lift = 0.0
    lean = -3.0 - 5.0 * rec

    if mode == "bolt":
        # Left hand supports the rifle (carries recoil), right hand cycles the bolt
        l_hand = (LEFT_HAND[0] - rec, LEFT_HAND[1], LEFT_HAND[2] + 0.10 * rec)
        bolt = {0: (0, 0, 0), 1: (0, 0, 0), 2: (-0.55, 0, 0.30),
                3: (-0.85, 0, 0.36), 4: (-0.55, 0, 0.30), 5: (0, 0, 0)}[f]
        pose = {
            "bob": bob, "lean": lean, "l_hand": l_hand, "recoil": rec,
            "muzzle_flash": spec["flash"][f], "attach": "l",
            "r_hand": None,           # derived from grip anchor after w_offset
            "bolt_off": bolt,
            "r_hip": (0.0, -0.62, 3.85), "l_hip": (0.0, 0.62, 3.85),
            "r_ankle": (r_fwd, -0.70, 0.42), "l_ankle": (l_fwd, 0.70, 0.42),
        }
        return pose

    if mode == "pump":
        # Right hand keeps the grip; left hand racks the pump fore-end
        r_hand = (RIGHT_HAND[0] - rec, RIGHT_HAND[1], RIGHT_HAND[2] + 0.10 * rec)
        pump = {0: (0, 0, 0), 1: (0, 0, 0), 2: (-0.85, 0, -0.12),
                3: (-0.15, 0, 0.08), 4: (0, 0, 0)}[f]
        sup_world = v_add(rot_z(w_anchors["support"], yaw), (0, 0, 0))
        l_hand = v_add(sup_world, pump)
        pose = {
            "bob": bob, "lean": lean, "r_hand": r_hand, "l_hand": l_hand,
            "recoil": rec, "muzzle_flash": spec["flash"][f], "attach": "r",
            "r_hip": (0.0, -0.62, 3.85), "l_hip": (0.0, 0.62, 3.85),
            "r_ankle": (r_fwd, -0.70, 0.42), "l_ankle": (l_fwd, 0.70, 0.42),
        }
        return pose

    # slide / drum / atgm: both hands ride the weapon with recoil
    r_hand = (RIGHT_HAND[0] - rec, RIGHT_HAND[1], RIGHT_HAND[2] + 0.10 * rec)
    if mode == "atgm":
        # heavy two-hand brace, shoulders square
        r_fwd, l_fwd = 0.52, -0.52
    l_hand = (LEFT_HAND[0] - rec, LEFT_HAND[1], LEFT_HAND[2] + 0.10 * rec)
    return {
        "bob": bob, "lean": lean, "r_hand": r_hand, "l_hand": l_hand,
        "recoil": rec, "muzzle_flash": spec["flash"][f], "attach": "r",
        "r_hip": (0.0, -0.62, 3.85), "l_hip": (0.0, 0.62, 3.85),
        "r_ankle": (r_fwd, -0.70, 0.42), "l_ankle": (l_fwd, 0.70, 0.42),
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
    """Draw the protagonist (and optionally a held weapon) into an IsoCanvas.

    Returns (image, fx_info). fx_info carries muzzle_px and baked FX metadata
    (or None when no weapon is held).
    """
    spec = None
    w_offset = None
    fx_plan = []
    pose = None
    if weapon is not None:
        from weapons import WEAPONS
        spec = FIRE_ANIM.get(weapon) if cycle == "fire" else None
        wspec = next(s for s in WEAPONS if s[0] == weapon)
        _, _, _, _, builder, _, _ = wspec
        probe = IsoCanvas(16, 16, scale=1.0)
        w_anchors = builder(Model(probe, yaw=0.0, offset=(0, 0, 0)))
        if spec is not None:
            pose = _fire_pose(frame, w_anchors, yaw, weapon, spec)
        else:
            pose = _pose(cycle, frame, w_anchors, yaw)

        if pose["attach"] == "l":
            w_offset = v_sub(pose["l_hand"], rot_z(w_anchors["support"], yaw))
            if pose.get("r_hand") is None:
                grip_pos = v_add(rot_z(w_anchors["grip"], yaw), w_offset)
                pose["r_hand"] = v_add(grip_pos, pose.get("bolt_off", (0, 0, 0)))
        else:
            w_offset = v_sub(pose["r_hand"], rot_z(w_anchors["grip"], yaw))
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

    # --- Legs (2-bone IK) ---
    L1, L2 = 2.02, 1.86
    for hip, ankle, boot in (
        (pose["r_hip"], pose["r_ankle"], BOOTS),
        (pose["l_hip"], pose["l_ankle"], BOOTS),
    ):
        knee = solve_2bone(hip, ankle, L1, L2)
        toe = (ankle[0] + 0.62, ankle[1], 0.20 + max(0.0, ankle[2] - 0.42))
        _capsule(m, hip, knee, 0.52, 0.44, PANTS, pid=nid())
        _capsule(m, knee, ankle, 0.44, 0.33, PANTS, pid=nid())
        m.box(knee, (0.62, 0.58, 0.44), OLIVE, pid=nid())
        m.box((ankle[0] + 0.22, ankle[1], max(0.25, ankle[2] - 0.12)),
              (0.95, 0.62, 0.52), boot, pid=nid())
        m.box((ankle[0] + 0.12, ankle[1], max(0.18, ankle[2] - 0.40)),
              (1.05, 0.68, 0.16), RUBBER, pid=nid())

    # --- Backpack (behind torso, -X) ---
    m.box((-1.12, 0, 5.35 + bob), (0.72, 1.55, 1.85), TAN, pid=nid())
    m.box((-1.50, 0, 5.55 + bob), (0.18, 1.30, 0.95), OLIVE, pid=nid())
    m.cyl((-1.35, 0.55, 6.20 + bob), (-1.35, 0.55, 7.55 + bob), 0.06, 0.04, STEEL, sides=6, pid=nid())

    # --- Torso / tactical jacket ---
    m.ell((0, 0, 5.45 + bob), (0.85, 1.15, 1.28), JACKET, pid=nid())
    m.box((0.42, 0, 5.55 + bob), (0.72, 1.58, 1.55), OLIVE, pitch=lean, pid=nid())
    m.box((0.50, 0, 6.10 + bob), (0.50, 1.25, 0.26), GUNMETAL, pid=nid())
    m.box((0.35, 0, 5.55 + bob), (0.95, 0.28, 1.85), ACCENT, roll=28, pid=nid())
    m.box((0.05, 0, 4.45 + bob), (1.10, 1.65, 0.46), WOOD, pid=nid())
    m.box((0.20, 0, 4.45 + bob), (0.42, 0.55, 0.52), BRASS, pid=nid())
    for sy in (-0.92, 0.92):
        m.box((-0.05, sy, 4.35 + bob), (0.62, 0.42, 0.62), TAN, pid=nid())
    for sy in (-1.05, 1.05):
        m.box((0.02, sy, 6.10 + bob), (1.05, 0.72, 0.58), OLIVE, pitch=lean, pid=nid())

    # --- Head, hair, headband, eyes ---
    m.cyl((0, 0, 6.35 + bob), (0, 0, 6.75 + bob), 0.34, 0.34, SKIN, sides=8, pid=nid())
    head_c = (0.10 + 0.025 * lean, 0, 7.55 + bob)
    m.ell(head_c, (0.92, 0.86, 0.98), SKIN, pid=nid())
    m.ell((head_c[0] - 0.16, 0, head_c[2] + 0.30), (0.94, 0.90, 0.80), HAIR, pid=nid())
    m.box((head_c[0] + 0.18, 0, head_c[2] + 0.36), (0.55, 1.72, 0.24), GUNMETAL, pid=nid())
    m.box((head_c[0] + 0.48, 0, head_c[2] + 0.36), (0.10, 1.40, 0.18), ACCENT, pid=nid())
    m.box((head_c[0] - 0.10, -0.90, head_c[2] + 0.10), (0.35, 0.18, 0.42), GLASS, pid=nid())

    # --- Arms (2-bone IK to grip & support hands) ---
    r_sh = (-0.05, -1.05, 6.02 + bob)
    l_sh = (-0.05, 1.05, 6.02 + bob)
    r_el = solve_arm(r_sh, pose["r_hand"], 1.60, 1.42, -1)
    l_el = solve_arm(l_sh, pose["l_hand"], 1.60, 1.42, +1)
    for sh, el, hand in ((r_sh, r_el, pose["r_hand"]), (l_sh, l_el, pose["l_hand"])):
        _capsule(m, sh, el, 0.46, 0.38, JACKET, pid=nid())
        _capsule(m, el, hand, 0.38, 0.31, JACKET, pid=nid())
        m.ell(el, (0.40, 0.40, 0.40), OLIVE, pid=nid())
        m.ell(hand, (0.36, 0.36, 0.34), RUBBER, pid=nid())

    # --- Weapon (same Z-buffer: true depth interleaving with hands/body) ---
    receiver_px = drum_px = rear_px = None
    if weapon is not None:
        from weapons import render_weapon
        render_weapon(weapon, dir_name=dir_name_for_yaw(yaw),
                      scale=weapon_render_scale(weapon), cv=cv,
                      offset=w_offset)
        receiver_px = cv.project(v_add(rot_z(w_anchors["grip"], yaw), w_offset))[:2]
        drum_px = cv.project(v_add(rot_z((1.15, 0, 0.10), yaw), w_offset))[:2]
        rear_px = cv.project(v_add(rot_z((-1.9, 0, 0.55), yaw), w_offset))[:2]
        muzzle_px = cv.project(muzzle_world)[:2]
        if spec is not None:
            f = frame % spec["n"]
            fxv = facing_vec(yaw)
            if spec["flash"][f]:
                fx_plan.append(("flash", muzzle_px, spec["flash_s"]))
            if "casing" in spec["fx"] and f <= 2:
                arc = [(3, -7), (10, -3), (15, 3), (19, 9)][f]
                cx = receiver_px[0] + arc[0] * (1 if fxv[0] >= 0 else -1) * abs(fxv[0]) if abs(fxv[0]) > 0.2 else receiver_px[0] + arc[0]
                cy = receiver_px[1] + arc[1]
                fx_plan.append(("casing", (int(cx), int(cy)), max(0.25, 1.0 - 0.3 * f)))
            if "heat" in spec["fx"] and f >= 2:
                t = 0.58 + 0.10 * (f - 2)
                hx = receiver_px[0] + (muzzle_px[0] - receiver_px[0]) * t
                hy = receiver_px[1] + (muzzle_px[1] - receiver_px[1]) * t
                fx_plan.append(("heat", (int(hx), int(hy))))
            if "backblast" in spec["fx"] and f == 0:
                fx_plan.append(("backblast", rear_px, 1.0))
            if "rocket" in spec["fx"] and 1 <= f <= 4:
                dist = {1: 16, 2: 46, 3: 84, 4: 126}[f]
                rx = muzzle_px[0] + fxv[0] / max(0.0001, math.hypot(*fxv)) * dist
                ry = muzzle_px[1] + fxv[1] / max(0.0001, math.hypot(*fxv)) * dist
                fx_plan.append(("rocket", (int(rx), int(ry)), fxv))
                for k in range(f):  # smoke puffs along the trail
                    d2 = dist * (k + 0.5) / (f + 0.5)
                    sx = muzzle_px[0] + fxv[0] / max(0.0001, math.hypot(*fxv)) * d2
                    sy = muzzle_px[1] + fxv[1] / max(0.0001, math.hypot(*fxv)) * d2
                    fx_plan.append(("smoke", (int(sx), int(sy)), 5 + k * 2))
            if "smoke" in spec["fx"] and f <= 2 and not any(p[0] == "rocket" for p in fx_plan):
                fx_plan.append(("smoke", muzzle_px, 6 + f))
            if "thump" in spec["fx"] and f == 0:
                fx_plan.append(("thump", muzzle_px))
            if spec["pose"] == "drum":
                ang = f * math.pi / 2

    # --- Eyes / face pixels (ZERO on back views N/NE/NW) ---
    img = cv.finish()
    dir_code = int(((yaw % 360) + 22.5) // 45) % 8
    if dir_code in (0, 1, 2, 3, 7):  # SE, S, SW, W, E -> visible face
        hx, hy, _ = cv.project(m.T(head_c))
        cx, cy = int(round(hx - 0.5)), int(round(hy - 0.5))
        eye_map = {
            0: [(cx + 1, cy + 1), (cx + 3, cy + 0)],   # SE: two eyes
            1: [(cx - 1, cy + 1), (cx + 2, cy + 1)],   # S: front pair
            2: [(cx - 3, cy + 0), (cx - 1, cy + 1)],   # SW
            3: [(cx - 2, cy + 3)],                     # W: left profile (cheek sliver)
            7: [(cx + 2, cy + 3)],                     # E: right profile (cheek sliver)
        }
        for ex, ey in eye_map[dir_code]:
            if 2 <= ex < cv.w - 2 and 2 <= ey < cv.h - 2:
                if img.getpixel((ex, ey))[3] > 0:
                    px = img.getpixel((ex, ey))[:3]
                    if px[0] > 100 and px[1] > 60:
                        img.putpixel((ex, ey), (24, 20, 30, 255))

    # --- Baked fire FX overlay ---
    if fx_plan:
        draw_fire_fx(img, fx_plan, yaw)

    fx_info = None
    if weapon is not None:
        fx_info = {
            "muzzle_px": [int(round(muzzle_px[0])), int(round(muzzle_px[1]))],
            "receiver_px": [int(round(receiver_px[0])), int(round(receiver_px[1]))],
            "frames": spec["n"] if spec is not None else 1,
        }
    return img, fx_info


def draw_fire_fx(img, fx_plan, yaw):
    """Draw baked muzzle FX (flash, casings, backblast, rocket, smoke, heat...)."""
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    OUT = (26, 21, 34, 255)
    for item in fx_plan:
        kind = item[0]
        if kind == "flash":
            _, (cx, cy), s = item
            draw_muzzle_flash(img, cx, cy, yaw, size=s)
        elif kind == "casing":
            _, (cx, cy), a = item
            d.point((cx, cy), fill=(212, 168, 84, int(255 * a)))
            d.point((cx + 1, cy), fill=(160, 122, 56, int(255 * a)))
        elif kind == "heat":
            _, (cx, cy) = item
            d.point((cx, cy), fill=(252, 174, 76, 210))
            d.point((cx + 1, cy), fill=(252, 116, 44, 170))
        elif kind == "backblast":
            _, (cx, cy), s = item
            r = int(10 * s)
            fxv = facing_vec(yaw)
            bx, by = cx - fxv[0] * r * 0.8, cy - fxv[1] * r * 0.8
            for rr, col, al in ((r + 8, (196, 188, 206), 120), (r, (232, 228, 240), 170), (r // 2, (255, 246, 214), 200)):
                d.ellipse((bx - rr, by - rr, bx + rr, by + rr), fill=col + (al,))
            for ang in range(8):
                a = ang * math.pi / 4
                d.line([(bx, by), (bx - fxv[0] * r * 1.2 + 4 * math.cos(a), by - fxv[1] * r * 1.2 + 4 * math.sin(a))],
                       fill=(220, 214, 230, 130), width=2)
        elif kind == "rocket":
            _, (cx, cy), fxv = item
            L = math.hypot(*fxv) or 1.0
            ux, uy = fxv[0] / L, fxv[1] / L
            d.polygon([(cx + ux * 6, cy + uy * 6), (cx - uy * 2, cy + ux * 2),
                       (cx - ux * 4, cy - uy * 4), (cx + uy * 2, cy - ux * 2)],
                      fill=(148, 156, 166, 255), outline=OUT)
            d.point((cx + ux * 8, cy + uy * 8), fill=(252, 174, 76, 255))
            d.point((cx + ux * 10, cy + uy * 10), fill=(255, 236, 180, 220))
        elif kind == "smoke":
            _, (cx, cy), r = item
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(176, 170, 188, 70))
            d.ellipse((cx - r // 2, cy - r // 2, cx + r // 2, cy + r // 2), fill=(206, 202, 214, 90))
        elif kind == "thump":
            _, (cx, cy) = item
            d.ellipse((cx - 14, cy - 10, cx + 14, cy + 10), outline=(252, 174, 76, 220), width=2)
            d.ellipse((cx - 7, cy - 5, cx + 7, cy + 5), outline=(255, 246, 214, 180), width=1)
        elif kind == "drumdot":
            _, (cx, cy), (ox, oy) = item
            d.point((cx + int(ox * 5), cy + int(oy * 3)), fill=(220, 176, 92, 255))


def draw_muzzle_flash(img, cx, cy, yaw, size=1.0):
    """Crisp pixel-art muzzle flash in warm amber/white with dark plum outline."""
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    length = 8 * size if yaw in (0, 45, 315) else 7 * size
    # FIXED: NE (270) previously fell through to dx=-1 (reversed)
    dx = 1 if yaw in (0, 270, 315) else (0 if yaw in (45, 225) else -1)
    dy = 1 if yaw in (0, 45, 90) else (0 if yaw in (135, 315) else -1)
    pts = []
    for i in range(12):
        a = 2 * math.pi * i / 12
        r = length if i % 3 == 0 else (length * 0.45 if i % 2 == 0 else length * 0.28)
        pts.append((cx + dx * (2 + r * math.cos(a)) + dy * (2 + r * math.cos(a)) * 0.4,
                    cy + dy * (2 + r * math.sin(a)) + dx * (2 + r * math.sin(a)) * 0.2))
    d.polygon(pts, fill=(252, 174, 76, 255), outline=(26, 21, 34, 255))
    d.ellipse((cx - 2, cy - 2, cx + 2, cy + 2), fill=(255, 246, 214, 255))


def dir_name_for_yaw(yaw):
    return {deg: name for name, deg in DIRS}[int(yaw) % 360]


def weapon_render_scale(weapon):
    from weapons import WEAPONS
    return next(s[5] for s in WEAPONS if s[0] == weapon)


def render_hero(dir_name="SE", cycle="idle", frame=0, weapon=None):
    yaw = dict(DIRS)[dir_name]
    cv = IsoCanvas(CELL, CELL, scale=SCALE, origin=ORIGIN)
    return draw_hero(cv, yaw, cycle, frame, weapon=weapon)
