"""
Clean-room 2.5D isometric map scene builder (CC0).

Builds a tiled arena with a prop kit (crates, barrels, sandbags, fences, lamps,
trees, rocks, ammo caches, medkit, weapon rack, target, grass, flag), y-sorted
sprites (true painter's-algorithm occlusion), and ambient walk effects:
heel-dust puffs, fading footprints, grass sway, lamp flicker, drifting leaves.

Outputs (pixel_arsenal/screenshots/):
  map_showcase.png        full arena, hero mid-walk (cropped 1280x720)
  map_walk_effects.png    close-up: dust puffs + footprints + grass sway
  map_missile_strike.png  ATGM vignette: backblast, rocket in flight, impact
  map_walk_SE.gif         24-frame walking loop with all ambient effects
"""

import math
import os
import sys

from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from iso_pixel import IsoCanvas
from weapons import Model, STEEL, GUNMETAL, POLYMER, RUBBER, OLIVE, TAN, WOOD, BRASS, ACCENT, GLASS, WHITE, RED

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "out")
SHOTS = os.path.join(ROOT, "screenshots")
os.makedirs(SHOTS, exist_ok=True)

TW, TH = 44, 22          # iso tile half-width / half-height
N = 16                   # map tiles per side
OX, OY = 700, 170        # tile (0,0) center on canvas
CW, CH = 1400, 1010

INK = (26, 21, 34)


def tile_px(i, j):
    return OX + (i - j) * TW, OY + (i + j) * TH


# ---------------------------------------------------------------- props ----
def make_prop(w, h, scale, build):
    """Render a prop with its ground pivot at (w//2, h-10)."""
    cv = IsoCanvas(w, h, scale=scale, origin=(w * 0.5, h - 10))
    build(Model(cv, yaw=0.0, offset=(0, 0, 0)))
    img = cv.finish()
    d = ImageDraw.Draw(img)
    return img, d


def prop_crate():
    def b(m):
        m.box((0, 0, 0.42), (1.15, 1.15, 0.84), WOOD)
        m.box((0, 0, 0.86), (1.19, 1.19, 0.10), TAN)
        m.box((0.30, 0, 0.44), (0.60, 1.19, 0.06), GUNMETAL)
    return make_prop(72, 60, 6.0, b)


def prop_crate_stack():
    def b(m):
        m.box((0, 0, 0.42), (1.15, 1.15, 0.84), WOOD)
        m.box((0, 0, 0.86), (1.19, 1.19, 0.10), TAN)
        m.box((-0.1, 0.1, 1.30), (0.95, 0.95, 0.72), WOOD, yaw=14)
        m.box((0.62, -0.30, 0.36), (0.90, 0.90, 0.70), WOOD, yaw=-10)
        m.box((0.62, -0.30, 0.74), (0.94, 0.94, 0.08), OLIVE, yaw=-10)
    return make_prop(96, 96, 6.0, b)


def prop_barrel():
    def b(m):
        m.cyl((0, 0, 0.08), (0, 0, 1.42), 0.52, 0.52, OLIVE, sides=10)
        m.cyl((0, 0, 0.46), (0, 0, 0.52), 0.55, 0.55, GUNMETAL, sides=10)
        m.cyl((0, 0, 0.98), (0, 0, 1.04), 0.55, 0.55, GUNMETAL, sides=10)
        m.cyl((0, 0, 1.42), (0, 0, 1.50), 0.46, 0.46, STEEL, sides=10)
    return make_prop(64, 64, 6.0, b)


def prop_sandbags():
    def b(m):
        for row, z in ((0, 0.30), (1, 0.86)):
            for k, oy in ((-1, -0.55), (0, 0.0), (1, 0.55)):
                m.ell((oy * 0.28 + (0.10 if row else -0.10), oy, z),
                      (0.50, 0.34, 0.30), TAN if (row + k) % 2 == 0 else OLIVE, rings=4, segs=8)
    return make_prop(120, 60, 6.0, b)


def prop_fence():
    def b(m):
        for px in (-0.9, 0.0, 0.9):
            m.cyl((px, 0, 0.05), (px, 0, 1.15), 0.09, 0.11, WOOD, sides=6)
        m.box((0, 0, 0.62), (2.1, 0.10, 0.14), WOOD)
        m.box((0, 0, 1.00), (2.1, 0.10, 0.14), WOOD)
    return make_prop(140, 60, 6.0, b)


