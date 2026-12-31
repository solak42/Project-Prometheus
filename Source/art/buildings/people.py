"""The people of the map. Feet at y = 0, about 1 high, looking to +z; their left is +x.
The game swings legs from HIP and arms from SHOULDER and bends them at KNEE and ELBOW, so those heights are fixed.
Cloth, skin and hair are painted in near-white: every person brings their own colours."""
import bmesh
from kit import *
import kit

HIP, KNEE, SHOULDER, ELBOW, HAND = 0.46, 0.27, 0.76, 0.595, 0.425
OWN, CLOTH, SKIN, HAIR = 0, 1, 2, 3
BODY, LEG_L, LEG_R, ARM_L, ARM_R, TAIL, HELD_R, HELD_L, SKIRT = range(9)
LEATHER, STEEL, IRON, WOOD, BRASS = "#5A3D28", "#B4BCC6", "#4A4E57", "#7A5636", "#C99A3E"
WHITE = "#F4F4F4"


class Person(Model):
    def __init__(self, name):
        super().__init__(name)
        self.info, self.slot, self.limb = [], OWN, BODY

    def as_(self, slot=None, limb=None):
        if slot is not None: self.slot = slot
        if limb is not None: self.limb = limb
        return self

    def poly(self, *a, **k):
        super().poly(*a, **k)
        self.info.append((self.slot, self.limb))

    def loft(self, rings, mat, color, sides=10, axis="y", arc=None, ends=(False, False), by=0.0, paint=None, power=2.0):
        """A skin over rings (x, y, z, half width, half depth). `axis` y: rings lie flat; z: they stand up. `arc`: only from one angle to another (0 = front)."""
        a0, a1 = arc or (0, math.tau)
        n = sides + (1 if arc else 0)
        col = vary(color, by, by * 0.3)
        def spot(r, i):
            t = a0 + (a1 - a0) * i / sides
            s, c = math.sin(t), math.cos(t)
            s, c = (math.copysign(abs(q) ** (2 / power), q) for q in (s, c))
            return V((r[0] + s * r[3], r[1], r[2] + c * r[4])) if axis == "y" else V((r[0] + s * r[3], r[1] + c * r[4], r[2]))
        grid = [[spot(r, i) for i in range(n)] for r in rings]
        for k, (lo, hi) in enumerate(zip(grid, grid[1:])):
            mid = (V(rings[k][:3]) + V(rings[k + 1][:3])) / 2
            for i in range(sides):
                j = (i + 1) % n
                pts = [lo[i], lo[j], hi[j], hi[i]]
                pts = [p for q, p in enumerate(pts) if (p - pts[q - 1]).length > 1e-6]
                if len(pts) < 3: continue
                tone = col if paint is None else [x * f for x, f in zip(col, paint(k, i))]
                self.poly(pts, mat, tone, want=sum(pts, V((0, 0, 0))) / len(pts) - mid)
        for end, ring, other in ((ends[0], 0, 1), (ends[1], -1, -2)):
            if end: self.poly(grid[ring], mat, col, want=V(rings[ring][:3]) - V(rings[other][:3]))

    def ball(self, x, y, z, rx, ry, rz, mat, color, sides=8, rows=4):
        self.loft([(x, y - ry * math.cos(math.pi * i / rows), z, rx * math.sin(math.pi * i / rows), rz * math.sin(math.pi * i / rows)) for i in range(rows + 1)], mat, color, sides)

    def finish(self, *a, **k):
        # Only the trunk may lose hidden faces: whatever moves shows other sides.
        everything = [getattr(self, n) for n in ("f", "mat", "col", "loc", "tints")]
        self.tints = list(range(len(self.f)))
        full = [list(x) for x in everything[:4]]
        self.drop_hidden(60)
        keep = sorted(set(self.tints) | {i for i, (_, l) in enumerate(self.info) if l != BODY})
        self.f, self.mat, self.col, self.loc = ([x[i] for i in keep] for x in full)
        self.info = [self.info[i] for i in keep]
        self.tints = [1.0] * len(keep)
        hidden, self.drop_hidden = self.drop_hidden, lambda *a: None
        ob = super().finish()
        surf = [0.0] * (len(self.v) * 3)
        for f, (slot, limb) in zip(self.f, self.info):
            for i in f: surf[i * 3], surf[i * 3 + 1] = slot, limb
        for i, w in enumerate(getattr(self, 'pulls', [])): surf[i * 3 + 2] = w
        me = ob.data
        if len(me.polygons) != len(self.f): print("Error: faces lost", len(me.polygons), len(self.f))
        me.attributes["_SURF"].data.foreach_set("vector", surf)
        bm = bmesh.new(); bm.from_mesh(me)
        layer = bm.verts.layers.float_vector["_SURF"]
        groups = {}
        for v in bm.verts: groups.setdefault(tuple(v[layer]), []).append(v)
        for g in groups.values(): bmesh.ops.remove_doubles(bm, verts=g, dist=1e-5)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        bm.to_mesh(me); bm.free()
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.set_sharp_from_angle(angle=math.radians(48))
        return ob


# --- the parts of a body ---
SKULL = [(0.818, 0.016, 0.02, 0.026), (0.826, 0.036, 0.04, 0.022), (0.846, 0.058, 0.062, 0.012), (0.875, 0.072, 0.076, 0.004), (0.905, 0.08, 0.086, 0.0), (0.935, 0.081, 0.089, -0.003), (0.962, 0.072, 0.08, -0.005), (0.982, 0.05, 0.056, -0.006), (0.993, 0.0, 0.0, -0.006)]


def skull(y):
    if y <= SKULL[0][0]: return SKULL[0][1:]
    for a, b in zip(SKULL, SKULL[1:]):
        if y <= b[0]:
            k = (y - a[0]) / (b[0] - a[0])
            return tuple(p + (q - p) * k for p, q in zip(a[1:], b[1:]))
    return SKULL[-1][1:]


def head(m, sex="m", brow=0.0, mood=0.0, ears="round", nose=1.0, jaw=1.0, eyes="#2A201C", white="#F2EEE6", muzzle=False, mouth=True):
    m.as_(SKIN, BODY)
    dragon = muzzle == "dragon"
    f = sex == "f"
    jaw *= 0.9 if f else 1.0
    neck = 0.87 if f else 1.0
    m.loft([(0, 0.76, -0.006, 0.042 * neck, 0.04 * neck), (0, 0.80, -0.004, 0.036 * neck, 0.036 * neck), (0, 0.85, 0.0, 0.036 * neck, 0.038 * neck)], "skin", "#E4E0DE", 9)
    m.loft([(0, y, z, rx * (jaw if y < 0.86 else (1 + jaw) / 2 if y < 0.89 else 1), rz) for y, rx, rz, z in SKULL], "skin", WHITE, 14, power=2.15)
    if dragon:  # A long snout with nostrils, and a ridge over the eyes.
        m.loft([(0, 0.888, 0.06, 0.047, 0.034), (0, 0.882, 0.095, 0.037, 0.026), (0, 0.879, 0.135, 0.031, 0.021), (0, 0.878, 0.156, 0.024, 0.016), (0, 0.878, 0.163, 0.01, 0.007)], "leather", "#F0EAE4", 10, axis="z", ends=(False, True), power=2.5)
        m.loft([(0, 0.852, 0.05, 0.04, 0.014), (0, 0.853, 0.1, 0.03, 0.011), (0, 0.856, 0.142, 0.021, 0.008), (0, 0.857, 0.15, 0.008, 0.004)], "leather", "#D8D0C8", 8, axis="z", ends=(False, True))
        for s in (-1, 1):
            m.as_(OWN); m.ball(s * 0.014, 0.893, 0.151, 0.0045, 0.0035, 0.006, "skin", "#2A1A18", 5, 3)
            for k in range(3): m.poly([(s * (0.03 - k * 0.002), 0.866, 0.115 + k * 0.014), (s * (0.03 - k * 0.002), 0.866, 0.124 + k * 0.014), (s * (0.029 - k * 0.002), 0.854, 0.12 + k * 0.014)], "skin", rgb("#F2EBD8"), want=V((s, 0, 0)))
            m.as_(SKIN); m.beam((s * 0.014, 0.93, 0.092), (s * 0.068, 0.95, 0.055), 0.017, "leather", "#D2C8BC", chamfer=0.004)
    elif muzzle:  # A short snout.
        m.loft([(0, 0.878, 0.066, 0.034, 0.028), (0, 0.876, 0.088, 0.03, 0.023), (0, 0.876, 0.106, 0.021, 0.016), (0, 0.877, 0.112, 0.008, 0.006)], "skin", "#F0EAE4", 8, axis="z", ends=(False, True))
        m.as_(OWN); m.ball(0, 0.888, 0.108, 0.013, 0.008, 0.009, "skin", "#3A2A28", 6, 3); m.as_(SKIN)
        m.block((0.03, 0.004, 0.02), (0, 0.8645, 0.0935), "skin", "#8A6058", chamfer=0, by=0)
    else:
        n = nose * (0.85 if f else 1)
        w, z = 0.013 * n, 0.08 + 0.028 * n
        m.poly([(-w, 0.884, 0.08), (w, 0.884, 0.08), (0, 0.889, z)], "skin", rgb("#C9B4AC"), want=V((0, -1, 0.2)))
        for s in (-1, 1): m.poly([(s * w, 0.884, 0.08), (0, 0.889, z), (0, 0.925, 0.086)], "skin", rgb(WHITE), want=V((s, 0.2, 0.4)))
        if mouth: m.block((0.025 if f else 0.028, 0.0065 if f else 0.005, 0.005), (0, 0.8615, 0.0785), "skin", "#CF8279" if f else "#C48F84", chamfer=0, by=0)
    for s in (-1, 1):
        if ears == "round": m.ball(s * 0.081, 0.902, -0.004, 0.011, 0.021, 0.015, "skin", "#EFDAD2", 6, 3)
        elif ears in ("long", "point"):
            L = 0.075 if ears == "long" else 0.034
            root, tip = [V((s * 0.074, 0.918, 0.01)), V((s * 0.074, 0.884, 0.008)), V((s * 0.079, 0.90, -0.022))], V((s * (0.084 + L), 0.918 + L * 0.42, -0.022 - L * 0.2))
            for a, b in ((0, 1), (1, 2), (2, 0)): m.poly([root[a], root[b], tip], "skin", rgb("#F0DDD6" if a == 0 else WHITE), want=(root[a] + root[b]) / 2 - sum(root, V((0, 0, 0))) / 3)
        elif ears == "fin":
            m.as_(CLOTH)
            ray = [V((s * 0.076, 0.93, 0.0)), V((s * 0.118, 0.958, -0.022)), V((s * 0.112, 0.925, -0.02)), V((s * 0.13, 0.912, -0.026)), V((s * 0.11, 0.89, -0.02)), V((s * 0.112, 0.866, -0.02)), V((s * 0.074, 0.875, 0.0))]
            for q in (1, -1):
                for a, b in zip(ray[1:], ray[2:]): m.poly([ray[0].lerp(ray[-1], 0.5), a, b], "skin", rgb("#CFE9E4" if q > 0 else "#A8CFC8"), want=V((0, 0, q)))
            m.as_(SKIN)
    m.as_(OWN)
    for s in (-1, 1):
        ax = [(1, 0, -s * 0.34), (0, 1, 0), (s * 0.34, 0, 1)]
        up = 0.001 if f else 0
        m.block((0.025, 0.018 if f else 0.0165, 0.005), (s * 0.032, 0.913 + up, 0.0805), "skin", white, axes=ax, chamfer=0, by=0)
        m.block((0.0135, 0.0175 if f else 0.0165, 0.005), (s * 0.031, 0.9125 + up, 0.0825), "skin", eyes, axes=ax, chamfer=0, by=0)
        if f: m.block((0.03, 0.0045, 0.008), (s * 0.0335, 0.9235, 0.0815), "skin", "#2A1C1A", axes=ax, chamfer=0, by=0)
    m.as_(HAIR)
    for s in (() if dragon else (-1, 1)):
        m.block((0.028 if f else 0.031, 0.0052 if f else 0.008, 0.009), (s * 0.034, (0.937 if f else 0.931) + brow, 0.0805 if f else 0.0815), "hair", "#C8C8C8", axes=[(1, -s * mood, -s * 0.36), (s * mood, 1, 0), (s * 0.36, 0, 1)], chamfer=0, by=0)


