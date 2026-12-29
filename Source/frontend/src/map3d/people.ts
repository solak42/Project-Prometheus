/**
 * The people of the 3D map: small jointed figures that walk, work, talk and fight.
 * One body per species and outfit, one mesh per tool; the GPU swings the limbs, so a crowd costs a handful of draws.
 * Strictly visual: where someone stands inside their tile and how they move is decoration.
 */
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { hash01, hashString } from "./terrain";

/** Which of a person's own colours a part takes. */
const SLOT = { own: 0, cloth: 1, skin: 2, hair: 3 } as const;
type Slot = keyof typeof SLOT;
/** Joints: legs and arms swing from hip and shoulder; `tail` sways. */
const LIMB = { body: 0, legL: 1, legR: 2, armL: 3, armR: 4, tail: 5 } as const;
type Limb = keyof typeof LIMB;

/** What the figure is doing, as the shader knows it. */
export const ACT = { stand: 0, work: 1, cast: 2, read: 3, sit: 4, talk: 5, fight: 6, hold: 7 } as const;
export type Act = keyof typeof ACT;
export type Tool = "axe" | "pick" | "hammer" | "hoe" | "staff" | "book" | "spear" | "sword" | "bow" | "shield" | "basket" | "pack" | "stick";
type Outfit = "tunic" | "robe" | "soldier" | "archer" | "knight" | "raider" | "swimmer";

const HIP = 0.46;
const SHOULDER = 0.76;
/** A grown human's height in tiles. */
export const PERSON_HEIGHT = 0.205;

function part(geo: THREE.BufferGeometry, slot: Slot, color = "#FFFFFF", limb: Limb = "body"): THREE.BufferGeometry {
  const g = geo.index ? geo.toNonIndexed() : geo;
  if (g !== geo) geo.dispose();
  const n = g.getAttribute("position").count;
  const c = new THREE.Color(color);
  const colors = new Float32Array(n * 3);
  const joint = new Float32Array(n * 2);
  for (let i = 0; i < n; i += 1) {
    c.toArray(colors, i * 3);
    joint[i * 2] = SLOT[slot];
    joint[i * 2 + 1] = LIMB[limb];
  }
  g.setAttribute("color", new THREE.BufferAttribute(colors, 3));
  g.setAttribute("aPart", new THREE.BufferAttribute(joint, 2));
  g.deleteAttribute("uv");
  return g;
}
const turned = (pts: Array<[number, number]>, sides: number, flat = 1) =>
  new THREE.LatheGeometry(pts.map(([r, y]) => new THREE.Vector2(r, y)), sides).scale(1, 1, flat);
const rod = (r1: number, r2: number, h: number, x: number, y: number, z: number, sides = 6) => new THREE.CylinderGeometry(r1, r2, h, sides).translate(x, y + h / 2, z);
const block = (w: number, h: number, d: number, x: number, y: number, z: number) => new THREE.BoxGeometry(w, h, d).translate(x, y + h / 2, z);
const orb = (r: number, x: number, y: number, z: number, detail = 1) => new THREE.IcosahedronGeometry(r, detail).translate(x, y, z);

const LEATHER = "#5A3D28";
const STEEL = "#BFC7D0";
const IRON = "#4A4E57";
const WOOD = "#7A5636";
const GOLD = "#E2B344";

