"""Homes and stores, wells and fields, workshops and halls."""
from builds import *
from smithy import lean_to


def temporary_shelter():
    R.seed(101); m = Model("temporary_shelter")
    with m.at(-0.04, 0, -0.08):
        cloth_tent(m, 0.42, 0.42, 0.32, ["#C8AE82", "#C0A578", "#CDB58B", "#BC9F70"])
        for z in (-0.215, 0.215):
            for s in (-1, 1): m.rod((s * 0.225, -0.05, z), (-s * 0.035, 0.385, z), 0.008, "wood", "#7C5932")
        m.rod((0, 0.325, -0.24), (0, 0.325, 0.24), 0.008, "wood", "#7C5932")
        for s in (-1, 1):
            for z in (-0.17, 0.0, 0.17): m.rod((s * 0.262, 0.03, z), (s * 0.235, -0.04, z), 0.005, "wood", OAK, sides=5)
        for x, c in ((-0.09, "#8E4B3B"), (0.08, "#4F6C7E")):
            m.block((0.1, 0.022, 0.26), (x, 0.008, 0.02), "cloth", c, chamfer=0.008); m.block((0.08, 0.03, 0.05), (x, 0.022, -0.09), "cloth", "#D9CBAA", chamfer=0.01)
        m.beam((-0.19, 0.1, -0.12), (-0.19, 0.1, 0.12), 0.01, color=OAK)
    campfire(m, 0.29, 0.26)
    for s in (-1, 1): m.beam((0.29 + s * 0.085, -0.03, 0.26), (0.29 + s * 0.08, 0.15, 0.26), 0.009, color=OAK)
    m.rod((0.19, 0.148, 0.26), (0.39, 0.148, 0.26), 0.005, "wood", OAK, sides=5)
    m.lathe([(0.012, 0), (0.03, 0.012), (0.032, 0.03), (0.026, 0.044), (0.03, 0.048)], 10, 0.29, 0.078, 0.26, "metal", "#33363C")
    m.rod((0.29, 0.12, 0.26), (0.29, 0.148, 0.26), 0.003, "metal", IRON, sides=4)
    log(m, (0.12, 0.02, 0.37), (0.29, 0.022, 0.42), 0.022); log(m, (0.43, 0.02, 0.15), (0.43, 0.02, 0.32), 0.021)
    woodpile(m, -0.34, -0.2, 0.17, 3, turn=0.2); sack(m, 0.27, -0.12, 0.038); sack(m, 0.33, -0.05, 0.03, color="#B8A078"); crate(m, 0.3, -0.24, 0.07, turn=0.3)
    # Hides drying on a frame.
    with m.at(-0.32, 0, 0.3, 0.5):
        for s in (-1, 1): m.beam((s * 0.09, -0.03, 0), (s * 0.085, 0.19, 0), 0.01, color=OAK)
        m.beam((-0.1, 0.18, 0), (0.1, 0.18, 0), 0.009, color=OAK)
        for z in (0.005, -0.005): m.poly([V(p) + V((0, 0, z)) for p in ((-0.06, 0.17, 0), (0.06, 0.172, 0), (0.07, 0.09, 0), (0.03, 0.045, 0), (-0.035, 0.05, 0), (-0.072, 0.1, 0))], "cloth", rgb("#9C6B42"), want=V((0, 0, z)))
    tuft(m, -0.4, 0.12, 0.03); tuft(m, 0.12, -0.36, 0.03, True)
    return m


