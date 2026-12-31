"""Building blocks for the Prometheus models. Coordinates are those of the game: x right, y up, z to the front. One unit is one tile."""
import math, random, os, sys, time
import bpy
from mathutils import Vector as V, Matrix, Quaternion

SURF = {"cloth": 9, "glow": 7}  # Only these two mean something to the game: cloth stirs in the wind, glow shines.
UP = V((0, 1, 0))
R = random.Random(7)


def rgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]


def vary(color, by=0.12, hue=0.03):
    c = rgb(color) if isinstance(color, str) else list(color)
    k = 1 + R.uniform(-by, by)
    return [max(0.0, x * k * (1 + R.uniform(-hue, hue))) for x in c]


FINE = 0.0075  # Worn edges smaller than this cost triangles that nobody notices on the map.


class Model:
    def __init__(self, name):
        self.name = name
        self.v, self.f, self.mat, self.col, self.loc = [], [], [], [], []
        self.m = Matrix.Identity(4)
        self.tint, self.tints, self.only_roofs = 1.0, [], False  # Does the settlement's colour apply to this part?

    # --- moving groups ---
    def at(self, x=0, y=0, z=0, turn=0.0, tilt=None):
        model, before = self, self.m
        class Moved:
            def __enter__(s):
                model.m = before @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(turn, 4, "Y") @ (tilt or Matrix.Identity(4))
            def __exit__(s, *a):
                model.m = before
        return Moved()

    def poly(self, pts, mat, color, loc=None, want=None):
        """`want`: the direction this face looks in. Its corners are put in the right order for that."""
        n, loc = len(self.v), loc or pts
        if want is not None:
            a = V((0, 0, 0))
            for p, q in zip(pts, [*pts[1:], pts[0]]):
                a += V(p).cross(V(q))
            if a.dot(want) < 0:
                pts, loc = pts[::-1], loc[::-1]
        self.v += [self.m @ V(p) for p in pts]
        self.f.append(tuple(range(n, n + len(pts))))
        self.mat.append(mat)
        self.tints.append(self.tint if not self.only_roofs or mat in ("tile", "thatch", "cloth") else 0.0)
        self.col.append(color)
        self.loc.append([tuple(q) for q in loc])

    # --- shapes ---
    def block(self, size, center, mat, color, axes=None, chamfer=None, jitter=0.0, skip=(), by=0.1, taper=1.0):
        """A box with worn edges. `axes`: its own x, y, z directions. `skip`: sides nobody sees, such as "-z"."""
        w, h, d = (s / 2 for s in size)
        ax = [V(a).normalized() for a in axes] if axes else [V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))]
        c = V(center)
        k = min(chamfer if chamfer is not None else 0.12 * min(size), 0.45 * min(size))
        if k < FINE:
            k = 0.0
        color, shift = vary(color, by), V((R.uniform(0, 50), R.uniform(0, 50), R.uniform(0, 50)))
        off = {(i, j, l): V((R.uniform(-jitter, jitter), R.uniform(-jitter, jitter), R.uniform(-jitter, jitter))) for i in (-1, 1) for j in (-1, 1) for l in (-1, 1)}
        def p(sx, sy, sz, cut):  # The corner (sx, sy, sz), on the side whose axis is `cut`.
            q = [sx * w * (taper if sy > 0 else 1), sy * h, sz * d * (taper if sy > 0 else 1)]
            for a in range(3):
                if a != cut:
                    q[a] -= (sx, sy, sz)[a] * k
            return V(q) + off[(sx, sy, sz)]
        def put(pts, col):
            world = [c + ax[0] * q.x + ax[1] * q.y + ax[2] * q.z for q in pts]
            self.poly(world, mat, col, [q + shift for q in pts], want=sum(world, V((0, 0, 0))) / len(world) - c)
        light = [min(1, x * 1.22) for x in color]
        S = (-1, 1)
        names = {(a, s): f"{'-' if s < 0 else '+'}{'xyz'[a]}" for a in range(3) for s in S}
        gone = {n for n in names if names[n] in skip}
        for a in range(3):
            b, e = [(1, 2), (2, 0), (0, 1)][a]
            for s in S:
                if (a, s) in gone:
                    continue
                pts = []
                for sb, se in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    q = [0, 0, 0]
                    q[a], q[b], q[e] = s, sb, se
                    pts.append(p(*q, a))
                put(pts if s > 0 else pts[::-1], color)
        if k <= 0.0005:
            return
        for a in range(3):  # Edges that run along a.
            b, e = [(1, 2), (2, 0), (0, 1)][a]
            for sb in S:
                for se in S:
                    if (b, sb) in gone or (e, se) in gone:
                        continue
                    q = [[0, 0, 0], [0, 0, 0]]
                    for i, s in enumerate(S):
                        q[i][a], q[i][b], q[i][e] = s, sb, se
                    pts = [p(*q[0], b), p(*q[1], b), p(*q[1], e), p(*q[0], e)]
                    put(pts if sb * se < 0 else pts[::-1], light)
        for x in S:
            for y in S:
                for z in S:
                    if {(0, x), (1, y), (2, z)} & gone:
                        continue
                    pts = [p(x, y, z, 0), p(x, y, z, 1), p(x, y, z, 2)]
                    put(pts if x * y * z > 0 else pts[::-1], light)

    def beam(self, a, b, thick, mat="wood", color="#5A3E29", deep=None, face=None, bend=0.0, **more):
        """A timber from a to b, a little crooked when `bend` is set."""
        a, b = V(a), V(b)
        parts = 3 if bend else 1
        d = (b - a).normalized()
        side = d.cross(V(face) if face else (UP if abs(d.y) < 0.9 else V((0, 0, 1)))).normalized()
        out = side.cross(d).normalized()
        off = (side * R.uniform(-1, 1) + out * R.uniform(-0.2, 0.4)) * bend
        pts = [a + (b - a) * (i / parts) + off * math.sin(math.pi * i / parts) for i in range(parts + 1)]
        tone = vary(color, 0.12)
        for p, q in zip(pts, pts[1:]):
            e = (q - p).normalized()
            s2 = e.cross(out).normalized()
            self.block(((q - p).length + (thick * 0.1 if parts > 1 else 0), deep or thick, thick), (p + q) / 2, mat, tone, axes=(e, s2.cross(e), s2), **{"by": 0.02, **more})

    def lathe(self, points, sides, x, y, z, mat, color, wobble=0.0, cap=True, by=0.08, phase=0.0, per_side=0.0):
        col = vary(color, by)
        ring = [[V((x + math.cos(t) * r * w, y + h, z + math.sin(t) * r * w)) for i in range(sides) for t in [phase + i / sides * math.tau] for w in [1 + R.uniform(-wobble, wobble)]] for r, h in points]
        tones = [[c * (1 + R.uniform(-per_side, per_side)) for c in col] for _ in range(sides)]
        for lo, hi, (r0, h0), (r1, h1) in zip(ring, ring[1:], points, points[1:]):
            for i in range(sides):
                j = (i + 1) % sides
                pts = [lo[i], hi[i], hi[j], lo[j]]
                if r0 < 1e-5: pts = [lo[i], hi[i], hi[j]]
                if r1 < 1e-5: pts = [lo[i], hi[i], lo[j]]
                out = V((math.cos(phase + (i + 0.5) / sides * math.tau), 0, math.sin(phase + (i + 0.5) / sides * math.tau)))
                self.poly(pts, mat, tones[i], want=out * (h1 - h0) - UP * (r1 - r0))
        if cap and points[-1][0] > 1e-5:
            self.poly(ring[-1], mat, col, want=UP)

    def rod(self, a, b, r, mat, color, sides=6, r2=None):
        """A round bar between two points."""
        a, b = V(a), V(b)
        d = (b - a).normalized()
        s = d.cross(UP if abs(d.y) < 0.9 else V((1, 0, 0))).normalized()
        t = s.cross(d)
        col = vary(color, 0.08)
        rings = [[p + (s * math.cos(k) + t * math.sin(k)) * q for i in range(sides) for k in [i / sides * math.tau]] for p, q in ((a, r), (b, r2 if r2 is not None else r))]
        L = (b - a).length
        for i in range(sides):
            j = (i + 1) % sides
            self.poly([rings[0][i], rings[0][j], rings[1][j], rings[1][i]], mat, col, [(0, i * r, 0), (0, i * r + r, 0), (L, i * r + r, 0), (L, i * r, 0)], want=(rings[0][i] + rings[0][j]) / 2 - a)
        self.poly(rings[0], mat, [c * 1.25 for c in col], want=-d)
        self.poly(rings[1], mat, [c * 1.25 for c in col], want=d)

    def rock(self, r, x, y, z, mat, color, squash=0.7, rough=0.2):
        lat = 4
        rings = []
        for i in range(1, lat):
            a = math.pi * i / lat
            rings.append([V((x + math.sin(a) * math.cos(t) * r * w, y + math.cos(a) * r * squash * w, z + math.sin(a) * math.sin(t) * r * w)) for j in range(6) for t in [j / 6 * math.tau + i * 0.4] for w in [1 + R.uniform(-rough, rough)]])
        col = vary(color, 0.12)
        top, low, mid = V((x, y + r * squash, z)), V((x, y - r * squash, z)), V((x, y, z))
        def side(pts, c): self.poly(pts, mat, c, want=sum(pts, V((0, 0, 0))) / len(pts) - mid)
        for j in range(6):
            k = (j + 1) % 6
            side([top, rings[0][k], rings[0][j]], [c * R.uniform(0.95, 1.15) for c in col])
            for a, b in zip(rings, rings[1:]):
                side([a[j], a[k], b[k], b[j]], [c * R.uniform(0.9, 1.08) for c in col])
            side([low, rings[-1][j], rings[-1][k]], col)

    def leaves(self, centers, count, size, colors):
        """Foliage: many small folded leaves on round tufts. centers: (x, y, z, radius)."""
        for x, y, z, r in centers:
            for i in range(count):
                n = V((R.gauss(0, 1), R.gauss(0.35, 1), R.gauss(0, 1))).normalized()
                p = V((x, y, z)) + V((n.x, n.y * 0.85, n.z)) * r * R.uniform(0.8, 1.06)
                s = n.cross(V((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0, 1)))).normalized()
                t = (n.cross(s) + n * 0.35).normalized()
                k = size * R.uniform(0.7, 1.25)
                col = vary(R.choice(colors), 0.2)
                col = [c * (0.62 + 0.45 * max(0, n.y * 0.5 + 0.5)) for c in col]
                self.poly([p - s * k * 0.5, p - t * k * 0.6 , p + s * k * 0.5, p + t * k * 0.8], "leaf", col, want=n)

    # --- masonry ---
    def masonry(self, origin, u, n, w, h, color, course=0.042, length=0.085, holes=(), deep=0.016, mortar="#7F776A", curve=None, colors=None, batter=0.0):
        """Courses of single stones on a wall that starts at `origin`, runs along `u` and looks towards `n`. holes: (x0, y0, x1, y1)."""
        u, n, o = V(u).normalized(), V(n).normalized(), V(origin)
        back = -0.004
        lean = lambda y: -n * (batter * y)
        self.poly([o + n * back, o + u * w + n * back, o + u * w + UP * h + n * back + lean(h), o + UP * h + n * back + lean(h)], "stone", rgb(mortar), want=n)
        rows = max(1, round(h / course))
        for i in range(rows):
            y0, y1 = h * i / rows, h * (i + 1) / rows
            x = -R.uniform(0, length * 0.6)
            while x < w - 0.004:
                L = length * R.uniform(0.65, 1.4)
                a, b = max(0, x), min(w, x + L)
                if w - b < length * 0.3: b = w
                x += L
                if b == w: x = w
                spans = [(a, b)]
                for hx0, hy0, hx1, hy1 in holes:
                    if y1 > hy0 + 0.006 and y0 < hy1 - 0.006:
                        spans = [s for p, q in spans for s in ((p, min(q, hx0)), (max(p, hx1), q)) if s[1] - s[0] > 0.012]
                for p, q in spans:
                    g = 0.0035
                    k = deep * R.uniform(0.75, 1.3)
                    c = o + u * ((p + q) / 2) + UP * ((y0 + y1) / 2) + n * (k / 2 - 0.004) + lean((y0 + y1) / 2)
                    self.block((q - p - g, y1 - y0 - g, k), c, "stone", R.choice(colors) if colors else color, axes=(u, UP, u.cross(UP)) if u.cross(UP).dot(n) > 0 else (-u, UP, (-u).cross(UP)),
                               chamfer=0.0055, jitter=0.0022, skip=("-z",), by=0.17)

    def quoins(self, x, z, sx, sz, h, color, size=0.06, y=0.0, batter=0.0):
        """Large corner stones, long and short in turn."""
        rows = max(1, round(h / (size * 0.92)))
        for i in range(rows):
            a, b = (size * 1.5, size * 0.95) if i % 2 else (size * 0.95, size * 1.5)
            yy = y + h * (i + 0.5) / rows
            q = batter * (yy - y)
            self.block((a, h / rows - 0.004, b), (x - sx * (a / 2 - 0.013) - sx * q, yy, z - sz * (b / 2 - 0.013) - sz * q), "stone", color, chamfer=0.007, jitter=0.002, by=0.12)

    # --- roofs ---
    def shingles(self, surface, rows, cols, colors, lift=0.012, thick=0.009, overlap=1.55, trim=lambda v: (0.0, 1.0), wear=0.012, mat="tile"):
        """Single tiles on `surface(u, v)`: u from 0 to 1 along the eaves, v from 0 at the eaves to 1 at the ridge."""
        def frame(u, v):
            p, e = surface(u, v), 0.004
            du, dv = surface(min(1, u + e), v) - surface(max(0, u - e), v), surface(u, min(1, v + e)) - surface(u, max(0, v - e))
            return p, du.normalized(), dv.normalized(), (lambda c: c if c.y > 0 else -c)(du.cross(dv).normalized())
        for i in range(rows):
            v0 = i / rows
            lo, hi = trim(v0)
            n = max(1, round(cols * (hi - lo)))
            for j in range(-1 if i % 2 else 0, n):
                a, b = lo + (hi - lo) * (j + (0.5 if i % 2 else 0)) / n, lo + (hi - lo) * (j + 1 + (0.5 if i % 2 else 0)) / n
                a, b = max(lo, a), min(hi, b)
                if b - a < (hi - lo) / n * 0.25:
                    continue
                v1 = min(1.0, v0 + overlap / rows)
                lo1, hi1 = trim(min(v1, 0.999))
                drop = R.uniform(-1, 1) * wear
                A, s, t, nn = frame(a, v0); B = surface(b, v0)
                C, D = surface(min(b, max(hi1, lo1 + 0.001)), v1), surface(max(a, min(lo1, hi1 - 0.001)), v1)
                soft = mat == "thatch"  # Straw runs into its neighbours; tiles stand apart.
                gap = (B - A) * (-0.04 if soft else 0.03)
                A, B, C, D = A + gap - t * drop, B - gap - t * drop * R.uniform(0.5, 1), C - gap, D + gap
                up = nn * (lift + R.uniform(0, 0.004))
                mid0, mid1 = (A + B) / 2 + up * (1.05 if soft else 1.35) - t * 0.004, (C + D) / 2 + nn * 0.004
                A2, B2, C2, D2 = A + up, B + up, C + nn * 0.001, D + nn * 0.001
                col = vary(R.choice(colors), *((0.05, 0.02) if soft else (0.16, 0.05)))
                edge, dark, sh = [c * (0.8 if soft else 1.18) for c in col], [c * (0.85 if soft else 0.55) for c in col], V((R.uniform(0, 50), R.uniform(0, 50), 0))
                loc = lambda *q: [(sh.x + (p - A).dot(s), sh.y + (p - A).dot(t), 0) for p in q]
                self.poly([A2, mid0, mid1, D2], mat, col, loc(A2, mid0, mid1, D2), want=nn)
                self.poly([mid0, B2, C2, mid1], mat, col, loc(mid0, B2, C2, mid1), want=nn)
                down = -nn * thick
                self.poly([A2 + down, mid0 + down, mid0, A2], mat, edge, want=-t)
                self.poly([mid0 + down, B2 + down, B2, mid0], mat, edge, want=-t)
                self.poly([A2 + down, A2, D2], mat, dark, want=-s)
                self.poly([B2, B2 + down, C2], mat, dark, want=s)

    # --- finishing ---
    def drop_hidden(self, rays=40):
        """Takes away the faces that cannot be seen from anywhere outside: behind stones, under tiles, inside walls."""
        from mathutils.bvhtree import BVHTree
        tree = BVHTree.FromPolygons(self.v, self.f)
        r = random.Random(5)
        keep = []
        for f in self.f:
            pts = [V(self.v[i]) for i in f]
            mid = sum(pts, V((0, 0, 0))) / len(pts)
            n = (pts[1] - pts[0]).cross(pts[2] - pts[0]).normalized()
            seen = False
            for k in range(rays):
                d = V((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1))).normalized()
                if d.dot(n) < 0: d = -d
                if d.y < -0.05: continue  # The camera never looks up from below the ground.
                spot = mid.lerp(pts[k % len(pts)], 0.8 * (k % 3) / 2)
                if tree.ray_cast(spot + n * 0.0006, d)[0] is None:
                    seen = True
                    break
            keep.append(seen)
        for name in ("f", "mat", "col", "loc", "tints"):
            setattr(self, name, [x for x, k in zip(getattr(self, name), keep) if k])

    def finish(self, size=2048, samples=48):
        self.drop_hidden()
        me = bpy.data.meshes.new(self.name)
        conv = lambda p: (p.x, -p.z, p.y)
        me.from_pydata([conv(p) for p in self.v], [], self.f)
        names = sorted(set(self.mat))
        for n in names:
            me.materials.append(material(n))
        me.polygons.foreach_set("material_index", [names.index(m) for m in self.mat])
        col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        loc = me.attributes.new("Loc", "FLOAT_VECTOR", "CORNER")
        surf = me.attributes.new("_SURF", "FLOAT_VECTOR", "POINT")
        cs, ls, ss = [], [], [0.0] * (len(self.v) * 3)
        for face, m, c, l, tint in zip(self.f, self.mat, self.col, self.loc, self.tints):
            for i, q in zip(face, l):
                cs += [*(c(self.v[i]) if callable(c) else c), 1.0]
                ls += q
                ss[i * 3], ss[i * 3 + 1] = SURF.get(m, 0), tint
        col.data.foreach_set("color", cs)
        loc.data.foreach_set("vector", ls)
        surf.data.foreach_set("vector", ss)
        me.validate()
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        tris = sum(len(f) - 2 for f in self.f)
        print(f"MODEL {self.name}: {tris} triangles, {len(self.f)} faces", flush=True)
        return ob