def hair(m, edge, thick=0.012, tuft=0.005, sides=20, rows=5, top=1.004, color="#EDEDED"):
    """Hair in strands over the skull. edge(angle) says how low it hangs; 0 is the forehead."""
    m.as_(HAIR, BODY)
    grid = []
    for i in range(sides):
        t = i / sides * math.tau
        low, lift = edge(t), thick + (tuft if i % 2 else -tuft * 0.4)
        col = []
        for k in range(rows + 1):
            f = k / rows
            y = low + (0.984 - low) * math.sin(f * math.pi / 2)
            rx, rz, cz = skull(max(y, 0.862))
            g = lift * (0.75 + 0.5 * math.sin(f * math.pi)) + (0.004 if k == 0 else 0)
            col.append(V((math.sin(t) * (rx + g + 0.006 * f * f), y + g * f + 0.018 * f ** 3, cz + math.cos(t) * (rz + g))))
        grid.append(col)
    crown = V((0, top + 0.024, -0.008))
    for i in range(sides):
        a, b = grid[i], grid[(i + 1) % sides]
        tone = [c * R.uniform(0.86, 1.08) for c in rgb(color)]
        out = a[1] + b[1] - V((0, 1.8, 0))
        for k in range(rows): m.poly([a[k], b[k], b[k + 1], a[k + 1]], "hair", tone, want=out)
        m.poly([a[-1], b[-1], crown], "hair", tone, want=UP)
        rx, rz, cz = skull(max(a[0].y, 0.862))
        inner = [V((p.x * 0.9, p.y + 0.004, p.z * 0.9)) for p in (a[0], b[0])]
        m.poly([a[0], b[0], inner[1], inner[0]], "hair", [c * 0.6 for c in tone], want=-UP)


def beard(m, low=0.79, full=1.0):
    m.as_(HAIR, BODY)
    m.loft([(0, low, 0.058, 0.008, 0.006), (0, low + 0.018, 0.045, 0.034 * full, 0.03), (0, 0.835, 0.026, 0.058 * full, 0.052), (0, 0.858, 0.012, 0.07, 0.07), (0, 0.886, 0.0, 0.079, 0.076)], "hair", "#E4E4E4", 12, arc=(-1.75, 1.75), ends=(True, False),
           paint=lambda k, i: [0.86 if i % 2 else 1.06] * 3)
    m.block((0.058, 0.013, 0.014), (0, 0.8735, 0.082), "hair", "#F0F0F0", chamfer=0.004, by=0)


def hand(m, s, mat="skin", color=WHITE, slot=SKIN):
    m.as_(slot, ARM_L if s > 0 else ARM_R)
    x = s * 0.152
    m.loft([(x, 0.462, 0, 0.018, 0.022), (x, 0.445, 0.002, 0.021, 0.029), (x, 0.42, 0.004, 0.0235, 0.031), (x, 0.398, 0.004, 0.018, 0.024), (x, 0.392, 0.004, 0.008, 0.012)], mat, color, 8, ends=(True, True))
    m.loft([(x - s * 0.012, 0.447, 0.022, 0.009, 0.009), (x - s * 0.02, 0.43, 0.032, 0.0095, 0.009), (x - s * 0.02, 0.41, 0.034, 0.006, 0.006)], mat, color, 5, ends=(True, True))


def shoulder_x(y):
    """The arm hangs a little outwards from a sloping shoulder."""
    k = 0.116 if BUILD["f"] else 0.128
    if y > 0.742: return k - (y - 0.742) * 0.75
    if y > 0.60: return k + (0.742 - y) / 0.142 * (0.146 - k)
    return 0.146 + (0.60 - y) / 0.15 * 0.006


def arm(m, s, to, mat, color, slot, big=1.0, cuff=None):
    """A sleeve from the shoulder down to `to`."""
    m.as_(slot, ARM_L if s > 0 else ARM_R)
    big *= 0.89 if BUILD["f"] else 1
    table = [(0.789, 0.010), (0.783, 0.024), (0.768, 0.036), (0.742, 0.0425), (0.70, 0.0425), (0.65, 0.0405), (0.615, 0.039), (0.595, 0.0385), (0.57, 0.0375), (0.52, 0.0345), (0.465, 0.029)]
    r_at = lambda y: next((a[1] + (b[1] - a[1]) * (a[0] - y) / (a[0] - b[0]) for a, b in zip(table, table[1:]) if a[0] >= y >= b[0]), table[-1][1])
    ys = [y for y, _ in table if y > to + 0.008] + [to]
    m.loft([(s * shoulder_x(y), y, -0.002, r_at(y) * big, r_at(y) * big * 1.06) for y in ys], mat, color, 10, ends=(True, False))
    if cuff:
        r = r_at(to) * big
        m.as_(cuff[2])
        m.loft([(s * shoulder_x(to), to + cuff[3], -0.002, r + 0.0015, r + 0.003), (s * shoulder_x(to), to + cuff[3] - 0.004, -0.002, r + 0.0055, r + 0.007), (s * shoulder_x(to), to, -0.002, r + 0.005, r + 0.0065), (s * shoulder_x(to), to + 0.001, -0.002, r * 0.6, r * 0.6)], cuff[0], cuff[1], 10)


def forearm(m, s, big=1.0, top=0.60):
    big *= 0.89 if BUILD["f"] else 1
    m.as_(SKIN, ARM_L if s > 0 else ARM_R)
    m.loft([(s * shoulder_x(top), top, -0.001, 0.028 * big, 0.031 * big), (s * 0.1475, 0.565, -0.001, 0.0295 * big, 0.033 * big), (s * 0.152, 0.52, 0, 0.0255 * big, 0.028 * big), (s * 0.152, 0.452, 0, 0.019, 0.022)], "skin", WHITE, 9, ends=(True, False))


def leg(m, s, trousers, boots, mat="weave", tall=0.17):
    limb = LEG_L if s > 0 else LEG_R
    x = s * 0.056
    m.as_(OWN, limb)
    m.loft([(x, 0.485, 0, 0.049, 0.056), (x, 0.42, 0, 0.051, 0.057), (x, 0.35, 0.001, 0.046, 0.051), (x, 0.295, 0.002, 0.042, 0.045), (x, 0.27, 0.003, 0.042, 0.045), (x, 0.24, 0.001, 0.041, 0.043), (x, 0.19, -0.003, 0.043, 0.045), (x, tall - 0.02, -0.003, 0.038, 0.04)], mat, trousers, 9, ends=(True, False), by=0.04)
    m.loft([(x, tall, -0.003, 0.036, 0.038), (x, tall + 0.004, -0.003, 0.046, 0.049), (x, tall - 0.022, -0.003, 0.0465, 0.05), (x, tall - 0.026, -0.003, 0.041, 0.044), (x, 0.09, -0.003, 0.0385, 0.041), (x, 0.045, -0.002, 0.036, 0.041), (x, 0.02, -0.002, 0.036, 0.041)], "leather", boots, 9)
    m.loft([(x, 0.026, -0.046, 0.022, 0.018), (x, 0.03, -0.03, 0.036, 0.024), (x, 0.034, 0.02, 0.037, 0.03), (x + s * 0.003, 0.028, 0.055, 0.038, 0.024), (x + s * 0.003, 0.023, 0.08, 0.032, 0.018), (x + s * 0.002, 0.02, 0.094, 0.016, 0.01)], "leather", boots, 9, axis="z", ends=(True, True), power=2.4)
    m.loft([(x + s * 0.002, y, 0.023, 0.04, 0.073) for y in (0.0, 0.011)], "leather", "#2E2119", 10, ends=(False, True), power=2.8)


TRUNK = [(0.462, 0.101, 0.074), (0.50, 0.097, 0.071), (0.53, 0.095, 0.069), (0.58, 0.099, 0.072), (0.64, 0.110, 0.078), (0.70, 0.117, 0.080), (0.735, 0.116, 0.075), (0.763, 0.103, 0.064), (0.784, 0.074, 0.053), (0.80, 0.05, 0.045)]


# A slighter build: narrower shoulders, a waist, a little more hip.
SLIGHT = [(0.462, 0.103, 0.075), (0.50, 0.096, 0.071), (0.53, 0.089, 0.066), (0.58, 0.088, 0.066), (0.64, 0.097, 0.077), (0.70, 0.104, 0.080), (0.735, 0.104, 0.071), (0.763, 0.094, 0.060), (0.784, 0.068, 0.050), (0.80, 0.047, 0.043)]
MANLY = list(TRUNK)
BUILD = {"f": False}


def build(sex):
    """Everything made after this has the shape of a woman ("f") or a man ("m")."""
    TRUNK[:] = SLIGHT if sex == "f" else MANLY
    BUILD["f"] = sex == "f"


def trunk(y, grow=0.0):
    for a, b in zip(TRUNK, TRUNK[1:]):
        if a[0] <= y <= b[0]:
            k = (y - a[0]) / (b[0] - a[0])
            return (0, y, -0.003, a[1] + (b[1] - a[1]) * k + grow, a[2] + (b[2] - a[2]) * k + grow)
    y0 = TRUNK[0] if y < TRUNK[0][0] else TRUNK[-1]
    return (0, y, -0.003, y0[1] + grow, y0[2] + grow)


def belt(m, y=0.505, grow=0.006, color=LEATHER, buckle=BRASS):
    m.as_(OWN, BODY)
    m.loft([trunk(y - 0.014, grow - 0.004), trunk(y - 0.012, grow + 0.003), trunk(y + 0.012, grow + 0.003), trunk(y + 0.014, grow - 0.004)], "leather", color, 14)
    z = trunk(y)[4] + grow
    m.block((0.036, 0.032, 0.008), (0, y, z + 0.001), "metal", buckle, chamfer=0.003, by=0)
    m.block((0.02, 0.016, 0.004), (0, y, z + 0.0045), "leather", "#3A2618", chamfer=0, by=0)


def skirt(m, low, mat, color, slot, wide=1.0, grow=0.0, hem=None, sides=16, arc=None, top=0.505, folds=0.05):
    m.as_(slot, SKIRT)
    def ring(y, more=0.0):
        k = (top - y) / 0.2
        return (0, y, -0.003, 0.099 + grow + 0.034 * k * wide + more, 0.074 + grow + 0.031 * k * wide + more)
    rows = [top, top - 0.03, *(top - 0.03 + (low - top + 0.03) * i / 3 for i in (1, 2, 3))]
    fold = lambda k, i: [1 - (folds * 2 if i % 2 else 0) * min(1, k / 2)] * 3
    m.loft([ring(y) for y in rows], mat, color, sides, arc=arc, paint=fold)
    if hem:
        m.as_(hem[1])
        m.loft([ring(low + hem[2], 0.0015), ring(low + hem[2] - 0.003, 0.004), ring(low - 0.002, 0.005), ring(low - 0.001, -0.012)], mat, hem[0], sides, arc=arc)


# --- the people ---
def body_tunic_m():
    kit.R.seed(3); build("m"); m = Person("body_tunic_m")
    m.as_(CLOTH, BODY)
    m.loft([trunk(y) for y, *_ in TRUNK], "weave", WHITE, 14)
    # An open collar with a lighter shirt under it, laced.
    m.as_(OWN)
    m.loft([(0, 0.779, -0.003, 0.074, 0.050), (0, 0.783, -0.003, 0.082, 0.061), (0, 0.798, -0.002, 0.063, 0.055), (0, 0.814, 0.0, 0.049, 0.047), (0, 0.81, 0.0, 0.038, 0.038)], "weave", "#E6DCC4", 14)
    for k, (w, y) in enumerate(((0.032, 0.772), (0.022, 0.752), (0.012, 0.732))):
        m.block((w, 0.021, 0.006), (0, y, trunk(y)[4] + 0.0015), "weave", "#E6DCC4", chamfer=0, by=0, axes=[(1, 0, 0), (0, 1, -0.3), (0, 0.3, 1)])
    for y in (0.765, 0.745): m.block((0.03, 0.004, 0.004), (0, y, trunk(y)[4] + 0.006), "leather", LEATHER, chamfer=0, by=0)
    skirt(m, 0.315, "weave", "#EDEDED", CLOTH, hem=("#D9C79C", OWN, 0.018))
    belt(m)
    # A pouch and a small knife.
    m.as_(OWN, BODY)
    m.loft([(0.088, 0.43, 0.05, 0.018, 0.012), (0.09, 0.445, 0.052, 0.028, 0.019), (0.09, 0.475, 0.05, 0.026, 0.017), (0.088, 0.496, 0.046, 0.016, 0.011)], "leather", "#7A5230", 8, ends=(True, True))
    m.rod((-0.092, 0.50, 0.045), (-0.097, 0.42, 0.05), 0.0095, "leather", "#3F2A1B", 5); m.rod((-0.092, 0.50, 0.045), (-0.09, 0.535, 0.043), 0.0075, "wood", "#8A6A48", 5)
    for s in (-1, 1):
        arm(m, s, 0.468, "weave", WHITE, CLOTH, cuff=("weave", "#D9C79C", OWN, 0.02))
        hand(m, s); leg(m, s, "#6F5C48", LEATHER)
    return m


