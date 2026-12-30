"""The cottages and tents that fill out a settlement. White roofs take the colour each one is given."""
from builds import *


def _small(name, seed):
    R.seed(seed); m = Model(name); m.only_roofs, m.tint = True, 0.0
    return m


def cottage_0():
    m = _small("cottage_0", 211); w, d, h, rh = 0.25, 0.19, 0.165, 0.17
    stone_walls(m, w + 0.012, d + 0.012, -0.12, 0.035, corner=None, course=0.05, length=0.08)
    framed_walls(m, w, d, 0.03, h, LIME, [("win", 0, -0.072, 0.075, 0.036, 0.045, "#4E7A6B"), ("win", 2, 0.0, 0.075, 0.036, 0.045, None)], panel=0.085, t=0.013)
    door(m, 0.035, d / 2 + 0.005, 0.055, 0.115, "#6A4327", arch=False)
    gables(m, w, d, h, rh, over=0.035, struts=False)
    with tinted(m): roof(m, w, d, h, rh, WHITE, over=0.038, thatch=True, sag=0.007)
    m.block((0.042, 0.19, 0.042), (0.08, 0.265, -0.045), "stone", STONES[2], chamfer=0.004); m.block((0.052, 0.012, 0.052), (0.08, 0.355, -0.045), "stone", MARBLE[2], chamfer=0)
    barrel(m, 0.15, 0.06, 0.7); tuft(m, -0.12, 0.12, 0.018, True); return m


def cottage_1():
    m = _small("cottage_1", 223); w, d, low, h, rh, o = 0.225, 0.185, 0.14, 0.31, 0.19, 0.015
    stone_walls(m, w, d, -0.12, low, items=[("win", 0, 0.06, 0.05, 0.035, 0.045, None)], corner=None, course=0.044, length=0.075)
    door(m, -0.045, d / 2 + 0.005, 0.055, 0.108, "#5E4129", arch=False)
    framed_walls(m, w + 2 * o, d + 2 * o, low, h, CREAM, [("win", 0, x, low + 0.055, 0.036, 0.055, "#8A4B3A") for x in (-0.062, 0.062)] + [("win", 2, 0, low + 0.055, 0.036, 0.055, None)], panel=0.085, t=0.013)
    gables(m, w + 2 * o, d + 2 * o, h, rh, over=0.03, color=CREAM, struts=False, win=(0.03, 0.028, 0.038))
    with tinted(m): roof(m, w + 2 * o, d + 2 * o, h, rh, WHITE, over=0.032, size=0.046, sag=0.005)
    m.block((0.045, 0.2, 0.045), (-0.07, 0.42, -0.05), "stone", STONES[2], chamfer=0.004); m.block((0.056, 0.012, 0.056), (-0.07, 0.518, -0.05), "stone", MARBLE[2], chamfer=0)
    crate(m, 0.145, 0.06, 0.045, turn=0.2); tuft(m, 0.06, 0.115, 0.016, True); return m


def cottage_2():
    m = _small("cottage_2", 227)
    for x, z, w, d, h, rh, front in ((0, 0, 0.2, 0.2, 0.185, 0.18, True), (-0.155, -0.02, 0.13, 0.135, 0.13, 0.1, False)):
        with m.at(x, 0, z):
            stone_walls(m, w + 0.012, d + 0.012, -0.12, 0.035, corner=None, course=0.05, length=0.08)
            if front:
                framed_walls(m, w, d, 0.03, h, OCHRE, [("win", 0, -0.045, 0.08, 0.04, 0.05, "#5F6E3E"), ("win", 1, 0, 0.08, 0.036, 0.048, None)], panel=0.1, t=0.013); door(m, 0.045, d / 2 + 0.005, 0.055, 0.12, "#6A4327", arch=False)
            else: boarded_walls(m, w, d, 0.03, h, "#8A6440", [("win", 0, -0.01, 0.06, 0.034, 0.04, None)], board=0.033)
            gables(m, w, d, h, rh, over=0.03, color=OCHRE if front else "#7E5B38", mat="plaster" if front else "wood", struts=False, sides=(-1, 1) if front else (-1,))
            with tinted(m): roof(m, w, d, h, rh, WHITE, over=0.032, size=0.046, sag=0.005)
    m.block((0.045, 0.2, 0.045), (0.055, 0.29, -0.06), "stone", STONES[2], chamfer=0.004); m.block((0.056, 0.012, 0.056), (0.055, 0.39, -0.06), "stone", MARBLE[2], chamfer=0)
    woodpile(m, -0.155, 0.085, 0.09, 3, r=0.01); tuft(m, 0.12, 0.1, 0.018); return m


def tent():
    m = _small("tent", 229)
    with m.at(0, 0, 0, math.pi / 2):
        with tinted(m): cloth_tent(m, 0.27, 0.27, 0.235, WHITE[:2] + WHITE[3:4])
        for z in (-0.137, 0.137):
            for s in (-1, 1): m.rod((s * 0.145, -0.05, z), (-s * 0.025, 0.285, z), 0.0055, "wood", "#7C5932", sides=5)
        m.rod((0, 0.24, -0.155), (0, 0.24, 0.155), 0.0055, "wood", "#7C5932", sides=5)
        for x, c in ((-0.055, "#8E4B3B"), (0.05, "#4F6C7E")): m.block((0.075, 0.018, 0.18), (x, 0.007, 0.0), "wood", c, chamfer=0.006)
        for s in (-1, 1):
            for z in (-0.1, 0.1): m.rod((s * 0.17, 0.024, z), (s * 0.15, -0.03, z), 0.004, "wood", OAK, sides=4)
    sack(m, 0.17, 0.13, 0.024); crate(m, 0.03, 0.185, 0.045, turn=0.3); return m