function headParts(species: string, outfit: Outfit): THREE.BufferGeometry[] {
  const y = 0.905;
  const out = [
    part(rod(0.032, 0.036, 0.07, 0, 0.79, 0), "skin"),
    part(orb(0.088, 0, y, 0, 2).scale(0.94, 1, 1), "skin"),
    part(orb(0.017, 0, y - 0.008, 0.088, 0), "skin"),
    ...[-1, 1].flatMap((s) => [
      part(orb(0.0125, s * 0.033, y + 0.014, 0.08, 0), "own", "#1E1A1A"),
      part(block(0.032, 0.007, 0.01, s * 0.034, y + 0.034, 0.081), "hair"),
    ]),
  ];
  const helmet = outfit === "soldier" || outfit === "knight" || outfit === "raider";
  if (!helmet && outfit !== "archer") {
    // Hair: a cap that sits back from the face, longer with a robe.
    out.push(part(new THREE.SphereGeometry(0.098, 10, 6, 0, Math.PI * 2, 0, Math.PI * 0.52).rotateX(-0.42).translate(0, y + 0.012, -0.008), "hair"));
    if (outfit !== "tunic") out.push(part(turned([[0.075, 0], [0.09, 0.09], [0.092, 0.2]], 9, 0.55).translate(0, y - 0.21, -0.045), "hair"));
  }
  if (species === "elf") for (const s of [-1, 1]) out.push(part(new THREE.ConeGeometry(0.02, 0.1, 4).rotateZ(-s * 1.15).translate(s * 0.115, y + 0.03, -0.012), "skin"));
  if (species === "dwarf") {
    out.push(part(turned([[0.004, 0], [0.05, 0.07], [0.078, 0.15], [0.07, 0.17]], 8, 0.62).translate(0, y - 0.19, 0.045), "hair"));
    out.push(part(new THREE.CapsuleGeometry(0.012, 0.06, 2, 5).rotateZ(Math.PI / 2).translate(0, y - 0.03, 0.094), "hair"));
  }
  if (species === "beastfolk") {
    for (const s of [-1, 1]) {
      out.push(part(new THREE.ConeGeometry(0.036, 0.1, 4).rotateZ(-s * 0.3).translate(s * 0.055, y + 0.125, -0.01), "hair"));
      out.push(part(new THREE.ConeGeometry(0.02, 0.065, 4).rotateZ(-s * 0.3).translate(s * 0.054, y + 0.115, 0.012), "own", "#E8B8A8"));
    }
    out.push(part(new THREE.CapsuleGeometry(0.03, 0.24, 3, 6).rotateX(0.75).translate(0, 0.36, -0.17), "hair", "#FFFFFF", "tail"));
  }
  if (species === "dragonkin" || species === "demon") {
    const horn = species === "demon" ? "#2C2230" : "#E8DDBF";
    for (const s of [-1, 1]) {
      out.push(part(new THREE.CylinderGeometry(0.014, 0.022, 0.07, 5).rotateZ(-s * 0.7).translate(s * 0.075, y + 0.09, 0), "own", horn));
      out.push(part(new THREE.ConeGeometry(0.014, 0.09, 5).rotateX(species === "demon" ? 0.35 : -0.8).translate(s * 0.1, y + 0.145, species === "demon" ? 0.012 : -0.03), "own", horn));
    }
    out.push(part(new THREE.ConeGeometry(species === "demon" ? 0.018 : 0.045, 0.42, 6).rotateX(-1.95).translate(0, 0.33, -0.22), "skin", "#FFFFFF", "tail"));
    if (species === "demon") out.push(part(new THREE.ConeGeometry(0.035, 0.06, 4).rotateX(-1.95).translate(0, 0.25, -0.42), "skin", "#FFFFFF", "tail"));
    else for (const f of [0, 1, 2]) out.push(part(new THREE.ConeGeometry(0.016, 0.05, 4).rotateX(-0.6).translate(0, 0.72 - f * 0.1, -0.095), "own", "#E8DDBF"));
  }
  if (outfit === "archer") {
    out.push(part(new THREE.SphereGeometry(0.108, 10, 7, 0, Math.PI * 2, 0, Math.PI * 0.62).rotateX(-0.5).translate(0, y + 0.006, -0.012), "cloth"));
    out.push(part(new THREE.ConeGeometry(0.045, 0.1, 6).rotateX(-1.9).translate(0, y + 0.03, -0.12), "cloth"));
  }
  if (helmet) {
    const metal = outfit === "raider" ? IRON : STEEL;
    out.push(part(new THREE.SphereGeometry(0.102, 10, 6, 0, Math.PI * 2, 0, Math.PI * 0.54).translate(0, y + 0.006, -0.004), "own", metal));
    out.push(part(block(0.016, 0.075, 0.012, 0, y - 0.03, 0.097), "own", metal));
    if (outfit === "soldier") out.push(part(new THREE.CylinderGeometry(0.128, 0.132, 0.012, 12).translate(0, y + 0.02, -0.002), "own", metal));
    if (outfit === "knight") out.push(part(new THREE.CapsuleGeometry(0.02, 0.13, 3, 6).rotateX(1.1).translate(0, y + 0.13, -0.03), "cloth"), part(block(0.13, 0.05, 0.02, 0, y - 0.065, 0.08), "own", metal));
    if (outfit === "raider") {
      for (const s of [-1, 1]) out.push(part(new THREE.ConeGeometry(0.02, 0.12, 5).rotateZ(-s * 0.75).translate(s * 0.12, y + 0.09, 0), "own", "#E6DABB"));
      out.push(part(turned([[0.004, 0], [0.05, 0.06], [0.074, 0.13]], 7, 0.6).translate(0, y - 0.165, 0.045), "hair"));
    }
  }
  return out;
}

