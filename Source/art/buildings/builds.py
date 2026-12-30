"""Whole walls, towers and roofs that several buildings share. Everything is made looking to the front and then turned."""
from parts import *
from contextlib import contextmanager

RED = ["#B0532F", "#A34A2C", "#BD6238", "#94412A", "#C27145", "#8A4634"]
BROWN = ["#875A3D", "#7A4E34", "#96684A", "#6E452E", "#8F5F3C"]
SLATE = ["#5F7288", "#53667C", "#6D8096", "#4B5C70", "#748499"]
DARK_SLATE = ["#4C5361", "#5A6270", "#434955", "#666C78", "#545A63"]
VIOLET = ["#5E5590", "#544B83", "#6A619C", "#4B4275", "#746BA3"]
STRAW = ["#C9A254", "#C49D50", "#CFA85B", "#BF984C", "#CCA558"]
CRIMSON = ["#93372E", "#84302A", "#A24336", "#742823", "#9A4A3A"]
MARBLE = ["#CBC3B0", "#D6CFBE", "#BDB5A2", "#C6BA9F", "#B7B2A8"]
WHITE = ["#FFFFFF", "#E9E9E9", "#D8D8D8", "#F4F4F4", "#C9C9C9"]  # Takes the settlement's own colour.
CREAM, OCHRE, LIME = "#EFE4CB", "#DDB982", "#EBDDBD"
OAK2 = "#6B4A31"


@contextmanager
def side(m, k, w, d):
    """Side k of a box: 0 front, 1 right, 2 back, 3 left. Gives its length and how far out it stands."""
    with m.at(0, 0, 0, k * math.pi / 2):
        yield (w, d / 2) if k % 2 == 0 else (d, w / 2)


@contextmanager
def tinted(m):
    before, m.tint = m.tint, 1.0
    yield
    m.tint = before


def openings(m, k, z, items, y0):
    """Doors and windows on this side; returns the holes they need. ("door", side, x, w, h, colour) or ("win", side, x, y, w, h, shutters, box)."""
    for o in items:
        if o[1] != k: continue
        if o[0] == "door":
            with m.at(0, y0, 0): door(m, o[2], z + 0.004, o[3], o[4], o[5])
        else:
            window(m, o[2], o[3], z + 0.008, o[4], o[5], o[6] if len(o) > 6 else None, box=o[7] if len(o) > 7 else False)


def stone_walls(m, w, d, y0, y1, colors=STONES, items=(), course=0.046, length=0.092, corner="#B5AB95", floor=0.0, sides=(0, 1, 2, 3), quoin=0.056):
    m.block((w - 0.02, y1 - y0, d - 0.02), (0, (y0 + y1) / 2, 0), "stone", "#6E675C", chamfer=0)
    for k in sides:
        with side(m, k, w, d) as (L, z):
            holes = []
            for o in items:
                if o[1] != k: continue
                x, ow = o[2], o[3] if o[0] == "door" else o[4]
                a, b = (floor, floor + o[4]) if o[0] == "door" else (o[3] - 0.006, o[3] + o[5] + 0.01)
                holes.append((x - ow / 2 + L / 2 - 0.005, a - y0, x + ow / 2 + L / 2 + 0.005, b - y0))
            m.masonry((-L / 2, y0, z), (1, 0, 0), (0, 0, 1), L, y1 - y0, colors[0], colors=colors, holes=holes, course=course, length=length)
            openings(m, k, z, items, floor)
    if corner:
        for sx in (-1, 1):
            for sz in (-1, 1):
                m.quoins(sx * w / 2, sz * d / 2, sx, sz, y1 - y0, corner, y=y0, size=quoin)


