"""Walls stand as a post or tower; the arms reach out (towards +x) to whichever neighbours they join."""
from builds import *


def _stake(m, x, z, h, r=0.041):
    c = R.choice(["#8A6038", "#7B5431", "#96693F", "#85603C"])
    r *= R.uniform(0.92, 1.06)
    lean = R.uniform(-0.006, 0.006)
    m.rod((x, -0.14, z), (x + lean, h, z + lean * 0.5), r * 1.05, "wood", c, sides=8, r2=r * 0.94)
    m.rod((x + lean, h, z + lean * 0.5), (x + lean * 1.2, h + 0.085, z), r * 0.95, "wood", "#C99C5E", sides=8, r2=0.003)


def _rope(m, x, y, z, r=0.047):
    for i in range(3): m.lathe([(r, 0), (r + 0.003, 0.004), (r, 0.008)], 9, x, y + i * 0.009, z, "cloth", "#C2A673", cap=False)


def palisade():
    R.seed(181); m = Model("palisade")
    for x, z, h in ((-0.078, 0, 0.43), (0, -0.004, 0.5), (0.078, 0, 0.44), (-0.042, 0.066, 0.4), (0.042, 0.066, 0.41), (-0.04, -0.066, 0.4), (0.04, -0.066, 0.39)): _stake(m, x, z, h)
    for y in (0.13, 0.31):
        m.lathe([(0.128, 0), (0.132, 0.006), (0.132, 0.02), (0.127, 0.026)], 10, 0, y, 0, "metal", "#4A3B30", cap=False)
    for i in range(5): m.rock(0.03, math.cos(i * 1.3) * 0.13, 0.0, math.sin(i * 1.3) * 0.12, "stone", R.choice(STONES), squash=0.7)
    tuft(m, 0.1, 0.14, 0.022); return m


def arm_palisade():
    R.seed(191); m = Model("arm_palisade")
    for i, x in enumerate((0.125, 0.205, 0.285, 0.365, 0.445)): _stake(m, x, 0, 0.4 + (i % 2) * 0.03 + R.uniform(-0.01, 0.01)); _rope(m, x, 0.292, 0) if i % 2 else None
    for y in (0.15, 0.31):
        m.beam((0.06, y, 0.047), (0.5, y + 0.004, 0.047), 0.02, color=OAK, deep=0.028, bend=0.002, face=(0, 0, 1)); m.beam((0.06, y, -0.047), (0.5, y + 0.004, -0.047), 0.02, color=OAK, deep=0.028, bend=0.002, face=(0, 0, 1))
        for x in (0.125, 0.285, 0.445):
            for s in (-1, 1): m.block((0.009, 0.009, 0.006), (x, y, s * 0.059), "metal", IRON, chamfer=0)
    m.beam((0.29, -0.05, -0.16), (0.29, 0.27, -0.045), 0.018, color=OAK2)
    for i in range(4): m.rock(0.024, 0.14 + i * 0.1, 0.0, 0.056 * (-1) ** i, "stone", R.choice(STONES), squash=0.6)
    tuft(m, 0.34, 0.07, 0.02); return m


def _drum(m, r, h, x=0, z=0, count=8):
    round_wall(m, r, -0.14, h, STONES, x=x, z=z, batter=0.022, course=0.056, length=0.1, slits=[(t, h * 0.52, 0.014, 0.07) for t in (0, math.pi)])
    ring(m, r + 0.013, h * 0.42, 0.02, MARBLE, x=x, z=z, count=11, deep=0.03); ring(m, r + 0.03, h - 0.026, 0.04, MARBLE, x=x, z=z, count=11, deep=0.06)
    for i in range(11): t = i / 11 * math.tau; o = V((math.sin(t), 0, math.cos(t))); m.block((0.024, 0.034, 0.03), V((x, h - 0.042, z)) + o * (r + 0.01), "stone", R.choice(STONES), axes=(V((o.z, 0, -o.x)), UP, o), chamfer=0)
    m.lathe([(r + 0.0, 0), (0, 0.001)], 12, x, h + 0.012, z, "stone", "#8B8478", cap=False)
    merlons(m, r + 0.012, h + 0.012, count, 0.074, 0.07, MARBLE, x=x, z=z)


