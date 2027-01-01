"""
Clean-room 2.5D isometric weapon sprite models (CC0).

Local model axes: +X = muzzle / forward, +Y = right, +Z = up.
Facing yaw uses the same compass as the hero:
  0=SE, 45=S, 90=SW, 135=W, 180=NW, 225=N, 270=NE, 315=E.
"""

import math
from iso_pixel import IsoCanvas, rot_z, v_add

# 4-tone ramps: [shadow, dark, mid, light], light from upper-left
STEEL     = [(52, 60, 72), (86, 98, 114), (130, 146, 164), (182, 198, 214)]
GUNMETAL  = [(30, 34, 44), (50, 58, 72), (76, 88, 106), (112, 128, 148)]
POLYMER   = [(24, 24, 32), (40, 42, 52), (60, 64, 76), (88, 94, 108)]
RUBBER    = [(20, 20, 24), (34, 34, 40), (50, 50, 58), (72, 72, 82)]
OLIVE     = [(38, 48, 36), (60, 74, 54), (90, 108, 78), (126, 146, 108)]
TAN       = [(76, 56, 40), (114, 86, 60), (154, 122, 86), (196, 164, 122)]
WOOD      = [(56, 34, 24), (94, 56, 36), (136, 86, 54), (176, 122, 80)]
BRASS     = [(96, 68, 28), (146, 106, 42), (198, 152, 66), (240, 200, 104)]
ACCENT    = [(112, 48, 24), (168, 74, 30), (220, 116, 44), (252, 174, 76)]
GLASS     = [(28, 62, 78), (46, 106, 128), (78, 158, 180), (144, 216, 228)]
RED       = [(88, 22, 28), (148, 36, 44), (208, 60, 64), (250, 118, 112)]
WHITE     = [(104, 110, 120), (148, 156, 166), (194, 202, 212), (232, 238, 244)]

RAMP_NAMES = {
    "steel": STEEL, "gunmetal": GUNMETAL, "polymer": POLYMER, "rubber": RUBBER,
    "olive": OLIVE, "tan": TAN, "wood": WOOD, "brass": BRASS,
    "accent": ACCENT, "glass": GLASS, "red": RED, "white": WHITE,
}


class Model:
    """Collects 3D primitives in weapon-local space and projects at a given yaw."""

    def __init__(self, cv, yaw=0.0, offset=(0, 0, 0), pid_base=10):
        self.cv = cv
        self.yaw = yaw
        self.offset = offset
        self.pid = pid_base

    def T(self, p):
        r = rot_z(p, self.yaw)
        return v_add(r, self.offset)

    def next_pid(self):
        self.pid += 1
        return self.pid

    def box(self, center, size, ramp, yaw=0.0, pitch=0.0, roll=0.0, bias=0.0, pid=None):
        self.cv.box(self.T(center), size, ramp,
                    pid=pid if pid is not None else self.next_pid(),
                    yaw=self.yaw + yaw, pitch=pitch, roll=roll, bias=bias)

    def cyl(self, p0, p1, r0, r1=None, ramp=GUNMETAL, sides=10, cap=True, bias=0.0, pid=None):
        if r1 is None:
            r1 = r0
        self.cv.cylinder(self.T(p0), self.T(p1), r0, r1, ramp,
                         pid=pid if pid is not None else self.next_pid(),
                         sides=sides, cap=cap, bias=bias)

    def ell(self, center, radii, ramp, yaw=0.0, pitch=0.0, bias=0.0, pid=None, rings=8, segs=10):
        self.cv.ellipsoid(self.T(center), radii, ramp,
                          pid=pid if pid is not None else self.next_pid(),
                          yaw=self.yaw + yaw, pitch=pitch, bias=bias,
                          rings=rings, segs=segs)