function bodyGeometry(species: string, outfit: Outfit): THREE.BufferGeometry {
  const armoured = outfit === "soldier" || outfit === "knight" || outfit === "raider";
  const long = outfit === "robe";
  const swim = outfit === "swimmer";
  const g = headParts(species, outfit);
  // Trunk, flattened front to back like a real chest.
  g.push(part(turned([[0.105, 0.42], [0.1, 0.5], [0.088, 0.58], [0.122, 0.7], [0.118, 0.76], [0.045, 0.805]], 10, 0.66), swim ? "skin" : "cloth"));
  if (!swim) {
    g.push(part(turned([[0.105, 0], [0.108, 0.035]], 10, 0.7).translate(0, 0.5, 0), "own", LEATHER), part(block(0.03, 0.03, 0.012, 0, 0.503, 0.076), "own", GOLD));
  } else {
    g.push(part(turned([[0.1, 0], [0.126, 0.07]], 10, 0.72).translate(0, 0.65, 0), "cloth"));
    // Fish tail curling behind.
    g.push(part(turned([[0.02, 0], [0.06, 0.16], [0.108, 0.42]], 9, 0.8), "cloth", "#CFE9E4", "tail"));
    for (const s of [-1, 1]) g.push(part(new THREE.ConeGeometry(0.06, 0.2, 4).scale(1, 1, 0.25).rotateZ(s * 2.1).translate(s * 0.08, 0.02, 0), "cloth", "#CFE9E4", "tail"));
  }
  if (long) {
    g.push(part(turned([[0.175, 0.02], [0.165, 0.05], [0.125, 0.3], [0.102, 0.5]], 12, 0.82), "cloth", "#E6E6E6"));
    g.push(part(turned([[0.18, 0.015], [0.172, 0.055]], 12, 0.82), "own", "#EADBB2"));
    for (const s of [-1, 1]) g.push(part(block(0.055, 0.035, 0.09, s * 0.055, 0, 0.045), "own", LEATHER, s > 0 ? "legL" : "legR"));
  } else if (!swim) {
    g.push(part(turned([[0.13, 0.35], [0.106, 0.5]], 10, 0.74), "cloth", "#EDEDED"));
    for (const s of [-1, 1] as const) {
      const limb: Limb = s > 0 ? "legL" : "legR";
      const trousers = armoured ? "#4B443F" : "#6B5743";
      g.push(part(rod(0.05, 0.036, 0.32, s * 0.055, 0.14, 0), "own", trousers, limb));
      g.push(part(rod(0.043, 0.036, 0.15, s * 0.055, 0.02, 0), "own", LEATHER, limb));
      g.push(part(block(0.056, 0.04, 0.11, s * 0.055, 0, 0.022), "own", LEATHER, limb));
    }
  }
  for (const s of [-1, 1] as const) {
    const limb: Limb = s > 0 ? "armL" : "armR";
    const x = s * 0.152;
    g.push(part(orb(armoured ? 0.054 : 0.043, x * 0.93, SHOULDER - 0.008, 0), armoured ? "own" : swim ? "skin" : "cloth", armoured ? (outfit === "raider" ? "#6E5138" : STEEL) : "#FFFFFF", limb));
    g.push(part(rod(0.04, long ? 0.052 : 0.034, 0.2, x, SHOULDER - 0.2, 0), swim ? "skin" : "cloth", "#FFFFFF", limb));
    g.push(part(rod(0.027, 0.023, 0.13, x, SHOULDER - 0.315, 0), armoured ? "own" : "skin", armoured ? LEATHER : "#FFFFFF", limb));
    g.push(part(orb(0.03, x, SHOULDER - 0.335, 0.004), "skin", "#FFFFFF", limb));
  }
  if (armoured) {
    const plate = outfit === "knight" ? STEEL : outfit === "soldier" ? "#8D97A3" : "#6E5138";
    g.push(part(turned([[0.108, 0.55], [0.13, 0.69], [0.124, 0.755], [0.06, 0.79]], 10, 0.7), "own", plate));
    if (outfit !== "raider") g.push(part(block(0.085, 0.16, 0.012, 0, 0.56, 0.088), "cloth"));
    else g.push(part(turned([[0.16, 0.7], [0.15, 0.77], [0.06, 0.82]], 9, 0.8), "own", "#8B7458"));
  }
  if (outfit === "knight" || outfit === "robe" || outfit === "archer") {
    // Cloak.
    g.push(part(new THREE.CylinderGeometry(0.1, 0.17, 0.6, 9, 1, true, Math.PI * 0.62, Math.PI * 0.76).scale(1, 1, 0.72).translate(0, 0.47, -0.012), "cloth", "#B9B9B9"));
  }
  if (outfit === "archer") {
    g.push(part(rod(0.034, 0.028, 0.26, 0.045, 0.52, -0.115, 7), "own", LEATHER));
    for (const d of [-0.012, 0.014]) g.push(part(block(0.006, 0.07, 0.02, 0.045 + d, 0.77, -0.115), "own", "#EFE8D6"));
  }
  const out = mergeGeometries(g);
  for (const p of g) p.dispose();
  return out;
}

