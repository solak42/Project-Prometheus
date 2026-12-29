/** Small painted shapes that every 3D map model is assembled from. */
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";

/** Surface kinds the model shader knows how to texture (see `materials.ts`). */
export const SURFACE = { plain: 0, stone: 1, tiles: 2, planks: 3, beam: 4, thatch: 5, plaster: 6, glow: 7, leaf: 8, cloth: 9 } as const;
export type Surface = keyof typeof SURFACE;
/** A colour, optionally with the surface it is made of. */
export type Skin = string | readonly [color: string, surface: Surface];
export type Part = THREE.BufferGeometry;

/**
 * Bakes colour and surface into a shape. `tint` says whether the instance colour applies:
 * a landmark's roof takes its settlement's colour while its walls keep their own.
 */
export function paint(geo: THREE.BufferGeometry, skin: Skin, tint = 1): Part {
  const [color, surface] = typeof skin === "string" ? [skin, "plain" as Surface] : skin;
  const g = geo.index ? geo.toNonIndexed() : geo;
  if (g !== geo) geo.dispose();
  const c = new THREE.Color(color);
  const n = g.getAttribute("position").count;
  const colors = new Float32Array(n * 3);
  const surf = new Float32Array(n * 2);
  for (let i = 0; i < n; i += 1) {
    c.toArray(colors, i * 3);
    surf[i * 2] = SURFACE[surface];
    surf[i * 2 + 1] = tint;
  }
  g.setAttribute("color", new THREE.BufferAttribute(colors, 3));
  g.setAttribute("aSurf", new THREE.BufferAttribute(surf, 2));
  g.deleteAttribute("uv");
  return g;
}

export function merge(parts: Part[]): Part {
  const out = mergeGeometries(parts);
  for (const p of parts) p.dispose();
  return out;
}

/** Keeps these parts their own colour, whatever the instance colour is. */
export function untinted(parts: Part[]): Part[] {
  for (const p of parts) {
    const s = p.getAttribute("aSurf");
    for (let i = 0; i < s.count; i += 1) s.setY(i, 0);
  }
  return parts;
}

/** Turns (about the vertical) and then moves a group of parts. */
export function put(parts: Part[], x: number, y: number, z: number, turn = 0): Part[] {
  for (const p of parts) p.rotateY(turn).translate(x, y, z);
  return parts;
}

export const box = (w: number, h: number, d: number, x: number, y: number, z: number, skin: Skin) =>
  paint(new THREE.BoxGeometry(w, h, d).translate(x, y + h / 2, z), skin);
export const cone = (r: number, h: number, sides: number, x: number, y: number, z: number, skin: Skin) =>
  paint(new THREE.ConeGeometry(r, h, sides).translate(x, y + h / 2, z), skin);
export const tube = (r1: number, r2: number, h: number, sides: number, x: number, y: number, z: number, skin: Skin) =>
  paint(new THREE.CylinderGeometry(r1, r2, h, sides).translate(x, y + h / 2, z), skin);
export const ball = (r: number, x: number, y: number, z: number, skin: Skin, squash = 1, detail = 1) =>
  paint(new THREE.IcosahedronGeometry(r, detail).scale(1, squash, 1).translate(x, y, z), skin);
/** A straight beam between two points. */
export function beam(from: [number, number, number], to: [number, number, number], thick: number, skin: Skin): Part {
  const a = new THREE.Vector3(...from);
  const dir = new THREE.Vector3(...to).sub(a);
  const g = new THREE.BoxGeometry(thick, dir.length(), thick);
  g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.clone().normalize()));
  return paint(g.translate(a.x + dir.x / 2, a.y + dir.y / 2, a.z + dir.z / 2), skin);
}
/** A shape turned around the vertical axis; points are [radius, height] from the bottom up. */
export const lathe = (points: Array<[number, number]>, sides: number, x: number, y: number, z: number, skin: Skin) =>
  paint(new THREE.LatheGeometry(points.map(([r, h]) => new THREE.Vector2(r, h)), sides).translate(x, y, z), skin);