def _smith(sex):
    kit.R.seed(5); build(sex); m = Person("body_smith_" + sex)
    m.as_(CLOTH, BODY)
    broad = 1.0 if sex == "f" else 1.05
    m.loft([(a, b, c, d * broad, e * 1.06) for a, b, c, d, e in (trunk(y) for y, *_ in TRUNK)], "weave", WHITE, 14)
    m.as_(CLOTH); m.loft([(0, 0.779, -0.003, 0.078, 0.052), (0, 0.784, -0.003, 0.084, 0.064), (0, 0.808, 0.0, 0.052, 0.049), (0, 0.805, 0.0, 0.04, 0.04)], "weave", "#DADADA", 12)
    skirt(m, 0.335, "weave", "#DEDEDE", CLOTH, grow=0.003)
    # The leather apron: a bib, straps, and a long front that moves with the knees.
    hide = "#7B4E2C"
    m.as_(OWN, BODY)
    m.loft([trunk(y, g) for y, g in ((0.49, 0.013), (0.53, 0.012), (0.58, 0.012), (0.64, 0.0125), (0.70, 0.012), (0.722, 0.0115), (0.723, 0.004))], "leather", hide, 9, arc=(-0.92, 0.92))
    m.loft([trunk(0.71, 0.0125), trunk(0.712, 0.0165), trunk(0.724, 0.0155), trunk(0.726, 0.008)], "leather", "#5C371D", 9, arc=(-0.94, 0.94))
    for s in (-1, 1):
        m.rod((s * 0.082, 0.722, 0.062), (s * 0.062, 0.797, 0.028), 0.0075, "leather", "#5C371D", 5); m.rod((s * 0.062, 0.797, 0.028), (s * 0.05, 0.79, -0.042), 0.0075, "leather", "#5C371D", 5)
        m.rod((s * 0.05, 0.79, -0.042), (-s * 0.07, 0.53, -0.086), 0.0075, "leather", "#5C371D", 5)
        m.ball(s * 0.08, 0.716, 0.073, 0.007, 0.007, 0.005, "metal", BRASS, 5, 2)
    skirt(m, 0.215, "leather", hide, OWN, wide=0.88, grow=0.012, arc=(-1.25, 1.25), sides=10, folds=0.03, hem=("#5C371D", OWN, 0.012))
    m.as_(OWN, BODY)
    belt(m, 0.505, 0.018, "#4A2F1C", "#8C8F94")
    m.block((0.06, 0.045, 0.012), (0.0, 0.61, 0.0885), "leather", "#6A4225", chamfer=0.003, by=0, axes=[(1, 0, 0), (0, 1, 0.09), (0, -0.09, 1)])
    m.rod((0.016, 0.60, 0.096), (0.017, 0.655, 0.1), 0.0045, "metal", STEEL, 5); m.rod((-0.012, 0.60, 0.096), (-0.014, 0.648, 0.1), 0.006, "wood", "#A47C4E", 5)
    # Tongs through the belt.
    for d in (0, 0.017): m.rod((0.098, 0.56, 0.035 + d), (0.112, 0.40, 0.052 - d), 0.0048, "metal", IRON, 5)
    for s in (-1, 1):
        arm(m, s, 0.625, "weave", WHITE, CLOTH, big=1.1, cuff=("weave", "#D2D2D2", CLOTH, 0.03))
        forearm(m, s, 1.22, 0.64); hand(m, s)
        m.as_(OWN, ARM_L if s > 0 else ARM_R)
        m.loft([(s * 0.152, 0.457, 0, 0.02, 0.023), (s * 0.152, 0.46, 0, 0.0255, 0.0285), (s * 0.152, 0.492, 0, 0.028, 0.0305), (s * 0.152, 0.496, 0, 0.022, 0.025)], "leather", "#4A2F1C", 9)
        leg(m, s, "#4F453C", "#3D2A1E", tall=0.15)
    return m


def body_smith_m(): return _smith("m")
def body_smith_f(): return _smith("f")


def body_soldier():
    kit.R.seed(9); build("m"); m = Person("body_soldier")
    mail = "#9AA1AA"
    # A mail hood under an iron hat.
    m.as_(OWN, BODY)
    hood = lambda y, g: (0, y, skull(y)[2], skull(y)[0] + g, skull(y)[1] + g)
    m.loft([(0, 0.742, -0.004, 0.120, 0.080), (0, 0.746, -0.004, 0.134, 0.094), (0, 0.772, -0.002, 0.111, 0.081), (0, 0.80, 0.0, 0.064, 0.062), (0, 0.822, 0.004, 0.056, 0.062), (0, 0.838, 0.006, 0.05, 0.05)], "mail", mail, 16)
    m.loft([(0, 0.815, 0.0, 0.058, 0.063), hood(0.846, 0.016), hood(0.875, 0.013), hood(0.905, 0.011), hood(0.935, 0.011), hood(0.955, 0.012)], "mail", mail, 14, arc=(0.72, math.tau - 0.72))
    m.loft([(0, 0.812, 0.012, 0.045, 0.058), (0, 0.838, 0.018, 0.052, 0.062), (0, 0.852, 0.014, 0.06, 0.066), (0, 0.853, 0.012, 0.05, 0.058)], "mail", mail, 8, arc=(-0.95, 0.95))
    m.loft([(0, 0.936, -0.002, 0.086, 0.092), (0, 0.931, -0.002, 0.134, 0.142), (0, 0.936, -0.002, 0.137, 0.145), (0, 0.948, -0.002, 0.100, 0.107), (0, 0.966, -0.003, 0.095, 0.102), (0, 0.992, -0.004, 0.078, 0.085), (0, 1.010, -0.005, 0.048, 0.053), (0, 1.02, -0.005, 0.012, 0.014), (0, 1.022, -0.005, 0.0, 0.0)], "metal", STEEL, 18)
    m.loft([(0, 0.947, -0.002, 0.099, 0.106), (0, 0.949, -0.002, 0.1035, 0.1105), (0, 0.961, -0.003, 0.1015, 0.1085), (0, 0.963, -0.003, 0.094, 0.101)], "metal", "#7E8791", 18)
    for i in range(8):
        t = (i + 0.5) / 8 * math.tau
        m.ball(math.sin(t) * 0.1025, 0.955, -0.002 + math.cos(t) * 0.1095, 0.005, 0.005, 0.005, "metal", BRASS, 4, 2)
    # Mail shirt, surcoat in the colours of the army, belt.
    m.loft([trunk(y, 0.003) for y, *_ in TRUNK[:-1]], "mail", mail, 14)
    m.as_(CLOTH)
    for turn in (0, math.pi):
        m.loft([trunk(y, g) for y, g in ((0.49, 0.009), (0.53, 0.009), (0.58, 0.009), (0.64, 0.01), (0.70, 0.01), (0.74, 0.01), (0.768, 0.011), (0.786, 0.012))], "weave", WHITE, 10, arc=(turn - 0.98, turn + 0.98))
    m.as_(OWN)  # A pale lozenge on the chest.
    f = lambda x, y: (x, y, trunk(y, 0.0135)[4] * math.sqrt(max(0, 1 - (x / trunk(y, 0.0135)[3]) ** 2)) - 0.003)
    for dx in (-1, 1):
        for a, b in ((0.715, 0.655), (0.595, 0.655)):
            m.poly([f(0, a), f(dx * 0.021, (a + b) / 2), f(0, b)], "weave", rgb("#EFE6CC"), want=V((0, 0, 1)))
            m.poly([f(dx * 0.021, (a + b) / 2), f(dx * 0.042, b), f(0, b)], "weave", rgb("#EFE6CC"), want=V((0, 0, 1)))
    skirt(m, 0.30, "mail", mail, OWN, grow=0.002, folds=0.02, hem=("#7D858F", OWN, 0.008))
    for turn in (0, math.pi):
        skirt(m, 0.265, "weave", "#F0F0F0", CLOTH, grow=0.016, wide=0.95, arc=(turn - 0.86, turn + 0.86), sides=8, hem=("#EFE6CC", OWN, 0.014))
    belt(m, 0.505, 0.018, "#4A2F1C", BRASS)
    # A sheathed short sword on the left hip.
    m.as_(OWN, BODY)
    m.beam((0.112, 0.50, 0.03), (0.135, 0.29, -0.055), 0.013, "leather", "#33241A", deep=0.026, chamfer=0)
    m.beam((0.1115, 0.505, 0.032), (0.106, 0.555, 0.052), 0.013, "leather", "#6A4630", chamfer=0); m.beam((0.111, 0.507, -0.002), (0.111, 0.507, 0.066), 0.009, "metal", BRASS, chamfer=0)
    m.ball(0.105, 0.563, 0.055, 0.011, 0.011, 0.011, "metal", BRASS, 6, 3)
    for s in (-1, 1):
        limb = ARM_L if s > 0 else ARM_R
        arm(m, s, 0.545, "mail", mail, OWN, big=1.04)
        m.as_(OWN, limb)
        for k, (y, r) in enumerate(((0.748, 0.050), (0.722, 0.0485))):  # Shoulder plates.
            m.loft([(s * shoulder_x(y - 0.02), y - 0.02, -0.002, r + 0.003, r + 0.006), (s * shoulder_x(y), y + 0.004, -0.002, r + 0.001, r + 0.004), (s * shoulder_x(y + 0.02), y + 0.024, -0.002, r * 0.8, r * 0.86), (s * shoulder_x(y + 0.03), y + 0.038, -0.002, r * 0.4, r * 0.46)], "metal", "#A9B2BC" if k == 0 else "#8D97A3", 10, ends=(False, True))
        forearm(m, s, 1.05)
        m.as_(OWN, limb)
        m.loft([(s * 0.152, 0.462, 0, 0.021, 0.024), (s * 0.152, 0.464, 0, 0.0265, 0.0295), (s * 0.152, 0.53, 0, 0.033, 0.036), (s * 0.151, 0.555, 0, 0.0345, 0.0375), (s * 0.151, 0.557, 0, 0.028, 0.03)], "leather", "#5A3D28", 9)
        m.loft([(s * 0.152, 0.473, 0, 0.0295, 0.032), (s * 0.152, 0.545, 0, 0.0365, 0.0395)], "metal", STEEL, 5, arc=(s * 1.57 - 0.9, s * 1.57 + 0.9))
        hand(m, s, "leather", "#6A4A32", OWN)
        leg(m, s, "#54483E", "#3B2A1F", tall=0.13)
        m.as_(OWN, LEG_L if s > 0 else LEG_R)  # Greaves and knee caps.
        x = s * 0.056
        m.loft([(x, 0.142, -0.003, 0.0475, 0.052), (x, 0.17, -0.003, 0.046, 0.05), (x, 0.215, -0.002, 0.048, 0.051), (x, 0.238, 0.0, 0.045, 0.049)], "metal", STEEL, 8, arc=(-1.5, 1.5))
        m.ball(x, 0.272, 0.03, 0.03, 0.03, 0.026, "metal", "#C4CBD3", 8, 4)
    return m


# --- what they hold ---
def tool_hammer():
    kit.R.seed(1); m = Person("tool_hammer"); m.as_(OWN, HELD_R)
    x, y = -0.152, HAND
    m.rod((x, y, -0.06), (x, y, 0.2), 0.0115, "wood", "#8A6238", 7, 0.0095)
    m.rod((x, y, -0.064), (x, y, -0.05), 0.0135, "leather", LEATHER, 7)
    m.block((0.046, 0.075, 0.046), (x, y - 0.008, 0.2), "metal", "#5A5F68", chamfer=0.008)
    m.block((0.052, 0.022, 0.052), (x, y - 0.054, 0.2), "metal", "#8B929C", chamfer=0.008)
    m.block((0.026, 0.036, 0.04), (x, y + 0.045, 0.2), "metal", "#5A5F68", chamfer=0.008)
    return m


def tool_spear():
    kit.R.seed(1); m = Person("tool_spear"); m.as_(OWN, HELD_R)
    x, y = -0.152, HAND
    m.rod((x, y, -0.42), (x, y, 0.66), 0.0105, "wood", "#8A6238", 7)
    m.rod((x, y, -0.46), (x, y, -0.41), 0.004, "metal", IRON, 6, 0.0125)
    m.rod((x, y, -0.05), (x, y, 0.055), 0.0128, "leather", LEATHER, 7)
    m.rod((x, y, 0.625), (x, y, 0.70), 0.0155, "metal", "#79818B", 7, 0.011)
    tip, blade = V((x, y, 0.86)), [V((x + a, y, z)) for a, z in ((0.009, 0.69), (0.03, 0.735), (0.021, 0.79))]
    for s in (-1, 1):
        edge = [V((x + (p.x - x) * s, p.y, p.z)) for p in blade] + [tip]
        for up in (-1, 1):
            spine = [V((x, y + up * h, z)) for h, z in ((0.009, 0.69), (0.009, 0.735), (0.007, 0.79))] + [tip]
            for i in range(3):
                pts = [edge[i], edge[i + 1], spine[i + 1], spine[i]] if i < 2 else [edge[i], tip, spine[i]]
                m.poly(pts, "metal", rgb("#D5DBE2" if s * up > 0 else "#AEB6C0"), want=V((s * 0.3, up, 0)))
    return m


