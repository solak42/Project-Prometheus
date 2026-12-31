"""For riders and sailors: the saddled horse, the warship, the stable and the harbour.
What is painted white in slot CLOTH takes the colour of the realm it fights for."""
from beasts import (_Beast, _mix, _ramp, _eye, V, UP, R, rgb, vary, math, kit, BODY, NECK, HEAD, TAIL, WAVE, OWN)
from beasts_wild import _coat, _ear, _legs
from builds import *

R = kit.R
CLOTH = 1
SNOW = "#F4F4F4"


def beast_horse():
    R.seed(31); m = _Beast("beast_horse")
    side, back, belly, dark = "#7A4A2C", "#5E3720", "#8A5A38", "#1E1512"
    m.part(BODY)
    m.tube([(0, .80, -.475, .04, .05), (0, .775, -.45, .11, .12), (0, .745, -.38, .158, .172), (0, .73, -.27, .168, .178), (0, .71, -.13, .166, .172), (0, .70, .02, .172, .182), (0, .705, .15, .166, .192), (0, .73, .26, .142, .19), (0, .765, .335, .1, .15), (0, .80, .39, .05, .08)], "fur", _coat(side, back, belly, .5), 20)
    pull = _ramp((0, .76, .22), (0, 1.0, .42), None)
    m.part(NECK, pull)
    m.tube([(0, .74, .16, .1, .16), (0, .82, .27, .1, .165), (0, .91, .355, .082, .14), (0, 1.01, .43, .066, .112), (0, 1.10, .49, .055, .088), (0, 1.16, .525, .047, .066)], "fur", _coat(side, back, side, .5), 14)
    # The mane falls over the neck from its crest.
    crest = [V(p) for p in ((0, .915, .185), (0, .99, .255), (0, 1.075, .325), (0, 1.155, .395), (0, 1.215, .455), (0, 1.235, .5))]
    for a, b in zip(crest, crest[1:]):
        for k in range(4):
            p = a.lerp(b, k / 4)
            for s in (-1, 1):
                q = p + V((s * R.uniform(.05, .07), -R.uniform(.07, .115), R.uniform(.0, .03))); mid = p.lerp(q, .5) + V((s * .02, .018, 0))
                m.rod(p + V((0, -.012, 0)), mid, .014, "hair", dark, 4, .012); m.rod(mid, q, .012, "hair", dark, 4, .002)
    m.part(HEAD)
    def face(p, n, c):
        c = _mix(c, "#33201A", (p.z - .75) * 7)
        return _mix(c, "#EDE6DA", 1 if abs(p.x) < .017 and n.y > .35 and .58 < p.z < .77 else 0)
    m.tube([(0, 1.185, .47, .035, .045), (0, 1.18, .51, .06, .078), (0, 1.155, .57, .062, .085), (0, 1.11, .64, .049, .066), (0, 1.06, .71, .04, .05), (0, 1.022, .765, .041, .045), (0, 1.0, .80, .036, .037), (0, .99, .815, .018, .02)], "fur", _coat(side, back, side, .5, extra=face), 14)
    for s in (-1, 1):
        _eye(m, s * .058, 1.172, .585, .0145, "#F2EEE6", "#0F0A08"); m.ball(s * .025, 1.012, .802, .008, .008, .005, "skin", "#0C0807", 6, 3)
        _ear(m, (s * .034, 1.235, .487), (s * .046, 1.335, .5), (s * .4, .1, .9), .023, side, "#4A3024")
        # Bridle and reins.
        m.rod((s * .046, 1.245, .5), (s * .052, 1.045, .725), .0065, "leather", "#2F1D13", 5); m.rod((s * .052, 1.045, .725), (s * .062, .955, .40), .005, "leather", "#2F1D13", 5)
        m.ball(s * .052, 1.045, .727, .011, .011, .011, "metal", "#C99A3E", 6, 3)
    m.tube([(0, 1.063, .705, .046, .057), (0, 1.052, .72, .045, .055)], "leather", "#2F1D13", 12, ends=(False, False))
    m.rod((-.045, 1.243, .52), (.045, 1.243, .52), .006, "leather", "#2F1D13", 5)
    for k in range(5): m.rod((R.uniform(-.015, .015), 1.25, .5), (R.uniform(-.03, .03), 1.17 + R.uniform(-.01, .02), .625), .008, "hair", dark, 4, .002)
    leg = lambda p, n: _mix(_mix(side, back, (.6 - p.y) * 2), dark, (.33 - p.y) * 6)
    _legs(m, .092, [(.76, .22, .05, .085), (.66, .215, .06, .09), (.56, .21, .052, .066), (.47, .215, .038, .046), (.385, .225, .031, .035), (.34, .228, .033, .036), (.295, .225, .025, .029), (.15, .222, .022, .026), (.095, .228, .028, .031), (.055, .245, .025, .029)], [(.82, -.34, .05, .1), (.72, -.33, .08, .132), (.61, -.315, .075, .108), (.51, -.325, .053, .07), (.425, -.375, .036, .045), (.365, -.41, .03, .037), (.31, -.41, .027, .032), (.15, -.395, .023, .028), (.095, -.385, .029, .032), (.055, -.367, .026, .03)], leg, hoof="#1C1512")
    m.part(TAIL, _ramp((0, .86, -.45), (0, .70, -.56), None))
    m.tube([(0, .865, -.45, .024, .024), (0, .84, -.51, .033, .03), (0, .73, -.555, .046, .036), (0, .57, -.565, .05, .036), (0, .42, -.555, .036, .027), (0, .32, -.545, .006, .005)], "hair", lambda p, n: rgb(dark), 9)
    # Saddle cloth in the colours of the realm, then the saddle.
    m.part(BODY, None, CLOTH)
    def girth(z): return (.176, .186) if z > -.1 else (.177, .183)
    for z0, z1 in zip((-.19, -.12, -.05, .02, .09), (-.12, -.05, .02, .09, .14)):
        for i in range(12):
            t0, t1 = ((q / 12 - .5) * 3.5 for q in (i, i + 1))
            p = lambda t, z: V((math.sin(t) * girth(z)[0], .706 + math.cos(t) * girth(z)[1] - max(0, -.02 - z) * -.06, z))
            q = [p(t0, z0), p(t1, z0), p(t1, z1), p(t0, z1)]; edge = i in (0, 11)
            m.slot = OWN if edge else CLOTH
            m.poly(q, "weave", rgb("#D9A941") if edge else rgb(SNOW), want=sum(q, V((0, 0, 0))) / 4 - V((0, .7, (z0 + z1) / 2)))
    m.part(BODY)
    m.tube([(0, .893, -.13, .055, .022), (0, .898, -.10, .075, .026), (0, .892, -.03, .06, .022), (0, .9, .04, .05, .026), (0, .915, .062, .03, .02)], "leather", "#5B3820", 12)
    m.tube([(0, .93, -.135, .06, .03), (0, .935, -.12, .058, .032)], "leather", "#3E2414", 10); m.ball(0, .94, .062, .014, .02, .014, "leather", "#3E2414", 7, 4)
    for s in (-1, 1):
        m.rod((s * .085, .895, .02), (s * .19, .64, .045), .006, "leather", "#2F1D13", 5)
        m.rod((s * .19, .64, .045), (s * .19, .61, .015), .005, "metal", "#B4BCC6", 5); m.rod((s * .19, .64, .045), (s * .19, .61, .08), .005, "metal", "#B4BCC6", 5); m.rod((s * .19, .61, .012), (s * .19, .61, .083), .006, "metal", "#B4BCC6", 5)
    m.tube([(0, .70, .015, .178, .188), (0, .70, .04, .178, .189)], "leather", "#3E2414", 18, ends=(False, False))
    m.tube([(0, .755, .265, .147, .187), (0, .765, .285, .142, .182)], "leather", "#3E2414", 16, ends=(False, False))
    return m


