"""The monsters and labyrinth guardians that stand upright or float. Arms use the joints of the hind legs."""
from beasts import (_Beast, _mix, _ramp, _hex, V, UP, R, rgb, vary, math, kit, BODY, LEG_FL, LEG_FR, ARM_L, ARM_R, NECK, HEAD, WING_L, WING_R, SPIN, WAVE, OWN, GLOW)

SIDES = ((1, LEG_FL, ARM_L), (-1, LEG_FR, ARM_R))


def _plain(a, b=None, up=0.0, rough=0.06):
    return lambda p, n: [x * R.uniform(1 - rough, 1 + rough) for x in _mix(a, b or a, n.y * 0.5 + 0.5 + up)]


def _rune(m, c, u, v, size, color, kind=0):
    """A few glowing strokes on a flat side: `u` to its right, `v` upward."""
    c, u, v = V(c), V(u).normalized(), V(v).normalized(); n = u.cross(v); old = (m.slot,); m.slot = GLOW
    strokes = [[((0, -1), (0, 1)), ((-.6, .3), (0, 1)), ((.6, .3), (0, 1)), ((-.5, -.5), (.5, -.5))], [((-.5, -1), (-.5, 1)), ((-.5, 1), (.5, .4)), ((.5, .4), (-.5, -.1)), ((-.5, -.1), (.6, -1))], [((0, -1), (.7, 0)), ((.7, 0), (0, 1)), ((0, 1), (-.7, 0)), ((-.7, 0), (0, -1)), ((0, -.35), (0, .35))], [((-.6, -1), (.6, 1)), ((-.6, 1), (.6, -1)), ((-.7, 0), (.7, 0))]][kind % 4]
    for a, b in strokes:
        a, b = (c + u * q[0] * size + v * q[1] * size + n * .003 for q in (a, b)); w = (b - a).normalized().cross(n) * size * .13
        m.poly([a - w, b - w, b + w, a + w], "glow", rgb(color), want=n)
    m.slot = old[0]


def _golem(name, seed, stone, trim, light, old=False):
    R.seed(seed); m = _Beast(name); S = "stone"
    def blk(size, c, col=stone, **k): m.block(size, c, S, col, jitter=.008, chamfer=.028, **k)
    m.part(BODY)
    blk((.34, .13, .24), (0, .455, 0)); blk((.28, .12, .2), (0, .56, .01), trim)
    blk((.54, .2, .33), (0, .70, 0)); blk((.66, .22, .38), (0, .90, -.01), taper=.86)
    m.rock(.16, -.16, 1.0, -.1, S, stone, .6, .15); m.rock(.14, .18, 1.0, -.1, S, trim, .6, .15); m.rock(.13, 0, .97, -.19, S, stone, .8, .2)
    m.part(BODY, None, GLOW); m.ball(0, .80, .165, .075, .075, .035, "glow", light, 8, 5)
    m.part(BODY)
    for k in range(8):
        t = k / 8 * math.tau; m.block((.05, .05, .05), (math.sin(t) * .1, .80 + math.cos(t) * .1, .185), "metal" if old else S, "#C9A24A" if old else trim, chamfer=.01)
    _rune(m, (.2, .72, .17), (1, 0, 0), (0, 1, 0), .045, light, 0); _rune(m, (-.2, .72, .17), (1, 0, 0), (0, 1, 0), .045, light, 1); _rune(m, (0, .9, -.21), (-1, 0, 0), (0, 1, 0), .08, light, 2)
    m.part(HEAD)
    if old:  # A carved mask under a crest.
        blk((.2, .22, .2), (0, 1.13, .06)); m.block((.17, .2, .04), (0, 1.12, .165), "metal", "#D8B45C", chamfer=.014)
        m.block((.05, .13, .03), (0, 1.11, .19), "metal", "#C9A24A", chamfer=.01)
        for k, (x, h) in enumerate(((0, .3), (-.085, .22), (.085, .22), (-.16, .13), (.16, .13))): m.block((.06, h, .05), (x, 1.22 + h / 2, .05 - abs(x) * .3), "metal" if k % 2 == 0 else S, "#D8B45C" if k % 2 == 0 else trim, chamfer=.014, taper=.4)
    else:
        blk((.24, .17, .22), (0, 1.09, .05)); blk((.27, .06, .24), (0, 1.19, .05), trim); m.block((.1, .07, .05), (0, 1.03, .165), S, trim, chamfer=.012)
    m.part(HEAD, None, GLOW)
    for s in (-1, 1): m.block((.052, .02, .014), (s * .05, 1.125 if old else 1.11, .188 if old else .165), "glow", light, chamfer=.004)
    for s, leg, arm in SIDES:
        m.part(leg); blk((.17, .19, .19), (s * .14, .335, 0), trim); blk((.2, .17, .22), (s * .15, .145, .0)); blk((.22, .07, .3), (s * .15, .035, .035), trim)
        _rune(m, (s * .15, .15, .112), (1, 0, 0), (0, 1, 0), .035, light, 3 + s)
        m.part(arm); blk((.24, .19, .26), (s * .44, .97, -.01), axes=[(1, s * .25, 0), (-s * .25, 1, 0), (0, 0, 1)]); blk((.15, .2, .17), (s * .44, .78, 0), trim)
        blk((.21, .24, .24), (s * .455, .535, .02)); m.block((.23, .05, .26), (s * .455, .62, .02), "metal" if old else S, "#C9A24A" if old else trim, chamfer=.012); blk((.19, .14, .21), (s * .455, .345, .035), trim)
        for k in range(3): m.block((.05, .1, .07), (s * .455 + (k - 1) * .062, .245, .07), S, stone, chamfer=.014)
        _rune(m, (s * .455, .52, .142), (1, 0, 0), (0, 1, 0), .05, light, 1 + s); _rune(m, (s * .562, .54, .02), (0, 0, -s), (0, 1, 0), .06, light, 2)
        if old: m.part(arm); m.block((.1, .16, .1), (s * .47, 1.12, -.02), "metal", "#D8B45C", axes=[(1, s * .4, 0), (-s * .4, 1, 0), (0, 0, 1)], chamfer=.02, taper=.3)
    if old:
        for k in range(8):  # Stones and light that circle it.
            t = k / 8 * math.tau; r = .82; y = .82 + (.13 if k % 2 else -.1); c = V((math.sin(t) * r, y, math.cos(t) * r)); m.part(SPIN)
            if k % 2: m.rock(.07, *c, S, stone, 1.3, .2); _rune(m, c + V((math.sin(t), 0, math.cos(t))) * .072, (math.cos(t), 0, -math.sin(t)), (0, 1, 0), .04, light, k)
            else: m.part(SPIN, None, GLOW); m.rod(c + V((0, -.08, 0)), c, .003, "glow", light, 5, .035); m.rod(c, c + V((0, .12, 0)), .035, "glow", light, 5, .002)
    return m