def tool_shield():
    """Round, of planks in the colours of the army, on the left forearm and looking to +x."""
    kit.R.seed(2); m = Person("tool_shield"); m.as_(CLOTH, HELD_L)
    cx, cy, cz, r = 0.2, HAND + 0.085, 0.02, 0.142
    n = 22
    rim = [(cz + math.cos(i / n * math.tau) * r, cy + math.sin(i / n * math.tau) * r) for i in range(n)]
    bulge = lambda z, y: 0.016 * (1 - ((z - cz) ** 2 + (y - cy) ** 2) / r ** 2)
    planks = 7
    for i in range(planks):
        z0, z1 = cz - r + 2 * r * i / planks, cz - r + 2 * r * (i + 1) / planks
        col = vary(WHITE, 0.13, 0.0) if i % 2 else vary("#DDDDDD", 0.1, 0.0)
        cut = lambda z: math.sqrt(max(0, r * r - (z - cz) ** 2))
        g = 0.0022
        zs = [z0 + g, (z0 + z1) / 2, z1 - g]
        for a, b in zip(zs, zs[1:]):
            for k in range(4):
                f = lambda z, q: (cx + 0.008 + bulge(z, cy + cut(z) * q), cy + cut(z) * q, z)
                q0, q1 = -1 + k / 2, -0.5 + k / 2
                m.poly([f(a, q0), f(b, q0), f(b, q1), f(a, q1)], "wood", col, want=V((1, 0, 0)))
    m.as_(OWN)
    m.poly([(cx - 0.004, y, z) for z, y in rim], "wood", rgb("#6B4A2E"), want=V((-1, 0, 0)))
    for i in range(n):
        (z0, y0), (z1, y1) = rim[i], rim[(i + 1) % n]
        o0, o1, i0, i1 = ((cz + (z - cz) * k, cy + (y - cy) * k) for k, z, y in ((1.05, z0, y0), (1.05, z1, y1), (0.93, z0, y0), (0.93, z1, y1)))
        out = V((0, (y0 + y1) / 2 - cy, (z0 + z1) / 2 - cz))
        p = lambda x, q: (cx + x, q[1], q[0])
        m.poly([p(-0.006, o0), p(-0.006, o1), p(0.012, o1), p(0.012, o0)], "metal", rgb("#6C737D"), want=out)
        m.poly([p(0.012, o0), p(0.012, o1), p(0.013, i1), p(0.013, i0)], "metal", rgb("#828A95"), want=V((1, 0, 0)))
        m.poly([p(-0.006, o0), p(-0.006, o1), p(-0.004, i1), p(-0.004, i0)], "metal", rgb("#5A606A"), want=V((-1, 0, 0)))
    ring = lambda q, x: [(cx + x, cy + math.sin(i / 12 * math.tau) * q, cz + math.cos(i / 12 * math.tau) * q) for i in range(12)]
    shells = [ring(0.05, 0.02), ring(0.046, 0.027), ring(0.034, 0.028), ring(0.029, 0.041), ring(0.015, 0.05)]
    for a, b in zip(shells, shells[1:]):
        for i in range(12):
            j = (i + 1) % 12
            m.poly([a[i], a[j], b[j], b[i]], "metal", rgb("#C9A24A"), want=V((0.6, a[i][1] - cy, a[i][2] - cz)))
    m.poly(shells[-1], "metal", rgb("#E0BC62"), want=V((1, 0, 0)))
    m.rod((cx - 0.012, cy - 0.06, cz), (cx - 0.012, cy + 0.06, cz), 0.006, "leather", LEATHER, 5)
    return m


# --- more clothes ---
def collar(m, color="#E6DCC4", slot=OWN, wide=1.0):
    m.as_(slot, BODY)
    t = trunk(0.779)
    m.loft([(0, 0.779, -0.003, t[3] * 0.94, t[4] * 0.92), (0, 0.783, -0.003, t[3] * 1.05 * wide, t[4] * 1.13), (0, 0.798, -0.002, 0.062, 0.055), (0, 0.814, 0.0, 0.047, 0.046), (0, 0.81, 0.0, 0.036, 0.037)], "weave", color, 14)


def cloak(m, low, color="#CFCFCF", slot=CLOTH, reach=1.75, wide=1.0, trim=None):
    """Hangs from the shoulders down the back; below the hip it follows the legs."""
    m.as_(slot, SKIRT)
    top = [(0, 0.795, -0.004, 0.072, 0.06), (0, 0.772, -0.004, 0.128, 0.084), (0, 0.735, -0.006, 0.166, 0.095), (0, 0.62, -0.012, 0.172 * wide, 0.105)]
    n = 4
    rows = top + [(0, 0.62 + (low - 0.62) * i / n, -0.012 - 0.014 * i / n, (0.172 + 0.02 * i / n) * wide, 0.105 + 0.035 * i / n) for i in range(1, n + 1)]
    m.loft(rows, "weave", color, 14, arc=(math.pi - reach, math.pi + reach), paint=lambda k, i: [1 - (0.13 if i % 2 else 0) * min(1, k / 3)] * 3)
    if trim:
        m.as_(OWN)
        a, b = rows[-1], (0, low + 0.018, rows[-1][2], rows[-1][3] - 0.001, rows[-1][4] - 0.002)
        g = lambda q, e: (q[0], q[1], q[2], q[3] + e, q[4] + e)
        m.loft([g(b, 0.002), g(b, 0.004), g(a, 0.004)], "weave", trim, 14, arc=(math.pi - reach, math.pi + reach))


def dress(m, low, color="#EFEFEF", slot=CLOTH, wide=0.62, hem=None, grow=0.0):
    """A long skirt, wide enough to walk in."""
    m.as_(slot, SKIRT)
    top = 0.51
    ring = lambda y, e=0.0: (0, y, -0.003, trunk(0.5)[3] + 0.004 + grow + e + 0.21 * wide * (top - y), trunk(0.5)[4] + 0.004 + grow + e + 0.2 * wide * (top - y))
    ys = [top, 0.47, 0.42, 0.35, 0.27, 0.19, low]
    m.loft([ring(y) for y in ys], "weave", color, 18, paint=lambda k, i: [1 - (0.14 if i % 2 else 0) * min(1, k / 3)] * 3)
    if hem:
        m.as_(OWN); m.loft([ring(low + 0.022, 0.001), ring(low + 0.019, 0.0035), ring(low - 0.002, 0.0045), ring(low - 0.001, -0.012)], "weave", hem, 18)


def body_tunic_f():
    """A laced dress over a pale shift, with an apron."""
    kit.R.seed(13); build("f"); m = Person("body_tunic_f")
    m.as_(CLOTH, BODY)
    m.loft([trunk(y, 0.002) for y in (0.462, 0.50, 0.53, 0.58, 0.64, 0.70, 0.728)], "weave", WHITE, 14)
    m.loft([trunk(y, 0.002) for y in (0.728, 0.763, 0.784, 0.797)], "weave", WHITE, 12, arc=(0.62, math.tau - 0.62))
    m.as_(OWN); m.loft([trunk(y, -0.0005) for y in (0.69, 0.735, 0.763, 0.784, 0.80)], "weave", "#E9E0CB", 14)
    m.loft([trunk(0.722, 0.001), trunk(0.724, 0.005), trunk(0.733, 0.005), trunk(0.735, 0.0)], "weave", "#D9C79C", 5, arc=(-0.64, 0.64))
    m.as_(OWN)
    z = lambda y: trunk(y)[4] - 0.003 + 0.001
    for y in (0.555, 0.59, 0.625, 0.66):
        for s in (-1, 1): m.rod((-s * 0.016, y, z(y) + 0.003), (s * 0.016, y + 0.026, z(y + 0.026) + 0.003), 0.0028, "leather", "#F0E6CE", 4)
    dress(m, 0.085, hem="#D9C79C")
    # The apron moves with the skirt.
    m.as_(OWN, SKIRT)
    ring = lambda y, e: (0, y, -0.003, trunk(0.5)[3] + 0.0105 + e + 0.132 * (0.51 - y), trunk(0.5)[4] + 0.0105 + e + 0.126 * (0.51 - y))
    m.loft([ring(y, 0) for y in (0.505, 0.44, 0.36, 0.28, 0.2)], "weave", "#E9E0CB", 8, arc=(-0.72, 0.72), paint=lambda k, i: [0.93 if i % 2 else 1] * 3)
    m.as_(OWN, BODY)
    m.loft([trunk(0.492, 0.004), trunk(0.495, 0.012), trunk(0.516, 0.0115), trunk(0.519, 0.003)], "weave", "#D9CDB0", 14)
    m.loft([(-0.088, 0.43, 0.05, 0.016, 0.012), (-0.09, 0.445, 0.052, 0.025, 0.018), (-0.09, 0.472, 0.05, 0.023, 0.016), (-0.088, 0.492, 0.046, 0.014, 0.011)], "leather", "#7A5230", 7, ends=(True, True))
    for s in (-1, 1):
        arm(m, s, 0.585, "weave", WHITE, CLOTH, big=1.06, cuff=("weave", "#DADADA", CLOTH, 0.014))
        arm(m, s, 0.47, "weave", "#E9E0CB", OWN, big=0.98, cuff=("weave", "#D9CDB0", OWN, 0.012))
        hand(m, s); leg(m, s, "#8A7A66", LEATHER, tall=0.12)
    return m


def _vest(sex):
    """A waistcoat over a loose shirt: for either, with trousers."""
    kit.R.seed(17); build(sex); m = Person("body_vest_" + sex)
    shirt = "#E4D9BF"
    m.as_(OWN, BODY); m.loft([trunk(y, -0.001) for y, *_ in TRUNK], "weave", shirt, 14)
    m.as_(CLOTH)
    m.loft([trunk(y, 0.006) for y in (0.47, 0.50, 0.53, 0.58, 0.64, 0.70, 0.735, 0.758)], "weave", WHITE, 14, arc=(0.3, math.tau - 0.3))
    m.as_(OWN)
    for y in (0.545, 0.585, 0.625): m.rod((-0.03, y, trunk(y)[4] + 0.002), (0.03, y, trunk(y)[4] + 0.002), 0.0036, "leather", "#4A2F1C", 4)
    collar(m, shirt)
    skirt(m, 0.40, "weave", "#EAEAEA", CLOTH, grow=0.006, arc=(0.28, math.tau - 0.28), wide=0.9)
    skirt(m, 0.415, "weave", shirt, OWN, grow=0.0)
    belt(m, 0.505, 0.009, "#4A2F1C", "#9AA0A8")
    for s in (-1, 1):
        arm(m, s, 0.60 if sex == "m" else 0.47, "weave", shirt, OWN, big=1.09, cuff=("weave", "#CFC3A6", OWN, 0.022))
        if sex == "m": forearm(m, s, 1.05, 0.62)
        hand(m, s); leg(m, s, "#5C5648" if sex == "m" else "#6A5138", "#4E3524", tall=0.17)
    return m


def body_vest_m(): return _vest("m")
def body_vest_f(): return _vest("f")


def _robe(sex):
    kit.R.seed(19 if sex == "m" else 23); build(sex); m = Person("body_robe_" + sex)
    trim = "#E2CF9A"
    m.as_(CLOTH, BODY)
    m.loft([trunk(y, 0.003) for y, *_ in TRUNK], "weave", WHITE, 14)
    dress(m, 0.03, wide=0.7, hem=trim, grow=0.002)
    # A stole down the front and a sash about the waist.
    m.as_(OWN, BODY)
    for s in (-1, 1): m.loft([(lambda t: (s * 0.03, y, t[4] * 0.94 - 0.002, 0.0125, 0.007))(trunk(y)) for y in (0.50, 0.54, 0.60, 0.66, 0.71, 0.745)], "weave", trim, 6)
    m.loft([trunk(0.486, 0.004), trunk(0.489, 0.013), trunk(0.522, 0.012), trunk(0.525, 0.003)], "weave", "#6B4F7A" if sex == "f" else "#4E3A2C", 14)
    m.as_(OWN, SKIRT)
    for d, L in ((-0.012, 0.24), (0.012, 0.29)): m.beam((d, 0.49, 0.088), (d * 1.6, L, 0.126), 0.013, "weave", "#6B4F7A" if sex == "f" else "#4E3A2C", deep=0.004, chamfer=0, face=(0, 0, 1))
    # A hood that lies on the shoulders.
    m.as_(CLOTH, BODY)
    m.loft([(0, 0.758, -0.006, 0.125, 0.084), (0, 0.766, -0.008, 0.132, 0.095), (0, 0.79, -0.01, 0.098, 0.082), (0, 0.812, -0.012, 0.066, 0.064), (0, 0.805, -0.006, 0.045, 0.046)], "weave", "#DCDCDC", 14)
    m.loft([(0, 0.70, -0.098, 0.022, 0.012), (0, 0.735, -0.104, 0.05, 0.026), (0, 0.775, -0.082, 0.062, 0.032), (0, 0.80, -0.055, 0.045, 0.024)], "weave", "#D0D0D0", 10, ends=(True, True))
    for s in (-1, 1):
        limb = ARM_L if s > 0 else ARM_R
        arm(m, s, 0.56, "weave", WHITE, CLOTH, big=1.04)
        m.as_(CLOTH, limb)  # Sleeves that open towards the hand.
        w = 0.92 if sex == "f" else 1
        m.loft([(s * shoulder_x(0.66), 0.66, -0.002, 0.0405 * w, 0.0435 * w), (s * shoulder_x(0.62), 0.62, -0.002, 0.0435 * w, 0.0465 * w), (s * 0.147, 0.57, -0.003, 0.044 * w, 0.048 * w), (s * 0.150, 0.52, -0.006, 0.045, 0.054), (s * 0.151, 0.462, -0.012, 0.05, 0.068)], "weave", WHITE, 10)
        m.as_(OWN, limb); m.loft([(s * 0.151, 0.476, -0.011, 0.0505, 0.067), (s * 0.151, 0.474, -0.011, 0.053, 0.07), (s * 0.151, 0.46, -0.012, 0.054, 0.0725), (s * 0.151, 0.461, -0.012, 0.03, 0.045)], "weave", trim, 10)
        forearm(m, s, 0.95); hand(m, s); leg(m, s, "#5A5048", LEATHER, tall=0.1)
    return m


