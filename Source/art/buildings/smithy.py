from parts import *

SLATES = ["#4C5361", "#5A6270", "#434955", "#666C78", "#545A63", "#3E4450"]
SOOT = ["#8B857B", "#7A756D", "#9B9486", "#6D6963", "#857B6C"]


def lean_to(m, x0, x1, z0, z1, y_high, y_low, colors, rows, cols):
    """A roof that slopes down to the right."""
    def f(u, v):  # u along z, v from the low edge up to the wall
        z = z0 + (z1 - z0) * u
        return V((x1 + (x0 - x1) * v, y_low + (y_high - y_low) * v - 0.008 * math.sin(math.pi * u) - 0.01 * math.sin(math.pi * v), z))
    m.shingles(f, rows, cols, colors)
    for i in range(5):
        for j in range(4):
            m.poly([f(i / 5, j / 4) - UP * 0.004, f((i + 1) / 5, j / 4) - UP * 0.004, f((i + 1) / 5, (j + 1) / 4) - UP * 0.004, f(i / 5, (j + 1) / 4) - UP * 0.004], "wood", rgb("#4A3322"), want=V((0, -1, 0)))
    for e, s in ((0, -1), (1, 1)):
        for j in range(3):
            m.beam(f(e, j / 3) + V((0, -0.008, s * 0.003)), f(e, (j + 1) / 3) + V((0, -0.008, s * 0.003)), 0.011, color=OAK, deep=0.024, face=(0, 0, 1), chamfer=0.002)
    for i in range(6):
        m.beam(f(0.04 + i * 0.184, 0) - UP * 0.017, f(0.04 + i * 0.184, 1) - UP * 0.026, 0.013, color=DARK, chamfer=0.002)
    return f


def anvil(m, x, z, turn=0.5):
    with m.at(x, 0, z, turn):
        m.rod((0, -0.02, 0), (0, 0.062, 0), 0.036, "wood", "#6F4C30", sides=9, r2=0.033)
        m.lathe([(0.0372, 0), (0.0372, 0.007)], 9, 0, 0.042, 0, "metal", IRON, cap=False)
        m.block((0.06, 0.012, 0.036), (0, 0.068, 0), "metal", "#50555E", chamfer=0.003, taper=0.85)
        m.block((0.03, 0.02, 0.02), (0, 0.084, 0), "metal", "#50555E", chamfer=0.003)
        m.block((0.078, 0.019, 0.032), (-0.004, 0.103, 0), "metal", "#7C848F", chamfer=0.003)
        m.rod((0.033, 0.104, 0), (0.078, 0.108, 0), 0.0125, "metal", "#7C848F", r2=0.001, sides=8)
        m.beam((-0.03, 0.115, 0.004), (0.028, 0.115, -0.006), 0.007, "glow", "#FF8A2E", chamfer=0.001)
        m.beam((0.0, 0.118, 0.012), (0.006, 0.122, 0.07), 0.006, color="#A5794A", chamfer=0.001)
        m.block((0.016, 0.014, 0.03), (-0.001, 0.122, 0.008), "metal", "#5D626B", chamfer=0.002)


