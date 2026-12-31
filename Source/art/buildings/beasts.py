"""Animals and monsters. Feet at y = 0, looking to +z. The game bends them at the joints listed in `detailedBeasts.ts`;
the third number of `_SURF` says how strongly a point follows its joint, so skin stretches instead of breaking."""
from people import Person as _Person, V, UP, R, rgb, vary, math
import kit

BODY, LEG_FL, LEG_FR, LEG_BL, LEG_BR, TAIL, NECK, WING_L, WING_R, HEAD, JAW, SPIN, WAVE = range(13)
ARM_L, ARM_R = LEG_BL, LEG_BR  # Those on two legs
OWN, GLOW = 0, 4


class _Beast(_Person):
    def __init__(self, name):
        super().__init__(name)
        self.pull, self.pulls, self.held = None, [], False

    def drop_hidden(self, *a):
        """Nothing is hidden for good on something that bends."""

    def poly(self, pts, *a, **k):
        super().poly(pts, *a, **k)
        self.pulls += [2.0 if self.held else min(1.0, max(0.0, self.pull(p))) if self.pull else 1.0 for p in self.v[len(self.pulls):]]

    def part(self, limb, pull=None, slot=OWN):
        self.slot, self.limb, self.pull, self.held = slot, limb, pull, False
        return self

    def tube(self, rings, mat, color, sides=12, ends=(True, True), power=2.0, flat=None):
        """A skin along rings (x, y, z, half width, half height). `color` may be a function of (point, outward direction)."""
        c = [V(r[:3]) for r in rings]
        grid = []
        for k, r in enumerate(rings):
            d = (c[min(k + 1, len(c) - 1)] - c[max(k - 1, 0)]).normalized()
            s = (V((1, 0, 0)) - d * d.x).normalized() if abs(d.x) < 0.96 else UP.cross(d).normalized(); n = s.cross(d) if s.cross(d).y >= 0 or abs(d.y) > 0.9 else -s.cross(d)
            if k and n.dot(turned) < 0: n = -n
            turned = n
            row = []
            for i in range(sides):
                t = i / sides * math.tau; a, b = math.sin(t), math.cos(t)
                a, b = (math.copysign(abs(q) ** (2 / power), q) for q in (a, b))
                row.append(c[k] + s * a * r[3] + n * b * r[4])
            grid.append(row)
        tone = color if callable(color) else (lambda p, n: rgb(color))
        key = lambda p: (round(p.x, 6), round(p.y, 6), round(p.z, 6))
        table = {key(p): tone(p, (p - c[k]).normalized()) for k, row in enumerate(grid) for p in row}
        soft = lambda p: table[key(p)]  # Colours flow from corner to corner.
        for k, (lo, hi) in enumerate(zip(grid, grid[1:])):
            mid = (c[k] + c[k + 1]) / 2
            for i in range(sides):
                j = (i + 1) % sides; pts = [lo[i], lo[j], hi[j], hi[i]]; at = sum(pts, V((0, 0, 0))) / 4
                self.poly(pts, mat, soft, want=at - mid)
        for e, r, o in ((ends[0], 0, 1), (ends[1], -1, -2)):
            if e: self.poly(grid[r], mat, tone(c[r], (c[r] - c[o]).normalized()), want=c[r] - c[o])

    def finish(self, *a, **k):
        ob = super().finish()
        return ob


def _mix(a, b, k):
    k = min(1, max(0, k)); return [x + (y - x) * k for x, y in zip(rgb(a) if isinstance(a, str) else a, rgb(b) if isinstance(b, str) else b)]


def _hex(c):
    return '#%02X%02X%02X' % tuple(round(255 * min(1, max(0, 12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055))) for x in c)


def _ramp(a, b, axis):
    """0 at a, 1 at b, along the line between them."""
    a, b = V(a), V(b); d = b - a; L = d.length_squared
    def f(p):
        k = min(1, max(0, (p - a).dot(d) / L)); return k * k * (3 - 2 * k)
    return f


def _eye(m, x, y, z, r, white, dark):
    m.ball(x, y, z, r, r * 0.95, r * 1.25, "skin", dark, 7, 4)
    m.ball(x * 1.045, y + r * 0.35, z + r * 0.5, r * 0.3, r * 0.3, r * 0.3, "skin", white, 5, 2)