def stone_wall():
    R.seed(193); m = Model("stone_wall"); _drum(m, 0.15, 0.56)
    m.rod((0, 0.57, 0), (0, 0.7, 0), 0.005, "metal", IRON); tuft(m, 0.12, 0.13, 0.026); ivy(m, -0.05, 0.165, 0.3, 0.04, 7); return m


def arm_stone_wall():
    R.seed(197); m = Model("arm_stone_wall")
    m.block((0.42, 0.56, 0.15), (0.29, 0.14, 0), "stone", "#6E675C", chamfer=0)
    for s in (-1, 1):
        o = (0.08, -0.14, 0.085) if s > 0 else (0.5, -0.14, -0.085)
        m.masonry(o, (s, 0, 0), (0, 0, s), 0.42, 0.55, STONES[0], colors=STONES, course=0.055, length=0.1)
        for i in range(4): m.block((0.102, 0.19, 0.03), (0.133 + i * 0.105, -0.045, s * 0.098), "stone", R.choice(["#8B8478", "#7E776B", "#968E80"]), chamfer=0, jitter=0.003, taper=0.96)
        for i in range(4): m.block((0.102, 0.026, 0.036), (0.133 + i * 0.105, 0.412, s * 0.088), "stone", R.choice(MARBLE), chamfer=0, jitter=0.0015)
        for x in (0.215, 0.33, 0.445): m.block((0.07, 0.07, 0.03), (x, 0.455, s * 0.086), "stone", R.choice(MARBLE), chamfer=0.004, jitter=0.0015); m.block((0.078, 0.012, 0.038), (x, 0.494, s * 0.086), "stone", MARBLE[1], chamfer=0)
    for i in range(5): m.block((0.083, 0.02, 0.14), (0.122 + i * 0.084, 0.416, 0), "stone", R.choice(STONES), chamfer=0, jitter=0.0015, by=0.14)
    tuft(m, 0.28, 0.12, 0.024); tuft(m, 0.42, -0.12, 0.022, True); return m


