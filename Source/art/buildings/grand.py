"""Halls of the guilds, the crown, the mages and the soldiers."""
from builds import *


def guild_hall():
    R.seed(149); m = Model("guild_hall")
    w, d, low, h, rh, out = 0.7, 0.42, 0.21, 0.43, 0.3, 0.03
    violet = "#5F4787"
    with m.at(0, 0, -0.08):
        stone_walls(m, w, d, -0.14, low, items=[("win", 0, -0.26, 0.075, 0.08, 0.085, None, True), ("win", 0, 0.26, 0.075, 0.08, 0.085, None, True), ("win", 2, -0.2, 0.08, 0.06, 0.07, None), ("win", 2, 0.2, 0.08, 0.06, 0.07, None), ("win", 1, 0, 0.08, 0.07, 0.08, None), ("win", 3, 0, 0.08, 0.07, 0.08, None)])
        for i in range(11):
            for s in (-1, 1): m.block((0.018, 0.022, 0.05), ((i / 10 - 0.5) * (w - 0.02), low - 0.002, s * (d / 2 + out - 0.017)), "wood", OAK, chamfer=0)
        framed_walls(m, w + 2 * out, d + 2 * out, low, h, CREAM, [("win", 0, x, low + 0.072, 0.056, 0.085, violet) for x in (-0.27, -0.09, 0.09, 0.27)] + [("win", 2, x, low + 0.072, 0.056, 0.085, violet) for x in (-0.22, 0.0, 0.22)], panel=0.125)
        gables(m, w + 2 * out, d + 2 * out, h, rh, color=CREAM, win=(0.06, 0.05, 0.065))
        roof(m, w + 2 * out, d + 2 * out, h, rh, VIOLET)
        for x in (-0.2, 0.2): dormer(m, x, h + 0.055, (d / 2 + out) * 0.5 + 0.062, VIOLET, color=CREAM)
        chimney(m, -0.29, -0.13, h + 0.08, h + rh + 0.1, 0.07); chimney(m, 0.3, -0.12, h + 0.08, h + rh + 0.06, 0.06, pots=1)
        flag(m, w / 2 + out + 0.045, h + rh * 0.55, 0, "#8B5FBF", 0.3); m.beam((w / 2, h + rh * 0.6, 0), (w / 2 + out + 0.05, h + rh * 0.6, 0), 0.012, color=OAK)
        door(m, 0, d / 2 + 0.006, 0.13, 0.17, "#6B4AA8")
        # A small canopy on carved posts.
        for s in (-1, 1):
            m.beam((s * 0.1, 0, d / 2 + 0.1), (s * 0.1, 0.185, d / 2 + 0.1), 0.02, color=OAK, bend=0.001); m.beam((s * 0.1, 0.185, d / 2 - 0.01), (s * 0.1, 0.185, d / 2 + 0.12), 0.018, color=OAK)
            lamp(m, s * 0.1, 0.15, d / 2 + 0.122, 0.9)
        m.shingles(lambda u, v: V(((u - 0.5) * 0.25, 0.19 + 0.05 * v, d / 2 + 0.135 - 0.13 * v)), 4, 7, VIOLET)
        for s in (-1, 1): banner(m, s * 0.158, 0.04, d / 2 + 0.014, "#8B5FBF" if s < 0 else "#C8962F", w=0.058, h=0.15)
        with m.at(w / 2 - 0.02, 0.155, d / 2 + 0.01):  # Sign: scales in gold.
            m.beam((0, 0.03, 0), (0, 0.03, 0.12), 0.008, "metal", IRON); m.beam((0, -0.005, 0.005), (0, 0.028, 0.05), 0.005, "metal", IRON)
            m.rod((-0.004, -0.02, 0.075), (0.004, -0.02, 0.075), 0.044, "wood", "#5B3F2A", sides=14); m.rod((-0.006, -0.02, 0.075), (0.006, -0.02, 0.075), 0.034, "metal", "#E0AE45", sides=14)
    flagstones(m, -0.1, 0.1, 0.15, 0.36, 0.06, STONES, y=0.012)
    lantern(m, 0.31, 0.32, 0.22); barrel(m, -0.36, 0.22, 1.05); barrel(m, -0.31, 0.29, 0.85); crate(m, 0.2, 0.25, 0.075, turn=0.2); crate(m, 0.25, 0.33, 0.055, turn=-0.3)
    sack(m, -0.24, 0.24, 0.034); tuft(m, -0.41, 0.1, 0.03, True); tuft(m, 0.42, 0.16, 0.03, True)
    ivy(m, 0.3, 0.137, 0.2, 0.04, 6)
    return m


