/**
 * The people of the 3D map: small jointed figures that walk, work, talk and fight.
 * One body per species and outfit, one mesh per tool; the GPU swings the limbs, so a crowd costs a handful of draws.
 * Strictly visual: where someone stands inside their tile and how they move is decoration.
 */
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { loadPerson, personModel } from "./detailedPeople";
import { hash01, hashString } from "./terrain";

/** Which of a person's own colours a part takes. */
const SLOT = { own: 0, cloth: 1, skin: 2, hair: 3 } as const;
type Slot = keyof typeof SLOT;
/** Joints: legs and arms swing from hip and shoulder; `tail` sways. Detailed figures also have things held in a hand, and a skirt that follows the knees. */
const LIMB = { body: 0, legL: 1, legR: 2, armL: 3, armR: 4, tail: 5, heldR: 6, heldL: 7, skirt: 8 } as const;
type Limb = keyof typeof LIMB;

/** What the figure is doing, as the shader knows it. */
export const ACT = { stand: 0, work: 1, cast: 2, read: 3, sit: 4, talk: 5, fight: 6, hold: 7, ride: 8, charge: 9 } as const;
export type Act = keyof typeof ACT;
export type Tool = "axe" | "pick" | "hammer" | "hoe" | "staff" | "book" | "spear" | "sword" | "bow" | "shield" | "basket" | "pack" | "stick";
type Outfit = "tunic" | "robe" | "soldier" | "archer" | "knight" | "raider" | "swimmer" | "smith";

const HIP = 0.46;
const SHOULDER = 0.76;
/** Only detailed figures bend here. */
const KNEE = 0.27;
const ELBOW = 0.595;
/** Baked colours already hold their soft shadows, so they take a little more light. */
const BAKED_LIGHT = 1.3;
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
    if (outfit !== "tunic" && outfit !== "smith") out.push(part(turned([[0.075, 0], [0.09, 0.09], [0.092, 0.2]], 9, 0.55).translate(0, y - 0.21, -0.045), "hair"));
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
  if (outfit === "smith") g.push(part(turned([[0.128, 0.3], [0.112, 0.5], [0.13, 0.7]], 10, 0.72).scale(0.8, 1, 1).translate(0, 0, 0.012), "own", "#7B4E2C"));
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