def beast_deer():
    kit.R.seed(4); m = _Beast("beast_deer")
    coat, back, pale, dark = "#A0683C", "#6E4527", "#E6D3B2", "#3A2A20"
    def fur(p, n):
        c = _mix(coat, back, n.y * 1.3 - 0.35)
        c = _mix(c, pale, (-n.y - 0.45) * 1.5)
        if p.z < -0.42: c = _mix(c, pale, (-0.42 - p.z) * 14 * (0.7 if p.y > 0.6 else 0.3))
        return [x * R.uniform(0.95, 1.05) for x in c]
    m.part(BODY)
    m.tube([(0, 0.80, -0.515, 0.03, 0.05), (0, 0.79, -0.49, 0.095, 0.12), (0, 0.775, -0.42, 0.145, 0.175), (0, 0.765, -0.32, 0.165, 0.185), (0, 0.745, -0.18, 0.16, 0.175), (0, 0.725, -0.02, 0.165, 0.185), (0, 0.72, 0.12, 0.168, 0.205), (0, 0.735, 0.24, 0.155, 0.215), (0, 0.765, 0.33, 0.12, 0.18), (0, 0.80, 0.40, 0.07, 0.1)], "fur", fur, 18)
    # Neck: stretches from the shoulders, thick with a winter mane.
    pull = _ramp((0, 0.74, 0.24), (0, 0.98, 0.40), None)
    m.part(NECK, pull)
    def ruff(p, n): return _mix(_mix(_mix("#80522F", back, n.y), "#8A5C36", (p.y - 0.95) * 4), coat, (0.86 - p.y - n.z * 0.05) * 7)
    m.tube([(0, 0.72, 0.18, 0.12, 0.17), (0, 0.80, 0.29, 0.118, 0.165), (0, 0.90, 0.365, 0.098, 0.135), (0, 1.0, 0.425, 0.08, 0.105), (0, 1.10, 0.475, 0.068, 0.086), (0, 1.17, 0.51, 0.06, 0.072)], "fur", ruff, 12)
    m.part(HEAD)
    def face(p, n):
        c = _mix(coat, back, n.y * 0.9); c = _mix(c, pale, (-n.y - 0.2) * 1.5)
        return _mix(c, "#4A3324", (p.z - 0.70) * 5)
    m.tube([(0, 1.185, 0.455, 0.035, 0.04), (0, 1.185, 0.49, 0.066, 0.07), (0, 1.175, 0.545, 0.071, 0.077), (0, 1.15, 0.61, 0.058, 0.064), (0, 1.115, 0.69, 0.04, 0.046), (0, 1.088, 0.755, 0.036, 0.038), (0, 1.075, 0.79, 0.026, 0.027)], "fur", face, 12)
    m.ball(0, 1.086, 0.792, 0.022, 0.015, 0.013, "skin", "#1E1614", 8, 4)
    for s in (-1, 1):
        _eye(m, s * 0.063, 1.182, 0.585, 0.0145, "#F2EEE6", "#17100D")
        m.ball(s * 0.0115, 1.088, 0.803, 0.0045, 0.004, 0.003, "skin", "#080606", 5, 2)
        # Ears: a leaf shape, pale inside.
        a, tip = V((s * 0.045, 1.222, 0.478)), V((s * 0.18, 1.262, 0.415)); u = (tip - a).normalized(); n = V((s * 0.3, 0.15, 0.95)); n = (n - u * n.dot(u)).normalized(); w = u.cross(n).normalized()
        edge = [(0.0, 0.012), (0.2, 0.028), (0.5, 0.034), (0.78, 0.02), (1.0, 0.0)]
        for (f0, w0), (f1, w1) in zip(edge, edge[1:]):
            c0, c1 = a.lerp(tip, f0), a.lerp(tip, f1)
            for e in (-1, 1):
                for q, col in ((1, _mix("#C9A17C", coat, 0.25)), (-1, coat)): m.poly([c0 - n * (w0 * 0.45 + 0.004 * (q < 0)), c0 + w * w0 * e, c1 + w * w1 * e, c1 - n * (w1 * 0.45 + 0.004 * (q < 0))] if w1 else [c0 - n * w0 * 0.45, c0 + w * w0 * e, c1], "fur", vary(col, 0.04), want=n * q)
    def shank(p, n): return _mix(_mix(coat, "#7A4F2D", (0.5 - p.y) * 2.2), dark, (0.13 - p.y) * 7)
    for s, front, back_ in ((1, LEG_FL, LEG_BL), (-1, LEG_FR, LEG_BR)):
        x = s * 0.088
        m.part(front, lambda p: (0.78 - p.y) / 0.16)
        m.tube([(x * 0.95, 0.80, 0.25, 0.045, 0.075), (x, 0.70, 0.245, 0.058, 0.088), (x, 0.60, 0.235, 0.052, 0.07), (x, 0.50, 0.24, 0.04, 0.048), (x, 0.40, 0.25, 0.031, 0.034), (x, 0.36, 0.254, 0.031, 0.034), (x, 0.32, 0.252, 0.024, 0.026), (x, 0.20, 0.248, 0.0195, 0.022), (x, 0.115, 0.248, 0.024, 0.026), (x, 0.075, 0.262, 0.021, 0.024), (x, 0.05, 0.27, 0.024, 0.028)], "fur", shank, 8)
        m.tube([(x, 0.055, 0.270, 0.025, 0.029), (x, 0.0, 0.284, 0.031, 0.040)], "leather", "#241A16", 8, power=2.4)
        m.part(back_, lambda p: (0.84 - p.y) / 0.2)
        m.tube([(x * 0.9, 0.86, -0.36, 0.045, 0.09), (x, 0.76, -0.35, 0.074, 0.13), (x * 1.03, 0.65, -0.325, 0.07, 0.115), (x * 1.03, 0.55, -0.32, 0.053, 0.08), (x, 0.46, -0.365, 0.036, 0.048), (x, 0.385, -0.418, 0.028, 0.036), (x, 0.34, -0.428, 0.026, 0.032), (x, 0.22, -0.415, 0.021, 0.024), (x, 0.115, -0.405, 0.025, 0.027), (x, 0.075, -0.39, 0.022, 0.025), (x, 0.05, -0.383, 0.025, 0.029)], "fur", shank, 8)
        m.tube([(x, 0.055, -0.383, 0.026, 0.030), (x, 0.0, -0.369, 0.032, 0.041)], "leather", "#241A16", 8, power=2.4)
    m.part(TAIL, _ramp((0, 0.84, -0.48), (0, 0.70, -0.58), None))
    m.tube([(0, 0.85, -0.475, 0.03, 0.028), (0, 0.80, -0.53, 0.035, 0.026), (0, 0.73, -0.555, 0.03, 0.02), (0, 0.66, -0.555, 0.006, 0.005)], "fur", lambda p, n: _mix(pale, coat, n.y * 1.5 - n.z), 8)
    return m