def beast_construct():
    return _golem("beast_construct", 31, "#8C8578", "#6F6A60", "#62E6FF")


def beast_guardian():
    return _golem("beast_guardian", 32, "#D2CAB6", "#A79C86", "#FFC24A", True)


def _flame(m, base, h, r, tilt=(0, 0, 0), pull0=None, colors=("#FF5A14", "#FFB22E", "#FFF0A0"), limb=WAVE):
    b = V(base); y0 = b.y; m.part(limb, pull0 or (lambda p: (p.y - y0) / h), GLOW); m.held = limb != WAVE; t = V(tilt)
    for k, c in enumerate(colors):
        f = 1 - k * .27; q = b + V((0, 0, .01 * k * 0)); m.rod(q - UP * r * .6, q + (UP * h * .4 + t * h * .4) * f, r * .55 * f, "glow", c, 6, r * f); m.rod(q + (UP * h * .4 + t * h * .4) * f, q + (UP * h + t * h * 1.3) * f, r * f, "glow", c, 6, .002)


def beast_cinder():
    R.seed(33); m = _Beast("beast_cinder"); hot, coal = "#FF7A1E", ["#2B2422", "#3A2F2B", "#1F1A1A"]
    def lumps(points, r, off, squash=.8):
        for p in points: m.rock(r * R.uniform(.85, 1.15), *p, "rock", R.choice(coal), squash, .18)
    m.part(BODY, None, GLOW); m.tube([(0, .42, 0, .07, .07), (0, .52, 0, .13, .11), (0, .66, 0, .17, .14), (0, .82, 0, .21, .16), (0, .94, 0, .16, .13), (0, 1.0, .01, .07, .07)], "glow", lambda p, n: _mix("#FF4A10", "#FFC040", (p.y - .4) * 1.4), 12)
    m.part(BODY)
    for y, r, a, count, s in ((.47, .085, .1, 6, .8), (.61, .095, .135, 7, .8), (.76, .11, .18, 7, .8), (.91, .11, .185, 7, .8)):
        for k in range(count): t = (k + (y * 7) % 1) / count * math.tau; m.rock(r * R.uniform(.85, 1.1), math.sin(t) * a, y, math.cos(t) * a * .8, "rock", R.choice(coal), s, .2)
    m.part(HEAD, None, GLOW); m.ball(0, 1.10, .04, .085, .1, .085, "glow", "#FFB030", 9, 6)
    for s in (-1, 1): m.ball(s * .042, 1.115, .125, .024, .016, .012, "glow", "#FFF6C0", 6, 4)
    m.part(HEAD); m.rock(.095, 0, 1.17, .01, "rock", coal[0], .6, .15); m.rock(.075, 0, 1.015, .085, "rock", coal[1], .5, .1)
    for s in (-1, 1): m.rock(.055, s * .09, 1.1, .02, "rock", coal[1], 1.2, .15)
    m.rock(.05, 0, 1.165, .11, "rock", coal[2], .5, .1)
    for x, z, h, r in ((0, 0, .34, .075), (.07, -.02, .24, .05), (-.07, -.02, .26, .05), (0, -.08, .28, .06)): _flame(m, (x, 1.17, z), h, r, (x * 1.5, 0, -.25))
    for s, leg, arm in SIDES:
        x = s * .13
        m.part(leg, None, GLOW); m.tube([(x * .8, .46, 0, .06, .06), (x, .24, .01, .05, .055), (x * 1.05, .06, 0, .05, .06)], "glow", _plain(hot, "#FFC040"), 8)
        m.part(leg)
        for y, r in ((.38, .095), (.22, .085), (.08, .1)):
            for k in range(3): t = k / 3 * math.tau + y * 9; m.rock(r * .8, x * 1.02 + math.sin(t) * r * .5, y, .01 + math.cos(t) * r * .55, "rock", R.choice(coal), .85, .18)
        m.rock(.09, x * 1.05, .035, .07, "rock", coal[0], .45, .1)
        X = s * .36
        m.part(arm, None, GLOW); m.tube([(s * .24, .93, 0, .06, .06), (s * .33, .85, 0, .06, .06), (X, .68, 0, .045, .05), (X * 1.04, .5, .02, .05, .055), (X * 1.04, .37, .03, .05, .05)], "glow", _plain(hot, "#FFC040"), 8)
        m.part(arm); m.rock(.135, s * .32, .93, 0, "rock", coal[0], .8, .18)
        for y, r in ((.75, .085), (.55, .1), (.42, .105)):
            for k in range(3): t = k / 3 * math.tau + y * 5; m.rock(r * .8, X * 1.03 + math.sin(t) * r * .5, y, .02 + math.cos(t) * r * .5, "rock", R.choice(coal), .9, .18)
        for k in range(3): m.rod((X * 1.04 + (k - 1) * .05, .36, .05), (X * 1.04 + (k - 1) * .06, .25, .09), .028, "rock", coal[1], 5, .012)
        _flame(m, (s * .33, 1.0, -.02), .24, .055, (s * .25, 0, -.2))
    return m