def storehouse():
    R.seed(103); m = Model("storehouse")
    w, d, h = 0.7, 0.44, 0.3
    with m.at(0, 0, -0.08):
        stone_walls(m, w + 0.02, d + 0.02, -0.14, 0.055, corner=None)
        boarded_walls(m, w, d, 0.05, h, "#8A6440", [("win", 0, -0.255, 0.15, 0.06, 0.06, "#6B4A31"), ("win", 0, 0.255, 0.15, 0.06, 0.06, "#6B4A31")])
        gables(m, w, d, h, 0.28, mat="wood", color="#7E5B38", struts=False)
        roof(m, w, d, h, 0.28, BROWN)
        for s in (-1, 1):
            with m.at(s * w / 2, 0, 0, s * math.pi / 2):
                m.block((0.09, 0.1, 0.012), (0, 0.4, 0.004), "wood", "#4F3724", chamfer=0); m.beam((-0.05, 0.352, 0.01), (0.05, 0.352, 0.01), 0.012, color=OAK)
                m.beam((-0.04, 0.36, 0.012), (0.04, 0.44, 0.012), 0.009, color=PALE)
        # Barn doors, one of them ajar.
        z = d / 2 + 0.012
        m.block((0.24, 0.23, 0.01), (0, 0.115, z - 0.01), "wood", "#241910", chamfer=0, by=0)
        for s, a in ((-1, 0.0), (1, 0.75)):
            with m.at(s * 0.122, 0, z, s * a):
                for i in range(4): m.block((0.029, 0.222, 0.01), (-s * (0.015 + i * 0.03), 0.114, 0.002), "wood", "#94683F", chamfer=0, by=0.18)
                for y in (0.022, 0.206): m.block((0.118, 0.017, 0.008), (-s * 0.06, y, 0.01), "wood", PALE, chamfer=0)
                m.beam((-s * 0.008, 0.026, 0.011), (-s * 0.112, 0.202, 0.011), 0.014, color=PALE, deep=0.006, face=(0, 0, 1))
        for s in (-1, 1): m.beam((s * 0.133, 0, z), (s * 0.133, 0.24, z), 0.022, color=OAK)
        m.beam((-0.16, 0.243, z), (0.16, 0.243, z), 0.024, color=OAK)
        # Hoist over the doors.
        m.beam((0, 0.5, 0.05), (0, 0.5, 0.36), 0.022, color=OAK); m.beam((0, 0.41, 0.24), (0, 0.49, 0.32), 0.014, color=OAK)
        m.lathe([(0.014, 0), (0.014, 0.012)], 9, 0, 0.482, 0.335, "metal", IRON); m.rod((0, 0.33, 0.335), (0, 0.49, 0.335), 0.003, "cloth", "#C9B183", sides=5)
        m.block((0.07, 0.055, 0.06), (0, 0.3, 0.335), "wood", PALE, chamfer=0.004)
        m.block((0.24, 0.014, 0.09), (0, 0.004, z + 0.05), "wood", "#7C5932", chamfer=0)
    crate(m, 0.26, 0.25, 0.1, turn=0.1); crate(m, 0.37, 0.24, 0.075, turn=-0.15); crate(m, 0.27, 0.25, 0.065, y=0.1, turn=0.5); crate(m, 0.36, 0.34, 0.06, turn=0.35)
    barrel(m, -0.25, 0.23, 1.05); barrel(m, -0.33, 0.24); barrel(m, -0.285, 0.31, 0.9); barrel(m, -0.38, 0.32, 0.8)
    sack(m, 0.17, 0.3, 0.042); sack(m, 0.2, 0.38, 0.034, color="#B8A078"); lantern(m, -0.17, 0.22, 0.21)
    tuft(m, -0.41, -0.2, 0.035); tuft(m, 0.41, -0.12, 0.03, True)
    return m