/** Tools are held in the right hand and point forward from it, so a raised arm raises them too. */
function toolGeometry(tool: Tool): THREE.BufferGeometry {
  const hx = -0.152;
  const hy = SHOULDER - 0.335;
  const shaft = (len: number, back: number, r = 0.011, color = WOOD) =>
    part(new THREE.CylinderGeometry(r, r, len, 5).rotateX(Math.PI / 2).translate(hx, hy, len / 2 - back), "own", color, "armR");
  const bit = (g: THREE.BufferGeometry, color: string, limb: Limb = "armR") => part(g, "own", color, limb);
  const parts: Record<Tool, () => THREE.BufferGeometry[]> = {
    axe: () => [shaft(0.36, 0.08), bit(block(0.014, 0.1, 0.07, hx, hy - 0.085, 0.24), STEEL), bit(block(0.018, 0.03, 0.05, hx, hy, 0.24), IRON)],
    pick: () => [shaft(0.36, 0.08), bit(new THREE.ConeGeometry(0.018, 0.16, 5).rotateX(Math.PI - 0.25).translate(hx, hy - 0.075, 0.255), STEEL), bit(new THREE.ConeGeometry(0.018, 0.14, 5).rotateX(0.25).translate(hx, hy + 0.07, 0.255), STEEL)],
    hammer: () => [shaft(0.26, 0.05), bit(block(0.05, 0.1, 0.05, hx, hy - 0.05, 0.19), IRON)],
    hoe: () => [shaft(0.56, 0.16), bit(block(0.09, 0.09, 0.012, hx, hy - 0.09, 0.39), STEEL)],
    staff: () => [shaft(0.92, 0.42, 0.013, "#5B4330"), bit(new THREE.TorusGeometry(0.04, 0.01, 5, 9).translate(hx, hy, 0.53), GOLD), bit(new THREE.OctahedronGeometry(0.036).scale(1, 1, 1.4).translate(hx, hy, 0.53), "#B78CFF")],
    spear: () => [shaft(1.15, 0.45, 0.011), bit(new THREE.ConeGeometry(0.024, 0.12, 4).rotateX(Math.PI / 2).translate(hx, hy, 0.75), STEEL)],
    sword: () => [shaft(0.09, 0.05, 0.012, LEATHER), bit(block(0.1, 0.016, 0.018, hx, hy - 0.008, 0.045), GOLD), bit(new THREE.BoxGeometry(0.034, 0.008, 0.4).translate(hx, hy, 0.25), STEEL)],
    stick: () => [shaft(0.5, 0.05, 0.011)],
    bow: () => [
      part(new THREE.TorusGeometry(0.25, 0.011, 5, 12, Math.PI * 0.8).rotateZ(-Math.PI * 0.4).rotateY(-Math.PI / 2).translate(0.152, hy, -0.15), "own", WOOD, "armL"),
      part(block(0.004, 0.475, 0.004, 0.152, hy - 0.2375, -0.072), "own", "#E9E2D0", "armL"),
    ],
    shield: () => [
      part(new THREE.CylinderGeometry(0.13, 0.13, 0.016, 14).rotateZ(Math.PI / 2).translate(0.2, hy + 0.09, 0.02), "cloth", "#FFFFFF", "armL"),
      part(new THREE.TorusGeometry(0.13, 0.012, 5, 14).rotateY(Math.PI / 2).translate(0.2, hy + 0.09, 0.02), "own", IRON, "armL"),
      part(orb(0.032, 0.212, hy + 0.09, 0.02), "own", GOLD, "armL"),
    ],
    book: () => [-1, 1].flatMap((s) => [
      part(block(0.09, 0.014, 0.12, s * 0.045, 0.56, 0.23), "own", "#7A3B4E"),
      part(block(0.08, 0.012, 0.11, s * 0.043, 0.574, 0.23), "own", "#F3EAD2"),
    ]),
    basket: () => [
      part(turned([[0.075, 0], [0.1, 0.08], [0.104, 0.085]], 9).translate(0, 0.46, 0.2), "own", "#B98C54"),
      ...[[-0.04, 0], [0.04, 0.015], [0, -0.035], [0.005, 0.045]].map(([x, z], i) => part(orb(0.034, x, 0.55, 0.2 + z, 0), "own", ["#C8453B", "#8DB04B", "#E0A92F", "#B94F3E"][i])),
    ],
    pack: () => [
      part(new THREE.BoxGeometry(0.17, 0.2, 0.09).translate(0, 0.65, -0.125), "own", "#80603C"),
      part(new THREE.CylinderGeometry(0.038, 0.038, 0.21, 8).rotateZ(Math.PI / 2).translate(0, 0.79, -0.125), "own", "#9E4F3C"),
    ],
  };
  const list = parts[tool]();
  const out = mergeGeometries(list);
  for (const p of list) p.dispose();
  return out;
}