/** With `jointed`, elbows and knees bend, skirts follow the legs, and `map` holds the painted figure. */
function peopleMaterial(uniforms: { uTime: { value: number }; uMarker: { value: number } }, jointed = false, map: THREE.Texture | null = null): THREE.MeshLambertMaterial {
  const mat = new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide, map });
  if (map) mat.color.setScalar(BAKED_LIGHT);
  if (jointed) Object.assign(mat, { defines: { JOINTED: "" } });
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
          // In the saddle the legs stay put; the arms do what they do on foot.
          if (act > 7) { if (limb < 3) return -0.9; act = 15 - act; }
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
        #ifdef JOINTED
        // How far elbow or knee is bent, on top of the swing of the whole limb.
        float fold(int limb, float t) {
          int act = int(aPose.z + 0.5);
          if (act > 7) { if (limb < 3) return 1.2; act = 15 - act; }
          if (limb < 3) {
            float step = cos(t * 9.0) * (limb == 1 ? -1.0 : 1.0);
            return mix(act == 4 ? 1.35 : 0.04, 0.12 + max(0.0, step) * 0.95, aPose.y);
          }
          float idle = -0.2, walk = -0.5 + sin(t * 9.0) * (limb == 3 ? -0.2 : 0.2);
          float c = fract(t * 0.85);
          float lifted = c < 0.62 ? smoothstep(0.0, 0.62, c) : 1.0 - smoothstep(0.62, 0.78, c);
          if (act == 1) idle = limb == 4 ? mix(-0.2, -0.75, lifted) : -0.75;
          else if (act == 2) idle = -0.3;
          else if (act == 3) idle = -1.25;
          else if (act == 4) idle = -0.75;
          else if (act == 5) idle = limb == 4 ? -1.15 + sin(t * 3.4) * 0.4 : -0.45;
          else if (act == 6) idle = limb == 4 ? -0.45 : -1.0;
          if (act == 7 && limb == 4) return -1.15;
          return mix(idle, walk, aPose.y);
        }
        // Where the upper arm or thigh points: less far than a stiff limb, because the joint does the rest.
        float lift(int limb, float t) {
          int act = int(aPose.z + 0.5);
          float a = swing(limb, t);
          if (act > 7) { if (limb < 3) return -1.05; act = 15 - act; }
          if (limb < 3) return act == 4 ? a - 0.65 * (1.0 - aPose.y) : a * 0.85;
          float ease = 0.0;
          if (act == 3) ease = 0.62;
          else if (act == 4) ease = 0.3;
          else if (act == 5 && limb == 4) ease = 0.55 - sin(t * 3.4) * 0.36;
          else if (act == 6) ease = limb == 4 ? 0.2 : 0.6;
          if (act == 7 && limb == 4) return a + 1.15;
          return a + ease * (1.0 - aPose.y);
        }
        #endif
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
        #ifdef JOINTED
        bool held = limb == 6 || limb == 7;
        bool skirt = limb == 8;
        if (held) limb = limb == 6 ? 4 : 3;
        float bend = 0.0, crook = 0.0;
        if (skirt) {
          // Cloth lies on whichever knee pushes it out.
          float l = lift(1, clock), r = lift(2, clock);
          float side = smoothstep(-0.07, 0.07, position.x);
          float front = min(mix(min(l, r) * 0.45 + r * 0.55, min(l, r) * 0.45 + l * 0.55, side), 0.06);
          float back = min(max(max(l, r) * 0.9, -0.1), 0.7);
          bend = mix(back, front, smoothstep(-0.05, 0.05, position.z)) * smoothstep(0.51, 0.4, position.y);
        } else if (limb > 0) {
          bend = limb == 5 ? swing(limb, clock) : lift(limb, clock);
          if (limb < 5) {
            float at = limb > 2 ? ${ELBOW.toFixed(3)} : ${KNEE.toFixed(3)};
            crook = fold(limb, clock) * (held ? 1.0 : smoothstep(at + 0.03, at - 0.03, position.y));
          }
        }
        #else
        float bend = limb == 0 ? 0.0 : swing(limb, clock);
        #endif
        float pivot = limb == 3 || limb == 4 ? ${SHOULDER.toFixed(3)} : ${HIP.toFixed(3)};
        vec3 objectNormal = normal;
        #ifdef JOINTED
        if (crook != 0.0) objectNormal = bendAbout(objectNormal, 0.0, crook);
        #endif
        if (limb == 5) { float c = cos(bend), s = sin(bend); objectNormal.xz = mat2(c, s, -s, c) * objectNormal.xz; }
        else if (limb > 0) objectNormal = bendAbout(objectNormal, 0.0, bend);`
      )
      .replace(
        "#include <begin_vertex>",
        `vec3 transformed = position;
        #ifdef JOINTED
        if (crook != 0.0) transformed = bendAbout(transformed, limb > 2 ? ${ELBOW.toFixed(3)} : ${KNEE.toFixed(3)}, crook);
        #endif
        if (limb == 5) { float c = cos(bend), s = sin(bend); transformed.xz = mat2(c, s, -s, c) * transformed.xz; }
        else if (limb > 0) transformed = bendAbout(transformed, pivot, bend);
        int act = int(aPose.z + 0.5);
        // Astride: thighs go round the horse.
        if (act > 7 && (limb == 1 || limb == 2 || limb == 8)) transformed.x += sign(position.x) * 0.115 * smoothstep(${HIP.toFixed(3)}, ${KNEE.toFixed(3)}, position.y);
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

/** Numbers per figure: where it stands (matrix), the colours of cloth, skin and hair, and its pose. */
const STRIDE = 16 + 3 + 3 + 3 + 4;