def gate():
    R.seed(199); m = Model("gate")
    for x in (-0.335, 0.335): _drum(m, 0.148, 0.72, x=x)
    r, sp, D = 0.19, 0.24, 0.26
    for s in (0, math.pi):
        with m.at(0, 0, 0, s):
            z = D / 2
            m.block((0.56, 0.2, 0.012), (0, 0.55, z - 0.012), "stone", "#6E675C", chamfer=0)
            m.masonry((-0.28, 0.44, z), (1, 0, 0), (0, 0, 1), 0.56, 0.2, STONES[0], colors=STONES, course=0.05, length=0.09)
            for q in (-1, 1):
                m.block((0.05, 0.62, 0.02), (q * 0.226, 0.13, z - 0.006), "stone", "#7E776B", chamfer=0)
                for i in range(5): m.block((0.048 if i % 2 else 0.06, 0.074, 0.05), (q * (r + 0.02), -0.1 + i * 0.077 + 0.0, z - 0.008), "stone", R.choice(MARBLE), chamfer=0.004, jitter=0.0015)
            n = 11
            for i in range(n):  # Voussoirs of the great arch.
                a = math.pi * (i + 0.5) / n; o = V((math.cos(a), math.sin(a) * 1.05, 0)).normalized()
                m.block((math.pi * (r + 0.03) / n - 0.002, 0.066 if i == n // 2 else 0.052, 0.058), V((math.cos(a) * (r + 0.026), sp + math.sin(a) * (r + 0.026) * 1.05, z - 0.006)), "stone", R.choice(MARBLE), axes=(V((-o.y, o.x, 0)), o, V((0, 0, 1))), chamfer=0.004, jitter=0.0012)
            for i in range(n):  # Fill between arch and wall.
                a = math.pi * (i + 0.5) / n; x = math.cos(a) * (r + 0.055); y = sp + math.sin(a) * (r + 0.055) * 1.05
                if y < 0.45 and abs(x) < 0.27: m.block((0.06, 0.45 - y + 0.03, 0.012), (x * 1.04, (y + 0.45) / 2 + 0.01, z - 0.016), "stone", R.choice(STONES), chamfer=0, jitter=0.002)
            for i in range(6): m.block((0.09, 0.028, 0.05), (-0.23 + i * 0.092, 0.645, z - 0.004), "stone", R.choice(MARBLE), chamfer=0, jitter=0.0015)
            crenels(m, -0.21, 0.21, 0.66, z - 0.006, 4, 0.075, MARBLE)
            m.block((0.075, 0.085, 0.008), (0, 0.55, z + 0.012), "metal", "#A8322D", chamfer=0.002); m.block((0.012, 0.085, 0.004), (0, 0.55, z + 0.018), "metal", "#E0AE45", chamfer=0); m.block((0.075, 0.014, 0.004), (0, 0.56, z + 0.018), "metal", "#E0AE45", chamfer=0)
            for q in (-1, 1): banner(m, q * 0.335, 0.36, 0.172, "#A8322D", w=0.07, h=0.2); lamp(m, q * 0.21, 0.2, z + 0.03, 1.2); m.beam((q * 0.21, 0.235, z), (q * 0.21, 0.235, z + 0.036), 0.007, "metal", IRON, chamfer=0)
    # Vault, walkway, portcullis and the open wings.
    n = 10
    for i in range(n):
        a, b = math.pi * i / n, math.pi * (i + 1) / n
        p = lambda t, z: V((math.cos(t) * r, sp + math.sin(t) * r * 1.05, z))
        m.poly([p(a, -D / 2), p(b, -D / 2), p(b, D / 2), p(a, D / 2)], "stone", vary("#7E776B", 0.1), want=V((-math.cos((a + b) / 2), -math.sin((a + b) / 2), 0)))
    for q in (-1, 1): m.poly([V((q * r, y, z)) for y, z in ((-0.14, -D / 2), (sp, -D / 2), (sp, D / 2), (-0.14, D / 2))], "stone", rgb("#7E776B"), want=V((-q, 0, 0)))
    for i in range(6): m.block((0.09, 0.016, D - 0.03), (-0.23 + i * 0.092, 0.652, 0), "stone", R.choice(STONES), chamfer=0, jitter=0.001)
    for i in range(7):
        x = -0.156 + i * 0.052; top = sp + math.sqrt(max(0, 1 - (x / r) ** 2)) * r * 1.05
        m.block((0.01, top - 0.262, 0.01), (x, (top + 0.262) / 2, 0.02), "metal", IRON, chamfer=0); m.rod((x, 0.262, 0.02), (x, 0.236, 0.02), 0.007, "metal", IRON, r2=0.0005, sides=4)
    for y in (0.29, 0.35, 0.4): q = r * math.sqrt(max(0, 1 - ((y - sp) / (r * 1.05)) ** 2)); m.block((2 * q, 0.01, 0.012), (0, y, 0.02), "metal", IRON, chamfer=0)
    for q in (-1, 1):
        with m.at(q * 0.182, 0, 0.1, q * 1.25):
            for i in range(5):
                L = 0.034; x = -q * (0.018 + i * L); m.block((L - 0.0015, 0.36 - 0.028 * (4 - i) * 0.6, 0.016), (x, 0.17 - 0.028 * (4 - i) * 0.3, 0), "wood", "#6B4A2E", chamfer=0, by=0.16)
            for y in (0.06, 0.26): m.block((0.165, 0.012, 0.022), (-q * 0.086, y, 0), "metal", IRON, chamfer=0)
    for i in range(3):
        for j in range(5): m.block((0.12, 0.03, 0.078), (-0.125 + i * 0.125, -0.008, -0.17 + j * 0.083), "stone", R.choice(STONES), chamfer=0, jitter=0.002, skip=("-y",), by=0.15)
    return m