def granary():
    R.seed(107); m = Model("granary")
    for s in (-1, 1):
        with m.at(s * 0.2, 0, -0.05):
            for i in range(6):
                a = i / 6 * math.tau + 0.5
                x, z = math.cos(a) * 0.125, math.sin(a) * 0.125
                m.lathe([(0.03, 0), (0.021, 0.19), (0.042, 0.195), (0.036, 0.214)], 7, x, -0.14, z, "stone", R.choice(STONES), wobble=0.05)
            m.lathe([(0.168, 0), (0.178, 0.004), (0.178, 0.02)], 16, 0, 0.074, 0, "wood", OAK)
            m.lathe([(0.155, 0), (0.171, 0.06), (0.174, 0.2), (0.166, 0.33)], 26, 0, 0.09, 0, "wood", "#96693D", per_side=0.2)
            for y, r in ((0.13, 0.168), (0.24, 0.177), (0.36, 0.174)): m.lathe([(r, 0), (r + 0.003, 0.002), (r + 0.003, 0.012), (r, 0.014)], 18, 0, y, 0, "metal", "#5B4634", cap=False)
            cone_like = lambda u, v: V((math.sin(u * math.tau) * 0.232 * max(0.012, (1 - v) ** 0.92), 0.4 + 0.27 * v - 0.012 * math.sin(math.pi * v), math.cos(u * math.tau) * 0.232 * max(0.012, (1 - v) ** 0.92)))
            for v0, v1, c, k in ((0, 0.5, 18, 3), (0.5, 0.82, 11, 2), (0.82, 1.0, 7, 1)):
                m.shingles(lambda u, v, a=v0, b=v1: cone_like(u, min(0.995, a + (b - a) * v)), k, c, STRAW, mat="thatch", lift=0.02, thick=0.026, overlap=1.6, wear=0.014)
            m.lathe([(0.03, 0), (0.034, 0.012), (0.02, 0.024), (0.026, 0.05), (0, 0.075)], 8, 0, 0.655, 0, "thatch", STRAW[1], cap=False)
            with m.at(0, 0, 0, 0.0):
                m.block((0.085, 0.125, 0.014), (0, 0.23, 0.174), "wood", "#5B3F2A", chamfer=0)
                for i in range(3): m.block((0.022, 0.108, 0.008), ((i - 1) * 0.024, 0.23, 0.183), "wood", "#A5794A", chamfer=0)
                for y in (0.2, 0.26): m.block((0.07, 0.007, 0.004), (0, y, 0.189), "metal", IRON, chamfer=0)
    # Ladder, and a walkway between the bins.
    for s in (-1, 1): m.beam((0.2 + s * 0.028, -0.02, 0.27), (0.2 + s * 0.026, 0.2, 0.145), 0.01, color=PALE)
    for i in range(5): m.beam((0.17, 0.03 + i * 0.035, 0.244 - i * 0.02), (0.23, 0.03 + i * 0.035, 0.244 - i * 0.02), 0.008, color=PALE, chamfer=0)
    sack(m, 0, 0.23, 0.046); sack(m, -0.075, 0.28, 0.042, color="#C2AC80"); sack(m, 0.05, 0.31, 0.04); sack(m, -0.01, 0.255, 0.036, y=0.062, color="#D8C7A0")
    for x, z in ((-0.31, 0.25), (-0.25, 0.32), (-0.36, 0.33)): sheaf(m, x, z)
    m.lathe([(0.03, 0), (0.042, 0.03), (0.044, 0.034)], 10, 0.33, 0, 0.3, "thatch", STRAW[3], per_side=0.2); m.lathe([(0.04, 0), (0.024, 0.014), (0, 0.02)], 9, 0.33, 0.032, 0.3, "thatch", "#E2BE62")
    planks(m, 0.36, 0.17, 2, 0.14); tuft(m, -0.42, -0.12, 0.03, True); tuft(m, 0.0, -0.22, 0.03)
    return m