def smithy():
    R.seed(23)
    m = Model("smithy")
    w, d, h, roof_h, over = 0.4, 0.46, 0.28, 0.25, 0.05
    with m.at(-0.22, 0, -0.04):
        m.block((w - 0.02, h + 0.14, d - 0.02), (0, (h - 0.14) / 2, 0), "stone", "#5F5A53", chamfer=0)
        y0, H = -0.14, h + 0.14
        dx, dw, dh, wx = -0.07, 0.1, 0.18, 0.105
        holes = [(dx - dw / 2 + w / 2 - 0.004, 0, dx + dw / 2 + w / 2 + 0.004, dh - y0 - 0.006), (wx - 0.044 + w / 2, 0.09 - y0 - 0.008, wx + 0.044 + w / 2, 0.175 - y0)]
        m.masonry((-w / 2, y0, d / 2), (1, 0, 0), (0, 0, 1), w, H, SOOT[0], holes=holes, colors=SOOT, course=0.047, length=0.092)
        m.masonry((-w / 2, y0, -d / 2), (1, 0, 0), (0, 0, -1), w, H, SOOT[0], colors=SOOT, course=0.047, length=0.092)
        m.masonry((w / 2, y0, -d / 2), (0, 0, 1), (1, 0, 0), d, H, SOOT[0], colors=SOOT, course=0.047, length=0.092)
        m.masonry((-w / 2, y0, -d / 2), (0, 0, 1), (-1, 0, 0), d, H, SOOT[0], colors=SOOT, course=0.047, length=0.092)
        for sx in (-1, 1):
            for sz in (-1, 1):
                m.quoins(sx * w / 2, sz * d / 2, sx, sz, H, "#A39A89", y=y0, size=0.06)
            gable(m, sx * (w / 2 + 0.002), d, h, roof_h, sx, "wood", "#6B4A30", over)
            for q in range(-4, 5):  # Boarded gables.
                z = q * d / 9
                top = roof_h * swept(1 - abs(2 * z) / (d + 2 * over)) - 0.016
                m.block((0.008, max(0.01, top), d / 9 - 0.002), (sx * (w / 2 + 0.005), h + top / 2, z), "wood", "#75512F", chamfer=0.0015, by=0.2)
            m.beam((sx * (w / 2 + 0.004), h - 0.002, -d / 2), (sx * (w / 2 + 0.004), h - 0.002, d / 2), 0.022, color=OAK)
        window(m, wx, 0.092, d / 2 + 0.009, 0.068, 0.07, None, box=False, color="#FFB04A")
        door(m, dx, d / 2 + 0.004, dw, dh, "#5B3A22")
        pitched(m, w + 2 * over, d + 2 * over, h - 0.02, roof_h, SLATES, 13, 13, ridge="#4A4F5A")
        # Sign with an anvil, on an iron arm.
        with m.at(0.045, 0.235, d / 2):
            m.beam((0, 0.012, 0), (0, 0.012, 0.105), 0.008, "metal", IRON, chamfer=0.001)
            m.beam((0, -0.03, 0.005), (0, 0.01, 0.06), 0.005, "metal", IRON, chamfer=0)
            m.block((0.01, 0.058, 0.07), (0, -0.034, 0.066), "wood", "#7B5330", chamfer=0.003)
            for s in (-1, 1):
                m.block((0.004, 0.01, 0.034), (s * 0.006, -0.024, 0.066), "metal", "#D7A84A", chamfer=0.001)
                m.block((0.004, 0.012, 0.014), (s * 0.006, -0.035, 0.066), "metal", "#D7A84A", chamfer=0.001)
                m.block((0.004, 0.008, 0.026), (s * 0.006, -0.045, 0.066), "metal", "#D7A84A", chamfer=0.001)
    # The big stack rises over the forge room.
    chimney(m, -0.36, -0.2, -0.14, 0.69, 0.125, pots=1)
    # Open forge under a lean-to.
    floor = [(x, z) for x in range(5) for z in range(6)]
    for i, j in floor:
        m.block((0.098, 0.02, 0.092), (0.045 + i * 0.1, -0.003, -0.26 + j * 0.095), "stone", R.choice(SOOT), chamfer=0.005, jitter=0.004, by=0.2, skip=("-y",))
    f = lean_to(m, -0.02, 0.47, -0.3, 0.1, 0.335, 0.24, SLATES, 9, 8)
    for z in (-0.265, 0.068):
        m.beam((0.43, -0.12, z), (0.43, 0.238, z), 0.027, color=OAK, bend=0.003)
        for s in (-1, 1):
            if -0.3 < z + s * 0.06 < 0.1:
                m.beam((0.43, 0.16, z), (0.43, 0.232, z + s * 0.065), 0.016, color="#6B4A31")
        m.block((0.045, 0.03, 0.045), (0.43, 0.006, z), "stone", SOOT[0], chamfer=0.006)
    m.beam((0.43, 0.234, -0.29), (0.43, 0.234, 0.09), 0.026, color=OAK)
    # Hearth: stone block, glowing coals, hood.
    with m.at(0.12, 0, -0.16):
        m.block((0.17, 0.1, 0.17), (0, 0.04, 0), "stone", "#5F5A53", chamfer=0)
        for k in range(4):
            a = k * math.pi / 2
            with m.at(0, 0, 0, a):
                m.masonry((-0.09, 0, 0.09), (1, 0, 0), (0, 0, 1), 0.18, 0.092, SOOT[0], colors=SOOT, course=0.03, length=0.06, holes=[(0.05, 0.0, 0.13, 0.055)] if k == 0 else ())
                m.block((0.19, 0.016, 0.034), (0, 0.098, 0.08), "stone", "#9B9486", chamfer=0.004, jitter=0.002)
        m.block((0.078, 0.052, 0.006), (0, 0.027, 0.089), "glow", "#FF6A1C", chamfer=0)
        m.block((0.13, 0.006, 0.13), (0, 0.097, 0), "glow", "#FF6A1E", chamfer=0)
        for i in range(34):
            hot = R.random()
            m.rock(R.uniform(0.007, 0.012), R.uniform(-0.055, 0.055), 0.102 + R.uniform(0, 0.008), R.uniform(-0.055, 0.055), "glow" if hot > 0.42 else "stone", R.choice(["#FF7A22", "#FFA53A", "#F2521A"]) if hot > 0.42 else "#2A2624")
        m.lathe([(0.108, 0), (0.108, 0.012), (0.045, 0.075), (0.036, 0.16)], 4, 0, 0.178, 0, "metal", "#4B4038", phase=math.pi / 4, cap=False)
        for s in (-1, 1):
            m.beam((s * 0.072, 0.1, -0.072), (s * 0.072, 0.185, -0.072), 0.007, "metal", IRON, chamfer=0.001)
        # Bellows.
        with m.at(-0.13, 0.05, 0.0, math.pi / 2):
            for s in (0, 1):
                m.block((0.062, 0.006, 0.09), (0, 0.045 * s, 0), "wood", "#8A5E37", chamfer=0.002)
            m.block((0.056, 0.04, 0.082), (0, 0.0225, 0), "cloth", "#6B3B2A", chamfer=0.01)
    chimney(m, 0.12, -0.16, 0.27, 0.45, 0.056, pots=0)
    anvil(m, 0.225, 0.13, 0.35)
    # Bench with tools against the wall.
    m.block((0.055, 0.01, 0.17), (0.035, 0.088, 0.1), "wood", PALE, chamfer=0.002)
    for z in (0.03, 0.17):
        m.beam((0.05, 0, z), (0.05, 0.085, z), 0.012, color=OAK)
    for i, z in enumerate((0.04, 0.075, 0.11, 0.145)):
        m.beam((0.012, 0.13, z), (0.012, 0.2, z), 0.005, color="#A5794A", chamfer=0)
        m.block((0.008, 0.014, 0.024 - i * 0.003), (0.014, 0.202, z), "metal", "#7C848F", chamfer=0.002)
    m.block((0.012, 0.012, 0.045), (0.035, 0.099, 0.08), "metal", "#7C848F", chamfer=0.002)
    barrel(m, 0.375, 0.165, 1.0, water=True)
    # Grindstone.
    with m.at(0.33, 0, 0.32, -0.35):
        for s in (-1, 1):
            m.beam((-0.035, -0.01, s * 0.018), (0, 0.075, s * 0.018), 0.009, color=OAK)
            m.beam((0.035, -0.01, s * 0.018), (0, 0.075, s * 0.018), 0.009, color=OAK)
        m.rod((0, 0.07, -0.011), (0, 0.07, 0.011), 0.046, "stone", "#A9A08E", sides=16)
        m.rod((0, 0.07, -0.03), (0, 0.07, 0.036), 0.005, "metal", IRON)
        m.beam((0, 0.07, 0.034), (0.02, 0.05, 0.034), 0.005, "metal", IRON, chamfer=0)
    # Blades on a rack, shields, coal.
    with m.at(0.1, 0, 0.33):
        for s in (-1, 1):
            m.beam((s * 0.1, -0.02, 0), (s * 0.1, 0.13, 0), 0.013, color=OAK)
        for y in (0.05, 0.12):
            m.beam((-0.108, y, 0), (0.108, y, 0), 0.01, color="#7C5932")
        for i in range(4):
            x = -0.068 + i * 0.045
            m.block((0.011, 0.105, 0.0035), (x, 0.062, 0.011), "metal", "#C9D1DA", chamfer=0.0012, taper=0.7, by=0.05)
            m.block((0.03, 0.006, 0.007), (x, 0.117, 0.011), "metal", "#D7A84A", chamfer=0.001)
            m.block((0.006, 0.026, 0.006), (x, 0.131, 0.011), "wood", "#5A3322", chamfer=0.001)
    for i in range(42):
        a, r = R.uniform(0, 6.28), 0.062 * R.random() ** 0.6
        m.rock(R.uniform(0.01, 0.018), -0.08 + math.cos(a) * r * 1.1, 0.034 * (1 - r / 0.066) + 0.006, 0.31 + math.sin(a) * r, "stone", R.choice(["#2B2A2C", "#38363A", "#211F20"]), rough=0.3)
    crate(m, -0.36, 0.27, 0.075, turn=0.2); crate(m, -0.28, 0.3, 0.055, turn=-0.3)
    with m.at(-0.19, 0, 0.0):
        pass
    tuft(m, -0.43, 0.2, 0.026)
    return m
