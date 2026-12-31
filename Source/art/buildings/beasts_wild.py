"""The other animals, and the monsters that go on four legs or none."""
from beasts import (_Beast, _mix, _ramp, _eye, _hex, V, UP, R, rgb, vary, math, kit, BODY, LEG_FL, LEG_FR, LEG_BL, LEG_BR, TAIL, NECK, HEAD, JAW, SPIN, WAVE, OWN, GLOW)


def _coat(side, back, belly, low=0.45, rough=0.05, extra=None):
    def f(p, n):
        c = _mix(side, back, n.y * 1.3 - 0.35); c = _mix(c, belly, (-n.y - low) * 1.7)
        if extra: c = extra(p, n, c)
        return [x * R.uniform(1 - rough, 1 + rough) for x in c]
    return f


def _ear(m, a, tip, face, width, out, inn, mat="fur", tuft=None):
    a, tip = V(a), V(tip); u = (tip - a).normalized(); n = V(face); n = (n - u * n.dot(u)).normalized(); w = u.cross(n).normalized() * width
    edge = [(0.0, 0.55), (0.3, 1.0), (0.65, 0.72), (1.0, 0.0)]
    for (f0, w0), (f1, w1) in zip(edge, edge[1:]):
        c0, c1 = a.lerp(tip, f0), a.lerp(tip, f1)
        for e in (-1, 1):
            for q, col in ((1, inn), (-1, out)):
                b0, b1 = c0 - n * width * (0.4 * w0 + (0.12 if q < 0 else 0)), c1 - n * width * (0.4 * w1 + (0.12 if q < 0 else 0))
                m.poly([b0, c0 + w * w0 * e, c1 + w * w1 * e, b1] if w1 else [b0, c0 + w * w0 * e, c1], mat, vary(col, 0.04), want=n * q)
    if tuft: m.rod(tip - u * 0.01, tip + u * width * 1.1, width * 0.14, "hair", tuft, 4, 0.001)


def _legs(m, x, front, back, coat, mat="fur", foot=None, claw=None, hoof=None, wide=1.0):
    """Rings (height, forward, half width, half depth) from the hip down."""
    for s, lf, lb in ((1, LEG_FL, LEG_BL), (-1, LEG_FR, LEG_BR)):
        for limb, rings in ((lf, front), (lb, back)):
            top = rings[0][0]; reach = (top - rings[-1][0]) * 0.28
            m.part(limb, lambda p, top=top, reach=reach: (top - p.y) / reach)
            xs = [s * x * (0.95 + (wide - 0.95) * min(1, (top - r[0]) / (reach * 2.5))) for r in rings]
            m.tube([(q, *r) for q, r in zip(xs, rings)], mat, coat, 9)
            q, (y, z, a, b) = xs[-1], rings[-1]
            if hoof: m.tube([(q, y + 0.006, z, a * 1.05, b * 1.05), (q, 0, z + b * 0.4, a * 1.35, b * 1.4)], "leather", hoof, 8, power=2.4)
            if foot:
                k = foot; m.tube([(q, k * 0.55, z - k * 0.8, k * 0.45, k * 0.45), (q, k * 0.75, z - k * 0.1, k * 0.72, k * 0.75), (q, k * 0.5, z + k * 0.85, k * 0.78, k * 0.48), (q, k * 0.32, z + k * 1.35, k * 0.5, k * 0.3)], mat, coat, 8)
                if claw:
                    for t in (-0.45, 0, 0.45): m.rod(V((q + t * k, k * 0.35, z + k * 1.2)), V((q + t * k * 1.1, 0.002, z + k * 1.7)), k * 0.13, "leather", claw, 5, 0.001)