def well():
    R.seed(109); m = Model("well")
    flagstones(m, -0.3, 0.3, -0.3, 0.3, 0.1, DARK_SLATE + STONES[:3], y=0.008)
    round_wall(m, 0.17, -0.1, 0.13, STONES, course=0.042, length=0.075, open=True)
    ring(m, 0.188, 0.125, 0.026, MARBLE, count=13, deep=0.05)
    m.lathe([(0.142, 0), (0.142, 0.03)], 14, 0, 0.105, 0, "stone", "#4A463F", cap=False)
    m.lathe([(0.14, 0), (0, 0.0005)], 16, 0, 0.112, 0, "metal", "#3A86A3", cap=False)
    for s in (-1, 1):
        m.beam((s * 0.172, 0.02, 0), (s * 0.172, 0.41, 0), 0.026, color=OAK, bend=0.002)
        for q in (-1, 1): m.beam((s * 0.172, 0.3, 0), (s * 0.172, 0.39, q * 0.1), 0.014, color=OAK2)
        m.beam((s * 0.172, 0.392, -0.13), (s * 0.172, 0.392, 0.13), 0.02, color=OAK)
    m.rod((-0.185, 0.29, 0), (0.2, 0.29, 0), 0.007, "metal", IRON); m.rod((-0.15, 0.29, 0), (0.15, 0.29, 0), 0.022, "wood", "#8A6038", sides=9)
    for i in range(6): m.rod((-0.01 + i * 0.009, 0.29, 0), (-0.003 + i * 0.009, 0.29, 0), 0.0262, "cloth", "#CDB98C", sides=9)
    m.beam((0.2, 0.29, 0), (0.2, 0.25, 0.045), 0.008, "metal", IRON); m.rod((0.198, 0.25, 0.045), (0.235, 0.25, 0.045), 0.006, "wood", PALE)
    m.rod((0.03, 0.205, 0.024), (0.03, 0.29, 0.024), 0.003, "cloth", "#CDB98C", sides=5)
    m.lathe([(0.021, 0), (0.028, 0.045), (0.024, 0.045), (0.022, 0.034)], 10, 0.03, 0.15, 0.024, "wood", "#94683F", per_side=0.15)
    m.lathe([(0.0268, 0), (0.0275, 0.005)], 10, 0.03, 0.18, 0.024, "metal", IRON, cap=False)
    with m.at(0, 0, 0): roof(m, 0.36, 0.22, 0.405, 0.14, RED, over=0.05, size=0.036, sag=0.004)
    gables(m, 0.36, 0.22, 0.405, 0.135, over=0.05, mat="wood", color="#7E5B38", struts=False)
    barrel(m, 0.25, 0.2, 0.9, water=True); m.lathe([(0.02, 0), (0.027, 0.042), (0.023, 0.042), (0.022, 0.03)], 10, -0.22, 0.01, 0.2, "wood", "#A5794A", per_side=0.15)
    tuft(m, -0.31, 0.02, 0.026, True); tuft(m, 0.31, -0.2, 0.026); tuft(m, -0.14, -0.27, 0.022, True)
    return m


