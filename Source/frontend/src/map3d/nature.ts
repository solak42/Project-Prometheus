/** Trees, rocks, beasts, carts and other things that dress the land. */
import * as THREE from "three";
import { ball, beam, box, lathe, merge, paint, tube, untinted, type Part, type Skin } from "./primitives";

const BARK: Skin = ["#5E4733", "beam"];
const leaf = (c: string): Skin => [c, "leaf"];

/** Shape with rounded shading, however few faces it has. */
function puff(r: number, x: number, y: number, z: number, color: string, squash = 0.86): Part {
  const g = new THREE.IcosahedronGeometry(r, 1);
  const p = g.getAttribute("position");
  for (let i = 0; i < p.count; i += 1) {
    // Same corner, same bump: faces stay joined.
    const k = 1 + Math.sin(p.getX(i) * 47 + p.getY(i) * 31 + p.getZ(i) * 59 + x * 40) * 0.11;
    p.setXYZ(i, p.getX(i) * k, p.getY(i) * k * squash, p.getZ(i) * k);
  }
  return paint(g.translate(x, y, z), leaf(color));
}

export const firGeometry = (): Part =>
  merge([
    tube(0.018, 0.036, 0.2, 5, 0, -0.06, 0, BARK),
    ...[[0.19, 0.08, 0.2, "#2C5A35"], [0.155, 0.2, 0.19, "#336A3D"], [0.115, 0.33, 0.17, "#3B7845"], [0.07, 0.45, 0.16, "#478850"]].map(([r, y, h, c]) =>
      paint(new THREE.LatheGeometry([new THREE.Vector2(r as number, 0), new THREE.Vector2((r as number) * 0.5, (h as number) * 0.42), new THREE.Vector2(0.002, h as number)], 7).translate(0, y as number, 0), leaf(c as string))
    ),
  ]);

export const oakGeometry = (): Part =>
  merge([
    lathe([[0.05, -0.08], [0.026, 0.04], [0.024, 0.2]], 6, 0, 0, 0, BARK),
    beam([0, 0.12, 0], [0.08, 0.26, 0.03], 0.016, BARK),
    puff(0.14, 0, 0.34, 0, "#4E8A3F"),
    puff(0.1, 0.1, 0.27, 0.04, "#437A38"),
    puff(0.095, -0.08, 0.27, -0.06, "#3F7336"),
    puff(0.08, -0.03, 0.45, 0.02, "#5D9A49"),
  ]);

/** The same trees with a tenth of the faces, for woods in the distance. */
export const farFirGeometry = (): Part =>
  merge([paint(new THREE.ConeGeometry(0.17, 0.34, 5, 1, true).translate(0, 0.24, 0), leaf("#306339")), paint(new THREE.ConeGeometry(0.11, 0.3, 5, 1, true).translate(0, 0.46, 0), leaf("#3F7D49"))]);
export const farOakGeometry = (): Part =>
  merge([ball(0.165, 0, 0.31, 0, leaf("#4A8440"), 1.05, 0), paint(new THREE.CylinderGeometry(0.02, 0.03, 0.2, 3, 1, true).translate(0, 0.08, 0), BARK)]);

export const rockGeometry = (): Part => {
  const lump = (r: number, x: number, y: number, z: number, c: string) => {
    const g = new THREE.DodecahedronGeometry(r, 0);
    return paint(g.scale(1.2, 0.8, 0.95).rotateY(x * 9 + 1).translate(x, y, z), [c, "plaster"]);
  };
  return merge([lump(0.11, 0, 0.03, 0, "#8C8880"), lump(0.07, 0.11, 0.01, 0.05, "#7B776F"), lump(0.045, -0.09, 0.005, 0.07, "#9B968C")]);
};