def prop_lamp():
    def b(m):
        m.cyl((0, 0, 0.10), (0, 0, 3.05), 0.10, 0.14, GUNMETAL, sides=8)
        m.box((0, 0, 3.22), (0.56, 0.56, 0.34), GUNMETAL)
        m.box((0, 0, 3.06), (0.44, 0.44, 0.18), GLASS)
        m.box((0, 0, 0.14), (0.52, 0.52, 0.20), STEEL)
    return make_prop(56, 110, 6.0, b)


def prop_tree():
    def b(m):
        m.cyl((0, 0, 0.10), (0, 0, 1.30), 0.24, 0.32, WOOD, sides=7)
        m.ell((0, 0, 2.10), (1.30, 1.30, 0.95), OLIVE)
        m.ell((0.08, 0, 2.90), (1.02, 1.02, 0.80), OLIVE)
        m.ell((0.14, 0, 3.55), (0.66, 0.66, 0.62), OLIVE)
        m.ell((-0.30, 0.45, 2.55), (0.52, 0.52, 0.45), ACCENT, bias=0.2)
    return make_prop(140, 160, 6.0, b)


def prop_rock():
    def b(m):
        m.ell((0, 0, 0.42), (0.72, 0.60, 0.44), STEEL)
        m.ell((0.45, 0.20, 0.30), (0.40, 0.36, 0.30), STEEL)
    return make_prop(80, 56, 6.0, b)


def prop_ammo():
    def b(m):
        m.box((0, 0, 0.34), (1.05, 0.78, 0.68), OLIVE)
        m.box((0, 0, 0.70), (1.09, 0.82, 0.08), GUNMETAL)
        m.box((0.25, 0, 0.40), (0.30, 0.86, 0.12), BRASS)
        for sy in (-0.5, 0.5):
            m.box((0.55, sy, 0.30), (0.34, 0.22, 0.22), TAN)
    return make_prop(72, 56, 6.0, b)


def prop_medkit():
    def b(m):
        m.box((0, 0, 0.26), (0.78, 0.62, 0.50), WHITE)
        m.box((0, 0, 0.42), (0.60, 0.66, 0.10), RED)
        m.box((0, 0, 0.30), (0.18, 0.68, 0.34), RED)
    return make_prop(56, 44, 6.0, b)


def prop_target():
    img, d = make_prop(80, 120, 6.0, lambda m: (
        m.cyl((0, 0, 0.08), (0, 0, 1.30), 0.09, 0.11, WOOD, sides=6),
        m.box((0, 0, 1.85), (0.16, 1.30, 1.10), TAN),
        m.box((0, 0, 1.30), (0.20, 1.34, 0.14), WOOD),
    ))
    cx = img.width // 2 + 1
    cy = int(img.height - 10 - 1.85 * 6.0)
    for r, col in ((26, RED[3]), (18, WHITE[3]), (10, RED[2])):
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=col + (255,), width=2)
    return img