def administrative_hall():
    R.seed(151); m = Model("administrative_hall")
    for i, (a, b) in enumerate(((0.46, 0.39), (0.435, 0.36), (0.41, 0.33))):  # Marble steps.
        flagstones(m, -a, a, -0.36 + i * 0.012, b, 0.13, MARBLE, y=0.026 * (i + 1), thick=0.17 if i == 0 else 0.03)
    y0 = 0.078
    with m.at(0, 0, -0.1):
        stone_walls(m, 0.72, 0.42, y0 - 0.02, 0.43, colors=["#E9DFC9", "#E2D7BF", "#EDE5D3", "#DCD1BA"], items=[("win", 0, x, 0.17, 0.05, 0.14, None) for x in (-0.25, -0.14, 0.14, 0.25)] + [("win", 2, x, 0.17, 0.055, 0.14, None) for x in (-0.24, -0.08, 0.08, 0.24)] + [("win", 1, x, 0.17, 0.055, 0.14, None) for x in (-0.09, 0.09)] + [("win", 3, x, 0.17, 0.055, 0.14, None) for x in (-0.09, 0.09)], course=0.058, length=0.13, corner="#CFC6B2", floor=y0)
        with m.at(0, y0, 0): door(m, 0, 0.216, 0.12, 0.23, "#7A3B2E")
    for x in (-0.33, -0.2, -0.07, 0.07, 0.2, 0.33):  # Fluted columns.
        for dy, hh, r in ((0, 0.016, 0.066), (0.33, 0.012, 0.058), (0.342, 0.014, 0.07)): m.block((r, hh, r), (x, y0 + dy + hh / 2, 0.25), "stone", MARBLE[1], chamfer=0.0, by=0.05)
        m.lathe([(0.03, 0), (0.031, 0.008), (0.0245, 0.016), (0.0245, 0.03), (0.021, 0.29), (0.024, 0.3), (0.03, 0.316)], 14, x, y0 + 0.015, 0.25, "stone", "#F0E9DA", per_side=0.07)
    m.block((0.8, 0.045, 0.62), (0, 0.455, -0.02), "stone", "#D9D0BD", chamfer=0.005, by=0.02); m.block((0.84, 0.016, 0.66), (0, 0.485, -0.02), "stone", "#E6DFCF", chamfer=0.004, by=0.02)
    for i in range(27): m.block((0.014, 0.013, 0.012), (-0.39 + i * 0.03, 0.472, 0.296), "stone", "#F0E9DA", chamfer=0)
    # Gabled roof that looks to the front, with a pediment.
    with m.at(0, 0, -0.02, math.pi / 2):
        roof(m, 0.6, 0.76, 0.51, 0.17, SLATE, over=0.03, size=0.04, sag=0.002)
        for s in (-1, 1): gable(m, s * 0.3, 0.75, 0.492, 0.17, s, "stone", "#EDE5D3", 0.04)
    with m.at(0, 0.545, 0.286):
        m.rod((0, 0.02, 0), (0, 0.02, 0.01), 0.045, "metal", "#E0AE45", sides=16); m.rod((0, 0.02, 0.005), (0, 0.02, 0.013), 0.033, "stone", "#3E7CB1", sides=16)
        m.block((0.028, 0.028, 0.006), (0, 0.02, 0.014), "metal", "#E0AE45", axes=(V((1, 1, 0)), V((-1, 1, 0)), V((0, 0, 1))), chamfer=0)
        for s in (-1, 1): m.beam((s * 0.06, 0.005, 0.005), (s * 0.2, -0.018, 0.005), 0.016, "metal", "#D7A84A")
    # Drum and gilded dome.
    with m.at(0, 0, -0.1):
        round_wall(m, 0.142, 0.5, 0.74, MARBLE, course=0.05, length=0.075, slits=[(i / 8 * math.tau, 0.645, 0.034, 0.066, True) for i in range(8)])
        ring(m, 0.162, 0.735, 0.022, ["#E6DFCF", "#DDD5C3"], count=16, deep=0.05)
        for i in range(16):
            t, t2 = i / 16 * math.tau, (i + 1) / 16 * math.tau
            prof = [(0.152, 0), (0.15, 0.04), (0.136, 0.085), (0.108, 0.125), (0.068, 0.155), (0.03, 0.172), (0.022, 0.175)]
            c = vary("#D9A23A" if i % 2 else "#E6B54C", 0.05)
            for (r0, a), (r1, b) in zip(prof, prof[1:]):
                P = lambda r, y, q: V((math.sin(q) * r, 0.757 + y, math.cos(q) * r))
                m.poly([P(r0, a, t), P(r0, a, t2), P(r1, b, t2), P(r1, b, t)], "metal", c, want=V((math.sin((t + t2) / 2), 0.5, math.cos((t + t2) / 2))))
            if i % 2 == 0:
                for (r0, a), (r1, b) in zip(prof, prof[1:]): m.beam(P(r0 + 0.002, a, t), P(r1 + 0.002, b, t), 0.007, "metal", "#B98426", chamfer=0)
        m.lathe([(0.03, 0), (0.022, 0.01), (0.022, 0.035), (0.032, 0.042), (0.016, 0.062), (0.004, 0.08), (0, 0.13)], 10, 0, 0.928, 0, "metal", "#E6B54C", cap=False)
    for s in (-1, 1):
        flag(m, s * 0.35, 0.49, 0.24, "#3E7CB1", 0.3); banner(m, s * 0.265, 0.2, 0.128, "#3E7CB1", w=0.0001, h=0.0001) if False else None
        m.block((0.075, 0.075, 0.075), (s * 0.4, 0.065, 0.345), "stone", MARBLE[2], chamfer=0.006); m.lathe([(0.02, 0), (0.034, 0.02), (0.038, 0.034)], 10, s * 0.4, 0.102, 0.345, "stone", MARBLE[1])
        m.leaves([(s * 0.4, 0.165, 0.345, 0.036)], 44, 0.017, ["#4E7F3C", "#5E8F40", "#D9465A"])
    return m


