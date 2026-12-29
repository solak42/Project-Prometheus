/**
 * three.js renderer for the 3D world map. Imperative class so React re-renders never touch the GPU loop.
 * 100% offline and strictly visual: it only reads the data it is handed.
 */
import * as THREE from "three";
import { MapControls } from "three/examples/jsm/controls/MapControls.js";
import type {
  ArmyView,
  BuildingData,
  CaravanData,
  CompactMarker,
  LabyrinthMarker,
  MapLayer,
  MonsterMarker,
  PartyMarker,
  SettlementData,
  SpeciesConfig,
  TileData,
  TowerShot,
  UnclaimedEstateMarker,
  WildlifeMarker,
} from "../types/simulation";
import { SETTLEMENT_TIER_COLORS } from "../utils/mapColors";
import { buildingGeometry, siteGeometry, BUILDING_MODELS, WALL_ARMS } from "./buildingModels";
import { isLandscapeLayer, terrainColor } from "./colors";
import { paintOverlay, type OverlayInput } from "./overlay";
import { box, cone, merge, paint, pyramid, tube } from "./primitives";
import {
  buildHeightField,
  hash01,
  hashString,
  pickTile,
  scatterTrees,
  settlementHouses,
  surfaceHeight,
  type HeightField,
  type ScatterItem,
} from "./terrain";

export interface MarkerInput {
  layer: MapLayer;
  markers: CompactMarker[];
  speciesMap: Record<string, SpeciesConfig>;
  selectedCitizenId: string | null;
  showCitizens: boolean;
  showInfra: boolean;
  wildlife: WildlifeMarker[];
  monsters: MonsterMarker[];
  parties: PartyMarker[];
  caravans: CaravanData[];
  estates: UnclaimedEstateMarker[];
  labyrinth: LabyrinthMarker | null;
}

export type PickResult =
  | { kind: "settlement"; id: string }
  | { kind: "citizen"; id: string; x: number; y: number }
  | { kind: "army"; id: string; x: number; y: number }
  | { kind: "tile"; x: number; y: number };

/** What the player is about to place. The ghost follows the pointer; highlighted tiles are legal spots. */
export interface BuildTool {
  /** Null when only a place is being chosen. */
  model: string | null;
  highlight: Array<[number, number]>;
  /** A wall being drawn: x, y and whether that tile can hold it. */
  line?: Array<[number, number, boolean]>;
  canPlace: (x: number, y: number) => boolean;
}

export interface SceneCallbacks {
  onPick: (hit: PickResult, keepTool: boolean) => void;
  /** Right click without dragging. */
  onRightClick: (hit: PickResult | null) => void;
  onHover: (tile: { x: number; y: number } | null) => void;
  /** Zoom relative to the fitted view (1 = whole map) and compass bearing in degrees. */
  onView: (zoom: number, bearingDeg: number) => void;
  onFps: (fps: number) => void;
}

const WALL_TYPES = new Set(["palisade", "stone_wall", "gate"]);
/** The largest city reaches 11 tiles out for walls, which is under 400 tiles. */
const MAX_SPOTS = 512;
const MAX_LINE = 64;
const DEFAULT_TILT = 0.86; // radians from vertical
const MAX_TILT = 1.33;

const treeGeometry = () =>
  merge([
    tube(0.03, 0.04, 0.16, 4, 0, -0.04, 0, "#5B4330"),
    cone(0.19, 0.34, 6, 0, 0.1, 0, "#2F6136"),
    cone(0.14, 0.3, 6, 0, 0.28, 0, "#3D7842"),
  ]);
const wallGeometry = () => box(0.25, 0.24, 0.2, 0, -0.08, 0, "#FFFFFF");
const roofGeometry = () => {
  const shape = new THREE.Shape([new THREE.Vector2(-0.13, 0), new THREE.Vector2(0.13, 0), new THREE.Vector2(0, 0.14)]);
  return paint(
    new THREE.ExtrudeGeometry(shape, { depth: 0.29, bevelEnabled: false }).translate(0, 0, -0.145).rotateY(Math.PI / 2).translate(0, 0.155, 0),
    "#FFFFFF"
  );
};
const tentGeometry = () => cone(0.17, 0.26, 5, 0, -0.02, 0, "#FFFFFF");
const pawnGeometry = () =>
  merge([cone(0.1, 0.27, 7, 0, 0, 0, "#FFFFFF"), paint(new THREE.IcosahedronGeometry(0.062, 1).translate(0, 0.28, 0), "#FFF4E4")]);
const soldierGeometry = () =>
  merge([
    cone(0.085, 0.25, 7, 0, 0, 0, "#FFFFFF"),
    paint(new THREE.IcosahedronGeometry(0.055, 1).translate(0, 0.26, 0), "#C9CDD3"),
    box(0.014, 0.4, 0.014, 0.1, 0, 0, "#5B4330"),
    cone(0.022, 0.06, 4, 0.1, 0.4, 0, "#E8ECF0"),
    box(0.02, 0.12, 0.1, -0.09, 0.07, 0, "#D9B25A"),
  ]);
const bannerGeometry = () => merge([box(0.025, 0.78, 0.025, 0, 0, 0, "#4A3322"), box(0.3, 0.2, 0.02, 0.16, 0.56, 0, "#FFFFFF")]);
const gemGeometry = () => paint(new THREE.OctahedronGeometry(0.17).scale(1, 1.35, 1).translate(0, 0.32, 0), "#FFFFFF");
const beastGeometry = () => merge([box(0.2, 0.1, 0.1, 0, 0.06, 0, "#FFFFFF"), box(0.08, 0.09, 0.08, 0.12, 0.13, 0, "#E8E8E8")]);
const cartGeometry = () => merge([box(0.3, 0.1, 0.18, 0, 0.06, 0, "#7A5630"), box(0.26, 0.13, 0.16, 0, 0.16, 0, "#FFFFFF")]);

function landmarkGeometry(tier: string): THREE.BufferGeometry {
  const stone = "#D2CBBC";
  if (tier === "city" || tier === "town") {
    const big = tier === "city";
    const r = big ? 1.55 : 1.18;
    const parts = [
      box(0.5, 0.62, 0.5, 0, -0.1, 0, stone),
      pyramid(0.56, 0.3, 0.52, "#FFFFFF"),
    ];
    const towers = big ? 8 : 6;
    for (let i = 0; i < towers; i += 1) {
      const a = (i / towers) * Math.PI * 2;
      parts.push(tube(0.09, 0.1, 0.5, 6, Math.cos(a) * r, -0.1, Math.sin(a) * r, stone));
      parts.push(cone(0.13, 0.17, 6, Math.cos(a) * r, 0.4, Math.sin(a) * r, "#FFFFFF"));
      const mid = a + Math.PI / towers;
      const len = 2 * r * Math.sin(Math.PI / towers);
      const wall = new THREE.BoxGeometry(len, 0.34, 0.07);
      wall.rotateY(-mid + Math.PI / 2).translate(Math.cos(mid) * r * Math.cos(Math.PI / towers), 0.07, Math.sin(mid) * r * Math.cos(Math.PI / towers));
      parts.push(paint(wall, "#B9B2A3"));
    }
    if (big) for (const [x, z] of [[0.3, 0.3], [-0.3, 0.3], [0.3, -0.3], [-0.3, -0.3]]) {
      parts.push(tube(0.08, 0.09, 0.85, 6, x, -0.1, z, stone), cone(0.12, 0.24, 6, x, 0.75, z, "#FFFFFF"));
    }
    return merge(parts);
  }
  if (tier === "encampment") return merge([cone(0.27, 0.42, 6, 0, -0.03, 0, "#FFFFFF"), tube(0.015, 0.015, 0.55, 4, 0, 0, 0, "#5B4330")]);
  if (tier === "ruins") {
    return merge([
      box(0.1, 0.34, 0.3, -0.2, -0.08, 0, "#8C8984"),
      box(0.32, 0.18, 0.09, 0.05, -0.08, -0.2, "#7B7873"),
      box(0.16, 0.12, 0.14, 0.18, -0.06, 0.16, "#6E6B66"),
    ]);
  }
  const s = tier === "village" ? 1.2 : 1;
  return merge([box(0.38 * s, 0.34 * s, 0.32 * s, 0, -0.08, 0, "#E2D5BA"), pyramid(0.44 * s, 0.28 * s, 0.26 * s, "#FFFFFF")]);
}

