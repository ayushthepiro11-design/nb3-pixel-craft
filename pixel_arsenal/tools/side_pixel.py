"""
Side-view (pure 2D) pixel renderer — orthographic profile camera (CC0).

Subclasses IsoCanvas and swaps the projection only: everything else
(Z-buffer, 4-tone shading, part IDs, outline/finish) is inherited, so
weapons.py builders work unchanged in side view.
"""

import math

from iso_pixel import IsoCanvas


class SideCanvas(IsoCanvas):
    """Pure 2D side view: screen_x = x, screen_y = -z (up = up).

    Depth = y so parts with larger +y (front) draw over parts with -y (back),
    which is all a profile character needs from the Z-buffer.
    """

    def __init__(self, w, h, scale, origin):
        IsoCanvas.__init__(self, w, h, scale=scale, origin=origin)

    def project(self, p):
        x, y, z = p
        ox, oy = self.origin
        sx = ox + x * self.scale
        sy = oy - z * self.scale
        depth = y * 8.0 + z * 0.05   # front-over-back, tie-break upward
        return (sx, sy, depth)


def facing_light():
    """Side-view light: upper-left like the iso set."""
    v = (-0.62, 0.30, 0.72)
    n = math.sqrt(sum(c * c for c in v))
    return tuple(c / n for c in v)
