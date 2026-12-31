/**
 * Animals and monsters that move: they wander about their tile, graze, look around, spread their wings.
 * Near the camera they are modelled and jointed; further away the same creature is drawn with its simple shape.
 * The models are made by `beasts*.py` in `Source/art/buildings`.
 * Strictly visual, like the people: the simulation only knows their tile.
 */
import * as THREE from "three";
import { loadFigure } from "./detailedPeople";
import { hash01, hashString } from "./terrain";

const FILES: Record<string, string> = Object.fromEntries(
  Object.entries(import.meta.glob<string>("./models/beasts/*.glb", { query: "?url", import: "default", eager: true })).map(([path, url]) => [path.slice(path.lastIndexOf("/") + 1, -4), url])
);

/** Joints as [height, distance to the front], in the units of the model. */
type Joint = [number, number];
/** How it gets about: on four legs, hopping, upright, hovering, flying in circles, swimming, as a bouncing lump, or as a ship. */
type Plan = "four" | "hop" | "two" | "float" | "fly" | "swim" | "jelly" | "sail";
export interface Build {
  plan: Plan;
  parts: string[];
  /** A part that only some of a group wear, such as antlers; the first of a group always does. */
  crest?: string;
  /** Model units to tiles, and its height in model units. */
  scale: number;
  tall: number;
  /** Front and back legs; for those who stand upright, legs and arms. */
  hip: [front: Joint, back: Joint];
  knee: [front: Joint, back: Joint];
  neck: Joint;
  head: Joint;
  jaw: Joint;
  tail: Joint;
  wing: Joint;
  /** The hand: what it holds stays upright. */
  grip: Joint;
  /** How far neck, head, jaw, wings and arms move in its special moments: grazing, howling, roaring, raising its fists. */
  act: [neck: number, head: number, jaw: number, wings: number, arms: number];
  /** Seconds between two such moments, and how long one lasts. */
  rhythm: [pause: number, lasts: number];
  /** How far a leg swings, and how fast it walks, in tiles a second. */
  swing: number;
  speed: number;
  /** Half its length and half its width on the ground, in model units. */
  foot: [number, number];
  /** Model units above (or in the water below) the ground. */
  lift: number;
  /** How fast loose cloth or flames wave. */
  wave: number;
  /** Below 1 one can see through it. */
  clear: number;
}

const NONE: Joint = [0, 0];
const build = (b: Partial<Build> & Pick<Build, "plan" | "parts" | "scale" | "tall" | "foot">): Build => ({
  hip: [[0.7, 0], [0.7, 0]], knee: [[0.35, 0], [0.35, 0]], neck: [1, 0], head: [1, 0], jaw: [1, 0], tail: NONE, wing: NONE, grip: [0.4, 0.05],
  act: [0, 0, 0, 0, 0], rhythm: [6, 4], swing: 0.4, speed: 0.1, lift: 0, wave: 1, clear: 1, ...b,
});
/** Those who stand upright share the height of hips, knees, shoulders and elbows, more or less. */
const upright = (part: string, scale: number, tall: number, b: Partial<Build>): Build =>
  build({ plan: "two", parts: [part], scale, tall, foot: [0.3, 0.42], swing: 0.42, speed: 0.07, rhythm: [6, 4], act: [0, -0.12, 0, 0, 1.3], ...b });

const CANINE = { hip: [[0.7, 0.23], [0.74, -0.35]], knee: [[0.3, 0.21], [0.35, -0.41]], neck: [0.76, 0.24], head: [0.93, 0.48], jaw: [0.89, 0.57], tail: [0.72, -0.46], act: [-0.62, -0.25, 0.4, 0, 0], foot: [0.42, 0.15] } satisfies Partial<Build>;

