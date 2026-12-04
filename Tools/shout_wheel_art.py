"""The wheel's shapes: geometry shared by the spec, and the PNGs drawn from it (stdlib only, Python 3.7+).

python Tools/shout_wheel_art.py [out_dir]   writes Tools/art/*.png (Tools/shout_wheel_import.py does it too,
                                            then imports them as textures into /Game/_ShoutWheel/Art).

Units are Slate units at 1920x1080 (the wheel's layout units); the PNGs have PX pixels per unit, so they stay
sharp at 4K. Every shape is white: the wheel tints it. Each shape is drawn from a signed distance (negative
inside), so edges are smooth without supersampling.

The wheel is an octagonal ring cut into 8 petals, with sharp corners like the game's own octagons and badges.
petal_fill / petal_edge   the top petal: a trapezoid between two flat edges (A_IN, A_OUT from the centre) and two
                          sides GAP apart from the next petal. The wheel turns one widget per slot round the
                          wheel's centre (RenderTransformPivot below the box).
petal_bar                 the thick bar along the petal's outer edge (the orange rule of the game's panels).
pointer                   an arrow (white body, dark outline), its tip at POINTER_TIP.
"""
import math
import os
import struct
import sys
import zlib

PX = 2                    # pixels per Slate unit

A_IN = 116.0              # centre to a petal's inner edge
A_OUT = 292.0             # centre to its outer edge
GAP = 16.0                # straight gap between two petals
EDGE = 2.0                # thin outline
BAR = 5.0                 # the outer bar
MARGIN = 4.0              # transparent border round each shape
HALF = math.radians(22.5)

# The top petal's box, in wheel coordinates (y down, the wheel's centre at 0, 0).
PETAL_X0 = -math.ceil(A_OUT * math.tan(HALF) + MARGIN)
PETAL_Y0 = -(A_OUT + MARGIN)
PETAL_Y1 = -(A_IN - MARGIN)
PETAL_W = -2 * PETAL_X0
PETAL_H = PETAL_Y1 - PETAL_Y0
PETAL_PIVOT = (0.5, -PETAL_Y0 / PETAL_H)           # the wheel's centre, in the box's normalised coordinates
PETAL_SHIFT = -(PETAL_PIVOT[1] - 0.5) * PETAL_H    # render translation Y that puts the pivot on the centre
OUTER_R = A_OUT / math.cos(HALF)                   # centre to the ring's outer corners

POINTER_SIZE = 32
POINTER_TIP = (3.0, 3.0)
_ARROW = [(0, 0), (0, 21), (5, 16.5), (8.6, 24.5), (12.2, 23), (8.7, 15.2), (15, 15.2)]
_OUTLINE = 1.4


def _cover(d):
    """Share of a pixel inside, from the signed distance d (Slate units) of its centre."""
    return min(1.0, max(0.0, 0.5 - d * PX))


def petal_distance(x, y):
    u = -y                                 # distance along the petal's direction (up)
    flat = max(A_IN - u, u - A_OUT)
    s, c = math.sin(HALF), math.cos(HALF)
    right = GAP / 2 - (-c * x - s * y)    # inward normals of the two sides
    left = GAP / 2 - (c * x - s * y)
    return max(flat, right, left)


def bar_distance(x, y):
    return max(petal_distance(x, y), (A_OUT - BAR) - (-y))


def _segment(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def arrow_distance(x, y):
    pts = _ARROW
    d = min(_segment(x, y, *pts[i], *pts[(i + 1) % len(pts)]) for i in range(len(pts)))
    inside = False
    for i in range(len(pts)):
        (ax, ay), (bx, by) = pts[i], pts[(i + 1) % len(pts)]
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            inside = not inside
    return -d if inside else d


def _png(path, width, height, rows):
    raw = b"".join(b"\x00" + bytes(row) for row in rows)

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def _draw(path, x0, y0, w, h, pixel):
    """pixel(x, y) -> (grey 0..1, alpha 0..1) at a Slate point; writes a w x h unit image."""
    width, height = int(w * PX), int(h * PX)
    rows = []
    for j in range(height):
        row = bytearray()
        y = y0 + (j + 0.5) / PX
        for i in range(width):
            grey, alpha = pixel(x0 + (i + 0.5) / PX, y)
            row += bytes((int(grey * 255 + 0.5),) * 3 + (int(alpha * 255 + 0.5),))
        rows.append(row)
    _png(path, width, height, rows)


def _fill(dist):
    return lambda x, y: (1.0, _cover(dist(x, y)))


def _edge(dist):
    def pixel(x, y):
        d = dist(x, y)
        return 1.0, max(0.0, _cover(d) - _cover(d + EDGE))
    return pixel


def _pointer(x, y):
    d = arrow_distance(x - POINTER_TIP[0], y - POINTER_TIP[1])
    return _cover(d), _cover(d - _OUTLINE)


def _right_mouse(x, y):
    # Capsule outline with the upper-right button filled.
    d = math.hypot(x - 8, y - min(13, max(7, y))) - 6.5
    rim = _cover(d) - _cover(d + 1.4)
    button = _cover(max(d + 0.6, 8.5 - x, y - 9.5))
    return 1.0, max(rim, button)


def _preview_icon(x, y):
    # The widget tints the square orange. The play triangle stays black.
    distance = max(5 - x, (x - 12) * 0.6 + abs(y - 8))
    return 1.0 - _cover(distance), 1.0


def write_all(out):
    os.makedirs(out, exist_ok=True)
    for old in ("hub_fill", "hub_edge", "petal_fill", "petal_edge", "petal_bar", "pointer"):
        if os.path.exists(os.path.join(out, old + ".png")):
            os.remove(os.path.join(out, old + ".png"))
    files = []
    petal = (PETAL_X0, PETAL_Y0, PETAL_W, PETAL_H)
    for name, box, pixel in (
            ("petal_fill", petal, _fill(petal_distance)),
            ("petal_edge", petal, _edge(petal_distance)),
            ("petal_bar", petal, _fill(bar_distance)),
            ("play", (0, 0, 16, 16), _preview_icon),
            ("right_mouse", (0, 0, 16, 20), _right_mouse),
            ("pointer", (0, 0, POINTER_SIZE, POINTER_SIZE), _pointer)):
        path = os.path.join(out, name + ".png")
        _draw(path, *box, pixel)
        files.append(path)
    return files


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    for p in write_all(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "art")):
        print(p)