function peopleMaterial(uniforms: { uTime: { value: number }; uMarker: { value: number } }): THREE.MeshLambertMaterial {
  const mat = new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide });
  mat.onBeforeCompile = (shader) => {
    shader.uniforms.uTime = uniforms.uTime;
    shader.uniforms.uMarker = uniforms.uMarker;
    shader.vertexShader = shader.vertexShader
      .replace(
        "#include <common>",
        `#include <common>
        attribute vec2 aPart; attribute vec3 aSkin, aHair; attribute vec4 aPose;
        uniform float uTime, uMarker;
        // aPose: phase, stride 0..1, act, stoop
        float swing(int limb, float t) {
          int act = int(aPose.z + 0.5);
          float walk = sin(t * 9.0) * 0.72 * aPose.y;
          if (limb == 1) return act == 4 ? mix(-1.5, walk, aPose.y) : walk;
          if (limb == 2) return act == 4 ? mix(-1.5, -walk, aPose.y) : -walk;
          if (limb == 5) return sin(t * 2.2) * 0.13;
          float arm = limb == 3 ? -walk * 0.8 : walk * 0.8;
          float idle = sin(t * 1.7 + float(limb)) * 0.05;
          float c = fract(t * 0.85);
          // Slow lift, quick blow.
          float chop = c < 0.62 ? mix(-0.55, -2.35, smoothstep(0.0, 0.62, c)) : mix(-2.35, -0.55, smoothstep(0.62, 0.78, c));
          if (act == 1) idle = limb == 4 ? chop : chop * 0.45 - 0.3;
          else if (act == 2) idle = limb == 4 ? -1.75 + sin(t * 1.6) * 0.16 : -1.2 + sin(t * 1.6 + 1.0) * 0.3;
          else if (act == 3) idle = -0.98 + sin(t * 1.1) * 0.04;
          else if (act == 4) idle = -0.62;
          else if (act == 5) idle = limb == 4 ? -0.85 + sin(t * 3.4) * 0.42 : -0.18 + sin(t * 2.3) * 0.16;
          else if (act == 6) idle = limb == 4 ? -0.85 + sin(t * 7.0) * 0.75 : -1.05;
          if (act == 7) return limb == 4 ? -1.5 + walk * 0.1 : mix(idle, arm, aPose.y);
          return mix(idle, arm, aPose.y);
        }
        vec3 bendAbout(vec3 p, float pivot, float a) {
          float c = cos(a), s = sin(a); p.y -= pivot;
          return vec3(p.x, c * p.y - s * p.z + pivot, s * p.y + c * p.z);
        }`
      )
      .replace(
        "#include <color_vertex>",
        `vColor = color;
        int slot = int(aPart.x + 0.5);
        if (slot == 1) vColor *= instanceColor.xyz;
        else if (slot == 2) vColor *= aSkin;
        else if (slot == 3) vColor *= aHair;
        // Light falls off towards the feet.
        vColor *= mix(0.74, 1.06, smoothstep(0.0, 0.8, position.y));`
      )
      .replace(
        "#include <beginnormal_vertex>",
        `int limb = int(aPart.y + 0.5);
        float clock = uTime + aPose.x * 7.0;
        float bend = limb == 0 ? 0.0 : swing(limb, clock);
        float pivot = limb == 3 || limb == 4 ? ${SHOULDER.toFixed(3)} : ${HIP.toFixed(3)};
        vec3 objectNormal = normal;
        if (limb == 5) { float c = cos(bend), s = sin(bend); objectNormal.xz = mat2(c, s, -s, c) * objectNormal.xz; }
        else if (limb > 0) objectNormal = bendAbout(objectNormal, 0.0, bend);`
      )
      .replace(
        "#include <begin_vertex>",
        `vec3 transformed = position;
        if (limb == 5) { float c = cos(bend), s = sin(bend); transformed.xz = mat2(c, s, -s, c) * transformed.xz; }
        else if (limb > 0) transformed = bendAbout(transformed, pivot, bend);
        int act = int(aPose.z + 0.5);
        // Lean into work, stoop with age, settle down to rest, and bob with each step.
        float lean = aPose.w + (act == 1 ? 0.12 * (1.0 - aPose.y) : 0.0) + 0.07 * aPose.y;
        if (position.y > 0.4 || limb == 3 || limb == 4) { transformed.z += (transformed.y - 0.4) * lean; }
        if (act == 4) transformed.y -= 0.36 * (1.0 - aPose.y);
        transformed.y += abs(sin(clock * 9.0)) * 0.022 * aPose.y;
        transformed *= uMarker;`
      );
  };
  return mat;
}

/** Growable instanced mesh with the extra per-person attributes. */
class Figures {
  private mesh!: THREE.InstancedMesh;
  private skin!: THREE.InstancedBufferAttribute;
  private hair!: THREE.InstancedBufferAttribute;
  private pose!: THREE.InstancedBufferAttribute;
  private n = 0;

  constructor(private readonly parent: THREE.Object3D, private readonly geometry: THREE.BufferGeometry, private readonly material: THREE.Material) {
    this.allocate(32);
  }

  private allocate(capacity: number): void {
    const attr = (size: number) => new THREE.InstancedBufferAttribute(new Float32Array(capacity * size), size).setUsage(THREE.DynamicDrawUsage) as THREE.InstancedBufferAttribute;
    const old = this.mesh as THREE.InstancedMesh | undefined;
    const mesh = new THREE.InstancedMesh(this.geometry, this.material, capacity);
    mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    mesh.instanceColor = attr(3);
    const keep = this.n;
    const [skin, hair, pose] = [attr(3), attr(3), attr(4)];
    if (old && keep > 0) {
      mesh.instanceMatrix.array.set(old.instanceMatrix.array.subarray(0, keep * 16));
      mesh.instanceColor.array.set(old.instanceColor!.array.subarray(0, keep * 3));
      skin.array.set(this.skin.array.subarray(0, keep * 3));
      hair.array.set(this.hair.array.subarray(0, keep * 3));
      pose.array.set(this.pose.array.subarray(0, keep * 4));
    }
    // Drop the GPU copies of the attributes that are about to be replaced.
    this.geometry.dispose();
    this.geometry.setAttribute("aSkin", skin);
    this.geometry.setAttribute("aHair", hair);
    this.geometry.setAttribute("aPose", pose);
    Object.assign(this, { skin, hair, pose });
    mesh.frustumCulled = false;
    mesh.count = 0;
    mesh.visible = false;
    if (old) {
      this.parent.remove(old);
      old.dispose();
    }
    this.mesh = mesh;
    this.parent.add(mesh);
  }

