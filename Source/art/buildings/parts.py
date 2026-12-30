"""Doors, windows, chimneys and the things that stand around houses."""
from kit import *

OAK, DARK, PALE = "#5B3F2A", "#3F2B1D", "#9A7448"
STONES = ["#A79E8C", "#B8AE99", "#938B7D", "#A39277", "#8C8983", "#C0B59C"]
IRON = "#3A3D44"
GLASS = "#FFC766"
FLOWERS = ["#D9465A", "#F0B53A", "#E88AB0", "#F3EBDC"]


def swept(t):
    return 0.72 * t + 0.28 * t * t


def window(m, x, y, z, w, h, shutters="#3F7364", box=True, lintel=OAK, color=GLASS):
    """In a wall that looks to the front; the wall's surface is at z."""
    m.block((w, h, 0.004), (x, y + h / 2, z + 0.001), "glow", color, chamfer=0, skip=("-z",), by=0.06)
    f = 0.0085
    for s in (-1, 1):
        m.block((f, h + f, 0.016), (x + s * (w + f) / 2, y + h / 2, z + 0.006), "wood", lintel, jitter=0.0006, skip=("-z",))
    m.block((w + 0.034, f * 1.3, 0.02), (x, y + h + f / 2, z + 0.008), "wood", lintel, jitter=0.0008, skip=("-z",))
    m.block((w + 0.03, f, 0.026), (x, y - f / 2, z + 0.011), "wood", lintel, jitter=0.0006, skip=("-z",))
    m.block((0.0042, h, 0.007), (x, y + h / 2, z + 0.005), "wood", DARK, chamfer=0, skip=("-z",))
    for t in (0.36, 0.7):
        m.block((w, 0.0036, 0.006), (x, y + h * t, z + 0.005), "wood", DARK, chamfer=0, skip=("-z",))
    if shutters:
        for s in (-1, 1):
            sw = w * 0.52
            ax = (V((math.cos(0.16), 0, s * math.sin(0.16))), UP, V((-s * math.sin(0.16), 0, math.cos(0.16))))
            cx = x + s * (w / 2 + f + sw / 2 + 0.003)
            for i in range(3):
                m.block((sw / 3 - 0.0012, h + 0.006, 0.007), (cx + (i - 1) * sw / 3, y + h / 2, z + 0.007 + abs((i - 1) * s + 1) * 0.0018), "wood", shutters, axes=ax, chamfer=0.0014, by=0.14)
            for t in (0.2, 0.8):
                m.block((sw, 0.007, 0.005), (cx, y + h * t, z + 0.013), "wood", shutters, axes=ax, chamfer=0.001, by=0.05)
    if box:
        m.block((w + 0.02, 0.016, 0.022), (x, y - 0.016, z + 0.019), "wood", "#7A5436", jitter=0.0006)
        m.leaves([(x + (i - 1.5) * w * 0.3, y - 0.002, z + 0.02, 0.013) for i in range(4)], 15, 0.009, ["#4F7F38", "#6B9A44", R.choice(FLOWERS), R.choice(FLOWERS)])