def _robe(m, rings, color, hem=.2, frays=16, mat="weave", z0=0.0, sides=20, wave=True):
    """Cloth that hangs from the first ring down to a torn hem."""
    top, low = rings[0][1], rings[-1][1]
    m.part(WAVE if wave else BODY, lambda p: max(0, (top - p.y) / (top - low)) ** 1.6 * .9)
    fold = lambda p, n: [x * (0.8 + .3 * (math.sin(math.atan2(p.x, p.z) * 7 + p.y * 3) * .5 + .5)) for x in color(p, n)]
    m.tube(rings, mat, fold, sides, ends=(True, False))
    _, y, z, a, b = rings[-1]
    for k in range(frays):
        t0, t1 = k / frays * math.tau, (k + 1) / frays * math.tau; p, q = (V((math.sin(t) * a, y, z + math.cos(t) * b)) for t in (t0, t1)); mid = (p + q) / 2 + V((R.uniform(-.02, .02), -hem * R.uniform(.35, 1), R.uniform(-.02, .02)))
        m.poly([p, q, mid], mat, fold(mid, V((0, 0, 1))), want=V((mid.x, 0, mid.z - z)))


def _hand(m, x, y, z, s, color, size=1.0, mat="skin"):
    m.ball(x, y, z, .032 * size, .036 * size, .026 * size, mat, color, 7, 4)
    for k in range(4):
        a = V((x + (k - 1.5) * .017 * size, y - .02 * size, z + .008)); b = a + V((s * .004 * (k - 1), -.045 * size, .012)); m.rod(a, b, .0085 * size, mat, color, 5, .007 * size); m.rod(b, b + V((0, -.04 * size, .022 * size)), .007 * size, mat, color, 5, .001)


def _sleeve(m, s, arm, color, sh, y0, y1, r0, r1, mat="weave", z=.02):
    m.part(arm, lambda p: (y0 + .03 - p.y) / .12 + .15)
    m.tube([(s * sh * .8, y0 + .02, 0, r0 * .8, r0 * .85), (s * sh, y0 - .06, 0, r0, r0), (s * sh * 1.12, (y0 + y1) / 2, z * .5, (r0 + r1) * .48, (r0 + r1) * .5), (s * sh * 1.16, y1, z, r1, r1 * 1.15)], mat, color, 11, ends=(True, True))


def beast_wraith():
    R.seed(34); m = _Beast("beast_wraith"); dark, violet, glow = "#2A2338", "#5A4A7E", "#C69BFF"
    cloth = _plain("#1E1A2A", violet, .05)
    m.part(BODY, None, GLOW); m.ball(0, .78, .06, .05, .06, .04, "glow", glow, 8, 5)
    _robe(m, [(0, .98, 0, .1, .09), (0, .92, 0, .2, .13), (0, .78, 0, .21, .15), (0, .6, 0, .2, .16), (0, .42, -.02, .24, .2), (0, .26, -.05, .29, .25)], cloth, .24, 18)
    m.part(BODY); m.tube([(0, .99, 0, .13, .11), (0, .95, .0, .225, .15), (0, .88, .0, .25, .17)], "weave", _plain(dark, violet), 16, ends=(True, False))
    for k in range(12): t = k / 12 * math.tau; m.poly([(math.sin(t - .26) * .25, .88, math.cos(t - .26) * .17), (math.sin(t + .26) * .25, .88, math.cos(t + .26) * .17), (math.sin(t) * .26, .88 - R.uniform(.05, .13), math.cos(t) * .18)], "weave", vary(dark, .2), want=V((math.sin(t), 0, math.cos(t))))
    m.part(HEAD); m.tube([(0, .96, -.01, .1, .1), (0, 1.03, -.01, .12, .125), (0, 1.12, -.015, .125, .13), (0, 1.2, -.035, .1, .105), (0, 1.26, -.08, .05, .055), (0, 1.29, -.14, .008, .01)], "weave", _plain("#1E1A2A", violet), 14)
    m.tube([(0, 1.095, .06, .092, .115), (0, 1.095, .125, .088, .112), (0, 1.09, .135, .07, .092)], "weave", _plain(violet, violet), 14, ends=(True, False)); m.poly([(math.sin(k / 14 * math.tau) * .07, 1.09 + math.cos(k / 14 * math.tau) * .092, .134) for k in range(14)], "skin", rgb("#050409"), want=V((0, 0, 1)))
    m.part(HEAD, None, GLOW)
    for s in (-1, 1): m.poly([(s * .012, 1.10, .138), (s * .05, 1.125, .138), (s * .046, 1.10, .138), (s * .028, 1.09, .138)], "glow", rgb("#E8D0FF"), want=V((0, 0, 1)))
    for s, _, arm in SIDES:
        _sleeve(m, s, arm, cloth, .21, .93, .56, .062, .1); m.part(arm)
        m.tube([(s * .243, .60, .02, .05, .055), (s * .245, .545, .02, .02, .022), (s * .245, .5, .025, .017, .019)], "skin", _plain("#A79FB8"), 7); _hand(m, s * .245, .47, .035, s, "#B6AEC8", 1.35)
        for k in range(5): t = k / 5 * math.tau; m.poly([(s * .243 + math.sin(t) * .1, .56, .02 + math.cos(t) * .115), (s * .243 + math.sin(t + .9) * .1, .56, .02 + math.cos(t + .9) * .115), (s * .243 + math.sin(t + .45) * .1, .46 - k % 2 * .05, .02 + math.cos(t + .45) * .11)], "weave", vary(dark, .2), want=V((math.sin(t), 0, math.cos(t))))
    for k in range(6):
        t = k / 6 * math.tau; c = V((math.sin(t) * .42, .55 + .14 * (k % 3), math.cos(t) * .42)); m.part(SPIN, None, GLOW); m.rod(c - UP * .025, c + UP * .02, .004, "glow", glow, 5, .016); m.rod(c + UP * .02, c + UP * .075, .016, "glow", "#EBD8FF", 5, .001)
    return m


