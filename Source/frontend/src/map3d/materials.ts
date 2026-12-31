/** Shader pieces that give map models masonry, shingles, thatch and timber without any image files. */
import * as THREE from "three";

export const NOISE_GLSL = `
// Integer hash: exact on every GPU, so neighbouring noise cells always meet without seams.
float h21(vec2 p){ uvec2 q = uvec2(ivec2(p)) * uvec2(1597334677u, 3812015801u);
  return float((q.x ^ q.y) * 1597334677u) / 4294967295.0; }
float vnoise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
  return mix(mix(h21(i), h21(i+vec2(1,0)), f.x), mix(h21(i+vec2(0,1)), h21(i+vec2(1,1)), f.x), f.y); }
`;

const SURFACE_GLSL = `
// Every pattern averages about 1 and fades out before it gets finer than a pixel, so distant towns do not shimmer.
vec3 surfaceTone(int s, vec3 p, vec3 n, float px) {
  if (px > 0.1) return vec3(1.0);
  vec3 a = abs(n);
  vec2 q = a.y > 0.9 ? p.xz : (a.x > a.z ? p.zy : p.xy);
  q += 40.0;
  float k = 1.0;
  if (s == 1) { // masonry
    float row = floor(q.y / 0.042);
    float x = q.x / 0.074 + mod(row, 2.0) * 0.5 + h21(vec2(row, 3.0)) * 0.3;
    vec2 f = vec2(fract(x), fract(q.y / 0.042));
    float joint = smoothstep(0.0, 0.09, min(f.x, 1.0 - f.x)) * smoothstep(0.0, 0.16, min(f.y, 1.0 - f.y));
    k = mix(0.62, 0.86 + 0.36 * h21(vec2(floor(x), row)), joint);
    k = mix(k, 1.0, smoothstep(0.012, 0.045, px)) * (0.9 + 0.2 * vnoise(q * 9.0));
  } else if (s == 2) { // overlapping tiles
    float row = floor(q.y / 0.026);
    float x = q.x / 0.036 + mod(row, 2.0) * 0.5;
    float f = fract(q.y / 0.026), g = abs(fract(x) - 0.5) * 2.0;
    k = (0.68 + 0.5 * smoothstep(0.0, 0.5, f)) * (1.0 - 0.24 * smoothstep(0.75, 1.0, g)) * (0.84 + 0.32 * h21(vec2(floor(x), row)));
    k = mix(k, 1.0, smoothstep(0.008, 0.028, px)) * (0.88 + 0.24 * vnoise(q * 7.0));
  } else if (s == 3) { // boards
    float x = q.x / 0.04;
    float g = abs(fract(x) - 0.5) * 2.0;
    k = (0.84 + 0.32 * h21(vec2(floor(x), 1.0))) * (1.0 - 0.45 * smoothstep(0.86, 1.0, g)) * (0.86 + 0.28 * vnoise(vec2(q.x * 130.0, q.y * 14.0)));
    k = mix(k, 1.0, smoothstep(0.01, 0.036, px));
  } else if (s == 4) { // beams
    k = mix(0.8 + 0.4 * vnoise(vec2(q.x * 60.0, q.y * 60.0)), 1.0, smoothstep(0.006, 0.03, px));
  } else if (s == 5) { // thatch
    float strands = vnoise(vec2(q.x * 190.0, q.y * 16.0)) * 0.6 + vnoise(vec2(q.x * 70.0, q.y * 9.0)) * 0.4;
    float band = fract(q.y / 0.075 + vnoise(vec2(q.x * 14.0, 2.0)) * 0.22);
    k = (0.68 + 0.6 * strands) * (0.82 + 0.24 * smoothstep(0.0, 0.35, band));
    k = mix(k, 0.95, smoothstep(0.01, 0.05, px));
  } else if (s == 6) { // plaster
    k = 0.9 + 0.16 * vnoise(q * 16.0) + 0.05 * vnoise(q * 90.0);
  } else if (s == 8) { // foliage
    k = mix(0.72 + 0.56 * vnoise((p.xz + p.y * 0.7 + 40.0) * 34.0), 1.0, smoothstep(0.02, 0.09, px));
    k *= 0.72 + 0.4 * clamp(n.y * 0.5 + 0.5, 0.0, 1.0);
  } else if (s == 9) { // cloth
    k = 0.88 + 0.22 * vnoise(vec2(q.x * 55.0, q.y * 7.0));
  }
  return vec3(k);
}
`;

export interface SharedUniforms {
  uTime: { value: number };
  uMarker: { value: number };
  /** Time of day and weather; see `sky.ts` and `weather.ts`. */
  uNight?: { value: number };
  uSnow?: { value: number };
  uWet?: { value: number };
  uDaylight?: { value: number };
  uGround?: { value: THREE.Texture | null };
  uTiles?: { value: THREE.Vector2 };
}
const NONE = { value: 0 };

/**
 * Material for buildings, trees and props.
 * Instances may carry `aCut`: everything above that height is not built yet, or has crumbled away.
 */