  begin(): void {
    this.n = 0;
  }

  add(p: Person, x: number, y: number, z: number, stride: number): void {
    if (this.n >= this.mesh.instanceMatrix.count) this.allocate(Math.ceil(this.n * 1.6));
    const i = this.n;
    this.n += 1;
    // Turn about the vertical, scale, then move: written out because this runs for every figure in view, every frame.
    const m = this.mesh.instanceMatrix.array as Float32Array;
    const c = Math.cos(p.turn);
    const s = Math.sin(p.turn);
    const o = i * 16;
    m[o] = c * p.wide; m[o + 1] = 0; m[o + 2] = -s * p.wide; m[o + 3] = 0;
    m[o + 4] = 0; m[o + 5] = p.tall; m[o + 6] = 0; m[o + 7] = 0;
    m[o + 8] = s * p.wide; m[o + 9] = 0; m[o + 10] = c * p.wide; m[o + 11] = 0;
    m[o + 12] = x; m[o + 13] = y; m[o + 14] = z; m[o + 15] = 1;
    p.cloth.toArray(this.mesh.instanceColor!.array as Float32Array, i * 3);
    p.skin.toArray(this.skin.array as Float32Array, i * 3);
    p.hair.toArray(this.hair.array as Float32Array, i * 3);
    const q = this.pose.array as Float32Array;
    q[i * 4] = p.phase;
    q[i * 4 + 1] = stride;
    q[i * 4 + 2] = ACT[p.act];
    q[i * 4 + 3] = p.stoop;
  }

  end(): void {
    this.mesh.count = this.n;
    this.mesh.visible = this.n > 0;
    if (this.n === 0) return;
    for (const a of [this.mesh.instanceMatrix, this.mesh.instanceColor!, this.skin, this.hair, this.pose]) {
      a.clearUpdateRanges();
      a.addUpdateRange(0, this.n * a.itemSize);
      a.needsUpdate = true;
    }
  }

  dispose(): void {
    this.mesh.dispose();
    this.geometry.dispose();
  }
}

/** Someone to show. Spots are fractional tile coordinates. */
export interface PersonSpec {
  id: string;
  tx: number;
  ty: number;
  body: string;
  tools: Tool[];
  act: Act;
  cloth: THREE.Color;
  skin: THREE.Color;
  hair: THREE.Color;
  tall: number;
  wide: number;
  stoop: number;
  /** How far they may stroll about their spot, in tiles; 0 keeps them in place. */
  roam: number;
  /** Fixed facing for people in formation. */
  face?: number;
}

interface Person extends PersonSpec {
  x: number;
  y: number;
  goalX: number;
  goalY: number;
  turn: number;
  phase: number;
  stride: number;
  speed: number;
  rethink: number;
  strolls: number;
}

const SKINS: Record<string, string[]> = {
  human: ["#F0C8A4", "#DDA67C", "#B97F56", "#8C5A3A", "#6A4229"],
  elf: ["#F6DCC4", "#EBCDB2", "#D9B796"],
  dwarf: ["#E9B793", "#D79B74", "#B57B55"],
  beastfolk: ["#D9A778", "#B98558", "#E3C6A2"],
  dragonkin: ["#B4523F", "#4F8A6A", "#4A6FA0", "#B08A3C"],
  demon: ["#B5655F", "#8E6AA8", "#A34B58"],
  mermaid: ["#EBC9B4", "#A9D6CC", "#C79A7C"],
  siren: ["#D8C6E2", "#A9B9E0", "#E7C9BC"],
};
const HAIRS = ["#2B1D16", "#4A2F1E", "#7A4A26", "#A8662F", "#D8AE5E", "#1C1A20", "#8E3B22"];
const ELF_HAIRS = ["#EAD9A0", "#F3EFE2", "#C9A25A", "#7A4A26"];
const DYES = ["#7C4A3A", "#4E6A4A", "#8A6A3C", "#5A5276", "#A7804E", "#6C7A86", "#8C3F3F"];
export const SPECIES = Object.keys(SKINS);
const pick = <T,>(list: T[], seed: number, salt: number): T => list[Math.min(list.length - 1, Math.floor(hash01(seed, salt) * list.length))];

const WORK: Record<string, [Act, Tool[]]> = {
  gather_timber: ["work", ["axe"]], gather_stone: ["work", ["pick"]], gather_clay: ["work", ["hoe"]], gather_ore: ["work", ["pick"]], gather_minerals: ["work", ["pick"]],
  gather_food: ["stand", ["basket"]], deposit_reserves: ["stand", ["basket"]], trade: ["talk", ["pack"]], trade_travel: ["stand", ["pack", "stick"]],
  build: ["work", ["hammer"]], maintain: ["work", ["hammer"]], craft: ["work", ["hammer"]], repair_item: ["work", ["hammer"]], guild_work: ["work", ["hammer"]],
  farm_work: ["work", ["hoe"]], eat: ["sit", []], drink: ["stand", []], rest: ["sit", []], use_salve: ["sit", []],
  socialize: ["talk", []], care_for_child: ["talk", []], teach: ["talk", []], govern: ["talk", []],
  learn: ["read", ["book"]], study_magic: ["read", ["book"]], research_tech: ["read", ["book"]],
  cast_spell: ["cast", ["staff"]], meditate_mana: ["sit", []], enchant_item: ["cast", ["staff"]],
  hunt: ["fight", ["spear"]], combat: ["fight", ["sword", "shield"]], retreat: ["stand", []],
  explore: ["stand", ["pack", "stick"]], move: ["stand", []], migrate: ["stand", ["pack", "stick"]], seek_safer_terrain: ["stand", ["pack"]],
};

