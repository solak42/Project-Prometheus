/**
 * Weather over the 3D map: which kind fits a place, and the drops and flakes themselves. Strictly visual; it reads the
 * climate the simulation already has and changes nothing in it.
 */
import * as THREE from "three";
import type { TileData } from "../types/simulation";
import { hash01 } from "./terrain";

export type WeatherKind = "clear" | "cloudy" | "rain" | "storm" | "snow" | "fog" | "dust";
/** How strongly each part of the weather shows, 0–1. */
export interface WeatherLook {
  gloom: number;
  rain: number;
  snow: number;
  fog: number;
  wind: number;
  thunder: number;
  dust: number;
}
export const WEATHER: Record<WeatherKind, WeatherLook> = {
  clear: { gloom: 0, rain: 0, snow: 0, fog: 0, wind: 0.15, thunder: 0, dust: 0 },
  cloudy: { gloom: 0.4, rain: 0, snow: 0, fog: 0, wind: 0.35, thunder: 0, dust: 0 },
  rain: { gloom: 0.65, rain: 0.7, snow: 0, fog: 0.22, wind: 0.4, thunder: 0, dust: 0 },
  storm: { gloom: 1, rain: 1, snow: 0, fog: 0.3, wind: 1, thunder: 1, dust: 0 },
  snow: { gloom: 0.45, rain: 0, snow: 1, fog: 0.3, wind: 0.35, thunder: 0, dust: 0 },
  fog: { gloom: 0.35, rain: 0, snow: 0, fog: 1, wind: 0.05, thunder: 0, dust: 0 },
  dust: { gloom: 0.2, rain: 0, snow: 0, fog: 0.55, wind: 0.9, thunder: 0, dust: 1 },
};
export const isWeather = (v: string): v is WeatherKind => v in WEATHER;

/** How long one spell of weather lasts, and how wide a region shares it (tiles). */
export const SPELL_MS = 100_000;
export const REGION = 22;

type Climate = Pick<TileData, "x" | "y" | "moisture" | "temperature" | "seasonal_condition">;

/** The weather over a place during one spell. The same world, place and spell always give the same answer. */
export function weatherFor(tile: Climate, world: number, spell: number): WeatherKind {
  const cond = tile.seasonal_condition;
  const roll = hash01(Math.floor(tile.x / REGION), Math.floor(tile.y / REGION), (world % 9973) + spell * 17);
  const kind = hash01(Math.floor(tile.x / REGION) + 57, Math.floor(tile.y / REGION), (world % 9973) + spell * 17);
  const cold = cond === "freezing" || cond === "frost" || cond === "marine_ice" || tile.temperature < 0.27;
  const dry = cond === "arid" || cond === "arid_heat";
  const wet = dry ? 0.03 : 0.1 + 0.34 * Math.min(1, Math.max(0, tile.moisture)) + (cond === "lush" ? 0.06 : 0);
  if (roll < wet) return cold ? "snow" : tile.temperature > 0.45 && kind < 0.3 ? "storm" : "rain";
  if (dry) return roll > 0.9 ? "dust" : "clear";
  if (roll > 0.94 && tile.moisture > 0.35) return "fog";
  return roll < wet + 0.2 ? "cloudy" : "clear";
}

const FALL_VERTEX = `
attribute vec4 aSeed; uniform vec3 uCentre, uBox; uniform float uTime, uFall, uSize, uSlant, uAmount; varying float vA;
void main() {
  vec3 s = aSeed.xyz;
  float speed = uFall * (0.8 + 0.4 * aSeed.w);
  // Anchored to the land, so drops do not travel along with the camera.
  vec3 q = fract(s + vec3(uTime * speed * uSlant, -uTime * speed, 0.0) / uBox - uCentre / uBox);
  STREAK
  vA = step(aSeed.w, uAmount) * smoothstep(0.0, 0.12, q.x) * smoothstep(1.0, 0.88, q.x) * smoothstep(0.0, 0.12, q.z) * smoothstep(1.0, 0.88, q.z);
  gl_Position = projectionMatrix * viewMatrix * vec4(at, 1.0);
  POINT
}`;