def body_robe_m(): return _robe("m")
def body_robe_f(): return _robe("f")


def _swimmer(sex):
    """Half fish: a scaled bodice, and a tail that curls behind."""
    kit.R.seed(29); build(sex); m = Person("body_swimmer_" + sex)
    m.as_(SKIN, BODY); m.loft([trunk(y) for y, *_ in TRUNK], "skin", WHITE, 14)
    scale = lambda k, i: [(0.8 if (k + i) % 2 else 1.06)] * 3
    m.as_(CLOTH)
    m.loft([trunk(y, 0.004) for y in (0.485, 0.50, 0.52, 0.55, 0.58, 0.61, 0.64, 0.67, 0.70, 0.725, 0.745)], "leather", "#DDEFEB", 16, paint=scale)
    m.as_(OWN); m.loft([trunk(0.738, 0.003), trunk(0.741, 0.0085), trunk(0.751, 0.0085), trunk(0.754, 0.001)], "metal", "#E6CF8E", 14)
    for s in (-1, 1): m.rod((s * 0.07, 0.748, 0.066), (s * 0.05, 0.79, 0.0), 0.005, "metal", "#E6CF8E", 5); m.rod((s * 0.05, 0.79, 0.0), (s * 0.07, 0.748, -0.068), 0.005, "metal", "#E6CF8E", 5)
    m.ball(0, 0.747, 0.079, 0.011, 0.011, 0.007, "metal", "#F2F6FA", 7, 3)
    m.as_(CLOTH, TAIL)
    tail = [(0.53, -0.002, 0.090, 0.066), (0.512, 0.0, 0.106, 0.081), (0.45, 0.002, 0.110, 0.085), (0.39, 0.004, 0.102, 0.081), (0.32, 0.0, 0.088, 0.073), (0.25, -0.012, 0.072, 0.062), (0.18, -0.034, 0.055, 0.049), (0.12, -0.066, 0.041, 0.037), (0.075, -0.105, 0.029, 0.026), (0.05, -0.145, 0.02, 0.017)]
    m.loft([(0, y, z, a, b) for y, z, a, b in tail], "leather", "#CFE9E4", 14, paint=scale)
    for s in (-1, 1):  # The fluke.
        pts = [V((0, 0.052, -0.13)), V((s * 0.055, 0.062, -0.165)), V((s * 0.135, 0.075, -0.255)), V((s * 0.075, 0.058, -0.235)), V((0, 0.05, -0.19))]
        for up in (1, -1):
            for a, b in zip(pts[1:], pts[2:]): m.poly([pts[0] + UP * 0.003 * up, a + UP * 0.002 * up, b + UP * 0.002 * up], "leather", rgb("#E6F6F2" if up > 0 else "#B9D8D2"), want=UP * up)
        fin = [V((s * 0.092, 0.43, 0.0)), V((s * 0.165, 0.36, -0.045)), V((s * 0.125, 0.335, -0.03)), V((s * 0.09, 0.35, 0.0))]
        for q in (1, -1): m.poly(fin, "leather", rgb("#E6F6F2" if q > 0 else "#B9D8D2"), want=V((0, 0, q)))
    for s in (-1, 1):
        m.as_(SKIN); arm(m, s, 0.60, "skin", WHITE, SKIN, big=0.84); forearm(m, s, 1.0, 0.62); hand(m, s)
        m.as_(OWN, ARM_L if s > 0 else ARM_R); m.loft([(s * 0.152, 0.47, 0, 0.018, 0.02), (s * 0.152, 0.472, 0, 0.0245, 0.0275), (s * 0.152, 0.489, 0, 0.026, 0.029), (s * 0.152, 0.491, 0, 0.02, 0.022)], "metal", "#E6CF8E", 9)
    return m


def body_swimmer_m(): return _swimmer("m")
def body_swimmer_f(): return _swimmer("f")


# --- more soldiers ---
def body_archer():
    kit.R.seed(31); build("m"); m = Person("body_archer")
    # A hood drawn up over the head, with a shoulder cape.
    hood = lambda y, g, back=0.0: (0, y, skull(y)[2] - back, skull(y)[0] + g, skull(y)[1] + g + back)
    m.as_(CLOTH, BODY)
    m.loft([(0, 0.795, -0.002, 0.066, 0.062), (0, 0.825, -0.002, 0.066, 0.068), hood(0.85, 0.02), hood(0.885, 0.017, 0.003), hood(0.92, 0.017, 0.006), hood(0.95, 0.02, 0.008), hood(0.975, 0.021, 0.012)], "weave", WHITE, 16, arc=(0.8, math.tau - 0.8))
    m.loft([hood(0.966, 0.027, 0.004), hood(0.985, 0.022, 0.012), (0, 1.008, -0.028, 0.045, 0.058), (0, 1.02, -0.05, 0.012, 0.022), (0, 1.02, -0.052, 0.0, 0.0)], "weave", WHITE, 16)
    m.loft([(0, 0.728, -0.004, 0.15, 0.098), (0, 0.734, -0.004, 0.152, 0.1), (0, 0.772, -0.004, 0.118, 0.085), (0, 0.80, -0.002, 0.07, 0.066), (0, 0.806, -0.002, 0.045, 0.05)], "weave", "#E8E8E8", 16, paint=lambda k, i: [0.9 if i % 2 else 1.03] * 3)
    m.as_(OWN); m.ball(0, 0.782, 0.082, 0.012, 0.012, 0.006, "metal", BRASS, 6, 3)
    # Leather jerkin over a green-dyed skirt.
    m.loft([trunk(y, 0.004) for y, *_ in TRUNK[:8]], "leather", "#7A5636", 14)
    for y in (0.56, 0.60, 0.64, 0.68): m.rod((-0.02, y, trunk(y)[4] + 0.004), (0.02, y + 0.012, trunk(y)[4] + 0.004), 0.003, "leather", "#D9C79C", 4)
    skirt(m, 0.33, "weave", "#E4E4E4", CLOTH, grow=0.004)
    skirt(m, 0.40, "leather", "#6A4A2E", OWN, grow=0.008, folds=0.1)
    belt(m, 0.505, 0.013, "#3E2819", BRASS)
    # Quiver across the back.
    a, b = V((-0.045, 0.50, -0.125)), V((0.075, 0.80, -0.135))
    m.as_(OWN, BODY); m.rod(a, b, 0.030, "leather", "#6A4326", 9, 0.036); m.rod(a.lerp(b, 0.86), a.lerp(b, 0.95), 0.039, "leather", "#3E2819", 9)
    d = (b - a).normalized()
    for i in range(6):
        t = i / 6 * math.tau; p = b + V((math.cos(t) * 0.02, 0, math.sin(t) * 0.02))
        m.rod(p - d * 0.03, p + d * 0.055, 0.003, "wood", "#C9A878", 4)
        for ax in ((1, 0, 0), (0, 0, 1)): m.beam(p + d * 0.025, p + d * 0.062, 0.002, "weave", "#EFE8D6" if i % 2 else "#B8483C", deep=0.016, chamfer=0, face=ax)
    m.rod((0.075, 0.755, 0.068), (-0.085, 0.53, 0.076), 0.008, "leather", "#3E2819", 5)
    for s in (-1, 1):
        arm(m, s, 0.545, "weave", "#EDEDED", CLOTH, big=0.98)
        forearm(m, s, 1.0); limb = ARM_L if s > 0 else ARM_R
        m.as_(OWN, limb); m.loft([(s * 0.152, 0.462, 0, 0.021, 0.024), (s * 0.152, 0.464, 0, 0.0255, 0.0285), (s * 0.152, 0.545, 0, 0.034, 0.037), (s * 0.151, 0.556, 0, 0.028, 0.03)], "leather", "#5A3D28", 9)
        hand(m, s, "leather", "#6A4A32", OWN); leg(m, s, "#5B5340", "#4A3220", tall=0.22)
    return m


def plate_limbs(m, s, steel, dark):
    limb, x = (LEG_L if s > 0 else LEG_R), s * 0.056
    leg(m, s, "#3D3A3A", dark, "mail", tall=0.09)
    m.as_(OWN, limb)
    m.loft([(x, 0.30, 0.002, 0.050, 0.054), (x, 0.36, 0.001, 0.054, 0.058), (x, 0.44, 0, 0.056, 0.061)], "metal", steel, 10)
    m.loft([(x, 0.07, -0.003, 0.043, 0.047), (x, 0.12, -0.003, 0.044, 0.048), (x, 0.19, -0.004, 0.05, 0.054), (x, 0.24, -0.001, 0.047, 0.05)], "metal", steel, 10)
    m.ball(x, 0.272, 0.02, 0.041, 0.037, 0.043, "metal", "#BCC5CF", 9, 4)
    m.loft([(x + s * 0.002, 0.03, -0.045, 0.037, 0.026), (x + s * 0.002, 0.037, 0.02, 0.042, 0.035), (x + s * 0.003, 0.031, 0.06, 0.042, 0.028), (x + s * 0.003, 0.024, 0.088, 0.034, 0.02), (x + s * 0.002, 0.02, 0.105, 0.015, 0.009)], "metal", steel, 9, axis="z", ends=(True, True), power=2.4)
    limb = ARM_L if s > 0 else ARM_R
    arm(m, s, 0.55, "mail", "#8A919B", OWN, big=0.98)
    m.as_(OWN, limb)
    for y, r, c in ((0.745, 0.058, "#BCC5CF"), (0.712, 0.052, steel), (0.684, 0.048, steel)):
        m.loft([(s * shoulder_x(y - 0.022), y - 0.022, -0.002, r + 0.002, r + 0.006), (s * shoulder_x(y), y + 0.004, -0.002, r + 0.001, r + 0.004), (s * shoulder_x(y + 0.02), y + 0.026, -0.002, r * 0.82, r * 0.88), (s * shoulder_x(y + 0.03), y + 0.043, -0.002, r * 0.4, r * 0.46)], "metal", c, 10, ends=(False, True))
    m.ball(s * 0.147, 0.597, -0.002, 0.042, 0.03, 0.046, "metal", "#BCC5CF", 8, 4)
    forearm(m, s, 1.0); m.as_(OWN, limb)
    m.loft([(s * 0.152, 0.448, 0.0, 0.026, 0.031), (s * 0.152, 0.468, 0, 0.028, 0.031), (s * 0.152, 0.50, 0, 0.036, 0.04), (s * 0.151, 0.555, 0, 0.037, 0.04)], "metal", steel, 10)
    hand(m, s, "metal", "#9BA3AD", OWN)


