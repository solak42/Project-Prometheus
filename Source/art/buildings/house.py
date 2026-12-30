from parts import *


def family_home():
    R.seed(11)
    m = Model("family_home")
    w, d, h, low, out, roof_h, over = 0.46, 0.32, 0.4, 0.2, 0.03, 0.26, 0.06
    W, D = w + 2 * out, d + 2 * out
    with m.at(0, 0, -0.06):
        # Ground floor of field stone.
        m.block((w - 0.02, low + 0.14, d - 0.02), (0, (low - 0.14) / 2, 0), "stone", "#6E675C", chamfer=0)
        y0, H = -0.14, low + 0.13
        dx, dw, dh = -0.08, 0.085, 0.165
        wx, ww, wh, wy = 0.115, 0.075, 0.07, 0.085
        holes = [(dx - dw / 2 + w / 2 - 0.004, 0, dx + dw / 2 + w / 2 + 0.004, dh - y0 - 0.006), (wx - ww / 2 + w / 2 - 0.006, wy - y0 - 0.006, wx + ww / 2 + w / 2 + 0.006, wy + wh - y0 + 0.01)]
        m.masonry((-w / 2, y0, d / 2), (1, 0, 0), (0, 0, 1), w, H, STONES[0], holes=holes, colors=STONES)
        m.masonry((-w / 2, y0, -d / 2), (1, 0, 0), (0, 0, -1), w, H, STONES[0], colors=STONES)
        m.masonry((w / 2, y0, -d / 2), (0, 0, 1), (1, 0, 0), d, H, STONES[0], colors=STONES)
        m.masonry((-w / 2, y0, -d / 2), (0, 0, 1), (-1, 0, 0), d, H, STONES[0], colors=STONES)
        for sx in (-1, 1):
            for sz in (-1, 1):
                m.quoins(sx * w / 2, sz * d / 2, sx, sz, H, "#B5AB95", y=y0, size=0.052)
        window(m, wx, wy, d / 2 + 0.009, ww, wh, "#9A4A36", lintel=OAK)
        door(m, dx, d / 2 + 0.004, dw, dh, "#7A4A29")
        # Joists carry the upper floor out over the ground floor.
        for i in range(8):
            x = (i / 7 - 0.5) * (w - 0.02)
            for s in (-1, 1):
                m.block((0.018, 0.022, 0.05), (x, low - 0.002, s * (D / 2 - 0.017)), "wood", OAK, chamfer=0.004)
        # Upper floor: plaster between crooked timbers.
        m.block((W - 0.012, h - low, D - 0.012), (0, (h + low) / 2 + 0.005, 0), "plaster", "#EBDDBD", chamfer=0, by=0)
        t = 0.02
        def frame(x0, z0, u, n, L, posts, braces, wins):
            u, n, o = V(u), V(n), V((x0, 0, z0))
            P = lambda a, y, k=0.001: o + u * a + UP * y + n * k
            for y, k in ((low + 0.012, 0.026), (h - 0.012, 0.022)):
                m.beam(P(-0.004, y), P(L + 0.004, y), t, color=OAK, deep=k, face=n, bend=0.0015)
            for a in posts:
                m.beam(P(a, low + 0.01), P(a, h - 0.008), t * 0.9, color=OAK, face=n, bend=0.0025)
            for a, b, y1, y2 in braces:
                m.beam(P(a, y1, -0.001), P(b, y2, -0.001), t * 0.72, color="#6B4A31", face=n, bend=0.004)
            for a in wins:
                m.beam(P(a - 0.05, low + 0.066, 0), P(a + 0.05, low + 0.066, 0), t * 0.6, color=OAK, face=n)
        yb, yt = low + 0.022, h - 0.022
        for s in (1, -1):
            frame(-W / 2 if s > 0 else W / 2, s * D / 2 - s * 0.006, (s, 0, 0), (0, 0, s), W, [0.009, 0.1, 0.2, W / 2 + 0.06, W - 0.1, W - 0.009], [(0.02, 0.09, yb, yt), (W - 0.02, W - 0.09, yb, yt), (0.21, W / 2 + 0.05, yb, yt)] if s < 0 else [(0.02, 0.09, yb, yt), (W - 0.02, W - 0.09, yb, yt), (0.215, W / 2, yb, low + 0.1), (W / 2 + 0.05, W / 2, yb, low + 0.1)], [])
            x = s * (W / 2 - 0.006)
            frame(x, D / 2 if s > 0 else -D / 2, (0, 0, -s), (s, 0, 0), D, [0.009, D / 2 - 0.055, D / 2 + 0.055, D - 0.009], [(0.02, D / 2 - 0.065, yb, yt), (D - 0.02, D / 2 + 0.065, yb, yt)], [])
            # Gable with a king post and struts.
            gable(m, x, D - 0.012, h, roof_h, s, "plaster", "#EBDDBD", over + 0.006)
            m.beam((x + s * 0.002, h, 0), (x + s * 0.002, h + roof_h * 0.86, 0), t * 0.85, color=OAK, face=(s, 0, 0))
            for q in (-1, 1):
                m.beam((x + s * 0.001, h, q * D * 0.34), (x + s * 0.001, h + roof_h * 0.5, q * 0.012), t * 0.7, color="#6B4A31", face=(s, 0, 0), bend=0.003)
            m.beam((x + s * 0.002, h + roof_h * 0.36, -D * 0.27), (x + s * 0.002, h + roof_h * 0.36, D * 0.27), t * 0.7, color=OAK, face=(s, 0, 0))
            with m.at(x, 0, 0, s * math.pi / 2):
                window(m, 0, low + 0.07, 0.0, 0.052, 0.072, None, box=False)
        for x in (-0.146, 0.162):
            window(m, x, low + 0.072, D / 2 - 0.006, 0.056, 0.072, "#3F7364")
        with m.at(0, 0, 0, math.pi):
            for x in (-0.15, 0.03):
                window(m, x, low + 0.072, D / 2 - 0.006, 0.056, 0.072, "#3F7364", box=False)
        tiles = ["#B0532F", "#A34A2C", "#BD6238", "#94412A", "#C27145", "#8A4634"]
        pitched(m, W + 2 * over, D + 2 * over, h - 0.024, roof_h + 0.02, tiles, 13, 19)
        # Dormer.
        y = h + roof_h * 0.2
        with m.at(0.0, y, 0.0):
            zf = D * 0.25 + 0.058
            m.block((0.108, 0.115, 0.14), (0, 0.03, zf - 0.07), "plaster", "#EBDDBD", chamfer=0, by=0)
            for s in (-1, 1):
                m.beam((s * 0.05, -0.04, zf + 0.001), (s * 0.05, 0.085, zf + 0.001), 0.014, color=OAK, face=(0, 0, 1))
            m.beam((-0.06, 0.084, zf + 0.002), (0.06, 0.084, zf + 0.002), 0.014, color=OAK, face=(0, 0, 1))
            window(m, 0, 0.012, zf, 0.046, 0.058, None, box=False)
            with m.at(0, 0, zf - 0.075, math.pi / 2):
                gable(m, -0.0755, 0.108, 0.088, 0.07, -1, "plaster", "#EBDDBD", 0.03)
                pitched(m, 0.2, 0.168, 0.074, 0.088, tiles, 5, 7, sag=0.003)
        chimney(m, 0.17, -0.08, 0.42, 0.72, 0.072)
        ivy(m, 0.235, 0.1, 0.36, 0.02, 11)
        ivy(m, 0.2, d / 2, 0.2, 0.03, 5)
        with m.at(-w / 2 - 0.045, 0, 0.0, math.pi / 2):
            woodpile(m, 0, 0, 0.2, 5)
    barrel(m, -0.28, 0.17, 1.05, water=True)
    barrel(m, -0.35, 0.13, 0.85)
    # Kitchen garden.
    fence(m, [(0.03, 0.37), (0.37, 0.37), (0.37, 0.14)])
    fence(m, [(-0.36, 0.37), (-0.16, 0.37)])
    m.block((0.26, 0.02, 0.13), (0.215, -0.002, 0.29), "earth", "#5A4028", jitter=0.006, chamfer=0.01)
    for row in range(3):
        for i in range(7):
            m.leaves([(0.11 + i * 0.035, 0.02, 0.25 + row * 0.04, 0.012)], 13, 0.013, (["#6FA043", "#5B8B3A"], ["#8FB85A", "#7CA84C"], ["#4F8038", "#D9465A", "#5E8F40"])[row])
    for i in range(5):  # A path of flat stones.
        m.rock(0.026 + 0.006 * R.random(), -0.08 + R.uniform(-0.014, 0.014), 0.004, 0.17 + i * 0.052, "stone", R.choice(STONES), squash=0.3)
    tuft(m, -0.3, 0.3, 0.036, True); tuft(m, 0.33, 0.09, 0.03); tuft(m, -0.18, 0.13, 0.024, True)
    lantern(m, -0.16, 0.31, 0.19)
    return m