def marketplace():
    R.seed(157); m = Model("marketplace")
    flagstones(m, -0.47, 0.47, -0.47, 0.47, 0.085, DARK_SLATE[2:3] + STONES, y=0.01)
    fruit = ["#D9682B", "#7DAA46", "#C43D45", "#E8C15A", "#8E5AA8", "#C98A4A"]
    for x, z, c, turn, kind in ((-0.27, -0.25, "#C8453B", 0, 0), (0.27, -0.25, "#E0A92F", 0, 1), (-0.28, 0.25, "#3E7CB1", math.pi, 2), (0.28, 0.25, "#5C9A4A", math.pi, 3)):
        with m.at(x, 0.01, z, turn):
            for i in range(9): m.block((0.032, 0.09, 0.01), (-0.136 + i * 0.034, 0.045, 0.092), "wood", "#8C6340", chamfer=0, by=0.18)
            for s in (-1, 1):
                for i in range(3): m.block((0.01, 0.09, 0.037), (s * 0.147, 0.045, -0.02 + i * 0.039), "wood", "#8C6340", chamfer=0, by=0.18)
            for i in range(4): m.block((0.33, 0.012, 0.038), (0, 0.096, -0.028 + i * 0.04), "wood", "#B98C54", chamfer=0, by=0.12)
            for s in (-1, 1):
                m.beam((s * 0.155, -0.03, 0.11), (s * 0.155, 0.272, 0.11), 0.014, color=OAK); m.beam((s * 0.155, -0.03, -0.11), (s * 0.155, 0.34, -0.11), 0.014, color=OAK)
                m.beam((s * 0.155, 0.338, -0.12), (s * 0.155, 0.268, 0.14), 0.011, color=OAK)
            n, k = 8, 5  # Striped awning, sagging between its poles.
            P = lambda i, j: V(((i / n - 0.5) * 0.345, 0.352 - 0.085 * j / k - 0.016 * math.sin(math.pi * j / k) - 0.006 * math.sin(math.pi * i / n), -0.128 + 0.285 * j / k))
            for i in range(n):
                col = rgb("#F2E8D2" if i % 2 else c)
                for j in range(k):
                    q = [P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)]
                    m.poly(q, "cloth", col, want=UP); m.poly([p - UP * 0.004 for p in q], "cloth", [v * 0.6 for v in col], want=-UP)
                a, b = P(i, k), P(i + 1, k)
                for dz in (0.001, -0.001): m.poly([a + V((0, 0, dz)), b + V((0, 0, dz)), b - UP * 0.028 + V((0, 0, dz)), (a + b) / 2 - UP * 0.042 + V((0, 0, dz)), a - UP * 0.028 + V((0, 0, dz))], "cloth", col, want=V((0, 0, dz)))
            if kind in (0, 1):  # Fruit in tilted baskets.
                for i in range(4):
                    wx = -0.115 + i * 0.077
                    m.lathe([(0.022, 0), (0.032, 0.022), (0.034, 0.024)], 9, wx, 0.102, 0.045, "thatch", STRAW[i], per_side=0.2)
                    for a, b, e in ((0, 0, 0.012), (0.014, 0.004, 0.003), (-0.013, 0.007, 0.004), (0.004, -0.014, 0.004), (-0.004, 0.017, 0.002)): m.rock(0.0115, wx + a, 0.127 + e, 0.045 + b, "leaf", fruit[(i + kind * 2) % 6], squash=0.95, rough=0.03)
            elif kind == 2:  # Rolls of cloth.
                for i, cc in enumerate(("#8E3B46", "#D9A93B", "#3F7364", "#6B4AA8", "#C8CED6")):
                    m.rod((-0.12 + i * 0.058, 0.118, -0.03), (-0.115 + i * 0.058, 0.118, 0.095), 0.016, "cloth", cc, sides=9)
                for i, cc in enumerate(("#D9465A", "#5C86B8")): m.rod((-0.07 + i * 0.1, 0.146, -0.02), (-0.066 + i * 0.1, 0.146, 0.08), 0.015, "cloth", cc, sides=9)
            else:  # Pots and jugs.
                for i in range(6): m.lathe([(0.012, 0), (0.021, 0.014), (0.02, 0.028), (0.01, 0.04), (0.014, 0.048), (0.009, 0.048), (0.008, 0.04)], 10, -0.13 + i * 0.052, 0.102, 0.045 + (i % 2) * 0.03, "tile", R.choice(["#A8583A", "#4F7C8C", "#C98A4A", "#8A9A5B"]))
            crate(m, 0.1, -0.05, 0.07, turn=0.3); sack(m, -0.06, -0.06, 0.034)
    # Fountain.
    round_wall(m, 0.115, -0.02, 0.066, MARBLE, course=0.045, length=0.06, open=True); ring(m, 0.128, 0.062, 0.016, MARBLE, count=12, deep=0.034)
    m.lathe([(0.098, 0), (0, 0.0005)], 16, 0, 0.056, 0, "metal", "#6CC0D8", cap=False)
    m.lathe([(0.03, 0), (0.024, 0.02), (0.017, 0.035), (0.017, 0.09), (0.03, 0.1), (0.058, 0.118), (0.056, 0.122), (0.02, 0.116), (0.012, 0.13), (0.012, 0.16), (0.02, 0.172), (0.012, 0.188), (0, 0.2)], 12, 0, 0.05, 0, "stone", "#DAD2C0", cap=False)
    m.lathe([(0.05, 0), (0.02, 0.0005)], 12, 0, 0.166, 0, "metal", "#7CCBE0", cap=False)
    for i in range(8):
        a = i / 8 * math.tau
        p = [V((math.cos(a) * r, y, math.sin(a) * r)) for r, y in ((0.056, 0.168), (0.068, 0.15), (0.075, 0.11), (0.078, 0.058))]
        for u, v in zip(p, p[1:]): m.rod(u, v, 0.0035, "metal", "#BFE6F0", sides=5)
    barrel(m, 0.03, -0.38, 0.9); crate(m, -0.05, -0.38, 0.07, turn=0.2); crate(m, 0.41, 0.02, 0.06, turn=0.4); crate(m, 0.42, 0.02, 0.045, y=0.06, turn=0.1); sack(m, -0.42, 0.0, 0.036); lantern(m, 0.0, 0.42, 0.23)
    return m