def beast_gazelle():
    R.seed(21); m = _Beast("beast_gazelle")
    side, back, pale = "#C98F52", "#A66F3A", "#F2E8D4"
    def stripe(p, n, c):
        if -0.5 < n.y < -0.12 and -0.36 < p.z < 0.26: return rgb("#4A2E1C")
        return _mix(c, pale, (-0.40 - p.z) * 14 * (0.8 if p.y > 0.6 else 0.2))
    m.part(BODY); m.tube([(0, .80, -.45, .03, .04), (0, .79, -.42, .08, .1), (0, .775, -.35, .115, .14), (0, .765, -.24, .125, .145), (0, .75, -.1, .125, .145), (0, .735, .04, .13, .16), (0, .73, .16, .128, .172), (0, .75, .26, .108, .16), (0, .79, .33, .07, .1)], "fur", _coat(side, back, pale, 0.42, extra=stripe), 20)
    m.part(NECK, _ramp((0, .76, .2), (0, .98, .34), None))
    m.tube([(0, .75, .17, .085, .13), (0, .84, .26, .078, .115), (0, .95, .325, .06, .083), (0, 1.06, .365, .05, .064), (0, 1.15, .395, .045, .055)], "fur", _coat(side, back, pale, 0.3), 12)
    m.part(HEAD)
    def face(p, n, c): return _mix(c, "#5A3820", 1 if abs(p.x) > 0.03 and -0.2 < n.y < 0.3 and p.z > 0.5 else 0)
    m.tube([(0, 1.17, .345, .03, .035), (0, 1.17, .38, .055, .06), (0, 1.16, .43, .058, .064), (0, 1.135, .495, .045, .05), (0, 1.105, .565, .032, .036), (0, 1.085, .62, .027, .028), (0, 1.078, .645, .017, .018)], "fur", _coat(side, back, pale, 0.2, extra=face), 12)
    m.ball(0, 1.084, .648, .016, .011, .01, "skin", "#1E1614", 7, 3)
    for s in (-1, 1):
        _eye(m, s * .052, 1.168, .46, .0135, "#F2EEE6", "#17100D"); _ear(m, (s * .042, 1.205, .365), (s * .165, 1.27, .32), (s * .3, .1, .95), .028, side, "#E9D3B4")
        pts = [V((s * x, y, z)) for x, y, z in ((.024, 1.215, .40), (.036, 1.30, .37), (.066, 1.39, .325), (.078, 1.48, .31), (.062, 1.56, .335), (.05, 1.61, .36))]
        for (a, b), (r0, r1) in zip(zip(pts, pts[1:]), ((.017, .0155), (.0155, .013), (.013, .0105), (.0105, .007), (.007, .0015))):
            m.rod(a, b, r0, "leather", "#2E241E", 7, r1)
            for f in (.25, .7): c = a.lerp(b, f); d = (b - a).normalized() * .005; m.rod(c - d, c + d, r0 * 1.16, "leather", "#54453A", 7, r0 * 1.12)
    leg = lambda p, n: _mix(_mix(side, pale, n.x * (1 if p.x < 0 else -1) * 1.4), "#8A5E36", (.12 - p.y) * 5)
    _legs(m, .072, [(.80, .20, .036, .062), (.70, .195, .045, .072), (.60, .19, .04, .055), (.5, .195, .029, .036), (.40, .205, .022, .026), (.36, .208, .023, .026), (.31, .206, .017, .02), (.115, .202, .0165, .019), (.05, .22, .017, .02)], [(.86, -.32, .036, .075), (.76, -.31, .058, .108), (.65, -.285, .054, .092), (.55, -.285, .039, .06), (.46, -.325, .027, .036), (.385, -.37, .021, .027), (.33, -.378, .019, .024), (.115, -.355, .0175, .021), (.05, -.337, .018, .021)], leg, hoof="#241A16")
    m.part(TAIL, _ramp((0, .84, -.44), (0, .70, -.5), None)); m.tube([(0, .845, -.425, .02, .018), (0, .79, -.47, .021, .016), (0, .70, -.485, .024, .014), (0, .62, -.485, .003, .003)], "fur", lambda p, n: _mix(back, "#241A14", (.8 - p.y) * 12), 7)
    return m