export const BUILDS: Record<string, Build> = {
  plains_stag: build({
    plan: "four", parts: ["beast_deer"], crest: "beast_antlers", scale: 0.18, tall: 1.75, foot: [0.38, 0.12],
    hip: [[0.76, 0.25], [0.8, -0.36]], knee: [[0.36, 0.25], [0.385, -0.418]], neck: [0.78, 0.25], head: [1.15, 0.5], jaw: [1.15, 0.5], tail: [0.85, -0.47],
    act: [1.9, -0.6, 0, 0, 0], rhythm: [5, 7],
  }),
  dune_gazelle: build({
    plan: "four", parts: ["beast_gazelle"], scale: 0.15, tall: 1.6, foot: [0.34, 0.1],
    hip: [[0.76, 0.2], [0.8, -0.32]], knee: [[0.36, 0.207], [0.385, -0.37]], neck: [0.78, 0.19], head: [1.14, 0.39], jaw: [1.14, 0.39], tail: [0.84, -0.43],
    act: [1.95, -0.6, 0, 0, 0], rhythm: [4, 6], speed: 0.12,
  }),
  meadow_hare: build({
    plan: "hop", parts: ["beast_hare"], scale: 0.13, tall: 0.86, foot: [0.32, 0.15],
    hip: [[0.3, 0.17], [0.36, -0.2]], knee: [[0.13, 0.17], [0.13, -0.24]], neck: [0.33, 0.16], head: [0.44, 0.27], jaw: [0.44, 0.27], tail: [0.28, -0.34],
    act: [0.75, -0.1, 0, 0, 0], rhythm: [2.5, 4], swing: 0.7, speed: 0.17,
  }),
  forest_boar: build({
    plan: "four", parts: ["beast_boar"], scale: 0.17, tall: 0.95, foot: [0.42, 0.18],
    hip: [[0.58, 0.22], [0.6, -0.32]], knee: [[0.26, 0.225], [0.28, -0.36]], neck: [0.62, 0.3], head: [0.57, 0.48], jaw: [0.47, 0.58], tail: [0.66, -0.5],
    act: [0.62, 0.12, 0.12, 0, 0], rhythm: [4, 5], speed: 0.09,
  }),
  timber_wolf: build({ plan: "four", parts: ["beast_wolf"], scale: 0.16, tall: 1.15, ...CANINE, rhythm: [7, 3.5], speed: 0.13 } as Parameters<typeof build>[0]),
  crag_lynx: build({
    plan: "four", parts: ["beast_lynx"], scale: 0.15, tall: 1.05, foot: [0.36, 0.13],
    hip: [[0.65, 0.21], [0.72, -0.31]], knee: [[0.33, 0.195], [0.35, -0.37]], neck: [0.67, 0.19], head: [0.8, 0.35], jaw: [0.78, 0.42], tail: [0.71, -0.43],
    act: [0.3, -0.35, 0.45, 0, 0], rhythm: [7, 2.5], speed: 0.1,
  }),
  river_sturgeon: build({ plan: "swim", parts: ["beast_sturgeon"], scale: 0.2, tall: 0.15, foot: [0.4, 0.09], tail: [0.035, 0.42], rhythm: [2, 2], speed: 0.13, lift: -0.075 }),
  // What soldiers ride and sail in; these follow their rider or their captain.
  war_horse: build({
    plan: "four", parts: ["beast_horse"], scale: 0.21, tall: 1.35, foot: [0.42, 0.14],
    hip: [[0.7, 0.22], [0.76, -0.35]], knee: [[0.36, 0.227], [0.385, -0.4]], neck: [0.78, 0.26], head: [1.15, 0.5], jaw: [1.15, 0.5], tail: [0.86, -0.46],
    act: [0.3, -0.2, 0, 0, 0], rhythm: [4, 3], swing: 0.5, speed: 0.16,
  }),
  war_ship: build({ plan: "sail", parts: ["beast_warship"], scale: 1.05, tall: 0.72, foot: [0.47, 0.15], rhythm: [4, 3], speed: 0.1 }),
  aether_slime: build({ plan: "jelly", parts: ["beast_slime"], scale: 0.3, tall: 0.75, foot: [0.46, 0.45], hip: [[0.5, 0], [0.5, 0]], swing: 0.45, speed: 0.1, rhythm: [3, 2], clear: 0.74 }),
  thornback_direwolf: build({ plan: "four", parts: ["beast_direwolf"], scale: 0.27, tall: 1.2, ...CANINE, rhythm: [6, 3.5], speed: 0.13 } as Parameters<typeof build>[0]),
  cinder_elemental: upright("beast_cinder", 0.4, 1.5, { hip: [[0.44, 0], [0.92, 0]], knee: [[0.23, 0], [0.63, 0]], head: [1.02, 0.02], neck: [1.02, 0.02], wave: 3.2, speed: 0.09 }),
  runestone_construct: upright("beast_construct", 0.5, 1.22, { hip: [[0.43, 0], [0.95, 0]], knee: [[0.235, 0], [0.67, 0]], head: [1.02, 0.03], neck: [1.02, 0.03], speed: 0.06, act: [0, 0, 0, 0, 1.6] }),
  ruin_wraith: upright("beast_wraith", 0.45, 1.3, { plan: "float", hip: [[0.7, 0], [0.92, 0]], knee: [[0.35, 0], [0.7, 0]], head: [0.98, 0], neck: [0.98, 0], foot: [0.24, 0.26], act: [0, 0.18, 0, 0, 1.45], speed: 0.09, wave: 1.1, lift: 0.08 }),
  gale_wyvern: build({
    plan: "fly", parts: ["beast_wyvern"], scale: 0.3, tall: 1.55, foot: [0.42, 0.3],
    hip: [[0.76, -0.23], [0.76, -0.23]], knee: [[0.36, -0.26], [0.36, -0.26]], neck: [0.78, 0.38], head: [1.24, 0.73], jaw: [1.235, 0.77], tail: [0.67, -0.52], wing: [0.86, 0.15],
    act: [-0.2, -0.05, 0.42, 1, 0], rhythm: [6, 2.5], speed: 0.24, lift: 1.7,
  }),
  ember_drake: build({
    plan: "four", parts: ["beast_drake"], scale: 0.35, tall: 1.5, foot: [0.42, 0.24],
    hip: [[0.72, 0.23], [0.76, -0.39]], knee: [[0.36, 0.18], [0.36, -0.42]], neck: [0.78, 0.38], head: [1.24, 0.73], jaw: [1.235, 0.77], tail: [0.67, -0.52], wing: [0.86, 0.15],
    act: [-0.3, -0.12, 0.42, 1, 0], rhythm: [6, 3.4], swing: 0.34, speed: 0.13,
  }),
  ancient_ley_guardian: upright("beast_guardian", 0.6, 1.55, { hip: [[0.43, 0], [0.95, 0]], knee: [[0.235, 0], [0.67, 0]], head: [1.02, 0.03], neck: [1.02, 0.03], speed: 0.05, act: [0, 0, 0, 0, 1.7] }),
  // The five guardians of the labyrinth, floor by floor.
  sylvan_briarwarden: upright("beast_briarwarden", 0.5, 1.8, { hip: [[0.48, 0], [0.93, 0]], knee: [[0.24, 0], [0.69, 0]], head: [1.1, 0.02], neck: [1.1, 0.02], speed: 0.05, act: [0, -0.1, 0, 0, 1.2] }),
  abyssal_stoneback: build({
    plan: "four", parts: ["beast_stoneback"], scale: 0.42, tall: 1.45, foot: [0.62, 0.5],
    hip: [[0.52, 0.38], [0.52, -0.42]], knee: [[0.25, 0.4], [0.25, -0.43]], neck: [0.46, 0.5], head: [0.54, 0.78], jaw: [0.47, 0.84], tail: [0.4, -0.58],
    act: [-0.22, -0.2, 0.42, 0, 0], rhythm: [6, 3.5], swing: 0.3, speed: 0.045,
  }),
  archon_of_ash: upright("beast_archon", 0.56, 1.5, { plan: "float", hip: [[0.6, 0], [0.94, 0]], knee: [[0.35, 0], [0.7, 0]], head: [1.02, 0], neck: [1.02, 0], grip: [0.45, 0.055], foot: [0.3, 0.32], act: [0, -0.08, 0, 0, 0.9], wave: 1.2, lift: 0.03 }),
  riftweaver_tempest: upright("beast_tempest", 0.58, 1.55, { plan: "float", hip: [[0.6, 0], [0.95, 0]], knee: [[0.35, 0], [0.7, 0]], head: [1.05, 0], neck: [1.05, 0], grip: [0.4, 0.08], foot: [0.2, 0.22], act: [0, -0.15, 0, 0, 1.5], wave: 2.2, speed: 0.1, lift: 0.14 }),
  crowned_aether_sovereign: upright("beast_sovereign", 0.58, 1.6, { plan: "float", hip: [[0.6, 0], [0.97, 0]], knee: [[0.35, 0], [0.76, 0]], head: [1.08, 0], neck: [1.08, 0], wing: [0.95, 0.2], grip: [0.5, 0.065], foot: [0.32, 0.34], act: [0, -0.06, 0, 0.6, 0.6], speed: 0.06, lift: 0.1 }),
};
/** Which guardian waits on each floor of the labyrinth. */
export const FLOOR_GUARDIANS = ["sylvan_briarwarden", "abyssal_stoneback", "archon_of_ash", "riftweaver_tempest", "crowned_aether_sovereign"];
export const creatureModel = (part: string): string | undefined => FILES[part];

