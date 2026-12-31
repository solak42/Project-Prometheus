"""The tower over the labyrinth: old dark stone, five lit runes for its five floors, and claws around a floating crystal (which the game adds)."""
from builds import *

NIGHT = ["#554C6B", "#4A425F", "#615879", "#3F3852", "#6A6180", "#514A60"]
PALE = ["#8A80A0", "#7C7292", "#968CAB"]
PORTAL, RUNE = "#B565FF", "#D9A0FF"


def _rune(m, x, y, z, s, kind):
    """A sign of light cut into the stone; the wall looks to the front."""
    lines = [
        [((0, -1), (0, 1)), ((0, 1), (0.6, 0.4)), ((0, 0.2), (0.6, -0.4))],
        [((-0.5, -1), (0, 1)), ((0, 1), (0.5, -1)), ((-0.3, -0.2), (0.3, -0.2))],
        [((-0.5, -1), (-0.5, 1)), ((0.5, -1), (0.5, 1)), ((-0.5, 0.5), (0.5, -0.5))],
        [((0, -1), (0, 1)), ((0, 0), (0.6, 0.8)), ((0, 0), (-0.6, 0.8))],
        [((0, -1), (0.55, 0)), ((0.55, 0), (0, 1)), ((0, 1), (-0.55, 0)), ((-0.55, 0), (0, -1))],
    ][kind]
    for (ax, ay), (bx, by) in lines:
        d = V((bx - ax, by - ay, 0)) * s
        u = d.normalized()
        m.block((d.length + 0.008, 0.0115, 0.008), (x + (ax + bx) / 2 * s, y + (ay + by) / 2 * s, z), "glow", RUNE, axes=(u, V((-u.y, u.x, 0)), V((0, 0, 1))), chamfer=0, by=0.03, skip=("-z",))


