"""
Assemble animated GIFs from the exported frames (CC0).

  gifs/fire_<weapon>_SE.gif   per-weapon fire cycle (2x nearest upscale)
  gifs/hero_walk_SE.gif       8-frame walk cycle with the assault rifle
"""

import os

from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "out")
GIFS = os.path.join(ROOT, "gifs")
os.makedirs(GIFS, exist_ok=True)

FIRE_N = {"pistol": 3, "smg": 4, "shotgun": 5, "assault_rifle": 3,
          "sniper_rifle": 6, "lmg": 4, "grenade_launcher": 4, "missile_launcher": 6}


def load_frames(dirpath, names, scale=2.0):
    frames = []
    for n in names:
        img = Image.open(os.path.join(dirpath, n)).convert("RGBA")
        img = img.resize((int(img.width * scale), int(img.height * scale)), Image.NEAREST)
        frames.append(img)
    return frames


def save_gif(frames, path, duration=110):
    pal = [f.convert("P", palette=Image.ADAPTIVE, colors=64) for f in frames]
    pal[0].save(path, save_all=True, append_images=pal[1:], duration=duration,
                loop=0, optimize=True, transparency=0, disposal=2)
    print("saved", os.path.basename(path))


def main():
    for wid, n in FIRE_N.items():
        frames = load_frames(os.path.join(OUT, "hero", "fire_%s" % wid),
                             ["SE_%02d.png" % f for f in range(n)])
        save_gif(frames, os.path.join(GIFS, "fire_%s_SE.gif" % wid),
                 duration=90 if wid in ("smg", "lmg") else 120)
    frames = load_frames(os.path.join(OUT, "hero", "walk_assault_rifle"),
                         ["SE_%02d.png" % f for f in range(8)])
    save_gif(frames, os.path.join(GIFS, "hero_walk_SE.gif"), duration=130)


if __name__ == "__main__":
    main()