def body_knight():
    kit.R.seed(37); build("m"); m = Person("body_knight")
    steel, bright = "#9FA9B5", "#BCC5CF"
    h = lambda y, g: (0, y, skull(y)[2], skull(y)[0] + g, skull(y)[1] + g)
    m.as_(OWN, BODY)
    # Helmet with the visor raised, so the face shows, and a plume in the colours of the army.
    m.loft([(0, 0.80, 0.0, 0.066, 0.064), (0, 0.825, 0.004, 0.062, 0.066), h(0.846, 0.017), h(0.875, 0.016), h(0.905, 0.016), h(0.935, 0.016), h(0.95, 0.017)], "metal", steel, 16, arc=(0.66, math.tau - 0.66))
    m.loft([h(0.944, 0.02), h(0.962, 0.0195), h(0.982, 0.02), (0, 1.004, -0.006, 0.042, 0.05), (0, 1.014, -0.006, 0.0, 0.0)], "metal", steel, 16)
    m.loft([(0, 0.80, 0.012, 0.055, 0.066), (0, 0.832, 0.018, 0.058, 0.07), (0, 0.854, 0.014, 0.066, 0.074), (0, 0.855, 0.012, 0.056, 0.064)], "metal", bright, 9, arc=(-1.0, 1.0))
    m.loft([(0, 0.945, 0.004, 0.107, 0.114), (0, 0.968, 0.012, 0.105, 0.118), (0, 0.99, 0.014, 0.085, 0.098)], "metal", bright, 10, arc=(-1.35, 1.35))
    for s in (-1, 1): m.ball(s * 0.106, 0.952, 0.0, 0.007, 0.014, 0.014, "metal", BRASS, 7, 3)
    m.beam((0, 1.012, 0.05), (0, 1.02, -0.03), 0.008, "metal", bright, chamfer=0); m.beam((0, 1.02, -0.03), (0, 0.95, -0.108), 0.008, "metal", bright, chamfer=0)
    m.as_(CLOTH)
    m.loft([(0, 1.012, 0.025, 0.011, 0.012), (0, 1.045, 0.0, 0.02, 0.026), (0, 1.052, -0.045, 0.023, 0.03), (0, 1.02, -0.1, 0.024, 0.03), (0, 0.95, -0.137, 0.02, 0.022), (0, 0.885, -0.146, 0.007, 0.009)], "hair", WHITE, 8, ends=(True, True))
    m.as_(OWN)
    m.loft([(0, 0.762, -0.003, 0.108, 0.076), (0, 0.79, -0.002, 0.082, 0.07), (0, 0.812, 0.0, 0.062, 0.062)], "metal", bright, 14)
    # Breastplate with a ridge; the colours of the army on a tabard below.
    m.loft([(lambda t: (0, y, 0.0, t[3], t[4] + bow))(trunk(y, 0.009)) for y, bow in ((0.50, 0.0), (0.54, 0.002), (0.60, 0.01), (0.66, 0.014), (0.71, 0.01), (0.745, 0.003), (0.768, 0.0))], "metal", steel, 14, power=1.85)
    for y in (0.735, 0.56): m.loft([trunk(y - 0.006, 0.012 + (0.006 if y < 0.6 else 0.008)), trunk(y + 0.006, 0.012 + (0.006 if y < 0.6 else 0.008))], "metal", BRASS, 14)
    skirt(m, 0.32, "mail", "#8A919B", OWN, grow=0.004, folds=0.02)
    for turn in (0, math.pi): skirt(m, 0.25, "weave", WHITE, CLOTH, grow=0.012, wide=0.95, arc=(turn - 0.62, turn + 0.62), sides=6, hem=(BRASS, OWN, 0.012))
    for turn in (math.pi / 2, -math.pi / 2):
        for k in range(3): skirt(m, 0.45 - k * 0.042, "metal", steel if k % 2 else bright, OWN, grow=0.017 - k * 0.0015, arc=(turn - 0.75, turn + 0.75), sides=5, top=0.505 - k * 0.042 + 0.004, folds=0)
    belt(m, 0.505, 0.02, "#4A2F1C", BRASS)
    cloak(m, 0.13, trim="#D8B65C", reach=1.35)
    for s in (-1, 1): plate_limbs(m, s, steel, "#4A4E57")
    return m


def body_raider():
    kit.R.seed(41); build("m"); m = Person("body_raider")
    iron, fur = "#6B655F", ["#7B6448", "#8E7656", "#654F38"]
    h = lambda y, g: (0, y, skull(y)[2], skull(y)[0] + g, skull(y)[1] + g)
    m.as_(OWN, BODY)
    m.loft([h(0.935, 0.012), h(0.937, 0.026), h(0.955, 0.026), h(0.957, 0.022), h(0.982, 0.026), (0, 1.02, -0.006, 0.05, 0.056), (0, 1.038, -0.006, 0.0, 0.0)], "metal", iron, 14)
    m.beam((0, 0.952, 0.114), (0, 1.034, 0.0), 0.012, "metal", "#8A5A3A", chamfer=0); m.beam((0, 1.034, 0.0), (0, 0.952, -0.118), 0.012, "metal", "#8A5A3A", chamfer=0)
    m.beam((0, 0.95, 0.108), (0, 0.888, 0.117), 0.014, "metal", iron, deep=0.008, chamfer=0)
    for s in (-1, 1):
        p = [V((s * 0.098, 0.962, 0)), V((s * 0.15, 0.972, 0.006)), V((s * 0.182, 1.012, 0.012)), V((s * 0.185, 1.062, 0.014))]
        for a, b, r0, r1 in zip(p, p[1:], (0.021, 0.018, 0.012), (0.018, 0.012, 0.002)): m.rod(a, b, r0, "leather", "#E0D3B0", 7, r1)
        m.rod(p[0], p[0].lerp(p[1], 0.3), 0.025, "metal", "#8A5A3A", 8)
    # Leather coat with studs, and a wolf pelt over the shoulders.
    m.loft([trunk(y, 0.003) for y, *_ in TRUNK], "leather", "#5E432E", 14)
    for y in (0.56, 0.61, 0.66):
        for t in (-0.75, -0.4, 0.4, 0.75): q = trunk(y, 0.004); m.ball(math.sin(t) * q[3], y, q[2] + math.cos(t) * q[4], 0.006, 0.006, 0.006, "metal", "#8E949C", 4, 2)
    m.as_(CLOTH); m.loft([trunk(y, 0.007) for y in (0.53, 0.58, 0.64, 0.70, 0.74)], "weave", WHITE, 4, arc=(-0.24, 0.24))
    m.as_(OWN)
    rings = [(0.700, 0.150, 0.100), (0.735, 0.166, 0.112), (0.772, 0.14, 0.105), (0.80, 0.086, 0.08), (0.81, 0.052, 0.052)]
    for k, ((y0, a0, b0), (y1, a1, b1)) in enumerate(zip(rings, rings[1:])):
        for i in range(24):
            t0, t1 = i / 24 * math.tau, (i + 1) / 24 * math.tau
            j = R.uniform(-0.012, 0.004) if k == 0 else 0
            p = lambda t, a, b, y: V((math.sin(t) * a, y, -0.004 + math.cos(t) * b))
            m.poly([p(t0, a0, b0, y0 + (0.012 if k == 0 else 0)), p((t0 + t1) / 2, a0 * 1.03, b0 * 1.03, y0 + j - (0.012 if k == 0 else 0)), p(t1, a0, b0, y0 + (0.012 if k == 0 else 0)), p(t1, a1, b1, y1), p(t0, a1, b1, y1)], "hair", vary(R.choice(fur), 0.15), want=p((t0 + t1) / 2, 1, 1, 0.5))
    skirt(m, 0.33, "leather", "#54391F", OWN, grow=0.004, folds=0.14)
    skirt(m, 0.30, "weave", "#D8D8D8", CLOTH, grow=0.0)
    belt(m, 0.505, 0.012, "#33241A", "#8E949C")
    m.beam((-0.095, 0.51, 0.04), (-0.115, 0.36, 0.01), 0.013, "leather", "#33241A", deep=0.024, chamfer=0); m.rod((-0.094, 0.51, 0.041), (-0.088, 0.565, 0.05), 0.008, "wood", "#A47C4E", 5)
    for s in (-1, 1):
        limb = ARM_L if s > 0 else ARM_R
        arm(m, s, 0.66, "leather", "#5E432E", OWN, big=1.1); arm(m, s, 0.60, "skin", WHITE, SKIN, big=0.98); forearm(m, s, 1.2, 0.62); hand(m, s)
        m.as_(OWN, limb)
        for y in (0.47, 0.495, 0.52): m.loft([(s * 0.152, y, 0, 0.028, 0.031), (s * 0.152, y + 0.003, 0, 0.034, 0.037), (s * 0.152, y + 0.017, 0, 0.035, 0.038), (s * 0.152, y + 0.02, 0, 0.028, 0.031)], "leather", "#3E2819", 8)
        leg(m, s, "#4B4035", "#3D2A1E", tall=0.16)
        m.as_(OWN, LEG_L if s > 0 else LEG_R)
        m.loft([(s * 0.056, 0.15, -0.003, 0.05, 0.054), (s * 0.056, 0.175, -0.003, 0.055, 0.058), (s * 0.056, 0.2, -0.003, 0.046, 0.049)], "hair", "#7B6448", 9)
    return m


# --- heads ---
def _face(name, seed, sex, **k):
    kit.R.seed(seed); m = Person(name); head(m, sex, **k)
    return m


def horn(m, pts, radii, color, sides=7):
    for a, b, r0, r1 in zip(pts, pts[1:], radii, radii[1:]): m.rod(V(a), V(b), r0, "leather", color, sides, r1)


def _head(species, sex):
    f, name = sex == "f", f"head_{species}_{sex}"
    if species == "human": return _face(name, 1, sex)
    if species == "helmed": return _face(name, 2, sex, ears=None, brow=-0.003, mood=0.08)
    if species == "elf": return _face(name, 3, sex, ears="long", nose=0.8, jaw=0.9, eyes="#3F7A4E")
    if species == "dwarf": return _face(name, 4, sex, nose=1.55, jaw=1.12, brow=-0.002, mood=0.06, eyes="#4A3524")
    if species == "mermaid": return _face(name, 5, sex, ears="fin", nose=0.8, jaw=0.92, eyes="#1F6F7A")
    if species == "siren": return _face(name, 6, sex, ears="fin", nose=0.75, jaw=0.88, eyes="#6A3FA0", mood=0.06)
    if species == "beastfolk":
        m = _face(name, 7, sex, ears=None, muzzle=True, eyes="#8A5A14", white="#F0DFA8")
        for s in (-1, 1):
            root = [V((s * 0.028, 0.985, 0.012)), V((s * 0.082, 0.955, 0.008)), V((s * 0.058, 0.965, -0.03))]; tip = V((s * 0.083, 1.075, -0.004))
            m.as_(HAIR)
            for a, b in ((1, 2), (2, 0)): m.poly([root[a], root[b], tip], "hair", rgb(WHITE), want=(root[a] + root[b]) / 2 - sum(root, V((0, 0, 0))) / 3)
            m.poly([root[0], root[1], tip], "hair", rgb("#E8E8E8"), want=V((0, 0, 1)))
            m.as_(OWN); c = (root[0] + root[1] + tip) / 3
            m.poly([p.lerp(c, 0.33) + V((0, 0, 0.004)) for p in (root[0], root[1], tip)], "skin", rgb("#D9A596"), want=V((0, 0, 1)))
            m.as_(SKIN)  # Cheek fur.
            for k in range(3): m.poly([(s * 0.074, 0.905 - k * 0.016, 0.03), (s * 0.072, 0.885 - k * 0.016, 0.034), (s * (0.104 - k * 0.006), 0.882 - k * 0.018, 0.008)], "hair", rgb("#EDE6DC"), want=V((s * 0.4, 0, 1)))
        return m
    if species == "demon":
        m = _face(name, 8, sex, ears="point", nose=0.9, brow=-0.002, mood=0.2, eyes="#E8A020", white="#2A1A1E"); m.as_(OWN)
        for s in (-1, 1):
            if f: horn(m, [(s * 0.052, 0.965, 0.03), (s * 0.075, 1.005, 0.026), (s * 0.082, 1.045, 0.004), (s * 0.07, 1.08, -0.022)], [0.016, 0.0135, 0.009, 0.001], "#4A3A48")
            else: horn(m, [(s * 0.058, 0.96, 0.028), (s * 0.102, 0.988, 0.024), (s * 0.128, 1.03, 0.012), (s * 0.12, 1.085, 0.004)], [0.021, 0.018, 0.012, 0.001], "#3A2C38")
        return m
    if species == "dragonkin":
        m = _face(name, 9, sex, ears=None, muzzle="dragon", eyes="#F0B428", white="#4A2C14", mood=0.12, jaw=1.05)
        for s in (-1, 1):
            m.as_(OWN)
            if f: horn(m, [(s * 0.05, 0.965, 0.0), (s * 0.068, 1.0, -0.035), (s * 0.072, 1.015, -0.085), (s * 0.066, 1.045, -0.12)], [0.017, 0.014, 0.009, 0.001], "#E8DDBF")
            else: horn(m, [(s * 0.055, 0.96, 0.0), (s * 0.086, 1.0, -0.03), (s * 0.1, 1.005, -0.085), (s * 0.092, 1.05, -0.13)], [0.023, 0.019, 0.013, 0.001], "#E8DDBF")
            m.as_(SKIN)  # Frills behind the jaw.
            for k in range(3): m.poly([(s * 0.076, 0.925 - k * 0.022, 0.0), (s * 0.074, 0.902 - k * 0.022, 0.004), (s * (0.122 - k * 0.012), 0.905 - k * 0.028, -0.035)], "leather", rgb("#D8D0C4"), want=V((s * 0.3, 0, 1)))
        m.as_(SKIN)  # Plates over the crown instead of hair.
        for k in range(5):
            t = -0.55 + k * 0.62; y, z = 0.905 + 0.098 * math.cos(t), 0.0 - 0.1 * math.sin(t)
            n = V((0, math.cos(t), -math.sin(t))); d = V((0, -math.sin(t), -math.cos(t)))
            for s in (-1, 1): m.poly([V((s * 0.02, y, z)) - d * 0.02 - n * 0.008, V((0, y, z)) + n * 0.024 + d * 0.026, V((0, y, z)) - d * 0.03 + n * 0.004], "leather", rgb("#CFC4B4"), want=V((s, 0.3, 0.2)))
        for y in (0.945, 0.965):
            for x in (-0.03, 0.0, 0.03): m.ball(x * (1 - (y - 0.945) * 12), y, skull(y)[2] + skull(y)[1] * math.sqrt(1 - (x / 0.09) ** 2) - 0.002, 0.013, 0.008, 0.006, "leather", "#DDD4C6", 5, 2)
        return m