def farm_plot():
    R.seed(113); m = Model("farm_plot")
    for row in range(7):  # Furrows under the crops.
        z = -0.38 + row * 0.127
        ps = [(V((-0.43 + i * 0.0956, -0.02 + R.uniform(-0.002, 0.003), z + R.uniform(-0.005, 0.005))), R.uniform(0.034, 0.041)) for i in range(10)]
        for (p, a), (q, b) in zip(ps, ps[1:]): m.rod(p, q, a, "earth", rgb("#604429"), r2=b, sides=8)
    c = "#A5814F"
    def rails(a, b):
        a, b = V((a[0], 0, a[1])), V((b[0], 0, b[1])); n = max(1, round((b - a).length / 0.2))
        for i in range(n):
            p, q = a.lerp(b, i / n), a.lerp(b, (i + 1) / n)
            for y in (0.05, 0.105): m.beam(p + UP * (y + R.uniform(-0.006, 0.006)), q + UP * (y + R.uniform(-0.006, 0.006)), 0.012, color=c, deep=0.018, chamfer=0)
            if i: m.rod(p - UP * 0.14, p + UP * R.uniform(0.13, 0.15), 0.013, "wood", OAK2)
    E = 0.462
    rails((-E, -E), (E, -E)); rails((-E, -E), (-E, E)); rails((E, -E), (E, E)); rails((-E, E), (-0.12, E)); rails((0.12, E), (E, E))
    for x in (-E, E):
        for z in (-E, E): m.rod((x, -0.14, z), (x, 0.17, z), 0.016, "wood", OAK2, sides=7)
    for x in (-0.12, 0.12): m.rod((x, -0.14, E), (x, 0.2, E), 0.017, "wood", OAK, sides=7)
    with m.at(-0.112, 0, E, -0.9):  # The gate stands open.
        for y in (0.045, 0.085, 0.13): m.block((0.2, 0.016, 0.009), (0.105, y, 0), "wood", c, chamfer=0)
        for x in (0.01, 0.2): m.block((0.014, 0.115, 0.012), (x, 0.088, 0), "wood", c, chamfer=0)
        m.beam((0.012, 0.045, 0.006), (0.198, 0.13, 0.006), 0.011, color=c)
    with m.at(0.24, 0, -0.16, 0.25):  # Scarecrow.
        m.rod((0, -0.05, 0), (0, 0.27, 0), 0.009, "wood", OAK); m.rod((-0.115, 0.19, 0), (0.115, 0.185, 0), 0.007, "wood", OAK)
        m.lathe([(0.05, 0), (0.04, 0.05), (0.032, 0.11), (0.018, 0.125)], 9, 0, 0.085, 0, "cloth", "#7C5A8C", wobble=0.1)
        for s in (-1, 1):
            m.rod((s * 0.02, 0.192, 0), (s * 0.095, 0.184, 0), 0.016, "cloth", "#7C5A8C", r2=0.02); m.rod((s * 0.09, 0.184, 0), (s * 0.125, 0.18, 0), 0.007, "thatch", STRAW[2], r2=0.016)
        m.lathe([(0.012, 0), (0.028, 0.014), (0.03, 0.035), (0.016, 0.052)], 9, 0, 0.212, 0, "cloth", "#D8C08A"); m.lathe([(0.06, 0), (0.056, 0.004), (0.028, 0.012), (0.02, 0.045), (0, 0.055)], 9, 0, 0.254, 0, "thatch", "#8A6236", wobble=0.05, cap=False)
        m.block((0.02, 0.02, 0.004), (0.02, 0.13, 0.036), "cloth", "#C8453B", chamfer=0)
    m.lathe([(0.02, 0), (0.026, 0.04), (0.022, 0.04), (0.02, 0.03)], 9, 0.17, 0, 0.41, "wood", "#94683F", per_side=0.15)
    for x, z in ((-E, 0.2), (E, -0.25), (0.3, E), (-0.3, -E)): tuft(m, x, z, 0.024, True)
    return m