def beast_hare():
    R.seed(22); m = _Beast("beast_hare")
    side, back, pale = "#9C7A52", "#6A4F33", "#EFE4CE"
    m.part(BODY); coat = _coat(side, back, pale, 0.5, 0.08)
    m.tube([(0, .24, -.37, .03, .04), (0, .27, -.33, .1, .12), (0, .315, -.23, .15, .18), (0, .335, -.1, .155, .19), (0, .325, .03, .135, .17), (0, .305, .14, .115, .15), (0, .32, .22, .09, .125), (0, .36, .27, .06, .08)], "fur", coat, 14)
    m.part(NECK, _ramp((0, .32, .16), (0, .42, .26), None)); m.tube([(0, .33, .14, .09, .11), (0, .39, .22, .085, .1), (0, .45, .28, .07, .08)], "fur", coat, 11)
    m.part(HEAD); m.tube([(0, .485, .215, .035, .04), (0, .485, .25, .072, .075), (0, .475, .31, .08, .082), (0, .455, .38, .062, .066), (0, .435, .43, .04, .046), (0, .43, .455, .022, .028)], "fur", _coat(side, back, pale, 0.25, 0.08), 12)
    m.ball(0, .447, .457, .011, .009, .008, "skin", "#8A5A50", 6, 3)
    for s in (-1, 1):
        _eye(m, s * .072, .495, .33, .017, "#F2EEE6", "#1A100A"); m.ball(s * .018, .425, .437, .022, .02, .022, "fur", pale, 7, 4)
        _ear(m, (s * .035, .54, .265), (s * .085, .86, .17), (s * .35, .1, .95), .036, side, "#D9AE92"); m.ball(s * .082, .84, .176, .011, .03, .004, "fur", "#241B14", 6, 4)
    _legs(m, .075, [(.30, .17, .04, .055), (.22, .165, .038, .045), (.13, .17, .027, .03), (.04, .18, .025, .028)], [(.40, -.2, .05, .09), (.30, -.18, .08, .135), (.20, -.17, .07, .115), (.12, -.24, .036, .05), (.05, -.27, .03, .035)], coat, foot=.036)
    for s, l in ((1, LEG_BL), (-1, LEG_BR)): m.part(l, lambda p: (.4 - p.y) / .12); m.tube([(s * .08, .035, -.28, .026, .028), (s * .082, .03, -.18, .034, .027), (s * .084, .022, -.08, .026, .018)], "fur", coat, 8)
    m.part(TAIL, _ramp((0, .28, -.34), (0, .33, -.42), None)); m.ball(0, .30, -.385, .045, .055, .05, "fur", "#F4EFE4", 8, 5)
    return m


def beast_boar():
    R.seed(23); m = _Beast("beast_boar")
    side, back, pale, dark = "#5E4636", "#33261E", "#7A6350", "#1E1712"
    coat = _coat(side, back, pale, 0.6, 0.1)
    m.part(BODY); m.tube([(0, .57, -.52, .05, .07), (0, .57, -.47, .13, .16), (0, .575, -.36, .18, .21), (0, .58, -.2, .195, .23), (0, .6, -.02, .205, .25), (0, .64, .14, .21, .285), (0, .64, .28, .19, .27), (0, .63, .38, .14, .2)], "fur", coat, 16)
    m.part(NECK, _ramp((0, .62, .28), (0, .58, .46), None)); m.tube([(0, .63, .25, .165, .235), (0, .61, .38, .16, .205), (0, .575, .48, .135, .165)], "fur", coat, 14)
    m.part(HEAD); m.tube([(0, .575, .44, .1, .12), (0, .575, .49, .139, .168), (0, .53, .6, .105, .12), (0, .475, .71, .07, .08), (0, .435, .82, .05, .055), (0, .425, .865, .055, .058)], "fur", _coat(side, back, side, 0.6, 0.08), 13, ends=(True, False))
    m.poly([(math.sin(t) * .055, .425 + math.cos(t) * .058, .867) for k in range(10) for t in [k / 10 * math.tau]], "skin", rgb("#8A5F58"), want=V((0, 0, 1)))
    for s in (-1, 1):
        m.ball(s * .02, .43, .868, .011, .015, .004, "skin", "#2A1614", 6, 3); _eye(m, s * .092, .585, .605, .0125, "#E8D9C0", "#120B08")
        _ear(m, (s * .085, .685, .485), (s * .15, .80, .47), (s * .3, 0, .95), .05, back, "#6E5046")
        a = [V((s * x, y, z)) for x, y, z in ((.05, .41, .755), (.095, .42, .785), (.115, .465, .80), (.11, .515, .79))]
        for p, q, r0, r1 in zip(a, a[1:], (.017, .015, .011), (.015, .011, .001)): m.rod(p, q, r0, "skin", "#EFE4C8", 7, r1)
    m.part(JAW); m.tube([(0, .47, .58, .07, .035), (0, .42, .7, .05, .028), (0, .385, .8, .032, .018)], "fur", back, 9)
    def bristles(points, limb, pull=None):
        m.part(limb, pull)
        for y, z, h in points:
            for s in (-1, 1): m.poly([(0, y - .02, z + .035), (s * .022, y - .03, z - .01), (0, y + h, z - .055), ], "hair", vary(dark, .2), want=V((s, .2, .1)))
    bristles([(.795 + .13 * math.sin((k + 4) / 26 * math.pi), .27 - k * .03, .07 - k * .002) for k in range(22)], BODY); bristles([(.80, .4, .06), (.85, .33, .07), (.755, .46, .05)], NECK, _ramp((0, .62, .28), (0, .58, .46), None))
    leg = lambda p, n: _mix(side, dark, (.4 - p.y) * 2.6)
    _legs(m, .115, [(.62, .22, .06, .1), (.5, .22, .073, .1), (.38, .22, .055, .066), (.26, .225, .04, .044), (.15, .225, .032, .035), (.05, .235, .031, .034)], [(.66, -.32, .06, .12), (.54, -.31, .09, .14), (.42, -.3, .07, .1), (.31, -.345, .044, .056), (.24, -.37, .036, .044), (.14, -.355, .031, .035), (.05, -.345, .031, .034)], leg, hoof="#15100D")
    m.part(TAIL, _ramp((0, .66, -.5), (0, .5, -.58), None)); m.rod((0, .66, -.5), (.01, .56, -.56), .016, "fur", side, 6, .012); m.rod((.01, .56, -.56), (.02, .44, -.565), .012, "hair", dark, 6, .02); m.rod((.02, .44, -.565), (.02, .38, -.56), .02, "hair", dark, 6, .001)
    return m


