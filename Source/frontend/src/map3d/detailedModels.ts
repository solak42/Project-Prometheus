/** Buildings modelled in Blender, for the part of the map that is close to the camera. Made by `Source/art/buildings`. */
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { mergeVertices } from "three/examples/jsm/utils/BufferGeometryUtils.js";

/** One file per model; a file is only read once its building comes close to the camera. */
export const DETAILED_MODELS: Record<string, string> = Object.fromEntries(
  Object.entries(import.meta.glob<string>("./models/*.glb", { query: "?url", import: "default", eager: true })).map(([path, url]) => [path.slice(path.lastIndexOf("/") + 1, -4), url])
);

export interface DetailedModel {
  geometry: THREE.BufferGeometry;
  map: THREE.Texture;
}

export async function loadDetailedModel(url: string, anisotropy: number): Promise<DetailedModel> {
  const { scene } = await new GLTFLoader().loadAsync(url);
  let mesh: THREE.Mesh | undefined;
  scene.traverse((o) => {
    if ((o as THREE.Mesh).isMesh) mesh ??= o as THREE.Mesh;
  });
  const map = (mesh?.material as THREE.MeshStandardMaterial | undefined)?.map;
  if (!mesh || !map) throw new Error(`No model in ${url}`);
  map.anisotropy = anisotropy;
  const source = mesh.geometry.index ? mesh.geometry.toNonIndexed() : mesh.geometry;
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", source.getAttribute("position"));
  geometry.setAttribute("uv", source.getAttribute("uv"));
  geometry.computeVertexNormals(); // Every face stands alone, so this gives the crisp edges of cut stone.
  const n = source.getAttribute("position").count;
  // The colours are in the picture; the shader still wants to know what is cloth and what shines.
  geometry.setAttribute("color", new THREE.BufferAttribute(new Uint8Array(n * 3).fill(255), 3, true));
  const kind = source.getAttribute("_surf");
  const surf = new Float32Array(n * 2);
  for (let i = 0; i < n; i += 1) {
    surf[i * 2] = kind ? Math.round(kind.getX(i)) : 0;
    surf[i * 2 + 1] = kind ? Math.round(kind.getY(i)) : 1; // Does the instance colour apply?
  }
  geometry.setAttribute("aSurf", new THREE.BufferAttribute(surf, 2));
  (mesh.material as THREE.Material).dispose();
  return { geometry: mergeVertices(geometry, 1e-5), map }; // The two halves of a flat face share their corners.
}