def communal_hall():
    R.seed(127); m = Model("communal_hall")
    w, d, h, rh = 0.8, 0.4, 0.27, 0.36
    with m.at(0, 0, -0.08):
        stone_walls(m, w + 0.02, d + 0.02, -0.14, 0.05, corner=None)
        framed_walls(m, w, d, 0.045, h, OCHRE, [("win", 0, -0.3, 0.115, 0.06, 0.075, "#8A4B3A", True), ("win", 0, 0.3, 0.115, 0.06, 0.075, "#8A4B3A", True), ("win", 2, -0.25, 0.115, 0.055, 0.07, None), ("win", 2, 0.25, 0.115, 0.055, 0.07, None)], panel=0.13)
        gables(m, w, d, h, rh, color=OCHRE, win=(0.05, 0.04, 0.055))
        roof(m, w, d, h, rh, STRAW, over=0.065, thatch=True)
        for s in (-1, 1):  # Carved beams cross over the gables.
            x = s * (w / 2 + 0.07)
            for q in (-1, 1):
                m.beam((x, h + 0.2, q * 0.085), (x, h + rh + 0.09, -q * 0.05), 0.02, color=OAK, deep=0.026, face=(1, 0, 0), chamfer=0.003)
                m.beam((x, h + rh + 0.085, -q * 0.048), (x + s * 0.004, h + rh + 0.1, -q * 0.095), 0.018, color=OAK2, chamfer=0.003)
            m.block((0.012, 0.05, 0.05), (x, h + rh - 0.03, 0), "wood", "#B5342D", axes=(V((1, 0, 0)), V((0, 1, 1)), V((0, -1, 1))), chamfer=0.003)
        chimney(m, 0.22, -0.07, h + 0.12, h + rh + 0.03, 0.07, pots=0)
    # Porch.
    with m.at(0, 0, 0.17, math.pi / 2):
        roof(m, 0.22, 0.17, 0.21, 0.15, STRAW, over=0.03, thatch=True, sag=0.003)
    with m.at(0, 0, 0.16, 0): pass
    with m.at(0, 0, 0.17, -math.pi / 2): gables(m, 0.2, 0.17, 0.21, 0.13, over=0.03, color=OCHRE, struts=False, sides=(1,))
    for s in (-1, 1):
        m.beam((s * 0.088, -0.06, 0.262), (s * 0.088, 0.215, 0.262), 0.024, color=OAK, bend=0.002); m.beam((s * 0.088, 0.205, 0.12), (s * 0.088, 0.205, 0.285), 0.02, color=OAK)
        m.beam((s * 0.088, 0.14, 0.262), (s * 0.04, 0.205, 0.262), 0.013, color=OAK2)
        with m.at(s * 0.062, 0.155, 0.268): lamp(m, 0, 0, 0, 1.0)
    m.beam((-0.1, 0.212, 0.262), (0.1, 0.212, 0.262), 0.022, color=OAK)
    door(m, 0, 0.135, 0.11, 0.175, "#7A3B2E")
    for s in (-1, 1): banner(m, s * 0.175, 0.07, 0.128, "#3E7CB1", w=0.062, h=0.16)
    flagstones(m, -0.11, 0.11, 0.17, 0.34, 0.06, STONES, y=0.012)
    bench(m, -0.25, 0.23, 0.17); bench(m, 0.25, 0.23, 0.17)
    m.block((0.2, 0.012, 0.07), (0.26, 0.09, 0.34), "wood", PALE, chamfer=0); [m.block((0.012, 0.1, 0.06), (0.26 + s * 0.075, 0.04, 0.34), "wood", OAK, chamfer=0) for s in (-1, 1)]
    for x, c in ((0.2, "#C9A35A"), (0.25, "#A5543A"), (0.31, "#C9A35A")): m.lathe([(0.011, 0), (0.012, 0.022), (0.009, 0.022), (0.008, 0.018)], 7, x, 0.096, 0.34, "wood", c)
    barrel(m, -0.4, 0.2, 1.05); barrel(m, -0.36, 0.28, 0.85); woodpile(m, -0.15, -0.33, 0.24, 4); tuft(m, 0.42, 0.18, 0.03, True); tuft(m, -0.2, 0.36, 0.026); tuft(m, 0.38, -0.32, 0.032)
    return m