/** matrix 16, tint 3, pose 5, cloth 3 */
const STRIDE = 27;
const BAKED_LIGHT = 1.3;
/** Creatures are larger than people, so they are worth modelling a little further away. */
const NEAR = 14;

function creatureMaterial(b: Build, uniforms: { uTime: { value: number }; uMarker: { value: number } }, map: THREE.Texture): THREE.MeshLambertMaterial {
  const mat = new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide, map });
  mat.color.setScalar(BAKED_LIGHT);
  if (b.clear < 1) Object.assign(mat, { transparent: true, opacity: b.clear, side: THREE.FrontSide });
  const f3 = (n: number) => n.toFixed(3);
  const arms = b.plan === "two" || b.plan === "float";
  // Where in the stride each limb is: front left, front right, back left, back right.
  const [fl, fr, bl, br] = b.plan === "hop" ? [0.3, 0, 3.5, 3.3] : arms ? [0, 3.142, 3.142, 0] : [1.571, 4.712, 0, 3.142];
  const v2 = ([y, z]: Joint) => `vec2(${y.toFixed(4)}, ${z.toFixed(4)})`;
  // One program per build: the joints are written into it.
  mat.customProgramCacheKey = () => `creature:${JSON.stringify(b)}`;
  mat.onBeforeCompile = (shader) => {
    shader.uniforms.uTime = uniforms.uTime;
    shader.uniforms.uMarker = uniforms.uMarker;
    shader.vertexShader = shader.vertexShader
      .replace(
        "#include <common>",
        `#include <common>
        // aPart: own colour or glow, joint, how firmly it follows that joint. aPose: phase, stride 0..1, act 0..1, gait angle
        attribute vec3 aPart, aCloth; attribute vec4 aPose; attribute float aLook;
        uniform float uTime, uMarker;
        varying float vGlow;
        mat2 turnBy(float a) { float c = cos(a), s = sin(a); return mat2(c, s, -s, c); }
        // Positive tips whatever is above the joint forward, and whatever hangs below it back.
        void tip(inout vec3 p, inout vec3 n, vec2 at, float a) { mat2 m = turnBy(a); p.yz = m * (p.yz - at) + at; n.yz = m * n.yz; }
        // Wing beats of those who fly never stop.
        float beat() { return sin(uTime * ${b.plan === "fly" ? "5.0" : "6.5"} + ${b.plan === "fly" ? "aPose.x * 19.0" : "0.0"}); }
        void yaw(inout vec3 p, inout vec3 n, float z, float a) { mat2 m = turnBy(a); p.xz = m * (p.xz - vec2(0.0, z)) + vec2(0.0, z); n.xz = m * n.xz; }`
      )
      .replace(
        "#include <beginnormal_vertex>",
        `vec3 objectNormal = normal, bent = position;
        int joint = int(aPart.y + 0.5);
        float firm = aPart.z, clock = uTime + aPose.x * 19.0, act = aPose.z;
        vGlow = aPart.x > 3.5 ? 1.0 + 0.35 * sin(clock * 2.3 + position.z * 4.0) + act * 0.9 : 0.0;
        if (joint >= 1 && joint <= 4) {
          bool front = joint < 3;
          float at = aPose.w + (joint == 1 ? ${f3(fl)} : joint == 2 ? ${f3(fr)} : joint == 3 ? ${f3(bl)} : ${f3(br)});
          float lifted = max(0.0, cos(at)) * aPose.y;
          vec2 knee = front ? ${v2(b.knee[0])} : ${v2(b.knee[1])};
          // What is held in a hand follows the forearm, wherever it is.
          bool held = firm > 1.5;
          float below = held ? 1.0 : smoothstep(knee.x + 0.05, knee.x - 0.05, position.y);
          firm = min(firm, 1.0);
          float fold = (front ? 1.0 : -0.75) * lifted, swing = -sin(at) * ${f3(b.swing)} * aPose.y - lifted * (front ? 0.22 : -0.12);
          ${arms ? `if (!front) {
            float strain = act * (0.9 + 0.1 * sin(uTime * 5.0 + float(joint)));
            fold = -0.22 - 0.2 * aPose.y - strain * 0.55;
            swing = ${b.plan === "float" ? "0.12 * aPose.y" : `-sin(at) * ${f3(b.swing * 0.7)} * aPose.y`} + sin(clock * 1.3 + float(joint)) * 0.05 - strain * ${f3(b.act[4])};
          }` : ""}
          ${b.plan === "fly" ? "fold = 0.75; swing = 0.8 + sin(clock * 1.7) * 0.06;" : ""}
          if (held) tip(bent, objectNormal, ${v2(b.grip)}, -(fold + swing) * 0.85);
          if (below > 0.0) tip(bent, objectNormal, knee, fold * below);
          tip(bent, objectNormal, front ? ${v2(b.hip[0])} : ${v2(b.hip[1])}, swing * firm);
        } else if (joint == 5) {
          yaw(bent, objectNormal, ${b.tail[1].toFixed(4)}, ${b.plan === "swim" ? "sin(clock * 5.0 + position.z * 3.5) * (0.16 + 0.16 * aPose.y) * firm" : "(sin(clock * 1.3) * 0.32 + sin(clock * 2.9) * 0.1) * firm"});
          tip(bent, objectNormal, ${v2(b.tail)}, ${b.plan === "swim" ? "0.0" : "(sin(clock * 0.9) * 0.06 - act * 0.1) * firm"});
        } else if (joint == 7 || joint == 8) {
          float side = joint == 7 ? 1.0 : -1.0;
          float power = ${b.plan === "fly" ? "1.0" : `act * ${f3(b.act[3])}`};
          float flap = (sin(clock * 1.2) * 0.05 + power * (0.2 + 0.42 * beat())) * side * firm;
          // The outer half lags behind.
          flap += power * 0.3 * sin(uTime * ${b.plan === "fly" ? "5.0 + aPose.x * 19.0" : "6.5"} - 1.0) * side * smoothstep(0.4, 1.3, abs(position.x));
          vec2 at = vec2(${b.wing[1].toFixed(4)} * side, ${b.wing[0].toFixed(4)});
          mat2 m = turnBy(flap); bent.xy = m * (bent.xy - at) + at; objectNormal.xy = m * objectNormal.xy;
        } else if (joint == 0) {
          ${b.plan === "sail" ? "" : "bent.x *= 1.0 + sin(clock * 1.9) * 0.012;"}
        } else if (joint == 11) {
          mat2 m = turnBy(clock * 0.55); bent.xz = m * bent.xz; objectNormal.xz = m * objectNormal.xz;
          bent.y += sin(clock * 1.6 + position.x * 9.0) * 0.025;
        } else if (joint == 12) {
          float w = clock * ${f3(b.wave)};
          bent.x += sin(w * 2.1 + position.y * 7.0) * 0.045 * firm;
          bent.z += (cos(w * 1.7 + position.y * 6.0) * 0.035 - aPose.y * 0.12) * firm;
        }
        if (joint == 6 || joint == 9 || joint == 10) {
          float hold = joint == 6 ? firm : 1.0;
          if (joint == 10) tip(bent, objectNormal, ${v2(b.jaw)}, act * ${b.act[2].toFixed(3)} + 0.03 + 0.03 * sin(clock * 1.9));
          if (joint > 6) {
            float nibble = ${b.act[3] > 0 ? "0.0" : b.act[0] > 0.5 ? "sin(uTime * 7.0 + aPose.x * 40.0) * 0.05" : "0.0"};
            tip(bent, objectNormal, ${v2(b.head)}, act * (${b.act[1].toFixed(3)} + nibble) + sin(clock * 0.8) * 0.05 * (1.0 - act));
            yaw(bent, objectNormal, ${b.head[1].toFixed(4)}, aLook * 0.55);
          }
          yaw(bent, objectNormal, ${b.neck[1].toFixed(4)}, aLook * 0.45 * hold);
          tip(bent, objectNormal, ${v2(b.neck)}, (act * ${b.act[0].toFixed(3)} + sin(aPose.w * 2.0) * 0.05 * aPose.y + sin(clock * 1.1) * 0.02) * hold);
        }`
      )
      // Saddle cloths and sails show the colours of their realm.
      .replace("#include <color_vertex>", "#include <color_vertex>\nif (int(aPart.x + 0.5) == 1) vColor.rgb = color.rgb * aCloth;")
      .replace(
        "#include <begin_vertex>",
        `vec3 transformed = bent;
        ${b.plan === "jelly"
          ? `float air = abs(sin(aPose.w)) * aPose.y;
        float squash = sin(clock * 2.4) * 0.05 + (air - 0.45 * aPose.y) * 0.32 - act * 0.14 * (1.0 + sin(uTime * 6.0));
        transformed.y *= 1.0 + squash; transformed.xz *= 1.0 - squash * 0.5; transformed.y += air * 0.2;`
          : b.plan === "hop"
            ? "transformed.y += max(0.0, sin(aPose.w + 0.6)) * 0.2 * aPose.y;"
            : b.plan === "float"
              ? "transformed.y += sin(clock * 1.5) * 0.035 + 0.035;"
              : b.plan === "sail"
                ? "transformed.y += sin(clock * 1.3) * 0.006 + transformed.x * sin(clock * 0.9) * 0.035;"
              : b.plan === "fly"
                ? "transformed.y -= beat() * 0.07;"
                : b.plan === "swim"
                  ? "transformed.y += act * 0.05 + sin(clock * 1.4) * 0.012;"
                  : "transformed.y += abs(sin(aPose.w)) * 0.018 * aPose.y;"}
        transformed *= uMarker;`
      );
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\nvarying float vGlow;")
      .replace("#include <emissivemap_fragment>", "#include <emissivemap_fragment>\ntotalEmissiveRadiance += diffuseColor.rgb * vGlow * 0.85;");
  };
  return mat;
}