export const tuftGeometry = (): Part =>
  merge([
    ...Array.from({ length: 6 }, (_, i) => {
      const a = i * 1.05;
      return paint(new THREE.ConeGeometry(0.007, 0.055, 3).translate(0, 0.024, 0).rotateZ(Math.cos(a) * 0.45).rotateX(Math.sin(a) * 0.45).translate(Math.cos(a) * 0.014, 0, Math.sin(a) * 0.014), leaf(i % 2 ? "#8FB65C" : "#79A24A"));
    }),
  ]);

export const flowerGeometry = (): Part =>
  merge([
    ...[[0, 0], [0.06, 0.03], [-0.04, 0.05], [0.02, -0.06]].flatMap(([x, z], i) => [
      ...untinted([box(0.004, 0.03, 0.004, x, 0, z, "#55803A")]),
      ball(0.01, x, 0.033 + (i % 2) * 0.008, z, "#FFFFFF", 0.7, 0),
    ]),
  ]);

/** Four-legged animal facing +x. `aSurf.y` 1 takes the species colour. */
export function beastGeometry(kind: "grazer" | "hunter"): Part {
  const w: Skin = ["#FFFFFF", "cloth"];
  const grazer = kind === "grazer";
  const dark = "#3B2E25";
  const legs = [[0.075, 0.032], [0.075, -0.032], [-0.075, 0.032], [-0.075, -0.032]].flatMap(([x, z]) => [
    tube(0.015, 0.01, 0.1, 5, x, 0.01, z, w),
    ...untinted([box(0.016, 0.014, 0.016, x + 0.003, 0, z, dark)]),
  ]);
  const body = [
    paint(new THREE.CapsuleGeometry(grazer ? 0.05 : 0.045, 0.13, 3, 8).rotateZ(Math.PI / 2).translate(0, 0.135, 0), w),
    beam([0.09, 0.15, 0], [0.14, grazer ? 0.235 : 0.185, 0], 0.04, w),
    paint(new THREE.CapsuleGeometry(0.025, 0.045, 3, 7).rotateZ(Math.PI / 2 - 0.25).translate(0.165, grazer ? 0.245 : 0.19, 0), w),
    ...untinted([ball(0.01, 0.202, grazer ? 0.236 : 0.181, 0, dark, 1, 0)]),
    ...[-1, 1].map((s) => paint(new THREE.ConeGeometry(0.011, 0.034, 4).rotateX(s * 0.5).translate(0.14, grazer ? 0.28 : 0.225, s * 0.02), w)),
  ];
  const extra = grazer
    ? untinted([-1, 1].flatMap((s) => [
        beam([0.145, 0.26, s * 0.012], [0.13, 0.33, s * 0.05], 0.007, "#C9B08A"),
        beam([0.13, 0.33, s * 0.05], [0.15, 0.385, s * 0.045], 0.006, "#C9B08A"),
        beam([0.136, 0.31, s * 0.04], [0.175, 0.34, s * 0.055], 0.006, "#C9B08A"),
      ])).concat(beam([-0.1, 0.155, 0], [-0.125, 0.125, 0], 0.018, "#F4EEE0"))
    : [beam([-0.1, 0.15, 0], [-0.19, 0.105, 0], 0.024, w)];
  return merge([...legs, ...body, ...extra]);
}

/** A small ship under sail, bow to +z; the sail takes the colour of its realm. */
export function shipGeometry(): Part {
  const hull = (w: number, l: number, y: number, h: number, c: string) => paint(new THREE.CylinderGeometry(0.5, 0.36, h, 12).scale(w, 1, l).translate(0, y, 0), [c, "planks"]);
  return merge([
    ...untinted([hull(0.3, 0.92, 0.03, 0.12, "#7B5030"), hull(0.25, 0.8, 0.075, 0.04, "#A67B4C"), beam([0, 0.05, 0.4], [0, 0.32, 0.5], 0.03, "#5A3920"), beam([0, 0.05, -0.4], [0, 0.32, -0.49], 0.03, "#5A3920"), tube(0.012, 0.014, 0.7, 6, 0, 0, 0, "#8A633C")]),
    paint(new THREE.CylinderGeometry(0.3, 0.3, 0.46, 8, 1, true, -0.9, 1.8).rotateZ(Math.PI / 2).rotateX(0).translate(0, 0.42, -0.2), ["#FFFFFF", "cloth"]),
  ]);
}