def _canine(name, seed, side, back, pale, eye, glow=False, heavy=1.0):
    R.seed(seed); m = _Beast(name); h = heavy
    coat = _coat(side, back, pale, 0.5, 0.09)
    m.part(BODY); m.tube([(0, .70, -.51, .04, .05), (0, .70, -.46, .1, .12), (0, .70, -.36, .135, .16), (0, .69, -.2, .13, .15), (0, .675, -.03, .15 * h, .18 * h), (0, .665, .13, .165 * h, .212 * h), (0, .69, .26, .15 * h, .2 * h), (0, .73, .35, .1, .14)], "fur", coat, 15)
    pull = _ramp((0, .72, .22), (0, .87, .43), None)
    m.part(NECK, pull); m.tube([(0, .72, .18, .14 * h, .19 * h), (0, .785, .3, .148 * h, .19 * h), (0, .85, .4, .13 * h, .16 * h), (0, .915, .48, .095, .11)], "fur", coat, 13)
    for k in range(38 if h > 1 else 30):  # A ruff of loose fur.
        t, f = R.uniform(-2.6, 2.6), R.random(); c = V((0, .74 + .14 * f, .24 + .19 * f)); r = (.18 - .05 * f) * h; o = V((math.sin(t), -math.cos(t) * .8, math.cos(t) * .55)); p = c + V((o.x * r * .82, o.y * r, o.z * r)); side_ = V((math.cos(t), math.sin(t) * .8, 0)).normalized() * .03
        m.poly([p + side_ - o * .01, p - side_ - o * .01, p + V((0, -.045, -.075)) + o * .018], "fur", vary(_hex(_mix(side, pale if o.y < -.2 else back, .3)), .1), want=o)
    m.part(HEAD); m.tube([(0, .955, .43, .05, .05), (0, .965, .475, .092, .088), (0, .955, .55, .1, .092), (0, .93, .63, .072, .07), (0, .9, .70, .05, .05), (0, .885, .79, .043, .04), (0, .88, .84, .03, .03)], "fur", _coat(side, back, pale, 0.05, 0.08), 13)
    m.ball(0, .895, .846, .021, .017, .016, "skin", "#14100F", 7, 4)
    m.part(JAW); m.tube([(0, .888, .57, .055, .025), (0, .866, .68, .04, .02), (0, .856, .77, .031, .015), (0, .86, .81, .017, .01)], "fur", pale, 9)
    m.poly([(-.03, .882, .62), (.03, .882, .62), (.02, .872, .79), (-.02, .872, .79)], "skin", rgb("#8E3F3C"), want=UP)
    for s in (-1, 1):
        m.part(HEAD)
        for z in (.8, .765, .73): m.poly([(s * .032, .868, z + .008), (s * .032, .868, z - .008), (s * .03, .868 - (.034 if z == .8 else .016), z)], "skin", rgb("#F4EEDC"), want=V((s, 0, 0)))
        if glow: m.part(HEAD, None, GLOW); m.ball(s * .07, .972, .618, .015, .0115, .019, "glow", eye, 7, 4); m.part(HEAD)
        else: m.ball(s * .07, .972, .618, .0125, .0115, .016, "skin", eye, 7, 4); m.ball(s * .0765, .973, .626, .006, .007, .008, "skin", "#120C08", 5, 3)
        _ear(m, (s * .058, 1.02, .485), (s * .085, 1.145, .46), (s * .25, 0, .97), .042, back, "#B08A7C")
    low = lambda p, n: _mix(_mix(side, back, n.y), pale, (.5 - p.y) * 2)
    _legs(m, .085 * h, [(.74, .23, .055 * h, .09 * h), (.61, .23, .064 * h, .088 * h), (.5, .215, .05 * h, .062), (.4, .205, .038 * h, .044), (.31, .21, .034 * h, .036), (.17, .22, .029 * h, .031), (.08, .23, .031 * h, .034)], [(.78, -.35, .055, .105), (.66, -.335, .085, .135), (.55, -.31, .068, .108), (.45, -.34, .046, .066), (.36, -.41, .034, .042), (.3, -.432, .031, .036), (.16, -.41, .029 * h, .031), (.08, -.395, .031 * h, .035)], low, foot=.05 * h, claw="#1C1614")
    m.part(TAIL, lambda p: (-.45 - p.z) / .4); m.tube([(0, .73, -.46, .04, .04), (0, .68, -.58, .062, .062), (0, .58, -.70, .074, .074), (0, .46, -.80, .062, .062), (0, .35, -.875, .01, .01)], "fur", lambda p, n: _mix(_mix(side, back, n.y), "#1C1816", (.45 - p.y) * 7), 10)
    return m