def prop_rack():
    def b(m):
        m.box((0, 0, 0.50), (1.9, 0.95, 0.16), WOOD)
        for sx in (-0.80, 0.80):
            m.box((sx, 0, 0.25), (0.14, 0.80, 0.50), STEEL)
        m.box((0, 0, 0.10), (1.7, 0.9, 0.14), WOOD)
    img, d = make_prop(120, 80, 6.0, b)
    gun = Image.open(os.path.join(OUT, "weapons", "assault_rifle", "SE.png")).convert("RGBA")
    gun = gun.resize((int(gun.width * 0.52), int(gun.height * 0.52)), Image.NEAREST)
    img.alpha_composite(gun, (img.width // 2 - gun.width // 2, img.height - 10 - int(0.60 * 6.0) - gun.height + 26))
    return img


def prop_flag():
    img, d = make_prop(64, 150, 6.0, lambda m: (
        m.cyl((0, 0, 0.10), (0, 0, 4.10), 0.09, 0.12, GUNMETAL, sides=8),
        m.box((0, 0, 0.18), (0.55, 0.55, 0.22), STEEL),
    ))
    top = (img.width // 2, int(img.height - 10 - 3.9 * 6.0))
    d.polygon([(top[0], top[1] + 2), (top[0] + 34, top[1] + 12), (top[0], top[1] + 24)],
              fill=ACCENT[3] + (255,), outline=INK + (255,))
    return img


def prop_grass():
    def b(m):
        for k, (ox, oy, r) in enumerate(((0, 0, 0.20), (0.22, 0.12, 0.16),
                                         (-0.20, 0.10, 0.17), (0.05, -0.18, 0.15))):
            m.cyl((ox, oy, 0.02), (ox * 1.8, oy * 1.8, 0.55 + 0.12 * k), r * 0.5, r,
                  OLIVE if k % 2 else TAN, sides=5)
    return make_prop(56, 48, 6.0, b)


PROPS = {
    "crate": prop_crate, "crate_stack": prop_crate_stack, "barrel": prop_barrel,
    "sandbags": prop_sandbags, "fence": prop_fence, "lamp": prop_lamp,
    "tree": prop_tree, "rock": prop_rock, "ammo": prop_ammo, "medkit": prop_medkit,
    "target": prop_target, "rack": prop_rack, "flag": prop_flag, "grass": prop_grass,
}
_PROP_CACHE = {}


def get_prop(name):
    if name not in _PROP_CACHE:
        r = PROPS[name]()
        _PROP_CACHE[name] = r[0] if isinstance(r, tuple) else r
    return _PROP_CACHE[name]


# ---------------------------------------------------------------- floor ----
def paint_floor(base, night=False):
    d = ImageDraw.Draw(base)
    if night:
        grass = ((34, 42, 52), (38, 47, 57))
        grass_edge = (24, 30, 38)
        dirt = ((62, 54, 50), (68, 60, 54))
        stone = ((56, 54, 72), (62, 60, 78))
        water = ((26, 46, 68), (30, 52, 76))
    else:
        grass = ((52, 74, 44), (58, 82, 48))
        grass_edge = (40, 58, 36)
        dirt = ((110, 86, 58), (118, 92, 62))
        stone = ((92, 90, 102), (100, 98, 110))
        water = ((44, 84, 116), (52, 96, 130))
    path_tiles = {(i, 7) for i in range(N)} | {(7, j) for j in range(N)}
    plaza = {(i, j) for i in (6, 7, 8) for j in (6, 7, 8)}
    pond = {(12 + k, 2 + q) for k in (0, 1) for q in (0, 1, 2)}
    for i in range(N):
        for j in range(N):
            cx, cy = tile_px(i, j)
            if (i, j) in pond:
                col = water[(i + j) % 2]
            elif (i, j) in plaza:
                col = stone[(i + j) % 2]
            elif (i, j) in path_tiles:
                col = dirt[(i + j) % 2]
            else:
                col = grass[(i + j) % 2]
            pts = [(cx - TW, cy), (cx, cy - TH), (cx + TW, cy), (cx, cy + TH)]
            outline = grass_edge if (i, j) not in pond else (24, 46, 66) if night else (34, 66, 92)
            d.polygon(pts, fill=col, outline=outline)
    # pond rim highlight + plaza border
    for (i, j) in pond:
        cx, cy = tile_px(i, j)
        d.line([(cx - TW + 2, cy), (cx, cy - TH + 2)], fill=(120, 168, 196), width=1)
    for (i, j) in plaza:
        if i in (6, 8) or j in (6, 8):
            cx, cy = tile_px(i, j)
            d.polygon([(cx - TW + 2, cy), (cx, cy - TH + 2), (cx + TW - 2, cy), (cx, cy + TH - 2)],
                      outline=(128, 126, 138))


def shadow(base, cx, cy, rx, ry, alpha=100):
    s = Image.new("RGBA", (int(rx * 2 + 8), int(ry * 2 + 8)), (0, 0, 0, 0))
    dd = ImageDraw.Draw(s)
    dd.ellipse((4, 4, 4 + rx * 2, 4 + ry * 2), fill=(8, 6, 12, alpha))
    s = s.filter(ImageFilter.GaussianBlur(1.0))
    base.alpha_composite(s, (int(cx - s.width / 2), int(cy - s.height / 2)))


def glow(base, cx, cy, r, color, alpha=80):
    g = Image.new("RGBA", (r * 2 + 8, r * 2 + 8), (0, 0, 0, 0))
    dd = ImageDraw.Draw(g)
    for i, a in ((1.0, alpha), (0.62, alpha * 2 // 3), (0.32, alpha // 3)):
        rr = r * i
        dd.ellipse((r + 4 - rr, r + 4 - rr, r + 4 + rr, r + 4 + rr), fill=color + (a,))
    g = g.filter(ImageFilter.GaussianBlur(2))
    base.alpha_composite(g, (int(cx - g.width / 2), int(cy - g.height / 2)))


# ------------------------------------------------------------ entities ----
HERO_PIVOT = (70, 105)  # ground pivot inside the 140px hero cell

def blit_entity(cv, img, gx, gy, pivot=None):
    px, py = pivot or (img.width // 2, img.height - 10)
    cv.alpha_composite(img, (int(gx - px), int(gy - py)))


def tint_red(img):
    px = img.load()
    out = img.copy()
    po = out.load()
    for y in range(img.height):
        for x in range(img.width):
            r, g, b, a = px[x, y]
            if a:
                po[x, y] = (min(255, int(r * 1.45 + 14)), int(g * 0.42), int(b * 0.46), a)
    return out


PROP_LAYOUT = [
    # (tile_i, tile_j, prop, y_bias)
    (3, 3, "tree", 0), (12, 11, "tree", 0), (2, 12, "tree", 0), (13, 2, "tree", 0),
    (1, 6, "crate_stack", 0), (6, 1, "crate", 0), (9, 12, "crate", 0), (12, 9, "crate_stack", 0),
    (5, 9, "barrel", 0), (9, 5, "barrel", 0), (10, 6, "barrel", 0), (4, 10, "barrel", 0),
    (8, 3, "sandbags", 0), (3, 8, "sandbags", 0), (10, 10, "sandbags", 0),
    (2, 4, "fence", 0), (4, 2, "fence", 0), (11, 13, "fence", 0), (13, 11, "fence", 0),
    (6, 4, "lamp", 0), (4, 6, "lamp", 0), (9, 8, "lamp", 0), (11, 4, "lamp", 0),
    (1, 10, "rock", 0), (11, 1, "rock", 0), (14, 7, "rock", 0),
    (6, 10, "ammo", 0), (10, 3, "ammo", 0), (8, 11, "medkit", 0), (5, 5, "medkit", 0),
    (7, 10, "rack", 0), (10, 7, "target", 0),
    (1, 1, "flag", 0),
    (2, 9, "grass", 0), (9, 2, "grass", 0), (5, 11, "grass", 0), (11, 6, "grass", 0),
    (3, 5, "grass", 0), (6, 12, "grass", 0), (12, 5, "grass", 0), (8, 8, "grass", 0),
    (4, 4, "grass", 0), (2, 2, "grass", 0), (13, 9, "grass", 0),
]


def build_world(t, walk_frame, hero_tile, hero_dir_frames="walk_assault_rifle",
                fire_frames=None, rocket=None, night=False):
    """Compose one frame of the world at time t (ambient anim) with the hero
    standing at hero_tile (float tile coords). Returns the full RGBA canvas."""
    cv = Image.new("RGBA", (CW, CH), (16, 14, 24, 255) if night else (24, 20, 34, 255))
    paint_floor(cv, night=night)
    d = ImageDraw.Draw(cv)

    hx, hy = tile_px(*hero_tile)

    # --- footprints layer (on the ground, under everything else) ---
    for (fx, fy, age) in FOOTPRINTS[-24:]:
        a = max(0, int(120 * (1 - age / 6.0)))
        if a <= 0:
            continue
        dd = ImageDraw.Draw(cv, "RGBA")
        dd.ellipse((fx - 7, fy - 3, fx + 7, fy + 3), fill=(30, 24, 20, a))

    # --- ground decals: capture pads ---
    for (i, j) in ((4, 7), (7, 4)):
        cx, cy = tile_px(i, j)
        d.polygon([(cx - 26, cy), (cx, cy - 13), (cx + 26, cy), (cx, cy + 13)],
                  outline=(247, 174, 76), width=2)

    # --- entities, y-sorted (painter's algorithm) ---
    ents = []
    for (i, j, name, ybias) in PROP_LAYOUT:
        px, py = tile_px(i, j)
        ents.append((i + j, name, px, py))
    # enemy scout (red tint) holding still near the target
    foe_img = tint_red(Image.open(os.path.join(OUT, "hero", "idle_assault_rifle", "NE_00.png")).convert("RGBA"))
    fx_tile = (11.6, 8.6)
    fpx, fpy = tile_px(*fx_tile)
    ents.append((sum(fx_tile), "__foe__", fpx, fpy))
    # hero
    ents.append((sum(hero_tile), "__hero__", hx, hy))

    ents.sort(key=lambda e: e[0])
    for key, name, px, py in ents:
        if name == "__hero__":
            shadow(cv, px, py + 2, 42, 16, 110)
            if fire_frames is not None:
                img = fire_frames
            else:
                img = Image.open(os.path.join(OUT, "hero", hero_dir_frames,
                                              "SE_%02d.png" % (walk_frame % 8))).convert("RGBA")
            blit_entity(cv, img, px, py, HERO_PIVOT)
        elif name == "__foe__":
            shadow(cv, px, py + 2, 36, 14, 90)
            blit_entity(cv, foe_img, px, py, HERO_PIVOT)
        else:
            img = get_prop(name)
            ox = 0
            if name == "grass":
                dist = math.hypot(px - hx, py - hy)
                if dist < 3.0 * TW:
                    phase = (walk_frame % 8) / 8 * 2 * math.pi
                    ox = int(round(1.6 * math.sin(phase + px)))
            shadow(cv, px, py + 1, img.width // 3, img.height // 8, 70)
            blit_entity(cv, img, px + ox, py)
            if name == "lamp":
                flicker = 0.75 + 0.25 * math.sin(t * 1.7 + px)
                if night:
                    glow(cv, px, py - int(3.1 * 6.0), 46, (255, 214, 140), int(130 * flicker))
                    dd = ImageDraw.Draw(cv, "RGBA")
                    dd.ellipse((px - 58, py - 30, px + 58, py + 30), fill=(255, 214, 140, 42))
                else:
                    glow(cv, px, py - int(3.1 * 6.0), 30, (255, 214, 140), int(70 * flicker))

    # --- dust puffs at the hero's heels on foot-strike frames ---
    if fire_frames is None and walk_frame % 8 in (3, 7):
        side = 1 if walk_frame % 8 == 3 else -1
        for k in range(3):
            r = 3 + k * 2
            a = 90 - k * 25
            dx = -side * (6 + k * 5)
            d2 = ImageDraw.Draw(cv, "RGBA")
            d2.ellipse((hx + dx - r, hy + 2 - r // 2, hx + dx + r, hy + 2 + r // 2),
                       fill=(150, 132, 110, a))

    # --- rocket projectile + trail (map-level FX) ---
    if rocket is not None:
        (rx, ry), prog = rocket
        trail = [(rx - (rx - ROCKET_FROM[0]) * u, ry - (ry - ROCKET_FROM[1]) * u)
                 for u in (0.15, 0.35, 0.55, 0.75) if u < prog]
        for k, (tx, ty) in enumerate(trail):
            r = 4 + k
            d.ellipse((tx - r, ty - r, tx + r, ty + r), fill=(176, 170, 188, 60 + k * 12))
        d.polygon([(rx + 5, ry), (rx - 3, ry - 3), (rx - 5, ry), (rx - 3, ry + 3)],
                  fill=(148, 156, 166, 255), outline=INK + (255,))
        d.point((rx + 7, ry), fill=(252, 174, 76, 255))
        glow(cv, rx, ry, 10, (252, 174, 76), 70)

    # --- drifting leaves / embers (fireflies at night) ---
    for k in range(7):
        lx = (90 + k * 260 + t * (14 + 5 * k)) % (CW - 80) + 40
        ly = (150 + (k * 173) % 600 + 12 * math.sin(t * 0.9 + k))
        if night:
            pulse = 0.6 + 0.4 * math.sin(t * 2.2 + k * 1.3)
            glow(cv, lx, ly, 5, (232, 226, 140), int(150 * pulse))
            d.ellipse((lx - 1, ly - 1, lx + 1, ly + 1), fill=(255, 246, 200, 255))
        else:
            d.ellipse((lx - 2, ly - 1, lx + 2, ly + 1), fill=(150, 142, 84, 160))

    return cv


FOOTPRINTS = []
ROCKET_FROM = None


def render_walk_gif():
    global FOOTPRINTS
    from_tile, to_tile = (4, 2), (11, 9)
    frames_total = 24
    frames = []
    for f in range(frames_total):
        u = f / (frames_total - 1)
        tile = (from_tile[0] + (to_tile[0] - from_tile[0]) * u,
                from_tile[1] + (to_tile[1] - from_tile[1]) * u)
        births = [q for q in range(frames_total) if q % 8 in (3, 7)]
        FOOTPRINTS = []
        for k, b in enumerate(births):
            uu = b / (frames_total - 1)
            ti = from_tile[0] + (to_tile[0] - from_tile[0]) * uu
            tj = from_tile[1] + (to_tile[1] - from_tile[1]) * uu
            px, py = tile_px(ti, tj)
            side = 1 if b % 8 == 3 else -1
            age = f - b
            if 0 <= age <= 6:
                FOOTPRINTS.append((px + side * 9, py + side * 3, age))
        # future footprints invisible (age filter dropped them)
        cv = build_world(f, f, tile)
        small = cv.resize((int(CW * 0.46), int(CH * 0.46)), Image.NEAREST)
        frames.append(small.convert("P", palette=Image.ADAPTIVE, colors=64))
    frames[0].save(os.path.join(SHOTS, "map_walk_SE.gif"), save_all=True,
                   append_images=frames[1:], duration=150, loop=0, optimize=True)
    print("saved map_walk_SE.gif")


def render_showcase():
    global FOOTPRINTS
    tile = (7.4, 5.2)
    walk_frame = 6
    FOOTPRINTS = [(tile_px(6.2, 4.0)[0] + 9, tile_px(6.2, 4.0)[1] + 3, 1),
                  (tile_px(6.5, 4.3)[0] - 9, tile_px(6.5, 4.3)[1] - 3, 3)]
    cv = build_world(1.0, walk_frame, tile)
    crop = cv.crop((300, 130, 300 + 1280, 130 + 720))
    crop.convert("RGB").save(os.path.join(SHOTS, "map_showcase.png"), optimize=True)
    print("saved map_showcase.png")

    # close-up on the hero for the effects shot
    hx, hy = tile_px(*tile)
    crop2 = cv.crop((int(hx) - 420, int(hy) - 330, int(hx) + 420, int(hy) + 150))
    crop2.convert("RGB").save(os.path.join(SHOTS, "map_walk_effects.png"), optimize=True)
    print("saved map_walk_effects.png")


def render_missile_strike():
    global FOOTPRINTS, ROCKET_FROM
    hero_tile = (6.0, 8.2)
    target_tile = (10, 7)
    fire_img, fx = None, None
    # render the firing hero (frame 0: flash + backblast baked)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from hero import render_hero
    fire_img, fx = render_hero("SE", "fire", 0, "missile_launcher")
    hx, hy = tile_px(*hero_tile)
    tx, ty = tile_px(*target_tile)
    ROCKET_FROM = (hx + 95, hy - 60)
    prog = 0.45
    rx = ROCKET_FROM[0] + (tx - ROCKET_FROM[0]) * prog
    ry = ROCKET_FROM[1] + (ty - ROCKET_FROM[1]) * prog
    FOOTPRINTS = []
    cv = build_world(2.0, 0, hero_tile, fire_frames=fire_img,
                     rocket=((rx, ry), prog))
    # impact glow building up at the target
    glow(cv, tx, ty - 30, 26, (252, 174, 76), 90)
    d = ImageDraw.Draw(cv)
    for ang in range(10):
        a = ang * math.pi / 5
        r1, r2 = 10 + 8 * (ang % 3), 24 + 12 * (ang % 2)
        d.line([(tx + r1 * math.cos(a), ty - 30 + r1 * math.sin(a)),
                (tx + r2 * math.cos(a), ty - 30 + r2 * math.sin(a))],
               fill=(252, 174, 76, 220), width=2)
    crop = cv.crop((int(hx) - 480, int(hy) - 380, int(hx) - 480 + 1280, int(hy) - 380 + 720))
    crop.convert("RGB").save(os.path.join(SHOTS, "map_missile_strike.png"), optimize=True)
    print("saved map_missile_strike.png")


def render_night():
    global FOOTPRINTS
    tile = (7.4, 6.2)
    FOOTPRINTS = []
    cv = build_world(3.0, 0, tile, hero_dir_frames="idle_assault_rifle", night=True)
    hx, hy = tile_px(*tile)
    crop = cv.crop((int(hx) - 520, int(hy) - 420, int(hx) - 520 + 1280, int(hy) - 420 + 720))
    crop.convert("RGB").save(os.path.join(SHOTS, "map_night_showcase.png"), optimize=True)
    print("saved map_night_showcase.png")


if __name__ == "__main__":
    render_showcase()
    render_missile_strike()
    render_night()
    render_walk_gif()