def beast_warship():
    """About one tile long, waterline at 0, sailing to +z."""
    R.seed(37); m = _Beast("beast_warship"); m.part(BODY)
    half = .47
    def rail(u): return .078 + .125 * abs(u) ** 2.6  # Height of the side; it sweeps up to both ends.
    def wide(u): return .148 * (1 - abs(u) ** 2.7) ** .72
    def hull(u, v, d=0.0):
        """u: stern -1 to bow 1; v: keel 0 to rail 1."""
        w, top, keel = wide(u), rail(u), -.075 + .11 * abs(u) ** 4
        return V(((w * math.sin(v * math.pi / 2) ** .62 + .004) - d, keel + (top - keel) * (1 - math.cos(v * math.pi / 2)) ** .86, u * half * (.93 + .07 * v)))
    N, M = 22, 8
    browns = ["#7B5030", "#8A5C38", "#6E4629", "#80553A"]
    for s in (-1, 1):
        f = lambda p: V((p.x * s, p.y, p.z))
        for j in range(M):
            tone = vary(browns[j % 4], .06)
            for i in range(N):
                u0, u1 = (2 * q / N - 1 for q in (i, i + 1)); v0, v1 = j / M, (j + 1) / M
                over = V((.0045, 0, 0))  # Each plank laps over the one below.
                q = [hull(u0, v0) + over, hull(u1, v0) + over, hull(u1, v1), hull(u0, v1)]
                c = [t * R.uniform(.94, 1.06) for t in tone]
                m.poly([f(p) for p in q], "wood", c, want=V((s, -.3, 0)))
                m.poly([f(q[0]), f(q[1]), f(hull(u1, v0)), f(hull(u0, v0))], "wood", [t * .7 for t in c], want=V((s * .2, -1, 0)))
                if v1 > .55: m.poly([f(hull(a, b, .012)) for a, b in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))], "wood", [t * .8 for t in c], want=V((-s, .2, 0)))
        for i in range(N):  # Rail.
            u0, u1 = (2 * q / N - 1 for q in (i, i + 1)); m.beam(f(hull(u0, 1, .004)), f(hull(u1, 1, .004)), .015, color="#5A3920", chamfer=0)
        for i in range(7):  # Shields along the rail, and oars below them.
            u = -.6 + i * .2; p = f(hull(u, .93)); out = V((s, .18, 0)).normalized()
            m.slot = CLOTH if i % 2 == 0 else OWN; m.rod(p + out * .002, p + out * .011, .03, "wood", SNOW if i % 2 == 0 else "#E6D9BC", 14)
            m.slot = OWN; m.rod(p + out * .0105, p + out * .014, .031, "metal", "#6B6F78", 14, .029); m.rod(p + out * .013, p + out * .015, .025, "wood", "#5E4028" if i % 2 else "#C9A05A", 14); m.ball(*(p + out * .016), .008, .008, .008, "metal", "#C3CAD2", 7, 4)
            if 0 < i < 7:
                a = f(hull(u - .1, .76)); b = a + V((s * .15, -.092, -.035)); m.rod(a - (b - a) * .15, b, .0042, "wood", "#B98F5C", 5); d = (b - a).normalized(); m.block((.05, .004, .017), b + d * .02, "wood", "#B98F5C", axes=(d, d.cross(V((0, 0, 1))).normalized(), V((0, 0, 1))), chamfer=0)
    # Deck, benches and cargo.
    for i in range(14):
        z = -.36 + i * .0525; w = wide(z / half) * 1.72; m.block((w, .008, .05), (0, .022 + .03 * abs(z / half) ** 3, z), "wood", "#A67B4C", chamfer=0, by=.14)
    # Stem and stern posts: a dragon's head before, a curled tail behind.
    post = [V(p) for p in ((0, .1, .40), (0, .205, .468), (0, .29, .488), (0, .355, .475))]
    for a, b in zip(post, post[1:]): m.beam(a, b, .024, color="#5A3920", deep=.034, face=(1, 0, 0), chamfer=0)
    m.tube([(0, .35, .455, .014, .018), (0, .372, .475, .021, .024), (0, .368, .515, .018, .019), (0, .356, .555, .012, .011), (0, .352, .57, .006, .005)], "wood", "#8A5C38", 9); m.tube([(0, .352, .49, .013, .008), (0, .33, .54, .008, .005)], "wood", "#6E4629", 7)
    for s in (-1, 1):
        m.rod((s * .012, .388, .468), (s * .024, .43, .435), .007, "wood", "#D9A941", 5, .001); m.ball(s * .018, .378, .498, .005, .005, .005, "metal", "#E0AE45", 5, 3)
    for k in range(4): m.rod((0, .345 - k * .035, .462 + min(k, 2) * .004), (0, .365 - k * .035, .432), .008, "wood", "#D9A941", 4, .001)
    aft = [V((0, .1, -.40)), V((0, .21, -.468)), V((0, .30, -.485)), V((0, .355, -.455)), V((0, .355, -.415)), V((0, .325, -.41))]
    for i, (a, b) in enumerate(zip(aft, aft[1:])): m.beam(a, b, .022 - i * .002, color="#5A3920", deep=.032 - i * .004, face=(1, 0, 0), chamfer=0)
    m.rod((.12, .15, -.33), (.155, -.05, -.37), .006, "wood", "#7C5932", 6); m.block((.012, .09, .045), (.152, -.03, -.372), "wood", "#7C5932", chamfer=0); m.rod((.12, .15, -.33), (.04, .16, -.32), .005, "wood", "#7C5932", 5)
    # Mast, yard, stays and the great sail.
    m.rod((0, -.0, -.01), (0, .70, -.01), .0135, "wood", "#8A633C", 9, .009); m.rod((-.245, .615, .008), (.245, .615, .008), .008, "wood", "#7C5932", 7); m.ball(0, .705, -.01, .013, .013, .013, "metal", "#E0AE45", 8, 4)
    for a, b in (((0, .68, -.01), (0, .27, .47)), ((0, .68, -.01), (0, .28, -.46)), ((0, .66, -.01), (.135, .1, -.08)), ((0, .66, -.01), (-.135, .1, -.08)), ((.24, .61, .008), (.13, .12, -.22)), ((-.24, .61, .008), (-.13, .12, -.22))): m.rod(a, b, .0022, "wood", "#C8B48A", 4)
    m.part(WAVE, lambda p: max(0, (.6 - p.y)) * .55, CLOTH)
    def sail(u, v): return V(((u - .5) * (.45 + .03 * v), .61 - .375 * v, .012 + .085 * math.sin(math.pi * min(1, v * .93 + .04)) * (.5 + .5 * math.sin(math.pi * u))))
    for i in range(15):
        for j in range(10):
            q = [sail(i / 15, j / 10), sail((i + 1) / 15, j / 10), sail((i + 1) / 15, (j + 1) / 10), sail(i / 15, (j + 1) / 10)]
            striped = (i // 3) % 2 == 1; m.slot = OWN if striped else CLOTH
            for d in (1, -1): m.poly([p + V((0, 0, .0015 * d)) for p in q], "cloth", [t * (1 if d > 0 else .86) for t in rgb("#EDE3CC" if striped else SNOW)], want=V((0, 0, d)))
    m.slot = CLOTH
    for i in range(5):
        a, b = i / 5, (i + 1) / 5; q = [V((0, .69 - .03 * a * .6, -.02 - .17 * a)), V((0, .69 - .03 * b * .6, -.02 - .17 * b)), V((0, .65 + .022 * b, -.02 - .17 * b)), V((0, .65 + .022 * a, -.02 - .17 * a))]
        m.pull = lambda p: min(1, (-.02 - p.z) * 3)
        for d in (1, -1): m.poly([p + V((.001 * d, 0, 0)) for p in q], "cloth", rgb(SNOW), want=V((d, 0, 0)))
    m.part(BODY)
    m.lathe([(.018, 0), (.022, .015), (.022, .03), (.018, .045)], 10, .075, .03, .2, "wood", "#8A5C38"); m.block((.05, .04, .045), (-.07, .048, .22), "wood", "#9A7040", chamfer=.002)
    return m


def _put_horse(m, x, z, turn, scale, coat=(1, 1, 1)):
    """A horse without its rider, standing still."""
    state = R.getstate(); h = beast_horse(); R.setstate(state)
    c, s = math.cos(turn), math.sin(turn)
    for f, mat, col, loc, (slot, _) in zip(h.f, h.mat, h.col, h.loc, h.info):
        pts = [h.v[i] for i in f]
        if mat in ("weave", "metal") or slot: continue
        tone = col
        if callable(col): some = [col(p) for p in pts]; tone = [sum(q) / len(q) for q in zip(*some)]
        m.poly([V((x + (p.x * c + p.z * s) * scale, p.y * scale, z + (p.z * c - p.x * s) * scale)) for p in pts], {"fur": "hide", "hair": "leather", "skin": "leather"}.get(mat, mat), [a * b for a, b in zip(tone, coat)], loc)


def stable():
    R.seed(179); m = Model("stable")
    w, d, h, rh = 0.84, 0.32, 0.25, 0.23
    with m.at(0, 0, -0.27):
        stone_walls(m, w, d, -0.14, 0.05, course=0.045, length=0.09, corner=None)
        boarded_walls(m, w - 0.01, d - 0.01, 0.04, h, "#8E6841", [("win", 2, x, 0.12, 0.045, 0.045, None) for x in (-0.27, 0.0, 0.27)])
        gables(m, w, d, h, rh, mat="wood", color="#82603C", struts=False); roof(m, w, d, h, rh, STRAW, thatch=True)
        z = d / 2
        for i, x in enumerate((-0.29, -0.1, 0.1, 0.29)):  # Four stalls with half doors; the upper halves stand open.
            m.block((0.125, 0.185, 0.012), (x, 0.108, z + 0.001), "wood", "#241910", chamfer=0, by=0)
            for s in (-1, 1): m.beam((x + s * 0.066, 0, z + 0.008), (x + s * 0.066, 0.21, z + 0.008), 0.017, color=OAK)
            m.beam((x - 0.075, 0.208, z + 0.01), (x + 0.075, 0.208, z + 0.01), 0.018, color=OAK)
            for k in range(4): m.block((0.029, 0.1, 0.012), (x - 0.045 + k * 0.03, 0.052, z + 0.014), "wood", "#6E8A7A", chamfer=0, by=0.12)
            m.beam((x - 0.056, 0.02, z + 0.023), (x + 0.056, 0.085, z + 0.023), 0.012, color="#54705F")
            with m.at(x + 0.066, 0, z + 0.012, -1.15):
                for k in range(3): m.block((0.03, 0.08, 0.009), (0.02 + k * 0.03, 0.155, 0), "wood", "#6E8A7A", chamfer=0, by=0.12)
        with m.at(0, 0.265, z + 0.058):  # Golden horseshoe.
            m.block((0.1, 0.085, 0.01), (0, 0, 0), "wood", "#4F3623", chamfer=0.002)
            pts = [V((math.sin(t) * 0.028, 0.004 + math.cos(t) * 0.028, 0.01)) for t in [(-2.55 + i * 0.51) for i in range(11)]]
            for a, b in zip(pts, pts[1:]): m.beam(a, b, 0.011, "metal", "#E0AE45", chamfer=0)
        lamp(m, 0.0, 0.17, z + 0.03, 1.0)
    m.block((0.92, 0.03, 0.56), (0, -0.012, 0.18), "earth", "#8F7449", chamfer=0.008, by=0.02)
    fence(m, [(-0.46, -0.08), (-0.46, 0.45), (0.05, 0.45)], h=0.1, step=0.055); fence(m, [(0.25, 0.45), (0.46, 0.45), (0.46, -0.08)], h=0.1, step=0.055)
    _put_horse(m, -0.2, 0.2, 1.15, 0.205); _put_horse(m, 0.2, 0.09, -0.35, 0.19, (1.75, 1.6, 1.45))
    # Trough, hay and tools.
    with m.at(-0.27, 0, 0.385):
        m.block((0.17, 0.045, 0.055), (0, 0.022, 0), "wood", "#6B4A31", chamfer=0.003); m.block((0.15, 0.004, 0.038), (0, 0.043, 0), "metal", "#5C93A8", chamfer=0)
    for x, y, z, t in ((0.36, 0.035, 0.33, 0.2), (0.38, 0.035, 0.235, -0.1), (0.365, 0.1, 0.28, 0.1)): 
        with m.at(x, 0, z, t):
            m.block((0.11, 0.062, 0.075), (0, y, 0), "thatch", STRAW[0], chamfer=0.006)
            for q in (-0.028, 0.028): m.block((0.006, 0.065, 0.078), (q, y, 0), "leather", "#7A5636", chamfer=0)
    sheaf(m, -0.4, -0.02, 0.11); barrel(m, 0.41, -0.03, 0.85); sack(m, 0.33, -0.05, 0.03); tuft(m, -0.42, 0.4, 0.025, True)
    with m.at(0.47, 0, -0.1, math.pi / 2): flag(m, 0, 0, 0, "#C23B32", 0.5)
    return m


def harbour():
    """The quay looks to the front, where the water is."""
    R.seed(181); m = Model("harbour")
    m.block((0.98, 0.2, 0.44), (0, -0.075, 0.26), "stone", "#7C7466", chamfer=0.006, by=0.02)
    flagstones(m, -0.49, 0.49, 0.045, 0.485, 0.09, STONES, y=0.034)
    for k in range(9): m.beam((-0.44 + k * 0.11, -0.2, 0.488), (-0.44 + k * 0.11, 0.055, 0.488), 0.026, color="#4F3826")  # Fenders.
    for x in (-0.44, -0.14, 0.16, 0.44): m.lathe([(0.017, 0), (0.014, 0.012), (0.013, 0.035), (0.021, 0.044), (0.019, 0.054), (0, 0.058)], 9, x, 0.03, 0.44, "metal", IRON, cap=False)
    w, d, h, rh = 0.52, 0.3, 0.27, 0.22
    with m.at(-0.2, 0, -0.22):  # Boathouse.
        stone_walls(m, w, d, -0.14, 0.075, course=0.045, length=0.09)
        boarded_walls(m, w - 0.008, d - 0.008, 0.07, h, "#7C6A56", [("win", 0, 0.17, 0.13, 0.055, 0.065, "#3E6E8C"), ("win", 2, -0.12, 0.13, 0.05, 0.06, None), ("win", 2, 0.12, 0.13, 0.05, 0.06, None), ("win", 3, 0.0, 0.13, 0.05, 0.06, "#3E6E8C")])
        gables(m, w, d, h, rh, mat="wood", color="#75644F", win=(0.05, 0.05, 0.06), struts=False); roof(m, w, d, h, rh, SLATE)
        m.block((0.2, 0.2, 0.012), (-0.08, 0.11, d / 2 + 0.004), "wood", "#241910", chamfer=0, by=0)
        for s in (-1, 1):
            m.beam((-0.08 + s * 0.108, 0, d / 2 + 0.012), (-0.08 + s * 0.108, 0.225, d / 2 + 0.012), 0.02, color=OAK)
            with m.at(-0.08 + s * 0.106, 0, d / 2 + 0.014, -s * 0.95 if s > 0 else 0.95):
                for k in range(3): m.block((0.031, 0.19, 0.01), (-s * (0.018 + k * 0.032), 0.105, 0), "wood", "#3E6E8C", chamfer=0, by=0.12)
        m.beam((-0.2, 0.222, d / 2 + 0.014), (0.04, 0.222, d / 2 + 0.014), 0.022, color=OAK)
        with m.at(-0.08, 0.262, d / 2 + 0.05):  # Anchor sign.
            g = "#E0AE45"; m.block((0.09, 0.075, 0.008), (0, 0, 0), "wood", "#4F3623", chamfer=0.002)
            m.rod((0, -0.026, 0.008), (0, 0.022, 0.008), 0.004, "metal", g, 5); m.rod((-0.014, 0.012, 0.008), (0.014, 0.012, 0.008), 0.0035, "metal", g, 5)
            for s in (-1, 1): m.rod((0, -0.027, 0.008), (s * 0.018, -0.018, 0.008), 0.004, "metal", g, 5); m.rod((s * 0.018, -0.018, 0.008), (s * 0.023, -0.004, 0.008), 0.004, "metal", g, 5, 0.001)
        chimney(m, 0.18, -0.07, h + 0.06, h + rh + 0.05, 0.056, pots=1)
    with m.at(0.3, 0, 0.2):  # Crane with a crate on the hook.
        for a, b in (((-0.075, 0.03, -0.075), (0.075, 0.03, 0.075)), ((0.075, 0.03, -0.075), (-0.075, 0.03, 0.075))): m.beam(a, b, 0.026, color=OAK)
        m.beam((0, 0.02, 0), (0, 0.5, 0), 0.034, color="#6B4A31"); m.beam((0, 0.3, 0.005), (-0.03, 0.56, 0.24), 0.022, color="#7C5932"); m.beam((0, 0.48, 0), (-0.028, 0.545, 0.225), 0.012, color=OAK)
        for s in (-1, 1): m.beam((s * 0.07, 0.04, 0), (0, 0.2, 0), 0.015, color=OAK)
        m.rod((-0.03, 0.55, 0.235), (-0.03, 0.27, 0.235), 0.0032, "leather", "#C8B48A", 5); m.rod((0, 0.5, -0.005), (0, 0.13, -0.05), 0.0032, "leather", "#C8B48A", 5)
        m.rod((-0.045, 0.12, -0.045), (0.045, 0.12, -0.045), 0.022, "wood", "#8A633C", 10)
        m.block((0.085, 0.07, 0.085), (-0.03, 0.2, 0.235), "wood", "#A67B4C", chamfer=0.003)
        for s in (-1, 1):
            for t in (-1, 1): m.rod((-0.03 + s * 0.04, 0.236, 0.235 + t * 0.04), (-0.03, 0.275, 0.235), 0.0026, "leather", "#C8B48A", 4)
    with m.at(0.31, 0, -0.24, 0.25):  # A hull on the stocks, half planked.
        keel = lambda u: V((0, 0.05 + 0.1 * abs(u) ** 2.5, u * 0.2))
        for i in range(10): m.beam(keel(i / 5 - 1), keel((i + 1) / 5 - 1), 0.014, color="#6B4A31", chamfer=0)
        rib = lambda u, v, s: keel(u) + V((s * 0.085 * (1 - abs(u) ** 2.4) * math.sin(v * math.pi / 2) ** 0.7, (0.12 - 0.06 * abs(u) ** 2) * v ** 1.6, 0))
        for s in (-1, 1):
            for u in (-0.75, -0.5, -0.25, 0, 0.25, 0.5, 0.75):
                for k in range(4): m.beam(rib(u, k / 4, s), rib(u, (k + 1) / 4, s), 0.009, color="#B98F5C", chamfer=0)
            for k in range(3):
                for i in range(8):
                    a, b = i / 4 - 1, (i + 1) / 4 - 1; q = [rib(a, k * 0.2, s), rib(b, k * 0.2, s), rib(b, k * 0.2 + 0.19, s), rib(a, k * 0.2 + 0.19, s)]
                    if (q[0] - q[3]).length > 1e-4 or (q[1] - q[2]).length > 1e-4:
                        for e in (1, -1): m.poly([p + V((s * 0.006 * (e > 0), 0, 0)) for p in q], "wood", vary("#A67B4C", 0.1), want=V((s * e, -0.4 * e, 0)))
        for z in (-0.11, 0.11):
            for s in (-1, 1): m.beam((s * 0.1, 0, z), (s * 0.055, 0.12, z), 0.013, color=OAK)
            m.beam((-0.08, 0.02, z), (0.08, 0.02, z), 0.018, color=OAK)
    # Nets, casks and coils of rope.
    with m.at(-0.36, 0.036, 0.25, 0.2):
        for s in (-1, 1): m.beam((s * 0.08, 0, 0), (s * 0.08, 0.15, 0), 0.012, color=OAK)
        m.beam((-0.09, 0.145, 0), (0.09, 0.145, 0), 0.01, color=OAK)
        for i in range(8): m.rod((-0.07 + i * 0.02, 0.143, 0.005), (-0.075 + i * 0.0215, 0.03 + 0.02 * math.sin(i), 0.02), 0.002, "leather", "#9C8A5E", 4)
        for j in range(5): m.rod((-0.075, 0.125 - j * 0.022, 0.009 + j * 0.002), (0.076, 0.122 - j * 0.022, 0.009 + j * 0.002), 0.002, "leather", "#9C8A5E", 4)
    with m.at(0, 0.036, 0): barrel(m, -0.13, 0.3, 0.9); barrel(m, -0.07, 0.26, 0.8); crate(m, 0.08, 0.33, 0.06, turn=0.3); crate(m, 0.03, 0.11, 0.07, turn=-0.1); lantern(m, 0.46, 0.4, 0.24); lantern(m, -0.46, 0.4, 0.24)
    for k in range(3): m.lathe([(0.032 - k * 0.002, 0), (0.035 - k * 0.002, 0.005), (0.032 - k * 0.002, 0.01)], 12, 0.0, 0.036 + k * 0.009, 0.4, "leather", "#C2A873", cap=k == 2)
    with m.at(0.47, 0.03, 0.05, math.pi / 2): flag(m, 0, 0, 0, "#3F7FB5", 0.6)
    return m