def beast_antlers():
    kit.R.seed(6); m = _Beast("beast_antlers"); m.part(HEAD)
    def bone(p0, p1, r0, r1):
        c = _mix("#6E5538", "#D8C49A", (V(p1).y - 1.3) * 1.7); m.rod(p0, p1, r0, "wood", c, 6, r1)
    for s in (-1, 1):
        q = lambda x, y, z: V((s * x, y, z))
        beam = [q(0.032, 1.235, 0.485), q(0.05, 1.30, 0.455), q(0.12, 1.40, 0.40), q(0.20, 1.51, 0.375), q(0.245, 1.63, 0.405), q(0.24, 1.74, 0.45)]
        r = [0.017, 0.016, 0.0145, 0.013, 0.011, 0.002]
        m.ball(s * 0.032, 1.238, 0.485, 0.023, 0.012, 0.023, "wood", "#5E4830", 8, 3)
        for a, b, x, y in zip(beam, beam[1:], r, r[1:]): bone(a, b, x, y)
        for a, mid, tip in ((beam[1], q(0.075, 1.31, 0.54), q(0.085, 1.385, 0.60)), (beam[2], q(0.15, 1.42, 0.49), q(0.165, 1.50, 0.545)), (beam[3], q(0.27, 1.54, 0.43), q(0.30, 1.63, 0.475)), (beam[4], q(0.285, 1.70, 0.36), q(0.30, 1.77, 0.345)), (beam[4], q(0.215, 1.70, 0.36), q(0.20, 1.76, 0.33))):
            bone(a, mid, 0.0115, 0.0095); bone(mid, tip, 0.0095, 0.0015)
    return m


