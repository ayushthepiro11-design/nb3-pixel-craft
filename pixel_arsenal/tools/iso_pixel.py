"""
Clean-room 2.5D isometric pixel-art rasterizer (CC0).

Camera: fixed 2:1 dimetric (classic isometric pixel art), elevation ~30 deg,
light from upper-left, 1px dark-plum outer outline, 4-tone per-material shading.
Every sprite in the arsenal is rendered through this single camera so weapons and
protagonist share one exact pixel grid, one light direction, and one palette.
"""

import math
import numpy as np
from PIL import Image

# Dark plum outline (never pure black) per nb3-pixel-prop-craft rules
OUTLINE = (26, 21, 34, 255)
RIM = (255, 246, 214, 255)
LIGHT = np.array([-0.45, 0.80, 1.00], dtype=np.float32)
LIGHT /= np.linalg.norm(LIGHT)


def v_add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def v_sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def v_scale(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def v_dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def v_norm(a):
    l = math.sqrt(v_dot(a, a)) or 1.0
    return (a[0] / l, a[1] / l, a[2] / l)


def v_cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def rot_z(p, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c, p[2])


def rot_y(p, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return (p[0] * c + p[2] * s, p[1], -p[0] * s + p[2] * c)


def rot_x(p, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return (p[0], p[1] * c - p[2] * s, p[1] * s + p[2] * c)


def tone_index(normal):
    """Map a face normal to one of 4 discrete tones (0=shadow .. 3=light)."""
    ndotl = float(np.dot(np.array(normal, dtype=np.float32), LIGHT))
    # Quantize into 4 bands; tuned for 2:1 dimetric top/left/right faces
    if ndotl >= 0.62:
        return 3
    if ndotl >= 0.22:
        return 2
    if ndotl >= -0.22:
        return 1
    return 0


class IsoCanvas:
    """Z-buffered 2:1 isometric pixel canvas with flat-shaded 3D primitives."""

    def __init__(self, w, h, scale=1.0, origin=None):
        self.w, self.h = int(w), int(h)
        self.scale = float(scale)
        self.origin = origin or (self.w * 0.5, self.h * 0.58)
        self.zbuf = np.full((self.h, self.w), -1e9, dtype=np.float32)
        self.cbuf = np.zeros((self.h, self.w, 4), dtype=np.uint8)
        self.pbuf = np.zeros((self.h, self.w), dtype=np.uint16)  # part id

    def project(self, p):
        x, y, z = p
        s = self.scale
        sx = self.origin[0] + (x - y) * s
        sy = self.origin[1] + (x + y) * 0.5 * s - z * s
        depth = (x + y + z) * 0.57735  # larger = nearer the camera
        return sx, sy, depth

    def _tri(self, a, b, c, rgb, pid):
        """Rasterize a projected triangle with linear depth interpolation."""
        (ax, ay, az), (bx, by, bz), (cx, cy, cz) = a, b, c
        x0 = max(0, int(math.floor(min(ax, bx, cx))))
        x1 = min(self.w - 1, int(math.ceil(max(ax, bx, cx))))
        y0 = max(0, int(math.floor(min(ay, by, cy))))
        y1 = min(self.h - 1, int(math.ceil(max(ay, by, cy))))
        if x0 > x1 or y0 > y1:
            return
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-8:
            return
        inv = 1.0 / den
        xs = np.arange(x0, x1 + 1, dtype=np.float32) + 0.5
        ys = np.arange(y0, y1 + 1, dtype=np.float32) + 0.5
        dx, dy = np.meshgrid(xs - cx, ys - cy)
        w0 = ((by - cy) * dx + (cx - bx) * dy) * inv
        w1 = ((cy - ay) * dx + (ax - cx) * dy) * inv
        w2 = 1.0 - w0 - w1
        hit = (w0 >= -1e-5) & (w1 >= -1e-5) & (w2 >= -1e-5)
        if not np.any(hit):
            return
        z = w0 * az + w1 * bz + w2 * cz
        sub = self.zbuf[y0:y1 + 1, x0:x1 + 1]
        upd = hit & (z > sub)
        if not np.any(upd):
            return
        sub[upd] = z[upd]
        self.cbuf[y0:y1 + 1, x0:x1 + 1][upd] = rgb
        self.pbuf[y0:y1 + 1, x0:x1 + 1][upd] = pid

    def _face(self, verts, normal, ramp, pid, bias=0.0):
        t = tone_index(normal)
        col = (*ramp[t], 255)
        proj = [self.project(v) for v in verts]
        proj = [(p[0], p[1], p[2] + bias) for p in proj]
        for i in range(1, len(proj) - 1):
            self._tri(proj[0], proj[i], proj[i + 1], col, pid)

    def box(self, center, size, ramp, pid=1, yaw=0.0, pitch=0.0, roll=0.0, bias=0.0):
        """Oriented box: center (x,y,z), size (sx,sy,sz), local rotation yaw/pitch/roll."""
        cx, cy, cz = center
        sx, sy, sz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
        xform = lambda p: rot_z(rot_y(rot_x(p, roll), pitch), yaw)
        corners = {}
        for ix in (-1, 1):
            for iy in (-1, 1):
                for iz in (-1, 1):
                    p = xform((ix * sx, iy * sy, iz * sz))
                    corners[(ix, iy, iz)] = (cx + p[0], cy + p[1], cz + p[2])
        faces = [
            ([(1, -1, 1), (1, 1, 1), (1, 1, -1), (1, -1, -1)], (1, 0, 0)),
            ([(-1, 1, 1), (-1, -1, 1), (-1, -1, -1), (-1, 1, -1)], (-1, 0, 0)),
            ([(-1, 1, 1), (1, 1, 1), (1, 1, -1), (-1, 1, -1)], (0, 1, 0)),
            ([(1, -1, 1), (-1, -1, 1), (-1, -1, -1), (1, -1, -1)], (0, -1, 0)),
            ([(-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)], (0, 0, 1)),
            ([(-1, 1, -1), (1, 1, -1), (1, -1, -1), (-1, -1, -1)], (0, 0, -1)),
        ]
        for keys, n_local in faces:
            n = v_norm(xform(n_local))
            if n[0] + n[1] + n[2] <= 0.02:
                continue  # backface
            self._face([corners[k] for k in keys], n, ramp, pid, bias)

    def cylinder(self, p0, p1, r0, r1, ramp, pid=1, sides=10, bias=0.0, cap=True):
        """Tapered cylinder / frustum along p0 -> p1 with banded pixel shading."""
        axis = v_sub(p1, p0)
        length = math.sqrt(v_dot(axis, axis))
        if length < 1e-6:
            return
        ax = v_scale(axis, 1.0 / length)
        ref = (0, 0, 1) if abs(ax[2]) < 0.9 else (1, 0, 0)
        u = v_norm(v_cross(ax, ref))
        v = v_norm(v_cross(ax, u))
        ring0, ring1, normals = [], [], []
        for i in range(sides):
            ang = 2.0 * math.pi * i / sides
            n = v_norm(v_add(v_scale(u, math.cos(ang)), v_scale(v, math.sin(ang))))
            normals.append(n)
            ring0.append(v_add(p0, v_scale(n, r0)))
            ring1.append(v_add(p1, v_scale(n, r1)))
        for i in range(sides):
            j = (i + 1) % sides
            n = v_norm(v_add(normals[i], normals[j]))
            if n[0] + n[1] + n[2] <= -0.05:
                continue
            self._face([ring0[i], ring0[j], ring1[j], ring1[i]], n, ramp, pid, bias)
        if cap and r1 > 0.15:
            self._face(ring1, ax, ramp, pid, bias)
        if cap and r0 > 0.15:
            self._face(list(reversed(ring0)), v_scale(ax, -1), ramp, pid, bias)

    def ellipsoid(self, center, radii, ramp, pid=1, yaw=0.0, pitch=0.0, bias=0.0, rings=8, segs=10):
        """Shaded ellipsoid (heads, limbs, joints, rocket noses)."""
        rx, ry, rz = radii
        xform = lambda p: rot_y(rot_z(p, yaw), pitch)
        def surf(theta, phi):  # theta: polar from +Z, phi: azimuth
            lp = (rx * math.sin(theta) * math.cos(phi),
                  ry * math.sin(theta) * math.sin(phi),
                  rz * math.cos(theta))
            n = v_norm((math.sin(theta) * math.cos(phi) / rx,
                        math.sin(theta) * math.sin(phi) / ry,
                        math.cos(theta) / rz))
            return v_add(center, xform(lp)), v_norm(xform(n))
        grid = []
        for i in range(rings + 1):
            th = math.pi * i / rings
            row = []
            for j in range(segs):
                ph = 2.0 * math.pi * j / segs
                row.append(surf(th, ph))
            grid.append(row)
        for i in range(rings):
            for j in range(segs):
                k = (j + 1) % segs
                (a, na), (b, nb) = grid[i][j], grid[i][k]
                (c, nc), (d, nd) = grid[i + 1][k], grid[i + 1][j]
                n = v_norm(v_add(v_add(na, nb), v_add(nc, nd)))
                if n[0] + n[1] + n[2] <= -0.05:
                    continue
                self._face([a, b, c, d], n, ramp, pid, bias)

    def finish(self, outline=True, rim_light=False, crease=True, prune=True):
        """Apply pixel-art finishing: prune spurs, closed 1px outline, creases, optional rim."""
        mask = self.cbuf[:, :, 3] > 0
        if prune:
            nb = (np.roll(mask, 1, 0).astype(int) + np.roll(mask, -1, 0).astype(int)
                  + np.roll(mask, 1, 1).astype(int) + np.roll(mask, -1, 1).astype(int))
            spur = mask & (nb <= 1)
            self.cbuf[spur] = 0
            self.pbuf[spur] = 0
            # Remove tiny disconnected islands (<= 2 pixels) via BFS
            mask = self.cbuf[:, :, 3] > 0
            seen = np.zeros_like(mask)
            ys, xs = np.where(mask)
            for y0, x0 in zip(ys, xs):
                if seen[y0, x0]:
                    continue
                stack = [(int(y0), int(x0))]
                seen[y0, x0] = True
                comp = []
                while stack:
                    y, x = stack.pop()
                    comp.append((y, x))
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        ny, nx = y + dy, x + dx
                        if 0 <= ny < self.h and 0 <= nx < self.w and mask[ny, nx] and not seen[ny, nx]:
                            seen[ny, nx] = True
                            stack.append((ny, nx))
                if len(comp) <= 2:
                    for y, x in comp:
                        self.cbuf[y, x] = 0
                        self.pbuf[y, x] = 0
            mask = self.cbuf[:, :, 3] > 0

        out = self.cbuf.copy()
        up = np.roll(mask, 1, 0)
        dn = np.roll(mask, -1, 0)
        lt = np.roll(mask, 1, 1)
        rt = np.roll(mask, -1, 1)
        dil4 = up | dn | lt | rt
        outer = dil4 & (~mask)

        # Internal occlusion seams between distinct parts
        if crease:
            seam = np.zeros((self.h, self.w), dtype=bool)
            for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
                pn = np.roll(np.roll(self.pbuf, dy, axis=0), dx, axis=1)
                zn = np.roll(np.roll(self.zbuf, dy, axis=0), dx, axis=1)
                seam |= mask & (pn > 0) & (pn != self.pbuf) & (zn > self.zbuf + 1.6)
            # Suppress isolated 1px seam specks
            cnt = np.zeros((self.h, self.w), dtype=int)
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dy or dx:
                        cnt += np.roll(np.roll(seam, dy, 0), dx, 1).astype(int)
            seam &= (cnt >= 1)
            out[seam] = OUTLINE

        if outline:
            out[outer] = OUTLINE

        # Crisp 1px warm rim highlight on the sunlit upper-left silhouette
        if rim_light:
            rim = mask & ((~up) | (~lt)) & (~outer)
            # Keep rim sparse and only on bright-ish facets
            bright = (out[:, :, 0].astype(int) + out[:, :, 1].astype(int) + out[:, :, 2].astype(int)) > 270
            rim &= bright
            # Thin to avoid double-thick white edges
            rim &= ~(np.roll(rim, 1, 0) | np.roll(rim, 1, 1))
            out[rim] = np.array(RIM, dtype=np.uint8)

        return Image.fromarray(out, "RGBA")


def crop_to_canvas(img, cell=None, pad=2):
    """Center the drawn content in a cell of fixed size, preserving anchor metadata."""
    alpha = img.getchannel("A")
    bbox = alpha.getbbox()
    if bbox is None:
        return img
    if cell is None:
        return img.crop((max(0, bbox[0] - pad), max(0, bbox[1] - pad),
                         min(img.width, bbox[2] + pad), min(img.height, bbox[3] + pad)))
    cw, ch = cell if isinstance(cell, tuple) else (cell, cell)
    out = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    x = (cw - (bbox[2] - bbox[0])) // 2 - bbox[0]
    y = (ch - (bbox[3] - bbox[1])) // 2 - bbox[1]
    out.alpha_composite(img, (int(x), int(y)))
    return out
