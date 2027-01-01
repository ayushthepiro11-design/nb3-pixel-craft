"""
Pixel Arsenal Arena — a live demo running on pygame-ce (CC0).

Combines the two open-source pillars recommended for this project:
  * engine: pygame-ce  (pygame-community/pygame-ce) rendering headless via SDL dummy driver
  * sprite gen: SpriteKiln (github.com/LucasJRamos/spritekiln) generated the enemy
    ("marauder", Aseprite-format atlas in out/external/marauder/)
  * everything else (hero, weapons, FX) comes from this repo's clean-room pipeline

Deterministic 30 fps combat script; captures fresh engine screenshots into
screenshots/engine_*.png and an engine-rendered GIF into gifs/engine_gameplay.gif.
"""

import json
import math
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")  # headless engine run

import pygame

from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "out")
SHOTS = os.path.join(ROOT, "screenshots")
GIFS = os.path.join(ROOT, "gifs")
os.makedirs(SHOTS, exist_ok=True)
os.makedirs(GIFS, exist_ok=True)

W, H, FPS = 1280, 720, 30
TW, TH = 44, 22
N = 15
OX, OY = 640, 150
HERO_SCALE = 1.2
HERO_PIVOT = (70, 105)
MAU_SCALE = 1.7
MAU_PIVOT = (32, 61)

INK = (16, 12, 22)
AMBER = (247, 174, 76)
WHITE = (238, 232, 246)
DIRS = ["SE", "S", "SW", "W", "NW", "N", "NE", "E"]


def tile_px(i, j):
    return OX + (i - j) * TW, OY + (i + j) * TH


class Assets:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((W, H))
        self.font_big = pygame.font.Font(pygame.font.get_default_font(), 34)
        self.font_med = pygame.font.Font(pygame.font.get_default_font(), 19)
        self.font_small = pygame.font.Font(pygame.font.get_default_font(), 14)
        self.font_tiny = pygame.font.Font(pygame.font.get_default_font(), 11)

        self.hero = {}
        for set_ in ("walk_assault_rifle", "aim_assault_rifle",
                     "fire_assault_rifle", "fire_shotgun", "fire_missile_launcher",
                     "idle_pistol", "idle_missile_launcher"):
            self.hero[set_] = self._load_dir(os.path.join(OUT, "hero", set_))
        self.icons = {wid: pygame.image.load(
            os.path.join(OUT, "weapons", wid, "SE.png")).convert_alpha()
            for wid in ("pistol", "smg", "shotgun", "assault_rifle", "sniper_rifle",
                        "lmg", "grenade_launcher", "missile_launcher")}

        # --- SpriteKiln marauder (Aseprite-format atlas) ---
        self.mau_atlas = pygame.image.load(
            os.path.join(OUT, "external", "marauder", "marauder.png")).convert_alpha()
        with open(os.path.join(OUT, "external", "marauder", "marauder.json")) as fh:
            mau_json = json.load(fh)
        self.mau = {}
        for clip in ("idle", "walk", "attack"):
            for d in ("s", "se", "e", "ne", "n", "nw", "w", "sw"):
                rects = []
                i = 0
                while "%s_%s_%d" % (clip, d, i) in mau_json["frames"]:
                    r = mau_json["frames"]["%s_%s_%d" % (clip, d, i)]["frame"]
                    rects.append(pygame.Rect(r["x"], r["y"], r["w"], r["h"]))
                    i += 1
                self.mau["%s_%s" % (clip, d)] = rects
        # red-tinted copy for the hostile version
        self.mau_atlas_red = self._tint_surface(self.mau_atlas)

    def _load_dir(self, path):
        out = []
        for f in sorted(os.listdir(path)):
            if f.endswith(".png"):
                img = pygame.image.load(os.path.join(path, f)).convert_alpha()
                img = pygame.transform.scale_by(img, HERO_SCALE)
                out.append(img)
        return out

    def _tint_surface(self, surf):
        raw = pygame.image.tostring(surf, "RGBA")
        img = Image.frombytes("RGBA", surf.get_size(), raw)
        px = img.load()
        for y in range(img.height):
            for x in range(img.width):
                r, g, b, a = px[x, y]
                if a:
                    px[x, y] = (min(255, int(r * 1.5 + 18)), int(g * 0.40), int(b * 0.44), a)
        return pygame.image.frombuffer(img.tobytes(), img.size, "RGBA").convert_alpha()

    def mau_frame(self, clip, d, i, red=True):
        rects = self.mau["%s_%s" % (clip, d)]
        r = rects[i % len(rects)]
        atlas = self.mau_atlas_red if red else self.mau_atlas
        img = pygame.Surface((r.w, r.h), pygame.SRCALPHA)
        img.blit(atlas, (0, 0), r)
        return pygame.transform.scale_by(img, MAU_SCALE)