def beast_drake():
    return _dragon("beast_drake", 8, "#A33422", "#3E1814", "#D9A35C", "#2C2322", "#FF8A2A")


def beast_wyvern():
    return _dragon("beast_wyvern", 9, "#4E8DA8", "#1E3F5C", "#DCE6DA", "#C9BFA6", "#8FF0FF", True)


def _dragon(name, seed, red, dark, belly, horn, ember, flies=False):
    kit.R.seed(seed); m = _Beast(name)
    spike = _hex(_mix(horn, dark, 0.35)); bone, lining = _hex(_mix(red, dark, 0.45)), _hex(_mix(red, "#E8A060" if not flies else "#D8F0F0", 0.3))
    def skin(p, n):
        c = _mix(red, dark, n.y * 1.2 - 0.25); c = _mix(c, belly, (-n.y - 0.45) * 2.6)
        return [x * R.uniform(0.92, 1.08) for x in c]
    m.part(BODY)
    m.tube([(0, 0.66, -0.62, 0.10, 0.11), (0, 0.67, -0.52, 0.165, 0.175), (0, 0.67, -0.38, 0.205, 0.205), (0, 0.66, -0.18, 0.205, 0.205), (0, 0.67, 0.02, 0.225, 0.235), (0, 0.70, 0.2, 0.24, 0.265), (0, 0.735, 0.36, 0.205, 0.235), (0, 0.785, 0.47, 0.14, 0.165)], "scales", skin, 16)
    # Belly plates with fire showing between them.
    path = [(0.466, -0.42), (0.458, -0.30), (0.452, -0.18), (0.440, -0.06), (0.432, 0.06), (0.434, 0.18), (0.466, 0.30), (0.522, 0.375)]
    for k, ((y0, z0), (y1, z1)) in enumerate(zip(path, path[1:])):
        w = 0.072 + 0.026 * math.sin(k / 7 * math.pi); d = V((0, y1 - y0, z1 - z0)); n = V((0, -d.z, d.y)).normalized(); a, b = V((0, y0, z0)) + n * 0.004, V((0, y1, z1)) + n * 0.004
        m.part(BODY, None, GLOW); X = V((1, 0, 0))
        m.poly([a - X * w * 0.95, a + X * w * 0.95, a + d * 0.22 + X * w * 0.95, a + d * 0.22 - X * w * 0.95], "glow", rgb(ember), want=n)
        m.part(BODY); m.poly([a + d * 0.16 + n * 0.012 - X * w * 0.7, a + d * 0.16 + n * 0.012 + X * w * 0.7, b + n * 0.008 + X * w, b + n * 0.008 - X * w], "hide", vary(belly, 0.08), want=n)
        for s in (-1, 1): m.poly([a + d * 0.16 + n * 0.012 + X * w * 0.7 * s, b + n * 0.008 + X * w * s, a + d * 0.5 - n * 0.05 + X * w * 1.6 * s], "hide", _mix(belly, dark, 0.28), want=n + X * s)
    # Neck.
    pull = _ramp((0, 0.76, 0.38), (0, 1.06, 0.62), None)
    m.part(NECK, pull)
    neck = [(0, 0.74, 0.33, 0.165, 0.20), (0, 0.83, 0.47, 0.135, 0.155), (0, 0.94, 0.565, 0.11, 0.125), (0, 1.06, 0.62, 0.095, 0.105), (0, 1.17, 0.675, 0.087, 0.093), (0, 1.245, 0.745, 0.082, 0.08)]
    m.tube(neck, "scales", skin, 13)
    for k in range(7):  # Throat plates.
        f = k / 7 * (len(neck) - 1.4); i = int(f); g = f - i; a = V(neck[i][:3]).lerp(V(neck[i + 1][:3]), g); d = (V(neck[i + 1][:3]) - V(neck[i][:3])).normalized(); n = V((0, -d.z, d.y)); r = neck[i][4] + (neck[i + 1][4] - neck[i][4]) * g
        c = a + n * (r + 0.002); w = r * 0.62; X = V((1, 0, 0))
        m.slot = GLOW; m.poly([c - X * w, c + X * w, c + d * 0.02 + X * w, c + d * 0.02 - X * w], "glow", rgb(ember), want=n)
        m.slot = OWN; m.poly([c + d * 0.012 + n * 0.009 - X * w * 0.8, c + d * 0.012 + n * 0.009 + X * w * 0.8, c + d * 0.082 + X * w, c + d * 0.082 - X * w], "hide", vary(belly, 0.08), want=n)
    # Head.
    m.part(HEAD)
    def face(p, n): return _mix(skin(p, n), dark, (p.z - 0.92) * 2.5)
    m.tube([(0, 1.29, 0.685, 0.06, 0.055), (0, 1.30, 0.74, 0.102, 0.083), (0, 1.297, 0.82, 0.104, 0.082), (0, 1.27, 0.91, 0.078, 0.063), (0, 1.245, 1.01, 0.062, 0.047), (0, 1.235, 1.09, 0.055, 0.04), (0, 1.228, 1.135, 0.034, 0.024)], "scales", face, 12, power=2.4)
    for s in (-1, 1):
        m.part(HEAD); m.beam((s * 0.045, 1.352, 0.90), (s * 0.105, 1.368, 0.765), 0.034, "scales", dark, chamfer=0.008)
        m.ball(s * 0.026, 1.268, 1.107, 0.016, 0.012, 0.017, "scales", dark, 6, 3)
        m.part(HEAD, None, GLOW); m.ball(s * 0.089, 1.322, 0.845, 0.017, 0.0165, 0.026, "glow", "#FFD23F" if not flies else "#FFF2A0", 7, 4); m.ball(s * 0.027, 1.268, 1.121, 0.007, 0.006, 0.006, "glow", ember, 5, 2)
        m.part(HEAD); m.ball(s * 0.1, 1.322, 0.85, 0.0085, 0.0155, 0.007, "skin", "#1A0A06", 5, 3)
        def spur(pts, radii, c=horn, sides=7):
            for a, b, x, y in zip(pts, pts[1:], radii, radii[1:]): m.rod(V(a), V(b), x, "leather", c, sides, y)
        spur([(s * 0.062, 1.35, 0.74), (s * 0.105, 1.42, 0.64), (s * 0.13, 1.45, 0.52), (s * 0.12, 1.50, 0.40)], [0.033, 0.027, 0.018, 0.002])
        spur([(s * 0.098, 1.30, 0.73), (s * 0.16, 1.315, 0.64), (s * 0.18, 1.35, 0.565)], [0.022, 0.016, 0.002])
        spur([(s * 0.09, 1.255, 0.745), (s * 0.145, 1.235, 0.67), (s * 0.155, 1.25, 0.61)], [0.017, 0.012, 0.002])
        for k in range(5): m.poly([(s * (0.066 - k * 0.004), 1.215, 0.93 + k * 0.042), (s * (0.066 - k * 0.004), 1.212, 0.952 + k * 0.042), (s * (0.062 - k * 0.004), 1.178, 0.945 + k * 0.042)], "skin", rgb("#F0E6CC"), want=V((s, 0, 0)))
    m.part(JAW)
    m.tube([(0, 1.235, 0.74, 0.07, 0.03), (0, 1.205, 0.82, 0.075, 0.034), (0, 1.188, 0.92, 0.056, 0.025), (0, 1.185, 1.02, 0.045, 0.019), (0, 1.19, 1.085, 0.026, 0.012)], "scales", lambda p, n: _mix(red, belly, 0.35 - n.y), 10)
    m.part(JAW, None, GLOW); m.poly([(-0.045, 1.224, 0.83), (0.045, 1.224, 0.83), (0.032, 1.207, 1.02), (-0.032, 1.207, 1.02)], "glow", rgb(ember), want=UP)
    # Tail.
    pull = lambda p: max(0, (-0.55 - p.z) / 1.35)
    m.part(TAIL, pull)
    tail = [(0, 0.67, -0.52, 0.15, 0.16), (0, 0.63, -0.68, 0.125, 0.13), (0, 0.53, -0.86, 0.10, 0.105), (0, 0.40, -1.04, 0.08, 0.083), (0, 0.28, -1.24, 0.06, 0.062), (0, 0.205, -1.46, 0.042, 0.043), (0, 0.19, -1.68, 0.026, 0.026), (0, 0.22, -1.85, 0.012, 0.012)]
    m.tube(tail, "scales", skin, 11)
    a, t = V((0, 0.215, -1.80)), V((0, 0.285, -2.04))
    for s in (-1, 1):
        for q in (-1, 1): m.poly([a, a.lerp(t, 0.35) + V((s * 0.095, 0.0, 0)), t, a.lerp(t, 0.45) + V((0, 0.022 * q, 0))], "leather", rgb(horn), want=V((s * 0.2, q, 0)))
    # Spines from the neck to the tail.
    def spine(rings, count, size):
        for k in range(count):
            f = (k + 0.5) / count * (len(rings) - 1); i = int(f); g = f - i; p = V(rings[i][:3]).lerp(V(rings[i + 1][:3]), g); d = (V(rings[i + 1][:3]) - V(rings[i][:3])).normalized()
            n = V((0, d.z, -d.y)); n = n if n.y > 0 or (abs(n.y) < 0.3 and n.z < 0) else -n; r = rings[i][4] + (rings[i + 1][4] - rings[i][4]) * g; h = size(k / count); p = p + n * (r - 0.008); back = V((0, 0, -1)); back = (back - n * back.dot(n)).normalized()
            for s in (-1, 1): m.poly([p + back * -h * 0.42 , p + V((s * h * 0.2, 0, 0)), p + n * h + back * h * 0.55], "leather", rgb(spike if s > 0 else horn), want=V((s, 0.2, 0))); m.poly([p + V((s * h * 0.2, 0, 0)), p + back * h * 0.42, p + n * h + back * h * 0.55], "leather", rgb(spike if s > 0 else horn), want=V((s, 0.2, 0)))
    m.part(NECK, _ramp((0, 0.76, 0.38), (0, 1.06, 0.62), None)); spine(neck, 7, lambda f: 0.085 - 0.02 * f)
    m.part(BODY); spine([(0, 0.785, 0.47, 0, 0.165), (0, 0.735, 0.36, 0, 0.235), (0, 0.70, 0.2, 0, 0.265), (0, 0.67, 0.02, 0, 0.235), (0, 0.66, -0.18, 0, 0.205), (0, 0.67, -0.38, 0, 0.205), (0, 0.67, -0.52, 0, 0.175)], 8, lambda f: 0.105)
    m.part(TAIL, pull); spine(tail, 12, lambda f: 0.095 - 0.06 * f)
    # Legs.
    for s, front, back_ in ((1, LEG_FL, LEG_BL), (-1, LEG_FR, LEG_BR)):
        for limb, z, x, rings, top in ((front, 0.24, 0.2, [(0.76, 0.235, 0.075, 0.125), (0.63, 0.22, 0.098, 0.13), (0.50, 0.19, 0.08, 0.095), (0.38, 0.17, 0.063, 0.07), (0.30, 0.19, 0.056, 0.06), (0.18, 0.235, 0.046, 0.05), (0.09, 0.25, 0.052, 0.058)], 0.74),
                                       (back_, -0.4, 0.195, [(0.80, -0.40, 0.07, 0.13), (0.66, -0.39, 0.115, 0.175), (0.53, -0.355, 0.10, 0.145), (0.42, -0.37, 0.072, 0.09), (0.32, -0.44, 0.055, 0.062), (0.26, -0.465, 0.05, 0.055), (0.16, -0.43, 0.047, 0.05), (0.09, -0.41, 0.054, 0.06)], 0.80)):
            if flies and limb == front: continue
            if flies: limb, rings = front, [(y, zz + 0.16, a, b_) for y, zz, a, b_ in rings]
            m.part(limb, lambda p, top=top: (top + 0.04 - p.y) / 0.2)
            m.tube([(s * x * (1 + (0.76 - y) * 0.16), y, zz, a, b) for y, zz, a, b in rings], "scales", skin, 10)
            zf = rings[-1][1]; xx = s * x * 1.107
            m.tube([(xx, 0.06, zf - 0.075, 0.03, 0.03), (xx, 0.065, zf - 0.02, 0.07, 0.06), (xx, 0.05, zf + 0.075, 0.08, 0.046), (xx, 0.035, zf + 0.13, 0.055, 0.03)], "scales", skin, 9)
            for t in (-1, 0, 1): m.rod(V((xx + t * 0.044, 0.05, zf + 0.115)), V((xx + t * 0.058, 0.032, zf + 0.175)), 0.021, "leather", horn, 6, 0.014); m.rod(V((xx + t * 0.058, 0.032, zf + 0.175)), V((xx + t * 0.06, 0.002, zf + 0.215)), 0.014, "leather", horn, 6, 0.002)
    # Wings, half open.
    for s, limb in ((1, WING_L), (-1, WING_R)):
        q = lambda x, y, z: V((s * x, y, z))
        m.part(limb, lambda p: (abs(p.x) - 0.12) / 0.12)
        sh, el, wr = q(0.15, 0.86, 0.16), q(0.44, 1.14, -0.04), q(0.74, 1.42, 0.12)
        tips = [q(1.42, 1.30, -0.16), q(1.30, 0.94, -0.50), q(0.98, 0.70, -0.72), q(0.60, 0.62, -0.76)]
        root = q(0.17, 0.72, -0.42)
        for a, b, r0, r1 in ((sh, el, 0.06, 0.04), (el, wr, 0.04, 0.03)): m.rod(a, b, r0, "scales", _hex(_mix(red, dark, 0.3)), 8, r1)
        m.ball(el.x, el.y, el.z, 0.044, 0.044, 0.044, "scales", dark, 7, 4); m.rod(wr, wr + q(0.03, 0.10, 0.06), 0.02, "leather", horn, 6, 0.002)
        bows = []
        for i, t in enumerate(tips):
            a = wr if i < 3 else el; mid = a.lerp(t, 0.5) + V((0, 0.055, 0.03)); bows.append((a, mid, t)); m.rod(a, mid, 0.022, "scales", bone, 6, 0.015); m.rod(mid, t, 0.015, "scales", bone, 6, 0.004)
        web = [_hex(_mix(red, dark, 0.32))]
        def sheet(pts, shade):
            c = sum(pts, V((0, 0, 0))) / len(pts); nn = V((0, 0, 0))
            for a, b in zip(pts, [*pts[1:], pts[0]]): nn += (a - c).cross(b - c)
            nn = nn.normalized(); nn = nn if nn.y > 0 else -nn
            for d, col in ((1, web[0]), (-1, lining)): m.poly([p + nn * 0.0022 * d for p in pts], "hide", [x * shade for x in rgb(col)], want=nn * d)
        for (a0, m0, t0), (a1, m1, t1) in zip(bows, bows[1:]):
            dip = t0.lerp(t1, 0.5).lerp(wr, 0.2) - V((0, 0.03, 0)); mm = m0.lerp(m1, 0.5) - V((0, 0.045, 0))
            if (a0 - a1).length < 1e-6: sheet([a0, m0, mm], 1.0); sheet([a0, mm, m1], 0.86)
            else: sheet([a0, m0, mm], 1.0); sheet([a0, mm, a1], 0.92); sheet([a1, mm, m1], 0.86)
            sheet([m0, t0, dip], 1.04); sheet([m0, dip, mm], 0.98); sheet([mm, dip, m1], 0.88); sheet([m1, dip, t1], 0.84)
        a, mm, t = bows[-1]; dip = t.lerp(root, 0.5).lerp(el, 0.2); inner = sh.lerp(root, 0.45)
        sheet([el, mm, dip], 0.94); sheet([mm, t, dip], 0.98); sheet([el, dip, inner], 0.88); sheet([el, inner, sh], 0.82); sheet([dip, root, inner], 0.8)
    return m


def beast_stag_look():
    """Only for looking at: the deer with its antlers."""
    m = beast_deer(); a = beast_antlers(); n = len(m.v)
    m.v += a.v; m.f += [tuple(i + n for i in f) for f in a.f]
    for k in ("mat", "col", "loc", "tints", "info", "pulls"): setattr(m, k, getattr(m, k) + getattr(a, k))
    m.name = "beast_stag_look"; return m
