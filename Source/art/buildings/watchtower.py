from parts import *

TILES = ["#A6452D", "#B0532F", "#94402A", "#BA5C36", "#863C2A"]


def watchtower():
    R.seed(41)
    m = Model("watchtower")
    r0, r1, H, y0 = 0.2, 0.166, 0.66, -0.14
    batter = (r0 - r1) / H
    base = r0 - y0 * batter
    stones = ["#A9A08D", "#B9AF9A", "#968E80", "#A7997E", "#8E8A83"]
    m.lathe([(base * 1.36, 0), (r1 * 1.36, H - y0)], 4, 0, y0, 0, "stone", "#6E675C", phase=math.pi / 4)
    for k in range(4):
        with m.at(0, 0, 0, k * math.pi / 2):
            W = base * 2
            holes = [(W / 2 - 0.045, 0, W / 2 + 0.045, 0.165 - y0)] if k == 0 else []
            slits = [(0.4, 0.09)] if k == 0 else [(0.2, 0.08), (0.44, 0.09)]
            holes += [(W / 2 - 0.011, y - y0, W / 2 + 0.011, y + hh - y0) for y, hh in slits]
            m.masonry((-W / 2, y0, base), (1, 0, 0), (0, 0, 1), W, H - y0, stones[0], holes=holes, colors=stones, course=0.05, length=0.1, batter=batter, deep=0.017)
            for y, hh in slits:
                z = r0 - y * batter + 0.006
                m.block((0.018, hh, 0.004), (0, y + hh / 2, z - 0.004), "stone", "#1E1A17", chamfer=0, by=0)
                m.block((0.05, 0.016, 0.024), (0, y + hh + 0.008, z), "stone", stones[1], chamfer=0.004)
                m.block((0.044, 0.014, 0.028), (0, y - 0.006, z), "stone", stones[1], chamfer=0.004)
            # A ring of dressed stone halfway up.
            z = r0 - 0.33 * batter
            for i in range(5):
                m.block((z * 2.1 / 5 - 0.003, 0.02, 0.026), ((i - 2) * z * 2.1 / 5, 0.33, z + 0.012), "stone", "#C2B8A2", chamfer=0.005, jitter=0.0015, skip=("-z",))
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.quoins(sx * base, sz * base, sx, sz, H - y0, "#BDB39D", y=y0, size=0.066, batter=batter)
            m.block((0.075, 0.2, 0.075), (sx * (r0 + 0.004), -0.02, sz * (r0 + 0.004)), "stone", "#8B8478", chamfer=0.012, taper=0.72, jitter=0.004)
    door(m, 0, r0 + 0.006, 0.082, 0.165, "#5B3A22")
    # Timber gallery on brackets.
    P, y1 = 0.232, 0.68
    for k in range(4):
        with m.at(0, 0, 0, k * math.pi / 2):
            for x in (-0.14, -0.047, 0.047, 0.14):
                m.beam((x, 0.545, r1 + 0.006), (x, y1 - 0.012, P - 0.006), 0.018, color=OAK, bend=0.002)
                m.beam((x, y1 - 0.012, 0.1), (x, y1 - 0.012, P + 0.018), 0.019, color=OAK)
            n = 11
            for i in range(n):  # Upright boards of the parapet, unevenly worn.
                hh = 0.098 + R.uniform(-0.004, 0.01)
                m.block((2 * P / n - 0.002, hh, 0.011), ((i - (n - 1) / 2) * 2 * P / n, y1 + hh / 2, P), "wood", R.choice(["#86603B", "#7A5533", "#946C44"]), chamfer=0.002, by=0.14)
            for y in (y1 + 0.02, y1 + 0.084):
                m.beam((-P - 0.008, y, P + 0.009), (P + 0.008, y, P + 0.009), 0.013, color=OAK, bend=0.001)
            m.beam((P - 0.004, y1 - 0.03, P - 0.004), (P - 0.004, 0.985, P - 0.004), 0.026, color=OAK)
            m.beam((0, y1 + 0.09, P - 0.004), (0, 0.975, P - 0.004), 0.018, color=OAK)
            m.beam((-P, 0.978, P - 0.004), (P, 0.978, P - 0.004), 0.024, color=OAK)
            for s in (-1, 1):
                m.beam((s * (P - 0.006), 0.9, P - 0.004), (s * (P - 0.065), 0.97, P - 0.004), 0.013, color="#6B4A31")
                m.beam((0, 0.915, P - 0.004), (s * 0.05, 0.97, P - 0.004), 0.011, color="#6B4A31")
    for i in range(9):
        m.block((0.46, 0.013, 0.049), (0, y1, (i - 4) * 0.0505), "wood", "#7D5A38", chamfer=0.002, by=0.16)
    # Steep four-sided roof that flares out at the eaves.
    E, h0, h1 = 0.312, 0.968, 0.36
    prof = lambda v: 1 - v if v > 0.999 else (1 - v) ** 1.18
    rise = lambda v: h1 * (0.62 * v + 0.38 * v * v)
    def face(u, v):
        e = E * prof(v)
        return V(((2 * u - 1) * e, h0 + rise(v) - 0.006 * math.sin(math.pi * u) * (1 - v), e))
    for k in range(4):
        with m.at(0, 0, 0, k * math.pi / 2):
            rows = 13
            for band in range(rows):
                pass
            def strip(u, v):  # Tiles keep their width although the roof narrows.
                e = E * prof(v)
                x = max(-e, min(e, (2 * u - 1) * E))
                return V((x, h0 + rise(v) - 0.006 * (1 - (x / E) ** 2) * (1 - v), e))
            m.shingles(strip, rows, 14, TILES, trim=lambda v: (0.5 - prof(v) / 2, 0.5 + prof(v) / 2), lift=0.01)
            for j in range(4):
                m.poly([face(0, j / 4) - UP * 0.005, face(1, j / 4) - UP * 0.005, face(1, (j + 1) / 4) - UP * 0.005, face(0, (j + 1) / 4) - UP * 0.005], "wood", rgb("#4A3322"), want=V((0, -1, 0)))
            for i in range(12):  # Hip tiles.
                a, b = face(1, i / 12), face(1, min(1, (i + 1.2) / 12))
                m.block(((b - a).length, 0.012, 0.026), (a + b) / 2 + V((0.004, 0.011, 0.004)), "tile", R.choice(TILES), axes=((b - a), V((1, 1.6, 1)) - (b - a).normalized() * V((1, 1.6, 1)).dot((b - a).normalized()), (b - a).cross(V((1, 1.6, 1)))), chamfer=0.004, by=0.16)
            for i in range(7):
                x = (i / 6 - 0.5) * 2 * E * 0.94
                m.beam((x, h0 - 0.008, E * 0.985), (x * 0.76, h0 + 0.05, E * 0.72), 0.012, color=DARK, chamfer=0)
    m.lathe([(0.03, 0), (0.022, 0.012), (0.012, 0.02), (0.018, 0.034), (0.008, 0.045)], 8, 0, h0 + h1 - 0.012, 0, "metal", "#D7A84A")
    flag(m, 0, h0 + h1 + 0.02, 0, "#C23B32", 0.2)
    # Fire basket in the gallery, so the tower glows from afar.
    m.lathe([(0.02, 0), (0.036, 0.03), (0.038, 0.034)], 8, 0, y1 + 0.075, 0, "metal", IRON, cap=False)
    m.rod((0, y1, 0), (0, y1 + 0.076, 0), 0.007, "metal", IRON)
    for i in range(9):
        a = i * 0.7
        m.rock(0.012, math.cos(a) * 0.018, y1 + 0.106, math.sin(a) * 0.018, "glow", R.choice(["#FF8A2A", "#FFB648", "#FF6A1E"]))
    m.rod((0, y1 + 0.1, 0), (0.004, y1 + 0.165, 0.002), 0.02, "glow", "#FFAE3C", r2=0.001, sides=6)
    banner(m, 0, 0.425, r1 + 0.04, "#B5342D", w=0.0, h=0.0) if False else None
    for s in (-1, 1):
        banner(m, s * 0.095, 0.375, r0 - 0.42 * batter + 0.012, "#B5342D", w=0.054, h=0.15)
        with m.at(s * 0.078, 0.13, r0 + 0.006):
            m.beam((0, 0, 0), (0, 0.004, 0.03), 0.005, "metal", IRON, chamfer=0)
            lamp(m, 0, -0.016, 0.034, 0.9)
    barrel(m, 0.3, 0.12, 0.85); barrel(m, 0.315, 0.2, 0.7); crate(m, -0.29, 0.2, 0.062, turn=0.3); crate(m, -0.285, 0.13, 0.05, turn=0.1)
    # Spears leaning by the door.
    for i in range(3):
        m.rod((-0.16 - i * 0.014, 0, 0.262), (-0.135 - i * 0.02, 0.235, r0 + 0.004), 0.0035, "wood", PALE)
        m.rod((-0.135 - i * 0.02, 0.235, r0 + 0.004), (-0.131 - i * 0.021, 0.27, r0 - 0.004), 0.007, "metal", "#C9D1DA", r2=0.0005, sides=4)
    ivy(m, -0.13, -r0 - 0.012, 0.42, 0.05, 11, face=-1)
    with m.at(0, 0, 0, math.pi / 2):
        ivy(m, 0.13, r0 + 0.006, 0.34, 0.04, 8)
    tuft(m, 0.18, 0.27, 0.026); tuft(m, -0.27, -0.2, 0.03, True)
    return m