export function modelMaterial(uniforms: SharedUniforms, options: THREE.MeshLambertMaterialParameters = {}, grows = false): THREE.MeshLambertMaterial {
  const mat = new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide, ...options });
  mat.onBeforeCompile = (shader) => {
    shader.uniforms.uTime = uniforms.uTime;
    shader.uniforms.uMarker = uniforms.uMarker;
    shader.uniforms.uNight = uniforms.uNight ?? NONE;
    shader.uniforms.uSnow = uniforms.uSnow ?? NONE;
    shader.uniforms.uWet = uniforms.uWet ?? NONE;
    shader.uniforms.uGround = uniforms.uGround ?? { value: null };
    shader.uniforms.uTiles = uniforms.uTiles ?? { value: new THREE.Vector2(1, 1) };
    shader.vertexShader = shader.vertexShader
      .replace(
        "#include <common>",
        `#include <common>
        attribute vec2 aSurf; uniform float uTime, uMarker, uNight; varying vec3 vObj, vObjN; varying vec2 vSurf;
        uniform sampler2D uGround; uniform vec2 uTiles; varying vec2 vSky; // lamplight, facing up
        #ifdef USE_INSTANCING
          attribute float aCut;
        #endif`
      )
      .replace(
        "#include <color_vertex>",
        `vColor = color;
        #ifdef USE_INSTANCING_COLOR
          vColor *= mix(vec3(1.0), instanceColor.xyz, aSurf.y);
        #endif
        vObj = position; vObjN = normal; vSurf = vec2(aSurf.x, 0.0);
        #ifdef USE_INSTANCING
          vSurf.y = aCut;
        #endif`
      )
      .replace(
        "#include <begin_vertex>",
        `#include <begin_vertex>
        #ifdef USE_INSTANCING
          // Leaves and cloth stir in the wind.
          if (aSurf.x > 7.5) {
            float gust = uTime * 1.6 + instanceMatrix[3].x * 0.9 + instanceMatrix[3].z * 0.7;
            float sway = aSurf.x > 8.5 ? sin(uTime * 4.0 + position.x * 22.0 + instanceMatrix[3].x) * 0.05 : sin(gust) * 0.028;
            transformed.x += sway * max(0.0, position.y) * 0.6; transformed.z += sway * max(0.0, position.y);
          }
        #endif
        ${grows ? "transformed *= uMarker;" : ""}`
      )
      .replace(
        "#include <project_vertex>",
        `#include <project_vertex>
        vSky = vec2(0.0, normal.y);
        #ifdef USE_INSTANCING
          vSky.y = normalize(mat3(instanceMatrix) * normal).y;
          if (uNight > 0.0) {
            vec3 stand = (instanceMatrix * vec4(transformed, 1.0)).xyz;
            float lamp = texture2D(uGround, stand.xz / uTiles + 0.5).a;
            vSky.x = lamp * uNight * exp(-1.6 * max(0.0, stand.y - instanceMatrix[3].y));
          }
        #endif`
      );
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", `#include <common>\nvarying vec3 vObj, vObjN; varying vec2 vSurf, vSky; uniform float uNight, uSnow, uWet;\n${NOISE_GLSL}${SURFACE_GLSL}`)
      .replace(
        "#include <color_fragment>",
        `#include <color_fragment>
        vec3 spread = fwidth(vObj);
        float px = max(spread.x, max(spread.y, spread.z));
        if (vSurf.y > 0.0) {
          float edge = vSurf.y + (vnoise(vObj.xz * 24.0 + 40.0) - 0.5) * 0.12;
          if (vObj.y > edge) discard;
          diffuseColor.rgb *= mix(0.55, 1.0, smoothstep(0.0, 0.05, edge - vObj.y));
        }
        int surf = int(vSurf.x + 0.5);
        #ifndef USE_MAP // Baked models carry their own.
          diffuseColor.rgb *= surfaceTone(surf, vObj, normalize(vObjN), px);
        #endif
        if (surf != 7) {
          diffuseColor.rgb *= 1.0 - 0.14 * uWet;
          // Snow settles on whatever faces the sky.
          diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.86, 0.9, 0.96), uSnow * 0.85 * smoothstep(0.35, 0.75, gl_FrontFacing ? vSky.y : -vSky.y) * smoothstep(0.1, 0.55, vnoise(vObj.xz * 14.0 + 40.0) * 0.5 + uSnow * 0.5));
        }
        // Soft contact shade where walls meet the ground.
        diffuseColor.rgb *= mix(0.66, 1.0, smoothstep(-0.03, 0.17, vObj.y));`
      )
      .replace(
        "#include <emissivemap_fragment>",
        `#include <emissivemap_fragment>
        totalEmissiveRadiance += diffuseColor.rgb * vec3(1.0, 0.6, 0.28) * vSky.x * 0.75;
        if (surf == 7) {
          float lit = 0.62 + 1.5 * uNight;
          #ifdef USE_MAP
            totalEmissiveRadiance += diffuseColor.rgb * lit;
          #else
            totalEmissiveRadiance += vColor.rgb * lit;
          #endif
        }`
      );
  };
  // three.js would otherwise share one program between both kinds.
  mat.customProgramCacheKey = () => `model-${grows}-${Boolean(options.map)}`;
  return mat;
}