# --- materials: made with nodes, then baked into one picture ---
_made = {}


def material(kind):
    if kind in _made:
        return _made[kind]
    m = bpy.data.materials.new(kind)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    N, L = t.nodes.new, t.links.new
    def node(kind_, **k):
        n = N(kind_)
        for a, b in k.items():
            setattr(n, a, b)
        return n
    def math_(op, a, b=None, c=None):
        n = node("ShaderNodeMath", operation=op)
        for i, x in enumerate((a, b, c)):
            if x is None: continue
            if isinstance(x, (int, float)): n.inputs[i].default_value = x
            else: L(x, n.inputs[i])
        return n.outputs[0]
    def noise(scale, stretch=(1, 1, 1), detail=3.0, where="Loc"):
        a = node("ShaderNodeAttribute", attribute_name=where).outputs["Vector"] if where == "Loc" else node("ShaderNodeNewGeometry").outputs["Position"]
        mp = node("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = stretch
        L(a, mp.inputs["Vector"])
        n = node("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = scale, detail
        L(mp.outputs[0], n.inputs["Vector"])
        return n.outputs[0]
    def between(x, lo, hi, out0, out1):
        n = node("ShaderNodeMapRange")
        for i, k in enumerate((lo, hi, out0, out1)): n.inputs[i + 1].default_value = k
        L(x, n.inputs[0])
        return n.outputs[0]
    def scales(scale):
        n = node("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
        n.inputs["Scale"].default_value = scale
        L(node("ShaderNodeAttribute", attribute_name="Loc").outputs["Vector"], n.inputs["Vector"])
        return between(n.outputs[0], 0.0, 0.16, 0.42, 1.12)
    def spots(scale):
        n = node("ShaderNodeTexVoronoi")
        n.inputs["Scale"].default_value = scale
        L(node("ShaderNodeAttribute", attribute_name="Loc").outputs["Vector"], n.inputs["Vector"])
        return between(n.outputs["Distance"], 0.24, 0.36, 0.4, 1.05)
    base = node("ShaderNodeAttribute", attribute_name="Col").outputs["Color"]
    tone = {
        "stone": lambda: math_("MULTIPLY", between(noise(38), 0.3, 0.7, 0.8, 1.16), between(noise(150), 0.35, 0.7, 0.9, 1.08)),
        "wood": lambda: math_("MULTIPLY", between(noise(60, (0.07, 1, 1), 5), 0.32, 0.68, 0.66, 1.24), between(noise(9), 0.3, 0.7, 0.88, 1.1)),
        "tile": lambda: math_("MULTIPLY", between(noise(45), 0.3, 0.7, 0.8, 1.14), between(noise(6, where="P"), 0.3, 0.7, 0.84, 1.12)),
        "plaster": lambda: math_("MULTIPLY", between(noise(7, where="P"), 0.3, 0.7, 0.88, 1.08), between(noise(70, where="P"), 0.35, 0.65, 0.95, 1.03)),
        "metal": lambda: between(noise(50), 0.3, 0.7, 0.75, 1.25),
        "cloth": lambda: between(noise(90, (1, 0.15, 1)), 0.3, 0.7, 0.85, 1.12),
        "thatch": lambda: between(noise(110, (1, 0.08, 1), 4), 0.3, 0.7, 0.6, 1.3),
        "earth": lambda: between(noise(30, where="P"), 0.3, 0.7, 0.7, 1.2),
        "leaf": lambda: between(noise(80), 0.3, 0.7, 0.9, 1.1),
        "skin": lambda: between(noise(22), 0.3, 0.7, 0.94, 1.05),
        "hair": lambda: between(noise(120, (1, 0.1, 1), 4), 0.3, 0.7, 0.62, 1.2),
        "leather": lambda: math_("MULTIPLY", between(noise(30), 0.3, 0.7, 0.8, 1.15), between(noise(140), 0.35, 0.65, 0.92, 1.06)),
        "weave": lambda: math_("MULTIPLY", between(noise(26, (1, 0.12, 1), 2), 0.3, 0.7, 0.8, 1.1), between(noise(160), 0.35, 0.65, 0.95, 1.04)),
        "fur": lambda: math_("MULTIPLY", between(noise(55, (1, 1, 0.16), 4), 0.3, 0.7, 0.72, 1.18), between(noise(9), 0.3, 0.7, 0.9, 1.08)),
        "spots": lambda: math_("MULTIPLY", spots(11), between(noise(55, (1, 1, 0.16), 4), 0.3, 0.7, 0.78, 1.16)),
        "rock": lambda: math_("MULTIPLY", math_("MULTIPLY", between(noise(12), 0.3, 0.7, 0.75, 1.2), between(noise(70), 0.35, 0.7, 0.85, 1.12)), scales(5)),
        "scales": lambda: math_("MULTIPLY", scales(17), between(noise(8), 0.3, 0.7, 0.8, 1.15)),
        "hide": lambda: math_("MULTIPLY", between(noise(14), 0.3, 0.7, 0.8, 1.14), between(noise(70, (1, 1, 0.3)), 0.35, 0.65, 0.9, 1.07)),
        "mail": lambda: between(noise(190, (1, 1.6, 1), 1), 0.38, 0.62, 0.5, 1.35),
        "glow": lambda: between(noise(26, where="P"), 0.3, 0.7, 0.85, 1.2),
    }[kind]()
    def ao(dist, low, power=1.0):
        a = node("ShaderNodeAmbientOcclusion", samples=16)
        a.inputs["Distance"].default_value = dist
        return between(math_("POWER", a.outputs["AO"], power), 0, 1, low, 1.0)
    if kind != "glow":
        tone = math_("MULTIPLY", tone, math_("MULTIPLY", ao(0.045, 0.42), ao(0.22, 0.5)))
    mul = node("ShaderNodeVectorMath", operation="SCALE")
    L(base, mul.inputs[0]); L(tone, mul.inputs["Scale"])
    out = mul.outputs[0]
    geo = node("ShaderNodeNewGeometry")
    parts = node("ShaderNodeSeparateXYZ"); L(geo.outputs["Position"], parts.inputs[0])
    if kind in ("stone", "plaster", "wood"):  # Splashed earth near the ground.
        dirt = math_("MULTIPLY", between(math_("ADD", parts.outputs["Z"], math_("MULTIPLY", noise(18, where="P"), 0.1)), 0.05, 0.17, 0.55, 0.0), 1.0)
        mix = node("ShaderNodeMix", data_type="RGBA"); L(dirt, mix.inputs[0]); L(out, mix.inputs[6]); mix.inputs[7].default_value = (*rgb("#5E4B33"), 1)
        out = mix.outputs[2]
    if kind in ("stone", "tile"):  # Moss where water stays.
        face = node("ShaderNodeSeparateXYZ"); L(geo.outputs["Normal"], face.inputs[0])
        moss = math_("MULTIPLY", between(noise(5, where="P"), 0.56, 0.7, 0.0, 0.75 if kind == "tile" else 0.6), math_("MULTIPLY", between(face.outputs["Z"], 0.1, 0.7, 0.35, 1.0), between(noise(40, where="P"), 0.4, 0.6, 0.2, 1.0)))
        mix = node("ShaderNodeMix", data_type="RGBA"); L(moss, mix.inputs[0]); L(out, mix.inputs[6]); mix.inputs[7].default_value = (*rgb("#66703A"), 1)
        out = mix.outputs[2]
    em = node("ShaderNodeEmission"); L(out, em.inputs[0])
    o = node("ShaderNodeOutputMaterial"); L(em.outputs[0], o.inputs[0])
    m.use_backface_culling = False
    _made[kind] = m
    return m


def cycles(samples):
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    p = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            p.compute_device_type = kind
            p.get_devices()
            for d in p.devices: d.use = d.type == kind
            s.cycles.device = "GPU"
            break
        except TypeError:
            continue
    s.cycles.samples = samples
    s.cycles.use_denoising = False
    return s


def bake(ob, size, path):
    """Unwraps the model and paints all colours, wear and soft shadows into one picture."""
    t = time.time()
    s = cycles(24)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(50), island_margin=0.0009, area_weight=0.0, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    img = bpy.data.images.new(ob.name, size, size)
    for m in ob.data.materials:
        n = m.node_tree.nodes.new("ShaderNodeTexImage")
        n.image = img
        m.node_tree.nodes.active = n
    s.render.bake.margin = 3
    # A creature's neck moves: keep its shade off the body, and the body's off the neck.
    away = [i for i, a in enumerate(ob.data.attributes["_SURF"].data) if round(a.vector[1]) in (6, 9, 10)] if ob.name.startswith("beast_") else []
    for i in away: ob.data.vertices[i].co.z += 10
    bpy.ops.object.bake(type="EMIT")
    for i in away: ob.data.vertices[i].co.z -= 10
    m = bpy.data.materials.new(ob.name + "_baked")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.9
    n = m.node_tree.nodes.new("ShaderNodeTexImage"); n.image = img
    m.node_tree.links.new(n.outputs[0], b.inputs["Base Color"])
    ob.data.materials.clear()
    ob.data.materials.append(m)
    ob.data.polygons.foreach_set("material_index", [0] * len(ob.data.polygons))
    img.pack()
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_image_format="WEBP", export_image_quality=86, export_attributes=True, export_yup=True, export_animations=False, export_vertex_color="NONE", export_normals=False)
    print(f"BAKED {ob.name}: {os.path.getsize(path) / 1e6:.2f} MB in {time.time() - t:.0f} s", flush=True)


def picture(path, look=(0, 0.42, 0), away=2.6, turn=0.6, high=0.62, px=900, samples=48, spread=30):
    """A quick look at the model in soft daylight."""
    s = cycles(samples)
    s.cycles.use_denoising = True
    if "Sun" not in bpy.data.objects:
        w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True
        w.node_tree.nodes["Background"].inputs[0].default_value = (0.62, 0.75, 1, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 0.75
        sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); sun.data.energy = 3.6; sun.data.angle = 0.03; sun.data.color = (1, 0.92, 0.78)
        sun.rotation_euler = (math.radians(48), 0, math.radians(38)); s.collection.objects.link(sun)
        bpy.ops.mesh.primitive_plane_add(size=30); g = bpy.context.object; gm = bpy.data.materials.new("ground"); gm.use_nodes = True
        gm.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (*rgb("#7D9A54"), 1); g.data.materials.append(gm)
        cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); s.collection.objects.link(cam); s.camera = cam
        s.view_settings.view_transform = "Standard"
    cam = bpy.data.objects["Cam"]
    cam.data.angle = math.radians(spread)
    t = V((look[0], -look[2], look[1]))
    cam.location = t + V((math.sin(turn) * math.cos(high), -math.cos(turn) * math.cos(high), math.sin(high))) * away
    cam.rotation_euler = (t - cam.location).to_track_quat("-Z", "Y").to_euler()
    s.render.resolution_x = s.render.resolution_y = px
    s.render.filepath = path
    bpy.ops.render.render(write_still=True)


def clean():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _made.clear()
