/** Small vertex-coloured shapes that every 3D map model is assembled from. */
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";

export function paint(geo: THREE.BufferGeometry, color: string): THREE.BufferGeometry {
  const g = geo.index ? geo.toNonIndexed() : geo;
  if (g !== geo) geo.dispose();
  const c = new THREE.Color(color);
  const n = g.getAttribute("position").count;
  const arr = new Float32Array(n * 3);
  for (let i = 0; i < n; i += 1) c.toArray(arr, i * 3);
  g.setAttribute("color", new THREE.BufferAttribute(arr, 3));
  g.deleteAttribute("uv");
  return g;
}

export function merge(parts: THREE.BufferGeometry[]): THREE.BufferGeometry {
  const out = mergeGeometries(parts);
  for (const p of parts) p.dispose();
  return out;
}

export const box = (w: number, h: number, d: number, x: number, y: number, z: number, color: string) =>
  paint(new THREE.BoxGeometry(w, h, d).translate(x, y + h / 2, z), color);
export const cone = (r: number, h: number, sides: number, x: number, y: number, z: number, color: string) =>
  paint(new THREE.ConeGeometry(r, h, sides).translate(x, y + h / 2, z), color);
export const tube = (r1: number, r2: number, h: number, sides: number, x: number, y: number, z: number, color: string) =>
  paint(new THREE.CylinderGeometry(r1, r2, h, sides).translate(x, y + h / 2, z), color);
export const pyramid = (w: number, h: number, y: number, color: string) =>
  paint(new THREE.ConeGeometry(w * 0.7072, h, 4).rotateY(Math.PI / 4).translate(0, y + h / 2, 0), color);