def beast_archon():
    R.seed(35); m = _Beast("beast_archon"); steel, trim, ember, ash = "#34302F", "#7C5A3A", "#FF6A1E", "#5B5552"
    _robe(m, [(0, .66, 0, .15, .12), (0, .55, 0, .19, .16), (0, .35, -.02, .25, .22), (0, .14, -.05, .31, .29)], _plain("#241E20", "#4A3A38"), .13, 18)
    m.part(WAVE, lambda p: max(0, .95 - p.y) * 1.0)  # Cloak of ash behind.
    m.tube([(0, .98, -.10, .2, .05), (0, .8, -.17, .27, .05), (0, .5, -.24, .33, .05), (0, .16, -.33, .4, .05)], "weave", _plain("#3A3433", ash), 16)
    for k in range(9): x = (k - 4) / 4 * .37; m.poly([(x - .05, .17, -.34), (x + .05, .17, -.34), (x, .17 - R.uniform(.05, .16), -.36)], "weave", vary("#3A3433", .2), want=V((0, 0, -1)))
    m.part(BODY); m.tube([(0, .62, 0, .15, .115), (0, .7, 0, .145, .11), (0, .82, .005, .19, .14), (0, .93, 0, .2, .14), (0, 1.0, -.01, .1, .09)], "metal", _plain(steel, "#6A6260"), 14)
    m.block((.2, .055, .15), (0, .635, .02), "metal", trim, chamfer=.012)
    for s in (-1, 1):
        m.block((.12, .11, .03), (s * .075, .86, .135), "metal", "#4A4442", axes=[(1, 0, -s * .35), (0, 1, .1), (s * .35, 0, 1)], chamfer=.014)
        for k in range(3): m.block((.09, .035, .02), (s * .055, .77 - k * .04, .122), "metal", "#45403E", axes=[(1, 0, -s * .3), (0, 1, 0), (s * .3, 0, 1)], chamfer=.006)
    m.part(BODY, None, GLOW); m.ball(0, .855, .15, .026, .034, .018, "glow", ember, 6, 4)
    for a, b in (((0, .81), (.0, .67)), ((.0, .78), (.05, .73)), ((0, .74), (-.045, .69)), ((-.13, .92), (-.09, .83)), ((.13, .92), (.1, .84))): m.rod((a[0], a[1], .137), (b[0], b[1], .13), .006, "glow", ember, 4, .003)
    m.part(HEAD); m.tube([(0, .99, .01, .05, .05), (0, 1.04, .03, .06, .065), (0, 1.1, .03, .078, .088), (0, 1.17, .02, .08, .09), (0, 1.225, .005, .055, .065), (0, 1.245, 0, .02, .02)], "skin", _plain("#A89C8C", "#D2C8B4"), 12)
    m.tube([(0, 1.13, .01, .088, .1), (0, 1.19, .005, .092, .1), (0, 1.25, -.005, .065, .075), (0, 1.28, -.01, .015, .02)], "metal", _plain(steel, "#6A6260"), 12, ends=(False, True)); m.block((.03, .09, .02), (0, 1.13, .118), "metal", trim, chamfer=.006)
    for s in (-1, 1):
        m.ball(s * .032, 1.105, .104, .022, .018, .016, "skin", "#120A08", 7, 4); m.block((.028, .1, .04), (s * .072, 1.08, .07), "metal", steel, chamfer=.008)
        for a, b, r0, r1 in (((s * .07, 1.21, 0), (s * .16, 1.27, -.02), .026, .022), ((s * .16, 1.27, -.02), (s * .2, 1.38, -.01), .022, .015), ((s * .2, 1.38, -.01), (s * .17, 1.5, .03), .015, .002)): m.rod(a, b, r0, "leather", "#1C1716", 7, r1)
        m.part(HEAD, None, GLOW); m.ball(s * .032, 1.105, .117, .011, .008, .008, "glow", "#FFB040", 6, 3); m.part(HEAD)
    for k in range(5): x = (k - 2) * .034; m.rod((x, 1.225, .085 - abs(x) * .5), (x * 1.3, 1.31 + (.05 if k == 2 else 0) - abs(x) * .3, .085 - abs(x) * .5), .012, "metal", trim, 5, .002)
    for k in range(5): m.poly([(-.03 + k * .012, 1.055, .098), (-.021 + k * .012, 1.055, .098), (-.0255 + k * .012, 1.035, .096)], "skin", rgb("#E8DEC8"), want=V((0, 0, 1)))
    for s, _, arm in SIDES:
        _sleeve(m, s, arm, _plain("#2A2325", "#4A3A38"), .24, .93, .56, .065, .07); m.part(arm)
        for k in range(3): m.tube([(s * (.2 + k * .025), 1.015 - k * .035, 0, .055, .07), (s * (.27 + k * .025), .985 - k * .045, 0, .1 - k * .01, .12 - k * .01), (s * (.31 + k * .02), .90 - k * .05, 0, .085, .11)], "metal", _plain(steel if k else "#4A4442", "#7A706C"), 10)
        for z in (-.05, .04): m.rod((s * .28, 1.03, z), (s * .37, 1.17, z * 1.4), .024, "leather", "#1C1716", 6, .002)
        m.tube([(s * .275, .72, .01, .062, .068), (s * .28, .6, .02, .056, .062), (s * .28, .53, .022, .062, .066)], "metal", _plain(steel, "#6A6260"), 9); _hand(m, s * .28, .485, .035, s, "#3C3634", 1.25, "metal")
    m.part(ARM_R); m.held = True; h = V((-.28, .45, .055))  # A great sword of cooled lava, point down.
    m.rod(h + V((0, .13, 0)), h + V((0, -.07, 0)), .014, "leather", "#1C1210", 6); m.ball(h.x, h.y + .15, h.z, .024, .024, .024, "metal", trim, 6, 4); m.block((.19, .035, .04), h + V((0, -.075, 0)), "metal", trim, chamfer=.01)
    m.block((.062, .3, .02), h + V((0, -.235, 0)), "rock", "#2A2220", chamfer=.008); m.rod(h + V((0, -.38, 0)), h + V((0, -.44, 0)), .03, "rock", "#2A2220", 4, .002)
    m.part(ARM_R, None, GLOW); m.held = True
    for z in (-1, 1): m.poly([h + V((-.008, -.1, z * .0125)), h + V((.008, -.1, z * .0125)), h + V((.012, -.24, z * .0125)), h + V((0, -.38, z * .0125)), h + V((-.012, -.24, z * .0125))], "glow", rgb(ember), want=V((0, 0, z)))
    _flame(m, (.28, .47, .06), .17, .038, limb=ARM_L)
    for k in range(9): t = k / 9 * math.tau; m.part(SPIN, None, GLOW); m.ball(math.sin(t) * .42, .25 + (k * .37 % 1) * .8, math.cos(t) * .42, .012, .014, .012, "glow", ember, 5, 3)
    return m


