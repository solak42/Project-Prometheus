"""The building at the heart of a settlement, grander with each tier. White roofs take its colour."""
from builds import *
from small import _small


def centre_encampment():
    m = _small("centre_encampment", 233)
    n, prof = 12, [(0.285, 0), (0.262, 0.1), (0.17, 0.225), (0.062, 0.365), (0.036, 0.4)]
    P = lambda r, y, i, j: V((math.sin(i / n * math.tau) * r * (1 + 0.025 * math.sin(i * 2.1 + j)), y, math.cos(i / n * math.tau) * r * (1 + 0.025 * math.sin(i * 2.1 + j))))
    for i in range(n):
        for j, ((r0, a), (r1, b)) in enumerate(zip(prof, prof[1:])):
            if j == 0 and i in (0, n - 1): continue
            q = [P(r0, a, i, j), P(r0, a, i + 1, j), P(r1, b, i + 1, j + 1), P(r1, b, i, j + 1)]
            o = V((math.sin((i + 0.5) / n * math.tau), 0.4, math.cos((i + 0.5) / n * math.tau)))
            with tinted(m): m.poly(q, "cloth", vary(WHITE[(i // 2 + j) % 3], 0.04), want=o)
            m.poly([p * 0.985 for p in q], "wood", rgb("#6B563A"), want=-o)
        if i % 2 == 0: m.rod((math.sin(i / n * math.tau) * 0.045, 0.37, math.cos(i / n * math.tau) * 0.045), (-math.sin(i / n * math.tau) * 0.05, 0.49 + R.uniform(-0.01, 0.02), -math.cos(i / n * math.tau) * 0.05), 0.0065, "wood", "#7C5932", sides=5)
    for i in range(24):  # A painted border and pegs.
        t = i / 24 * math.tau
        if abs((t + math.pi) % math.tau - math.pi) > 0.6:
            o = V((math.sin(t), 0, math.cos(t))); m.block((0.034, 0.03, 0.003), o * 0.281 + UP * 0.05, "wood", "#A8322D" if i % 2 else "#E0AE45", axes=(V((o.z, 0, -o.x)), UP, o), chamfer=0)
    for s in (-1, 1): m.rod((s * 0.145, -0.04, 0.262), (s * 0.02, 0.2, 0.2), 0.009, "wood", OAK); m.poly([V((s * 0.15, 0, 0.25)), V((s * 0.02, 0.19, 0.205)), V((s * 0.175, 0.0, 0.31))], "wood", rgb("#A98A5F"), want=V((0, 0, 1)))
    m.block((0.3, 0.012, 0.3), (0, 0.004, 0), "wood", "#7B3F35", chamfer=0); campfire(m, 0.06, 0.42, 0.06)
    log(m, (-0.18, 0.02, 0.36), (-0.1, 0.022, 0.5), 0.022); log(m, (0.21, 0.02, 0.37), (0.2, 0.02, 0.52), 0.02)
    flag(m, -0.32, 0, 0.16, "#A8322D", 0.42); sack(m, 0.32, 0.08, 0.04); sack(m, 0.35, 0.0, 0.032); crate(m, 0.31, -0.1, 0.075, turn=0.4); barrel(m, -0.33, -0.05, 1.0); woodpile(m, -0.2, -0.33, 0.18, 3, turn=0.5)
    return m


def centre_hamlet():
    m = _small("centre_hamlet", 239); w, d, h, rh = 0.46, 0.28, 0.23, 0.25
    stone_walls(m, w + 0.016, d + 0.016, -0.14, 0.05, corner=None)
    framed_walls(m, w, d, 0.045, h, OCHRE, [("win", 0, x, 0.1, 0.05, 0.065, "#6A4B7A", True) for x in (-0.145, 0.145)] + [("win", 2, x, 0.1, 0.045, 0.06, None) for x in (-0.1, 0.1)], panel=0.11)
    door(m, 0, d / 2 + 0.006, 0.09, 0.17, "#7A4A29"); gables(m, w, d, h, rh, over=0.055, color=OCHRE, win=(0.04, 0.036, 0.048))
    with tinted(m): roof(m, w, d, h, rh, WHITE, over=0.06, thatch=True)
    for s in (-1, 1):
        x = s * (w / 2 + 0.065)
        for q in (-1, 1): m.beam((x, h + 0.13, q * 0.06), (x, h + rh + 0.07, -q * 0.04), 0.016, color=OAK, deep=0.02, face=(1, 0, 0))
    chimney(m, 0.13, -0.05, h + 0.08, h + rh + 0.05, 0.056, pots=0)
    lantern(m, -0.17, 0.25, 0.2); bench(m, 0.15, 0.2, 0.14); woodpile(m, 0.1, -0.21, 0.2, 4); barrel(m, -0.28, 0.12, 0.95); flagstones(m, -0.06, 0.06, 0.15, 0.32, 0.055, STONES, y=0.01); tuft(m, 0.28, 0.13, 0.028, True); tuft(m, -0.1, 0.17, 0.022, True)
    return m


def centre_village():
    m = _small("centre_village", 241); w, d, h, rh = 0.5, 0.32, 0.3, 0.31
    stone_walls(m, w, d, -0.14, h, colors=MARBLE, items=[("door", 0, 0.05, 0.1, 0.2, "#5B3F2A")] + [("win", 0, x, 0.11, 0.045, 0.13, None) for x in (-0.09, 0.18)] + [("win", 2, x, 0.11, 0.045, 0.13, None) for x in (-0.15, 0, 0.15)], corner="#DDD6C6")
    gables(m, w, d, h, rh, mat="stone", color="#C6BCA6", struts=False)
    with m.at(w / 2 + 0.004, h + 0.09, 0, math.pi / 2): m.rod((0, 0, 0), (0, 0, 0.012), 0.044, "stone", MARBLE[1], sides=14); m.rod((0, 0, 0.008), (0, 0, 0.014), 0.034, "glow", GLASS, sides=14); [m.beam((0, 0, 0.015), (math.cos(i * 1.047) * 0.034, math.sin(i * 1.047) * 0.034, 0.015), 0.004, "stone", MARBLE[1], chamfer=0) for i in range(6)]
    with tinted(m): roof(m, w, d, h, rh, WHITE)
    with m.at(-0.29, 0, 0):
        stone_walls(m, 0.17, 0.17, -0.14, 0.58, colors=MARBLE, items=[("win", 0, 0, 0.15, 0.04, 0.1, None), ("win", 0, 0, 0.38, 0.04, 0.09, None), ("win", 3, 0, 0.38, 0.04, 0.09, None)], corner="#DDD6C6", quoin=0.046)
        for y in (0.33, 0.58): m.block((0.194, 0.016, 0.194), (0, y, 0), "stone", "#A9A294", chamfer=0.004)
        for x in (-1, 1):
            for z in (-1, 1): m.beam((x * 0.07, 0.58, z * 0.07), (x * 0.07, 0.69, z * 0.07), 0.022, color=OAK)
        for k in range(4):
            with m.at(0, 0, 0, k * math.pi / 2): m.beam((-0.085, 0.69, 0.075), (0.085, 0.69, 0.075), 0.02, color=OAK)
        m.lathe([(0.038, 0), (0.035, 0.006), (0.025, 0.026), (0.02, 0.045), (0.008, 0.053)], 12, 0, 0.61, 0, "metal", "#DDA83C"); m.beam((-0.07, 0.67, 0), (0.07, 0.67, 0), 0.014, color=OAK)
        with tinted(m): square_roof(m, 0.13, 0.698, 0.3, WHITE, rows=9, cols=7)
    chimney(m, 0.17, -0.09, h + 0.08, h + rh + 0.04, 0.05, pots=1)
    flagstones(m, -0.03, 0.13, 0.17, 0.36, 0.06, STONES, y=0.012); lantern(m, 0.2, 0.27, 0.21); bench(m, -0.13, 0.24, 0.13)
    ivy(m, -0.22, 0.092, 0.36, 0.03, 8); tuft(m, 0.26, 0.19, 0.028, True); tuft(m, -0.06, 0.18, 0.024, True); tuft(m, -0.4, 0.1, 0.03)
    return m


def centre_town():
    m = _small("centre_town", 251); w, d, low, h, rh, o = 0.78, 0.4, 0.22, 0.46, 0.34, 0.03
    flagstones(m, -0.52, 0.52, -0.39, 0.42, 0.095, DARK_SLATE[2:4] + STONES, y=0.022, thick=0.15)
    with m.at(0, 0.02, -0.08):
        stone_walls(m, w, d, -0.05, low, colors=STONES, items=[("win", 0, x, 0.04, 0.075, 0.13, None) for x in (-0.31, -0.19, 0.19, 0.31)] + [("win", 2, x, 0.07, 0.06, 0.09, None) for x in (-0.26, -0.09, 0.09, 0.26)] + [("win", k, 0, 0.07, 0.07, 0.09, None) for k in (1, 3)])
        for i in range(12):
            for s in (-1, 1): m.block((0.018, 0.022, 0.05), ((i / 11 - 0.5) * (w - 0.02), low - 0.002, s * (d / 2 + o - 0.017)), "wood", OAK, chamfer=0)
        framed_walls(m, w + 2 * o, d + 2 * o, low, h, CREAM, [("win", 0, x, low + 0.075, 0.055, 0.09, "#3F6A8A", True) for x in (-0.33, -0.2, 0.2, 0.33)] + [("win", 2, x, low + 0.075, 0.055, 0.09, "#3F6A8A") for x in (-0.28, -0.1, 0.1, 0.28)] + [("win", k, 0.0, low + 0.075, 0.055, 0.09, "#3F6A8A") for k in (1, 3)], panel=0.13)
        gables(m, w + 2 * o, d + 2 * o, h, rh, color=CREAM, win=(0.07, 0.05, 0.07))
        with tinted(m):
            roof(m, w + 2 * o, d + 2 * o, h, rh, WHITE, size=0.04)
        for x in (-0.27, 0.27):
            with m.at(x, 0, 0):
                with tinted(m): dormer(m, 0, h + 0.06, (d / 2 + o) * 0.5 + 0.062, WHITE, color=CREAM)
        chimney(m, 0.32, -0.12, h + 0.08, h + rh + 0.08, 0.066); chimney(m, -0.32, -0.12, h + 0.08, h + rh + 0.05, 0.06, pots=1)
    # Clock tower.
    with m.at(0, 0, 0.14):
        stone_walls(m, 0.23, 0.23, -0.05, 0.98, colors=MARBLE, items=[("door", 0, 0, 0.1, 0.19, "#5B3F2A"), ("win", 0, 0, 0.34, 0.05, 0.12, None), ("win", 0, 0, 0.55, 0.05, 0.1, None), ("win", 2, 0, 0.62, 0.045, 0.1, None)], course=0.052, corner="#DDD6C6", quoin=0.056, floor=0.02)
        for y in (0.3, 0.7, 0.97): m.block((0.262, 0.02, 0.262), (0, y, 0), "stone", "#A9A294", chamfer=0.004)
        for k in range(4):
            with m.at(0, 0.835, 0, k * math.pi / 2):
                z = 0.122
                m.rod((0, 0, z), (0, 0, z + 0.012), 0.09, "metal", "#D7A84A", sides=20); m.rod((0, 0, z + 0.006), (0, 0, z + 0.015), 0.077, "plaster", "#F6EFD9", sides=20)
                for i in range(12): a = i / 12 * math.tau; m.block((0.013 if i % 3 == 0 else 0.008, 0.005, 0.003), (math.cos(a) * 0.064, math.sin(a) * 0.064, z + 0.016), "metal", IRON, axes=(V((math.cos(a), math.sin(a), 0)), V((-math.sin(a), math.cos(a), 0)), V((0, 0, 1))), chamfer=0)
                m.beam((0, -0.01, z + 0.018), (0.012, 0.055, z + 0.018), 0.006, "metal", IRON, chamfer=0); m.beam((-0.008, 0.002, z + 0.019), (0.038, -0.012, z + 0.019), 0.007, "metal", IRON, chamfer=0)
        with tinted(m): square_roof(m, 0.178, 0.985, 0.45, WHITE, rows=12, cols=9)
        for k in range(4):
            with m.at(0, 0, 0, k * math.pi / 2 + math.pi / 4): m.lathe([(0.012, 0), (0.016, 0.014), (0.006, 0.03), (0, 0.055)], 6, 0, 0.98, 0.168, "stone", MARBLE[1], cap=False)
    for s in (-1, 1): banner(m, s * 0.075, 0.42, 0.27, "#3E7CB1", w=0.05, h=0.2); lantern(m, s * 0.42, 0.33, 0.23)
    bench(m, -0.27, 0.3, 0.15); bench(m, 0.27, 0.3, 0.15); barrel(m, 0.46, 0.02, 1.0); barrel(m, 0.47, 0.1, 0.85); crate(m, -0.46, 0.05, 0.075, turn=0.2)
    return m


def _castle_tower(m, x, z, r, h, rh, cols=13, y0=-0.14, slits=True):
    round_wall(m, r, y0, h, MARBLE, x=x, z=z, batter=r * 0.12 if y0 < 0 else 0, course=0.055, length=0.072, slits=[(a, h * f, 0.026, 0.07, True) for a, f in ((0.2, 0.72), (2.3, 0.72), (4.4, 0.72), (1.2, 0.42), (3.3, 0.42), (5.4, 0.42))] if slits else ())
    ring(m, r + 0.014, h * 0.6, 0.018, ["#A9A294", "#B5AD9D"], x=x, z=z, count=11, deep=0.03); ring(m, r + 0.026, h - 0.034, 0.036, ["#A9A294", "#B5AD9D"], x=x, z=z, count=11, deep=0.05)
    with tinted(m): cone_roof(m, r * 1.34, h, rh, WHITE, x=x, z=z, cols=cols, rows=9)


def centre_city():
    m = _small("centre_city", 257); q = 0.52
    flagstones(m, -0.48, 0.48, -0.48, 0.48, 0.12, STONES, y=0.012)
    for x, z in ((q, q), (-q, q), (-q, -q), (q, -q)): _castle_tower(m, x, z, 0.125, 0.63, 0.36)
    for k in range(4):  # Curtain walls.
        with m.at(0, 0, 0, k * math.pi / 2):
            m.block((0.86, 0.5, 0.08), (0, 0.11, q), "stone", "#6E675C", chamfer=0)
            m.masonry((-0.43, -0.14, q + 0.045), (1, 0, 0), (0, 0, 1), 0.86, 0.5, MARBLE[0], colors=MARBLE, course=0.056, length=0.11, holes=[(0.27, 0, 0.59, 0.5)] if k == 0 else ())
            m.masonry((0.43, 0.0, q - 0.045), (-1, 0, 0), (0, 0, -1), 0.86, 0.36, MARBLE[0], colors=MARBLE, course=0.075, length=0.16)
            for i in range(9): m.block((0.094, 0.018, 0.1), (-0.38 + i * 0.095, 0.365, q), "stone", R.choice(STONES), chamfer=0, jitter=0.001)
            crenels(m, -0.4, 0.4, 0.37, q + 0.04, 8, 0.062, MARBLE)
    with m.at(0, 0, q + 0.02):  # Gatehouse.
        stone_walls(m, 0.35, 0.17, -0.14, 0.5, colors=MARBLE, items=[("door", 0, 0, 0.14, 0.24, "#5B3F2A")], corner="#DDD6C6"); m.block((0.38, 0.024, 0.2), (0, 0.505, 0), "stone", "#A9A294", chamfer=0.004)
        crenels(m, -0.18, 0.18, 0.516, 0.08, 4, 0.066, MARBLE); crenels(m, -0.18, 0.18, 0.516, -0.08, 4, 0.066, MARBLE)
        for s in (-1, 1): banner(m, s * 0.122, 0.24, 0.098, "#3E7CB1", w=0.06, h=0.19); lamp(m, s * 0.098, 0.16, 0.12, 1.1)
        m.poly([V(p) for p in ((-0.036, 0.42, 0.1), (0.036, 0.42, 0.1), (0.036, 0.365, 0.1), (0, 0.325, 0.1), (-0.036, 0.365, 0.1))], "metal", rgb("#3E7CB1"), want=V((0, 0, 1))); m.block((0.011, 0.075, 0.004), (0, 0.38, 0.102), "metal", "#E0AE45", chamfer=0); m.block((0.06, 0.011, 0.004), (0, 0.39, 0.102), "metal", "#E0AE45", chamfer=0)
    with m.at(0, 0, -0.08):  # The keep.
        stone_walls(m, 0.54, 0.46, -0.05, 0.86, colors=MARBLE, items=[("win", 0, x, y, 0.045, 0.11, None) for x in (-0.12, 0, 0.12) for y in (0.42, 0.65)] + [("win", k, x, 0.62, 0.045, 0.11, None) for k in (1, 3) for x in (-0.1, 0.1)] + [("win", 2, x, 0.6, 0.045, 0.11, None) for x in (-0.18, 0.18)], course=0.06, length=0.12, corner="#DDD6C6", quoin=0.066)
        m.block((0.585, 0.026, 0.505), (0, 0.855, 0), "stone", "#A9A294", chamfer=0.004); gables(m, 0.54, 0.46, 0.866, 0.31, mat="stone", color="#C6BCA6", struts=False, over=0.03)
        with tinted(m): roof(m, 0.54, 0.46, 0.87, 0.33, WHITE, over=0.035, size=0.044)
        banner(m, 0, 0.12, 0.25, "#3E7CB1", w=0.1, h=0.26)
    for s in (-1, 1): _castle_tower(m, s * 0.27, 0.13, 0.095, 1.1, 0.4, cols=10, y0=0.0)
    _castle_tower(m, 0, -0.3, 0.128, 1.42, 0.5, y0=0.6); flag(m, 0, 1.95, -0.3, "#3E7CB1", 0.2)
    return m


def centre_ruins():
    m = _small("centre_ruins", 263); old = ["#8F8C84", "#9B978D", "#807D76", "#A19B8C", "#76746E"]
    for i in range(38):
        x, z = R.uniform(-0.33, 0.33), R.uniform(-0.28, 0.28)
        m.block((R.uniform(0.07, 0.1), 0.06, R.uniform(0.06, 0.09)), (x, -0.018 + R.uniform(0, 0.012), z), "stone", R.choice(old), axes=(V((1, 0, R.uniform(-0.1, 0.1))), UP, V((R.uniform(-0.1, 0.1), 0, 1))), chamfer=0, jitter=0.004)
    def broken(x0, z0, x1, z1, tops, thick=0.07, hole=None):
        a, b = V((x0, 0, z0)), V((x1, 0, z1)); L = (b - a).length; u = (b - a) / L; n = V((-u.z, 0, u.x))
        for i in range(24):
            y = -0.12 + i * 0.05; x = -(i % 2) * 0.04
            while x < L - 0.02:
                w = R.uniform(0.07, 0.11); c = max(0, min(L, x + w / 2)); f = c / L * (len(tops) - 1); t = tops[int(f)] + (tops[min(len(tops) - 1, int(f) + 1)] - tops[int(f)]) * (f % 1)
                p, q = max(0, x), min(L, x + w)
                if y + 0.02 < t + R.uniform(-0.025, 0.025) and q - p > 0.02 and not (hole and hole[0] < (p + q) / 2 < hole[1] and y < hole[2]):
                    m.block((q - p - 0.004, 0.046, thick * R.uniform(0.92, 1.08)), a + u * ((p + q) / 2) + UP * (y + 0.025), "stone", R.choice(old), axes=(u, UP, n * (-1 if u.cross(UP).dot(n) < 0 else 1)), chamfer=0.008, jitter=0.004, by=0.16)
                x += w
    broken(-0.3, -0.26, -0.3, 0.26, [0.44, 0.4, 0.2, 0.3, 0.12]); broken(-0.26, -0.27, 0.3, -0.27, [0.42, 0.24, 0.3, 0.36, 0.1]); broken(0.3, -0.22, 0.3, 0.26, [0.08, 0.3, 0.42, 0.4, 0.22], hole=(0.18, 0.34, 0.2)); broken(-0.26, 0.27, -0.06, 0.27, [0.14, 0.06])
    for x, z, h in ((-0.1, 0.08, 0.28), (0.07, 0.13, 0.12), (0.08, -0.09, 0.22)):
        m.block((0.09, 0.03, 0.09), (x, 0.02, z), "stone", MARBLE[2], chamfer=0.004); m.lathe([(0.036, 0), (0.033, 0.03), (0.031, h)], 12, x, 0.03, z, "stone", MARBLE[0], per_side=0.1, wobble=0.03)
    m.rod((-0.03, 0.045, 0.24), (0.16, 0.05, 0.31), 0.032, "stone", MARBLE[0], sides=12); m.lathe([(0.034, 0), (0.05, 0.02), (0.05, 0.034)], 10, 0.23, 0.0, 0.33, "stone", MARBLE[1])
    for i in range(22): m.rock(R.uniform(0.014, 0.04), R.uniform(-0.38, 0.38), 0.008, R.uniform(-0.34, 0.38), "stone", R.choice(old), rough=0.28)
    m.beam((-0.2, 0.02, -0.12), (0.0, 0.2, -0.22), 0.022, color="#5B4A38"); m.beam((-0.16, 0.02, 0.0), (-0.27, 0.26, -0.02), 0.02, color="#4F4032")
    ivy(m, -0.3, 0.02, 0.34, 0.03, 8); ivy(m, 0.02, -0.22, 0.28, 0.07, 10); tuft(m, -0.2, -0.12, 0.05); tuft(m, 0.15, 0.2, 0.04, True); tuft(m, 0.36, 0.05, 0.04); tuft(m, -0.05, 0.36, 0.034, True)
    return m