def beast_wolf():
    return _canine("beast_wolf", 24, "#8C8478", "#3B3734", "#D6C8B0", "#D99A2B")


def beast_direwolf():
    m = _canine("beast_direwolf", 25, "#3F4A3A", "#1D241D", "#6E7358", "#9CFF5A", True, 1.18)
    def thorn(p, d, h, c="#8A6E48"):
        p, d = V(p), V(d).normalized(); back = V((0, 0, -1)); k = p + d * h * .55 + back * h * .12; m.rod(p - d * .03, k, h * .15, "wood", c, 6, h * .095); m.rod(k, p + d * h + back * h * .42, h * .095, "wood", _hex(_mix(c, "#E6D6A8", .5)), 6, .001)
    m.part(BODY)
    for k in range(9):
        z = .28 - k * .088; y = .905 - abs(k - 1) * .012
        for s in ((0,) if k % 2 else (-1, 1)): thorn((s * .06, y - abs(s) * .02, z), (s * .5, 1, 0), .2 - abs(k - 2) * .014)
        if k < 6:
            for s in (-1, 1): thorn((s * .14, y - .09, z - .03), (s * 1, .55, 0), .12 - k * .006)
    m.part(NECK, _ramp((0, .72, .22), (0, .87, .43), None))
    for s in (-1, 1): thorn((s * .06, .95, .36), (s * .45, 1, -.1), .16); thorn((s * .05, 1.0, .44), (s * .4, 1, -.2), .12); thorn((s * .15, .84, .3), (s, .45, 0), .11)
    m.part(TAIL, lambda p: (-.45 - p.z) / .4)
    for k in range(3): thorn((0, .73 - k * .075, -.56 - k * .09), (0, 1, -.6), .1)
    m.part(BODY)  # Briars wound around the ribs.
    for j in range(2):
        last = None
        for k in range(15):
            t = k / 14 * math.tau * .82 - 2.57; p = V((math.sin(t) * .178, .668 + math.cos(t) * .213, .1 - j * .17 + math.sin(t * 2 + j) * .04)); p = V((p.x * (1 - j * .1), .68 + (p.y - .68) * (1 - j * .16), p.z))
            if last: m.rod(last, p, .013, "wood", "#5B6B32", 5)
            if last and k % 3 == 0: m.leaves([(*p, .02)], 3, .03, ["#7FA03E", "#5E8030"])
            last = p
    return m