for _sp in ("human", "helmed", "elf", "dwarf", "mermaid", "siren", "beastfolk", "demon", "dragonkin"):
    for _sx in "mf":
        exec(f'def head_{_sp}_{_sx}(): return _head("{_sp}", "{_sx}")')


# --- tails ---
def tail_beastfolk():
    kit.R.seed(1); m = Person("tail_beastfolk"); m.as_(HAIR, TAIL)
    path = [(0.47, -0.07, 0.014), (0.44, -0.115, 0.022), (0.385, -0.16, 0.032), (0.33, -0.205, 0.038), (0.30, -0.26, 0.036), (0.305, -0.315, 0.026), (0.33, -0.36, 0.004)]
    for (y0, z0, r0), (y1, z1, r1) in zip(path, path[1:]): m.rod((0, y0, z0), (0, y1, z1), r0, "hair", "#D6D6D6" if z1 > -0.3 else "#FFFFFF", 8, r1)
    return m


def tail_dragonkin():
    kit.R.seed(1); m = Person("tail_dragonkin"); m.as_(SKIN, TAIL)
    path = [(0.47, -0.05, 0.05), (0.40, -0.115, 0.045), (0.30, -0.175, 0.038), (0.20, -0.235, 0.03), (0.125, -0.31, 0.022), (0.09, -0.40, 0.013), (0.095, -0.48, 0.002)]
    for (y0, z0, r0), (y1, z1, r1) in zip(path, path[1:]):
        m.as_(SKIN); m.rod((0, y0, z0), (0, y1, z1), r0, "leather", WHITE, 9, r1)
        d = V((0, y1 - y0, z1 - z0)).normalized(); n = V((0, -d.z, d.y)); n = n if n.y > 0 else -n
        m.as_(OWN); p = V((0, (y0 + y1) / 2, (z0 + z1) / 2)) + n * (r0 + r1) / 2
        for s in (-1, 1): m.poly([p - d * 0.022 + V((s * 0.007, -0.004, 0)), p + d * 0.02 + V((s * 0.007, -0.004, 0)), p + n * 0.03 + d * 0.012], "leather", rgb("#E8DDBF"), want=V((s, 0, 0)))
    return m


def tail_demon():
    kit.R.seed(1); m = Person("tail_demon"); m.as_(SKIN, TAIL)
    path = [(0.47, -0.065, 0.018), (0.41, -0.13, 0.015), (0.31, -0.18, 0.0125), (0.22, -0.235, 0.0105), (0.185, -0.30, 0.009), (0.21, -0.36, 0.008)]
    for (y0, z0, r0), (y1, z1, r1) in zip(path, path[1:]): m.rod((0, y0, z0), (0, y1, z1), r0, "leather", WHITE, 7, r1)
    a, tip = V((0, 0.21, -0.355)), V((0, 0.262, -0.43))
    for s in (-1, 1):
        for q in (-1, 1): m.poly([a, a.lerp(tip, 0.25) + V((s * 0.036, 0, 0)), tip, a.lerp(tip, 0.4) + V((0, 0.007 * q, 0.005 * q))], "leather", rgb("#D8D0D0"), want=V((s * 0.2, q, 0)))
    return m


# --- hair ---
def _hair(name, seed): kit.R.seed(seed); return Person("hair_" + name)
_c = lambda t: (1 - math.cos(t)) / 2  # 0 at the forehead, 1 at the nape
_b = lambda t: max(0, -math.cos(t))
_side = lambda t, a, b: 1.0 if a < min(t, math.tau - t) < b else 0.0


def locks(m, low, top=0.93, wide=0.088, thick=0.022, spread=1.55, out=0.0, n=11, curl=0.0):
    """Hair falling behind, strand by strand."""
    m.as_(HAIR, BODY)
    ys = [top, 0.86, 0.80, 0.76, *([] if low > 0.7 else [0.70]), low]
    ys = [y for i, y in enumerate(ys) if i == 0 or y < ys[i - 1] - 0.01]
    def ring(y, e):
        k = max(0, (0.86 - y) / 0.26)
        rx, rz, cz = skull(max(y, 0.87))
        clear = 0.0 if y > 0.8 else min(1, (0.80 - y) / 0.05)
        return (0, y, cz - 0.004 - 0.008 * clear, rx + 0.013 + out * k + e + 0.012 * clear, rz + 0.012 + e + 0.006 * clear)
    m.loft([ring(y, math.sin(i * 2.1) * curl) for i, y in enumerate(ys)], "hair", "#EAEAEA", n, arc=(math.pi - spread, math.pi + spread), paint=lambda k, i: [0.84 if i % 2 else 1.05] * 3)
    m.loft([ring(ys[-1], 0), ring(ys[-1] - 0.006, -0.02)], "hair", "#B0B0B0", n, arc=(math.pi - spread, math.pi + spread))


def hair_shaggy():
    m = _hair("shaggy", 3); hair(m, lambda t: 0.947 - 0.075 * _c(t) - 0.045 * _b(t) - 0.03 * _side(t, 0.9, 1.35)); return m
def hair_crop():
    m = _hair("crop", 5); hair(m, lambda t: 0.957 - 0.062 * _c(t) - 0.03 * _b(t), thick=0.007, tuft=0.0025); return m
def hair_swept():
    m = _hair("swept", 6); hair(m, lambda t: 0.952 - 0.07 * _c(t) - 0.03 * _b(t) + 0.016 * math.sin(t), thick=0.016, tuft=0.005, top=1.012)
    return m
def hair_shoulder():
    m = _hair("shoulder", 7); hair(m, lambda t: 0.952 - 0.07 * _c(t), thick=0.011); locks(m, 0.775, spread=1.75, n=12); return m
def hair_balding():
    m = _hair("balding", 8); m.as_(HAIR, BODY)
    g = lambda y, e: (0, y, skull(y)[2], skull(y)[0] + e, skull(y)[1] + e)
    m.loft([g(0.862, 0.002), g(0.868, 0.013), g(0.895, 0.014), g(0.925, 0.011), g(0.942, 0.001)], "hair", "#EDEDED", 14, arc=(1.45, math.tau - 1.45), paint=lambda k, i: [0.86 if i % 2 else 1.05] * 3)
    return m
def hair_topknot():
    m = _hair("topknot", 9); hair(m, lambda t: 0.96 - 0.07 * _c(t) - 0.025 * _b(t), thick=0.007, tuft=0.0035)
    m.as_(HAIR); m.ball(0, 1.036, -0.036, 0.027, 0.024, 0.027, "hair", "#E4E4E4", 8, 4); m.as_(OWN); m.rod((0, 1.008, -0.026), (0, 1.022, -0.032), 0.021, "leather", "#8E3B2C", 8); return m
def hair_long():
    m = _hair("long", 10); hair(m, lambda t: 0.955 - 0.07 * _c(t) + 0.008 * math.cos(2 * t), thick=0.012, tuft=0.003); locks(m, 0.60, spread=1.72, out=0.02, n=14, curl=0.002); return m
def hair_wavy():
    m = _hair("wavy", 11); hair(m, lambda t: 0.958 - 0.08 * _c(t), thick=0.017, tuft=0.006); locks(m, 0.68, spread=1.8, out=0.034, n=13, curl=0.009); return m
def hair_bob():
    m = _hair("bob", 12); hair(m, lambda t: 0.944 - 0.012 * _c(t) - 0.03 * _side(t, 0.85, 3.2), thick=0.013, tuft=0.0025); locks(m, 0.825, spread=2.15, out=0.03, n=16); return m
def _plait(m, pts, r):
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        m.as_(HAIR); c = (V(a) + V(b)) / 2; h = (V(a) - V(b)).length
        for s in (-1, 1): m.ball(c.x + s * r * 0.35, c.y + s * h * 0.12, c.z, r * 0.72, h * 0.62, r * 0.75, "hair", "#F0F0F0" if s > 0 else "#D2D2D2", 6, 3)
def hair_braid():
    m = _hair("braid", 13); hair(m, lambda t: 0.958 - 0.07 * _c(t) - 0.03 * _b(t), thick=0.01, tuft=0.0025)
    _plait(m, [(0, 0.875 - i * 0.032, -0.09 - 0.022 * min(1, i / 2)) for i in range(10)], 0.021); m.as_(OWN); m.rod((0, 0.588, -0.112), (0, 0.575, -0.112), 0.013, "weave", "#B8483C", 7)
    m.as_(HAIR); m.rod((0, 0.575, -0.112), (0, 0.54, -0.11), 0.011, "hair", WHITE, 6, 0.003); return m
def hair_plaits():
    m = _hair("plaits", 14); hair(m, lambda t: 0.958 - 0.072 * _c(t) - 0.02 * _b(t), thick=0.01, tuft=0.002)
    for s in (-1, 1):
        _plait(m, [(s * (0.082 + 0.012 * min(1, i / 2)), 0.875 - i * 0.03, 0.012 + 0.052 * min(1, i / 3)) for i in range(7)], 0.0175); m.as_(OWN); m.rod((s * 0.094, 0.69, 0.064), (s * 0.094, 0.678, 0.064), 0.011, "weave", "#4F7FA8", 6)
        m.as_(HAIR); m.rod((s * 0.094, 0.678, 0.064), (s * 0.094, 0.65, 0.064), 0.009, "hair", WHITE, 5, 0.002)
    return m
def hair_bun():
    m = _hair("bun", 15); hair(m, lambda t: 0.96 - 0.072 * _c(t) - 0.03 * _b(t), thick=0.0095, tuft=0.0022)
    m.as_(HAIR); m.ball(0, 0.965, -0.108, 0.036, 0.034, 0.03, "hair", "#E4E4E4", 9, 5); m.as_(OWN); m.rod((-0.05, 0.985, -0.112), (0.05, 0.95, -0.112), 0.004, "wood", "#8A6238", 5); return m
def hair_pony():
    m = _hair("pony", 16); hair(m, lambda t: 0.958 - 0.07 * _c(t) - 0.03 * _b(t), thick=0.0095, tuft=0.0025)
    m.as_(OWN); m.rod((0, 0.958, -0.098), (0, 0.962, -0.112), 0.018, "leather", "#6A4326", 7); m.as_(HAIR)
    p = [(0.962, -0.11, 0.017), (0.945, -0.138, 0.024), (0.89, -0.148, 0.027), (0.82, -0.142, 0.024), (0.75, -0.13, 0.016), (0.70, -0.122, 0.003)]
    for (y0, z0, r0), (y1, z1, r1) in zip(p, p[1:]): m.rod((0, y0, z0), (0, y1, z1), r0, "hair", "#E8E8E8", 7, r1)
    return m


# --- beards ---
def beard_full(): kit.R.seed(5); m = Person("beard_full"); beard(m, 0.782, 1.05); return m
def beard_short(): kit.R.seed(6); m = Person("beard_short"); beard(m, 0.806, 0.98); return m
def beard_moustache():
    kit.R.seed(7); m = Person("beard_moustache"); m.as_(HAIR, BODY)
    for s in (-1, 1): m.rod((0, 0.874, 0.0845), (s * 0.034, 0.866, 0.0785), 0.0078, "hair", "#EDEDED", 6, 0.005); m.rod((s * 0.034, 0.866, 0.0785), (s * 0.05, 0.874, 0.068), 0.005, "hair", "#EDEDED", 5, 0.001)
    return m
def beard_dwarf():
    kit.R.seed(8); m = Person("beard_dwarf"); m.as_(HAIR, BODY)
    m.loft([(0, 0.665, 0.098, 0.012, 0.008), (0, 0.70, 0.094, 0.04, 0.02), (0, 0.755, 0.082, 0.062, 0.03), (0, 0.80, 0.058, 0.072, 0.042), (0, 0.835, 0.03, 0.074, 0.056), (0, 0.86, 0.012, 0.077, 0.072), (0, 0.888, 0.0, 0.082, 0.077)], "hair", "#E4E4E4", 12, arc=(-1.8, 1.8), ends=(True, False), paint=lambda k, i: [0.84 if i % 2 else 1.06] * 3)
    for s in (-1, 1):
        m.as_(HAIR); m.rod((0, 0.875, 0.09), (s * 0.05, 0.855, 0.086), 0.0115, "hair", WHITE, 6, 0.009)
        _plait(m, [(s * 0.056, 0.85 - i * 0.026, 0.088 + 0.012 * min(1, i / 2)) for i in range(6)], 0.0135); m.as_(OWN); m.rod((s * 0.056, 0.722, 0.1), (s * 0.056, 0.706, 0.1), 0.0115, "metal", BRASS, 7)
    return m