def smeltery():
    R.seed(163); m = Model("smeltery")
    brick = ["#8D5F4A", "#9B6A52", "#7C5140", "#A67459", "#6F4A3C", "#94644C"]
    with m.at(-0.15, 0, -0.06):  # Blast furnace: courses that draw in towards the throat.
        prof = [(-0.14, 0.262), (0.1, 0.248), (0.34, 0.192), (0.52, 0.136), (0.7, 0.126)]
        rad = lambda y: next(a[1] + (b[1] - a[1]) * (y - a[0]) / (b[0] - a[0]) for a, b in zip(prof, prof[1:]) if y <= b[0])
        n = 21
        for i in range(n):
            a, b = -0.14 + 0.84 * i / n, -0.14 + 0.84 * (i + 1) / n
            y = (a + b) / 2; q = rad(y); k = round(math.tau * q / 0.068)
            m.lathe([(q - 0.004, 0), (q - 0.004, b - a)], 14, 0, a, 0, "stone", "#4A3A32", cap=False)
            for j in range(k):
                t = (j + (i % 2) * 0.5) / k * math.tau
                if abs((t + math.pi) % math.tau - math.pi) * q < 0.085 and y < 0.15: continue
                o = V((math.sin(t), 0, math.cos(t)))
                m.block((math.tau * q / k - 0.0035, b - a - 0.0035, 0.014), V((0, y, 0)) + o * (q + 0.001), "stone", R.choice(brick), axes=(V((o.z, 0, -o.x)), UP, o), chamfer=0, jitter=0.0015, skip=("-z",), by=0.16)
        for y in (0.17, 0.36, 0.56):
            q = rad(y); m.lathe([(q + 0.006, 0), (q + 0.013, 0.002), (q + 0.012, 0.018), (q + 0.005, 0.02)], 16, 0, y, 0, "metal", IRON, cap=False)
            for j in range(8): t = j / 8 * math.tau; m.block((0.008, 0.008, 0.006), (math.sin(t) * (q + 0.014), y + 0.01, math.cos(t) * (q + 0.014)), "metal", "#5D626B", chamfer=0)
        ring(m, 0.148, 0.69, 0.034, brick, count=12, deep=0.05)
        m.lathe([(0.1, 0), (0, 0.006)], 12, 0, 0.708, 0, "glow", "#FF8A2E", cap=False)
        for i in range(14): a, q = R.uniform(0, 6.28), 0.085 * R.random() ** 0.5; m.rock(0.015, math.cos(a) * q, 0.716, math.sin(a) * q, "glow" if i % 2 else "stone", "#FF7A22" if i % 2 else "#2A2624")
        # Mouth.
        for s in (-1, 1): m.block((0.036, 0.16, 0.06), (s * 0.063, 0.05, 0.246), "stone", "#6D6963", chamfer=0.004)
        m.block((0.17, 0.034, 0.066), (0, 0.142, 0.246), "stone", "#7A756D", chamfer=0.004)
        m.block((0.09, 0.13, 0.02), (0, 0.055, 0.236), "glow", "#FF6A1C", chamfer=0)
        for i in range(12): m.rock(0.012, R.uniform(-0.04, 0.04), 0.012, 0.255 + R.uniform(-0.012, 0.014), "glow" if i % 3 else "stone", R.choice(["#FF7A22", "#FFA53A"]) if i % 3 else "#2A2624")
        # Channel into the casting moulds.
        for s in (-1, 1): m.block((0.014, 0.026, 0.17), (s * 0.026, 0.006, 0.355), "stone", "#6D6963", chamfer=0)
        m.block((0.036, 0.012, 0.18), (0, 0.005, 0.355), "glow", "#FF7A24", chamfer=0)
        for i in range(3): m.block((0.05, 0.022, 0.034), (0.066, 0.006, 0.31 + i * 0.045), "metal", "#4A4038", chamfer=0); m.block((0.038, 0.004, 0.022), (0.066, 0.018, 0.31 + i * 0.045), "glow", "#FF9A3E", chamfer=0)
    # Casting shed.
    with m.at(0.27, 0, -0.08):
        for x in (-0.13, 0.13):
            for z in (-0.15, 0.15): m.beam((x, -0.12, z), (x, 0.25, z), 0.026, color=OAK, bend=0.003); m.beam((x, 0.18, z), (x * 0.6, 0.245, z), 0.013, color=OAK2)
        for z in (-0.15, 0.15): m.beam((-0.16, 0.25, z), (0.16, 0.25, z), 0.022, color=OAK)
        for x in (-0.13, 0.13): m.beam((x, 0.25, -0.17), (x, 0.25, 0.17), 0.02, color=OAK)
        gables(m, 0.28, 0.3, 0.255, 0.15, over=0.05, mat="wood", color="#6B4A30", struts=False); roof(m, 0.28, 0.3, 0.262, 0.16, DARK_SLATE, over=0.05, sag=0.006)
        for i in range(4):
            for j in range(4): m.block((0.073, 0.03, 0.08), (-0.112 + i * 0.075, -0.006, -0.125 + j * 0.083), "stone", R.choice(DARK_SLATE), chamfer=0, jitter=0.002, skip=("-y",))
        for (x, z, c) in ((-0.05, 0.03, "#C47A4A"), (0.06, -0.04, "#A5AEB8"), (-0.04, -0.08, "#D7A84A")):
            for i in range(3):
                for j in range(3 - i): m.block((0.07, 0.018, 0.024), (x, 0.02 + i * 0.019, z + (j - (2 - i) / 2) * 0.027), "metal", c, chamfer=0.003, taper=0.8)
    # A ramp for the ore carts.
    m.beam((-0.44, -0.02, -0.38), (-0.27, 0.56, -0.12), 0.11, color="#7D5A38", deep=0.016, face=(0, 1, 0)) if False else None
    for s in (-1, 1): m.beam((-0.4 + s * 0.045, -0.02, -0.36), (-0.24 + s * 0.045, 0.5, -0.14), 0.014, color=OAK)
    for i in range(11): t = (i + 0.5) / 11; m.block((0.1, 0.01, 0.02), (-0.4 + 0.16 * t, 0.52 * t - 0.01, -0.36 + 0.22 * t), "wood", "#94683F", chamfer=0)
    for (x, z, r, c, n) in ((0.3, 0.3, 0.085, ["#8A5238", "#6B4536", "#A5643F"], 34), (0.12, 0.36, 0.06, ["#2B2A2C", "#38363A"], 26), (0.41, 0.24, 0.05, ["#7E8791", "#5D666F"], 20)):
        for i in range(n): a, q = R.uniform(0, 6.28), r * R.random() ** 0.6; m.rock(R.uniform(0.012, 0.021), x + math.cos(a) * q, r * 0.55 * (1 - q / r) + 0.006, z + math.sin(a) * q, "stone", R.choice(c), rough=0.3)
    m.beam((0.24, 0.0, 0.42), (0.29, 0.16, 0.34), 0.007, color=PALE); barrel(m, 0.02, 0.24, 0.9, water=True); tuft(m, 0.43, -0.32, 0.03)
    return m