def beast_sovereign():
    R.seed(36); m = _Beast("beast_sovereign"); white, violet, gold, light = "#E9E2F0", "#4B2E86", "#D9B04C", "#D7A6FF"
    _robe(m, [(0, .74, 0, .12, .1), (0, .62, 0, .16, .14), (0, .4, 0, .24, .22), (0, .16, -.02, .33, .31)], _plain("#D2C8E2", white), .1, 22, sides=22)
    m.part(WAVE, lambda p: max(0, (.72 - p.y) / .6) ** 1.6 * .9)
    for z, w in ((1, .07), (-1, .1)): 
        for (y0, r0, w0), (y1, r1, w1) in zip(((.72, .125, .6), (.6, .165, .8), (.4, .245, 1), (.17, .33, 1.25)), ((.6, .165, .8), (.4, .245, 1), (.17, .33, 1.25), (.06, .33, .1))): m.poly([(-w * w0, y0, z * r0), (w * w0, y0, z * r0), (w * w1, y1, z * r1), (-w * w1, y1, z * r1)], "weave", rgb(violet), want=V((0, .2, z)))
    m.part(WAVE, lambda p: max(0, 1 - p.y) * .9); m.tube([(0, 1.0, -.08, .16, .04), (0, .8, -.17, .24, .045), (0, .45, -.28, .34, .05), (0, .08, -.42, .45, .05)], "weave", _plain(violet, "#6B45B4"), 16)
    m.part(BODY); m.tube([(0, .70, 0, .125, .1), (0, .78, 0, .125, .1), (0, .9, .005, .17, .125), (0, .99, 0, .16, .11), (0, 1.05, 0, .06, .06), (0, 1.11, .005, .05, .05)], "weave", _plain("#CFC4E0", white), 14)
    m.tube([(0, .72, 0, .134, .11), (0, .76, 0, .134, .11)], "metal", _plain(gold), 14); m.tube([(0, 1.0, 0, .175, .125), (0, 1.045, 0, .1, .09)], "metal", _plain(gold, "#F2D788"), 14, ends=(False, False))
    for s in (-1, 1): m.rod((s * .14, .98, .1), (0, .78, .125), .012, "metal", gold, 5)
    m.part(BODY, None, GLOW); m.ball(0, .9, .135, .036, .05, .022, "glow", light, 6, 4)
    m.part(HEAD); m.tube([(0, 1.1, .02, .045, .05), (0, 1.14, .03, .062, .07), (0, 1.2, .025, .073, .083), (0, 1.27, .015, .066, .076), (0, 1.31, .0, .025, .03)], "skin", _plain("#CFC6D8", "#F4F0F8"), 13)
    m.tube([(0, 1.24, 0, .08, .088), (0, 1.29, 0, .084, .092)], "metal", _plain(gold, "#F2D788"), 14)
    for k in range(9): t = (k - 4) / 9 * math.tau; h = .2 - abs(k - 4) * .027; d = V((math.sin(t), 0, math.cos(t))); m.rod(V((d.x * .082, 1.27, d.z * .09)), V((d.x * .1, 1.27 + h, d.z * .11)), .017, "metal", gold, 5, .002)
    for k in range(10): t = 2.0 + k / 9 * 2.28; m.tube([(math.sin(t) * .06, 1.27, math.cos(t) * .065, .02, .02), (math.sin(t) * .085, 1.1, math.cos(t) * .09 - .01, .022, .018), (math.sin(t) * .1, .9, math.cos(t) * .09 - .06, .005, .005)], "hair", _plain("#C9BEDC", "#F4F0FA"), 5)
    m.part(HEAD, None, GLOW)
    for s in (-1, 1): m.ball(s * .028, 1.205, .102, .0145, .007, .006, "glow", "#E8C8FF", 6, 3)
    m.ball(0, 1.32, .1, .016, .024, .014, "glow", light, 6, 3)
    for s, _, arm in SIDES:
        _sleeve(m, s, arm, _plain("#D2C8E2", white), .2, .97, .62, .055, .095); m.part(arm); m.tube([(s * .231, .64, .02, .097, .112), (s * .232, .615, .02, .1, .116)], "metal", _plain(gold), 11); m.tube([(s * .215, 1.03, 0, .05, .06), (s * .245, .97, 0, .08, .09)], "metal", _plain(gold, "#F2D788"), 9); m.rod((s * .232, .62, .02), (s * .235, .56, .03), .02, "skin", "#E6DEEE", 7); _hand(m, s * .235, .54, .035, s, "#E6DEEE", 1.15)
    m.part(ARM_R); m.held = True; h = V((-.235, .5, .065)); m.rod(h + V((0, -.42, 0)), h + V((0, .62, 0)), .012, "metal", gold, 7)
    for k in range(5): t = k / 5 * math.tau; a = h + V((0, .6, 0)); b = a + V((math.sin(t) * .06, .08, math.cos(t) * .06)); m.rod(a, b, .009, "metal", gold, 5); m.rod(b, a + V((math.sin(t) * .035, .19, math.cos(t) * .035)), .009, "metal", gold, 5, .002)
    m.part(ARM_R, None, GLOW); m.held = True; c = h + V((0, .71, 0)); m.rod(c - UP * .055, c, .004, "glow", light, 6, .035); m.rod(c, c + UP * .075, .035, "glow", "#F0DCFF", 6, .002)
    for s, w in ((1, WING_L), (-1, WING_R)):  # Wings of floating crystal blades.
        for k in range(5):
            m.part(w, None, GLOW); t = .35 + k * .3; a = V((s * .2, .96 - k * .02, -.16)); d = V((s * math.sin(t), math.cos(t), -.12)).normalized(); L = (.66, .72, .66, .52, .38)[k]; p = a + d * .13; q = a + d * (.13 + L * .3); e = a + d * (.13 + L); u = d.cross(V((0, 0, 1))).normalized() * .05; n = V((0, 0, .016))
            for x, y, c in ((u, n, "#C58CFF"), (-u, n, "#9A62F0"), (u, -n, "#8A55E0"), (-u, -n, "#B27CFF")): m.poly([p, q + x, e, q + y], "glow", rgb(c), want=y + x * .3)
    for k in range(8): t = k / 8 * math.tau; c = V((math.sin(t) * .52, .34 + .1 * (k % 2), math.cos(t) * .52)); m.part(SPIN, None, GLOW); m.rod(c - UP * .05, c, .003, "glow", light, 5, .022); m.rod(c, c + UP * .07, .022, "glow", "#F0DCFF", 5, .001)
    return m