def framed_walls(m, w, d, y0, y1, color=LIME, items=(), panel=0.115, t=0.018, braces=True, floor=0.0):
    """Plaster between crooked timbers."""
    m.block((w - 0.012, y1 - y0, d - 0.012), (0, (y0 + y1) / 2, 0), "plaster", color, chamfer=0, by=0)
    for k in range(4):
        with side(m, k, w, d) as (L, z):
            z -= 0.005
            n = max(1, round(L / panel))
            busy = [(o[2], (o[3] if o[0] == "door" else o[4]) / 2 + 0.012) for o in items if o[1] == k]
            for y, deep in ((y0 + 0.01, 0.024), (y1 - 0.01, 0.021)):
                m.beam((-L / 2 - 0.003, y, z), (L / 2 + 0.003, y, z), t, color=OAK, deep=deep, face=(0, 0, 1), bend=0.0015)
            for i in range(n + 1):
                x = -L / 2 + 0.008 + (L - 0.016) * i / n
                if all(abs(x - bx) > bw for bx, bw in busy) or i in (0, n):
                    m.beam((x, y0, z), (x, y1, z), t * 0.92, color=OAK, face=(0, 0, 1), bend=0.002)
            if braces:
                for s in (-1, 1):
                    a, b = s * (L / 2 - 0.016), s * (L / 2 - L / n + 0.006)
                    if all(not (min(a, b) - bw < bx < max(a, b) + bw) for bx, bw in busy):
                        m.beam((a, y0 + 0.02, z - 0.002), (b, y1 - 0.02, z - 0.002), t * 0.74, color=OAK2, face=(0, 0, 1), bend=0.004)
            if y1 - y0 > 0.2 and L / n > 0.07:
                y = y0 + (y1 - y0) * 0.5
                for i in range(n):
                    a, b = -L / 2 + L * i / n, -L / 2 + L * (i + 1) / n
                    if all(not (a - bw < bx < b + bw) for bx, bw in busy) and not (braces and i in (0, n - 1)):
                        m.beam((a, y, z - 0.001), (b, y, z - 0.001), t * 0.7, color=OAK2, face=(0, 0, 1))
            openings(m, k, z, items, floor)


def boarded_walls(m, w, d, y0, y1, color="#82603C", items=(), board=0.036, floor=0.0):
    m.block((w - 0.014, y1 - y0, d - 0.014), (0, (y0 + y1) / 2, 0), "wood", "#4A3524", chamfer=0, by=0)
    for k in range(4):
        with side(m, k, w, d) as (L, z):
            n = round(L / board)
            for i in range(n):
                x = -L / 2 + L * (i + 0.5) / n
                m.block((L / n - 0.0016, y1 - y0, 0.01), (x, (y0 + y1) / 2, z - 0.003 + R.uniform(-0.001, 0.0015)), "wood", color, chamfer=0, by=0.18, skip=("-z", "-y"))
            for s in (-1, 1):
                m.beam((s * (L / 2 - 0.006), y0, z + 0.001), (s * (L / 2 - 0.006), y1, z + 0.001), 0.023, color=OAK, face=(0, 0, 1))
            m.beam((-L / 2, y1 - 0.012, z + 0.003), (L / 2, y1 - 0.012, z + 0.003), 0.018, color=OAK, face=(0, 0, 1))
            openings(m, k, z + 0.002, items, floor)


def roof(m, w, d, y, h, colors, over=0.055, size=0.036, thatch=False, ridge=None, sag=0.012):
    """Pitched roof over a house of w by d; ridge along x."""
    W, D = w + 2 * over, d + 2 * over
    slope = math.hypot(D / 2, h)
    if not thatch:
        pitched(m, W, D, y - 0.022, h + 0.018, colors, max(4, round(slope / size * 1.25)), max(5, round(W / size)), sag=sag, ridge=ridge or colors[1])
        return
    def f(s):
        return lambda u, v: V(((u - 0.5) * W, y - 0.02 + (h + 0.02) * swept(v) - sag * (1 - (2 * u - 1) ** 2) * (0.3 + 0.7 * v), s * D / 2 * (1 - v)))
    for s in (1, -1):
        g = f(s)
        m.shingles(g, max(4, round(slope / 0.075)), max(6, round(W / 0.05)), colors, mat="thatch", lift=0.022, thick=0.026, overlap=1.7, wear=0.009)
        for i in range(5):
            m.poly([p - UP * 0.004 for p in (g(i / 5, 0), g((i + 1) / 5, 0), g((i + 1) / 5, 1), g(i / 5, 1))], "wood", rgb("#5A4327"), want=V((0, -1, 0)))
        for e in (0, 1):  # Thick cut ends.
            q = -1 if e == 0 else 1
            for j in range(4):
                a, b = g(e, j / 4), g(e, (j + 1) / 4)
                m.poly([a - UP * 0.012, b - UP * 0.012, b + UP * 0.026, a + UP * 0.026], "thatch", vary(colors[3], 0.1), want=V((q, 0, 0)))
                m.beam(a + V((q * 0.002, -0.014, 0)), b + V((q * 0.002, -0.014, 0)), 0.011, color=OAK, deep=0.02, face=(1, 0, 0))
    top = f(1)
    n = round(W / 0.05)
    for i in range(n):  # A plaited ridge, held down by crossed hazel rods.
        a, b = top(i / n, 1), top(min(1, (i + 1.1) / n), 1)
        c = vary(colors[i % len(colors)], 0.1)
        q = lambda p, t: p + V((0, 0.034 - 0.03 * abs(t) ** 1.5, t * 0.044))
        for t0, t1 in ((-1, -0.5), (-0.5, 0), (0, 0.5), (0.5, 1)):
            m.poly([q(a, t0), q(b, t0), q(b, t1), q(a, t1)], "thatch", c, want=V((0, 1, t0 + t1)))
        for s in (-1, 1):
            m.beam(q(a, s * 0.9) + UP * 0.004, q(b, s * 0.35) + UP * 0.005, 0.0045, color="#6E4F2E", chamfer=0)