def learning_hall():
    R.seed(131); m = Model("learning_hall")
    w, d, h, rh = 0.62, 0.36, 0.32, 0.26
    with m.at(0.09, 0, -0.05):
        stone_walls(m, w + 0.016, d + 0.016, -0.14, 0.07, colors=MARBLE, corner="#D6CFBE")
        wins = [("win", 0, x, 0.115, 0.05, 0.13, None) for x in (-0.03, 0.09, 0.21)] + [("win", 2, x, 0.115, 0.05, 0.13, None) for x in (-0.2, -0.07, 0.07, 0.2)] + [("win", 1, x, 0.115, 0.05, 0.13, None) for x in (-0.07, 0.07)]
        framed_walls(m, w, d, 0.065, h, CREAM, wins, panel=0.12, braces=False)
        door(m, -0.17, d / 2 + 0.006, 0.09, 0.18, "#40607C")
        gables(m, w, d, h, rh, color=CREAM, win=(0.05, 0.05, 0.07))
        roof(m, w, d, h, rh, SLATE)
        dormer(m, 0.06, h + 0.05, d * 0.25 + 0.055, SLATE, color=CREAM)
        chimney(m, 0.22, -0.1, h + 0.06, h + rh + 0.06, 0.058, pots=1)
    # Bell tower.
    with m.at(-0.3, 0, -0.02):
        stone_walls(m, 0.19, 0.19, -0.14, 0.62, colors=MARBLE, items=[("win", 0, 0, 0.12, 0.05, 0.12, None), ("win", 0, 0, 0.4, 0.045, 0.1, None), ("win", 3, 0, 0.3, 0.045, 0.1, None)], course=0.048, corner="#D9D2C2", quoin=0.05)
        for y in (0.33, 0.615): m.block((0.216, 0.018, 0.216), (0, y, 0), "stone", "#A9A294", chamfer=0.004)
        for x in (-1, 1):
            for z in (-1, 1): m.block((0.03, 0.14, 0.03), (x * 0.08, 0.69, z * 0.08), "stone", MARBLE[1], chamfer=0.004)
        for k in range(4):
            with m.at(0, 0, 0, k * math.pi / 2):
                m.beam((-0.09, 0.752, 0.085), (0.09, 0.752, 0.085), 0.022, color=OAK)
                for s in (-1, 1): m.beam((s * 0.066, 0.7, 0.083), (s * 0.02, 0.745, 0.083), 0.012, color=OAK2)
        m.lathe([(0.045, 0), (0.042, 0.006), (0.03, 0.03), (0.024, 0.055), (0.01, 0.064)], 12, 0, 0.655, 0, "metal", "#DDA83C"); m.rod((0, 0.64, 0), (0, 0.66, 0), 0.007, "metal", IRON); m.beam((-0.08, 0.726, 0), (0.08, 0.726, 0), 0.016, color=OAK)
        square_roof(m, 0.142, 0.76, 0.3, SLATE, rows=9, cols=7)
    # A reading place under a small tree.
    m.rod((0.38, -0.04, 0.25), (0.37, 0.13, 0.25), 0.014, "wood", "#6A4A30", r2=0.009)
    m.leaves([(0.37, 0.19, 0.25, 0.07), (0.33, 0.16, 0.27, 0.045), (0.41, 0.165, 0.23, 0.045)], 60, 0.026, ["#5E8F40", "#74A24C", "#4E7F3C"])
    bench(m, 0.25, 0.27, 0.15, 0.1); m.block((0.034, 0.008, 0.024), (0.24, 0.071, 0.27), "wood", "#A5342D", chamfer=0, axes=(V((1, 0, 0.4)), UP, V((-0.4, 0, 1))))
    lantern(m, -0.16, 0.25, 0.21); flagstones(m, -0.14, -0.02, 0.16, 0.36, 0.055, MARBLE, y=0.01)
    ivy(m, -0.36, 0.078, 0.44, 0.03, 9); tuft(m, 0.1, 0.17, 0.026, True); tuft(m, 0.17, 0.165, 0.024, True); tuft(m, -0.38, 0.14, 0.03)
    return m