def beast_tempest():
    R.seed(37); m = _Beast("beast_tempest"); cloud, dark, bolt, rift = "#5D7391", "#1E2A44", "#9FE8FF", "#B07CFF"
    m.part(WAVE, lambda p: max(0, (.62 - p.y)) * 1.1)
    m.tube([(0, .64, 0, .17, .13), (0, .54, 0, .19, .16), (0, .42, .02, .17, .16), (0, .3, .0, .13, .12), (0, .18, -.03, .085, .08), (0, .08, -.02, .045, .04), (0, 0, .02, .01, .01)], "hide", lambda p, n: _mix(dark, cloud, .5 + .5 * math.sin(math.atan2(p.x, p.z) * 2 + p.y * 26)), 18)
    for k in range(20):  # Rolls of cloud that wind down the funnel.
        f = k / 19; t = f * 13; r = .07 + .17 * f; m.part(WAVE, lambda p: max(0, (.62 - p.y)) * 1.1); m.ball(math.sin(t) * r, .1 + f * .46, math.cos(t) * r, .05 + f * .045, .035 + f * .03, .05 + f * .045, "hide", _hex(_mix(cloud, "#C4D4E4", R.uniform(.1, .8))), 7, 4)
    m.part(BODY); m.tube([(0, .58, 0, .15, .11), (0, .68, 0, .135, .1), (0, .8, .01, .18, .13), (0, .92, .01, .225, .145), (0, 1.0, 0, .16, .115), (0, 1.05, 0, .07, .07)], "hide", _plain("#2E4468", "#5F82AE"), 16)
    for s in (-1, 1): m.ball(s * .085, .9, .115, .085, .06, .045, "hide", "#4A6894", 9, 5); [m.ball(s * .042, .77 - k * .055, .105, .036, .026, .024, "hide", "#42608A", 7, 4) for k in range(3)]
    m.part(BODY, None, GLOW)
    for pts in (((0, .98), (.03, .9), (-.02, .84), (.02, .76), (-.01, .66)), ((.03, .9), (.1, .86), (.13, .8)), ((-.02, .84), (-.09, .82), (-.14, .76))):
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]): m.rod((x0, y0, .16 - abs(x0) * .4 - max(0, .82 - y0) * .2), (x1, y1, .16 - abs(x1) * .4 - max(0, .82 - y1) * .2), .0085, "glow", bolt, 4, .006)
    m.part(HEAD); m.tube([(0, 1.03, .01, .05, .05), (0, 1.08, .03, .068, .075), (0, 1.15, .03, .082, .09), (0, 1.22, .015, .072, .08), (0, 1.26, 0, .03, .03)], "hide", _plain("#3A557E", "#6E93BE"), 12)
    m.block((.12, .022, .03), (0, 1.175, .112), "hide", dark, chamfer=.006); m.block((.055, .012, .02), (0, 1.09, .1), "hide", "#101828", chamfer=.003)
    for s in (-1, 1):
        m.part(HEAD); m.rod((s * .06, 1.2, .0), (s * .15, 1.27, -.05), .024, "leather", "#CFE0EE", 6, .017); m.rod((s * .15, 1.27, -.05), (s * .17, 1.42, -.03), .017, "leather", "#EAF4FF", 6, .001)
        m.part(HEAD, None, GLOW); m.ball(s * .032, 1.155, .113, .0165, .0095, .008, "glow", "#E8FBFF", 6, 3)
    for k in range(9): x = (k - 4) * .02; z0 = -.02 - R.random() * .03; m.part(WAVE, lambda p: max(0, -.02 - p.z) * 2.2); m.rod((x, 1.24, z0), (x * 2.4, 1.31 + R.uniform(-.03, .05), z0 - .13), .03, "hide", _hex(_mix(cloud, "#D8E4F0", R.random())), 5, .022); m.rod((x * 2.4, 1.3, z0 - .13), (x * 3.4, 1.27 + R.uniform(-.05, .06), z0 - .3), .022, "hide", "#C4D4E4", 5, .001)
    for s, _, arm in SIDES:
        m.part(arm); m.ball(s * .27, .96, 0, .095, .09, .09, "hide", "#4A6894", 10, 6)
        m.tube([(s * .27, .94, 0, .07, .07), (s * .32, .82, 0, .068, .068), (s * .335, .72, .0, .05, .05), (s * .345, .62, .01, .062, .062), (s * .345, .5, .02, .042, .044)], "hide", _plain("#2E4468", "#5F82AE"), 10); m.tube([(s * .345, .63, .01, .072, .072), (s * .345, .52, .018, .058, .06)], "metal", _plain("#8A97A8", "#D0DAE6"), 10); _hand(m, s * .345, .465, .035, s, "#5F82AE", 1.5, "hide")
        m.part(arm, None, GLOW); m.held = True; c = V((s * .345, .37, .09)); m.ball(*c, .042, .042, .042, "glow", bolt, 8, 5)
        for k in range(5): d = V((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0, 1))).normalized(); e = V((d.y, -d.x, d.z)) * .02; m.rod(c + d * .03, c + d * .07 + e, .006, "glow", "#E8FBFF", 4, .005); m.rod(c + d * .07 + e, c + d * .13 - e, .005, "glow", bolt, 4, .001)
    N = 22  # The torn ring in space behind it.
    for k in range(N):
        t0, t1 = k / N * math.tau, (k + 1) / N * math.tau; r0, r1 = (.46 + (.045 if j % 2 else -.02) for j in (k, k + 1)); a, b = (V((math.sin(t) * r, .98 + math.cos(t) * r, -.2)) for t, r in ((t0, r0), (t1, r1))); m.part(BODY, None, GLOW)
        if k % 6 != 5: m.rod(a, b, .013 + .009 * (k % 3), "glow", rift if k % 2 else "#E0C4FF", 5, .013 + .009 * ((k + 1) % 3))
        if k % 3 == 0: o = (a - V((0, .98, -.2))).normalized(); m.rod(a, a + o * R.uniform(.1, .2) + V((R.uniform(-.05, .05), 0, 0)), .012, "glow", rift, 4, .001)
    for k in range(5):
        t = k / 5 * math.tau; m.part(SPIN, None, GLOW); p = V((math.sin(t) * .38, .55, math.cos(t) * .38))
        for j in range(4): q = p + V((R.uniform(-.05, .05), -.1, R.uniform(-.05, .05))); m.rod(p, q, .009 - j * .002, "glow", bolt, 4, .007 - j * .002); p = q
    return m