def gables(m, w, d, y, h, over=0.055, mat="plaster", color=LIME, struts=True, sides=(-1, 1), win=None):
    for s in sides:
        x = s * (w / 2 - 0.006)
        gable(m, x, d - 0.012, y, h, s, mat, color, over + 0.006)
        if mat == "wood":
            n = round(d / 0.04)
            for i in range(n):
                z = (i + 0.5) / n * d - d / 2
                top = h * swept(1 - abs(2 * z) / (d + 2 * over)) - 0.018
                if top > 0.01: m.block((0.008, top, d / n - 0.002), (x + s * 0.003, y + top / 2, z), "wood", color, chamfer=0, by=0.18)
        if mat == "stone":
            rows = max(2, round(h / 0.045))
            for i in range(rows):
                yy = (i + 0.5) / rows
                half = (d / 2 + over) * (1 - yy ** 0.86) - 0.012
                half = min(half, d / 2)
                k = max(1, round(2 * half / 0.09))
                for j in range(k):
                    if half > 0.01: m.block((0.014, h / rows - 0.0035, 2 * half / k - 0.0035), (x + s * 0.004, y + h * yy, -half + 2 * half * (j + 0.5) / k), "stone", R.choice(STONES), chamfer=0, jitter=0.002, by=0.15)
        if struts:
            m.beam((x + s * 0.002, y, 0), (x + s * 0.002, y + h * 0.88, 0), 0.016, color=OAK, face=(s, 0, 0))
            for q in (-1, 1):
                m.beam((x + s * 0.001, y, q * d * 0.34), (x + s * 0.001, y + h * 0.5, q * 0.012), 0.013, color=OAK2, face=(s, 0, 0), bend=0.003)
            m.beam((x + s * 0.002, y + h * 0.36, -d * 0.27), (x + s * 0.002, y + h * 0.36, d * 0.27), 0.013, color=OAK, face=(s, 0, 0))
        if win:
            with m.at(x, 0, 0, s * math.pi / 2):
                window(m, 0, y + win[0], 0.006, win[1], win[2], None, box=False)


def dormer(m, x, y, z, colors, w=0.108, color=LIME, front=0.14, win=(0.046, 0.058)):
    """Looks to the front; z is its face."""
    with m.at(x, y, z):
        m.block((w, 0.115, front), (0, 0.03, -front / 2), "plaster", color, chamfer=0, by=0)
        for s in (-1, 1): m.beam((s * (w / 2 - 0.004), -0.04, 0.001), (s * (w / 2 - 0.004), 0.085, 0.001), 0.013, color=OAK, face=(0, 0, 1))
        m.beam((-w / 2 - 0.006, 0.084, 0.002), (w / 2 + 0.006, 0.084, 0.002), 0.013, color=OAK, face=(0, 0, 1))
        window(m, 0, 0.012, 0, win[0], win[1], None, box=False)
        with m.at(0, 0, -front / 2 - 0.005, math.pi / 2):
            gable(m, -front / 2 - 0.0055, w, 0.088, 0.07, -1, "plaster", color, 0.03)
            pitched(m, front + 0.06, w + 0.06, 0.074, 0.088, colors, 5, 6, sag=0.003, ridge=colors[1])