def arcane_academy():
    R.seed(167); m = Model("arcane_academy")
    pale = ["#C3BAD6", "#CDC5DC", "#B5ABCB", "#BEB7C9", "#A9A0BE"]
    w, d, h, rh = 0.54, 0.38, 0.36, 0.28
    with m.at(0.13, 0, -0.08):
        stone_walls(m, w, d, -0.14, h, colors=pale, items=[("door", 0, 0.02, 0.1, 0.19, "#5B3F8C"), ("win", 0, -0.12, 0.13, 0.05, 0.15, None), ("win", 0, 0.17, 0.13, 0.05, 0.15, None)] + [("win", 2, x, 0.13, 0.05, 0.15, None) for x in (-0.15, 0.0, 0.15)] + [("win", 1, 0.06, 0.13, 0.05, 0.15, None)], corner="#D9D3E6")
        gables(m, w, d, h, rh, mat="stone", color="#B9B0CC", struts=False, sides=(1,)); roof(m, w, d, h, rh, VIOLET)
        dormer(m, 0.04, h + 0.06, d * 0.25 + 0.06, VIOLET, color="#DDD6EA")
        with m.at(0.02, 0.265, d / 2 + 0.012):  # A rose window that glows violet.
            m.rod((0, 0, 0), (0, 0, 0.012), 0.044, "stone", "#D9D3E6", sides=16); m.rod((0, 0, 0.008), (0, 0, 0.014), 0.034, "glow", "#B98CFF", sides=16)
            for i in range(6): a = i / 6 * math.tau; m.beam((0, 0, 0.015), (math.cos(a) * 0.034, math.sin(a) * 0.034, 0.015), 0.004, "stone", "#D9D3E6", chamfer=0)
    for x, z, r, y1, rh2, c in ((-0.27, -0.06, 0.148, 0.8, 0.44, 16), (0.39, -0.24, 0.076, 0.58, 0.27, 10)):
        S = 1 if r > 0.1 else 0
        round_wall(m, r, -0.14, y1, pale, x=x, z=z, batter=r * 0.12, course=0.05, slits=[(0.35, 0.13, 0.04, 0.1, True), (2.4, 0.2, 0.04, 0.1, True), (4.4, 0.32, 0.04, 0.1, True), (5.9, 0.42, 0.04, 0.1, True), (0.3, 0.6, 0.045, 0.1, True), (1.9, 0.6, 0.045, 0.1, True), (3.5, 0.6, 0.045, 0.1, True), (5.1, 0.6, 0.045, 0.1, True)] if S else [(1.0, 0.4, 0.03, 0.08, True), (3.6, 0.4, 0.03, 0.08, True)])
        ring(m, r + 0.018, y1 * 0.66, 0.02, ["#D9D3E6", "#CFC7E0"], x=x, z=z, count=14 if S else 9, deep=0.034); ring(m, r + 0.026, y1 - 0.03, 0.034, ["#D9D3E6", "#CFC7E0"], x=x, z=z, count=14 if S else 9, deep=0.05)
        cone_roof(m, r * 1.3, y1, rh2, VIOLET, x=x, z=z, cols=c, rows=13 if S else 8)
    m.lathe([(0.0, 0), (0.02, 0.026), (0, 0.06)], 6, -0.27, 1.27, -0.06, "glow", "#C9A2FF", cap=False)
    # Rune circle with a floating crystal.
    with m.at(-0.13, 0, 0.3):
        ring(m, 0.125, -0.02, 0.04, pale, count=11, deep=0.05); m.lathe([(0.085, 0), (0.085, 0.036)], 16, 0, -0.02, 0, "stone", "#5A5468"); m.lathe([(0.07, 0), (0.063, 0.001)], 24, 0, 0.0175, 0, "glow", "#B98CFF", cap=False)
        for i in range(6):
            a = i / 6 * math.tau; m.block((0.008, 0.002, 0.024), (math.cos(a) * 0.045, 0.018, math.sin(a) * 0.045), "glow", "#B98CFF", axes=(V((-math.sin(a), 0, math.cos(a))), UP, V((math.cos(a), 0, math.sin(a)))), chamfer=0)
        m.lathe([(0, 0), (0.034, 0.05), (0.03, 0.08), (0, 0.145)], 6, 0, 0.075, 0, "glow", "#B07CFF", cap=False, per_side=0.3)
        for i in range(4): a = i / 4 * math.tau + 0.4; m.lathe([(0, 0), (0.011, 0.018), (0, 0.042)], 5, math.cos(a) * 0.08, 0.1 + 0.02 * (i % 2), math.sin(a) * 0.08, "glow", "#CDA8FF", cap=False)
        for i in range(3): a = i / 3 * math.tau + 1; m.block((0.03, 0.11, 0.024), (math.cos(a) * 0.112, 0.06, math.sin(a) * 0.112), "stone", pale[4], axes=(V((-math.sin(a), 0, math.cos(a))), UP, V((math.cos(a), 0, math.sin(a)))), chamfer=0.004, taper=0.7)
    for x in (0.075, 0.225): banner(m, x, 0.03, 0.126, "#6B4AA8", w=0.045, h=0.13) if x > 0.2 else None
    lantern(m, 0.29, 0.27, 0.22); flagstones(m, 0.09, 0.21, 0.13, 0.34, 0.055, pale, y=0.012)
    tuft(m, 0.42, 0.2, 0.036, colors=("#5B6FA8", "#7A84C0", "#4E7A54")); tuft(m, 0.03, 0.15, 0.024, True); tuft(m, -0.42, 0.12, 0.03, colors=("#5B6FA8", "#7A84C0", "#4E7A54")); ivy(m, -0.33, 0.085, 0.3, 0.03, 7)
    return m