def labyrinth():
    R.seed(77)
    m = Model("labyrinth")
    y0 = -0.16
    # A broad foot of three worn steps.
    for r, a, b, n in ((0.5, y0, 0.03, 22), (0.445, 0.02, 0.075, 20), (0.395, 0.065, 0.12, 18)):
        m.lathe([(r - 0.03, a), (r - 0.03, b - 0.004)], 18, 0, 0, 0, "stone", "#4A4358")
        rows = 3 if a == y0 else 1
        for i in range(rows): ring(m, r, a + (b - a) * i / rows, (b - a) / rows - 0.003, NIGHT, count=n, deep=0.075)
    # The tower, in two parts with a belt of pale stone between them.
    r0, r1, r2 = 0.3, 0.235, 0.2
    round_wall(m, r1, 0.1, 0.72, NIGHT, batter=r0 - r1, course=0.05, length=0.1, deep=0.018, base=-1, slits=[(math.pi, 0.4, 0.024, 0.11), (2.2, 0.26, 0.024, 0.1), (-2.2, 0.26, 0.024, 0.1)])
    ring(m, 0.262, 0.7, 0.03, PALE, count=16, deep=0.06)
    ring(m, 0.244, 0.73, 0.022, NIGHT, count=16, deep=0.05)
    round_wall(m, r2, 0.75, 1.16, NIGHT, batter=0.018, course=0.047, length=0.09, deep=0.016, base=-1)
    # Five runes above the gate side, one for every floor.
    for i in range(5):
        with m.at(0, 0, 0, (i - 2) * 0.62):
            m.block((0.1, 0.165, 0.02), (0, 0.945, 0.218), "stone", PALE[i % 3], chamfer=0.006, jitter=0.002)
            m.block((0.074, 0.138, 0.004), (0, 0.945, 0.2275), "stone", "#2A2438", chamfer=0, by=0.03)
            _rune(m, 0, 0.945, 0.231, 0.046, i)
    # Buttresses that end in thorns of stone.
    for k in range(6):
        with m.at(0, 0, 0, (k + 0.5) * math.tau / 6):
            for j, (y, h, z, w) in enumerate(((0.1, 0.17, 0.325, 0.085), (0.27, 0.15, 0.305, 0.076), (0.42, 0.13, 0.285, 0.068))):
                m.block((w, h - 0.004, 0.12), (0, y + h / 2, z), "stone", NIGHT[(j + k) % 6], chamfer=0.009, jitter=0.004, taper=0.94)
            m.block((0.08, 0.02, 0.13), (0, 0.56, 0.29), "stone", PALE[k % 3], chamfer=0.005, jitter=0.002)
            m.rod((0, 0.565, 0.31), (0, 0.65, 0.345), 0.031, "stone", NIGHT[k % 6], 5, 0.02)
            m.rod((0, 0.645, 0.343), (0, 0.76, 0.35), 0.0205, "stone", NIGHT[(k + 2) % 6], 5, 0.001)
    # The gate: a deep arch with the way down glowing behind it.
    w, side, zf = 0.17, 0.27, 0.395
    floor = 0.118
    for s in (-1, 1):
        for i in range(5):
            hh = side / 5
            m.block((0.066 if i % 2 else 0.076, hh - 0.003, 0.16), (s * (w / 2 + 0.035), floor + hh * (i + 0.5), zf - 0.07), "stone", R.choice(PALE if i % 2 else NIGHT), chamfer=0.006, jitter=0.003)
        m.block((0.1, 0.022, 0.18), (s * (w / 2 + 0.036), floor + side + 0.009, zf - 0.066), "stone", PALE[0], chamfer=0.005)
        m.rod((s * (w / 2 + 0.05), floor + side + 0.02, zf - 0.03), (s * (w / 2 + 0.068), floor + side + 0.2, zf - 0.02), 0.022, "stone", NIGHT[1], 5, 0.001)
    top = floor + side + 0.02
    n = 9
    for i in range(n):
        t = math.pi * (i + 0.5) / n
        o = V((math.cos(t), math.sin(t) * 1.08, 0)).normalized()
        q = w / 2 + 0.03
        m.block((math.pi * q / n * 1.12, 0.058 if i != n // 2 else 0.085, 0.15 if i != n // 2 else 0.17), V((0, top - 0.012, zf - 0.07)) + o * (q + (0.012 if i == n // 2 else 0)), "stone", PALE[1] if i % 2 else NIGHT[2], axes=(V((-o.y, o.x, 0)), o, V((0, 0, 1))), chamfer=0.005, jitter=0.002)
    # The light itself: brighter towards the middle.
    for g, (k, c) in enumerate(((1.0, "#5B2A96"), (0.74, "#8A45D8"), (0.46, PORTAL), (0.2, "#F0D2FF"))):
        z = zf - 0.085 + g * 0.004
        hw, hs = w / 2 * k, (side + 0.01) * (0.5 + k / 2)
        mid = floor + 0.17
        pts = [(-hw, mid - 0.17 * k, z), (hw, mid - 0.17 * k, z)] + [(math.cos(t) * hw, mid + (top - 0.012 - mid) * k + math.sin(t) * hw * 1.02, z) for t in [math.pi * i / 8 for i in range(9)]]
        m.poly([V(p) for p in pts], "glow", [c for c in vary(c, 0)], want=V((0, 0, 1)))
    for i in range(3):
        m.block((0.27 - i * 0.03, 0.034, 0.075), (0, 0.02 + i * 0.038, zf + 0.115 - i * 0.042), "stone", PALE[i], chamfer=0.006, jitter=0.003)
    for s in (-1, 1):  # Braziers with violet fire.
        x, z = s * 0.2, 0.43
        m.rod((x, 0.0, z), (x, 0.15, z), 0.013, "metal", "#2C2933", 6, 0.009)
        m.lathe([(0.01, 0), (0.034, 0.022), (0.036, 0.034), (0.026, 0.03)], 8, x, 0.146, z, "metal", "#38343F")
        m.lathe([(0.026, 0), (0.021, 0.026), (0.008, 0.055), (0.0, 0.075)], 6, x, 0.172, z, "glow", "#C98BFF", wobble=0.14, cap=False)
    # The crown: claws that lean in around the crystal.
    ring(m, 0.232, 1.15, 0.032, PALE, count=14, deep=0.07)
    ring(m, 0.252, 1.18, 0.034, NIGHT, count=14, deep=0.08)
    m.lathe([(0.2, 1.17), (0.2, 1.2), (0.0, 1.196)], 14, 0, 0, 0, "stone", "#3A3448", cap=False)
    m.lathe([(0.12, 1.199), (0.09, 1.206), (0.0, 1.208)], 12, 0, 0, 0, "glow", PORTAL, cap=False)
    for k in range(6):
        with m.at(0, 0, 0, k * math.tau / 6):
            path = [(1.2, 0.222, 0.04), (1.32, 0.268, 0.036), (1.45, 0.282, 0.03), (1.57, 0.262, 0.022), (1.68, 0.212, 0.002)]
            last = 5 if k != 4 else 3  # One of them broke off long ago.
            for (a, za, ra), (b, zb, rb) in list(zip(path, path[1:]))[:last - 1]:
                m.rod((0, a - 0.004, za), (0, b + 0.004, zb), ra, "stone", NIGHT[(k + int(a * 9)) % 6], 5, rb)
            m.rod((0, 1.313, 0.268), (0, 1.33, 0.272), 0.041, "metal", "#8C6BB8", 6, 0.04)
    # Fallen stones around the foot.
    for i in range(9):
        t = 0.75 + i * 0.6 + R.uniform(-0.1, 0.1)
        if t > math.tau - 0.6: break
        q = R.uniform(0.5, 0.56)
        k, a = R.uniform(0.04, 0.075), R.uniform(0, 3)
        m.block((k, k * 0.62, k * 0.75), (math.sin(t) * q, k * 0.18, math.cos(t) * q), "stone", R.choice(NIGHT), axes=(V((math.cos(a), 0.12, math.sin(a))), UP, V((-math.sin(a), 0, math.cos(a)))), jitter=0.005)
    return m