/** How a citizen looks and what they hold: the same person always looks the same. */
export function citizenLook(id: string, species: string, stage: string, action: string, speciesColor: string, afloat: boolean): Omit<PersonSpec, "id" | "tx" | "ty" | "roam"> {
  const seed = hashString(id);
  const kind = species in SKINS ? species : "human";
  const swims = (kind === "mermaid" || kind === "siren") && afloat;
  const outfit: Outfit = swims ? "swimmer" : hash01(seed, 1) < 0.5 ? "tunic" : "robe";
  const child = stage === "childhood" || stage === "infancy";
  const elder = stage === "elderhood";
  const [act, tools] = WORK[action] ?? ["stand", []];
  const size = stage === "infancy" ? 0.42 : stage === "childhood" ? 0.62 : stage === "adolescence" ? 0.86 : 0.96 + hash01(seed, 2) * 0.1;
  const stature = kind === "dwarf" ? 0.74 : kind === "elf" ? 1.07 : kind === "dragonkin" ? 1.12 : 1;
  const girth = kind === "dwarf" ? 1.24 : kind === "elf" ? 0.93 : 1;
  const tall = PERSON_HEIGHT * size * stature;
  // Clothes mix the colour of their kind with a dye of their own, so a crowd is never a uniform.
  const cloth = new THREE.Color(speciesColor).lerp(new THREE.Color(pick(DYES, seed, 5)), 0.25 + hash01(seed, 6) * 0.6);
  return {
    body: `${kind}:${outfit}`,
    tools: child ? tools.filter((t) => t === "book" || t === "basket") : elder && tools.length === 0 && act === "stand" ? ["stick"] : tools,
    act: child && act === "work" ? "talk" : act,
    cloth,
    skin: new THREE.Color(pick(SKINS[kind], seed, 3)),
    hair: new THREE.Color(elder ? "#D9D6CF" : pick(kind === "elf" ? ELF_HAIRS : HAIRS, seed, 4)),
    tall,
    wide: tall * girth * (child ? 1.18 : 1),
    stoop: elder ? 0.2 : 0,
  };
}

const UNIT_LOOK: Record<string, [Outfit, Tool[]]> = {
  spearman: ["soldier", ["spear", "shield"]],
  archer: ["archer", ["bow"]],
  swordsman: ["knight", ["sword", "shield"]],
  raider: ["raider", ["axe", "shield"]],
};

export function soldierLook(id: string, unit: string, color: string, fighting: boolean): Omit<PersonSpec, "id" | "tx" | "ty" | "roam"> {
  const seed = hashString(id);
  const [outfit, tools] = UNIT_LOOK[unit] ?? UNIT_LOOK.raider;
  const tall = PERSON_HEIGHT * (1 + hash01(seed, 2) * 0.07);
  return {
    body: `human:${outfit}`,
    tools,
    act: fighting ? "fight" : unit === "archer" ? "stand" : "hold",
    cloth: new THREE.Color(color),
    skin: new THREE.Color(pick(SKINS.human, seed, 3)),
    hair: new THREE.Color(pick(HAIRS, seed, 4)),
    tall,
    wide: tall * 1.04,
    stoop: 0,
  };
}