def basic_workshop():
    R.seed(137); m = Model("basic_workshop")
    w, d, h, rh = 0.36, 0.44, 0.27, 0.22
    with m.at(-0.2, 0, -0.03):
        stone_walls(m, w + 0.016, d + 0.016, -0.14, 0.055, corner=None)
        boarded_walls(m, w, d, 0.05, h, "#94693F", [("win", 0, 0.09, 0.11, 0.07, 0.07, "#3F6A8A", True), ("win", 3, 0, 0.11, 0.06, 0.07, "#3F6A8A")])
        door(m, -0.07, d / 2 + 0.008, 0.095, 0.175, "#5E4129")
        gables(m, w, d, h, rh, mat="wood", color="#7E5B38", struts=False); roof(m, w, d, h, rh, SLATE)
        with m.at(0.03, 0.225, d / 2):  # Sign: a saw.
            m.beam((0, 0.012, 0), (0, 0.012, 0.1), 0.007, "metal", IRON); m.block((0.009, 0.05, 0.075), (0, -0.022, 0.062), "wood", "#7B5330", chamfer=0.003)
            for s in (-1, 1): m.block((0.003, 0.012, 0.05), (s * 0.006, -0.022, 0.058), "metal", "#D7DEE5", chamfer=0); m.block((0.004, 0.022, 0.012), (s * 0.006, -0.022, 0.088), "wood", "#D7A84A", chamfer=0)
    chimney(m, -0.32, -0.16, 0.36, 0.57, 0.07, pots=1)
    lean_to(m, -0.03, 0.46, -0.28, 0.22, 0.315, 0.215, SLATE, 9, 10)
    for z in (-0.24, 0.18):
        m.beam((0.42, -0.12, z), (0.42, 0.215, z), 0.025, color=OAK, bend=0.003)
        m.beam((0.42, 0.14, z), (0.42, 0.21, z * 0.72), 0.014, color=OAK2)
    m.beam((0.42, 0.212, -0.27), (0.42, 0.212, 0.21), 0.024, color=OAK)
    for i in range(6):
        for j in range(3): m.block((0.158, 0.02, 0.076), (0.05 + j * 0.16, -0.004, -0.24 + i * 0.079), "wood", "#7F5E3C", chamfer=0, by=0.18)
    # Saw bench with a water-bright blade.
    m.block((0.25, 0.014, 0.1), (0.21, 0.094, -0.02), "wood", "#B08552", chamfer=0.002)
    for x in (0.1, 0.32):
        for z in (-0.06, 0.02): m.beam((x, 0, z), (x, 0.09, z), 0.014, color=OAK)
    m.rod((0.21, 0.098, -0.023), (0.21, 0.098, -0.017), 0.056, "metal", "#C9D1DA", sides=18)
    for i in range(18):
        a = i / 18 * math.tau
        m.block((0.009, 0.009, 0.005), (0.21 + math.cos(a) * 0.056, 0.098 + math.sin(a) * 0.056, -0.02), "metal", "#B8C0CA", axes=(V((math.cos(a + 0.7), math.sin(a + 0.7), 0)), V((-math.sin(a + 0.7), math.cos(a + 0.7), 0)), V((0, 0, 1))), chamfer=0)
    m.block((0.16, 0.012, 0.03), (0.27, 0.107, 0.006), "wood", "#C79A5C", chamfer=0)
    m.block((0.045, 0.01, 0.2), (0.012, 0.13, -0.1), "wood", PALE, chamfer=0)
    for i, z in enumerate((-0.17, -0.13, -0.09, -0.05)): m.beam((0.002, 0.18, z), (0.002, 0.24, z), 0.006, color="#A5794A", chamfer=0); m.block((0.006, 0.02, 0.026 - i * 0.003), (0.004, 0.19, z), "metal", "#8C939C", chamfer=0)
    for (y, z) in ((0.022, 0.29), (0.022, 0.336), (0.062, 0.313)): log(m, (0.1, y, z), (0.4, y + 0.002, z + 0.004), 0.0215)
    planks(m, -0.13, 0.35, 5, 0.22, 0.06, 0.06); planks(m, 0.2, -0.36, 4, 0.26, 0.07)
    for i in range(16): m.block((0.012, 0.002, 0.006), (0.21 + R.gauss(0, 0.05), 0.008, 0.06 + R.gauss(0, 0.03)), "wood", "#D9B77A", axes=(V((R.gauss(0, 1), 0, R.gauss(0, 1))), UP, V((1, 0, 0.1))), chamfer=0)
    with m.at(-0.36, 0, 0.3, 0.4):  # A cart wheel in the making.
        for i in range(12):
            a = i / 12 * math.tau
            m.block((0.036, 0.014, 0.014), (math.cos(a) * 0.06, 0.07 + math.sin(a) * 0.06, 0), "wood", "#8A5E37", axes=(V((-math.sin(a), math.cos(a), 0)), V((math.cos(a), math.sin(a), 0)), V((0, 0, 1))), chamfer=0)
        for i in range(8): a = i / 8 * math.tau; m.beam((0, 0.07, 0), (math.cos(a) * 0.055, 0.07 + math.sin(a) * 0.055, 0), 0.007, color=PALE, chamfer=0)
        m.rod((0, 0.07, -0.013), (0, 0.07, 0.013), 0.014, "wood", OAK, sides=8)
    barrel(m, 0.02, 0.27, 0.8); tuft(m, -0.41, -0.2, 0.03); tuft(m, -0.41, 0.17, 0.025, True)
    return m
