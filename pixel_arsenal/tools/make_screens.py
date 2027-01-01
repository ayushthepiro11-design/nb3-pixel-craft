"""
Compose deterministic 'game screenshots' (1280x720) from the exported
sprite pack — a mock third-person iso shooter built on pixel_arsenal assets.

Outputs to pixel_arsenal/screenshots/:
  gameplay_patrol.png   - arena, hero walking, pickups, enemy, full HUD
  gameplay_combat.png   - firing shot: muzzle flash, tracer, damage numbers
  arsenal_loadout.png   - inventory / weapon rack screen
  title_screen.png      - title screen with cast lineup

Everything is drawn from out/*.png sprites + PIL primitives. Deterministic.
"""

import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "out")
SHOTS = os.path.join(ROOT, "screenshots")
os.makedirs(SHOTS, exist_ok=True)

W, H = 1280, 720
FONT_DIR = "/usr/share/fonts/truetype/dejavu"
BIG = ImageFont.truetype(os.path.join(FONT_DIR, "DejaVuSans-Bold.ttf"), 58)
MED = ImageFont.truetype(os.path.join(FONT_DIR, "DejaVuSans-Bold.ttf"), 22)
SMALL = ImageFont.truetype(os.path.join(FONT_DIR, "DejaVuSans.ttf"), 15)
TINY = ImageFont.truetype(os.path.join(FONT_DIR, "DejaVuSans.ttf"), 12)

INK = (16, 12, 22)
AMBER = (247, 174, 76)
WHITE = (238, 232, 246)


def sprite(path, scale=1.0):
    img = Image.open(os.path.join(OUT, path)).convert("RGBA")
    if scale != 1.0:
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))),
                         Image.NEAREST)
    return img


def paste(canvas, img, cx, bottom_y):
    """Paste centered horizontally, anchored at bottom (feet) position."""
    canvas.alpha_composite(img, (int(cx - img.width / 2), int(bottom_y - img.height)))


def shadow(canvas, cx, cy, rx, ry, alpha=110):
    s = Image.new("RGBA", (int(rx * 2 + 8), int(ry * 2 + 8)), (0, 0, 0, 0))
    d = ImageDraw.Draw(s)
    d.ellipse((4, 4, 4 + rx * 2, 4 + ry * 2), fill=(8, 6, 12, alpha))
    s = s.filter(ImageFilter.GaussianBlur(1.2))
    canvas.alpha_composite(s, (int(cx - s.width / 2), int(cy - s.height / 2)))