/** Slab-shouldered horned brute facing +z, in the colour of its kind. */
export function monsterGeometry(): Part {
  const w: Skin = ["#FFFFFF", "cloth"];
  return merge([
    lathe([[0.05, 0.13], [0.085, 0.2], [0.125, 0.32], [0.1, 0.39], [0.03, 0.41]], 9, 0, 0, 0, w),
    ...[-1, 1].flatMap((s) => [
      beam([s * 0.05, 0.17, 0], [s * 0.065, 0, 0.01], 0.06, w),
      ball(0.06, s * 0.13, 0.35, 0, w),
      beam([s * 0.14, 0.34, 0], [s * 0.18, 0.2, 0.05], 0.05, w),
      beam([s * 0.18, 0.2, 0.05], [s * 0.15, 0.1, 0.11], 0.045, w),
      ...untinted([
        ...[-0.02, 0, 0.02].map((d) => paint(new THREE.ConeGeometry(0.008, 0.04, 4).rotateX(2.6).translate(s * 0.15 + d, 0.075, 0.13), "#EDE4CC")),
        beam([s * 0.045, 0.46, 0.03], [s * 0.1, 0.52, 0.03], 0.022, "#E6DABB"), beam([s * 0.1, 0.52, 0.03], [s * 0.1, 0.59, 0.06], 0.014, "#E6DABB"),
        ball(0.012, s * 0.024, 0.44, 0.095, ["#FFE34D", "glow"], 1, 0),
        paint(new THREE.ConeGeometry(0.007, 0.03, 4).translate(s * 0.02, 0.41, 0.1), "#EDE4CC"),
      ]),
    ]),
    ball(0.062, 0, 0.435, 0.045, w, 0.95),
    box(0.07, 0.03, 0.05, 0, 0.385, 0.06, w),
    ...untinted([0.18, 0.25, 0.32].map((y) => paint(new THREE.ConeGeometry(0.018, 0.06, 4).rotateX(-1.2).translate(0, y, -0.11), "#4A4038"))),
  ]);
}

/** Covered wagon pulled by a horse, heading +x. */
export function wagonGeometry(): Part {
  const wood: Skin = ["#8C6340", "planks"];
  const wheel = (x: number, z: number, r: number) => [
    paint(new THREE.TorusGeometry(r, 0.008, 5, 12).translate(x, r, z), "#4A3525"),
    ...[0, 1, 2].map((i) => paint(new THREE.BoxGeometry(r * 2, 0.007, 0.006).rotateZ((i * Math.PI) / 3).translate(x, r, z), "#6E4E33")),
  ];
  const horse: Skin = ["#7A5233", "cloth"];
  return merge([
    ...untinted([
      box(0.26, 0.05, 0.13, -0.09, 0.065, 0, wood),
      ...wheel(-0.17, 0.078, 0.05), ...wheel(-0.17, -0.078, 0.05), ...wheel(0, 0.078, 0.042), ...wheel(0, -0.078, 0.042),
      ...[-0.03, 0.03].map((z) => beam([0.03, 0.09, z], [0.24, 0.1, z * 1.3], 0.008, "#6E4E33")),
      paint(new THREE.CapsuleGeometry(0.04, 0.1, 3, 8).rotateZ(Math.PI / 2).translate(0.2, 0.14, 0), horse),
      beam([0.26, 0.15, 0], [0.31, 0.235, 0], 0.036, horse), beam([0.3, 0.235, 0], [0.355, 0.205, 0], 0.028, horse),
      beam([0.255, 0.19, 0], [0.295, 0.25, 0], 0.014, "#2E2118"), beam([0.12, 0.15, 0], [0.1, 0.07, 0], 0.016, "#2E2118"),
      ...[0.14, 0.26].flatMap((x) => [-0.024, 0.024].map((z) => box(0.018, 0.11, 0.018, x, 0, z, horse))),
      // Driver.
      lathe([[0.03, 0], [0.024, 0.07], [0, 0.085]], 7, 0.02, 0.115, 0, ["#5D7A4A", "cloth"]), ball(0.02, 0.02, 0.215, 0, "#E3B48E"), lathe([[0.036, 0], [0.018, 0.006], [0.014, 0.026], [0, 0.03]], 8, 0.02, 0.222, 0, "#6E4A2C"),
    ]),
    paint(new THREE.CylinderGeometry(0.075, 0.075, 0.22, 10, 1, false, 0, Math.PI).rotateZ(Math.PI / 2).scale(1, 1.25, 0.95).translate(-0.1, 0.115, 0), ["#FFFFFF", "cloth"]),
  ]);
}