/** Fired-clay roofs carrying a hint of the tier colour, so a city reads as a place rather than a marker. */
const roofColor = (tier: keyof typeof SETTLEMENT_TIER_COLORS) =>
  `#${new THREE.Color("#C2683F").lerp(new THREE.Color(SETTLEMENT_TIER_COLORS[tier]), 0.22).getHexString()}`;

/** Instanced mesh that grows on demand and can scale with camera distance to stay legible. */
class Swarm {
  mesh: THREE.InstancedMesh;
  private readonly dummy = new THREE.Object3D();
  private readonly color = new THREE.Color();
  private n = 0;

  constructor(
    private readonly parent: THREE.Object3D,
    private readonly geometry: THREE.BufferGeometry,
    private readonly material: THREE.Material,
    private readonly shadows: boolean
  ) {
    this.mesh = this.allocate(16);
  }

  private allocate(capacity: number): THREE.InstancedMesh {
    const mesh = new THREE.InstancedMesh(this.geometry, this.material, capacity);
    mesh.setColorAt(0, this.color.set("#ffffff"));
    mesh.castShadow = this.shadows;
    mesh.receiveShadow = this.shadows;
    mesh.frustumCulled = false;
    this.parent.add(mesh);
    return mesh;
  }

  begin(capacity: number): void {
    if (capacity > this.mesh.instanceMatrix.count) {
      this.parent.remove(this.mesh);
      this.mesh.dispose();
      this.mesh = this.allocate(Math.ceil(capacity * 1.3));
    }
    this.n = 0;
  }

  add(x: number, y: number, z: number, scale: number, rot: number, color: string, shade = 1, rise = 1): void {
    this.dummy.position.set(x, y, z);
    this.dummy.rotation.y = rot;
    this.dummy.scale.set(scale, scale * rise, scale);
    this.dummy.updateMatrix();
    this.mesh.setMatrixAt(this.n, this.dummy.matrix);
    this.mesh.setColorAt(this.n, this.color.set(color).multiplyScalar(shade));
    this.n += 1;
  }

  end(): void {
    this.mesh.count = this.n;
    this.mesh.instanceMatrix.needsUpdate = true;
    if (this.mesh.instanceColor) this.mesh.instanceColor.needsUpdate = true;
  }

  dispose(): void {
    this.mesh.dispose();
    this.geometry.dispose();
  }
}

const NOISE_GLSL = `
// Integer hash: exact on every GPU, so neighbouring noise cells always meet without seams.
float h21(vec2 p){ uvec2 q = uvec2(ivec2(p)) * uvec2(1597334677u, 3812015801u);
  return float((q.x ^ q.y) * 1597334677u) / 4294967295.0; }
float vnoise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
  return mix(mix(h21(i), h21(i+vec2(1,0)), f.x), mix(h21(i+vec2(0,1)), h21(i+vec2(1,1)), f.x), f.y); }
`;

interface Label {
  el: HTMLButtonElement;
  text: string;
  width: number;
  priority: number;
  pos: THREE.Vector3;
}

export class WorldScene {
  private readonly renderer: THREE.WebGLRenderer;
  private readonly scene = new THREE.Scene();
  private readonly camera = new THREE.PerspectiveCamera(38, 1, 0.1, 2000);
  private readonly controls: MapControls;
  private readonly sun = new THREE.DirectionalLight("#FFF1D6", 2.5);
  private readonly uniforms = {
    uOverlay: { value: null as THREE.Texture | null },
    uTiles: { value: new THREE.Vector2(64, 64) },
    uNatural: { value: 1 },
    uMuted: { value: 0 },
    uPeak: { value: 6 },
    uTime: { value: 0 },
    uMarker: { value: 1 },
    uTileData: { value: null as THREE.Texture | null },
  };

  private hf: HeightField | null = null;
  private tiles: TileData[] = [];
  private terrain: THREE.Mesh | null = null;
  private skirt: THREE.Mesh | null = null;
  private water: THREE.Mesh | null = null;
  private waterEdge: THREE.Mesh | null = null;
  private tileTexture: THREE.DataTexture | null = null;
  private readonly overlayCanvas = document.createElement("canvas");
  private overlayTexture: THREE.CanvasTexture | null = null;