# --- headgear for work and weather ---
def hat_straw():
    kit.R.seed(9); m = Person("hat_straw"); m.as_(OWN, BODY)
    m.loft([(0, 0.962, -0.004, 0.10, 0.107), (0, 0.948, -0.004, 0.172, 0.178), (0, 0.953, -0.004, 0.174, 0.18), (0, 0.968, -0.004, 0.104, 0.112), (0, 1.0, -0.004, 0.099, 0.106), (0, 1.04, -0.004, 0.08, 0.086), (0, 1.056, -0.004, 0.0, 0.0)], "thatch", "#D9B765", 18)
    m.loft([(0, 0.968, -0.004, 0.105, 0.113), (0, 0.97, -0.004, 0.108, 0.116), (0, 0.986, -0.004, 0.1065, 0.1145), (0, 0.988, -0.004, 0.1, 0.107)], "weave", "#8E3B2C", 18); return m
def hat_band():
    kit.R.seed(9); m = Person("hat_band"); m.as_(OWN, BODY)
    g = lambda y, e: (0, y, skull(y)[2], skull(y)[0] + e, skull(y)[1] + e)
    m.loft([g(0.942, 0.012), g(0.944, 0.0225), g(0.957, 0.0225), g(0.96, 0.012)], "weave", "#8E3B2C", 16); return m
def hat_scarf():
    """A headscarf in the colour of the clothes, knotted at the nape."""
    kit.R.seed(10); m = Person("hat_scarf"); m.as_(CLOTH, BODY)
    hair(m, lambda t: 0.956 - 0.085 * _c(t) - 0.02 * _b(t), thick=0.021, tuft=0.0015, top=1.022, color="#EDEDED")
    m.info = [(CLOTH, BODY)] * len(m.info); m.mat = ["weave"] * len(m.mat)
    m.as_(CLOTH); m.ball(0, 0.862, -0.112, 0.015, 0.012, 0.012, "weave", "#DADADA", 6, 3)
    for s in (-1, 1): m.poly([(0, 0.862, -0.114), (s * 0.03, 0.80, -0.118), (s * 0.006, 0.795, -0.12)], "weave", rgb("#DDDDDD"), want=V((0, 0, -1)))
    return m


# --- the other tools ---
def _tool(name): kit.R.seed(1); build("m"); m = Person("tool_" + name); m.as_(OWN, HELD_R); return m
HX = -0.152
def _haft(m, back, front, r=0.0112, color="#8A6238"): m.rod((HX, HAND, -back), (HX, HAND, front), r, "wood", color, 7, r * 0.88)


def _blade(m, outline, thick, color="#B4BCC6", edge="#DDE3EA"):
    """A flat blade across x, given in (y, z); its last side is the cutting edge."""
    mid = sum((V((0, y, z)) for y, z in outline), V((0, 0, 0))) / len(outline)
    for s in (-1, 1): m.poly([(HX + s * (thick if 0 < i < len(outline) - 1 or len(outline) < 4 else thick * 0.25), y, z) for i, (y, z) in enumerate(outline)], "metal", rgb(color), want=V((s, 0, 0)))
    for (y0, z0), (y1, z1) in zip(outline, [*outline[1:], outline[0]]):
        m.poly([(HX - thick, y0, z0), (HX + thick, y0, z0), (HX + thick, y1, z1), (HX - thick, y1, z1)], "metal", rgb(edge), want=V((0, (y0 + y1) / 2, (z0 + z1) / 2)) - mid)


def tool_axe():
    m = _tool("axe"); _haft(m, 0.08, 0.29)
    _blade(m, [(HAND - 0.112, 0.196), (HAND + 0.016, 0.224), (HAND + 0.016, 0.268), (HAND - 0.112, 0.306), (HAND - 0.122, 0.25)], 0.0065)
    m.block((0.03, 0.045, 0.046), (HX, HAND + 0.005, 0.246), "metal", IRON, chamfer=0.006); return m
def tool_pick():
    m = _tool("pick"); _haft(m, 0.08, 0.29); m.block((0.032, 0.04, 0.04), (HX, HAND, 0.262), "metal", IRON, chamfer=0.006)
    horn(m, [(HX, HAND - 0.01, 0.262), (HX, HAND - 0.085, 0.255), (HX, HAND - 0.15, 0.225)], [0.017, 0.013, 0.002], "#A9B2BC", 6); horn(m, [(HX, HAND + 0.01, 0.262), (HX, HAND + 0.08, 0.255), (HX, HAND + 0.13, 0.232)], [0.017, 0.013, 0.004], "#A9B2BC", 6); return m
def tool_hoe():
    m = _tool("hoe"); _haft(m, 0.16, 0.41); m.rod((HX, HAND, 0.385), (HX, HAND, 0.415), 0.016, "metal", IRON, 7)
    m.block((0.098, 0.085, 0.008), (HX, HAND - 0.058, 0.392), "metal", "#A9B2BC", axes=[(1, 0, 0), (0, 1, 0.25), (0, -0.25, 1)], chamfer=0, by=0.03, taper=0.72); return m
def tool_stick():
    m = _tool("stick"); p = [(HX, HAND, -0.06), (HX + 0.006, HAND, 0.12), (HX - 0.005, HAND, 0.3), (HX, HAND, 0.45)]
    for a, b in zip(p, p[1:]): m.rod(a, b, 0.0112, "wood", "#7A5636", 6)
    m.ball(HX, HAND, -0.066, 0.018, 0.018, 0.016, "wood", "#6B4A2E", 7, 3); return m
def tool_staff():
    m = _tool("staff"); m.rod((HX, HAND, -0.42), (HX, HAND, 0.47), 0.0118, "wood", "#6B4B34", 7, 0.0135)
    for z in (-0.02, 0.36, 0.45): m.rod((HX, HAND, z), (HX, HAND, z + 0.02), 0.0165, "metal", BRASS, 8)
    for i in range(3):
        t = i / 3 * math.tau; c, s = math.cos(t), math.sin(t)
        horn(m, [(HX, HAND, 0.46), (HX + c * 0.034, HAND + s * 0.034, 0.495), (HX + c * 0.038, HAND + s * 0.038, 0.54), (HX + c * 0.016, HAND + s * 0.016, 0.59)], [0.01, 0.0085, 0.007, 0.002], "#7A5636", 5)
    a, b, ring = V((HX, HAND, 0.488)), V((HX, HAND, 0.578)), [V((HX + math.cos(i / 6 * math.tau) * 0.024, HAND + math.sin(i / 6 * math.tau) * 0.024, 0.532)) for i in range(6)]
    for i in range(6):
        for e in (a, b): m.poly([ring[i], ring[(i + 1) % 6], e], "glow", vary("#B78CFF", 0.2), want=(ring[i] + ring[(i + 1) % 6]) / 2 - V((HX, HAND, 0.532)) + (e - V((HX, HAND, 0.532))) * 0.3)
    return m
def tool_sword():
    m = _tool("sword"); m.rod((HX, HAND, -0.045), (HX, HAND, 0.036), 0.0105, "leather", "#4A2F1C", 7); m.ball(HX, HAND, -0.055, 0.016, 0.016, 0.014, "metal", BRASS, 8, 4)
    m.block((0.016, 0.105, 0.017), (HX, HAND, 0.044), "metal", BRASS, chamfer=0.004)
    tip = V((HX, HAND, 0.47))
    for s in (-1, 1):
        for q in (-1, 1):
            e = [V((HX, HAND + q * 0.019, 0.052)), V((HX, HAND + q * 0.0155, 0.42))]; c = [V((HX + s * 0.005, HAND, 0.052)), V((HX + s * 0.0042, HAND, 0.42))]
            col = rgb("#DDE3EA" if s * q > 0 else "#A9B2BC"); m.poly([e[0], e[1], c[1], c[0]], "metal", col, want=V((s, q * 0.3, 0))); m.poly([e[1], tip, c[1]], "metal", col, want=V((s, q * 0.3, 0)))
    return m
def tool_bow():
    """Carried level beside the leg; once the arm is raised it stands upright, ready to shoot."""
    m = _tool("bow"); m.as_(OWN, HELD_L); x = 0.152
    p = [V((x, HAND + 0.098 * (abs(k) / 5) ** 1.7 - (0.018 if abs(k) == 5 else 0), k / 5 * 0.29)) for k in range(-5, 6)]
    for a, b, k in zip(p, p[1:], range(-5, 5)): m.rod(a, b, 0.0125 - abs(k) * 0.0013, "wood", "#8E5E34", 6, 0.0125 - abs(k + 1) * 0.0013)
    m.rod((x, HAND, -0.036), (x, HAND, 0.036), 0.0145, "leather", "#4A2F1C", 7); m.rod(p[0], p[-1], 0.0018, "weave", "#EFE6CC", 3); return m
def tool_book():
    m = _tool("book"); m.as_(OWN, BODY); y = 0.585
    for s in (-1, 1):
        ax = [(1, s * 0.16, 0), (-s * 0.16, 1, 0.0), (0, 0, 1)]
        m.block((0.125, 0.007, 0.155), (s * 0.063, y + 0.004, 0.235), "leather", "#7A3B4E", axes=ax, chamfer=0); m.block((0.114, 0.014, 0.14), (s * 0.059, y + 0.0145, 0.235), "weave", "#F3EAD2", axes=ax, chamfer=0)
        for k in range(6): m.block((0.085, 0.001, 0.005), (s * 0.062, y + 0.0225 + 0.0005, 0.182 + k * 0.021), "weave", "#8A7A66", axes=ax, chamfer=0)
    return m
def tool_basket():
    """Hangs from the left hand."""
    m = _tool("basket"); m.as_(OWN, HELD_L); x, z = 0.186, 0.012
    m.loft([(x, 0.215, z, 0.058, 0.066), (x, 0.24, z, 0.072, 0.08), (x, 0.285, z, 0.084, 0.092), (x, 0.31, z, 0.088, 0.097), (x, 0.318, z, 0.092, 0.101), (x, 0.322, z, 0.08, 0.088), (x, 0.30, z, 0.074, 0.082)], "thatch", "#B98C54", 14, ends=(True, False), paint=lambda k, i: [0.8 if (k + i) % 2 else 1.08] * 3)
    p = [(x, 0.31, z - 0.092), (x - 0.012, 0.375, z - 0.076), (x - 0.03, 0.42, z - 0.03), (x - 0.03, 0.42, z + 0.03), (x - 0.012, 0.375, z + 0.076), (x, 0.31, z + 0.092)]
    for a, b in zip(p, p[1:]): m.rod(a, b, 0.0075, "thatch", "#A47C4E", 5)
    for i, (dx, dz) in enumerate(((-0.036, 0.0), (0.034, 0.022), (0.0, -0.045), (0.006, 0.05), (0.03, -0.03), (-0.02, 0.035), (0.0, 0.0))): m.ball(x + dx, 0.322 + (0.016 if i == 6 else 0), z + dz, 0.027, 0.025, 0.027, "leather", ("#C8453B", "#8DB04B", "#E0A92F", "#B94F3E", "#C8453B", "#D98A3A", "#A8382F")[i], 7, 4)
    return m
def tool_pack():
    m = _tool("pack"); m.as_(OWN, BODY)
    m.loft([(0, 0.535, -0.128, 0.07, 0.034), (0, 0.55, -0.13, 0.085, 0.047), (0, 0.64, -0.134, 0.088, 0.052), (0, 0.70, -0.13, 0.082, 0.046), (0, 0.73, -0.126, 0.06, 0.032)], "leather", "#8A6A44", 12, ends=(True, True), power=3)
    m.loft([(0, 0.668, -0.135, 0.089, 0.056), (0, 0.70, -0.132, 0.09, 0.055), (0, 0.735, -0.127, 0.07, 0.042), (0, 0.744, -0.124, 0.03, 0.02)], "leather", "#5E4228", 12, ends=(False, True), power=3)
    for x in (-0.04, 0.04): m.block((0.014, 0.075, 0.006), (x, 0.655, -0.188), "leather", "#3E2819", chamfer=0); m.block((0.018, 0.016, 0.006), (x, 0.63, -0.191), "metal", BRASS, chamfer=0)
    m.rod((-0.1, 0.775, -0.122), (0.1, 0.775, -0.122), 0.036, "weave", "#9E4F3C", 10)
    for x in (-0.06, 0.06): m.rod((x - 0.007, 0.775, -0.122), (x + 0.007, 0.775, -0.122), 0.0385, "leather", "#3E2819", 10)
    for s in (-1, 1):
        q = [(s * 0.055, 0.725, -0.09), (s * 0.066, 0.796, -0.01), (s * 0.075, 0.755, 0.069), (s * 0.085, 0.66, 0.085), (s * 0.11, 0.57, 0.03), (s * 0.08, 0.56, -0.09)]
        for a, b in zip(q, q[1:]): m.rod(a, b, 0.0085, "leather", "#5E4228", 5)
    return m
def hair_helmed():
    """What shows of long hair under a helmet."""
    m = _hair("helmed", 18); locks(m, 0.765, top=0.93, spread=1.7, n=12); return m