def round_wall(m, r, y0, y1, colors, x=0, z=0, course=0.048, length=0.085, batter=0.0, core="#6E675C", slits=(), deep=0.014, base=0.0, open=False):
    """A round wall of single stones. `slits`: (angle, height, width, tall, glowing?). `batter`: how much wider the foot is."""
    rad = lambda y: r + batter * (y1 - y) / (y1 - y0) if y > base else r + batter
    with m.at(x, 0, z):
        m.lathe([(rad(y0) - 0.004, y0), (rad(y1) - 0.004, y1)], 14, 0, 0, 0, "stone", core, cap=not open)
        rows = max(1, round((y1 - y0) / course))
        for i in range(rows):
            a0, a1 = y0 + (y1 - y0) * i / rows, y0 + (y1 - y0) * (i + 1) / rows
            y = (a0 + a1) / 2
            q = rad(y)
            n = max(5, round(math.tau * q / length))
            cuts = [(j + R.uniform(-0.2, 0.2) + (i % 2) * 0.5) / n * math.tau for j in range(n)]
            for b, e in zip(cuts, [*cuts[1:], cuts[0] + math.tau]):
                t = (b + e) / 2
                if any(abs((t - s[0] + math.pi) % math.tau - math.pi) * q < s[2] / 2 + (e - b) * q * 0.12 and a1 > s[1] + 0.008 and a0 < s[1] + s[3] - 0.004 for s in slits): continue
                o = V((math.sin(t), 0, math.cos(t)))
                u = V((math.cos(t), 0, -math.sin(t)))
                w = 2 * (q + 0.003) * math.sin((e - b) / 2)
                m.block((w - 0.003, a1 - a0 - 0.0035, deep * R.uniform(0.8, 1.25)), V((0, y, 0)) + o * (q * math.cos((e - b) / 2) + 0.003), "stone", R.choice(colors), axes=(u, UP, o), chamfer=0, jitter=0.0018, skip=("-z",), by=0.15)
        for t, y, sw, sh, *glow in slits:
            with m.at(0, 0, 0, t):
                q = rad(y + sh / 2)
                if glow and glow[0]: window(m, 0, y, q + 0.002, sw, sh, None, box=False)
                else:
                    m.block((sw * 1.6, sh, 0.004), (0, y + sh / 2, q - 0.001), "stone", "#1E1A17", chamfer=0, by=0)
                    for s in (-1, 1): m.block((0.018, sh, 0.018), (s * (sw / 2 + 0.009), y + sh / 2, q + 0.003), "stone", R.choice(colors), chamfer=0, jitter=0.001)
                    m.block((sw + 0.044, 0.016, 0.02), (0, y + sh + 0.008, q + 0.004), "stone", colors[1], chamfer=0)


def ring(m, r, y, h, colors, x=0, z=0, count=14, deep=0.03, gap=0.003):
    """A band of dressed stone around a tower."""
    for i in range(count):
        t = (i + 0.5) / count * math.tau
        o = V((math.sin(t), 0, math.cos(t)))
        w = 2 * r * math.sin(math.pi / count)
        m.block((w - gap, h, deep), V((x, y + h / 2, z)) + o * (r * math.cos(math.pi / count) - deep / 2 + 0.004), "stone", R.choice(colors), axes=(V((o.z, 0, -o.x)), UP, o), chamfer=0, jitter=0.0012, by=0.08)


def merlons(m, r, y, count, w, h, colors, x=0, z=0, deep=0.028):
    for i in range(count):
        t = (i + 0.5) / count * math.tau
        o = V((math.sin(t), 0, math.cos(t)))
        ax = (V((o.z, 0, -o.x)), UP, o)
        m.block((w, h, deep), V((x, y + h / 2, z)) + o * r, "stone", R.choice(colors), axes=ax, chamfer=0.004, jitter=0.0016, by=0.1)
        m.block((w + 0.008, h * 0.16, deep + 0.008), V((x, y + h * 1.06, z)) + o * r, "stone", colors[1], axes=ax, chamfer=0.003)


def crenels(m, x0, x1, y, z, count, h, colors, deep=0.028):
    for i in range(count):
        x = x0 + (x1 - x0) * (i + 0.5) / count
        w = (x1 - x0) / count * 0.6
        m.block((w, h, deep), (x, y + h / 2, z), "stone", R.choice(colors), chamfer=0.004, jitter=0.0016, by=0.1)
        m.block((w + 0.007, h * 0.16, deep + 0.007), (x, y + h * 1.06, z), "stone", colors[1], chamfer=0.003)