/** Growable instanced mesh with the extra per-person attributes. They share one buffer, so each frame costs one upload per figure. */
class Figures {
  private mesh!: THREE.InstancedMesh;
  private data!: THREE.InstancedInterleavedBuffer;
  private n = 0;

  constructor(private readonly parent: THREE.Object3D, private readonly geometry: THREE.BufferGeometry, private readonly material: THREE.Material) {
    this.allocate(32);
  }

  private allocate(capacity: number): void {
    const old = this.mesh as THREE.InstancedMesh | undefined;
    const data = new THREE.InstancedInterleavedBuffer(new Float32Array(capacity * STRIDE), STRIDE);
    data.setUsage(THREE.DynamicDrawUsage);
    if (old) data.array.set(this.data.array.subarray(0, this.n * STRIDE));
    const view = (size: number, offset: number) => new THREE.InterleavedBufferAttribute(data, size, offset);
    // Drop the GPU copies of the attributes that are about to be replaced.
    this.geometry.dispose();
    this.geometry.setAttribute("aSkin", view(3, 19));
    this.geometry.setAttribute("aHair", view(3, 22));
    this.geometry.setAttribute("aPose", view(4, 25));
    const mesh = new THREE.InstancedMesh(this.geometry, this.material, 1);
    // The renderer reads interleaved attributes here as well; only the types do not say so.
    mesh.instanceMatrix = view(16, 0) as unknown as THREE.InstancedBufferAttribute;
    mesh.instanceColor = view(3, 16) as unknown as THREE.InstancedBufferAttribute;
    mesh.frustumCulled = false;
    mesh.count = 0;
    mesh.visible = false;
    if (old) {
      this.parent.remove(old);
      old.dispose();
    }
    this.data = data;
    this.mesh = mesh;
    this.parent.add(mesh);
  }

  begin(): void {
    this.n = 0;
  }

  add(p: Person, x: number, y: number, z: number, stride: number): void {
    if (this.n >= this.data.count) this.allocate(Math.ceil(this.n * 1.6));
    const o = this.n * STRIDE;
    this.n += 1;
    // Turn about the vertical, scale, then move: written out because this runs for every figure in view, every frame.
    const m = this.data.array as Float32Array;
    const c = Math.cos(p.turn);
    const s = Math.sin(p.turn);
    m[o] = c * p.wide; m[o + 1] = 0; m[o + 2] = -s * p.wide; m[o + 3] = 0;
    m[o + 4] = 0; m[o + 5] = p.tall; m[o + 6] = 0; m[o + 7] = 0;
    m[o + 8] = s * p.wide; m[o + 9] = 0; m[o + 10] = c * p.wide; m[o + 11] = 0;
    m[o + 12] = x; m[o + 13] = y; m[o + 14] = z; m[o + 15] = 1;
    p.cloth.toArray(m, o + 16);
    p.skin.toArray(m, o + 19);
    p.hair.toArray(m, o + 22);
    m[o + 25] = p.phase;
    m[o + 26] = stride;
    m[o + 27] = ACT[p.act];
    m[o + 28] = p.stoop;
  }