def barracks():
    R.seed(173); m = Model("barracks")
    w, d, h, rh = 0.78, 0.34, 0.3, 0.24
    red = "#6A2A25"
    with m.at(0, 0, -0.22):
        stone_walls(m, w, d, -0.14, h, items=[("door", 0, 0, 0.11, 0.185, "#5B3A22")] + [("win", 0, x, 0.125, 0.052, 0.07, red) for x in (-0.31, -0.17, 0.17, 0.31)] + [("win", 2, x, 0.125, 0.045, 0.07, None) for x in (-0.26, -0.09, 0.09, 0.26)] + [("win", 1, 0, 0.125, 0.05, 0.07, None), ("win", 3, 0, 0.125, 0.05, 0.07, None)], course=0.05, length=0.1)
        gables(m, w, d, h, rh, mat="stone", color="#8A8273", struts=False); roof(m, w, d, h, rh, CRIMSON)
        chimney(m, 0.25, -0.1, h + 0.06, h + rh + 0.06, 0.068); chimney(m, -0.27, -0.1, h + 0.06, h + rh + 0.03, 0.058, pots=1)
        for s in (-1, 1): banner(m, s * 0.095, 0.07, d / 2 + 0.014, "#B5342D", w=0.055, h=0.16)
        flag(m, -w / 2 - 0.04, 0.0, 0.1, "#C23B32", 0.72)
        with m.at(0, 0.235, d / 2 + 0.014):  # Shield and crossed blades over the door.
            for s in (-1, 1): m.beam((s * 0.045, -0.026, 0.002), (-s * 0.045, 0.042, 0.002), 0.007, "metal", "#C9D1DA", chamfer=0)
            m.poly([V(p) for p in ((-0.024, 0.036, 0.012), (0.024, 0.036, 0.012), (0.024, 0.0, 0.012), (0, -0.03, 0.012), (-0.024, 0.0, 0.012))], "metal", rgb("#A8322D"), want=V((0, 0, 1))); m.block((0.009, 0.05, 0.004), (0, 0.008, 0.013), "metal", "#E0AE45", chamfer=0)
    # Drill yard.
    m.block((0.84, 0.03, 0.42), (0, -0.012, 0.21), "earth", "#8A7350", chamfer=0.008, by=0.02)
    fence(m, [(-0.44, 0.02), (-0.44, 0.43), (-0.1, 0.43)], h=0.09, step=0.05); fence(m, [(0.1, 0.43), (0.44, 0.43), (0.44, 0.02)], h=0.09, step=0.05)
    with m.at(-0.27, 0, 0.27):  # Weapon rack.
        for s in (-1, 1): m.beam((s * 0.125, -0.03, 0), (s * 0.125, 0.17, 0), 0.014, color=OAK); m.beam((s * 0.125, 0.0, -0.05), (s * 0.125, 0.11, 0), 0.01, color=OAK)
        for y in (0.055, 0.14): m.beam((-0.135, y, 0), (0.135, y, 0), 0.011, color="#7C5932")
        for i in range(7):
            x = -0.1 + i * 0.0335
            if i % 2: m.block((0.012, 0.11, 0.004), (x, 0.075, 0.012), "metal", "#C9D1DA", chamfer=0, taper=0.6); m.block((0.032, 0.007, 0.008), (x, 0.132, 0.012), "metal", "#D7A84A", chamfer=0); m.block((0.007, 0.026, 0.007), (x, 0.147, 0.012), "wood", "#5A3322", chamfer=0)
            else: m.rod((x, 0, 0.024), (x + 0.004, 0.24, 0.002), 0.004, "wood", PALE, sides=5); m.rod((x + 0.004, 0.24, 0.002), (x + 0.005, 0.28, 0), 0.008, "metal", "#C9D1DA", r2=0.0005, sides=4)
    for x, z in ((0.19, 0.3), (0.35, 0.27)):  # Straw targets.
        with m.at(x, 0, z, 0.12, Matrix.Rotation(-0.2, 4, "X")):
            for i, c in enumerate(("#D9BE7A", "#F0E6CF", "#C8453B", "#F0E6CF", "#C8453B")): m.rod((0, 0.125, -0.012 + (0 if i == 0 else 0.012 + i * 0.001)), (0, 0.125, 0.013 + i * 0.0015), 0.074 - i * 0.0145, "thatch" if i == 0 else "cloth", c, sides=16) if i == 0 else m.lathe([(0, 0), (0, 0)], 3, 0, 0, 0, "cloth", c, cap=False) if False else m.rod((0, 0.125, 0.008), (0, 0.125, 0.0125 + i * 0.0015), 0.074 - i * 0.0145, "thatch" if i == 0 else "wood", c, sides=16)
            for s in (-1, 1): m.beam((s * 0.06, -0.02, 0.0), (s * 0.02, 0.2, -0.016), 0.011, color=OAK)
            m.beam((0, -0.02, -0.1), (0, 0.17, -0.018), 0.01, color=OAK)
            for a, b in ((0.012, 0.13), (-0.02, 0.1)): m.rod((a, b, 0.01), (a + 0.006, b + 0.02, 0.085), 0.0025, "wood", PALE, sides=4)
    with m.at(0.03, 0, 0.19, 0.3):  # Training dummy.
        m.rod((0, -0.05, 0), (0, 0.18, 0), 0.012, "wood", OAK); m.rod((-0.075, 0.135, 0), (0.075, 0.135, 0), 0.008, "wood", OAK)
        m.lathe([(0.02, 0), (0.036, 0.02), (0.038, 0.07), (0.022, 0.095)], 9, 0, 0.065, 0, "thatch", STRAW[0], per_side=0.12); m.lathe([(0.012, 0), (0.027, 0.014), (0.026, 0.036), (0, 0.052)], 9, 0, 0.17, 0, "cloth", "#D6C29A", cap=False)
        m.lathe([(0.029, 0), (0.029, 0.012), (0.018, 0.026), (0, 0.032)], 9, 0, 0.198, 0, "metal", "#8C939C", cap=False); m.rod((-0.075, 0.13, 0.008), (-0.075, 0.13, 0.016), 0.03, "wood", "#A8322D", sides=12)
    barrel(m, -0.38, 0.09, 0.95); crate(m, 0.38, 0.1, 0.065, turn=0.2); lantern(m, 0.09, 0.0, 0.22)
    return m