def cone_roof(m, r, y, h, colors, x=0, z=0, cols=17, rows=11, finial=True):
    """A pointed roof with flared eaves."""
    def P(u, v):
        t = u * math.tau
        q = r * (1.0 if v <= 0 else (1 - v) ** 1.22 + 0.0)
        return V((x + math.sin(t) * q, y + h * (0.66 * v + 0.34 * v * v), z + math.cos(t) * q))
    for v0, v1, c in ((0, 0.42, cols), (0.42, 0.72, max(6, round(cols * 0.6))), (0.72, 1.0, max(5, round(cols * 0.32)))):
        k = max(2, round(rows * (v1 - v0)))
        # `u` is kept off the seam, where the surface starts again.
        m.shingles(lambda u, v, v0=v0, v1=v1: P(u, min(0.998, v0 + (v1 - v0) * v)), k, c, colors, lift=0.009, wear=0.008)
    n = 14
    for i in range(n):
        m.poly([P(i / n, 0) - UP * 0.004, P((i + 1) / n, 0) - UP * 0.004, V((x, y + h * 0.3, z))], "wood", rgb("#4A3322"), want=V((0, -1, 0)))
    if finial:
        m.lathe([(0.017, 0), (0.012, 0.012), (0.006, 0.02), (0.012, 0.031), (0.003, 0.043), (0, 0.075)], 7, x, y + h - 0.01, z, "metal", "#E0AE45", cap=False)


def flagstones(m, x0, x1, z0, z1, step, colors, y=0.004, gap=0.003, thick=0.05, round_off=False):
    nx, nz = max(1, round((x1 - x0) / step)), max(1, round((z1 - z0) / step))
    for j in range(nz):
        x = x0
        while x < x1 - 0.005:
            w = min(step * R.uniform(0.75, 1.5), x1 - x)
            if x1 - x - w < step * 0.4: w = x1 - x
            zc = z0 + (z1 - z0) * (j + 0.5) / nz
            if not round_off or (x + w / 2) ** 2 + zc ** 2 < x1 * x1:
                m.block((w - gap, thick, (z1 - z0) / nz - gap), (x + w / 2, y - thick / 2 + R.uniform(0, 0.003), zc), "stone", R.choice(colors), chamfer=0, jitter=0.002, by=0.15, skip=("-y",))
            x += w


def sack(m, x, z, r=0.04, y=0.0, color="#CDB88D"):
    m.lathe([(r * 0.7, 0), (r, r * 0.35), (r * 0.95, r * 0.9), (r * 0.45, r * 1.45), (r * 0.22, r * 1.55), (r * 0.42, r * 1.85)], 8, x, y, z, "cloth", color, wobble=0.09)
    m.lathe([(r * 0.27, 0), (r * 0.27, r * 0.12)], 6, x, y + r * 1.5, z, "wood", "#7C5932", cap=False)


def sheaf(m, x, z, h=0.12):
    for i in range(9):
        a, q = i * 0.7, 0.018
        m.beam((x + math.cos(a) * q * 1.4, 0, z + math.sin(a) * q * 1.4), (x - math.cos(a) * q, h * R.uniform(0.9, 1.1), z - math.sin(a) * q), 0.012, "thatch", R.choice(STRAW), chamfer=0)
    m.lathe([(0.021, 0), (0.021, 0.01)], 7, x, h * 0.5, z, "wood", "#8A6A35", cap=False)


def bench(m, x, z, w=0.16, turn=0.0):
    with m.at(x, 0, z, turn):
        m.block((w, 0.01, 0.045), (0, 0.062, 0), "wood", "#9A7448", chamfer=0)
        for s in (-1, 1): m.block((0.012, 0.1, 0.038), (s * w * 0.38, 0.008, 0), "wood", OAK, chamfer=0)


def campfire(m, x, z, r=0.055):
    for i in range(9):
        a = i / 9 * math.tau
        m.rock(0.017, x + math.cos(a) * r, 0.005, z + math.sin(a) * r, "stone", R.choice(DARK_SLATE), rough=0.25)
    for i in range(5):
        a = i / 5 * math.tau
        m.rod((x + math.cos(a) * r * 0.75, 0.004, z + math.sin(a) * r * 0.75), (x - math.cos(a) * 0.008, 0.042, z - math.sin(a) * 0.008), 0.007, "wood", "#5A3B26", sides=5)
    for i in range(5):
        a = i * 1.35
        m.rod((x + math.cos(a) * 0.013, 0.008, z + math.sin(a) * 0.013), (x + math.cos(a) * 0.006, R.uniform(0.05, 0.09), z + math.sin(a) * 0.006), 0.013, "glow", R.choice(["#FF8A2A", "#FFB648", "#FF6A1E"]), r2=0.001, sides=5)