  end(): void {
    this.mesh.count = this.n;
    this.mesh.visible = this.n > 0;
    if (this.n === 0) return;
    this.data.clearUpdateRanges();
    this.data.addUpdateRange(0, this.n * STRIDE);
    this.data.needsUpdate = true;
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
  /** The modelled parts they are made of when seen from close by: body, head, hair and so on. */
  parts: string[];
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
  /** Height above the ground, in tiles, of whoever sits on a horse or stands on a deck: their feet do not walk. */
  lift?: number;
  /** Keeps this place, sideways and forward, beside the last one before them in the list who has a will of their own. */
  beside?: [number, number];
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
  /** The names of all their parts and tools: modelled ones, and simple ones. */
  fine: string[];
  plain: string[];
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

/** Work done at the anvil or the bench: whoever does it puts on an apron. */
const APRON = new Set(["craft", "repair_item"]);

type Sex = "f" | "m";
const HAIR_STYLES: Record<Sex, string[]> = {
  f: ["long", "wavy", "bob", "braid", "plaits", "bun", "pony"],
  m: ["shaggy", "crop", "swept", "shoulder", "topknot", "crop", "shaggy"],
};
const LONG_HAIR = ["long", "wavy", "plaits", "braid"];
const TAILED = new Set(["beastfolk", "dragonkin", "demon"]);
/** No hat fits over horns and tall ears. */
const HATS = new Set(["human", "elf", "dwarf"]);

/** Head, hair, beard and headgear of a citizen, and the tail if their kind has one. */
function features(seed: number, kind: string, sex: Sex, stage: string, action: string, outfit: Outfit): string[] {
  const parts = [`head_${kind}_${sex}`];
  const grown = stage === "adulthood" || stage === "elderhood";
  const elder = stage === "elderhood";
  const chance = (salt: number) => hash01(seed, salt);
  if (TAILED.has(kind)) parts.push(`tail_${kind}`);
  const hat = !grown || !HATS.has(kind) ? null
    : outfit === "smith" ? (sex === "m" ? "hat_band" : "hat_scarf")
    : (action === "farm_work" || action === "gather_food") && chance(31) < 0.65 ? "hat_straw"
    : sex === "f" && kind !== "elf" && chance(32) < 0.16 ? "hat_scarf" : null;
  if (hat) parts.push(hat);
  if (kind !== "dragonkin" && hat !== "hat_scarf") {
    const styles = outfit === "swimmer" || kind === "mermaid" || kind === "siren" ? LONG_HAIR.slice(0, 3) : kind === "elf" && sex === "m" ? ["long", "shoulder", "swept", "topknot"] : HAIR_STYLES[sex];
    const bald = sex === "m" && grown && kind !== "elf" && kind !== "beastfolk" && chance(33) < (elder ? 0.5 : 0.1);
    parts.push(`hair_${bald ? "balding" : pick(styles, seed, 34)}`);
  }
  if (sex === "m" && grown) {
    if (kind === "dwarf") parts.push("beard_dwarf");
    else if ((kind === "human" && chance(35) < (elder ? 0.8 : 0.55)) || (kind === "demon" && chance(35) < 0.35)) parts.push(`beard_${elder ? "full" : pick(["full", "short", "short", "moustache"], seed, 36)}`);
  }
  return parts;
}

/** How a citizen looks and what they hold: the same person always looks the same. */
export function citizenLook(id: string, species: string, stage: string, action: string, speciesColor: string, afloat: boolean, bornAs?: string, wears?: Outfit): Omit<PersonSpec, "id" | "tx" | "ty" | "roam"> {
  const seed = hashString(id);
  const kind = species in SKINS ? species : "human";
  const swims = (kind === "mermaid" || kind === "siren") && afloat;
  const sex: Sex = bornAs === "female" ? "f" : bornAs === "male" ? "m" : hash01(seed, 30) < 0.5 ? "f" : "m";
  const outfit: Outfit = wears ?? (swims ? "swimmer" : stage === "adulthood" && APRON.has(action) ? "smith" : hash01(seed, 1) < 0.5 ? "tunic" : "robe");
  // Those in plain clothes wear a tunic or dress, or a waistcoat over a shirt.
  const cut = outfit === "tunic" && hash01(seed, 37) < (sex === "f" ? 0.3 : 0.45) ? "vest" : outfit;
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
    parts: [`body_${cut}_${sex}`, ...features(seed, kind, sex, stage, action, outfit)],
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
  horseman: ["knight", ["spear", "shield"]],
  raider: ["raider", ["axe", "shield"]],
};
/** Height of a rider above the ground, so that they sit in the saddle of `beast_horse`. */
export const SADDLE = 0.104;

export function soldierLook(id: string, unit: string, color: string, fighting: boolean, afoot = false): Omit<PersonSpec, "id" | "tx" | "ty" | "roam"> {
  const seed = hashString(id);
  const rides = unit === "horseman" && !afoot;
  const [outfit, tools] = UNIT_LOOK[unit] ?? UNIT_LOOK.raider;
  const tall = PERSON_HEIGHT * (1 + hash01(seed, 2) * 0.07);
  return {
    body: `human:${outfit}`,
    parts: outfit === "raider" ? ["body_raider", "head_human_m", hash01(seed, 34) < 0.6 ? "hair_helmed" : "hair_balding", hash01(seed, 36) < 0.7 ? "beard_full" : "beard_short"] : [`body_${outfit}`, `head_helmed_${hash01(seed, 30) < 0.4 ? "f" : "m"}`],
    tools,
    act: rides ? (fighting ? "charge" : "ride") : fighting ? "fight" : unit === "archer" ? "stand" : "hold",
    cloth: new THREE.Color(color),
    skin: new THREE.Color(pick(SKINS.human, seed, 3)),
    hair: new THREE.Color(pick(HAIRS, seed, 4)),
    tall,
    wide: tall * 1.04,
    stoop: 0,
    lift: rides ? SADDLE : undefined,
  };
}

/** Beyond this distance from the camera, in tiles, a person is too small for a modelled figure to show. */
const NEAR = 11;

/** Everyone on the map. Keeps track of people between updates so that they walk rather than jump. */
export class Crowd {
  private readonly group = new THREE.Group();
  private readonly material: THREE.MeshLambertMaterial;
  private readonly figures = new Map<string, Figures>();
  /** The modelled ones; null while a file is being read, or when there is none. */
  private readonly fine = new Map<string, { figures: Figures; material: THREE.Material } | null>();
  private readonly chosen: Array<Figures | null> = [];
  private detailed = true;
  private gone = false;
  private readonly shadowMaterial = new THREE.MeshBasicMaterial({ color: "#000000", transparent: true, opacity: 0.27, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
  private shadows: THREE.InstancedMesh;
  private readonly shadowGeometry = new THREE.CircleGeometry(0.21, 12).rotateX(-Math.PI / 2).scale(1, 1, 0.85).translate(0, 0.03, 0);
  private readonly groups = new Map<string, Person[]>();
  private readonly ids = new Map<string, Map<string, Person>>();
  private readonly sphere = new THREE.Sphere(new THREE.Vector3(), 0.7);

  constructor(parent: THREE.Object3D, private readonly uniforms: { uTime: { value: number }; uMarker: { value: number } }, private readonly onReady: () => void = () => {}) {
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

  /** Modelled people near the camera, or simple figures everywhere. */
  setDetailed(on: boolean): void {
    this.detailed = on;
  }

  /** A modelled part, once it has been read; until then the simple figure is shown. */
  private modelled(key: string): Figures | null {
    const known = this.fine.get(key);
    if (known !== undefined) return known && known.figures;
    this.fine.set(key, null);
    const url = personModel(key);
    if (url) {
      loadPerson(url)
        .then(({ geometry, map }) => {
          if (this.gone) {
            geometry.dispose();
            map.dispose();
            return;
          }
          const material = peopleMaterial(this.uniforms, true, map);
          this.fine.set(key, { figures: new Figures(this.group, geometry, material), material });
          this.onReady();
        })
        .catch((e: unknown) => console.warn("A detailed figure could not be read; the simple one stays.", e));
    }
    return null;
  }

  /** Replaces one group (citizens, soldiers…). People already on the map walk to their new place. */
  set(group: string, specs: PersonSpec[], animate: boolean): void {
    const before = new Map((this.groups.get(group) ?? []).map((p) => [p.id, p]));
    this.groups.set(
      group,
      specs.map((s) => {
        const old = before.get(s.id);
        const seed = hashString(s.id);
        const names = { fine: [...s.parts, ...s.tools.map((t) => `tool_${t}`)], plain: [`body/${s.body}`, ...s.tools.map((t) => `tool/${t}`)] };
        const far = old ? Math.hypot(old.x - s.tx, old.y - s.ty) : Infinity;
        if (!old || far > 8 || !animate) {
          return { ...s, ...names, x: s.tx, y: s.ty, goalX: s.tx, goalY: s.ty, turn: s.face ?? hash01(seed, 9) * 6.283, phase: hash01(seed, 8), stride: 0, speed: 0.3, rethink: 1 + hash01(seed, 7) * 7, strolls: 0 };
        }
        // Someone who has not been moved by the simulation carries on with what they were doing.
        const moved = old.tx !== s.tx || old.ty !== s.ty;
        const next: Person = Object.assign(old, s, names);
        if (moved) {
          next.goalX = s.tx;
          next.goalY = s.ty;
          next.speed = Math.max(0.42, far / 1.6);
        }
        return next;
      })
    );
    this.ids.set(group, new Map(this.groups.get(group)!.map((p) => [p.id, p])));
  }

  positionOf(group: string, id: string): { x: number; y: number; turn: number; stride: number } | null {
    return this.ids.get(group)?.get(id) ?? null;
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
  update(dt: number, frustum: THREE.Frustum, place: (tx: number, ty: number, afloat: boolean) => [number, number, number], eye?: THREE.Vector3): void {
    let total = 0;
    for (const list of this.groups.values()) total += list.length;
    if (total > this.shadows.instanceMatrix.count) {
      this.group.remove(this.shadows);
      this.shadows.dispose();
      this.shadows = this.makeShadows(Math.ceil(total * 1.4));
    }
    for (const f of this.figures.values()) f.begin();
    for (const f of this.fine.values()) f?.figures.begin();
    const marker = this.uniforms.uMarker.value;
    const shade = this.shadows.instanceMatrix.array as Float32Array;
    let n = 0;
    for (const list of this.groups.values()) {
      let leader: Person | null = null;
      for (const p of list) {
        if (p.beside && leader) {
          const [side, ahead] = p.beside;
          const [c, s] = [Math.cos(leader.turn), Math.sin(leader.turn)];
          p.x = p.goalX = leader.x + side * c + ahead * s;
          p.y = p.goalY = leader.y - side * s + ahead * c;
          p.turn = leader.turn;
        } else {
          leader = p;
          if (dt > 0) this.step(p, dt);
        }
        const swims = p.body.endsWith("swimmer");
        const [x, ground, z] = place(p.x, p.y, swims);
        const y = ground + (p.lift ?? 0) * marker;
        const stride = p.lift === undefined ? p.stride : 0;
        this.sphere.center.set(x, y + 0.15, z);
        if (!frustum.intersectsSphere(this.sphere)) continue;
        const near = this.detailed && eye !== undefined && eye.distanceToSquared(this.sphere.center) < NEAR * NEAR;
        // Body, head, hair and tools change over together, once all of them have been read.
        let ready = near;
        if (near) for (let i = 0; i < p.fine.length; i += 1) if (!(this.chosen[i] = this.modelled(p.fine[i]))) ready = false;
        if (ready) for (let i = 0; i < p.fine.length; i += 1) this.chosen[i]!.add(p, x, y, z, stride);
        else for (const k of p.plain) this.figure(k).add(p, x, y, z, stride);
        if (swims || p.lift !== undefined) continue;
        const o = n * 16;
        const k = p.wide * marker;
        shade.fill(0, o, o + 16);
        shade[o] = k; shade[o + 5] = k; shade[o + 10] = k;
        shade[o + 12] = x; shade[o + 13] = y; shade[o + 14] = z; shade[o + 15] = 1;
        n += 1;
      }
    }
    for (const f of this.figures.values()) f.end();
    for (const f of this.fine.values()) f?.figures.end();
    this.shadows.count = n;
    this.shadows.instanceMatrix.needsUpdate = true;
  }

  dispose(): void {
    this.gone = true;
    for (const f of this.figures.values()) f.dispose();
    for (const f of this.fine.values()) {
      f?.figures.dispose();
      (f?.material as THREE.MeshLambertMaterial | undefined)?.map?.dispose();
      f?.material.dispose();
    }
    this.shadows.dispose();
    this.shadowGeometry.dispose();
    this.shadowMaterial.dispose();
    this.material.dispose();
  }
}