def beast_lynx():
    R.seed(26); m = _Beast("beast_lynx")
    side, back, pale = "#B79A78", "#8C6F52", "#EFE6D6"
    coat = _coat(side, back, pale, 0.45, 0.06)
    m.part(BODY); m.tube([(0, .67, -.46, .04, .05), (0, .67, -.41, .1, .125), (0, .665, -.31, .135, .165), (0, .64, -.16, .125, .15), (0, .62, 0, .135, .16), (0, .61, .14, .14, .175), (0, .63, .25, .125, .165), (0, .67, .32, .08, .11)], "spots", coat, 14)
    m.part(NECK, _ramp((0, .66, .2), (0, .77, .36), None)); m.tube([(0, .66, .17, .12, .15), (0, .72, .27, .115, .14), (0, .785, .35, .095, .11)], "fur", coat, 12)
    m.part(HEAD); m.tube([(0, .835, .29, .05, .05), (0, .845, .33, .1, .095), (0, .84, .41, .11, .1), (0, .82, .48, .085, .08), (0, .795, .535, .055, .05), (0, .788, .565, .035, .032)], "fur", _coat(side, back, pale, 0.0, 0.05), 14)
    m.ball(0, .81, .568, .018, .012, .012, "skin", "#A86A62", 6, 3)
    m.part(JAW); m.tube([(0, .775, .42, .06, .03), (0, .76, .5, .045, .024), (0, .762, .545, .024, .014)], "fur", pale, 9)
    m.part(HEAD)
    for s in (-1, 1):
        m.ball(s * .062, .858, .488, .018, .017, .015, "skin", "#D8C24A", 7, 4); m.ball(s * .066, .859, .5, .006, .013, .006, "skin", "#0E0A08", 5, 3); m.ball(s * .024, .785, .55, .027, .021, .02, "fur", pale, 7, 4)
        _ear(m, (s * .065, .915, .35), (s * .115, 1.05, .325), (s * .2, 0, .98), .046, "#5E4A3A", "#D8C0A4", tuft="#15100D")
        for k in range(7): a = V((s * (.1 - k * .003), .86 - k * .02, .37 + k * .004)); m.poly([a + V((0, .025, .02)), a + V((0, -.02, .025)), a + V((s * .022, -.05, -.05))], "fur", vary(pale if k % 3 else "#3A2C22", .06), want=V((s, 0, .4)))
        for k in range(3): m.rod((s * .035, .79 - k * .008, .555), (s * .15, .80 - k * .02, .54), .0018, "hair", "#F4F0E8", 3, .0006)
    leg = lambda p, n: _mix(side, pale, (.35 - p.y) * 1.6)
    _legs(m, .08, [(.68, .21, .05, .08), (.56, .21, .06, .082), (.45, .2, .049, .058), (.35, .195, .041, .045), (.2, .205, .036, .038), (.09, .215, .038, .042)], [(.76, -.31, .055, .105), (.63, -.3, .088, .14), (.52, -.275, .072, .112), (.42, -.31, .05, .066), (.33, -.38, .038, .046), (.2, -.375, .035, .038), (.09, -.36, .038, .042)], leg, "spots", foot=.062)
    m.part(TAIL, lambda p: (-.42 - p.z) / .15); m.tube([(0, .71, -.43, .035, .035), (0, .70, -.52, .04, .04), (0, .66, -.60, .035, .035), (0, .645, -.63, .01, .01)], "fur", lambda p, n: _mix(side, "#17110E", (-.53 - p.z) * 30), 9)
    return m