/** Many copies of one shape, each with its own place, tint and pose, sent to the GPU in one piece. */
class Flock {
  private mesh!: THREE.InstancedMesh;
  private data!: THREE.InstancedInterleavedBuffer;
  private n = 0;

  constructor(private readonly parent: THREE.Object3D, private readonly geometry: THREE.BufferGeometry, readonly material: THREE.Material) {
    this.allocate(16);
  }

  private allocate(capacity: number): void {
    const old = this.mesh as THREE.InstancedMesh | undefined;
    const data = new THREE.InstancedInterleavedBuffer(new Float32Array(capacity * STRIDE), STRIDE);
    data.setUsage(THREE.DynamicDrawUsage);
    if (old) data.array.set(this.data.array.subarray(0, this.n * STRIDE));
    const view = (size: number, offset: number) => new THREE.InterleavedBufferAttribute(data, size, offset);
    this.geometry.dispose();
    this.geometry.setAttribute("aPose", view(4, 19));
    this.geometry.setAttribute("aLook", view(1, 23));
    this.geometry.setAttribute("aCloth", view(3, 24));
    // The shared material of simple shapes can cut them off at a height; 0 leaves them whole.
    this.geometry.setAttribute("aCut", new THREE.InstancedBufferAttribute(new Float32Array(capacity), 1));
    const mesh = new THREE.InstancedMesh(this.geometry, this.material, 1);
    mesh.instanceMatrix = view(16, 0) as unknown as THREE.InstancedBufferAttribute;
    mesh.instanceColor = view(3, 16) as unknown as THREE.InstancedBufferAttribute;
    mesh.frustumCulled = false;
    if (this.material.transparent) mesh.renderOrder = 2;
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

  add(matrix: THREE.Matrix4, tint: THREE.Color, c: Creature): void {
    if (this.n >= this.data.count) this.allocate(this.n * 2);
    const o = this.n * STRIDE;
    const a = this.data.array as Float32Array;
    this.n += 1;
    matrix.toArray(a, o);
    tint.toArray(a, o + 16);
    a[o + 19] = c.phase;
    a[o + 20] = c.stride;
    a[o + 21] = c.act;
    a[o + 22] = c.gait;
    a[o + 23] = c.look;
    c.dye.toArray(a, o + 24);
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

export interface CreatureSpec {
  id: string;
  /** A key of BUILDS. */
  kind: string;
  tx: number;
  ty: number;
  size: number;
  /** Colour of the simple shape. */
  color: string;
  crest: boolean;
  /** How far it wanders about its spot, in tiles. */
  roam: number;
  /** The colours of its realm, on saddle cloth or sail. */
  cloth?: string;
  /** Who rides or steers it: it goes wherever they go. */
  follows?: string;
  /** How far ahead of them its middle is. */
  ahead?: number;
}

export interface Creature extends CreatureSpec {
  x: number;
  y: number;
  goalX: number;
  goalY: number;
  turn: number;
  phase: number;
  stride: number;
  gait: number;
  act: number;
  look: number;
  /** Seconds left of what it is doing now. */
  timer: number;
  acting: boolean;
  moments: number;
  tint: THREE.Color;
  coat: THREE.Color;
  dye: THREE.Color;
}

export function newCreature(s: CreatureSpec): Creature {
  const seed = hashString(s.id);
  const shade = 0.9 + hash01(seed, 5) * 0.18;
  return {
    ...s, x: s.tx, y: s.ty, goalX: s.tx, goalY: s.ty, turn: hash01(seed, 3) * 6.283, phase: hash01(seed, 8), stride: 0, gait: 0, act: 0, look: 0,
    timer: 0.5 + hash01(seed, 7) * 5, acting: hash01(seed, 9) < 0.4, moments: 0,
    tint: new THREE.Color(shade, shade * (0.96 + hash01(seed, 6) * 0.06), shade * (0.92 + hash01(seed, 4) * 0.1)), coat: new THREE.Color(s.color), dye: new THREE.Color(s.cloth ?? "#FFFFFF"),
  };
}

/** Moves one creature on by `dt` seconds: standing, then grazing or roaring, then a few steps, and again. */
export function stepCreature(c: Creature, dt: number): void {
  const b = BUILDS[c.kind];
  const seed = hashString(c.id);
  if (b.plan === "fly") {
    // Round and round above its spot; `goal` is the middle of the circle.
    const reach = Math.max(0.2, c.roam);
    const drift = Math.min(1, dt * 0.8);
    c.goalX += (c.tx - c.goalX) * drift;
    c.goalY += (c.ty - c.goalY) * drift;
    c.turn = (c.turn + (b.speed / reach) * dt) % (Math.PI * 2);
    c.x = c.goalX - Math.cos(c.turn) * reach;
    c.y = c.goalY + Math.sin(c.turn) * reach;
    c.timer -= dt;
    if (c.timer <= 0) {
      c.moments += 1;
      c.acting = !c.acting;
      c.timer = b.rhythm[c.acting ? 1 : 0] * (0.7 + 0.6 * hash01(seed, c.moments, 24));
    }
    c.act += ((c.acting ? 1 : 0) - c.act) * Math.min(1, dt * 2.6);
    return;
  }
  const dx = c.goalX - c.x;
  const dy = c.goalY - c.y;
  const left = Math.hypot(dx, dy);
  let gone = 0;
  let heading = c.turn;
  const walking = left > 0.01;
  if (walking) {
    heading = Math.atan2(dx, dy);
    // Turn first, then go where the head points.
    const ahead = Math.max(0, Math.cos(heading - c.turn));
    if (c.act < 0.15) gone = Math.min(left, b.speed * ahead * ahead * dt);
    c.x += (dx / left) * gone;
    c.y += (dy / left) * gone;
  } else {
    c.timer -= dt;
    if (c.timer <= 0) {
      c.moments += 1;
      const luck = hash01(seed, c.moments, 24);
      if (!c.acting && luck < 0.6) {
        c.acting = true;
        c.timer = b.rhythm[1] * (0.7 + luck);
      } else {
        c.acting = false;
        c.timer = b.rhythm[0] * (0.5 + luck);
        const a = hash01(seed, c.moments, 21) * 6.283;
        const r = c.roam * (0.35 + 0.65 * hash01(seed, c.moments, 22));
        c.goalX = c.tx + Math.cos(a) * r;
        c.goalY = c.ty + Math.sin(a) * r;
      }
    }
  }
  const want = Math.atan2(Math.sin(heading - c.turn), Math.cos(heading - c.turn));
  const turned = c.act < 0.3 ? Math.sign(want) * Math.min(Math.abs(want), 1.5 * dt) : 0;
  c.turn += turned;
  const busy = gone > 0 || Math.abs(turned) > 0.0005;
  c.stride += ((busy ? 1 : 0) - c.stride) * Math.min(1, dt * 6);
  // The legs move with the ground, so the feet do not slide.
  c.gait = (c.gait + ((gone + Math.abs(turned) * 0.05) / (b.scale * c.size)) * (Math.PI / (2 * b.hip[0][0] * b.swing))) % (Math.PI * 2);
  c.act += ((c.acting && !walking ? 1 : 0) - c.act) * Math.min(1, dt * 2.6);
  const glance = c.acting || walking ? 0 : (hash01(seed, c.moments, 25) - 0.5) * 2 * (c.timer > 1 ? 1 : 0);
  c.look += (glance - c.look) * Math.min(1, dt * 2);
}

/** A horse under its rider, or a ship under its captain. */
export function followLeader(c: Creature, p: { x: number; y: number; turn: number; stride: number }): void {
  const b = BUILDS[c.kind];
  const x = p.x + Math.sin(p.turn) * (c.ahead ?? 0);
  const y = p.y + Math.cos(p.turn) * (c.ahead ?? 0);
  const gone = Math.min(0.2, Math.hypot(x - c.x, y - c.y));
  c.gait = (c.gait + (gone / (b.scale * c.size)) * (Math.PI / (2 * b.hip[0][0] * b.swing))) % (Math.PI * 2);
  [c.x, c.y, c.turn, c.stride, c.act] = [x, y, p.turn, p.stride, 0];
}

/** All moving creatures of the map. */
export class Herd {
  private readonly group = new THREE.Group();
  private readonly fine = new Map<string, Flock | null>();
  private readonly plain = new Map<string, Flock>();
  private readonly shadowMaterial = new THREE.MeshBasicMaterial({ color: "#000000", transparent: true, opacity: 0.27, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
  private readonly shadowGeometry = new THREE.CircleGeometry(1, 16).rotateX(-Math.PI / 2);
  private shadows: THREE.InstancedMesh;
  private readonly groups = new Map<string, Creature[]>();
  private detailed = true;
  private gone = false;
  /** Finds whoever a creature follows. */
  leader: (id: string) => { x: number; y: number; turn: number; stride: number } | null = () => null;
  private readonly sphere = new THREE.Sphere(new THREE.Vector3(), 0.9);
  private readonly m = new THREE.Matrix4();
  private readonly f = new THREE.Vector3();
  private readonly r = new THREE.Vector3();
  private readonly u = new THREE.Vector3();
  /** How the ground lies under a creature, for its shadow. */
  private readonly along = new THREE.Vector3();
  private readonly across = new THREE.Vector3();
  private readonly over = new THREE.Vector3();

  /** `simple` names the far shape of a kind and its size; `shapes` makes them, looking to +z. */
  constructor(
    parent: THREE.Object3D,
    private readonly uniforms: { uTime: { value: number }; uMarker: { value: number } },
    private readonly simple: Record<string, { shape: string; scale: number }>,
    private readonly shapes: Record<string, () => THREE.BufferGeometry>,
    private readonly simpleMaterial: THREE.Material,
    private readonly onReady: () => void
  ) {
    parent.add(this.group);
    this.shadows = this.makeShadows(32);
  }

  private makeShadows(capacity: number): THREE.InstancedMesh {
    const m = new THREE.InstancedMesh(this.shadowGeometry, this.shadowMaterial, capacity);
    m.frustumCulled = false;
    m.renderOrder = 1;
    this.group.add(m);
    return m;
  }

  setDetailed(on: boolean): void {
    this.detailed = on;
  }

  private modelled(part: string, b: Build): Flock | null {
    const known = this.fine.get(part);
    if (known !== undefined) return known;
    this.fine.set(part, null);
    const url = FILES[part];
    if (url) {
      loadFigure(url)
        .then(({ geometry, map }) => {
          if (this.gone) {
            geometry.dispose();
            map.dispose();
            return;
          }
          this.fine.set(part, new Flock(this.group, geometry, creatureMaterial(b, this.uniforms, map)));
          this.onReady();
        })
        .catch((e: unknown) => console.warn("A detailed creature could not be read; the simple one stays.", e));
    }
    return null;
  }

  set(group: string, specs: CreatureSpec[], animate: boolean): void {
    const before = new Map((this.groups.get(group) ?? []).map((c) => [c.id, c]));
    this.groups.set(
      group,
      specs.map((s) => {
        const old = before.get(s.id);
        if (!old || !animate || Math.hypot(old.x - s.tx, old.y - s.ty) > 6) return newCreature(s);
        const moved = old.tx !== s.tx || old.ty !== s.ty;
        Object.assign(old, s);
        old.coat.set(s.color);
        old.dye.set(s.cloth ?? "#FFFFFF");
        if (moved) {
          old.goalX = s.tx;
          old.goalY = s.ty;
          old.acting = false;
        }
        return old;
      })
    );
  }

  update(dt: number, frustum: THREE.Frustum, place: (tx: number, ty: number, afloat: boolean) => [number, number, number], eye: THREE.Vector3): void {
    let total = 0;
    for (const list of this.groups.values()) total += list.length;
    if (total > this.shadows.instanceMatrix.count) {
      this.group.remove(this.shadows);
      this.shadows.dispose();
      this.shadows = this.makeShadows(Math.ceil(total * 1.4));
    }
    for (const f of this.fine.values()) f?.begin();
    for (const f of this.plain.values()) f.begin();
    const marker = this.uniforms.uMarker.value;
    const { m, f, r, u } = this;
    let n = 0;
    for (const list of this.groups.values()) {
      for (const c of list) {
        const leader = c.follows ? this.leader(c.follows) : null;
        if (leader) followLeader(c, leader);
        else if (dt > 0) stepCreature(c, dt);
        const b = BUILDS[c.kind];
        const [x, ground, z] = place(c.x, c.y, false);
        const y = ground + b.lift * b.scale * c.size;
        this.sphere.center.set(x, y + 0.25, z);
        if (!frustum.intersectsSphere(this.sphere)) continue;
        // Lie along the slope: measure the ground under front, back and both sides.
        const s = b.scale * c.size;
        const sin = Math.sin(c.turn);
        const cos = Math.cos(c.turn);
        const long = b.foot[0] * s;
        const broad = b.foot[1] * s;
        const slope = (dx: number, dy: number) => (place(c.x + dx, c.y + dy, false)[1] - place(c.x - dx, c.y - dy, false)[1]) / 2;
        f.set(sin * long, THREE.MathUtils.clamp(slope(sin * long, cos * long), -long * 0.7, long * 0.7), cos * long).normalize();
        r.set(cos * broad, THREE.MathUtils.clamp(slope(cos * broad, -sin * broad), -broad * 0.6, broad * 0.6), -sin * broad);
        u.crossVectors(f, r).normalize();
        r.crossVectors(u, f);
        this.along.copy(f);
        this.across.copy(r);
        this.over.copy(u);
        if (b.plan !== "four" && b.plan !== "hop") {
          // Who stands upright, floats or flies does not lie on the slope; who flies leans into the turn.
          f.set(sin, 0, cos);
          u.set(b.plan === "fly" ? cos * 0.3 : 0, 1, b.plan === "fly" ? -sin * 0.3 : 0).normalize();
          r.crossVectors(u, f).normalize();
          u.crossVectors(f, r);
        }
        const near = this.detailed && eye.distanceToSquared(this.sphere.center) < NEAR * NEAR * (b.plan === "sail" ? 3 : 1);
        let ready = near;
        const parts = b.crest && c.crest ? [...b.parts, b.crest] : b.parts;
        if (near) for (const p of parts) if (!this.modelled(p, b)) ready = false;
        const size = ready ? s : this.simple[c.kind].scale * c.size;
        m.makeBasis(r, u, f).setPosition(x, y, z);
        const e = m.elements;
        for (let i = 0; i < 11; i += 1) e[i] *= size;
        if (ready) for (const p of parts) this.modelled(p, b)!.add(m, c.tint, c);
        else {
          const { shape } = this.simple[c.kind];
          let far = this.plain.get(shape);
          if (!far) {
            far = new Flock(this.group, this.shapes[shape](), this.simpleMaterial);
            far.begin();
            this.plain.set(shape, far);
          }
          far.add(m, c.coat, c);
        }
        if (b.plan === "swim" || b.plan === "sail") continue;
        const w = (b.foot[1] * 1.5 * s) * marker;
        const l = (b.foot[0] * 1.45 * s) * marker;
        m.makeBasis(this.across.multiplyScalar(w), this.over, this.along.multiplyScalar(l)).setPosition(x, ground + 0.008, z);
        this.shadows.setMatrixAt(n, m);
        n += 1;
      }
    }
    for (const g of this.fine.values()) g?.end();
    for (const g of this.plain.values()) g.end();
    this.shadows.count = n;
    this.shadows.instanceMatrix.needsUpdate = true;
  }

  dispose(): void {
    this.gone = true;
    for (const g of this.plain.values()) g.dispose();
    for (const g of this.fine.values()) {
      g?.dispose();
      (g?.material as THREE.MeshLambertMaterial | undefined)?.map?.dispose();
      g?.material.dispose();
    }
    this.shadows.dispose();
    this.shadowGeometry.dispose();
    this.shadowMaterial.dispose();
  }
}