/** Puffs that rise, spread and fade. The instance matrix places the source; `aCut` holds the phase. */
export function smokeMaterial(uniforms: SharedUniforms): THREE.MeshBasicMaterial {
  const mat = new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false, opacity: 0.4 });
  mat.onBeforeCompile = (shader) => {
    shader.uniforms.uTime = uniforms.uTime;
    shader.uniforms.uDaylight = uniforms.uDaylight ?? { value: 1 };
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\nattribute float aCut; uniform float uTime; varying float vFade; varying vec3 vFace;")
      .replace(
        "#include <begin_vertex>",
        `float age = fract(uTime * 0.16 + aCut);
        vFade = smoothstep(0.0, 0.12, age) * (1.0 - age);
        vFace = normalize(mat3(modelViewMatrix) * normal);
        vec3 transformed = position * (0.35 + age * 1.5);
        transformed += vec3(age * age * 0.34 + sin(age * 9.0 + aCut * 20.0) * 0.02, age * 0.62, age * age * 0.12);`
      );
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\nvarying float vFade; varying vec3 vFace; uniform float uDaylight;")
      .replace("#include <color_fragment>", "#include <color_fragment>\ndiffuseColor.rgb *= uDaylight; diffuseColor.a *= vFade * smoothstep(0.1, 1.0, abs(normalize(vFace).z));");
  };
  return mat;
}

/** Roads, streets and squares, drawn onto the land from the distance fields in `ground.ts`. */
export const GROUND_GLSL = `
uniform sampler2D uGround;
vec3 paveGround(vec3 land, vec2 tile, vec2 uv) {
  vec2 bend = (vec2(vnoise(tile * 2.6 + 7.0), vnoise(tile * 2.6 + 51.0)) - 0.5) * 0.1;
  vec4 g = texture2D(uGround, uv + bend / uTiles);
  float px = max(fwidth(tile.x), fwidth(tile.y));
  if (g.r + g.g + g.b <= 0.0) return land;
  float fine = vnoise(tile * 26.0), rough = vnoise(tile * 9.0);
  float near = 1.0 - smoothstep(0.02, 0.075, px);
  // Worn grass around homes.
  land = mix(land, vec3(0.30, 0.225, 0.14) * (0.78 + 0.4 * rough), g.b * 0.72 * smoothstep(0.18, 0.6, g.b + (rough - 0.5) * 0.5));
  // Dirt track: packed earth, two wheel ruts and a grassy middle.
  float d = (1.0 - g.r) * REACH;
  float track = 1.0 - smoothstep(0.13, 0.185, d + (rough - 0.5) * 0.07);
  vec3 earth = vec3(0.40, 0.285, 0.17) * (0.76 + 0.34 * fine + 0.16 * rough);
  float rut = 1.0 - smoothstep(0.012, 0.036, abs(d - 0.078));
  earth *= 1.0 - 0.38 * rut * near;
  earth = mix(earth, land * 0.95, (1.0 - smoothstep(0.012, 0.046, d)) * smoothstep(0.42, 0.62, rough) * 0.75 * near);
  earth = mix(earth, vec3(0.5, 0.46, 0.4), smoothstep(0.93, 0.97, h21(floor(tile * 95.0))) * near * 0.45);
  float verge = 1.0 - smoothstep(0.16, 0.27, d);
  land = mix(land, land * 0.72 + vec3(0.03, 0.02, 0.01), verge * 0.6);
  land = mix(land, earth, track);
  // Paved road: rounded cobbles between kerb stones.
  float s = (1.0 - g.g) * REACH;
  float paved = 1.0 - smoothstep(0.225, 0.24, s + (rough - 0.5) * 0.02);
  if (paved > 0.0) {
    vec2 c = tile * 13.0, cell = floor(c);
    float d1 = 9.0, d2 = 9.0, id = 0.0;
    for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) {
      vec2 o = cell + vec2(float(i), float(j));
      vec2 at = o + 0.5 + (vec2(h21(o), h21(o + 97.0)) - 0.5) * 0.62;
      float e = distance(c, at);
      if (e < d1) { d2 = d1; d1 = e; id = h21(o + 13.0); } else if (e < d2) d2 = e;
    }
    float gap = smoothstep(0.02, 0.2, d2 - d1);
    vec3 cobble = mix(vec3(0.43, 0.42, 0.40), vec3(0.62, 0.59, 0.53), id) * (1.1 - d1 * 0.5);
    cobble = mix(vec3(0.2, 0.17, 0.13), cobble, gap);
    cobble = mix(vec3(0.44, 0.42, 0.38), cobble, near) * (0.86 + 0.28 * rough);
    float kerb = smoothstep(0.178, 0.19, s) * near;
    cobble = mix(cobble, vec3(0.62, 0.6, 0.55) * (0.8 + 0.3 * h21(floor(tile * 8.0))), kerb * 0.8);
    land = mix(land, land * 0.7, (1.0 - smoothstep(0.23, 0.3, s)) * 0.6);
    land = mix(land, cobble, paved);
  }
  return land;
}
`;