class Game:
    def __init__(self):
        self.a = Assets()
        self.clip = []
        self.shots_taken = set()

    # ---------------- world drawing ----------------
    def floor(self, s):
        grass = ((52, 74, 44), (58, 82, 48))
        dirt = ((110, 86, 58), (118, 92, 62))
        stone = ((92, 90, 102), (100, 98, 110))
        path = {(i, 7) for i in range(N)} | {(7, j) for j in range(N)}
        plaza = {(i, j) for i in (6, 7, 8) for j in (6, 7, 8)}
        for i in range(N):
            for j in range(N):
                cx, cy = tile_px(i, j)
                if (i, j) in plaza:
                    col = stone[(i + j) % 2]
                elif (i, j) in path:
                    col = dirt[(i + j) % 2]
                else:
                    col = grass[(i + j) % 2]
                pygame.draw.polygon(s, col, [(cx - TW, cy), (cx, cy - TH),
                                             (cx + TW, cy), (cx, cy + TH)])
                edge = (40, 58, 36) if (i, j) not in plaza else (128, 126, 138)
                pygame.draw.polygon(s, edge, [(cx - TW, cy), (cx, cy - TH),
                                              (cx + TW, cy), (cx, cy + TH)], 1)

    def shadows(self, s, ents):
        layer = pygame.Surface((W, H), pygame.SRCALPHA)
        for _, _, gx, gy in ents:
            pygame.draw.ellipse(layer, (8, 6, 12, 100), (gx - 40, gy - 14, 80, 28))
        s.blit(layer, (0, 0))

    def hud(self, s, hp, mhp, ammo, reserve, weapon, sel, score):
        # vitals
        pygame.draw.rect(s, (20, 16, 30), (26, H - 118, 304, 92), border_radius=8)
        pygame.draw.rect(s, (70, 60, 92), (26, H - 118, 304, 92), 1, border_radius=8)
        s.blit(self.a.font_med.render("SCOUT", 1, WHITE), (44, H - 108))
        for k, (lab, val, col) in enumerate((("HP", hp, (226, 78, 84)),
                                             ("FOE", mhp, (240, 110, 96)),
                                             ("XP", 62, (146, 206, 106)))):
            y0 = H - 74 + k * 16
            s.blit(self.a.font_tiny.render(lab, 1, (150, 142, 170)), (44, y0))
            pygame.draw.rect(s, (38, 33, 52), (84, y0 + 2, 216, 10), border_radius=3)
            pygame.draw.rect(s, col, (84, y0 + 2, int(216 * val / 100), 10), border_radius=3)
        # ammo
        pygame.draw.rect(s, (20, 16, 30), (W - 300, H - 118, 274, 92), border_radius=8)
        pygame.draw.rect(s, (70, 60, 92), (W - 300, H - 118, 274, 92), 1, border_radius=8)
        s.blit(self.a.font_small.render(weapon, 1, (160, 152, 178)), (W - 284, H - 110))
        s.blit(self.a.font_big.render("%d" % ammo, 1, AMBER), (W - 284, H - 84))
        s.blit(self.a.font_med.render("/ %d" % reserve, 1, WHITE), (W - 180, H - 60))
        # hotbar
        slot, gap = 58, 6
        x0 = (W - (slot * 8 + gap * 7)) // 2
        for k, (wid, ic) in enumerate(self.a.icons.items()):
            sx = x0 + k * (slot + gap)
            rect = pygame.Rect(sx, H - 66, slot, 58)
            pygame.draw.rect(s, (74, 56, 28) if k == sel else (30, 25, 44), rect, border_radius=6)
            pygame.draw.rect(s, AMBER if k == sel else (70, 60, 92), rect, 2 if k == sel else 1, border_radius=6)
            scaled = pygame.transform.scale_by(ic, 0.8)
            s.blit(scaled, (sx + (slot - scaled.get_width()) // 2,
                            H - 42 - scaled.get_height() // 2))
            s.blit(self.a.font_tiny.render(str(k + 1), 1, (140, 132, 162)), (sx + slot - 12, H - 64))
        # minimap
        mx, my, mr = 88, 88, 58
        pygame.draw.circle(s, (18, 15, 28), (mx, my), mr)
        pygame.draw.circle(s, (70, 60, 92), (mx, my), mr, 2)
        pygame.draw.circle(s, AMBER, (mx, my), 3)
        pygame.draw.circle(s, (226, 78, 84), (mx + 26, my - 18), 3)
        # score / wave
        pygame.draw.rect(s, (20, 16, 30), (W - 234, 22, 208, 74), border_radius=8)
        pygame.draw.rect(s, (70, 60, 92), (W - 234, 22, 208, 74), 1, border_radius=8)
        s.blit(self.a.font_small.render("WAVE 3", 1, (160, 152, 178)), (W - 218, 30))
        s.blit(self.a.font_med.render("%07d" % score, 1, WHITE), (W - 218, 54))
        s.blit(self.a.font_small.render("ENGINE: PYGAME-CE", 1, (110, 104, 134)), (30, 24))

    def text(self, s, xy, txt, font, col=WHITE, anchor="tl"):
        tmp = font.render(txt, 1, INK)
        r = tmp.get_rect(**{"topleft" if anchor == "tl" else anchor: xy})
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            s.blit(font.render(txt, 1, INK), r.move(dx, dy))
        s.blit(font.render(txt, 1, col), r)

    # ---------------- capture ----------------
    def shot(self, s, name, f):
        if name and name not in self.shots_taken:
            pygame.image.save(s, os.path.join(SHOTS, name))
            self.shots_taken.add(name)
            print("saved", name, "(engine frame %d)" % f)

    def grab(self, s, f):
        if f % 3 == 0 and len(self.clip) < 88:
            raw = pygame.image.tostring(s, "RGB")
            self.clip.append(Image.frombytes("RGB", (W, H), raw).resize((640, 360), Image.NEAREST))

    # ---------------- main script ----------------
    def run(self):
        s = self.a.screen
        clock = pygame.time.Clock()
        hero_from, hero_to = (3, 2), (7.5, 5.5)
        mau_from, mau_to = (11.5, 9.5), (9.3, 7.3)
        footprints = []
        T = 262

        for f in range(T):
            s.fill((24, 20, 34))
            self.floor(s)

            # --- positions along the script ---
            if f <= 90:
                u = f / 90.0
            else:
                u = 1.0
            hero_tile = (hero_from[0] + (hero_to[0] - hero_from[0]) * u,
                         hero_from[1] + (hero_to[1] - hero_from[1]) * u)
            mu = min(1.0, max(0.0, (f - 20) / 95.0))
            mau_tile = (mau_from[0] + (mau_to[0] - mau_from[0]) * mu,
                        mau_from[1] + (mau_to[1] - mau_from[1]) * mu)

            hx, hy = tile_px(*hero_tile)
            mx_, my_ = tile_px(*mau_tile)
            mau_dead = f >= 215
            mau_dying = 212 <= f < 215

            # --- footprints fade ---
            footprints = [(x, y, a + 1) for (x, y, a) in footprints if a < 7]
            for x, y, a in footprints:
                aa = max(0, 110 - a * 18)
                pygame.draw.ellipse(s, (30, 24, 20, aa), (x - 7, y - 3, 14, 6))

            # capture pads
            for (i, j) in ((4, 7), (7, 4)):
                cx, cy = tile_px(i, j)
                pygame.draw.polygon(s, (247, 174, 76), [(cx - 26, cy), (cx, cy - 13),
                                                        (cx + 26, cy), (cx, cy + 13)], 2)

            # --- entity draw order by iso depth ---
            ents = [(sum(hero_tile), "hero"), (sum(mau_tile), "mau")]
            ents.sort(key=lambda e: -e[0])  # higher sum = nearer? blit far first
            ents.sort(key=lambda e: e[0])
            self.shadows(s, [(0, 0, hx, hy), (0, 0, mx_, my_)])

            for _, who in ents:
                if who == "hero":
                    # sprite pick per beat
                    if f <= 90:
                        set_, fr = "walk_assault_rifle", (f // 5) % 8
                        if f % 8 in (3, 7):  # foot-strike: dust + print
                            side = 1 if f % 8 == 3 else -1
                            footprints.append((hx + side * 11, hy + side * 4, 0))
                            for k in range(3):
                                r = 3 + k * 2
                                pygame.draw.ellipse(s, (150, 132, 110, 90 - k * 25),
                                                    (hx - side * (10 + k * 6) - r, hy + 2 - r // 2,
                                                     r * 2, r))
                    elif f <= 105:
                        set_, fr = "aim_assault_rifle", 0
                    elif f <= 120:
                        set_, fr = "fire_assault_rifle", (f - 106) % 3
                    elif f <= 150:
                        set_, fr = "aim_assault_rifle", 0
                    elif f <= 180:
                        set_, fr = "fire_shotgun", (f - 151) % 5
                    elif f <= 185:
                        set_, fr = "idle_missile_launcher", 0
                    elif f <= 186:
                        set_, fr = "fire_missile_launcher", 0
                    elif f <= 210:
                        set_, fr = "aim_assault_rifle", 0
                    else:
                        set_, fr = "idle_pistol", 0
                    img = self.a.hero[set_][fr]
                    s.blit(img, (hx - HERO_PIVOT[0] * HERO_SCALE, hy - HERO_PIVOT[1] * HERO_SCALE))
                else:
                    if mau_dead:
                        continue
                    alpha = 255
                    if mau_dying:
                        alpha = int(255 * (215 - f) / 3)
                    if f < 120:
                        clip, d, fi = "walk", "nw", (f // 5)
                    elif f <= 150:
                        clip, d, fi = "attack", "nw", (f - 120) // 4
                    else:
                        clip, d, fi = "attack", "nw", 2
                    img = self.a.mau_frame(clip, d, fi, red=True)
                    if alpha < 255:
                        img = img.copy()
                        img.set_alpha(alpha)
                    s.blit(img, (mx_ - MAU_PIVOT[0] * MAU_SCALE, my_ - MAU_PIVOT[1] * MAU_SCALE))

            chest = (mx_ + 2, my_ - 78)
            muzzle = (hx + int(44 * HERO_SCALE), hy - int(52 * HERO_SCALE))

            # --- combat FX ---
            if 106 <= f <= 110:  # rifle burst tracer
                pygame.draw.line(s, (255, 214, 140), muzzle, chest, 3)
                pygame.draw.line(s, (255, 255, 255), muzzle, chest, 1)
                self.impact(s, chest, 8)
                self.text(s, (chest[0] + 24, chest[1] - 40), "-24", self.a.font_med, (255, 208, 96))
            if 151 <= f <= 158:  # shotgun blast
                pygame.draw.line(s, (255, 214, 140), muzzle, chest, 6)
                self.impact(s, chest, 18)
                self.text(s, (chest[0] + 26, chest[1] - 44), "-28", self.a.font_big, (255, 208, 96))
            if 186 <= f <= 210:  # rocket flight
                p = (f - 186) / 24.0
                rx = muzzle[0] + (chest[0] - muzzle[0]) * p
                ry = muzzle[1] + (chest[1] - muzzle[1]) * p - int(30 * math.sin(math.pi * p))
                for k, u in enumerate((0.3, 0.55, 0.8)):
                    if u < p:
                        tx = muzzle[0] + (chest[0] - muzzle[0]) * (p - u * 0.4)
                        ty = muzzle[1] + (chest[1] - muzzle[1]) * (p - u * 0.4) - int(30 * math.sin(math.pi * (p - u * 0.4)))
                        pygame.draw.circle(s, (176, 170, 188), (int(tx), int(ty)), 4 + k * 2)
                pygame.draw.polygon(s, (148, 156, 166),
                                    [(rx + 6, ry), (rx - 3, ry - 4), (rx - 5, ry), (rx - 3, ry + 4)])
                pygame.draw.circle(s, (252, 174, 76), (int(rx + 7), int(ry)), 2)
            if 210 <= f <= 220:  # explosion
                self.impact(s, chest, 30 + (f - 210) * 2)
                pygame.draw.circle(s, (255, 246, 214), chest, max(2, 30 - (f - 210) * 3))
                self.text(s, (chest[0] + 34, chest[1] - 52), "-52", self.a.font_big, (255, 208, 96))

            # marauder HP bar + tag
            if not mau_dead:
                mhp = 100 if f < 106 else (76 if f < 151 else (48 if f < 210 else 0))
                pygame.draw.rect(s, (40, 24, 30), (mx_ - 30, my_ - 130, 60, 7), border_radius=2)
                pygame.draw.rect(s, (226, 78, 84), (mx_ - 30, my_ - 130, int(60 * mhp / 100), 7), border_radius=2)
                self.text(s, (mx_, my_ - 146), "MARAUDER", self.a.font_tiny, (240, 110, 96), "midtop")
                if 120 <= f <= 150:
                    self.text(s, (hx - 60, hy - 170), "MARAUDER ATTACKS!", self.a.font_small, (240, 110, 96), "midtop")

            # HUD + scores
            if f < 106:
                hp, ammo, res, wep, sel = 100, 24, 90, "PATTERN-77 RIFLE", 3
            elif f < 151:
                hp, ammo, res, wep, sel = 100, 22, 90, "PATTERN-77 RIFLE", 3
            elif f < 181:
                hp, ammo, res, wep, sel = 88, 4, 24, "BREACHER 12G", 2
            elif f < 211:
                hp, ammo, res, wep, sel = 88, 1, 4, "HAVOC ATGM", 7
            else:
                hp, ammo, res, wep, sel = 88, 10, 36, "MK-9 SIDEARM", 0
            score = 12500 + (700 if f >= 110 else 0) + (1300 if f >= 155 else 0) + (2500 if f >= 213 else 0)
            self.hud(s, hp, 0 if mau_dead else (76 if f >= 106 else 100), ammo, res, wep, sel, score)

            if f >= 220:
                self.text(s, (W // 2, 120), "TARGET DOWN  +2500", self.a.font_big, AMBER, "midtop")
            self.text(s, (W // 2, 20), "PIXEL ARSENAL ARENA — pygame-ce 2.5.9 (headless) × SpriteKiln enemy",
                      self.a.font_small, (170, 162, 190), "midtop")

            # --- screenshots at story beats ---
            for beat_f, name in ((34, "engine_patrol.png"), (100, "engine_engage.png"),
                                 (108, "engine_rifle_burst.png"), (132, "engine_marauder_attack.png"),
                                 (156, "engine_shotgun_blast.png"), (200, "engine_rocket_flight.png"),
                                 (214, "engine_explosion.png"), (250, "engine_victory.png")):
                if f == beat_f:
                    self.shot(s, name, f)

            self.grab(s, f)
            pygame.display.flip()
            clock.tick(FPS)

        self.save_clip()
        print("demo complete:", len(self.clip), "gif frames")

    def impact(self, s, pos, r):
        for ang in range(12):
            a = ang * math.pi / 6
            r1, r2 = r * 0.4, r
            pygame.draw.line(s, (252, 174, 76),
                             (pos[0] + r1 * math.cos(a), pos[1] + r1 * math.sin(a)),
                             (pos[0] + r2 * math.cos(a), pos[1] + r2 * math.sin(a)), 2)
        glow = pygame.Surface((r * 4, r * 4), pygame.SRCALPHA)
        pygame.draw.circle(glow, (252, 174, 76, 70), (r * 2, r * 2), r * 2)
        s.blit(glow, (pos[0] - r * 2, pos[1] - r * 2))

    def save_clip(self):
        pal = [fr.convert("P", palette=Image.ADAPTIVE, colors=64) for fr in self.clip]
        pal[0].save(os.path.join(GIFS, "engine_gameplay.gif"), save_all=True,
                    append_images=pal[1:], duration=100, loop=0, optimize=True)
        print("saved engine_gameplay.gif")


if __name__ == "__main__":
    Game().run()