def beast_briarwarden():
    R.seed(38); m = _Beast("beast_briarwarden"); bark, deep, leaf, glow = "#6B4F35", "#3A2A1C", ["#4F7A2E", "#6E9A3C", "#3C6426"], "#B8FF5A"
    wood = lambda p, n: [x * (.72 + .45 * (math.sin(math.atan2(p.x, p.z) * 9 + p.y * 5) * .5 + .5)) for x in _mix(deep, bark, .6 + n.y * .3)]
    m.part(BODY); m.tube([(0, .42, 0, .14, .12), (0, .52, 0, .16, .13), (0, .66, .01, .17, .14), (0, .82, 0, .23, .17), (0, .95, -.01, .22, .16), (0, 1.03, 0, .12, .11), (0, 1.1, .02, .09, .085)], "wood", wood, 16)
    m.part(BODY, None, GLOW); m.poly([(0, .92, .165), (.03, .85, .172), (.022, .74, .158), (0, .68, .15), (-.022, .74, .158), (-.03, .85, .172)], "glow", rgb(glow), want=V((0, 0, 1)))
    m.part(BODY)
    for s in (-1, 1): pts = [V((s * x, y, z)) for x, y, z in ((.012, .97, .165), (.055, .88, .18), (.045, .75, .17), (.012, .65, .155))]; [m.rod(a, b, .02, "wood", "#7E6042", 6, .02) for a, b in zip(pts, pts[1:])]
    def vine(points, r=.013, limb=BODY, step=.05):
        m.part(limb)
        for a, b in zip(points, points[1:]):
            m.rod(a, b, r, "wood", "#5C7434", 5)
            if R.random() < .55: d = V((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0, 1))).normalized(); m.rod(b, b + d * .045, .009, "wood", "#C9B37E", 4, .001)
            if R.random() < .5: m.leaves([(*b, .015)], 2, .032, leaf)
    for j in range(2): vine([V((math.sin(t) * (.17 + .07 * f), .5 + .5 * f, math.cos(t) * (.14 + .04 * f))) for k in range(26) for f in [k / 25] for t in [f * 9 + j * 3.1]])
    m.leaves([(s * .2, 1.0, -.05, .1) for s in (-1, 1)] + [(0, 1.02, -.13, .11)], 34, .055, leaf)
    m.part(HEAD); m.tube([(0, 1.08, .04, .06, .06), (0, 1.13, .06, .085, .085), (0, 1.21, .055, .092, .095), (0, 1.29, .03, .08, .085), (0, 1.34, .0, .04, .045)], "wood", wood, 12); m.rod((0, 1.225, .14), (0, 1.155, .185), .022, "wood", bark, 6, .014)
    for k in range(7): x = (k - 3) * .02; m.rod((x, 1.125 - abs(x) * .3, .125 - abs(x) * .5), (x * 1.3, .98 + abs(x) * 1.3 + R.uniform(0, .03), .15 - abs(x)), .014, "leaf", R.choice(["#7F9A4E", "#5F7D3A", "#94A860"]), 5, .002)
    for s in (-1, 1):
        m.rod((s * .075, 1.25, .12), (s * .015, 1.225, .155), .016, "wood", deep, 5, .013)
        m.part(HEAD, None, GLOW); m.ball(s * .042, 1.203, .137, .017, .012, .012, "glow", glow, 6, 4); m.part(HEAD)
        q = lambda x, y, z: V((s * x, y, z)); beam = [q(.05, 1.3, .0), q(.11, 1.42, -.04), q(.22, 1.52, -.04), q(.29, 1.66, .0), q(.27, 1.8, .03)]
        for a, b, r0, r1 in zip(beam, beam[1:], (.028, .024, .019, .013), (.024, .019, .013, .002)): m.rod(a, b, r0, "wood", bark, 6, r1)
        for a, b in ((beam[1], q(.1, 1.55, .06)), (beam[2], q(.18, 1.67, -.1)), (beam[2], q(.34, 1.53, .05)), (beam[3], q(.38, 1.74, -.03))): m.rod(a, b, .013, "wood", bark, 5, .002); m.leaves([(*b, .035)], 9, .038, leaf)
        m.leaves([(*beam[4], .04), (*beam[1], .03)], 10, .042, leaf)
    m.leaves([(0, 1.33, -.05, .08)], 26, .05, leaf)
    for s, leg, arm in SIDES:
        x = s * .12; m.part(leg); m.tube([(x * .75, .5, 0, .08, .085), (x, .38, 0, .085, .09), (x * 1.1, .24, .015, .066, .072), (x * 1.12, .12, .0, .075, .08), (x * 1.15, .03, .01, .11, .12)], "wood", wood, 10)
        for k in range(6): t = k / 6 * math.tau + .3; c = V((x * 1.15, .035, .01)); d = V((math.sin(t), 0, math.cos(t))); m.rod(c + d * .06 + UP * .03, c + d * .17, .03, "wood", bark, 6, .012); m.rod(c + d * .17, c + d * .25 - UP * .025, .012, "wood", deep, 5, .002)
        m.part(arm); m.tube([(s * .2, .96, 0, .07, .075), (s * .31, .9, 0, .075, .075), (s * .37, .76, 0, .052, .055), (s * .385, .62, .01, .062, .065), (s * .39, .46, .03, .075, .075), (s * .39, .38, .035, .05, .05)], "wood", wood, 10)
        for k in range(4): a = V((s * .39 + (k - 1.5) * .034, .39, .045)); b = a + V(((k - 1.5) * .018, -.1, .035)); m.rod(a, b, .018, "wood", bark, 5, .013); m.rod(b, b + V((0, -.09, .045)), .013, "wood", deep, 5, .001)
        vine([V((s * .385 + math.sin(t) * .07, .72 - k * .022, .02 + math.cos(t) * .075)) for k in range(14) for t in [k * .9]], .011, arm)
        m.part(arm); m.leaves([(s * .31, .96, 0, .09)], 22, .05, leaf); m.rod((s * .34, .95, -.02), (s * .47, 1.12, -.06), .028, "wood", bark, 6, .002); m.rod((s * .29, 1.0, .03), (s * .35, 1.14, .05), .02, "wood", bark, 6, .002)
    return m