def beast_sturgeon():
    R.seed(27); m = _Beast("beast_sturgeon")
    side, back, pale = "#75828A", "#39454E", "#DDE0D6"
    pull = lambda p: (.42 - p.z) / 1.1; m.part(TAIL, pull)
    m.tube([(0, .04, .62, .012, .01), (0, .035, .55, .035, .022), (0, .03, .45, .062, .045), (0, .03, .32, .088, .075), (0, .035, .15, .102, .095), (0, .035, -.05, .096, .09), (0, .035, -.25, .072, .07), (0, .04, -.42, .045, .045), (0, .05, -.55, .026, .028), (0, .075, -.66, .012, .016)], "hide", _coat(side, back, pale, 0.15, 0.04), 14)
    for k in range(13):  # Bony plates along the back and flanks.
        z = .3 - k * .066; f = math.sin((k + 2.5) / 15 * math.pi)
        for s in (-1, 1): m.poly([(0, .035 + .1 * f, z + .035), (s * .024 * f, .028 + .097 * f, z), (0, .055 + .115 * f, z - .012)], "leather", rgb("#A8A894"), want=V((s, 1, .2))); m.poly([(s * .024 * f, .028 + .097 * f, z), (0, .033 + .1 * f, z - .04), (0, .055 + .115 * f, z - .012)], "leather", rgb("#8E8F7E"), want=V((s, 1, -.3))); m.poly([(s * .1 * f, .055, z + .02), (s * .1 * f, .03, z), (s * .098 * f, .055, z - .02), (s * .112 * f, .058, z)], "leather", rgb("#A8A894"), want=V((s, .3, 0)))
    def fin(pts, x=1.0):
        c = V((0, 0, 0))
        for q in (-1, 1): m.poly([V(p) + V((0, .0025 * q, 0)) if x else V(p) + V((.0025 * q, 0, 0)) for p in pts], "hide", vary("#4E5A62", .06), want=V((0, q, 0)) if x else V((q, 0, 0)))
    fin([(0, .06, -.52), (0, .27, -.80), (0, .13, -.70), (0, .06, -.66)], 0); fin([(0, .06, -.55), (0, .05, -.64), (0, -.05, -.70), (0, .02, -.56)], 0); fin([(0, .10, -.30), (0, .19, -.44), (0, .10, -.43), (0, .08, -.42)], 0)
    for s in (-1, 1):
        fin([(s * .07, .01, .27), (s * .22, -.005, .13), (s * .17, 0, .09), (s * .085, .005, .17)]); fin([(s * .05, .015, -.27), (s * .12, 0, -.37), (s * .045, .01, -.36)]); m.ball(s * .056, .055, .46, .01, .01, .012, "skin", "#17120E", 6, 3)
        for k in (0, 1): m.rod((s * (.012 + k * .012), .015, .54), (s * (.02 + k * .02), -.045, .52), .004, "skin", pale, 4, .001)
    return m


def beast_slime():
    R.seed(28); m = _Beast("beast_slime")
    m.part(BODY, None, GLOW)  # What floats inside comes first, so that it shows through.
    m.ball(0, .36, -.06, .12, .12, .12, "glow", "#E8FFFF", 10, 7)
    for k in range(9): t = k * 2.4; r = R.uniform(.22, .36); m.ball(math.sin(t) * r, R.uniform(.12, .55), math.cos(t) * r * .8, *(3 * [R.uniform(.018, .04)]), "glow", "#C8FFFF", 7, 4)
    m.part(BODY)
    for s in (-1, 1): m.ball(s * .16, .40, .44, .062, .09, .04, "skin", "#0E2430", 10, 6); m.ball(s * .16 + .02, .435, .478, .02, .025, .012, "skin", "#FFFFFF", 7, 4)
    m.ball(0, .3, .515, .05, .03, .02, "skin", "#12303C", 9, 4)
    def jelly(p, n): return _mix(_mix("#1E8FA8", "#7FF0F4", p.y * 1.7), "#D8FFFF", (n.y - .75) * 1.6)
    m.tube([(0, y, 0, a, a * .96) for y, a in ((0, .60), (.02, .63), (.07, .61), (.16, .575), (.28, .55), (.42, .49), (.55, .385), (.64, .27), (.70, .14), (.72, .03))], "skin", jelly, 22)
    for k in range(7): t = k / 7 * math.tau + .3; m.ball(math.sin(t) * .6, .02, math.cos(t) * .58, R.uniform(.07, .13), R.uniform(.03, .06), R.uniform(.07, .12), "skin", "#2FA4BA", 9, 4)
    return m