export function slimeGeometry(): Part {
  const w: Skin = ["#FFFFFF", "cloth"];
  return merge([
    lathe([[0.15, 0], [0.165, 0.05], [0.13, 0.15], [0.06, 0.21], [0, 0.225]], 12, 0, 0, 0, w),
    ...untinted([
      ...[-1, 1].map((s) => ball(0.02, s * 0.045, 0.135, 0.11, "#1B1B22", 1.3, 1)),
      ball(0.03, 0.02, 0.09, 0.02, ["#FFFFFF", "glow"], 1, 0),
    ]),
  ]);
}

/** Small dragon with spread wings, facing +z. */
export function drakeGeometry(): Part {
  const w: Skin = ["#FFFFFF", "cloth"];
  const wing = (s: number) => {
    const g = new THREE.BufferGeometry();
    const p = [[0, 0.2, 0.04], [0.2, 0.36, 0.0], [0.4, 0.3, -0.08], [0.27, 0.2, -0.13], [0.13, 0.16, -0.14], [0, 0.17, -0.1]].map(([x, y, z]) => [x * s, y, z]);
    const tri = [[0, 1, 5], [1, 4, 5], [1, 3, 4], [1, 2, 3]].flatMap((t) => t.flatMap((i) => p[i]));
    g.setAttribute("position", new THREE.Float32BufferAttribute(tri, 3));
    g.computeVertexNormals();
    return paint(g, w);
  };
  return merge([
    paint(new THREE.CapsuleGeometry(0.065, 0.14, 3, 8).rotateX(Math.PI / 2).translate(0, 0.16, 0), w),
    beam([0, 0.18, 0.1], [0, 0.31, 0.18], 0.05, w), paint(new THREE.CapsuleGeometry(0.034, 0.07, 3, 7).rotateX(Math.PI / 2 + 0.2).translate(0, 0.32, 0.22), w),
    beam([0, 0.16, -0.1], [0, 0.1, -0.24], 0.045, w), beam([0, 0.1, -0.24], [0.04, 0.08, -0.38], 0.024, w),
    wing(1), wing(-1),
    ...[-1, 1].flatMap((s) => [
      beam([s * 0.05, 0.14, -0.05], [s * 0.075, 0, -0.03], 0.034, w), beam([s * 0.045, 0.14, 0.07], [s * 0.06, 0, 0.1], 0.026, w),
      ...untinted([beam([s * 0.018, 0.345, 0.19], [s * 0.035, 0.4, 0.12], 0.011, "#EFE3C4"), ball(0.009, s * 0.026, 0.335, 0.25, ["#FFE34D", "glow"], 1, 0)]),
    ]),
  ]);
}

export const fishGeometry = (): Part => {
  const w: Skin = ["#FFFFFF", "cloth"];
  return merge([
    paint(new THREE.CapsuleGeometry(0.03, 0.1, 3, 7).rotateZ(Math.PI / 2).translate(0, 0.012, 0), w),
    beam([-0.075, 0.012, 0], [-0.13, 0.05, 0], 0.014, w), beam([0.02, 0.03, 0], [-0.02, 0.07, 0], 0.012, w),
  ]);
};
