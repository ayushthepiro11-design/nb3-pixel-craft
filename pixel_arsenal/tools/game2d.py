"""
THEY ARE PIXELING — a pure-2D wave-survival zombie defense game (CC0).

Mechanics tribute to "They Are Coming" (OnHit Developments): one life,
zombie waves march on your barricade, money per kill, build/buy intervals
between waves, headshots, kick knockback with downed-finisher, weapon
unlock days, escalating days. All art & code are original clean-room work.

Engine: pygame-ce 2.5.9 (headless SDL dummy driver for the capture run).
Sprites: side-view Scout + weapons from this repo's pipeline; zombies from
SpriteKiln (side_humanoid, idle/run/attack/hurt/death clips, both facings).

Run:
  python game2d.py            # scripted demo -> screenshots + GIF
  python game2d.py --play     # interactive: A/D move, W jump, mouse aim,
                              # LMB shoot, R reload, SPACE kick, 1-8 weapons,
                              # E repair barricade, 1-4 shop, TAB skip interval
"""

import json
import math
import os
import random
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "out", "side")
SHOTS = os.path.join(ROOT, "screenshots")
GIFS = os.path.join(ROOT, "gifs")
os.makedirs(SHOTS, exist_ok=True)
os.makedirs(GIFS, exist_ok=True)

W, H, FPS = 1280, 720, 30
GROUND = 600
BARRICADE_X = 430
PLAYER_MIN, PLAYER_MAX = 70, BARRICADE_X - 60
INK = (16, 12, 22)
AMBER = (247, 174, 76)
WHITE = (238, 232, 246)
RED = (226, 78, 84)

WEAPONS = {
    "pistol":           dict(dmg=14, rps=3.0, mag=12, res=60,  pel=1, auto=False, proj=None, day=0, cost=0),
    "smg":              dict(dmg=9,  rps=8.0, mag=30, res=120, pel=1, auto=True,  proj=None, day=1, cost=150),
    "shotgun":          dict(dmg=8,  rps=1.2, mag=6,  res=36,  pel=6, auto=False, proj=None, day=2, cost=250),
    "assault_rifle":    dict(dmg=24, rps=5.0, mag=24, res=120, pel=1, auto=True,  proj=None, day=0, cost=0),
    "sniper_rifle":     dict(dmg=90, rps=0.8, mag=5,  res=30,  pel=1, auto=False, proj=None, day=3, cost=400, pierce=3),
    "lmg":              dict(dmg=18, rps=9.0, mag=60, res=180, pel=1, auto=True,  proj=None, day=3, cost=500),
    "grenade_launcher": dict(dmg=55, rps=0.8, mag=6,  res=24,  pel=1, auto=False, proj="lob", day=4, cost=600),
    "missile_launcher": dict(dmg=70, rps=0.5, mag=1,  res=6,   pel=1, auto=False, proj="rocket", day=5, cost=800),
}
SLOT_ORDER = list(WEAPONS.keys())

ZOMBIES = {
    "walker": dict(hp=30, sp=64, atk=8,  val=10, scale=1.55),
    "runner": dict(hp=18, sp=128, atk=5,  val=15, scale=1.40),
    "brute":  dict(hp=95, sp=46, atk=18, val=35, scale=1.95),
}
Z_TINT = {"walker": (0.72, 1.10, 0.62), "runner": (0.95, 1.18, 0.55), "brute": (1.10, 0.62, 0.52)}


def tint_atlas(atlas_rgba, mult):
    img = Image.frombytes("RGBA", atlas_rgba.get_size(),
                          pygame.image.tostring(atlas_rgba, "RGBA"))
    px = img.load()
    for y in range(img.height):
        for x in range(img.width):
            r, g, b, a = px[x, y]
            if a:
                px[x, y] = (min(255, int(r * mult[0])), min(255, int(g * mult[1])),
                            min(255, int(b * mult[2])), a)
    return pygame.image.frombuffer(img.tobytes(), img.size, "RGBA").convert_alpha()


class Assets:
    def __init__(self):
        pygame.init()
        pygame.display.set_mode((W, H))
        self.font_big = pygame.font.Font(pygame.font.get_default_font(), 40)
        self.font_med = pygame.font.Font(pygame.font.get_default_font(), 22)
        self.font_small = pygame.font.Font(pygame.font.get_default_font(), 15)
        self.font_tiny = pygame.font.Font(pygame.font.get_default_font(), 12)

        with open(os.path.join(OUT, "meta.json")) as fh:
            self.side_meta = json.load(fh)
        self.hero = {}
        for set_, info in self.side_meta["sets"].items():
            imgs = []
            for f in range(info["frames"]):
                img = pygame.image.load(os.path.join(OUT, "hero", set_, "f%02d.png" % f)).convert_alpha()
                imgs.append(img)
            self.hero[set_] = imgs
        self.icons = {wid: pygame.image.load(os.path.join(OUT, "weapons", wid + ".png")).convert_alpha()
                      for wid in WEAPONS}

        with open(os.path.join(OUT, "zombie", "walker.json")) as fh:
            zjson = json.load(fh)
        base = pygame.image.load(os.path.join(OUT, "zombie", "walker.png")).convert_alpha()
        self.zframes = {}
        for ztype, mult in Z_TINT.items():
            atlas = base if mult == (1, 1, 1) else tint_atlas(base, mult)
            for clip in ("run", "attack", "hurt", "death", "idle"):
                for face in ("w", "e"):
                    key = "%s_%s" % (ztype, clip)
                    self.zframes.setdefault(key, [])
                    i = 0
                    while "%s_%s_%d" % (clip, face, i) in zjson["frames"]:
                        r = zjson["frames"]["%s_%s_%d" % (clip, face, i)]["frame"]
                        self.zframes[key].append(pygame.Rect(r["x"], r["y"], r["w"], r["h"]))
                        i += 1
        self.z_atlas = {"walker": base, "runner": tint_atlas(base, Z_TINT["runner"]),
                        "brute": tint_atlas(base, Z_TINT["brute"])}

    def zombie_frame(self, ztype, clip, face, i):
        rects = self.zframes["%s_%s" % (ztype, clip)]
        r = rects[i % len(rects)]
        sc = ZOMBIES[ztype]["scale"]
        img = pygame.Surface((r.w, r.h), pygame.SRCALPHA)
        img.blit(self.z_atlas[ztype], (0, 0), r)
        return pygame.transform.scale_by(img, sc)