def beast_stoneback():
    R.seed(29); m = _Beast("beast_stoneback")
    side, back, pale, glow = "#3F4A58", "#1C232E", "#6B7480", "#48F0E0"
    hide = _coat(side, back, pale, 0.5, 0.08)
    m.part(BODY); m.tube([(0, .42, -.62, .2, .1), (0, .42, -.52, .42, .16), (0, .42, -.2, .54, .2), (0, .42, .15, .54, .2), (0, .43, .45, .42, .17), (0, .45, .56, .22, .11)], "rock", hide, 16)
    dome = [(.44, .66, .74), (.50, .69, .78), (.60, .655, .735), (.74, .55, .62), (.86, .39, .44), (.94, .2, .23), (.965, .04, .05)]
    m.tube([(0, y, -.04, a, b) for y, a, b in dome], "rock", lambda p, n: _mix("#4A5362", "#222A36", (p.y - .5) * 1.5 + R.uniform(-.2, .2)), 18)
    m.part(BODY, None, GLOW)  # Light in the cracks between the plates.
    for ring, count, y, a, b in ((0, 11, .62, .665, .745), (1, 7, .82, .475, .535)):
        for k in range(count):
            t = (k + .5 + ring * .3) / count * math.tau; d = V((math.sin(t), 0, math.cos(t))); p = V((d.x * a, y, d.z * b - .04)); q = V((d.x * a * .8, y + .13, d.z * b * .8 - .04)); w = V((d.z, 0, -d.x)) * .012; o = V((d.x, .6, d.z)) * .008
            m.poly([p - w + o, p + w + o, q + w + o, q - w + o], "glow", rgb(glow), want=V((d.x, .8, d.z)))
    m.part(BODY)
    for ring, count, y, a, b, r in ((0, 11, .62, .62, .7, .15), (1, 7, .81, .42, .48, .155), (2, 1, .93, 0, 0, .19)):
        for k in range(count):
            t = (k + ring * .3) / count * math.tau; m.rock(r, math.sin(t) * a, y, math.cos(t) * b - .04, "rock", "#566070" if k % 2 else "#414B5A", .62, .12)
    def crystal(p, d, h, r):
        p, d = V(p), V(d).normalized(); m.rod(p - d * .05, p + d * h * .72, r, "glow", glow, 6, r * .82); m.rod(p + d * h * .72, p + d * h, r * .82, "glow", "#D0FFF8", 6, .002)
    m.part(BODY, None, GLOW)
    for x, y, z, dx, dz, h, r in ((.0, 1.0, .06, .1, .2, .42, .06), (.13, .97, -.05, .5, -.1, .32, .048), (-.14, .97, 0, -.55, .1, .3, .046), (.04, .97, -.2, .1, -.6, .34, .05), (-.36, .82, -.28, -.7, -.5, .24, .038), (.38, .82, .2, .8, .4, .23, .036), (-.08, .95, .2, -.2, .7, .22, .034)): crystal((x, y, z), (dx, 1, dz), h, r)
    m.part(NECK, _ramp((0, .45, .5), (0, .5, .75), None)); m.tube([(0, .44, .42, .2, .16), (0, .46, .6, .175, .15), (0, .5, .74, .15, .135), (0, .53, .84, .14, .12)], "rock", hide, 12)
    m.part(HEAD); m.tube([(0, .57, .76, .12, .09), (0, .58, .83, .185, .135), (0, .57, .95, .19, .135), (0, .54, 1.07, .14, .1), (0, .5, 1.17, .07, .07), (0, .46, 1.21, .02, .04)], "rock", hide, 13)
    for s in (-1, 1): m.rock(.075, s * .13, .68, .9, "rock", "#566070", .7); m.part(HEAD, None, GLOW); m.ball(s * .155, .61, 1.02, .022, .022, .03, "glow", glow, 7, 4); m.part(HEAD)
    m.part(JAW); m.tube([(0, .46, .84, .13, .05), (0, .43, .98, .125, .045), (0, .42, 1.1, .07, .03), (0, .425, 1.15, .025, .015)], "rock", pale, 11)
    _legs(m, .43, [(.55, .36, .12, .15), (.42, .38, .16, .17), (.28, .40, .145, .15), (.14, .42, .13, .135), (.06, .43, .145, .155), (0, .43, .15, .16)], [(.55, -.42, .12, .15), (.42, -.42, .16, .17), (.28, -.43, .145, .15), (.14, -.43, .13, .135), (.06, -.42, .145, .155), (0, -.42, .15, .16)], hide, "rock", wide=1.12)
    for s, lf, lb in ((1, LEG_FL, LEG_BL), (-1, LEG_FR, LEG_BR)):
        for l, z in ((lf, .56), (lb, -.29)):
            m.part(l)
            for t in (-1, 0, 1): m.rod((s * .48 + t * .08, .06, z - .02), (s * .48 + t * .09, .005, z + .085), .034, "leather", "#B4AF9C", 6, .008)
    m.part(TAIL, lambda p: (-.6 - p.z) / .4); m.tube([(0, .4, -.58, .13, .1), (0, .33, -.74, .09, .075), (0, .24, -.9, .05, .045), (0, .2, -1.02, .01, .01)], "rock", hide, 10)
    return m