/** Everyone on the map. Keeps track of people between updates so that they walk rather than jump. */
export class Crowd {
  private readonly group = new THREE.Group();
  private readonly material: THREE.MeshLambertMaterial;
  private readonly figures = new Map<string, Figures>();
  private readonly shadowMaterial = new THREE.MeshBasicMaterial({ color: "#000000", transparent: true, opacity: 0.27, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
  private shadows: THREE.InstancedMesh;
  private readonly shadowGeometry = new THREE.CircleGeometry(0.21, 12).rotateX(-Math.PI / 2).scale(1, 1, 0.85).translate(0, 0.03, 0);
  private readonly groups = new Map<string, Person[]>();
  private readonly sphere = new THREE.Sphere(new THREE.Vector3(), 0.7);

  constructor(parent: THREE.Object3D, private readonly uniforms: { uTime: { value: number }; uMarker: { value: number } }) {
    this.material = peopleMaterial(uniforms);
    this.shadows = this.makeShadows(64);
    parent.add(this.group);
  }

  private makeShadows(capacity: number): THREE.InstancedMesh {
    const m = new THREE.InstancedMesh(this.shadowGeometry, this.shadowMaterial, capacity);
    m.frustumCulled = false;
    m.renderOrder = 1;
    this.group.add(m);
    return m;
  }

  private figure(key: string): Figures {
    let f = this.figures.get(key);
    if (!f) {
      const [kind, name] = key.split("/");
      const [species, outfit] = name.split(":");
      f = new Figures(this.group, kind === "body" ? bodyGeometry(species, outfit as Outfit) : toolGeometry(name as Tool), this.material);
      this.figures.set(key, f);
    }
    return f;
  }

  /** Replaces one group (citizens, soldiers…). People already on the map walk to their new place. */
  set(group: string, specs: PersonSpec[], animate: boolean): void {
    const before = new Map((this.groups.get(group) ?? []).map((p) => [p.id, p]));
    this.groups.set(
      group,
      specs.map((s) => {
        const old = before.get(s.id);
        const seed = hashString(s.id);
        const far = old ? Math.hypot(old.x - s.tx, old.y - s.ty) : Infinity;
        if (!old || far > 8 || !animate) {
          return { ...s, x: s.tx, y: s.ty, goalX: s.tx, goalY: s.ty, turn: s.face ?? hash01(seed, 9) * 6.283, phase: hash01(seed, 8), stride: 0, speed: 0.3, rethink: 1 + hash01(seed, 7) * 7, strolls: 0 };
        }
        // Someone who has not been moved by the simulation carries on with what they were doing.
        const moved = old.tx !== s.tx || old.ty !== s.ty;
        const next: Person = Object.assign(old, s);
        if (moved) {
          next.goalX = s.tx;
          next.goalY = s.ty;
          next.speed = Math.max(0.42, far / 1.6);
        }
        return next;
      })
    );
  }

  positionOf(group: string, id: string): { x: number; y: number } | null {
    return this.groups.get(group)?.find((p) => p.id === id) ?? null;
  }

  each(group: string, visit: (id: string, x: number, y: number) => void): void {
    for (const p of this.groups.get(group) ?? []) visit(p.id, p.x, p.y);
  }

  private step(p: Person, dt: number): void {
    const dx = p.goalX - p.x;
    const dy = p.goalY - p.y;
    const left = Math.hypot(dx, dy);
    let want = 0;
    let heading = p.turn;
    if (left > 0.012) {
      const go = Math.min(left, p.speed * dt);
      p.x += (dx / left) * go;
      p.y += (dy / left) * go;
      want = 1;
      heading = Math.atan2(dx, dy);
    } else {
      if (p.face !== undefined) heading = p.face;
      p.rethink -= dt;
      if (p.rethink <= 0 && p.roam > 0) {
        const seed = hashString(p.id);
        p.strolls += 1;
        const a = hash01(seed, p.strolls, 21) * 6.283;
        const r = p.roam * (0.3 + 0.7 * hash01(seed, p.strolls, 22));
        p.goalX = p.tx + Math.cos(a) * r;
        p.goalY = p.ty + Math.sin(a) * r;
        p.speed = 0.1 + hash01(seed, 23) * 0.05;
        p.rethink = (p.act === "stand" ? 2 : 6) + hash01(seed, p.strolls, 24) * 7;
      }
    }
    p.stride += (want - p.stride) * Math.min(1, dt * 9);
    const turn = Math.atan2(Math.sin(heading - p.turn), Math.cos(heading - p.turn));
    p.turn += turn * Math.min(1, dt * 7);
  }

  /** Moves everyone on by `dt` seconds and hands the figures in view to the GPU. `place` maps a spot to world space. */
  update(dt: number, frustum: THREE.Frustum, place: (tx: number, ty: number, afloat: boolean) => [number, number, number]): void {
    let total = 0;
    for (const list of this.groups.values()) total += list.length;
    if (total > this.shadows.instanceMatrix.count) {
      this.group.remove(this.shadows);
      this.shadows.dispose();
      this.shadows = this.makeShadows(Math.ceil(total * 1.4));
    }
    for (const f of this.figures.values()) f.begin();
    const marker = this.uniforms.uMarker.value;
    const shade = this.shadows.instanceMatrix.array as Float32Array;
    let n = 0;
    for (const list of this.groups.values()) {
      for (const p of list) {
        if (dt > 0) this.step(p, dt);
        const swims = p.body.endsWith("swimmer");
        const [x, y, z] = place(p.x, p.y, swims);
        this.sphere.center.set(x, y + 0.15, z);
        if (!frustum.intersectsSphere(this.sphere)) continue;
        this.figure(`body/${p.body}`).add(p, x, y, z, p.stride);
        for (const t of p.tools) this.figure(`tool/${t}`).add(p, x, y, z, p.stride);
        if (swims) continue;
        const o = n * 16;
        const k = p.wide * marker;
        shade.fill(0, o, o + 16);
        shade[o] = k; shade[o + 5] = k; shade[o + 10] = k;
        shade[o + 12] = x; shade[o + 13] = y; shade[o + 14] = z; shade[o + 15] = 1;
        n += 1;
      }
    }
    for (const f of this.figures.values()) f.end();
    this.shadows.count = n;
    this.shadows.instanceMatrix.needsUpdate = true;
  }

  dispose(): void {
    for (const f of this.figures.values()) f.dispose();
    this.shadows.dispose();
    this.shadowGeometry.dispose();
    this.shadowMaterial.dispose();
    this.material.dispose();
  }
}