class Zombie:
    def __init__(self, ztype, x, day):
        s = ZOMBIES[ztype]
        self.type = ztype
        self.x = x
        self.y = GROUND
        self.hp = s["hp"] * (1 + 0.12 * day)
        self.max_hp = self.hp
        self.sp = s["sp"] * (1 + 0.05 * day)
        self.atk = s["atk"] * (1 + 0.10 * day)
        self.val = s["val"]
        self.state = "walk"
        self.t = 0            # anim clock
        self.cool = 0         # attack cooldown
        self.kb = 0.0         # knockback velocity
        self.scale = s["scale"]
        self.w = int(64 * self.scale)
        self.h = int(64 * self.scale)
        self.hit_flash = 0

    def bbox(self):
        return pygame.Rect(self.x - self.w // 2, self.y - self.h + 6, self.w, self.h - 6)

    def head_zone(self):
        b = self.bbox()
        return pygame.Rect(b.x, b.y, b.w, int(b.h * 0.35))


class Game:
    def __init__(self, play=False):
        self.a = Assets()
        self.s = pygame.display.get_surface()
        self.clock = pygame.time.Clock()
        self.clip = []
        self.shots_taken = set()
        self.play = play
        self.rng = random.Random(20260101)
        self.reset()

    def reset(self):
        self.money = 150
        self.day = 1
        self.wave = 0
        self.waves_today = 2
        self.phase = "build"          # build | wave | over
        self.build_t = 15.0
        self.hp = 100
        self.px = 200.0
        self.pvx = 0.0
        self.py = GROUND
        self.vy = 0.0
        self.on_ground = True
        self.face = 1
        self.aim = (1.0, 0.0)
        self.slot = SLOT_ORDER.index("assault_rifle")
        self.ammo = {k: WEAPONS[k]["mag"] for k in WEAPONS}
        self.reserve = {k: WEAPONS[k]["res"] for k in WEAPONS}
        self.owned = {k: WEAPONS[k]["day"] == 0 for k in WEAPONS}
        self.reload_t = 0.0
        self.fire_cd = 0.0
        self.kick_cd = 0.0
        self.kick_t = 0.0
        self.barricade = 300
        self.barricade_max = 300
        self.zombies = []
        self.spawn_queue = []
        self.spawn_t = 0.0
        self.tracers = []
        self.blood = []
        self.projects = []
        self.corpses = []
        self.pops = []                # floating money/damage texts
        self.shake = 0.0
        self.flash_t = 0.0
        self.frame = 0
        self.msg = None               # (text, ttl, color)
        self.g_time = 0.0

    # ----------------- input -----------------
    def read_input(self):
        inp = dict(move=0, jump=False, shoot=False, kick=False, reload=False,
                   switch=None, buy=None, skip=False, repair=False, aim=(1.0, -0.05))
        if not self.play:
            return self.script_input()
        keys = pygame.key.get_pressed()
        mx, my = pygame.mouse.get_pos()
        inp["move"] = (keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (keys[pygame.K_a] or keys[pygame.K_LEFT])
        inp["jump"] = keys[pygame.K_w] or keys[pygame.K_UP]
        inp["aim"] = (mx - 46, my - (GROUND - 118))
        inp["shoot"] = pygame.mouse.get_pressed()[0]
        inp["kick"] = keys[pygame.K_SPACE]
        inp["reload"] = keys[pygame.K_r]
        inp["repair"] = keys[pygame.K_e]
        inp["skip"] = keys[pygame.K_TAB]
        for i, k in enumerate((pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4,
                               pygame.K_5, pygame.K_6, pygame.K_7, pygame.K_8)):
            if keys[k]:
                inp["switch"] = i
        for i, k in enumerate((pygame.K_KP1, pygame.K_KP2, pygame.K_KP3, pygame.K_KP4)):
            if keys[k]:
                inp["buy"] = i
        return inp

    def script_input(self):
        f = self.frame
        seen_kicked = getattr(self, "_seen_kicked", False)
        inp = dict(move=0, jump=False, shoot=False, kick=False, reload=False,
                   switch=None, buy=None, skip=False, repair=False, aim=(1.0, -0.05))
        live = [z for z in self.zombies if z.state not in ("dead", "dying")]
        zx = min((z.x for z in live), default=1240)
        mz = (self.px + 30, self.py - 34)  # approx muzzle
        # aim VECTOR at the nearest zombie's chest
        inp["aim"] = (zx - mz[0], (GROUND - 55) - mz[1])
        if f < 78:
            inp["buy"] = 0 if f == 40 else None            # buy ammo (shop screenshot)
        if f == 80:
            inp["skip"] = True
        if f == 88:
            self.waves_today = 1                           # demo: reach day 2 fast
        # chain waves fast once the demo is rolling
        if f > 120 and self.phase == "build":
            inp["skip"] = True
        if 90 <= f < 260:                                  # wave 1: walkers + rifle
            inp["move"] = 1 if self.px < 330 and f > 130 else 0
            inp["shoot"] = 118 <= f < 250 and f % 6 < 3
            if 140 <= f < 160 and live:                    # headshot line
                tz = min(live, key=lambda z: z.x)
                inp["aim"] = (tz.x - mz[0], (tz.y - tz.h * 0.88) - mz[1])
        if f == 306:                                       # repair + demo unlock shotgun
            inp["buy"] = 2
            self.owned["shotgun"] = True
            self.ammo["shotgun"] = 6
            self.reserve["shotgun"] = 24
        if f == 342:
            self.barricade = 25                            # scripted breach: they get through
        if f == 130:                                       # a leaker stumbles in early (headshot target)
            self.zombies.append(Zombie("walker", min(1240, self.px + 150), 1))
        if f == 702:                                       # a leaker sneaks into melee range
            self.zombies.append(Zombie("walker", min(1240, self.px + 130), 1))
        if 344 <= f < 480:                                 # wave 2: shotgun at the breach
            inp["move"] = 0
            inp["shoot"] = 348 <= f < 470 and f % 7 < 2
            if f == 346:
                inp["switch"] = SLOT_ORDER.index("shotgun")
        if f >= 380 and not seen_kicked and any(
                z.x - z.w // 2 < self.px + 84 and z.x > self.px - 10 for z in live):
            inp["kick"] = True                         # kick the close one
            self._seen_kicked = True
        if 480 <= f < 760:                                 # day 2+: rifle the runner wave
            inp["shoot"] = f % 5 < 2
            inp["move"] = 1 if self.px < 130 else 0
        if f == 762:  # scripted-demo cheat: unlock the ATGM for the rocket beat
            self.owned["missile_launcher"] = True
            self.ammo["missile_launcher"] = 1
            self.reserve["missile_launcher"] = 2
        if f == 764:
            inp["switch"] = SLOT_ORDER.index("missile_launcher")
        if 766 <= f < 800:
            inp["shoot"] = f % 12 == 0
        if f == 804:
            self.hp = 72                               # demo: take a scratch first
        if f == 806:
            inp["buy"] = 1                                  # medkit beat
        if f == 812:
            self.owned["sniper_rifle"] = True
            self.ammo["sniper_rifle"] = 5
            self.reserve["sniper_rifle"] = 25
        if f == 816:
            inp["switch"] = SLOT_ORDER.index("sniper_rifle")
        if f == 820:  # demo cheat: brute weather
            self.day = max(self.day, 3)
            self.zombies.append(Zombie("brute", 1240, 3))
        if 824 <= f < 1010:                                # sniper holds the line
            inp["shoot"] = f % 10 == 0
            inp["move"] = 1 if self.px < 110 else 0
        # after 1010: out of ammo/valour — the horde overruns the scout
        return inp
        return inp

    # ----------------- combat helpers -----------------
    def muzzle(self):
        set_name = "fire_%s" % SLOT_ORDER[self.slot] if self.fire_anim_active() else "run"
        info = self.a.side_meta["sets"].get(set_name) or self.a.side_meta["sets"]["run"]
        fr = info["per_frame"][0]
        mz = fr["muzzle"] or fr["receiver"] or (66, 40)
        return (self.px - 50 + mz[0], self.py - 78 + mz[1])

    def fire_anim_active(self):
        return self.flash_t > 0.0

    def shoot(self, aim):
        wid = SLOT_ORDER[self.slot]
        w = WEAPONS[wid]
        if self.reload_t > 0 or self.ammo[wid] <= 0:
            if self.ammo[wid] <= 0 and self.reserve[wid] > 0:
                self.start_reload()
            return
        self.ammo[wid] -= 1
        self.fire_cd = 1.0 / w["rps"]
        self.flash_t = 0.18
        mx, my = self.muzzle()
        n = w["pel"]
        base_ang = math.atan2(aim[1], aim[0])
        for k in range(n):
            ang = base_ang + (k - (n - 1) / 2.0) * 0.055
            dx, dy = math.cos(ang), math.sin(ang)
            if w["proj"]:
                self.projects.append(dict(kind=w["proj"], x=mx, y=my,
                                          vx=dx * (520 if w["proj"] == "rocket" else 430),
                                          vy=dy * (520 if w["proj"] == "rocket" else -260),
                                          dmg=w["dmg"], t=0))
                continue
            self.hitscan(mx, my, dx, dy, w["dmg"], w.get("pierce", 1), wid)

    def hitscan(self, x, y, dx, dy, dmg, pierce, wid):
        hits = 0
        end = (x + dx * 900, y + dy * 900)
        for t in range(0, 900, 8):
            px_, py_ = x + dx * t, y + dy * t
            for z in self.zombies:
                if z.state in ("dead", "dying", "downed"):
                    continue
                if z.bbox().collidepoint(px_, py_):
                    head = z.head_zone().collidepoint(px_, py_)
                    d = dmg * (2.0 if head else 1.0)
                    z.hp -= d
                    z.hit_flash = 0.12
                    self.blood_burst(px_, py_, 8 if head else 5)
                    self.pops.append((px_, py_ - 20, "-%d%s" % (int(d), " ★" if head else ""),
                                      (255, 208, 96), 0.7))
                    if head:
                        self.pops.append((px_, py_ - 40, "HEADSHOT", AMBER, 0.9))
                    if z.hp <= 0:
                        self.kill_zombie(z, head=True)
                        self.money += z.val * (2 if head else 1)
                    hits += 1
                    if hits >= pierce:
                        self.tracers.append((x, y, px_, py_, 0.10))
                        return
        self.tracers.append((x, y, end[0], end[1], 0.10))

    def kill_zombie(self, z, head=False):
        z.state = "dying"
        z.t = 0
        self.pops.append((z.x, z.y - 90, "+$%d" % z.val, (146, 206, 106), 1.0))
        self.blood_burst(z.x, z.y - 60, 14 if head else 9)

    def blood_burst(self, x, y, n):
        for _ in range(n):
            self.blood.append((x, y, self.rng.uniform(-140, 60), self.rng.uniform(-220, -40), 0.9))

    def kick(self):
        if self.kick_cd > 0:
            return
        self.kick_cd = 0.7
        self.kick_t = 0.28
        reach = pygame.Rect(self.px + (10 if self.face == 1 else -78), GROUND - 96, 68, 96)
        hit_any = False
        for z in self.zombies:
            if z.state in ("dead", "dying"):
                continue
            if reach.colliderect(z.bbox()):
                hit_any = True
                if z.state == "downed":
                    self.kill_zombie(z, head=True)
                    self.money += z.val * 3
                    self.pops.append((z.x, z.y - 110, "FINISHER!", (255, 90, 90), 1.0))
                else:
                    z.state = "downed"
                    z.t = 0
                    z.kb = 260 * self.face
                    z.hp -= 6
                    self.pops.append((z.x, z.y - 100, "KICK!", WHITE, 0.6))
        if hit_any:
            self.shake = 4.0

    def start_reload(self):
        wid = SLOT_ORDER[self.slot]
        if self.reload_t <= 0 and self.ammo[wid] < WEAPONS[wid]["mag"] and self.reserve[wid] > 0:
            self.reload_t = 1.5

    # ----------------- waves -----------------
    def start_wave(self):
        self.wave += 1
        self.phase = "wave"
        n = 4 + 2 * self.day + self.wave
        self.spawn_queue = []
        for i in range(n):
            r = self.rng.random()
            if self.day >= 3 and r < 0.15:
                t = "brute"
            elif self.day >= 2 and r < 0.45:
                t = "runner"
            else:
                t = "walker"
            self.spawn_queue.append(t)
        self.spawn_t = 0.0
        self.msg = ("WAVE %d — THEY ARE COMING!" % self.wave, 2.0, RED)

    def end_wave(self):
        bonus = 50 + 10 * self.day
        self.money += bonus
        self.pops.append((self.px, self.py - 150, "WAVE CLEAR  +$%d" % bonus, AMBER, 1.6))
        if self.wave >= self.waves_today:
            payout = 100 + 25 * self.day
            self.money += payout
            self.day += 1
            self.wave = 0
            self.waves_today = 2 + self.day // 2
            self.msg = ("DAY %d SURVIVED  +$%d" % (self.day - 1, payout), 2.4, (146, 206, 106))
        else:
            self.msg = ("WAVE CLEAR", 1.4, AMBER)
        self.phase = "build"
        self.build_t = 15.0

    def buy(self, idx):
        next_locked = next((k for k in SLOT_ORDER if not self.owned[k]), None)
        if idx == 0:    # ammo refill
            cost = 60
            if self.money >= cost:
                self.money -= cost
                for k in WEAPONS:
                    self.reserve[k] = WEAPONS[k]["res"]
                self.pops.append((self.px, self.py - 150, "AMMO REFILLED", WHITE, 1.2))
        elif idx == 1:  # medkit
            if self.money >= 80 and self.hp < 100:
                self.money -= 80
                self.hp = min(100, self.hp + 40)
                self.pops.append((self.px, self.py - 150, "+40 HP", (146, 206, 106), 1.2))
        elif idx == 2:  # repair
            if self.money >= 120 and self.barricade < self.barricade_max:
                self.money -= 120
                self.barricade = self.barricade_max
                self.pops.append((BARRICADE_X, GROUND - 120, "BARRICADE REPAIRED", AMBER, 1.2))
        elif idx == 3 and next_locked:
            w = WEAPONS[next_locked]
            if self.day >= w["day"] and self.money >= w["cost"]:
                self.money -= w["cost"]
                self.owned[next_locked] = True
                self.pops.append((self.px, self.py - 150, "UNLOCKED: " + next_locked.replace("_", " ").upper(),
                                  AMBER, 1.4))

    # ----------------- update -----------------
    def update(self, dt, inp):
        self.g_time += dt
        if self.msg:
            self.msg = (self.msg[0], self.msg[1] - dt, self.msg[2]) if self.msg[1] > dt else None

        if self.phase == "build":
            self.build_t -= dt
            if inp["skip"] or self.build_t <= 0:
                self.start_wave()
        elif self.phase == "wave":
            if self.spawn_queue:
                self.spawn_t -= dt
                if self.spawn_t <= 0:
                    t = self.spawn_queue.pop(0)
                    self.zombies.append(Zombie(t, 1300 + self.rng.uniform(0, 40), self.day))
                    self.spawn_t = 1.1
            elif not self.zombies:
                self.end_wave()

        # player
        if self.hp > 0:
            self.pvx = inp["move"] * 190
            self.px = max(PLAYER_MIN, min(PLAYER_MAX, self.px + self.pvx * dt))
            if inp["face"] if False else False:
                pass
            if inp["aim"][0] != 0:
                self.face = 1 if inp["aim"][0] >= 0 else -1
            ax, ay = inp["aim"]
            L = math.hypot(ax, ay) or 1
            ax, ay = ax / L, ay / L
            # TAC rule: can't shoot behind — clamp to a forward cone
            if self.face == 1 and ax < 0.08:
                ax, ay = 0.08, -0.99 if ay < 0 else 0.99
            if self.face == -1 and ax > -0.08:
                ax, ay = -0.08, -0.99 if ay < 0 else 0.99
            self.aim = (ax, ay)
            if inp["jump"] and self.on_ground:
                self.vy = -380
                self.on_ground = False
            if not self.on_ground:
                self.vy += 1100 * dt
                self.py += self.vy * dt
                if self.py >= GROUND:
                    self.py = GROUND
                    self.vy = 0
                    self.on_ground = True
            self.fire_cd -= dt
            self.kick_cd -= dt
            self.kick_t -= dt
            self.flash_t -= dt
            if self.reload_t > 0:
                self.reload_t -= dt
                if self.reload_t <= 0:
                    wid = SLOT_ORDER[self.slot]
                    need = WEAPONS[wid]["mag"] - self.ammo[wid]
                    take = min(need, self.reserve[wid])
                    self.ammo[wid] += take
                    self.reserve[wid] -= take
            if inp["switch"] is not None:
                wid = SLOT_ORDER[inp["switch"]]
                if self.owned.get(wid):
                    self.slot = inp["switch"]
                    self.reload_t = 0
            if inp["buy"] is not None:
                self.buy(inp["buy"])
            if inp["reload"]:
                self.start_reload()
            if inp["kick"]:
                self.kick()
            if inp["shoot"] and self.fire_cd <= 0 and self.phase != "build":
                if WEAPONS[SLOT_ORDER[self.slot]]["auto"] or inp.get("tap", True):
                    self.shoot(self.aim)
            if inp["repair"] and self.money >= 40 and self.barricade < self.barricade_max:
                self.money -= 40
                self.barricade = min(self.barricade_max, self.barricade + 60)

        # zombies
        for z in self.zombies:
            z.t += dt
            z.hit_flash = max(0, z.hit_flash - dt)
            if z.state == "walk":
                moved = False
                if self.barricade > 0 and z.x > BARRICADE_X and z.x - z.w // 2 <= BARRICADE_X + 34:
                    z.state = "attack_b"
                    z.t = 0
                elif self.hp > 0 and z.x - z.w // 2 <= self.px + 40:
                    z.state = "attack_p"
                    z.t = 0
                else:
                    z.x -= z.sp * dt
                    moved = True
                if moved and self.barricade <= 0 and z.x < BARRICADE_X - 40:
                    pass
            elif z.state in ("attack_b", "attack_p"):
                cf = 7
                fi = int(z.t * 9)
                if fi == 4 and z.cool <= 0:
                    if z.state == "attack_b" and self.barricade > 0:
                        self.barricade = max(0, self.barricade - z.atk)
                        self.shake = max(self.shake, 2.0)
                    elif z.state == "attack_p" and self.hp > 0:
                        self.hp = max(0, self.hp - z.atk)
                        self.shake = max(self.shake, 3.0)
                        self.pops.append((self.px, self.py - 160, "-%d" % int(z.atk), RED, 0.8))
                    z.cool = 0.8
                z.cool -= dt
                if z.t * 9 >= cf:
                    z.t = 0
                    if z.state == "attack_b" and (self.barricade <= 0 or z.x - z.w // 2 > BARRICADE_X + 40):
                        z.state = "walk"
                    if z.state == "attack_p" and (self.hp <= 0 or z.x - z.w // 2 > self.px + 50):
                        z.state = "walk" if self.hp > 0 else "idle"
            elif z.state == "downed":
                z.kb *= 0.90
                z.x += z.kb * dt
                if z.t > 2.6:
                    z.state = "walk"
                    z.t = 0
            elif z.state == "dying":
                if z.t > 1.1:
                    z.state = "dead"
                    self.corpses.append((z.x, z.y, z.type, self.g_time))
        self.zombies = [z for z in self.zombies if z.state != "dead"]

        # projectiles
        for p in self.projects:
            p["t"] += dt
            if p["kind"] == "lob":
                p["vy"] += 700 * dt
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            hit = p["y"] >= GROUND - 4
            for z in self.zombies:
                if z.state not in ("dead", "dying") and z.bbox().collidepoint(p["x"], p["y"]):
                    hit = True
                    break
            if hit:
                self.explode(p["x"], p["y"], 80, p["dmg"])
                p["dead"] = True
        self.projects = [p for p in self.projects if not p.get("dead") and p["x"] < 1400]

        # particles
        self.tracers = [(a, b, c, d, t - dt) for (a, b, c, d, t) in self.tracers if t > 0]
        nb = []
        for (x, y, vx, vy, t) in self.blood:
            vy += 800 * dt
            x += vx * dt
            y += vy * dt
            t -= dt
            if t > 0 and y < GROUND + 4:
                nb.append((x, y, vx, vy, t))
        self.blood = nb
        self.pops = [(x, y - 34 * dt, s, c, t - dt) for (x, y, s, c, t) in self.pops if t > 0]
        self.corpses = [(x, y, t, tm) for (x, y, t, tm) in self.corpses if self.g_time - tm < 6]
        self.shake = max(0.0, self.shake - 14 * dt)

        if self.hp <= 0 and self.phase != "over":
            self.phase = "over"

    def explode(self, x, y, r, dmg):
        self.shake = 7.0
        for z in self.zombies:
            if z.state in ("dead", "dying"):
                continue
            d = math.hypot(z.x - x, (z.y - 40) - y)
            if d < r:
                z.hp -= dmg * (1 - d / r / 1.4)
                z.hit_flash = 0.15
                if z.hp <= 0:
                    self.kill_zombie(z)
                    self.money += z.val
        self.blood_burst(x, y, 16)
        self.pops.append((x, y - 60, "BOOM", AMBER, 0.8))

    # ----------------- draw -----------------
    def draw_bg(self):
        s = self.s
        for y in range(H):
            t = y / H
            c = (int(52 - 30 * t), int(38 - 18 * t), int(58 - 22 * t))
            pygame.draw.line(s, c, (0, y), (W, y))
        # blood moon
        pygame.draw.circle(s, (188, 74, 66), (1080, 130), 44)
        pygame.draw.circle(s, (150, 54, 50), (1080, 130), 44, 6)
        # far ruins (parallax)
        rng = random.Random(7)
        for k in range(14):
            bx = (k * 137 + (self.px * -0.12)) % 1500 - 100
            bh = 60 + (k * 53) % 130
            bw = 40 + (k * 29) % 60
            pygame.draw.rect(s, (30, 26, 40), (bx, GROUND - bh, bw, bh))
            for wy in range(int(GROUND - bh) + 10, GROUND - 8, 18):
                if rng.random() < 0.25:
                    pygame.draw.rect(s, (120, 96, 40), (bx + 6, wy, 6, 8))
        # ground
        pygame.draw.rect(s, (44, 40, 34), (0, GROUND, W, H - GROUND))
        pygame.draw.rect(s, (58, 52, 42), (0, GROUND, W, 6))
        for k in range(0, W, 46):
            pygame.draw.line(s, (38, 34, 28), (k, GROUND + 6), (k - 12, GROUND + 26))
        # dead fence behind player zone
        for k in range(6):
            fx = 40 + k * 60
            pygame.draw.rect(s, (52, 44, 36), (fx, GROUND - 44, 6, 44))

    def draw_barricade(self):
        s = self.s
        frac = self.barricade / self.barricade_max
        planks = max(0, int(round(frac * 6)))
        for k in range(planks):
            y0 = GROUND - 18 - k * 16
            pygame.draw.rect(s, (110, 78, 44), (BARRICADE_X - 10, y0, 26, 14))
            pygame.draw.rect(s, (66, 46, 26), (BARRICADE_X - 10, y0, 26, 3))
        pygame.draw.rect(s, (66, 52, 34), (BARRICADE_X - 14, GROUND - 104, 5, 104))
        pygame.draw.rect(s, (66, 52, 34), (BARRICADE_X + 14, GROUND - 104, 5, 104))
        if planks == 0:
            f = self.a.font_tiny.render("BARRICADE DESTROYED", 1, RED)
            s.blit(f, (BARRICADE_X - 60, GROUND - 60))

    def draw_zombie(self, z):
        clip = dict(walk="run", attack="attack", attack_b="attack", attack_p="attack",
                    hurt="hurt", downed="idle", dying="death", idle="idle")[z.state]
        fi = int(z.t * 9 if z.state.startswith("attack") else z.t * 8)
        img = self.a.zombie_frame(z.type, clip, "w", fi)
        if z.state == "downed":
            img = pygame.transform.rotate(img, 78)
        if z.hit_flash > 0:
            img = img.copy()
            img.fill((255, 255, 255, 140), special_flags=pygame.BLEND_RGBA_ADD)
        self.s.blit(img, (z.x - img.width // 2, z.y - img.height + 4))
        # hp bar
        if z.state not in ("dead",):
            b = z.bbox()
            pygame.draw.rect(self.s, (40, 24, 30), (b.x, b.y - 12, b.w, 5))
            pygame.draw.rect(self.s, RED, (b.x, b.y - 12, int(b.w * max(0, z.hp) / z.max_hp), 5))

    def draw_player(self):
        if self.hp <= 0:
            return
        moving = abs(self.pvx) > 1
        if self.kick_t > 0:
            set_name, fi = "kick", 0 if self.kick_t > 0.14 else 1
        elif not self.on_ground:
            set_name, fi = ("jump", 0) if self.vy < 0 else ("jump", 1)
        elif self.fire_anim_active():
            wid = SLOT_ORDER[self.slot]
            set_name = "fire_%s" % wid
            info = self.a.side_meta["sets"][set_name]
            fi = 0
        elif moving:
            set_name, fi = "run", int(self.g_time * 10) % 8
        else:
            set_name, fi = "idle", int(self.g_time * 4) % 4
        img = self.a.hero[set_name][fi % len(self.a.hero[set_name])]
        if self.face == -1:
            img = pygame.transform.flip(img, True, False)
        # aim tilt: rotate slightly toward aim for up/down shots
        ang = -math.degrees(math.asin(max(-0.8, min(0.8, self.aim[1])))) * 0.35
        img = pygame.transform.rotate(img, ang)
        self.s.blit(img, (self.px - 50, self.py - 78))
        # aim laser hint
        mx, my = self.muzzle()
        gx = mx + self.aim[0] * 60
        gy = my + self.aim[1] * 60
        pygame.draw.line(self.s, (255, 255, 255, 60), (mx, my), (gx, gy), 1)

    def draw_fx(self):
        s = self.s
        for (x0, y0, x1, y1, t) in self.tracers:
            pygame.draw.line(s, (255, 214, 140), (x0, y0), (x1, y1), 3)
            pygame.draw.line(s, (255, 255, 255), (x0, y0), (x1, y1), 1)
        for (x, y, vx, vy, t) in self.blood:
            pygame.draw.circle(s, (168, 34, 40), (int(x), int(y)), 2)
        for p in self.projects:
            if p["kind"] == "rocket":
                pygame.draw.polygon(s, (148, 156, 166),
                                    [(p["x"] + 6, p["y"]), (p["x"] - 3, p["y"] - 4),
                                     (p["x"] - 5, p["y"]), (p["x"] - 3, p["y"] + 4)])
                pygame.draw.circle(s, AMBER, (int(p["x"] + 8), int(p["y"])), 2)
            else:
                pygame.draw.circle(s, (90, 96, 70), (int(p["x"]), int(p["y"])), 5)
        for (x, y, typ, t) in self.corpses:
            img = self.a.zombie_frame(typ, "death", "w", 6)
            img = pygame.transform.rotate(img, 90)
            img.set_alpha(max(0, int(255 * (1 - (self.g_time - t) / 6))))
            s.blit(img, (x - img.width // 2, GROUND - img.height + 4))

    def draw_hud(self):
        s = self.s
        # vitals
        pygame.draw.rect(s, (20, 16, 30), (26, H - 118, 304, 92), border_radius=8)
        pygame.draw.rect(s, (70, 60, 92), (26, H - 118, 304, 92), 1, border_radius=8)
        s.blit(self.a.font_med.render("SCOUT", 1, WHITE), (44, H - 108))
        for k, (lab, val, col) in enumerate((("HP", self.hp, (146, 206, 106)),
                                             ("BAR", self.barricade / self.barricade_max * 100, AMBER),
                                             ("XP", 62, (96, 160, 226)))):
            y0 = H - 74 + k * 16
            s.blit(self.a.font_tiny.render(lab, 1, (150, 142, 170)), (44, y0))
            pygame.draw.rect(s, (38, 33, 52), (84, y0 + 2, 216, 10), border_radius=3)
            pygame.draw.rect(s, col, (84, y0 + 2, int(216 * max(0, val) / 100), 10), border_radius=3)
        # money + wave
        s.blit(self.a.font_med.render("$ %d" % self.money, 1, (146, 206, 106)), (W - 220, 26))
        s.blit(self.a.font_small.render("DAY %d  WAVE %d/%d" % (self.day, max(1, self.wave), self.waves_today),
                                        1, WHITE), (W - 220, 54))
        # ammo
        wid = SLOT_ORDER[self.slot]
        s.blit(self.a.font_small.render(wid.replace("_", " ").upper(), 1, (160, 152, 178)), (W - 250, H - 110))
        s.blit(self.a.font_big.render("%d" % self.ammo[wid], 1, AMBER), (W - 250, H - 86))
        s.blit(self.a.font_med.render("/ %d" % self.reserve[wid], 1, WHITE), (W - 160, H - 60))
        if self.reload_t > 0:
            s.blit(self.a.font_small.render("RELOADING…", 1, AMBER), (W - 250, H - 130))
        # hotbar
        slot, gap = 52, 6
        x0 = (W - (slot * 8 + gap * 7)) // 2
        for k, w_ in enumerate(SLOT_ORDER):
            sx = x0 + k * (slot + gap)
            sel = k == self.slot
            r = pygame.Rect(sx, H - 60, slot, 50)
            locked = not self.owned[w_]
            pygame.draw.rect(s, (74, 56, 28) if sel else (30, 25, 44), r, border_radius=6)
            pygame.draw.rect(s, AMBER if sel else ((60, 52, 74) if not locked else (44, 38, 58)),
                             r, 2 if sel else 1, border_radius=6)
            ic = pygame.transform.scale_by(self.a.icons[w_], 0.55)
            if locked:
                ic.set_alpha(70)
            s.blit(ic, (sx + (slot - ic.get_width()) // 2, H - 55 + (40 - ic.get_height()) // 2))
            if locked:
                day = WEAPONS[w_]["day"]
                s.blit(self.a.font_tiny.render("D%d" % day, 1, RED), (sx + 4, H - 58))
        # crosshair at aim point
        cx = 46 + self.aim[0] * 0 + int((self.px - 50 + 50)) + 0
        # build phase: timer + shop
        if self.phase == "build":
            t = self.build_t
            bar = pygame.Rect(W // 2 - 130, 22, 260, 26)
            pygame.draw.rect(s, (20, 16, 30), bar, border_radius=6)
            pygame.draw.rect(s, (70, 60, 92), bar, 1, border_radius=6)
            pygame.draw.rect(s, AMBER, (bar.x + 2, bar.y + 2, int((bar.w - 4) * (1 - t / 15.0)), bar.h - 4),
                             border_radius=4)
            s.blit(self.a.font_small.render("NEXT WAVE IN %0.0fs   [TAB] SKIP" % max(0, t), 1, WHITE),
                   (W // 2 - 118, 27))
            # shop panel
            pygame.draw.rect(s, (20, 16, 30), (W // 2 - 250, 64, 500, 108), border_radius=8)
            pygame.draw.rect(s, (70, 60, 92), (W // 2 - 250, 64, 500, 108), 1, border_radius=8)
            items = ["[1] AMMO REFILL  $60", "[2] MEDKIT  $80",
                     "[3] REPAIR BARRICADE  $120"]
            nxt = next((k for k in SLOT_ORDER if not self.owned[k]), None)
            if nxt:
                w_ = WEAPONS[nxt]
                items.append("[4] UNLOCK %s $%d %s" % (nxt.replace("_", " ").upper(), w_["cost"],
                                                       "(D%d+)" % w_["day"] if self.day < w_["day"] else ""))
            for k, it in enumerate(items):
                col = WHITE if k % 2 == 0 else (170, 162, 190)
                s.blit(self.a.font_small.render(it, 1, col), (W // 2 - 236, 74 + k * 24))
        elif self.msg:
            txt, ttl, col = self.msg
            self.a_text(txt, (W // 2, 120), self.a.font_big, col)
        if self.phase == "over":
            ov = pygame.Surface((W, H), pygame.SRCALPHA)
            ov.fill((12, 8, 14, 170))
            self.s.blit(ov, (0, 0))
            self.a_text("THEY GOT YOU", (W // 2, 240), self.a.font_big, RED)
            self.a_text("Survived %d day(s), wave %d" % (self.day, max(1, self.wave)),
                        (W // 2, 300), self.a.font_med, WHITE)
            self.a_text("Kills paid $%d — try again, survivor" % self.money,
                        (W // 2, 336), self.a.font_small, (170, 162, 190))
        self.a_text("THEY ARE PIXELING — a 'They Are Coming' tribute (CC0, pygame-ce)",
                    (W // 2, 8), self.a.font_tiny, (130, 122, 150))

    def a_text(self, txt, pos, font, col):
        r = font.render(txt, 1, INK).get_rect(midtop=pos)
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            self.s.blit(font.render(txt, 1, INK), r.move(dx, dy))
        self.s.blit(font.render(txt, 1, col), r)

    def draw_pops(self):
        for (x, y, txt, col, t) in self.pops:
            f = self.a.font_small if t > 0.4 else self.a.font_tiny
            self.a_text(txt, (int(x), int(y)), f, col)

    # ----------------- capture -----------------
    def snapshot(self, name):
        if name and name not in self.shots_taken:
            pygame.image.save(self.s, os.path.join(SHOTS, name))
            self.shots_taken.add(name)
            print("saved", name)

    def grab(self):
        if self.frame % 3 == 0 and len(self.clip) < 100:
            raw = pygame.image.tostring(self.s, "RGB")
            self.clip.append(Image.frombytes("RGB", (W, H), raw).resize((640, 360), Image.NEAREST))

    # ----------------- main loop -----------------
    def run(self, frames=1500):
        self.reset()
        fired_beats = set()
        seen = dict(wave=False, runner=False, chew=False, head=False, kick=False,
                    rocket=False, first_wave_done=False)

        def beat(cond, name):
            if cond and name not in fired_beats:
                fired_beats.add(name)
                self.snapshot(name)

        for f in range(frames):
            self.frame = f
            inp = self.read_input()
            if self.play:
                self.clock.tick(FPS)
            dt = 1.0 / FPS
            self.update(dt, inp)

            self.s.fill((24, 20, 34))
            sh = int(self.shake)
            ox, oy = self.rng.randint(-sh, sh) if sh else 0, self.rng.randint(-sh, sh) if sh else 0
            self.s.scroll(ox, oy)
            self.draw_bg()
            self.draw_barricade()
            # shadows
            sh_ = pygame.Surface((W, H), pygame.SRCALPHA)
            pygame.draw.ellipse(sh_, (8, 6, 12, 100), (self.px - 34, GROUND - 8, 68, 16))
            for z in self.zombies:
                pygame.draw.ellipse(sh_, (8, 6, 12, 90), (z.x - 30, GROUND - 8, 60, 14))
            self.s.blit(sh_, (0, 0))
            ents = [("z", z.x) for z in self.zombies] + [("p", self.px)]
            for kind, x in sorted(ents, key=lambda e: e[1]):
                if kind == "p":
                    self.draw_player()
                else:
                    z = next(zz for zz in self.zombies if zz.x == x)
                    self.draw_zombie(z)
            self.draw_fx()
            self.draw_pops()
            self.draw_hud()

            if not self.play:
                beat(f >= 40, "engine2d_build.png")
                beat(self.phase == "wave" and any(z.x < 1245 for z in self.zombies),
                     "engine2d_wave_start.png")
                beat(any(z.state == "attack_b" and z.x < BARRICADE_X + 70 for z in self.zombies),
                     "engine2d_barricade.png")
                beat(len(self.tracers) > 0, "engine2d_rifle.png")
                beat(any("HEADSHOT" in p[2] for p in self.pops), "engine2d_headshot.png")
                beat(self.kick_t > 0.1, "engine2d_kick.png")
                beat(any(z.type == "runner" and z.x < 1100 for z in self.zombies),
                     "engine2d_runners.png")
                beat(any(p["kind"] == "rocket" for p in self.projects), "engine2d_missile.png")
                beat(self.phase == "over" and f % 30 == 5, "engine2d_gameover.png")
                beat(any(z.type == "brute" for z in self.zombies),
                     "engine2d_brute.png")
                beat(len(self.zombies) >= 6, "engine2d_horde.png")
                beat(any("HP" in p[2] for p in self.pops), "engine2d_medkit.png")
                beat(self.slot == SLOT_ORDER.index("sniper_rifle") and len(self.tracers) > 0,
                     "engine2d_sniper.png")
                self.grab()
            pygame.display.flip()

        if not self.play:
            pal = [fr.convert("P", palette=Image.ADAPTIVE, colors=64) for fr in self.clip]
            pal[0].save(os.path.join(GIFS, "engine2d_gameplay.gif"), save_all=True,
                        append_images=pal[1:], duration=100, loop=0, optimize=True)
            print("saved engine2d_gameplay.gif (%d frames)" % len(pal))


if __name__ == "__main__":
    g = Game(play="--play" in sys.argv)
    if "--play" in sys.argv:
        while True:
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    sys.exit(0)
            g.update(1.0 / FPS, g.read_input())
            g.draw_frame()
            pygame.display.flip()
            g.clock.tick(FPS)
    else:
        g.run()