def _pistol(m):
    # Slide + barrel
    m.box((0.85, 0, 0.55), (2.35, 0.62, 0.52), STEEL)
    m.cyl((1.9, 0, 0.55), (2.35, 0, 0.55), 0.20, 0.20, GUNMETAL, sides=8)
    m.box((0.55, 0, 0.18), (1.85, 0.54, 0.30), POLYMER)
    # Ejection port + sights
    m.box((0.55, 0.32, 0.60), (0.55, 0.05, 0.20), GUNMETAL)
    m.box((1.80, 0, 0.90), (0.22, 0.16, 0.24), GUNMETAL)
    m.box((-0.18, 0, 0.90), (0.26, 0.44, 0.20), GUNMETAL)
    # Grip, mag base, trigger guard
    m.box((-0.25, 0, -0.55), (0.72, 0.50, 1.40), RUBBER, pitch=-16)
    m.box((-0.42, 0, -1.30), (0.78, 0.54, 0.22), GUNMETAL, pitch=-16)
    m.box((0.35, 0, -0.25), (0.72, 0.20, 0.14), GUNMETAL)
    m.box((0.68, 0, -0.10), (0.16, 0.20, 0.34), GUNMETAL)
    m.box((-0.20, 0.27, -0.50), (0.44, 0.05, 0.85), TAN, pitch=-16)
    return {"muzzle": (2.40, 0, 0.55), "grip": (-0.25, 0, -0.55), "support": (0.70, 0, 0.10)}


def _smg(m):
    m.box((0.40, 0, 0.42), (2.35, 0.72, 0.72), POLYMER)
    m.box((0.40, 0, 0.85), (1.95, 0.42, 0.14), GUNMETAL)
    m.cyl((1.50, 0, 0.40), (2.95, 0, 0.40), 0.22, 0.22, STEEL, sides=8)
    m.cyl((2.80, 0, 0.40), (3.15, 0, 0.40), 0.28, 0.28, GUNMETAL, sides=8)
    m.box((0.10, 0, -0.82), (0.55, 0.48, 1.32), GUNMETAL, pitch=-8)
    m.box((-0.45, 0, -0.52), (0.58, 0.48, 1.05), RUBBER, pitch=-16)
    # Wire folding stock
    for sy in (-0.28, 0.28):
        m.box((-1.35, sy, 0.42), (1.45, 0.14, 0.14), GUNMETAL)
    m.box((-2.05, 0, 0.42), (0.18, 0.72, 0.75), RUBBER)
    m.box((-0.10, 0.38, 0.45), (1.30, 0.04, 0.30), OLIVE)
    m.box((2.55, 0, 0.78), (0.18, 0.14, 0.30), GUNMETAL)
    m.box((-0.30, 0, 1.02), (0.26, 0.34, 0.28), GUNMETAL)
    return {"muzzle": (3.20, 0, 0.40), "grip": (-0.45, 0, -0.52), "support": (1.35, 0, 0.18)}


def _shotgun(m):
    # Wood stock + receiver
    m.box((-1.65, 0, 0.06), (2.15, 0.62, 0.80), WOOD, pitch=-9)
    m.box((-0.40, 0, 0.42), (1.45, 0.72, 0.84), GUNMETAL)
    m.box((-0.42, 0.37, 0.46), (0.85, 0.04, 0.42), BRASS)
    # Barrel + under-tube + pump
    m.cyl((0.25, 0, 0.62), (3.65, 0, 0.62), 0.25, 0.24, STEEL, sides=8)
    m.cyl((0.25, 0, 0.16), (3.15, 0, 0.16), 0.19, 0.19, GUNMETAL, sides=8)
    m.cyl((3.50, 0, 0.62), (3.75, 0, 0.62), 0.29, 0.29, GUNMETAL, sides=8)
    m.box((1.45, 0, 0.16), (1.45, 0.74, 0.62), WOOD)
    for x in (1.05, 1.45, 1.85):
        m.box((x, 0, 0.16), (0.09, 0.78, 0.66), GUNMETAL)
    m.box((3.45, 0, 0.92), (0.16, 0.14, 0.18), BRASS)
    return {"muzzle": (3.80, 0, 0.62), "grip": (-0.90, 0, -0.30), "support": (1.45, 0, 0.35)}