def log(m, a, b, r):
    m.rod(a, b, r, "wood", R.choice(["#7A5534", "#8D6540", "#6A4A30"]), sides=8)


def planks(m, x, z, n=4, L=0.22, w=0.05, turn=0.0):
    with m.at(x, 0, z, turn):
        for i in range(n):
            for j in (-1, 1): m.block((L * R.uniform(0.92, 1), 0.011, w * 0.48), (R.uniform(-0.006, 0.006), 0.006 + i * 0.0125, j * w * 0.25), "wood", "#B08552", chamfer=0, by=0.16)


def cloth_tent(m, L, d, h, colors, door=True):
    """Hides over crossed poles; the ridge runs from front to back and the opening looks to the front."""
    n, k = 8, 5
    def P(s, i, j):
        t, v = i / n, j / k
        zz = (t - 0.5) * L
        dip = 0.02 * math.sin(math.pi * v) + 0.006 * math.sin(t * 17 + s)
        return V((s * (d / 2 * (1 - v) - dip), h * v - 0.018 * math.sin(math.pi * t) * v, zz))
    for s in (-1, 1):
        for i in range(n):
            for j in range(k):
                q = [P(s, i, j), P(s, i + 1, j), P(s, i + 1, j + 1), P(s, i, j + 1)]
                c = vary(colors[(i // 3 * 5 + j // 2 * 3) % len(colors)], 0.06)
                m.poly(q, "cloth", c, want=V((s, 0.6, 0)))
                m.poly([p - V((s * 0.005, 0.004, 0)) for p in q], "cloth", [x * 0.6 for x in c], want=V((-s, -0.6, 0)))
    back = [P(-1, 0, j) for j in range(k + 1)] + [P(1, 0, j) for j in range(k - 1, -1, -1)]
    mid = V((0, 0, -L / 2))
    for a, b in zip(back, back[1:]): m.poly([mid, a, b], "cloth", vary(colors[0], 0.05), want=V((0, 0, -1)))
    if door:  # Flaps, folded aside.
        for s in (-1, 1):
            a, b, c = P(s, n, 0), P(s, n, k), P(s, n, 1)
            m.poly([a, b, V((s * d * 0.2, 0.0, L / 2 + 0.03))], "cloth", vary(colors[1], 0.05), want=V((0, 0, 1)))
            m.poly([a, b, V((s * d * 0.2, 0.0, L / 2 + 0.03))], "cloth", vary(colors[1], 0.05), want=V((0, 0, -1)))
    return P


def square_roof(m, e, y, h, colors, x=0, z=0, rows=10, cols=10, finial=True):
    """A four-sided roof that flares out at the eaves. e: half its width."""
    prof = lambda v: 1 - v if v > 0.999 else (1 - v) ** 1.18
    rise = lambda v: h * (0.62 * v + 0.38 * v * v)
    face = lambda u, v: V(((2 * u - 1) * e * prof(v), rise(v), e * prof(v)))
    with m.at(x, y, z):
        for k in range(4):
            with m.at(0, 0, 0, k * math.pi / 2):
                def strip(u, v):
                    q = e * prof(v)
                    return V((max(-q, min(q, (2 * u - 1) * e)), rise(v), q))
                m.shingles(strip, rows, cols, colors, trim=lambda v: (0.5 - prof(v) / 2, 0.5 + prof(v) / 2), lift=0.009)
                for j in range(2):
                    m.poly([face(0, j / 2) - UP * 0.005, face(1, j / 2) - UP * 0.005, face(1, (j + 1) / 2) - UP * 0.005, face(0, (j + 1) / 2) - UP * 0.005], "wood", rgb("#4A3322"), want=V((0, -1, 0)))
                n = max(5, round(rows * 0.8))
                for i in range(n):
                    a, b = face(1, i / n), face(1, min(1, (i + 1.2) / n))
                    d, up = (b - a).normalized(), V((1, 1.6, 1))
                    m.block(((b - a).length, 0.01, 0.022), (a + b) / 2 + V((0.003, 0.009, 0.003)), "tile", R.choice(colors), axes=(d, up - d * up.dot(d), d.cross(up)), chamfer=0, by=0.16)
        if finial:
            m.lathe([(0.02, 0), (0.014, 0.012), (0.007, 0.02), (0.013, 0.031), (0.003, 0.043), (0, 0.075)], 7, 0, h - 0.012, 0, "metal", "#E0AE45", cap=False)