def glow(canvas, cx, cy, r, color, alpha=70):
    g = Image.new("RGBA", (r * 2 + 4, r * 2 + 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(g)
    for i, a in ((1.0, alpha), (0.66, alpha // 2), (0.36, alpha // 3)):
        rr = r * i
        d.ellipse((r + 2 - rr, r + 2 - rr, r + 2 + rr, r + 2 + rr), fill=color + (a,))
    g = g.filter(ImageFilter.GaussianBlur(2))
    canvas.alpha_composite(g, (int(cx - g.width / 2), int(cy - g.height / 2)))


def iso_tile_poly(cx, cy, w, h):
    return [(cx - w, cy), (cx, cy - h), (cx + w, cy), (cx, cy + h)]


def arena_floor(canvas, ox, oy, n=13, w=44, h=22):
    d = ImageDraw.Draw(canvas)
    tiles = {"plain_a": (44, 42, 56), "plain_b": (50, 48, 63),
             "edge": (32, 30, 42), "accent": (66, 56, 40), "pad": (108, 82, 38)}
    for i in range(n):
        for j in range(n):
            cx = ox + (i - j) * w
            cy = oy + (i + j) * h
            border = i in (0, n - 1) or j in (0, n - 1)
            if (i, j) in ((4, 9), (9, 4), (6, 6)):
                fill = tiles["pad"]
            elif (i + j) % 7 == 3:
                fill = tiles["accent"]
            elif border:
                fill = tiles["edge"]
            else:
                fill = tiles["plain_a"] if (i + j) % 2 == 0 else tiles["plain_b"]
            d.polygon(iso_tile_poly(cx, cy, w, h), fill=fill,
                      outline=(24, 22, 32) if not border else (22, 20, 30))
    # corner pillars for depth
    for (i, j) in ((0, 0), (n - 1, 0), (0, n - 1), (n - 1, n - 1)):
        cx = ox + (i - j) * w
        cy = oy + (i + j) * h
        ph = 64
        d.polygon([(cx - w, cy), (cx, cy - h), (cx + w, cy), (cx, cy + h)], fill=(58, 52, 68))
        d.polygon([(cx - w, cy - ph), (cx, cy - h - ph), (cx + w, cy - ph), (cx, cy + h - ph)],
                  fill=(74, 66, 86))
        for px, py, pz in ((cx - w, cy, 0), (cx, cy + h, 0), (cx + w, cy, 0)):
            d.line([(px, py), (px, py - ph)], fill=(40, 36, 52))
        d.polygon([(cx, cy + h - ph), (cx + w, cy - ph), (cx, cy - h - ph), (cx, cy + h - ph)],
                  fill=(50, 45, 62))


def enemy_scout(scale=1.15):
    img = sprite("hero/idle_assault_rifle/SE_00.png", scale)
    px = img.load()
    for y in range(img.height):
        for x in range(img.width):
            r, g, b, a = px[x, y]
            if a:
                px[x, y] = (min(255, int(r * 1.45 + 14)), int(g * 0.42), int(b * 0.46), a)
    return img


def text(canvas, xy, s, font, fill=WHITE, anchor=None, outline=True):
    d = ImageDraw.Draw(canvas)
    if outline:
        ox, oy = xy
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, 1), (1, -1), (-1, 1)):
            d.text((ox + dx, oy + dy), s, font=font, fill=INK, anchor=anchor)
    d.text(xy, s, font=font, fill=fill, anchor=anchor)


def backdrop(canvas, top=(34, 26, 52), bottom=(17, 13, 26)):
    d = ImageDraw.Draw(canvas)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=(int(top[0] + (bottom[0] - top[0]) * t),
                                       int(top[1] + (bottom[1] - top[1]) * t),
                                       int(top[2] + (bottom[2] - top[2]) * t)))
    # faint stars
    pts = [(137, 71, 3), (311, 44, 2), (522, 90, 2), (733, 38, 3), (941, 77, 2),
           (1102, 52, 3), (1216, 96, 2), (233, 132, 2), (640, 61, 2), (860, 118, 2)]
    for x, y, r in pts:
        d.ellipse((x - r, y - r, x + r, y + r), fill=(188, 178, 214, 255))


def hud(canvas, hp=86, armor=54, ammo=24, reserve=90, weapon="ASSAULT RIFLE",
        score=12500, wave=3, selected=3):
    d = ImageDraw.Draw(canvas)

    # --- bottom-left: vitals ---
    d.rounded_rectangle((26, H - 118, 330, H - 26), 8, fill=(20, 16, 30, 230), outline=(70, 60, 92))
    d.text((44, H - 106), "SCOUT", font=MED, fill=WHITE)
    for k, (label, val, col) in enumerate((("HP", hp, (226, 78, 84)),
                                           ("AR", armor, (96, 160, 226)),
                                           ("XP", 62, (146, 206, 106)))):
        y0 = H - 74 + k * 16
        d.text((44, y0), label, font=TINY, fill=(150, 142, 170))
        d.rounded_rectangle((84, y0 + 2, 300, y0 + 12), 3, fill=(38, 33, 52))
        d.rounded_rectangle((84, y0 + 2, int(84 + (300 - 84) * val / 100), y0 + 12), 3, fill=col)

    # --- bottom-right: ammo ---
    d.rounded_rectangle((W - 300, H - 118, W - 26, H - 26), 8, fill=(20, 16, 30, 230), outline=(70, 60, 92))
    d.text((W - 284, H - 108), weapon, font=SMALL, fill=(160, 152, 178))
    d.text((W - 284, H - 82), "%d" % ammo, font=BIG, fill=AMBER)
    d.text((W - 168, H - 56), "/ %d" % reserve, font=MED, fill=WHITE)

    # --- bottom-center: hotbar with the 8 weapons ---
    icons = ["pistol", "smg", "shotgun", "assault_rifle", "sniper_rifle",
             "lmg", "grenade_launcher", "missile_launcher"]
    slot, gap = 58, 6
    x0 = (W - (slot * 8 + gap * 7)) // 2
    for k, wid in enumerate(icons):
        sx = x0 + k * (slot + gap)
        sel = k == selected
        d.rounded_rectangle((sx, H - 66, sx + slot, H - 8), 6,
                            fill=(30, 25, 44) if not sel else (74, 56, 28),
                            outline=AMBER if sel else (70, 60, 92), width=2 if sel else 1)
        ic = sprite("weapons/%s/SE.png" % wid)
        ic.thumbnail((slot - 14, 34), Image.NEAREST)
        canvas.alpha_composite(ic, (sx + (slot - ic.width) // 2, H - 50 - ic.height // 2))
        d.text((sx + slot - 12, H - 64), str(k + 1), font=TINY, fill=(140, 132, 162))

    # --- top-left: minimap ---
    mx, my, mr = 88, 88, 58
    d.ellipse((mx - mr, my - mr, mx + mr, my + mr), fill=(18, 15, 28, 220), outline=(70, 60, 92), width=2)
    d.ellipse((mx - 3, my - 3, mx + 3, my + 3), fill=AMBER)  # player
    for ex, ey, col in ((mx + 26, my - 18, (226, 78, 84)), (mx - 24, my + 22, (226, 78, 84)),
                        (mx + 8, my + 30, (146, 206, 106))):
        d.ellipse((ex - 3, ey - 3, ex + 3, ey + 3), fill=col)
    d.text((mx - mr, my + mr + 6), "SECTOR 7 — WAREHOUSE", font=TINY, fill=(150, 142, 170), anchor="ma")

    # --- top-right: score / wave ---
    d.rounded_rectangle((W - 234, 22, W - 26, 96), 8, fill=(20, 16, 30, 230), outline=(70, 60, 92))
    d.text((W - 218, 30), "WAVE %d" % wave, font=SMALL, fill=(160, 152, 178))
    d.text((W - 218, 52), "%07d" % score, font=MED, fill=WHITE)

    # --- top-center: objective ---
    text(canvas, (W // 2, 24), "ELIMINATE HOSTILES  2 / 5", SMALL, fill=(200, 192, 214), anchor="ma")


def screenshot_patrol():
    cv = Image.new("RGBA", (W, H))
    backdrop(cv)
    arena_floor(cv, W // 2, 430)
    d = ImageDraw.Draw(cv)

    # pickups on pads (pistol + shotgun + ammo), floating with glow
    for path, px_, py_, label, col in (
        ("weapons/shotgun/SE.png", 396, 466, "SHOTGUN", (146, 206, 106)),
        ("weapons/missile_launcher/SE.png", 884, 466, "LAUNCHER", (226, 78, 84)),
    ):
        ic = sprite(path, 0.9)
        bob = 4
        glow(cv, px_, py_ + 8, 26, col, 60)
        d.ellipse((px_ - 24, py_ - 12, px_ + 24, py_ + 12), outline=col, width=2)
        paste(cv, ic, px_, py_ - 12 + bob)
        text(cv, (px_, py_ + 20), label, TINY, fill=col, anchor="ma")

    # enemy scout (red-tinted) NE of center
    foe = enemy_scout(1.15)
    shadow(cv, 742, 328, 34, 14, 90)
    paste(cv, foe, 742, 352)
    d.ellipse((742 - 2, 258, 742 + 2, 258 + 4), fill=(226, 78, 84))
    text(cv, (742, 244), "RAIDER", TINY, fill=(240, 96, 96), anchor="ma")
    d.rounded_rectangle((742 - 24, 256, 742 + 24, 262), 2, fill=(40, 24, 30))
    d.rounded_rectangle((742 - 24, 256, 742 - 6, 262), 2, fill=(226, 78, 84))

    # hero mid-walk, SE, assault rifle
    hero = sprite("hero/walk_assault_rifle/SE_02.png", 1.35)
    shadow(cv, 612, 560, 44, 18, 110)
    paste(cv, hero, 612, 596)

    hud(cv)
    text(cv, (W // 2, H - 150), "[WASD] move   [SPACE] dodge   [LMB] fire   [1-8] weapons",
         TINY, fill=(140, 132, 162), anchor="ma")
    cv.convert("RGB").save(os.path.join(SHOTS, "gameplay_patrol.png"), optimize=True)
    print("saved gameplay_patrol.png")


def screenshot_combat():
    cv = Image.new("RGBA", (W, H))
    backdrop(cv)
    arena_floor(cv, W // 2, 430)
    d = ImageDraw.Draw(cv)

    # hero firing SE (frame 0 has the muzzle flash baked in)
    hero = sprite("hero/fire_assault_rifle/SE_00.png", 1.35)
    shadow(cv, 560, 566, 44, 18, 110)
    paste(cv, hero, 560, 600)
    muzzle = (560 - 140 * 1.35 // 2 + int(107 * 1.35), 600 - 140 * 1.35 + int(84 * 1.35))

    # enemy hit NE
    foe = enemy_scout(1.15)
    shadow(cv, 838, 342, 34, 14, 90)
    paste(cv, foe, 838, 366)
    chest = (830, 300)

    # tracer from muzzle to chest
    for wdt, col, alp in ((5, (255, 214, 140), 200), (3, (255, 246, 214), 230), (1, (255, 255, 255), 255)):
        d.line([muzzle, chest], fill=col + (alp,), width=wdt)

    # impact burst
    for ang in range(12):
        a = ang * math.pi / 6
        r1, r2 = 8 + 10 * (ang % 3), 22 + 14 * (ang % 2)
        d.line([(chest[0] + r1 * math.cos(a), chest[1] + r1 * math.sin(a)),
                (chest[0] + r2 * math.cos(a), chest[1] + r2 * math.sin(a))],
               fill=(252, 174, 76, 220), width=2)
    glow(cv, chest[0], chest[1], 26, (252, 174, 76), 90)

    # damage numbers + hit marker
    text(cv, (chest[0] + 26, chest[1] - 34), "-24", MED, fill=(255, 208, 96), anchor="ma")
    text(cv, (chest[0] - 30, chest[1] - 10), "-12", SMALL, fill=(255, 236, 180), anchor="ma")
    for dx, dy in ((-1, 0), (1, 0)):
        d.line([(chest[0] + dx * 10, chest[1] - 10 * abs(dx) * 0 + chest[1] - 8),
                (chest[0] + dx * 18, chest[1] - 14)], fill=(255, 255, 255, 230), width=2)
        d.line([(chest[0] + dx * 10, chest[1] + 8),
                (chest[0] + dx * 18, chest[1] + 14)], fill=(255, 255, 255, 230), width=2)
    # hitmarker cross at chest
    d.line([(chest[0] - 8, chest[1] - 8), (chest[0] + 8, chest[1] + 8)], fill=(255, 255, 255, 210), width=2)
    d.line([(chest[0] - 8, chest[1] + 8), (chest[0] + 8, chest[1] - 8)], fill=(255, 255, 255, 210), width=2)

    # spent casings + smoke
    for i, (cx_, cy_, r_) in enumerate(((600, 606, 2), (592, 612, 2), (584, 618, 1))):
        d.ellipse((cx_ - r_, cy_ - r_, cx_ + r_, cy_ + r_), fill=(212, 168, 84, 230))
    for cx_, cy_, r_ in ((640, 520, 8), (668, 494, 10), (700, 470, 12)):
        smoke = Image.new("RGBA", (r_ * 2 + 6, r_ * 2 + 6), (0, 0, 0, 0))
        sd = ImageDraw.Draw(smoke)
        sd.ellipse((3, 3, 3 + r_ * 2, 3 + r_ * 2), fill=(168, 160, 180, 46))
        cv.alpha_composite(smoke, (int(cx_ - r_), int(cy_ - r_)))

    hud(cv, hp=86, armor=54, ammo=23, reserve=90, selected=3)
    text(cv, (W // 2, H - 150), "HIT CONFIRMED  +125  CRITICAL x2", SMALL, fill=(255, 208, 96), anchor="ma")
    cv.convert("RGB").save(os.path.join(SHOTS, "gameplay_combat.png"), optimize=True)
    print("saved gameplay_combat.png")


def screenshot_arsenal():
    cv = Image.new("RGBA", (W, H))
    backdrop(cv, top=(30, 24, 44), bottom=(14, 11, 22))
    d = ImageDraw.Draw(cv)

    text(canvas=cv, xy=(W // 2, 34), s="A R S E N A L", font=BIG, fill=AMBER, anchor="ma")
    text(canvas=cv, xy=(W // 2, 106), s="8 WEAPONS  ·  UNLOCKED 8 / 8", font=SMALL,
         fill=(160, 152, 178), anchor="ma")

    guns = [("pistol", "MK-9 SIDEARM", "COMMON", (150, 160, 172), "DMG 12  ·  RATE 6  ·  RANGE 5"),
            ("smg", "VIPER SMG", "UNCOMMON", (120, 206, 130), "DMG 9  ·  RATE 9  ·  RANGE 4"),
            ("shotgun", "BREACHER 12G", "UNCOMMON", (120, 206, 130), "DMG 8x6 · RATE 2 · RANGE 2"),
            ("assault_rifle", "PATTERN-77 RIFLE", "RARE", (96, 160, 226), "DMG 24 · RATE 7 · RANGE 7"),
            ("sniper_rifle", "LONGBOW DMR", "EPIC", (178, 120, 226), "DMG 88 · RATE 1 · RANGE 10"),
            ("lmg", "BULWARK LMG", "RARE", (96, 160, 226), "DMG 18 · RATE 8 · RANGE 6"),
            ("grenade_launcher", "THUMPER GL", "EPIC", (178, 120, 226), "DMG 60 · RATE 1 · RANGE 6"),
            ("missile_launcher", "HAVOC ATGM", "LEGENDARY", (232, 164, 60), "DMG 140 · RATE 0.5 · RANGE 9")]

    cols, rows = 4, 2
    cw, ch, gap = 286, 216, 18
    x0 = (W - cols * cw - (cols - 1) * gap) // 2
    y0 = 150
    for k, (wid, name, rarity, col, stats) in enumerate(guns):
        r, c = divmod(k, cols)
        x = x0 + c * (cw + gap)
        y = y0 + r * (ch + gap)
        sel = wid == "assault_rifle"
        d.rounded_rectangle((x, y, x + cw, y + ch), 10,
                            fill=(24, 20, 36, 235), outline=AMBER if sel else (66, 58, 88),
                            width=3 if sel else 1)
        d.rounded_rectangle((x + 12, y + 12, x + cw - 12, y + 40), 5, fill=(38, 32, 56))
        d.text((x + 20, y + 16), name, font=SMALL, fill=WHITE)
        d.text((x + cw - 20, y + 16), rarity, font=TINY, fill=col, anchor="ra")
        ic = sprite("weapons/%s/SE.png" % wid)
        ic.thumbnail((cw - 60, 96), Image.NEAREST)
        glow(cv, x + cw // 2, y + 96, 40, col, 36)
        cv.alpha_composite(ic, (x + (cw - ic.width) // 2, y + 88 - ic.height // 2 + 12))
        d.text((x + 20, y + ch - 44), stats, font=TINY, fill=(150, 142, 170))
        if sel:
            d.text((x + 20, y + ch - 24), "► EQUIPPED", font=TINY, fill=AMBER)
        else:
            d.text((x + 20, y + ch - 24), "[ENTER] equip", font=TINY, fill=(120, 112, 142))
    text(canvas=cv, xy=(W // 2, H - 40), s="ESC back   ·   ENTER equip   ·   F inspect 3D",
         font=TINY, fill=(140, 132, 162), anchor="ma")
    cv.convert("RGB").save(os.path.join(SHOTS, "arsenal_loadout.png"), optimize=True)
    print("saved arsenal_loadout.png")


def screenshot_title():
    cv = Image.new("RGBA", (W, H))
    backdrop(cv)
    d = ImageDraw.Draw(cv)

    text(canvas=cv, xy=(W // 2, 84), s="PIXEL ARSENAL", font=BIG, fill=AMBER, anchor="ma")
    text(canvas=cv, xy=(W // 2, 162), s="2.5D TACTICAL SHOOTER  ·  8 DIRECTIONS  ·  CC0",
         font=SMALL, fill=(170, 162, 190), anchor="ma")

    # hero cast lineup
    cast = [("hero/idle_pistol/SE_00.png", 380), ("hero/idle_assault_rifle/SE_00.png", 520),
            ("hero/idle_sniper_rifle/SE_00.png", 680), ("hero/idle_missile_launcher/SE_00.png", 850)]
    for path, cx in cast:
        img = sprite(path, 1.5)
        shadow(cv, cx, 512, 52, 20, 100)
        paste(cv, img, cx, 552)

    # weapon row on a display rack
    d.rounded_rectangle((200, 600, 1080, 700), 10, fill=(22, 18, 34, 235), outline=(66, 58, 88))
    icons = ["pistol", "smg", "shotgun", "assault_rifle", "sniper_rifle",
             "lmg", "grenade_launcher", "missile_launcher"]
    for k, wid in enumerate(icons):
        ic = sprite("weapons/%s/SE.png" % wid)
        ic.thumbnail((96, 62), Image.NEAREST)
        cx = 200 + 110 + k * 110
        cv.alpha_composite(ic, (cx - ic.width // 2, 650 - ic.height // 2))
        d.text((cx, 678), "%d" % (k + 1), font=TINY, fill=(140, 132, 162), anchor="ma")
        if wid == "assault_rifle":
            d.rounded_rectangle((cx - 50, 612, cx + 50, 694), 6, outline=AMBER, width=2)

    text(canvas=cv, xy=(W // 2, 250), s="PRESS  START", font=MED, fill=WHITE, anchor="ma")
    text(canvas=cv, xy=(W // 2, H - 26), s="v1.0  ·  procedural pixel art  ·  no assets were harmed",
         font=TINY, fill=(120, 112, 142), anchor="ma")
    cv.convert("RGB").save(os.path.join(SHOTS, "title_screen.png"), optimize=True)
    print("saved title_screen.png")


if __name__ == "__main__":
    screenshot_patrol()
    screenshot_combat()
    screenshot_arsenal()
    screenshot_title()