def _assault_rifle(m):
    # Stock + buttpad
    m.box((-1.85, 0, 0.18), (1.75, 0.60, 0.80), POLYMER, pitch=-5)
    m.box((-2.72, 0, 0.14), (0.20, 0.64, 0.92), RUBBER, pitch=-5)
    # Receiver + handguard + top rail
    m.box((-0.35, 0, 0.48), (2.10, 0.78, 0.86), GUNMETAL)
    m.box((1.55, 0, 0.48), (1.55, 0.68, 0.72), OLIVE)
    m.box((0.35, 0, 0.98), (2.90, 0.36, 0.14), GUNMETAL)
    for x in (1.05, 1.45, 1.85):
        m.box((x, 0.36, 0.48), (0.16, 0.04, 0.42), GUNMETAL)
    # Barrel + muzzle brake
    m.cyl((2.25, 0, 0.50), (3.80, 0, 0.50), 0.20, 0.20, STEEL, sides=8)
    m.cyl((3.60, 0, 0.50), (4.05, 0, 0.50), 0.28, 0.28, GUNMETAL, sides=8)
    # Curved magazine (3 stepped segments)
    for i, (x, z) in enumerate(((0.20, -0.35), (0.35, -0.85), (0.55, -1.32))):
        m.box((x, 0, z), (0.58, 0.46, 0.58), GUNMETAL, pitch=-8 - i * 6)
    m.box((-0.60, 0, -0.48), (0.58, 0.48, 1.12), RUBBER, pitch=-16)
    # Optic
    m.box((-0.05, 0, 1.22), (0.95, 0.48, 0.40), POLYMER)
    m.box((0.44, 0, 1.22), (0.08, 0.36, 0.30), GLASS)
    m.box((2.55, 0, 1.05), (0.18, 0.14, 0.32), GUNMETAL)
    m.box((-0.35, 0.40, 0.50), (0.85, 0.04, 0.24), ACCENT)
    return {"muzzle": (4.10, 0, 0.50), "grip": (-0.60, 0, -0.48), "support": (1.55, 0, 0.20)}


def _sniper_rifle(m):
    # Thumbhole stock + cheek rest
    m.box((-2.05, 0, 0.14), (2.40, 0.64, 0.86), OLIVE, pitch=-4)
    m.box((-1.55, 0, 0.64), (1.20, 0.58, 0.28), TAN)
    m.box((-3.22, 0, 0.10), (0.20, 0.68, 0.98), RUBBER, pitch=-4)
    # Receiver + heavy free-float barrel
    m.box((-0.30, 0, 0.48), (1.90, 0.76, 0.82), GUNMETAL)
    m.cyl((0.60, 0, 0.52), (4.55, 0, 0.52), 0.24, 0.22, STEEL, sides=9)
    m.cyl((4.25, 0, 0.52), (4.90, 0, 0.52), 0.34, 0.34, GUNMETAL, sides=9)
    # Scope + mounts + lens
    m.box((-0.25, 0, 1.04), (0.24, 0.42, 0.34), GUNMETAL)
    m.box((0.75, 0, 1.04), (0.24, 0.42, 0.34), GUNMETAL)
    m.cyl((-1.05, 0, 1.42), (1.10, 0, 1.42), 0.32, 0.32, POLYMER, sides=10)
    m.cyl((1.05, 0, 1.42), (1.22, 0, 1.42), 0.36, 0.36, GUNMETAL, sides=10)
    m.cyl((1.20, 0, 1.42), (1.24, 0, 1.42), 0.28, 0.28, GLASS, sides=10)
    m.cyl((-1.22, 0, 1.42), (-1.05, 0, 1.42), 0.28, 0.28, GUNMETAL, sides=10)
    # Bolt handle, mag, grip, bipod
    m.cyl((-0.75, 0.38, 0.50), (-0.75, 0.92, 0.50), 0.10, 0.10, STEEL, sides=6)
    m.box((-0.05, 0, -0.35), (0.68, 0.46, 0.62), GUNMETAL)
    m.box((-0.75, 0, -0.50), (0.56, 0.46, 1.10), RUBBER, pitch=-16)
    for sy in (-0.30, 0.30):
        m.cyl((2.50, sy, 0.12), (2.85, sy * 2.4, -1.45), 0.09, 0.07, GUNMETAL, sides=6)
    return {"muzzle": (4.95, 0, 0.52), "grip": (-0.75, 0, -0.50), "support": (2.10, 0, 0.25)}