/** Rain or snow in a box around whatever the camera looks at. */
export class Fall {
  readonly object: THREE.LineSegments | THREE.Points;
  private readonly material: THREE.ShaderMaterial;

  constructor(scene: THREE.Scene, private readonly kind: "rain" | "snow", count: number) {
    const streak = kind === "rain";
    const per = streak ? 2 : 1;
    const seeds = new Float32Array(count * per * 4);
    for (let i = 0; i < count; i += 1) {
      const s = [hash01(i, 1, 71), hash01(i, 2, 71), hash01(i, 3, 71), hash01(i, 4, 71)];
      for (let k = 0; k < per; k += 1) seeds.set(s, (i * per + k) * 4);
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("aSeed", new THREE.BufferAttribute(seeds, 4));
    geo.setAttribute("position", new THREE.BufferAttribute(new Float32Array(count * per * 3), 3));
    this.material = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      uniforms: {
        uCentre: { value: new THREE.Vector3() }, uBox: { value: new THREE.Vector3(1, 1, 1) }, uTime: { value: 0 }, uFall: { value: 1 },
        uSize: { value: 1 }, uSlant: { value: 0 }, uAmount: { value: 0 }, uColor: { value: new THREE.Color() }, uOpacity: { value: 1 },
      },
      vertexShader: FALL_VERTEX.replace(
        "STREAK",
        streak
          ? "vec3 at = uCentre + (q - vec3(0.5, 0.0, 0.5)) * uBox; if (gl_VertexID % 2 == 1) at += vec3(-uSlant, 1.0, 0.0) * uSize;"
          : "vec3 at = uCentre + (q - vec3(0.5, 0.0, 0.5)) * uBox; at.xz += vec2(sin(uTime * 1.3 + s.x * 40.0), cos(uTime * 1.1 + s.z * 40.0)) * uBox.y * 0.018;"
      ).replace("POINT", streak ? "" : "gl_PointSize = uSize * (0.6 + 0.8 * s.y) / gl_Position.w;"),
      fragmentShader: `uniform vec3 uColor; uniform float uOpacity; varying float vA;
        void main() { float a = vA * uOpacity; ${streak ? "" : "a *= smoothstep(0.5, 0.28, length(gl_PointCoord - 0.5));"}
          if (a < 0.01) discard; gl_FragColor = vec4(uColor, a);
          #include <colorspace_fragment>
        }`,
    });
    this.object = streak ? new THREE.LineSegments(geo, this.material) : new THREE.Points(geo, this.material);
    this.object.frustumCulled = false;
    this.object.renderOrder = 6;
    this.object.visible = false;
    scene.add(this.object);
  }

  update(amount: number, centre: THREE.Vector3, distance: number, time: number, wind: number, brightness: number, pixels: number): void {
    this.object.visible = amount > 0.02;
    if (!this.object.visible) return;
    const u = this.material.uniforms;
    const span = THREE.MathUtils.clamp(distance * 1.5, 7, 60);
    u.uCentre.value.set(centre.x, 0, centre.z);
    u.uBox.value.set(span, span * 0.62, span);
    // Time wraps before it grows too coarse for the graphics card.
    u.uTime.value = time % 3600;
    u.uAmount.value = amount;
    if (this.kind === "rain") {
      u.uFall.value = span * 0.85;
      u.uSize.value = span * 0.022;
      u.uSlant.value = 0.06 + wind * 0.3;
      u.uOpacity.value = 0.42;
      u.uColor.value.setRGB(0.72, 0.8, 0.9).multiplyScalar(brightness);
    } else {
      u.uFall.value = span * 0.075;
      u.uSize.value = pixels * span * 0.0034;
      u.uSlant.value = 0.2 + wind * 0.9;
      u.uOpacity.value = 0.9;
      u.uColor.value.setRGB(0.95, 0.97, 1).multiplyScalar(brightness);
    }
  }
}