def door(m, x, z, w, h, color="#6A4327", arch=True, y=0.0, straps=True):
    n = 5
    for i in range(n):
        px = x + (i - (n - 1) / 2) * w / n
        top = h - (0.0 if not arch else 0.32 * w * (abs(i - (n - 1) / 2) / (n / 2)) ** 2)
        m.block((w / n - 0.0012, top, 0.012), (px, y + top / 2, z + 0.002), "wood", color, axes=(UP, V((-1, 0, 0)), V((0, 0, 1))) if False else None, chamfer=0.0016, by=0.16, skip=("-z", "-y"))
    if straps:
        for t in (0.24, 0.7):
            m.block((w * 0.86, 0.0075, 0.004), (x - w * 0.04, y + h * t, z + 0.0095), "metal", IRON, chamfer=0.001)
    m.lathe([(0.0, 0), (0.0055, 0.002), (0.0055, 0.008), (0, 0.01)], 6, x + w * 0.32, y + h * 0.45, z + 0.014, "metal", "#C99A3C", cap=False)
    # Stones around it.
    k = 0.026
    rows = 4
    side = h - (0.3 * w if arch else 0)
    for s in (-1, 1):
        for i in range(rows):
            ww = k * (1.25 if (i + (s > 0)) % 2 else 0.9)
            m.block((ww, side / rows - 0.003, 0.03), (x + s * (w / 2 + ww / 2 + 0.001), y + side * (i + 0.5) / rows, z + 0.004), "stone", R.choice(STONES), chamfer=0.005, jitter=0.0016, skip=("-z",))
    if arch:
        count = 7
        rx, ry = w / 2 + k * 0.52, 0.3 * w + k * 0.62
        for i in range(count):
            a = math.pi * (i + 0.5) / count
            ax = V((-math.sin(a) * rx, math.cos(a) * ry, 0)).normalized()
            o = V((ax.y, -ax.x, 0))
            o = o if o.dot(V((math.cos(a), math.sin(a), 0))) > 0 else -o
            m.block((math.pi * (rx + ry) / 2 / count - 0.002, k * (1.35 if i == count // 2 else 1), 0.032), (x + math.cos(a) * rx, y + side + math.sin(a) * ry, z + 0.005), "stone", R.choice(STONES), axes=(ax, o, V((0, 0, 1))), chamfer=0.005, jitter=0.0014, skip=("-z",))
    for i in range(2):
        m.block((w + 0.085 - i * 0.03, 0.014, 0.07 - i * 0.03), (x, y - 0.002 + i * 0.013, z + 0.034 - i * 0.012), "stone", STONES[1], chamfer=0.004, jitter=0.002)


def chimney(m, x, z, base, top, size, pots=2):
    m.block((size * 0.86, top - base, size * 0.86), (x, (top + base) / 2, z), "stone", "#6E675C", chamfer=0)
    rows = round((top - base) / 0.034)
    for i in range(rows):
        y = base + (top - base) * (i + 0.5) / rows
        for k in range(4):
            a = k * math.pi / 2
            n, u = V((math.sin(a), 0, math.cos(a))), V((math.cos(a), 0, -math.sin(a)))
            cut = R.uniform(0.35, 0.65)
            for p, q in ((0, cut), (cut, 1)):
                m.block(((q - p) * size - 0.003, (top - base) / rows - 0.003, 0.012), V((x, y, z)) + n * (size / 2 - 0.003) + u * ((p + q) / 2 - 0.5) * size, "stone", R.choice(STONES), axes=(u, UP, n), chamfer=0.0045, jitter=0.0014, skip=("-z",), by=0.16)
    for w, y in ((0.018, top - 0.045), (0.024, top + 0.002)):
        m.block((size + w, 0.015, size + w), (x, y, z), "stone", "#8F887A", chamfer=0.004, jitter=0.0015)
    for i in range(pots):
        px = x + (i - (pots - 1) / 2) * size * 0.48
        m.lathe([(size * 0.15, 0), (size * 0.17, 0.01), (size * 0.14, 0.03), (size * 0.17, 0.036), (size * 0.12, 0.036), (size * 0.1, 0.02)], 8, px, top + 0.008, z, "tile", "#A8583A", cap=True)


def barrel(m, x, z, s=1.0, water=False):
    m.lathe([(0.026 * s, 0), (0.0325 * s, 0.016 * s), (0.035 * s, 0.034 * s), (0.0325 * s, 0.052 * s), (0.027 * s, 0.068 * s), (0.0235 * s, 0.068 * s), (0.0235 * s, 0.062 * s)], 12, x, 0, z, "wood", "#86592F", per_side=0.16)
    for h, r in ((0.012, 0.0318), (0.026, 0.0349), (0.043, 0.0349), (0.057, 0.0318)):
        m.lathe([(r * s, 0), (r * s + 0.0012, 0.001), (r * s + 0.0012, 0.006 * s), (r * s, 0.007 * s)], 12, x, h * s, z, "metal", IRON, cap=False)
    if water:
        m.lathe([(0.023 * s, 0), (0, 0.0005)], 10, x, 0.0635 * s, z, "metal", "#2F6D8A", cap=False)


def crate(m, x, z, s=0.07, y=0.0, turn=0.0):
    with m.at(x, y, z, turn):
        for k in range(4):
            with m.at(0, 0, 0, k * math.pi / 2):
                for i in range(3):
                    m.block((s * 0.94, s / 3 - 0.0014, 0.006), (0, s * (i + 0.5) / 3, s / 2 - 0.004), "wood", PALE, chamfer=0.0014, by=0.16, skip=("-z",))
                m.block((0.01, s, 0.01), (s / 2 - 0.004, s / 2, s / 2 - 0.004), "wood", "#7C5932", chamfer=0.002)
                m.beam((-s * 0.4, s * 0.1, s / 2 + 0.001), (s * 0.4, s * 0.9, s / 2 + 0.001), 0.008, color="#7C5932", deep=0.005, chamfer=0.001)
        for i in range(3):
            m.block((s, 0.006, s / 3 - 0.0014), (0, s - 0.001, (i - 1) * s / 3), "wood", PALE, chamfer=0.0014, by=0.16)


def woodpile(m, x, z, length=0.2, rows=4, turn=0.0, r=0.0125):
    with m.at(x, 0, z, turn):
        n = int(length / (r * 2.02))
        for j in range(rows):
            for i in range(n - j % 2):
                px = (i - (n - 1) / 2 + (0.5 if j % 2 else 0)) * r * 2.02
                m.rod((px, r + j * r * 1.76, -0.034 + R.uniform(-0.004, 0.004)), (px, r + j * r * 1.76, 0.034 + R.uniform(-0.006, 0.006)), r * R.uniform(0.86, 1.02), "wood", R.choice(["#7A5534", "#8D6540", "#6A4A30"]), sides=7)
        for s in (-1, 1):
            m.beam((s * (length / 2 + 0.004), -0.02, 0), (s * (length / 2 + 0.006), rows * r * 1.9 + 0.01, 0), 0.009, color=DARK)


def lantern(m, x, z, h=0.2, y=0.0):
    m.beam((x, y - 0.05, z), (x, y + h, z), 0.012, color=DARK, bend=0.002)
    m.beam((x - 0.008, y + h - 0.006, z), (x + 0.05, y + h - 0.002, z), 0.008, color=DARK)
    m.beam((x, y + h - 0.04, z), (x + 0.03, y + h - 0.006, z), 0.006, color=DARK)
    lamp(m, x + 0.042, y + h - 0.045, z)


def lamp(m, x, y, z, s=1.0):
    m.block((0.016 * s, 0.022 * s, 0.016 * s), (x, y + 0.011 * s, z), "glow", "#FFBE55", chamfer=0.002, by=0)
    for i in (-1, 1):
        for j in (-1, 1):
            m.block((0.003 * s, 0.026 * s, 0.003 * s), (x + i * 0.0085 * s, y + 0.012 * s, z + j * 0.0085 * s), "metal", IRON, chamfer=0)
    m.lathe([(0.0155 * s, 0), (0.006 * s, 0.009 * s), (0.002 * s, 0.012 * s), (0, 0.022 * s)], 4, x, y + 0.024 * s, z, "metal", IRON, phase=math.pi / 4)
    m.block((0.022 * s, 0.003 * s, 0.022 * s), (x, y - 0.001, z), "metal", IRON, chamfer=0)


def fence(m, points, h=0.075, step=0.034, color="#A88253"):
    for (x0, z0), (x1, z1) in zip(points, points[1:]):
        L = math.hypot(x1 - x0, z1 - z0)
        u = V(((x1 - x0) / L, 0, (z1 - z0) / L))
        n = max(1, round(L / step))
        for i in range(n + 1):
            p = V((x0, 0, z0)) + u * (L * i / n)
            k = h * R.uniform(0.86, 1.12)
            m.block((0.013, k + 0.05, 0.008), p + UP * (k / 2 - 0.025), "wood", color, axes=(u, UP + V((R.uniform(-0.05, 0.05), 0, R.uniform(-0.05, 0.05))), u.cross(UP)), chamfer=0.003, by=0.2)
        for t in (0.32, 0.72):
            m.beam(V((x0, h * t, z0)) - u.cross(UP) * 0.006, V((x1, h * t + R.uniform(-0.004, 0.004), z1)) - u.cross(UP) * 0.006, 0.008, color="#7F5F3B", deep=0.009)


def flag(m, x, y, z, color, h=0.26, stripe="#E8C25A"):
    m.rod((x, y, z), (x, y + h, z), 0.0055, "wood", OAK, r2=0.0038)
    m.lathe([(0, 0), (0.008, 0.005), (0.009, 0.011), (0.004, 0.02), (0, 0.032)], 7, x, y + h - 0.002, z, "metal", "#E0AE45", cap=False)
    n, L, H = 7, 0.15, 0.075
    pt = lambda i, t: V((x + 0.005 + L * i / n, y + h - 0.008 - H * t * (1 - 0.18 * i / n) - 0.016 * (i / n) ** 2, z + 0.014 * math.sin(i * 1.25) * (i / n)))
    for i in range(n):
        for a, b, c in ((0, 0.18, stripe), (0.18, 0.82, color), (0.82, 1, stripe)):
            for dz in (0.0008, -0.0008):  # Seen from both sides.
                m.poly([p + V((0, 0, dz)) for p in (pt(i, a), pt(i, b), pt(i + 1, b), pt(i + 1, a))], "cloth", rgb(c), want=V((0, 0, dz)))


def banner(m, x, y, z, color, w=0.06, h=0.15, mark="#E8C25A"):
    """Hangs on a wall that looks to the front."""
    m.rod((x - w * 0.66, y + h, z + 0.012), (x + w * 0.66, y + h, z + 0.012), 0.004, "wood", OAK)
    n = 6
    f = lambda i: z + 0.011 + 0.004 * math.sin(i * 1.3)
    for i in range(n):
        a, b = y + h - h * 0.86 * i / n, y + h - h * 0.86 * (i + 1) / n
        for x0, x1, c in ((-0.5, -0.38, mark), (-0.38, 0.38, color), (0.38, 0.5, mark)):
            m.poly([V((x + w * x0, a, f(i))), V((x + w * x0, b, f(i + 1))), V((x + w * x1, b, f(i + 1))), V((x + w * x1, a, f(i)))], "cloth", rgb(c), want=V((0, 0, 1)))
    low = y + h * 0.14
    m.poly([V((x - w / 2, low, f(n))), V((x, y - 0.012, f(n))), V((x + w / 2, low, f(n)))], "cloth", rgb(color), want=V((0, 0, 1)))
    m.block((w * 0.34, w * 0.34, 0.003), (x, y + h * 0.56, z + 0.018), "cloth", mark, axes=(V((1, 1, 0)), V((-1, 1, 0)), V((0, 0, 1))), chamfer=0)


def pitched(m, w, d, y, h, colors, rows, cols, sag=0.014, thick=0.02, under=DARK, ridge="#8E4630", over_wood=True):
    """A roof with its ridge along x: single tiles, a sagging ridge, bargeboards and rafters."""
    def side(s):
        def f(u, v):
            x = (u - 0.5) * w
            dip = -sag * (1 - (2 * u - 1) ** 2) * (0.25 + 0.75 * v)
            kick = 0.004 * math.sin(u * 9 + s)
            return V((x, y + h * swept(v) + dip + kick * v, s * (d / 2) * (1 - v)))
        return f
    for s in (1, -1):
        f = side(s)
        m.shingles(f, rows, cols, colors)
        k = 6
        for i in range(k):
            for j in range(4):
                q = [f(i / k, j / 4), f((i + 1) / k, j / 4), f((i + 1) / k, (j + 1) / 4), f(i / k, (j + 1) / 4)]
                m.poly([p - UP * 0.004 for p in q], "wood", rgb("#4A3322"), want=V((0, -1, 0)))
        for e in (0, 1):  # Bargeboards.
            sx = -1 if e == 0 else 1
            for j in range(4):
                m.beam(f(e, j / 4) + V((sx * 0.003, -0.01, 0)), f(e, (j + 1) / 4) + V((sx * 0.003, -0.01, 0)), 0.011, color=OAK, deep=0.026, face=(1, 0, 0), chamfer=0.002, by=0.05)
        n = max(3, round(w / 0.07))
        for i in range(n + 1):
            a, b = f(i / n * 0.96 + 0.02, 0.0), f(i / n * 0.96 + 0.02, 0.24)
            m.beam(a - UP * 0.016, b - UP * 0.022, 0.011, color=DARK, chamfer=0)
    n = round(w / 0.042)
    top = side(1)
    for i in range(n):
        a, b = top(i / n, 1), top(min(1, (i + 1.18) / n), 1)
        c = vary(ridge, 0.16)
        for p0, p1 in ((-1, -0.45), (-0.45, 0.45), (0.45, 1)):
            q = lambda p, t, o: p + V((0, 0.012 - 0.013 * abs(t) ** 1.6 + o, t * 0.021))
            m.poly([q(a, p0, 0.004), q(b, p0, 0), q(b, p1, 0), q(a, p1, 0.004)], "tile", c, want=V((0, 1, (p0 + p1) * 0.7)))
        m.poly([q(a, -1, 0.004), q(a, -0.45, 0.004), q(a, 0.45, 0.004), q(a, 1, 0.004)], "tile", [x * 1.15 for x in c], want=V((-1, 0, 0)))
    return top


def gable(m, x, d, y, h, sx, mat, color, over):
    """Closes the end of a roof. `over`: how far the roof reaches past the wall on each side."""
    n = 10
    full = d + 2 * over
    line = [V((x, y + max(0.0, h * swept(1 - abs(2 * i / n - 1) * d / full) - 0.012), (i / n - 0.5) * d)) for i in range(n + 1)]
    c = vary(color, 0.02)
    for a, b in zip(line, line[1:]):
        m.poly([V((x, y - 0.005, a.z)), a, b, V((x, y - 0.005, b.z))], mat, c, want=V((sx, 0, 0)))


def ivy(m, x, z, h, w=0.09, n=9, face=1):
    c = [(x + R.uniform(-1, 1) * w * (1 - i / n * 0.6), h * (i + 0.4) / n, z + 0.006 * face, 0.017 + 0.008 * R.random()) for i in range(n)]
    m.leaves(c, 26, 0.0125, ["#3F6B2E", "#557F36", "#6E9443", "#35592A"])


def tuft(m, x, z, r=0.04, flowers=False, colors=("#4E7A34", "#668F40", "#7FA64E")):
    m.leaves([(x, r * 0.5, z, r), (x + r * 0.6, r * 0.32, z + r * 0.3, r * 0.6), (x - r * 0.55, r * 0.3, z - r * 0.2, r * 0.62)], 34, r * 0.42, [*colors, *(FLOWERS[:3] if flowers else ())])