def _lmg(m):
    # Heavy stock + receiver + feed cover
    m.box((-2.05, 0, 0.12), (2.00, 0.74, 0.96), POLYMER, pitch=-3)
    m.box((-3.02, 0, 0.10), (0.22, 0.78, 1.06), RUBBER)
    m.box((-0.40, 0, 0.52), (2.65, 0.96, 1.06), GUNMETAL)
    m.box((-0.40, 0, 1.12), (1.90, 0.80, 0.22), OLIVE)
    m.box((-0.40, 0.42, 0.56), (1.35, 0.04, 0.30), ACCENT)
    # Perforated barrel shroud
    m.cyl((0.90, 0, 0.58), (3.35, 0, 0.58), 0.40, 0.40, POLYMER, sides=10)
    for x in (1.30, 1.85, 2.40, 2.95):
        m.box((x, 0.38, 0.62), (0.24, 0.05, 0.22), GUNMETAL)
    m.cyl((3.30, 0, 0.58), (4.25, 0, 0.58), 0.20, 0.20, STEEL, sides=8)
    m.cyl((4.05, 0, 0.58), (4.40, 0, 0.58), 0.28, 0.28, GUNMETAL, sides=8)
    # Box drum mag + brass belt
    m.box((0.05, 0, -0.92), (1.45, 0.86, 1.28), OLIVE)
    m.box((0.05, 0.45, -0.35), (1.10, 0.06, 0.22), BRASS)
    for x in (-0.35, 0.05, 0.45):
        m.box((x, 0.49, -0.35), (0.16, 0.05, 0.26), ACCENT)
    # Carry handle, grip, bipod
    m.box((0.10, 0, 1.40), (1.10, 0.28, 0.24), RUBBER)
    m.box((-0.70, 0, -0.50), (0.58, 0.48, 1.10), RUBBER, pitch=-16)
    for sy in (-0.32, 0.32):
        m.cyl((2.75, sy, 0.15), (2.95, sy * 2.4, -1.35), 0.09, 0.07, GUNMETAL, sides=6)
    return {"muzzle": (4.45, 0, 0.58), "grip": (-0.70, 0, -0.50), "support": (1.65, 0, 0.20)}


def _grenade_launcher(m):
    m.box((-1.55, 0, 0.12), (1.55, 0.60, 0.80), POLYMER, pitch=-4)
    m.box((-0.45, 0, 0.46), (1.55, 0.80, 0.82), OLIVE)
    # 6-shot revolving drum
    m.cyl((0.45, 0, 0.46), (1.55, 0, 0.46), 0.72, 0.72, GUNMETAL, sides=12)
    for i in range(6):
        a = 2 * math.pi * i / 6
        yy, zz = 0.46 * math.cos(a), 0.46 * math.sin(a)
        m.cyl((0.42, yy, 0.46 + zz), (1.58, yy, 0.46 + zz), 0.15, 0.15, STEEL, sides=6, cap=True)
    # Heavy barrel + muzzle bell + hazard band
    m.cyl((1.45, 0, 0.46), (3.45, 0, 0.46), 0.36, 0.36, GUNMETAL, sides=10)
    m.cyl((2.55, 0, 0.46), (2.85, 0, 0.46), 0.40, 0.40, ACCENT, sides=10)
    m.cyl((3.25, 0, 0.46), (3.60, 0, 0.46), 0.46, 0.46, POLYMER, sides=10)
    m.box((-0.50, 0, -0.50), (0.56, 0.48, 1.08), RUBBER, pitch=-16)
    m.box((0.05, 0, 1.10), (0.75, 0.34, 0.52), GUNMETAL)
    m.box((0.44, 0, 1.15), (0.07, 0.26, 0.34), GLASS)
    return {"muzzle": (3.65, 0, 0.46), "grip": (-0.50, 0, -0.50), "support": (1.55, 0, 0.20)}


