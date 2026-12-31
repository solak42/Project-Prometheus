/** People and tools modelled in Blender, for the part of the map that is close to the camera. Made by `Source/art/buildings/people.py`. */
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { mergeVertices, toCreasedNormals } from "three/examples/jsm/utils/BufferGeometryUtils.js";

const FILES: Record<string, string> = Object.fromEntries(
  Object.entries(import.meta.glob<string>("./models/people/*.glb", { query: "?url", import: "default", eager: true })).map(([path, url]) => [path.slice(path.lastIndexOf("/") + 1, -4), url])
);
/** The file of a part such as `body_robe_f` or `tool_spear`, if there is one. */
export const personModel = (part: string): string | undefined => FILES[part];
export const PERSON_PARTS = Object.keys(FILES);

/** `weighted`: also read how firmly each point follows its joint, as creatures have it. */
async function load(url: string, weighted: boolean): Promise<{ geometry: THREE.BufferGeometry; map: THREE.Texture }> {
  const { scene } = await new GLTFLoader().loadAsync(url);
  let mesh: THREE.Mesh | undefined;
  scene.traverse((o) => {
    if ((o as THREE.Mesh).isMesh) mesh ??= o as THREE.Mesh;
  });
  const map = (mesh?.material as THREE.MeshStandardMaterial | undefined)?.map;
  const kind = mesh?.geometry.getAttribute("_surf");
  if (!mesh || !map || !kind) throw new Error(`No person in ${url}`);
  map.anisotropy = 4;
  const source = new THREE.BufferGeometry();
  const n = kind.count;
  const size = weighted ? 3 : 2;
  const joint = new Float32Array(n * size);
  for (let i = 0; i < n; i += 1) {
    joint[i * size] = Math.round(kind.getX(i));
    joint[i * size + 1] = Math.round(kind.getY(i));
    if (weighted) joint[i * size + 2] = kind.getZ(i);
  }
  source.setAttribute("position", mesh.geometry.getAttribute("position"));
  source.setAttribute("uv", mesh.geometry.getAttribute("uv"));
  source.setAttribute("aPart", new THREE.BufferAttribute(joint, size));
  source.setIndex(mesh.geometry.index);
  // Round where cloth and skin are round, crisp at hems and edges.
  const geometry = mergeVertices(toCreasedNormals(source, 0.84), 1e-5);
  geometry.setAttribute("color", new THREE.BufferAttribute(new Uint8Array(geometry.getAttribute("position").count * 3).fill(255), 3, true));
  (mesh.material as THREE.Material).dispose();
  return { geometry, map };
}
export const loadPerson = (url: string) => load(url, false);
export const loadFigure = (url: string) => load(url, true);