  private readonly terrainMaterial: THREE.MeshLambertMaterial;
  private readonly waterMaterial: THREE.MeshPhongMaterial;
  private readonly skirtMaterial = new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide });
  private readonly waterEdgeMaterial = new THREE.MeshLambertMaterial({ color: "#1E6E8E", transparent: true, opacity: 0.72, side: THREE.DoubleSide, depthWrite: false });
  private readonly solid = new THREE.MeshLambertMaterial({ vertexColors: true, flatShading: true });
  private readonly pawn: THREE.MeshLambertMaterial;

  private readonly trees: Swarm;
  private readonly walls: Swarm;
  private readonly roofs: Swarm;
  private readonly tents: Swarm;
  private readonly buildings: Record<string, Swarm>;
  private readonly sites: Swarm;
  private readonly spots: THREE.InstancedMesh;
  private readonly ghost: THREE.Mesh;
  private readonly ghostModels = new Map<string, THREE.BufferGeometry>();
  private tool: BuildTool | null = null;
  private readonly landmarks: Record<string, Swarm>;
  private readonly crowns: Swarm;
  private readonly citizens: Swarm;
  private readonly gems: Swarm;
  private readonly wallArms: Record<string, Swarm>;
  private readonly soldiers: Swarm;
  private readonly banners: Swarm;
  private readonly line: THREE.InstancedMesh;
  private readonly shotLines: THREE.LineSegments;
  private armies: ArmyView[] = [];
  private armyPos = new Map<string, THREE.Vector3>();
  private selectedArmyId: string | null = null;
  private readonly beasts: Swarm;
  private readonly carts: Swarm;

  private readonly hoverLine: THREE.LineLoop;
  private readonly tileLine: THREE.LineLoop;
  private readonly buildingLine: THREE.LineLoop;
  private readonly beam: THREE.Mesh;
  private readonly settlementRing: THREE.Mesh;
  private readonly labyrinthTower: THREE.Mesh;

  private readonly labels = new Map<string, Label>();
  private settlements: SettlementData[] = [];
  private selectedSettlementId: string | null = null;
  private citizenPicks: Array<{ id: string; x: number; y: number; pos: THREE.Vector3 }> = [];

  private raf = 0;
  private dirty = true;
  private animate = true;
  private lastFrame = 0;
  private lastActive = 0;
  private fit = 60;
  private flight: { from: THREE.Vector3; to: THREE.Vector3; camFrom: THREE.Vector3; camTo: THREE.Vector3; start: number; ms: number } | null = null;
  private fps = { frames: 0, since: 0 };
  private down: { x: number; y: number } | null = null;
  private hoverAt: { x: number; y: number } | null = null;
  private hovered = "";
  private hoveredTile: { x: number; y: number } | null = null;
  private readonly ray = new THREE.Raycaster();
  private readonly tmp = new THREE.Vector3();

  constructor(
    private readonly canvas: HTMLCanvasElement,
    private readonly labelLayer: HTMLElement,
    private readonly callbacks: SceneCallbacks
  ) {
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "high-performance" });
    this.renderer.setClearColor(0x000000, 0);
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.shadowMap.autoUpdate = false;

    this.scene.add(new THREE.HemisphereLight("#DCEBFF", "#6B5A45", 1.55));
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(2048, 2048);
    this.scene.add(this.sun, this.sun.target);

    this.terrainMaterial = this.makeTerrainMaterial();
    this.waterMaterial = this.makeWaterMaterial();
    this.pawn = new THREE.MeshLambertMaterial({ vertexColors: true, flatShading: true });
    this.pawn.onBeforeCompile = (shader) => {
      shader.uniforms.uMarker = this.uniforms.uMarker;
      shader.vertexShader = shader.vertexShader
        .replace("#include <common>", "#include <common>\nuniform float uMarker;")
        .replace("#include <begin_vertex>", "vec3 transformed = position * uMarker;");
    };

    this.trees = new Swarm(this.scene, treeGeometry(), this.solid, true);
    this.walls = new Swarm(this.scene, wallGeometry(), this.solid, true);
    this.roofs = new Swarm(this.scene, roofGeometry(), this.solid, true);
    this.tents = new Swarm(this.scene, tentGeometry(), this.solid, true);
    this.buildings = Object.fromEntries(
      Object.keys(BUILDING_MODELS).map((t) => [t, new Swarm(this.scene, buildingGeometry(t), this.solid, true)])
    );
    this.sites = new Swarm(this.scene, siteGeometry(), this.solid, true);
    // Legal spots and ghost ignore depth, so hills never hide where you can build.
    this.spots = new THREE.InstancedMesh(
      new THREE.PlaneGeometry(0.9, 0.9).rotateX(-Math.PI / 2),
      new THREE.MeshBasicMaterial({ color: "#6BE38A", transparent: true, opacity: 0.3, depthTest: false }),
      MAX_SPOTS
    );
    this.line = new THREE.InstancedMesh(
      new THREE.BoxGeometry(0.8, 0.3, 0.8).translate(0, 0.15, 0),
      new THREE.MeshBasicMaterial({ transparent: true, opacity: 0.6, depthTest: false }),
      MAX_LINE
    );
    this.line.setColorAt(0, new THREE.Color());
    this.line.count = 0;
    this.line.frustumCulled = false;
    this.line.renderOrder = 4;
    this.shotLines = new THREE.LineSegments(new THREE.BufferGeometry(), new THREE.LineBasicMaterial({ color: "#FFE27A", depthTest: false, transparent: true }));
    this.shotLines.frustumCulled = false;
    this.shotLines.renderOrder = 5;
    this.scene.add(this.line, this.shotLines);
    this.wallArms = Object.fromEntries(Object.entries(WALL_ARMS).map(([t, make]) => [t, new Swarm(this.scene, make(), this.solid, true)]));
    this.spots.count = 0;
    this.spots.frustumCulled = false;
    this.spots.renderOrder = 3;
    this.ghost = new THREE.Mesh(
      new THREE.BufferGeometry(),
      new THREE.MeshLambertMaterial({ vertexColors: true, flatShading: true, transparent: true, opacity: 0.82 })
    );
    this.ghost.visible = false;
    this.ghost.renderOrder = 4;
    this.scene.add(this.spots, this.ghost);
    this.landmarks = Object.fromEntries(
      ["encampment", "hamlet", "village", "town", "city", "ruins"].map((t) => [t, new Swarm(this.scene, landmarkGeometry(t), this.solid, true)])
    );
    this.crowns = new Swarm(this.scene, paint(new THREE.OctahedronGeometry(0.13).scale(1, 1.6, 1), "#FFFFFF"), new THREE.MeshBasicMaterial({ vertexColors: true }), false);
    this.citizens = new Swarm(this.scene, pawnGeometry(), this.pawn, false);
    this.soldiers = new Swarm(this.scene, soldierGeometry(), this.pawn, false);
    this.banners = new Swarm(this.scene, bannerGeometry(), this.pawn, false);
    this.gems = new Swarm(this.scene, gemGeometry(), this.pawn, false);
    this.beasts = new Swarm(this.scene, beastGeometry(), this.pawn, false);
    this.carts = new Swarm(this.scene, cartGeometry(), this.pawn, false);

    this.hoverLine = this.makeTileLine("#FFFFFF", 0.75);
    this.tileLine = this.makeTileLine("#5DE4F5", 1);
    this.buildingLine = this.makeTileLine("#FFD84D", 1);
    this.beam = new THREE.Mesh(
      new THREE.CylinderGeometry(0.1, 0.1, 5, 10, 1, true).translate(0, 2.5, 0),
      new THREE.MeshBasicMaterial({ color: "#FFD36B", transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide })
    );
    this.settlementRing = new THREE.Mesh(
      new THREE.TorusGeometry(1, 0.022, 6, 64).rotateX(Math.PI / 2),
      new THREE.MeshBasicMaterial({ color: "#5DE4F5", depthTest: false, transparent: true })
    );
    this.labyrinthTower = new THREE.Mesh(
      merge([
        tube(0.32, 0.45, 0.3, 8, 0, -0.08, 0, "#3A3350"),
        tube(0.17, 0.27, 1.2, 8, 0, 0.2, 0, "#4B4168"),
        paint(new THREE.OctahedronGeometry(0.24).scale(1, 1.5, 1).translate(0, 1.75, 0), "#D7A6FF"),
      ]),
      this.solid
    );
    this.labyrinthTower.castShadow = true;
    for (const o of [this.beam, this.settlementRing, this.labyrinthTower]) {
      o.visible = false;
      this.scene.add(o);
    }

    this.controls = new MapControls(this.camera, canvas);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.12;
    this.controls.zoomToCursor = true;
    this.controls.zoomSpeed = 1.4;
    this.controls.maxPolarAngle = MAX_TILT;
    this.controls.minDistance = 4;
    this.controls.addEventListener("change", this.onControlsChange);
    this.controls.addEventListener("start", this.onControlsStart);

    canvas.addEventListener("pointerdown", this.onPointerDown);
    canvas.addEventListener("pointermove", this.onPointerMove);
    canvas.addEventListener("pointerup", this.onPointerUp);
    canvas.addEventListener("pointerleave", this.onPointerLeave);
    this.raf = requestAnimationFrame(this.loop);
  }

  // ── Materials ────────────────────────────────────────────────────────────

  private makeTerrainMaterial(): THREE.MeshLambertMaterial {
    const mat = new THREE.MeshLambertMaterial({ map: new THREE.Texture() });
    mat.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, this.uniforms);
      shader.vertexShader = shader.vertexShader
        .replace("#include <common>", "#include <common>\nvarying vec3 vLand; varying vec3 vUp;")
        .replace("#include <begin_vertex>", "#include <begin_vertex>\nvLand = position; vUp = normal;");
      shader.fragmentShader = shader.fragmentShader
        .replace(
          "#include <common>",
          `#include <common>
          varying vec3 vLand; varying vec3 vUp;
          uniform sampler2D uOverlay; uniform vec2 uTiles; uniform float uNatural, uPeak, uMuted;
          ${NOISE_GLSL}`
        )
        .replace(
          "#include <map_fragment>",
          `vec2 tile = vMapUv * uTiles;
          // Warp lookups slightly so biome borders look organic rather than square; data layers stay exact.
          vec2 warp = (vec2(vnoise(tile * 1.7), vnoise(tile * 1.7 + 31.0)) - 0.5) * 0.95 * uNatural;
          vec3 ground = texture2D(map, (tile + warp) / uTiles).rgb;
          float grain = vnoise(tile * 5.0) * 0.6 + vnoise(tile * 14.0) * 0.4;
          ground *= mix(1.0, 0.82 + grain * 0.36, uNatural);
          float slope = 1.0 - normalize(vUp).y;
          float high = vLand.y / uPeak;
          ground = mix(ground, vec3(0.24, 0.215, 0.195) * (0.7 + grain * 0.6), uNatural * smoothstep(0.16, 0.42, slope) * smoothstep(0.05, 0.2, high));
          ground = mix(ground, vec3(0.86, 0.9, 0.95), uNatural * smoothstep(0.46, 0.62, high + (grain - 0.5) * 0.16) * (1.0 - smoothstep(0.4, 0.75, slope)));
          // Quieten the landscape when borders or trade lines are the subject.
          ground = mix(ground, vec3(dot(ground, vec3(0.3, 0.59, 0.11))) * 0.62, uMuted);
          vec4 over = texture2D(uOverlay, vMapUv);
          diffuseColor.rgb *= mix(ground, over.rgb, over.a);`
        );
    };
    return mat;
  }

  private makeWaterMaterial(): THREE.MeshPhongMaterial {
    const mat = new THREE.MeshPhongMaterial({ color: "#ffffff", specular: "#4F6F7C", shininess: 90, transparent: true, depthWrite: false });
    mat.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, this.uniforms);
      shader.vertexShader = shader.vertexShader
        .replace("#include <common>", "#include <common>\nvarying vec2 vTile; uniform vec2 uTiles;")
        .replace("#include <begin_vertex>", "#include <begin_vertex>\nvTile = position.xz + uTiles * 0.5;");
      shader.fragmentShader = shader.fragmentShader
        .replace(
          "#include <common>",
          `#include <common>
          varying vec2 vTile; uniform vec2 uTiles; uniform float uTime, uNatural; uniform sampler2D uTileData;
          ${NOISE_GLSL}
          float swell(vec2 p){ return vnoise(p * 1.3 + uTime * 0.22) + 0.5 * vnoise(p * 3.1 - uTime * 0.3); }`
        )
        .replace(
          "#include <map_fragment>",
          `float depth = clamp((0.34 - texture2D(uTileData, vTile / uTiles).a) / 0.34, 0.0, 1.0);
          vec3 sea = mix(vec3(0.07, 0.36, 0.42), vec3(0.012, 0.075, 0.16), smoothstep(0.0, 0.6, depth));
          float foam = (1.0 - smoothstep(0.0, 0.055, depth)) * smoothstep(0.35, 0.8, vnoise(vTile * 4.0 + uTime * 0.25));
          diffuseColor.rgb = mix(sea, vec3(0.8, 0.9, 0.92), foam * 0.7);
          diffuseColor.a = mix(0.25, mix(0.5, 0.93, smoothstep(0.0, 0.4, depth)), uNatural);`
        )
        .replace(
          "#include <normal_fragment_maps>",
          `float s0 = swell(vTile);
          vec3 ripple = vec3(s0 - swell(vTile + vec2(0.08, 0.0)), 0.0, s0 - swell(vTile + vec2(0.0, 0.08)));
          normal = normalize(normal + (viewMatrix * vec4(ripple * 0.32, 0.0)).xyz);`
        );
    };
    return mat;
  }

  private makeTileLine(color: string, opacity: number): THREE.LineLoop {
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(new Float32Array(16 * 3), 3));
    const line = new THREE.LineLoop(geo, new THREE.LineBasicMaterial({ color, transparent: true, opacity, depthTest: false }));
    line.frustumCulled = false;
    line.renderOrder = 5;
    line.visible = false;
    this.scene.add(line);
    return line;
  }

  // ── Data updates ─────────────────────────────────────────────────────────

  /** Rebuilds geometry only when the landscape itself changed (new world), not on seasonal updates. */
  setTerrain(tiles: TileData[], width: number, height: number, refit: boolean): void {
    const sameShape =
      this.hf !== null &&
      this.hf.width === width &&
      this.hf.height === height &&
      tiles.length === this.tiles.length &&
      tiles.every((t, i) => Math.abs(t.elevation - this.tiles[i].elevation) < 0.002);
    this.tiles = tiles;
    if (!sameShape) this.buildLand(tiles, width, height);
    if (refit) this.resetView(false);
    this.invalidate();
  }

  private buildLand(tiles: TileData[], width: number, height: number): void {
    const hf = buildHeightField(tiles, width, height);
    this.hf = hf;
    this.uniforms.uTiles.value.set(width, height);
    this.uniforms.uPeak.value = hf.peak;

    const n = hf.cols * hf.rows;
    const pos = new Float32Array(n * 3);
    const uv = new Float32Array(n * 2);
    for (let r = 0, i = 0; r < hf.rows; r += 1) {
      for (let c = 0; c < hf.cols; c += 1, i += 1) {
        pos[i * 3] = c / hf.sub - width / 2;
        pos[i * 3 + 1] = hf.data[i];
        pos[i * 3 + 2] = r / hf.sub - height / 2;
        uv[i * 2] = c / (hf.cols - 1);
        uv[i * 2 + 1] = r / (hf.rows - 1);
      }
    }
    const index = new Uint32Array((hf.cols - 1) * (hf.rows - 1) * 6);
    for (let r = 0, k = 0; r < hf.rows - 1; r += 1) {
      for (let c = 0; c < hf.cols - 1; c += 1) {
        const a = r * hf.cols + c;
        const b = a + hf.cols;
        index[k++] = a;
        index[k++] = b;
        index[k++] = a + 1;
        index[k++] = a + 1;
        index[k++] = b;
        index[k++] = b + 1;
      }
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    geo.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
    geo.setIndex(new THREE.BufferAttribute(index, 1));
    geo.computeVertexNormals();

    for (const m of [this.terrain, this.water, this.skirt, this.waterEdge]) {
      if (!m) continue;
      this.scene.remove(m);
      m.geometry.dispose();
    }
    this.terrain = new THREE.Mesh(geo, this.terrainMaterial);
    this.terrain.receiveShadow = true;
    this.terrain.castShadow = true;
    this.water = new THREE.Mesh(new THREE.PlaneGeometry(width, height).rotateX(-Math.PI / 2), this.waterMaterial);
    this.water.renderOrder = 1;

    // Cut-away sides, so the realm reads as a carved slab instead of a floating sheet.
    const edge: Array<[number, number, number]> = [];
    for (let c = 0; c < hf.cols; c += 1) edge.push([c, 0, hf.data[c]]);
    for (let r = 1; r < hf.rows; r += 1) edge.push([hf.cols - 1, r, hf.data[r * hf.cols + hf.cols - 1]]);
    for (let c = hf.cols - 2; c >= 0; c -= 1) edge.push([c, hf.rows - 1, hf.data[(hf.rows - 1) * hf.cols + c]]);
    for (let r = hf.rows - 2; r >= 0; r -= 1) edge.push([0, r, hf.data[r * hf.cols]]);
    const base = -hf.peak * 0.42;
    const ribbon = (lo: (h: number) => number, hi: (h: number) => number, colored: boolean) => {
      const p: number[] = [];
      const col: number[] = [];
      const idx: number[] = [];
      edge.forEach(([c, r, h], i) => {
        const x = c / hf.sub - width / 2;
        const z = r / hf.sub - height / 2;
        p.push(x, lo(h), z, x, Math.max(lo(h), hi(h)), z);
        if (colored) col.push(0.07, 0.055, 0.045, 0.27, 0.2, 0.14);
        if (i > 0) idx.push(i * 2 - 2, i * 2 - 1, i * 2, i * 2, i * 2 - 1, i * 2 + 1);
      });
      const g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.Float32BufferAttribute(p, 3));
      if (colored) g.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
      g.setIndex(idx);
      g.computeVertexNormals();
      return g;
    };
    this.skirt = new THREE.Mesh(ribbon(() => base, (h) => h, true), this.skirtMaterial);
    this.waterEdge = new THREE.Mesh(ribbon((h) => Math.min(h, 0), () => 0, false), this.waterEdgeMaterial);
    this.waterEdge.renderOrder = 1;
    this.scene.add(this.terrain, this.water, this.skirt, this.waterEdge);

    const size = Math.max(width, height);
    const cam = this.sun.shadow.camera;
    cam.left = cam.bottom = -size * 0.75;
    cam.right = cam.top = size * 0.75;
    cam.near = 1;
    cam.far = size * 3;
    cam.updateProjectionMatrix();
    this.sun.position.set(-size * 0.85, size * 0.95, size * 0.35);
    this.sun.shadow.normalBias = size / 640;
    this.camera.far = size * 8;
    this.camera.near = Math.max(0.1, size / 640);
    this.renderer.shadowMap.needsUpdate = true;
  }

  setColors(layer: MapLayer, density: Map<number, number> | null, threat: number[] | null): void {
    if (!this.hf) return;
    const { width, height } = this.hf;
    if (!this.tileTexture || this.tileTexture.image.width !== width || this.tileTexture.image.height !== height) {
      this.tileTexture?.dispose();
      const tex = new THREE.DataTexture(new Uint8Array(width * height * 4), width, height, THREE.RGBAFormat);
      tex.colorSpace = THREE.SRGBColorSpace;
      tex.magFilter = THREE.LinearFilter;
      tex.minFilter = THREE.LinearFilter;
      this.tileTexture = tex;
      this.terrainMaterial.map = tex;
      this.uniforms.uTileData.value = tex;
    }
    const data = this.tileTexture.image.data as Uint8Array;
    for (const t of this.tiles) {
      const i = t.y * width + t.x;
      const [r, g, b] = terrainColor(t, layer, density?.get(i) ?? 0, threat?.[i] ?? 0);
      data[i * 4] = r;
      data[i * 4 + 1] = g;
      data[i * 4 + 2] = b;
      data[i * 4 + 3] = t.elevation * 255;
    }
    this.tileTexture.needsUpdate = true;
    this.uniforms.uNatural.value = isLandscapeLayer(layer) ? 1 : 0;
    this.uniforms.uMuted.value = layer === "territory" || layer === "trade" ? 0.72 : 0;
    this.invalidate();
  }

  setOverlay(input: OverlayInput): void {
    const { width: w0, height: h0 } = this.overlayCanvas;
    paintOverlay(this.overlayCanvas, input);
    if (!this.overlayTexture || this.overlayCanvas.width !== w0 || this.overlayCanvas.height !== h0) {
      this.overlayTexture?.dispose();
      const tex = new THREE.CanvasTexture(this.overlayCanvas);
      tex.flipY = false;
      tex.colorSpace = THREE.SRGBColorSpace;
      tex.anisotropy = Math.min(8, this.renderer.capabilities.getMaxAnisotropy());
      this.overlayTexture = tex;
      this.uniforms.uOverlay.value = tex;
    }
    this.overlayTexture.needsUpdate = true;
    this.invalidate();
  }

  setStructures(
    settlements: SettlementData[],
    buildings: BuildingData[],
    clearTiles: Array<{ x: number; y: number }>,
    selectedSettlementId: string | null,
    layer: MapLayer,
    showInfra: boolean
  ): void {
    const hf = this.hf;
    if (!hf) return;
    this.settlements = settlements;
    this.selectedSettlementId = selectedSettlementId;

    const blocked = new Set<number>();
    for (const t of clearTiles) blocked.add(t.y * hf.width + t.x);
    for (const b of buildings) blocked.add(b.y * hf.width + b.x);
    for (const s of settlements) {
      const reach = s.tier === "city" || s.tier === "town" ? 2 : 1;
      for (let dy = -reach; dy <= reach; dy += 1) for (let dx = -reach; dx <= reach; dx += 1) blocked.add((s.y + dy) * hf.width + s.x + dx);
    }
    const natural = isLandscapeLayer(layer);
    const trees = natural ? scatterTrees(this.tiles, hf.width, blocked, hf.width > 128 ? 16000 : 9000) : [];
    this.trees.begin(trees.length);
    for (const t of trees) this.place(this.trees, t, layer === "territory" || layer === "trade" ? "#8F8F8F" : "#FFFFFF", 1);
    this.trees.end();

    const centres = new Set(settlements.map((s) => s.y * hf.width + s.x));
    // Background dwellings make way for real buildings.
    const built = new Set(
      showInfra ? buildings.filter((b) => b.status !== "abandoned").map((b) => b.y * hf.width + b.x).filter((k) => !centres.has(k)) : []
    );
    const tents: Array<[ScatterItem, string]> = [];
    const houses: Array<[ScatterItem, string]> = [];
    const dry = (t: ScatterItem) =>
      t.tx > 0.1 && t.ty > 0.1 && t.tx < hf.width - 0.1 && t.ty < hf.height - 0.1 && surfaceHeight(hf, t.tx, t.ty) > 0;
    for (const s of settlements) {
      if (s.status === "abandoned") continue;
      const list = s.tier === "encampment" ? tents : houses;
      for (const h of settlementHouses(s.id, s.tier, s.x, s.y)) if (dry(h) && !built.has(Math.floor(h.ty) * hf.width + Math.floor(h.tx))) list.push([h, roofColor(s.tier)]);
    }
    for (const swarm of [...Object.values(this.buildings), this.sites]) swarm.begin(buildings.length);
    for (const swarm of Object.values(this.wallArms)) swarm.begin(buildings.length * 4);
    const wallTiles = new Set(
      buildings.filter((b) => b.status !== "abandoned" && WALL_TYPES.has(b.building_type)).map((b) => b.y * hf.width + b.x)
    );
    if (showInfra) {
      for (const b of buildings) {
        const model = this.buildings[b.building_type];
        if (b.status === "abandoned" || !model) continue;
        if (WALL_TYPES.has(b.building_type)) {
          this.addWall(b, model, wallTiles);
          continue;
        }
        const seed = hashString(b.id);
        const [x, y, z] = this.ground(b.x + 0.5, b.y + 0.5);
        // Quarter turns with a little wobble look settled rather than stamped.
        const rot = Math.floor(hash01(seed, 3) * 4) * (Math.PI / 2) + (hash01(seed, 4) - 0.5) * 0.3;
        // Buildings on the centre tile share it with the settlement's own landmark, so set them aside.
        const [dx, dz] = centres.has(b.y * hf.width + b.x) ? [0.3, 0.32] : [0, 0];
        if (b.status === "under_construction") {
          this.sites.add(x + dx, y, z + dz, 1, rot, "#FFFFFF");
          const done = Math.min(1, b.work_progress / Math.max(1, b.work_required));
          if (done > 0.12) model.add(x + dx, y - 0.02, z + dz, 0.94, rot, "#D8C8A8", 1, done * 0.85);
        } else {
          model.add(x + dx, y, z + dz, 1, rot, b.status === "damaged" ? "#A8766A" : "#FFFFFF", b.status === "damaged" ? 0.8 : 1);
        }
      }
    }
    for (const swarm of [...Object.values(this.buildings), ...Object.values(this.wallArms), this.sites]) swarm.end();
    this.tents.begin(tents.length);
    for (const [t, c] of tents) this.place(this.tents, t, c, 0.9);
    this.tents.end();
    this.walls.begin(houses.length);
    this.roofs.begin(houses.length);
    for (const [h, c] of houses) {
      this.place(this.walls, h, "#E6D9BE", 1);
      this.place(this.roofs, h, c, 0.85);
    }
    this.walls.end();
    this.roofs.end();

    for (const s of Object.values(this.landmarks)) s.begin(settlements.length);
    const capitals = settlements.filter((s) => s.is_capital && s.status !== "abandoned");
    this.crowns.begin(capitals.length);
    for (const s of settlements) {
      const ruined = s.status === "abandoned";
      const [x, y, z] = this.ground(s.x + 0.5, s.y + 0.5);
      const swarm = this.landmarks[ruined ? "ruins" : s.tier] ?? this.landmarks.hamlet;
      swarm.add(x, y, z, 1, hash01(hashString(s.id), 5) * Math.PI, ruined ? "#FFFFFF" : roofColor(s.tier), 1);
      if (s.is_capital && !ruined) this.crowns.add(x, y + 1.35, z, 1, 0, "#FFD84D");
    }
    for (const s of Object.values(this.landmarks)) s.end();
    this.crowns.end();

    const sel = settlements.find((s) => s.id === selectedSettlementId);
    this.settlementRing.visible = Boolean(sel);
    if (sel) {
      const [x, y, z] = this.ground(sel.x + 0.5, sel.y + 0.5);
      this.settlementRing.position.set(x, y + 0.12, z);
      this.settlementRing.scale.setScalar(sel.tier === "city" ? 1.9 : sel.tier === "town" ? 1.5 : 1.1);
    }
    this.syncLabels();
    this.renderer.shadowMap.needsUpdate = true;
    this.invalidate();
  }

  /** A wall reaches out to every wall next to it, so a drawn line stands as one. */
  private addWall(b: BuildingData, model: Swarm, wallTiles: Set<number>): void {
    const w = this.hf!.width;
    const [x, y, z] = this.ground(b.x + 0.5, b.y + 0.5);
    const joins = [[1, 0], [0, -1], [-1, 0], [0, 1]].map(([dx, dy]) => {
      const nx = b.x + dx;
      return nx >= 0 && nx < w && wallTiles.has((b.y + dy) * w + nx);
    });
    const site = b.status === "under_construction";
    const rise = site ? 0.3 + 0.6 * Math.min(1, b.work_progress / Math.max(1, b.work_required)) : 0.55 + 0.45 * b.condition;
    const color = site ? "#D8B88A" : b.condition < 0.45 ? "#A8766A" : "#FFFFFF";
    if (b.building_type === "gate") {
      // A gate stands in line with the wall it closes.
      const upright = (joins[1] || joins[3]) && !(joins[0] || joins[2]);
      model.add(x, y, z, 1, upright ? Math.PI / 2 : 0, color, 1, rise);
      return;
    }
    model.add(x, y, z, 1, 0, color, 1, rise);
    joins.forEach((on, i) => on && this.wallArms[b.building_type].add(x, y, z, 1, i * (Math.PI / 2), color, 1, rise));
  }

  setArmies(armies: ArmyView[], shots: TowerShot[], selectedId: string | null): void {
    if (!this.hf) return;
    this.armies = armies;
    this.selectedArmyId = selectedId;
    this.armyPos.clear();
    const figures = (a: ArmyView) => Math.min(16, a.count);
    this.soldiers.begin(armies.reduce((n, a) => n + figures(a), 0));
    this.banners.begin(armies.length);
    const used = new Map<string, number>();
    for (const a of armies) {
      // Armies gather just outside a city's centre, and side by side when they share a tile.
      const at = `${a.x},${a.y}`;
      const nth = used.get(at) ?? 0;
      used.set(at, nth + 1);
      const inTown = this.settlements.some((s) => s.x === a.x && s.y === a.y);
      const cx = a.x + 0.5 + (inTown ? 1.35 : 0) + nth * 0.5;
      const cy = a.y + 0.5 + (inTown ? 1.35 : 0);
      const color = a.side === "raiders" ? "#B3261E" : a.id === selectedId ? "#FFD84D" : "#4C8FE0";
      const n = figures(a);
      const row = Math.ceil(Math.sqrt(n));
      for (let i = 0; i < n; i += 1) {
        const [x, y, z] = this.ground(cx + ((i % row) - (row - 1) / 2) * 0.23, cy + (Math.floor(i / row) - (row - 1) / 2) * 0.23);
        this.soldiers.add(x, y, z, 1, 0, a.side === "raiders" ? "#7A2620" : "#5B86B8");
      }
      const [x, y, z] = this.ground(cx, cy);
      this.banners.add(x, y, z, 1.1, 0, color);
      this.armyPos.set(a.id, new THREE.Vector3(x, y, z));
    }
    this.soldiers.end();
    this.banners.end();
    const points = shots.flatMap(([x0, y0, x1, y1]) => {
      const [ax, ay, az] = this.ground(x0 + 0.5, y0 + 0.5);
      const [bx, by, bz] = this.ground(x1 + 0.5, y1 + 0.5);
      return [ax, ay + 0.85, az, bx, by + 0.25, bz];
    });
    this.shotLines.geometry.dispose();
    this.shotLines.geometry = new THREE.BufferGeometry();
    this.shotLines.geometry.setAttribute("position", new THREE.Float32BufferAttribute(points, 3));
    this.shotLines.visible = points.length > 0;
    this.syncLabels();
    this.invalidate();
  }

  setMarkers(input: MarkerInput): void {
    const hf = this.hf;
    if (!hf) return;
    this.citizenPicks = [];
    this.beam.visible = false;
    // Soldiers are drawn with their army.
    const list = input.showCitizens ? input.markers.filter((m) => !m[5].startsWith("soldier_")) : [];
    const stack = new Map<number, number>();
    this.citizens.begin(list.length);
    for (const m of list) {
      const key = m[2] * hf.width + m[1];
      const i = stack.get(key) ?? 0;
      stack.set(key, i + 1);
      // Spread souls sharing a tile in a sunflower pattern instead of stacking them.
      const r = i === 0 ? 0.12 : Math.min(0.46, 0.13 * Math.sqrt(i + 1));
      const a = i * 2.4 + hash01(m[1], m[2], 3) * 6.28;
      const [x, y, z] = this.ground(m[1] + 0.5 + Math.cos(a) * r, m[2] + 0.5 + Math.sin(a) * r);
      const selected = m[0] === input.selectedCitizenId;
      const child = m[4] === "infancy" || m[4] === "childhood";
      this.citizens.add(x, y, z, selected ? 1.7 : child ? 0.68 : 1, 0, input.speciesMap[m[3]]?.color ?? "#A78BFA");
      this.citizenPicks.push({ id: m[0], x: m[1], y: m[2], pos: new THREE.Vector3(x, y + 0.15, z) });
      if (selected) {
        this.beam.position.set(x, y, z);
        this.beam.visible = true;
      }
    }
    this.citizens.end();

    const showBeasts = input.layer === "threat" || input.layer === "biome" || input.layer === "resources";
    const beasts = showBeasts ? input.wildlife : [];
    this.beasts.begin(beasts.length);
    for (const w of beasts) {
      const seed = hashString(w[0]);
      const [x, y, z] = this.ground(w[1] + 0.2 + hash01(seed, 1) * 0.6, w[2] + 0.2 + hash01(seed, 2) * 0.6);
      this.beasts.add(x, y, z, 1, hash01(seed, 3) * 6.28, w[6] || "#A3E635");
    }
    this.beasts.end();

    const otherworld = list.filter((m) => m[6] && m[6] !== "native");
    this.gems.begin(input.monsters.length + input.parties.length + input.estates.length + otherworld.length);
    for (const m of input.monsters) this.gem(m[1], m[2], 1.15, m[6] || "#F43F5E", 0);
    for (const p of input.parties) this.gem(p[1], p[2], 1, "#22D3EE", 0);
    for (const e of input.estates) this.gem(e[1], e[2], 0.8, "#F59E0B", 0);
    for (const o of otherworld) this.gem(o[1], o[2], 0.55, "#C084FC", 0.35);
    this.gems.end();

    const carts = input.showInfra || input.layer === "trade" ? input.caravans.filter((c) => c.status === "outbound" || c.status === "returning") : [];
    this.carts.begin(carts.length);
    for (const c of carts) {
      const [x, y, z] = this.ground(c.x + 0.5, c.y + 0.5);
      this.carts.add(x, y, z, 1.1, Math.atan2(-(c.dest_y - c.y), c.dest_x - c.x), c.status === "outbound" ? "#FBBF24" : "#38BDF8");
    }
    this.carts.end();

    this.labyrinthTower.visible = Boolean(input.labyrinth);
    if (input.labyrinth) this.labyrinthTower.position.set(...this.ground(input.labyrinth[1] + 0.5, input.labyrinth[2] + 0.5));
    this.invalidate();
  }

  setSelectedTile(tile: { x: number; y: number } | null): void {
    this.outline(this.tileLine, tile);
  }

  setSelectedBuilding(tile: { x: number; y: number } | null): void {
    this.outline(this.buildingLine, tile);
  }

  setTool(tool: BuildTool | null): void {
    const hf = this.hf;
    this.tool = tool;
    this.canvas.style.cursor = tool ? "crosshair" : "";
    this.labelLayer.classList.toggle("is-placing", Boolean(tool));
    const spots = hf && tool ? tool.highlight.slice(0, MAX_SPOTS) : [];
    const m = new THREE.Matrix4();
    spots.forEach(([x, y], i) => {
      const [px, py, pz] = this.ground(x + 0.5, y + 0.5);
      this.spots.setMatrixAt(i, m.makeTranslation(px, py + 0.04, pz));
    });
    this.spots.count = spots.length;
    this.spots.instanceMatrix.needsUpdate = true;
    const line = hf && tool?.line ? tool.line.slice(0, MAX_LINE) : [];
    line.forEach(([x, y, ok], i) => {
      this.line.setMatrixAt(i, m.makeTranslation(...this.ground(x + 0.5, y + 0.5)));
      this.line.setColorAt(i, new THREE.Color(ok ? "#FFD84D" : "#FF5A4E"));
    });
    this.line.count = line.length;
    this.line.instanceMatrix.needsUpdate = true;
    if (this.line.instanceColor) this.line.instanceColor.needsUpdate = true;
    if (tool?.model) {
      let geo = this.ghostModels.get(tool.model);
      if (!geo) {
        geo = tool.model in BUILDING_MODELS ? buildingGeometry(tool.model) : landmarkGeometry("village");
        this.ghostModels.set(tool.model, geo);
      }
      this.ghost.geometry = geo;
    }
    this.moveGhost(this.hoveredTile);
    this.invalidate();
  }

  private moveGhost(tile: { x: number; y: number } | null): void {
    const ok = Boolean(tile && this.tool?.canPlace(tile.x, tile.y));
    this.ghost.visible = Boolean(tile && this.tool?.model && !this.tool.line);
    (this.hoverLine.material as THREE.LineBasicMaterial).color.set(!this.tool ? "#FFFFFF" : ok ? "#6BE38A" : "#FF5A4E");
    if (!tile || !this.tool) return;
    this.ghost.position.set(...this.ground(tile.x + 0.5, tile.y + 0.5));
    (this.ghost.material as THREE.MeshLambertMaterial).color.set(ok ? "#B9FFC9" : "#FF7A6E");
  }

  /** Continuous water motion; off for reduced-motion users, where frames render only on change. */
  setAnimated(on: boolean): void {
    this.animate = on;
    this.invalidate();
  }

  // ── Camera ───────────────────────────────────────────────────────────────

  resize(width: number, height: number): void {
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.setSize(width, height, false);
    this.camera.aspect = width / Math.max(1, height);
    this.camera.updateProjectionMatrix();
    this.updateFit();
    this.invalidate();
  }

  private updateFit(): void {
    if (!this.hf) return;
    // Distance at which the tilted slab just fills the pane, limited by whichever axis is tighter.
    const half = Math.tan(THREE.MathUtils.degToRad(this.camera.fov / 2));
    const byWidth = (this.hf.width * 0.54) / (half * this.camera.aspect) + this.hf.height * 0.3;
    const byHeight = (this.hf.height * 0.45) / half;
    this.fit = Math.max(byWidth, byHeight);
    this.controls.maxDistance = this.fit * 1.7;
  }

  resetView(smooth = true): void {
    if (!this.hf) return;
    this.updateFit();
    this.goTo(new THREE.Vector3(0, 0, this.hf.height * 0.045), this.fit, DEFAULT_TILT, 0, smooth ? 500 : 0);
  }

  focusTile(x: number, y: number, close = false): void {
    if (!this.hf) return;
    const offset = this.tmp.copy(this.camera.position).sub(this.controls.target);
    const s = new THREE.Spherical().setFromVector3(offset);
    this.goTo(new THREE.Vector3(...this.ground(x + 0.5, y + 0.5)), Math.min(s.radius, close ? 12 : 20), s.phi, s.theta, 600);
  }

  zoomBy(factor: number): void {
    this.orbit((s) => (s.radius = THREE.MathUtils.clamp(s.radius / factor, this.controls.minDistance, this.controls.maxDistance)));
  }
  rotateBy(rad: number): void {
    this.orbit((s) => (s.theta += rad));
  }
  faceNorth(): void {
    this.orbit((s) => (s.theta = 0));
  }
  /** Switches between the angled view and looking straight down. */
  toggleTilt(): void {
    if (!this.hf) return;
    const half = Math.tan(THREE.MathUtils.degToRad(this.camera.fov / 2));
    const whole = Math.max((this.hf.height * 0.56) / half, (this.hf.width * 0.53) / (half * this.camera.aspect));
    this.orbit((s) => {
      const flat = s.phi < 0.3;
      // Seen from above, the slab needs a little more distance to fit; keep the user's zoom if they are closer in.
      if (!flat && s.radius > this.fit * 0.85) s.radius = whole;
      else if (flat && s.radius > whole * 0.95) s.radius = this.fit;
      s.phi = flat ? DEFAULT_TILT : 0.02;
    });
  }

  private orbit(change: (s: THREE.Spherical) => void): void {
    const target = this.flight ? this.flight.to : this.controls.target;
    const cam = this.flight ? this.flight.camTo : this.camera.position;
    const s = new THREE.Spherical().setFromVector3(this.tmp.copy(cam).sub(target));
    change(s);
    this.goTo(target.clone(), s.radius, s.phi, s.theta, 260);
  }

  private goTo(target: THREE.Vector3, radius: number, phi: number, theta: number, ms: number): void {
    const camTo = new THREE.Vector3().setFromSphericalCoords(radius, phi, theta).add(target);
    if (ms === 0 || !this.animate) {
      this.flight = null;
      this.controls.target.copy(target);
      this.camera.position.copy(camTo);
      this.controls.update();
    } else {
      this.flight = { from: this.controls.target.clone(), to: target, camFrom: this.camera.position.clone(), camTo, start: performance.now(), ms };
    }
    this.invalidate();
  }

  // ── Input ────────────────────────────────────────────────────────────────

  private readonly onControlsChange = () => {
    if (this.hf) {
      // Keep the view over the realm and the camera above the peaks.
      const t = this.controls.target;
      const x = THREE.MathUtils.clamp(t.x, -this.hf.width / 2, this.hf.width / 2);
      const z = THREE.MathUtils.clamp(t.z, -this.hf.height / 2, this.hf.height / 2);
      this.camera.position.x += x - t.x;
      this.camera.position.z += z - t.z;
      t.set(x, THREE.MathUtils.clamp(t.y, 0, this.hf.peak), z);
      const floor = surfaceHeight(this.hf, this.camera.position.x + this.hf.width / 2, this.camera.position.z + this.hf.height / 2) + 0.8;
      if (this.camera.position.y < floor) this.camera.position.y = floor;
    }
    this.lastActive = performance.now();
    this.dirty = true;
  };
  private readonly onControlsStart = () => {
    this.flight = null;
  };
  private readonly onPointerDown = (e: PointerEvent) => {
    this.down = e.button === 0 || e.button === 2 ? { x: e.clientX, y: e.clientY } : null;
  };
  private readonly onPointerMove = (e: PointerEvent) => {
    this.hoverAt = e.buttons === 0 ? { x: e.clientX, y: e.clientY } : null;
  };
  private readonly onPointerLeave = () => {
    this.hoverAt = null;
    this.setHover(null);
  };
  private readonly onPointerUp = (e: PointerEvent) => {
    const start = this.down;
    this.down = null;
    if (!start || Math.hypot(e.clientX - start.x, e.clientY - start.y) > 4) return;
    if (e.button === 2) {
      this.callbacks.onRightClick(this.pick(e.clientX, e.clientY));
      return;
    }
    const hit = this.pick(e.clientX, e.clientY);
    if (hit) this.callbacks.onPick(hit, e.shiftKey);
  };

  private tileAt(clientX: number, clientY: number): { x: number; y: number } | null {
    if (!this.hf) return null;
    const r = this.canvas.getBoundingClientRect();
    this.ray.setFromCamera(new THREE.Vector2(((clientX - r.left) / r.width) * 2 - 1, 1 - ((clientY - r.top) / r.height) * 2), this.camera);
    return pickTile(this.hf, this.ray.ray.origin, this.ray.ray.direction);
  }

  private pick(clientX: number, clientY: number): PickResult | null {
    const r = this.canvas.getBoundingClientRect();
    const mx = clientX - r.left;
    const my = clientY - r.top;
    const tile = this.tileAt(clientX, clientY);
    if (this.tool) return tile && { kind: "tile", ...tile };
    const nearest = <T>(items: T[], pos: (t: T) => THREE.Vector3, maxPx: number): T | null => {
      let best: T | null = null;
      let bestD = maxPx;
      for (const it of items) {
        const p = this.tmp.copy(pos(it));
        // Ignore things hidden behind a ridge: they must be near the ground that was actually clicked.
        if (tile && this.hf && Math.hypot(p.x + this.hf.width / 2 - tile.x - 0.5, p.z + this.hf.height / 2 - tile.y - 0.5) > 4) continue;
        p.project(this.camera);
        if (p.z > 1) continue;
        const d = Math.hypot(((p.x + 1) / 2) * r.width - mx, ((1 - p.y) / 2) * r.height - my);
        if (d < bestD) {
          bestD = d;
          best = it;
        }
      }
      return best;
    };
    const soul = nearest(this.citizenPicks, (c) => c.pos, 9);
    const town = nearest(this.settlements, (s) => new THREE.Vector3(...this.ground(s.x + 0.5, s.y + 0.5)), 16);
    const army = nearest(this.armies, (a) => this.tmp.copy(this.armyPos.get(a.id)!), 16);
    if (army) return { kind: "army", id: army.id, x: army.x, y: army.y };
    if (town) return { kind: "settlement", id: town.id };
    if (soul) return { kind: "citizen", id: soul.id, x: soul.x, y: soul.y };
    return tile ? { kind: "tile", ...tile } : null;
  }

  private setHover(tile: { x: number; y: number } | null): void {
    const key = tile ? `${tile.x},${tile.y}` : "";
    if (key === this.hovered) return;
    this.hovered = key;
    this.hoveredTile = tile;
    this.outline(this.hoverLine, tile);
    this.moveGhost(tile);
    this.callbacks.onHover(tile);
  }

  // ── Helpers ──────────────────────────────────────────────────────────────

  private ground(tx: number, ty: number): [number, number, number] {
    const hf = this.hf!;
    return [tx - hf.width / 2, surfaceHeight(hf, tx, ty), ty - hf.height / 2];
  }

  private place(swarm: Swarm, t: ScatterItem, color: string, shade: number): void {
    const [x, y, z] = this.ground(t.tx, t.ty);
    swarm.add(x, y, z, t.scale, t.rot, color, t.shade * shade);
  }

  private gem(tx: number, ty: number, scale: number, color: string, lift: number): void {
    const [x, y, z] = this.ground(tx + 0.5, ty + 0.5);
    this.gems.add(x, y + lift, z, scale, 0, color);
  }

  private outline(line: THREE.LineLoop, tile: { x: number; y: number } | null): void {
    line.visible = Boolean(tile && this.hf);
    if (tile && this.hf) {
      const p = line.geometry.getAttribute("position") as THREE.BufferAttribute;
      for (let i = 0; i < 16; i += 1) {
        const side = Math.floor(i / 4);
        const f = (i % 4) / 4;
        const [u, v] = side === 0 ? [f, 0] : side === 1 ? [1, f] : side === 2 ? [1 - f, 1] : [0, 1 - f];
        const [x, y, z] = this.ground(tile.x + u, tile.y + v);
        p.setXYZ(i, x, y + 0.05, z);
      }
      p.needsUpdate = true;
    }
    this.invalidate();
  }

  private makeLabel(id: string, hit: () => PickResult): Label {
    const el = document.createElement("button");
    el.type = "button";
    el.tabIndex = -1;
    el.addEventListener("click", () => this.callbacks.onPick(hit(), false));
    el.addEventListener("contextmenu", (e) => {
      e.preventDefault();
      this.callbacks.onRightClick(hit());
    });
    this.labelLayer.append(el);
    const label: Label = { el, text: "", width: 0, priority: 0, pos: new THREE.Vector3() };
    this.labels.set(id, label);
    return label;
  }

  private setLabelText(label: Label, text: string): void {
    if (text === label.text) return;
    label.text = text;
    label.el.textContent = text;
    label.width = 0;
  }

  private syncLabels(): void {
    const seen = new Set<string>();
    for (const a of this.armies) {
      seen.add(a.id);
      const label = this.labels.get(a.id) ?? this.makeLabel(a.id, () => {
        const now = this.armies.find((it) => it.id === a.id) ?? a;
        return { kind: "army", id: now.id, x: now.x, y: now.y };
      });
      const raiders = a.side === "raiders";
      const chosen = a.id === this.selectedArmyId;
      label.el.className = `map3d-label is-army${raiders ? " is-raiders" : ""}${chosen ? " is-selected" : ""}`;
      this.setLabelText(label, `⚔ ${a.name} · ${a.count}`);
      label.priority = (raiders ? 2e6 : 5e4) + (chosen ? 1e6 : 0) + a.count;
      const p = this.armyPos.get(a.id)!;
      label.pos.set(p.x, p.y + 1.05, p.z);
    }
    for (const s of this.settlements) {
      seen.add(s.id);
      const ruined = s.status === "abandoned";
      const label = this.labels.get(s.id) ?? this.makeLabel(s.id, () => ({ kind: "settlement", id: s.id }));
      const selected = s.id === this.selectedSettlementId;
      label.el.className = `map3d-label${s.is_capital && !ruined ? " is-capital" : ""}${ruined ? " is-ruin" : ""}${selected ? " is-selected" : ""}`;
      const text = ruined ? `${s.name} · ruins` : `${s.name} · ${s.resident_count}`;
      this.setLabelText(label, text);
      label.priority = (selected ? 1e7 : 0) + (ruined ? 0 : 1e5) + (s.is_capital ? 1e6 : 0) + s.resident_count;
      const [x, y, z] = this.ground(s.x + 0.5, s.y + 0.5);
      label.pos.set(x, y + (s.tier === "city" ? 1.3 : s.tier === "town" ? 1.05 : 0.7), z);
    }
    for (const [id, label] of this.labels) {
      if (!seen.has(id)) {
        label.el.remove();
        this.labels.delete(id);
      }
    }
  }

  /** Projects labels to the screen, hiding lower-priority ones that would overlap. */
  private layoutLabels(): void {
    const w = this.canvas.clientWidth;
    const h = this.canvas.clientHeight;
    const placed: Array<[number, number, number, number]> = [];
    const order = [...this.labels.values()].sort((a, b) => b.priority - a.priority);
    // Read widths first, then write positions, to avoid layout thrashing.
    for (const l of order) if (l.width === 0) l.width = l.el.offsetWidth || l.text.length * 7 + 14;
    for (const l of order) {
      const p = this.tmp.copy(l.pos).project(this.camera);
      const x = ((p.x + 1) / 2) * w;
      const y = ((1 - p.y) / 2) * h;
      const rect: [number, number, number, number] = [x - l.width / 2 - 3, y - 22, x + l.width / 2 + 3, y];
      const visible =
        p.z < 1 && x > -40 && x < w + 40 && y > 0 && y < h + 20 &&
        !placed.some((b) => rect[0] < b[2] && rect[2] > b[0] && rect[1] < b[3] && rect[3] > b[1]);
      if (visible) placed.push(rect);
      l.el.style.visibility = visible ? "visible" : "hidden";
      if (visible) l.el.style.transform = `translate(${Math.round(x - l.width / 2)}px, ${Math.round(y - 21)}px)`;
    }
  }

  private invalidate(): void {
    this.dirty = true;
  }

  private readonly loop = (now: number) => {
    this.raf = requestAnimationFrame(this.loop);
    if (!this.hf || document.hidden) return;

    if (this.flight) {
      const f = this.flight;
      const t = Math.min(1, (now - f.start) / f.ms);
      const k = t < 0 ? 0 : 1 - Math.pow(1 - t, 3);
      this.controls.target.lerpVectors(f.from, f.to, k);
      // Interpolate the camera offset on a sphere so rotations swing instead of cutting through the map.
      const a = new THREE.Spherical().setFromVector3(this.tmp.copy(f.camFrom).sub(f.from));
      const b = new THREE.Spherical().setFromVector3(this.tmp.copy(f.camTo).sub(f.to));
      const turn = Math.atan2(Math.sin(b.theta - a.theta), Math.cos(b.theta - a.theta));
      this.camera.position
        .setFromSphericalCoords(a.radius + (b.radius - a.radius) * k, a.phi + (b.phi - a.phi) * k, a.theta + turn * k)
        .add(this.controls.target);
      if (t >= 1) this.flight = null;
      this.lastActive = now;
      this.dirty = true;
    }
    this.controls.update();

    // Full rate while the view is moving; idle water ripples need only ~30 fps, leaving CPU for the simulation.
    const active = now - this.lastActive < 250;
    const idleDue = this.animate && now - this.lastFrame > 32;
    if (!this.dirty && !idleDue) return;
    if (!active && now - this.lastFrame < 30) return;
    const viewChanged = this.dirty;
    this.dirty = false;
    this.lastFrame = now;

    if (this.hoverAt) {
      const at = this.hoverAt;
      this.hoverAt = null;
      this.setHover(this.tileAt(at.x, at.y));
    }
    const distance = this.camera.position.distanceTo(this.controls.target);
    this.uniforms.uTime.value = this.animate ? now / 1000 : 0;
    this.uniforms.uMarker.value = THREE.MathUtils.clamp(distance / 34, 1, 2.4);
    this.beam.scale.set(this.uniforms.uMarker.value, 1, this.uniforms.uMarker.value);
    this.renderer.render(this.scene, this.camera);
    if (viewChanged) {
      this.layoutLabels();
      this.callbacks.onView(this.fit / distance, THREE.MathUtils.radToDeg(this.controls.getAzimuthalAngle()));
    }

    this.fps.frames += 1;
    if (now - this.fps.since > 1200) {
      if (this.fps.since > 0) this.callbacks.onFps(Math.round((this.fps.frames * 1000) / (now - this.fps.since)));
      this.fps = { frames: 0, since: now };
    }
  };

  dispose(): void {
    cancelAnimationFrame(this.raf);
    this.controls.dispose();
    this.canvas.removeEventListener("pointerdown", this.onPointerDown);
    this.canvas.removeEventListener("pointermove", this.onPointerMove);
    this.canvas.removeEventListener("pointerup", this.onPointerUp);
    this.canvas.removeEventListener("pointerleave", this.onPointerLeave);
    for (const l of this.labels.values()) l.el.remove();
    this.labels.clear();
    this.scene.traverse((o) => {
      const m = o as THREE.Mesh;
      m.geometry?.dispose();
      for (const mat of Array.isArray(m.material) ? m.material : [m.material]) mat?.dispose();
    });
    for (const g of this.ghostModels.values()) g.dispose();
    this.tileTexture?.dispose();
    this.overlayTexture?.dispose();
    this.sun.shadow.map?.dispose();
    this.renderer.dispose();
  }
}