def _missile_launcher(m):
    # Flared rear exhaust cone + long tube + reinforcement bands
    m.cyl((-4.10, 0, 0.62), (-2.90, 0, 0.62), 0.56, 0.86, GUNMETAL, sides=12)
    m.cyl((-2.95, 0, 0.62), (3.55, 0, 0.62), 0.84, 0.84, OLIVE, sides=12)
    for x in (-2.0, -0.6, 1.2, 2.9):
        m.cyl((x - 0.12, 0, 0.62), (x + 0.12, 0, 0.62), 0.90, 0.90, GUNMETAL, sides=12)
    for x in (0.25, 0.58):
        m.cyl((x - 0.10, 0, 0.62), (x + 0.10, 0, 0.62), 0.88, 0.88, ACCENT, sides=12)
    # Missile warhead peeking from the muzzle + 4 fins
    m.cyl((3.40, 0, 0.62), (4.15, 0, 0.62), 0.74, 0.62, STEEL, sides=10)
    m.cyl((4.10, 0, 0.62), (4.85, 0, 0.62), 0.62, 0.14, ACCENT, sides=10)
    for deg in (0, 90, 180, 270):
        m.box((3.55, 0, 0.62), (0.78, 0.10, 1.85), GUNMETAL, roll=deg)
    # Optical sight unit + antenna + hazard stripe
    m.box((0.20, 0, 1.75), (1.35, 0.62, 0.62), POLYMER)
    m.box((0.90, 0, 1.75), (0.10, 0.44, 0.44), GLASS)
    m.cyl((-0.30, 0.22, 2.05), (-0.30, 0.22, 2.85), 0.05, 0.04, STEEL, sides=6)
    # Shoulder pad, grips, trigger, bipod
    m.box((-1.75, 0, 1.55), (1.10, 0.92, 0.34), TAN)
    m.box((-1.05, 0, -0.42), (0.55, 0.46, 1.12), RUBBER, pitch=-14)
    m.box((1.30, 0, -0.42), (0.55, 0.46, 1.12), RUBBER, pitch=-14)
    for sy in (-0.35, 0.35):
        m.cyl((2.50, sy, -0.10), (2.75, sy * 2.2, -1.55), 0.09, 0.07, GUNMETAL, sides=6)
    return {"muzzle": (4.90, 0, 0.62), "grip": (-1.05, 0, -0.42), "support": (1.30, 0, -0.42)}


WEAPONS = [
    ("pistol",          "Pistol",           "9mm sidearm",            3.55, _pistol,          9.0, 96),
    ("smg",             "Submachine Gun",   "Compact automatic",      5.20, _smg,             8.4, 104),
    ("shotgun",         "Shotgun",          "Pump-action 12g",        5.50, _shotgun,         7.8, 104),
    ("assault_rifle",   "Assault Rifle",    "Standard service rifle", 6.70, _assault_rifle,   7.6, 112),
    ("sniper_rifle",    "Sniper Rifle",     "Long-range precision",   8.10, _sniper_rifle,    7.0, 120),
    ("lmg",             "Light Machine Gun","Squad automatic",        7.40, _lmg,             7.0, 120),
    ("grenade_launcher","Grenade Launcher", "6-shot 40mm drum",       5.25, _grenade_launcher,7.8, 112),
    ("missile_launcher","Missile Launcher", "Shoulder-fired ATGM",    9.00, _missile_launcher,6.2, 128),
]

DIRS = [
    ("SE", 0), ("S", 45), ("SW", 90), ("W", 135),
    ("NW", 180), ("N", 225), ("NE", 270), ("E", 315),
]


def render_weapon(name, dir_name="SE", cell=None, scale=None, offset=(0, 0, 0), cv=None):
    """Render one weapon sprite at a compass direction; returns (image, anchors, canvas)."""
    spec = next(s for s in WEAPONS if s[0] == name)
    _, _, _, _, builder, def_scale, def_cell = spec
    scale = scale or def_scale
    cell = cell or def_cell
    yaw = dict(DIRS)[dir_name]
    own_cv = cv is None
    if own_cv:
        cv = IsoCanvas(cell, cell, scale=scale, origin=(cell * 0.5, cell * 0.56))
    anchors = builder(Model(cv, yaw=yaw, offset=offset))
    img = cv.finish() if own_cv else None
    return img, anchors, cv
