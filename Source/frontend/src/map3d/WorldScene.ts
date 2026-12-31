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
  FarmPlotData,
  LabyrinthMarker,
  MapLayer,
  MonsterMarker,
  PartyMarker,
  RoadSegmentData,
  SettlementData,
  SpeciesConfig,
  TileData,
  TowerShot,
  UnclaimedEstateMarker,
  WildlifeMarker,
} from "../types/simulation";
import { SETTLEMENT_TIER_COLORS } from "../utils/mapColors";
import { DETAILED_MODELS, loadDetailedModel } from "./detailedModels";
import { buildingGeometry, cropGeometry, landmarkGeometry, siteGeometry, tentGeometry, BUILDING_MODELS, COTTAGES, SMOKE, WALL_ARMS } from "./buildingModels";
import { isLandscapeLayer, terrainColor } from "./colors";
import { paintOverlay, type OverlayInput } from "./overlay";
import { buildGround, facing, roadDistance, REACH, type GroundField } from "./ground";
import { modelMaterial, smokeMaterial, GROUND_GLSL, NOISE_GLSL } from "./materials";
import {
  beastGeometry, drakeGeometry, farFirGeometry, farOakGeometry, firGeometry, fishGeometry, flowerGeometry, monsterGeometry, oakGeometry, rockGeometry, slimeGeometry, tuftGeometry, wagonGeometry,
  shipGeometry,
} from "./nature";
import { LEVELS, LEVEL_OF, Pace, type MapQuality } from "./quality";
import { BUILDS, FLOOR_GUARDIANS, Herd, type CreatureSpec } from "./creatures";
import { citizenLook, soldierLook, Crowd, PERSON_HEIGHT, type PersonSpec } from "./people";
import { skyAt, hourFor, type Sky } from "./sky";
import { Fall, WEATHER, SPELL_MS, isWeather, weatherFor, type WeatherLook } from "./weather";
import type { Surroundings } from "../audio/ambience";
import { box, merge, paint, tube, untinted } from "./primitives";
import {
  buildHeightField,
  hash01,
  hashString,
  meshHeight,
  pickTile,
  scatterDecor,
  scatterTrees,
  settlementHouses,
  surfaceHeight,
  levelGround,
  type HeightField,
  type ScatterItem,
  type Terrace,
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

const bannerGeometry = () =>
  merge([...untinted([box(0.018, 0.74, 0.018, 0, 0, 0, "#4A3322")]), box(0.26, 0.17, 0.008, 0.138, 0.55, 0, ["#FFFFFF", "cloth"]), ...untinted([paint(new THREE.OctahedronGeometry(0.022).translate(0, 0.76, 0), "#E2B344")])]);
/** A post with a lantern; the head burns once it gets dark. */
const LAMP_HEAD = 0.335;
const lampGeometry = () =>
  merge(untinted([
    box(0.018, 0.32, 0.018, 0, 0, 0, ["#3B2E25", "beam"]), box(0.05, 0.018, 0.05, 0, 0, 0, ["#77716A", "stone"]),
    box(0.034, 0.042, 0.034, 0, LAMP_HEAD - 0.02, 0, ["#FFC56B", "glow"]), box(0.05, 0.01, 0.05, 0, LAMP_HEAD + 0.022, 0, "#2E2723"),
  ]));
/** The sky moves on once the sun has travelled this far (radians); shadows are redrawn with it. */
const SUN_STEP = 0.013;
/** Weather is only drawn while the camera is this close; further out it thins to nothing. */
const WEATHER_FADE = [46, 74];
const DISASTER_WEATHER: Record<string, keyof typeof WEATHER> = { deep_winter_freeze: "snow", regional_drought: "clear", leyline_mana_surge: "storm", brush_wildfire: "clear" };
const gemGeometry = () => paint(new THREE.OctahedronGeometry(0.17).scale(1, 1.35, 1).translate(0, 0.32, 0), "#FFFFFF");

/** How big each creature stands and which body it has. */
const BEASTS: Record<string, [kind: "grazer" | "hunter" | "fish", scale: number]> = {
  plains_stag: ["grazer", 1], dune_gazelle: ["grazer", 0.85], meadow_hare: ["hunter", 0.42], forest_boar: ["hunter", 0.85],
  timber_wolf: ["hunter", 0.9], crag_lynx: ["hunter", 0.75], river_sturgeon: ["fish", 1],
};
const MONSTERS: Record<string, [kind: "brute" | "slime" | "drake", scale: number]> = {
  aether_slime: ["slime", 1], thornback_direwolf: ["brute", 0.9], cinder_elemental: ["brute", 1], runestone_construct: ["brute", 1.25],
  ruin_wraith: ["slime", 1.3], gale_wyvern: ["drake", 1.2], ember_drake: ["drake", 1.45], ancient_ley_guardian: ["brute", 1.6],
  sylvan_briarwarden: ["brute", 1.5], abyssal_stoneback: ["brute", 1.4], archon_of_ash: ["brute", 1.5], riftweaver_tempest: ["brute", 1.6], crowned_aether_sovereign: ["brute", 1.7],
};
/** Simple shapes for what soldiers ride and sail in. */
const MOUNTS: Record<string, [kind: "hunter" | "ship", scale: number]> = { war_horse: ["hunter", 1.32], war_ship: ["ship", 1.05] };
const HORSES = ["#7A4A2C", "#4A2F20", "#9A6A44", "#2E2622", "#B9B2A6"];
/** Height of a deck above the water. */
const DECK = 0.034;
/** The middle of the ship lies this far ahead of its captain. */
const HELM = 0.31;
/** Where a crew stands: the captain in the stern, the others along the deck. */
const CREW: Array<[number, number]> = [[0, 0], [-0.065, 0.5], [0.065, 0.43], [-0.07, 0.19], [0.07, 0.12]];
const CROPS: Record<string, [kind: "sprout" | "grain", height: number, color: string]> = {
  planted: ["sprout", 0.035, "#9CC25A"], growing: ["sprout", 0.085, "#5C9A41"], ready: ["grain", 0.19, "#E8BE4E"], withered: ["grain", 0.1, "#8A7350"],
};
/** Height of each settlement's tallest roof, for its name and crown. */
const SKYLINE: Record<string, number> = { city: 2.3, town: 1.62, village: 1.15, hamlet: 0.72, encampment: 0.66 };
/** Radius taken up by the building at a settlement's heart. */
const HEART: Record<string, number> = { city: 0.86, town: 0.66, village: 0.5, hamlet: 0.4, encampment: 0.44 };
/** Beyond this camera distance woods are drawn simply and grass not at all. */
const NEAR_VIEW = 42;
/** Radius around the view within which trees and grass get their full detail, in tiles. */
const DETAIL = 26;
/** How high the crystal floats over the foot of the labyrinth tower. */
const CRYSTAL_HEIGHT = 1.58;
const MAX_SMOKE = 260;
const BAKED_LIGHT = new THREE.Color(1.3, 1.3, 1.3);
const PUFFS = 4;

/** Fired-clay roofs carrying a hint of the tier colour, so a city reads as a place rather than a marker. */
const roofColor = (tier: keyof typeof SETTLEMENT_TIER_COLORS, base = "#B25A3C") =>
  `#${new THREE.Color(base).lerp(new THREE.Color(SETTLEMENT_TIER_COLORS[tier]), 0.1).getHexString()}`;
const COTTAGE_ROOFS = [["#CDA758", "#BF9A4F"], ["#AE5138", "#84543A", "#5A6E86"], ["#B4603C", "#6E5A48", "#5A6E86"]];

/** Instanced mesh that grows on demand and can scale with camera distance to stay legible. */
class Swarm {
  mesh: THREE.InstancedMesh;
  private readonly dummy = new THREE.Object3D();
  private readonly color = new THREE.Color();
  private cut!: THREE.InstancedBufferAttribute;
  private n = 0;
  /** Height of the model above ground. */
  readonly height: number;

  constructor(
    private readonly parent: THREE.Object3D,
    private readonly geometry: THREE.BufferGeometry,
    private readonly material: THREE.Material,
    private readonly shadows: boolean
  ) {
    geometry.computeBoundingBox();
    this.height = geometry.boundingBox!.max.y;
    this.mesh = this.allocate(16);
  }

  private allocate(capacity: number): THREE.InstancedMesh {
    const mesh = new THREE.InstancedMesh(this.geometry, this.material, capacity);
    mesh.setColorAt(0, this.color.set("#ffffff"));
    this.geometry.dispose(); // the GPU copy goes with the attribute it held
    this.cut = new THREE.InstancedBufferAttribute(new Float32Array(capacity), 1);
    this.geometry.setAttribute("aCut", this.cut);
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

  /** `cut` hides everything above that height of the model: a wall half built, or half fallen. */
  add(x: number, y: number, z: number, scale: number, rot: number, color: string, shade = 1, rise = 1, cut = 0): void {
    this.dummy.position.set(x, y, z);
    this.dummy.rotation.y = rot;
    this.dummy.scale.set(scale, scale * rise, scale);
    this.dummy.updateMatrix();
    this.mesh.setMatrixAt(this.n, this.dummy.matrix);
    this.mesh.setColorAt(this.n, this.color.set(color).multiplyScalar(shade));
    this.cut.setX(this.n, cut);
    this.n += 1;
  }

  end(): void {
    this.mesh.count = this.n;
    this.mesh.visible = this.n > 0;
    this.cut.needsUpdate = true;
    this.mesh.instanceMatrix.needsUpdate = true;
    if (this.mesh.instanceColor) this.mesh.instanceColor.needsUpdate = true;
  }

  dispose(): void {
    this.mesh.dispose();
    this.geometry.dispose();
  }
}

/** Fighting armies carry their name below the troops, so it does not cover the name of the city they attack. */
const armyLabelHeight = (a: ArmyView): number => (a.status === "fighting" ? -0.55 : 1.05);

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
  private readonly ambient = new THREE.HemisphereLight("#DCEBFF", "#6B5A45", 1.55);
  private readonly haze = new THREE.FogExp2("#AEB8BE", 0);
  private readonly rain: Fall;
  private readonly snowfall: Fall;
  private readonly halos: THREE.Points;
  private readonly lamps: Swarm;
  private dayMode = "cycle";
  private weatherMode = "auto";
  private readonly openedAt = performance.now();
  private worldNumber = 0;
  private stormZones: Array<{ x: number; y: number; r: number; kind: keyof typeof WEATHER }> = [];
  private sky: Sky = skyAt(13);
  private hour = 13;
  /** The weather as it shows now; it eases towards what the place calls for. */
  private readonly look: WeatherLook = { ...WEATHER.clear };
  private snowOnGround = 0;
  private flash = { next: 0, at: -1e9, count: 0 };
  private readonly sunAt = new THREE.Vector3(-0.85, 0.95, 0.35).normalize();
  private built: BuildingData[] = [];
  private readonly shade = new THREE.Color();
  /** Whom the camera travels with, and the tile they are on when they are not drawn themselves. */
  private follow: { id: string; x: number; y: number } | null = null;
  private followRests = 0;
  private veil = "";
  private readonly uniforms = {
    uNight: { value: 0 },
    uSnow: { value: 0 },
    uWet: { value: 0 },
    uClouds: { value: 0 },
    uDaylight: { value: 1 },
    uOverlay: { value: null as THREE.Texture | null },
    uTiles: { value: new THREE.Vector2(64, 64) },
    uNatural: { value: 1 },
    uMuted: { value: 0 },
    uPeak: { value: 6 },
    uTime: { value: 0 },
    uMarker: { value: 1 },
    uTileData: { value: null as THREE.Texture | null },
    uGround: { value: null as THREE.DataTexture | null },
  };

  private hf: HeightField | null = null;
  /** Heights before anyone built on them. */
  private wildHeights = new Float32Array(0);
  private terraceKey = "";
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
  private readonly solid = modelMaterial(this.uniforms);
  /** Like `solid`, but grows as the camera pulls back so that small things stay visible. */
  private readonly pawn = modelMaterial(this.uniforms, {}, true);

  private readonly firs: Swarm;
  private readonly oaks: Swarm;
  private readonly farFirs: Swarm;
  private readonly farOaks: Swarm;
  private readonly rocks: Swarm;
  private readonly tufts: Swarm;
  private readonly flowers: Swarm;
  private readonly cottages: Swarm[];
  private readonly crops: Record<"sprout" | "grain", Swarm>;
  private readonly smoke: Swarm;
  private readonly tents: Swarm;
  private readonly buildings: Record<string, Swarm>;
  private readonly sites: Swarm;
  private readonly spots: THREE.InstancedMesh;
  private readonly ghost: THREE.Mesh;
  private readonly ghostMaterial: THREE.MeshLambertMaterial;
  private readonly ghostModels = new Map<string, THREE.BufferGeometry>();
  private tool: BuildTool | null = null;
  private readonly landmarks: Record<string, Swarm>;
  private readonly crowns: Swarm;
  private readonly crowd: Crowd;
  private readonly herd: Herd;
  private readonly gems: Swarm;
  private readonly wallArms: Record<string, Swarm>;
  private readonly banners: Swarm;
  private readonly line: THREE.InstancedMesh;
  private readonly shotLines: THREE.LineSegments;
  private armies: ArmyView[] = [];
  /** The colour of the realm each settlement belongs to. */
  private realmColors = new Map<string, string>();
  private armyPos = new Map<string, THREE.Vector3>();
  private selectedArmyId: string | null = null;
  private readonly carts: Swarm;

  private readonly hoverLine: THREE.LineLoop;
  private readonly tileLine: THREE.LineLoop;
  private readonly buildingLine: THREE.LineLoop;
  private readonly beam: THREE.Mesh;
  private readonly footRing: THREE.Mesh;
  private readonly settlementRing: THREE.Mesh;
  /** Floats over the labyrinth tower and slowly turns. */
  private readonly crystal: THREE.Mesh;

  private readonly labels = new Map<string, Label>();
  private settlements: SettlementData[] = [];
  private selectedSettlementId: string | null = null;
  private readonly tileOf = new Map<string, { x: number; y: number }>();
  /** Radius of whatever stands in the middle of a tile, so people keep to the streets around it. */
  private solidTiles = new Map<number, number>();
  private field: GroundField | null = null;
  private fieldKey = "";
  private groundTexture: THREE.DataTexture | null = null;
  /** Everything growing on the land; `layScenery` hands the part in view to the detailed models. */
  private scenery: Array<{ near: Swarm; far: Swarm | null; item: ScatterItem; color: string }> = [];
  /** Everything people have built. `layScenery` gives what is in view its detailed model. */
  private placed: Array<{ key: string; at: Parameters<Swarm["add"]> }> = [];
  /** The simple model of everything in `placed`; `detailed` uses the same names. */
  private readonly simple: Record<string, Swarm>;
  private readonly detailed: Record<string, Swarm> = {};
  /** The same models for what is half built or broken open, where the insides of the walls show. */
  private readonly opened: Record<string, Swarm> = {};
  private readonly ghostLooks: Record<string, { geometry: THREE.BufferGeometry; material: THREE.MeshLambertMaterial }> = {};
  private readonly asked = new Set<string>();
  private detailOn = true;
  private quality: MapQuality = "auto";
  /** Which of LEVELS is drawn now. */
  private level = 0;
  private readonly pace = new Pace();
  private gone = false;
  private sceneryAt = { x: Infinity, z: Infinity, near: false };
  /** The labyrinth, once found, stands in a clearing; `gate` is the way its door looks. */
  private glade: { tx: number; ty: number; gate: number } | null = null;
  private crystalAt = 0;
  private lastMarkers: MarkerInput | null = null;
  private selectedCitizenId: string | null = null;
  private readonly frustum = new THREE.Frustum();
  private readonly viewMatrix = new THREE.Matrix4();
  private shadowSpan = { x: 0, z: 0, half: 0, at: 0 };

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

    this.scene.add(this.ambient);
    this.scene.fog = this.haze;
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(2048, 2048);
    this.scene.add(this.sun, this.sun.target);

    this.terrainMaterial = this.makeTerrainMaterial();
    this.waterMaterial = this.makeWaterMaterial();

    this.firs = new Swarm(this.scene, firGeometry(), this.solid, true);
    this.oaks = new Swarm(this.scene, oakGeometry(), this.solid, true);
    this.farFirs = new Swarm(this.scene, farFirGeometry(), this.solid, true);
    this.farOaks = new Swarm(this.scene, farOakGeometry(), this.solid, true);
    this.rocks = new Swarm(this.scene, rockGeometry(), this.solid, true);
    this.tufts = new Swarm(this.scene, tuftGeometry(), this.solid, false);
    this.flowers = new Swarm(this.scene, flowerGeometry(), this.solid, false);
    this.cottages = COTTAGES.map((make) => new Swarm(this.scene, make(), this.solid, true));
    this.crops = { sprout: new Swarm(this.scene, cropGeometry("sprout"), this.solid, false), grain: new Swarm(this.scene, cropGeometry("grain"), this.solid, true) };
    this.smoke = new Swarm(this.scene, paint(new THREE.IcosahedronGeometry(0.06, 1), "#FFFFFF"), smokeMaterial(this.uniforms), false);
    this.lamps = new Swarm(this.scene, lampGeometry(), this.solid, false);
    this.halos = this.makeHalos();
    this.rain = new Fall(this.scene, "rain", 2600);
    this.snowfall = new Fall(this.scene, "snow", 2200);
    this.tents = new Swarm(this.scene, tentGeometry(), this.solid, true);
    this.buildings = Object.fromEntries(
      Object.keys(BUILDING_MODELS).map((t) => [t, new Swarm(this.scene, buildingGeometry(t), this.solid, true)])
    );
    this.sites = new Swarm(this.scene, siteGeometry(), this.solid, true);
    // Legal spots and ghost ignore depth, so hills never hide where you can build.
    this.spots = new THREE.InstancedMesh(
      new THREE.PlaneGeometry(0.9, 0.9).rotateX(-Math.PI / 2),
      new THREE.MeshBasicMaterial({ color: "#6BE38A", transparent: true, opacity: 0.3, depthTest: false, fog: false }),
      MAX_SPOTS
    );
    this.line = new THREE.InstancedMesh(
      new THREE.BoxGeometry(0.8, 0.3, 0.8).translate(0, 0.15, 0),
      new THREE.MeshBasicMaterial({ transparent: true, opacity: 0.6, depthTest: false, fog: false }),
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
    this.ghostMaterial = modelMaterial(this.uniforms, { transparent: true, opacity: 0.82 });
    this.ghost = new THREE.Mesh(new THREE.BufferGeometry(), this.ghostMaterial);
    this.ghost.visible = false;
    this.ghost.renderOrder = 4;
    this.scene.add(this.spots, this.ghost);
    this.landmarks = Object.fromEntries(
      ["encampment", "hamlet", "village", "town", "city", "ruins"].map((t) => [t, new Swarm(this.scene, landmarkGeometry(t), this.solid, true)])
    );
    this.simple = {
      ...this.buildings,
      ...Object.fromEntries(Object.entries(this.wallArms).map(([t, s]) => [`arm_${t}`, s])),
      ...Object.fromEntries(Object.entries(this.landmarks).map(([t, s]) => [`centre_${t}`, s])),
      ...Object.fromEntries(this.cottages.map((s, i) => [`cottage_${i}`, s])),
      tent: this.tents,
      labyrinth: new Swarm(
        this.scene,
        merge([tube(0.32, 0.45, 0.3, 8, 0, -0.08, 0, "#3A3350"), tube(0.17, 0.27, 1, 8, 0, 0.2, 0, "#4B4168")]),
        this.solid,
        true
      ),
    };
    this.crowns = new Swarm(this.scene, paint(new THREE.OctahedronGeometry(0.075).scale(1, 1.6, 1), "#FFFFFF"), new THREE.MeshBasicMaterial({ vertexColors: true }), false);
    this.crowd = new Crowd(this.scene, this.uniforms, () => this.invalidate());
    this.banners = new Swarm(this.scene, bannerGeometry(), this.pawn, false);
    this.gems = new Swarm(this.scene, gemGeometry(), this.pawn, false);
    const small = (geometry: THREE.BufferGeometry) => new Swarm(this.scene, geometry, this.pawn, false);
    this.carts = small(wagonGeometry());
    this.herd = new Herd(
      this.scene,
      this.uniforms,
      Object.fromEntries(Object.entries({ ...BEASTS, ...MONSTERS, ...MOUNTS }).map(([kind, [shape, scale]]) => [kind, { shape, scale }])),
      {
        grazer: () => beastGeometry("grazer").rotateY(-Math.PI / 2), hunter: () => beastGeometry("hunter").rotateY(-Math.PI / 2), fish: () => fishGeometry().rotateY(-Math.PI / 2),
        ship: shipGeometry, brute: monsterGeometry, slime: slimeGeometry, drake: drakeGeometry,
      },
      this.pawn,
      () => this.invalidate()
    );
    this.herd.leader = (id) => this.crowd.positionOf("armies", id);

    this.hoverLine = this.makeTileLine("#FFFFFF", 0.75);
    this.tileLine = this.makeTileLine("#5DE4F5", 1);
    this.buildingLine = this.makeTileLine("#FFD84D", 1);
    this.beam = new THREE.Mesh(
      new THREE.CylinderGeometry(0.035, 0.035, 5, 10, 1, true).translate(0, 2.5, 0),
      new THREE.MeshBasicMaterial({ color: "#FFD36B", transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide })
    );
    this.settlementRing = new THREE.Mesh(
      new THREE.TorusGeometry(1, 0.009, 6, 96).rotateX(Math.PI / 2),
      new THREE.MeshBasicMaterial({ color: "#5DE4F5", depthTest: false, transparent: true })
    );
    this.crystal = new THREE.Mesh(
      new THREE.OctahedronGeometry(0.17).scale(1, 1.75, 1),
      new THREE.MeshStandardMaterial({ color: "#C68BFF", emissive: "#7A2FD0", emissiveIntensity: 0.4, roughness: 0.2, flatShading: true })
    );
    this.crystal.castShadow = true;
    this.footRing = new THREE.Mesh(
      new THREE.TorusGeometry(0.115, 0.005, 6, 40).rotateX(Math.PI / 2),
      new THREE.MeshBasicMaterial({ color: "#FFD36B", transparent: true, opacity: 0.9, fog: false })
    );
    for (const o of [this.beam, this.settlementRing, this.crystal, this.footRing]) {
      o.visible = false;
      this.scene.add(o);
    }

    this.controls = new MapControls(this.camera, canvas);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.12;
    this.controls.zoomToCursor = true;
    this.controls.zoomSpeed = 1.4;
    this.controls.maxPolarAngle = MAX_TILT;
    this.controls.minDistance = 1.3;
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
          uniform sampler2D uOverlay; uniform vec2 uTiles; uniform float uNatural, uPeak, uMuted, uNight, uSnow, uWet, uClouds, uTime;
          #define REACH ${REACH.toFixed(2)}
          ${NOISE_GLSL}${GROUND_GLSL}`
        )
        .replace(
          "#include <map_fragment>",
          `vec2 tile = vMapUv * uTiles;
          // Warp lookups slightly so biome borders look organic rather than square; data layers stay exact.
          vec2 warp = (vec2(vnoise(tile * 1.7), vnoise(tile * 1.7 + 31.0)) - 0.5) * 0.95 * uNatural;
          vec3 ground = texture2D(map, (tile + warp) / uTiles).rgb;
          float grain = vnoise(tile * 5.0) * 0.6 + vnoise(tile * 14.0) * 0.4;
          // Broad meadows of lighter and darker grass, with blades showing up close.
          float close = 1.0 - smoothstep(0.012, 0.05, max(fwidth(tile.x), fwidth(tile.y)));
          float blades = close > 0.0 ? vnoise(tile * vec2(70.0, 38.0)) * 0.5 + vnoise(tile * vec2(41.0, 83.0)) * 0.5 : 0.5;
          ground *= mix(1.0, (0.82 + grain * 0.36) * (0.9 + 0.2 * vnoise(tile * 0.45)) * mix(1.0, 0.72 + 0.56 * blades, close * 0.75), uNatural);
          ground.rg *= mix(vec2(1.0), vec2(0.94, 1.03) + vec2(0.14, -0.04) * vnoise(tile * 0.8 + 19.0), uNatural);
          float slope = 1.0 - normalize(vUp).y;
          float high = vLand.y / uPeak;
          ground = mix(ground, vec3(0.24, 0.215, 0.195) * (0.7 + grain * 0.6), uNatural * smoothstep(0.16, 0.42, slope) * smoothstep(0.05, 0.2, high));
          ground = mix(ground, vec3(0.86, 0.9, 0.95), uNatural * smoothstep(0.46, 0.62, high + (grain - 0.5) * 0.16) * (1.0 - smoothstep(0.4, 0.75, slope)));
          // Quieten the landscape when borders or trade lines are the subject.
          ground = mix(ground, vec3(dot(ground, vec3(0.3, 0.59, 0.11))) * 0.62, uMuted);
          if (uNatural > 0.5 && vLand.y > 0.0) ground = paveGround(ground, tile, vMapUv);
          ground *= 1.0 - 0.24 * uWet * uNatural;
          vec4 trodden = texture2D(uGround, vMapUv); // feet and wheels keep the ways half clear
          ground = mix(ground, vec3(0.84, 0.88, 0.94) * (0.9 + 0.12 * grain), uNatural * uSnow * (1.0 - 0.55 * smoothstep(0.55, 0.8, max(trodden.r, trodden.g))) * smoothstep(0.25, 0.6, grain * 0.5 + uSnow * 0.55) * (1.0 - smoothstep(0.25, 0.55, slope)));
          // Shadows of passing clouds.
          float cloud = vnoise(tile * 0.11 + vec2(uTime * 0.035, uTime * 0.012)) * 0.65 + vnoise(tile * 0.27 + vec2(uTime * 0.05, 3.0)) * 0.35;
          ground *= 1.0 - uNatural * uClouds * smoothstep(0.42, 0.68, cloud);
          vec4 over = texture2D(uOverlay, vMapUv);
          diffuseColor.rgb *= mix(ground, over.rgb, over.a);`
        )
        .replace(
          "#include <emissivemap_fragment>",
          `#include <emissivemap_fragment>
          // Pools of lamplight.
          if (uNight > 0.0) {
            float lamp = texture2D(uGround, vMapUv).a;
            lamp *= lamp * (0.92 + 0.08 * vnoise(vec2(uTime * 5.0, floor(vMapUv.x * uTiles.x) * 3.0)));
            totalEmissiveRadiance += diffuseColor.rgb * vec3(1.0, 0.58, 0.24) * lamp * uNight * uNatural * 1.9;
          }`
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

  /** The glow around lamps and forges. */
  private makeHalos(): THREE.Points {
    const mat = new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
      uniforms: { uNight: this.uniforms.uNight, uTime: this.uniforms.uTime, uPixels: { value: 1000 } },
      vertexShader: `uniform float uNight, uTime, uPixels; varying float vOn;
        void main() { gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
          float size = uPixels * 0.62 / gl_Position.w; gl_PointSize = max(2.5, size);
          vOn = uNight * (0.88 + 0.12 * sin(uTime * 7.0 + position.x * 31.0) * sin(uTime * 4.3 + position.z * 17.0)) * min(1.0, 0.45 + size / 14.0); }`,
      fragmentShader: `varying float vOn; void main() { float d = 1.0 - min(1.0, length(gl_PointCoord - 0.5) * 2.0);
          gl_FragColor = vec4(vec3(1.0, 0.62, 0.26) * (d * d * d * 0.75 + smoothstep(0.75, 1.0, d) * 0.5) * vOn, 1.0); }`,
    });
    const points = new THREE.Points(new THREE.BufferGeometry(), mat);
    points.frustumCulled = false;
    points.renderOrder = 2;
    points.visible = false;
    this.scene.add(points);
    return points;
  }

  // ── Sky and weather ──────────────────────────────────────────────────────

  /** `day`: cycle, day, evening, night or an hour. `weather`: auto, off or one kind. */
  setSky(day: string, weather: string): void {
    this.dayMode = day;
    this.weatherMode = weather;
    this.shadowSpan.half = 0;
    this.invalidate();
  }

  setWorldWeather(worldId: string, disasters: Array<{ disaster_type: string; x: number; y: number; radius: number; status: string }>): void {
    this.worldNumber = hashString(worldId) % 100000;
    this.stormZones = disasters
      .filter((d) => d.status === "active" && d.disaster_type in DISASTER_WEATHER)
      .map((d) => ({ x: d.x, y: d.y, r: d.radius + 2, kind: DISASTER_WEATHER[d.disaster_type] }));
  }

  private weatherHere(now: number): WeatherLook {
    if (this.weatherMode === "off" || this.uniforms.uNatural.value < 0.5 || this.uniforms.uMuted.value > 0) return WEATHER.clear;
    if (isWeather(this.weatherMode)) return WEATHER[this.weatherMode];
    if (!this.animate) return WEATHER.clear;
    const { width, height } = this.hf!;
    const x = THREE.MathUtils.clamp(Math.floor(this.controls.target.x + width / 2), 0, width - 1);
    const y = THREE.MathUtils.clamp(Math.floor(this.controls.target.z + height / 2), 0, height - 1);
    const zone = this.stormZones.find((z) => Math.hypot(z.x - x, z.y - y) <= z.r);
    if (zone) return WEATHER[zone.kind];
    const tile = this.tiles[y * width + x];
    return tile ? WEATHER[weatherFor(tile, this.worldNumber, Math.floor((now - this.openedAt) / SPELL_MS))] : WEATHER.clear;
  }

  /** Eases the light and the weather towards what this hour and this place call for. */
  private updateSky(dt: number, now: number, distance: number): void {
    // Maps of numbers stay in plain daylight, where their colours can be trusted.
    const plain = this.uniforms.uNatural.value < 0.5 || this.uniforms.uMuted.value > 0;
    this.hour = plain ? 13 : hourFor(this.dayMode, now - this.openedAt, this.animate);
    const sky = skyAt(this.hour);
    this.sky = sky;
    const want = this.weatherHere(now);
    const { look } = this;
    const ease = dt > 0 ? 1 - Math.exp(-dt / 2.2) : 1;
    for (const k of Object.keys(look) as Array<keyof WeatherLook>) look[k] += (want[k] - look[k]) * ease;
    const seen = 1 - THREE.MathUtils.smoothstep(distance, WEATHER_FADE[0], WEATHER_FADE[1]);
    // Snow lies for a while after it has stopped falling.
    this.snowOnGround += (look.snow - this.snowOnGround) * (dt > 0 ? 1 - Math.exp(-dt / (look.snow > this.snowOnGround ? 14 : 30)) : 1);

    let bolt = 0;
    if (dt > 0 && look.thunder > 0.6 && seen > 0.3) {
      if (now > this.flash.next) {
        if (this.flash.next > 0) {
          this.flash.at = now;
          this.flash.count += 1;
        }
        this.flash.next = now + 7000 + Math.random() * 14000;
      }
      // One soft swell of light, never a flicker.
      const since = (now - this.flash.at) / 1000;
      bolt = since < 0.9 ? Math.min(1, since / 0.09) * Math.exp(-Math.max(0, since - 0.09) * 5) : 0;
    } else if (look.thunder < 0.5) this.flash.next = 0;

    const gloom = look.gloom * seen;
    this.sun.color.setRGB(...sky.light, THREE.SRGBColorSpace);
    this.sun.intensity = sky.lightPower * (1 - 0.72 * gloom);
    this.ambient.color.setRGB(...sky.above, THREE.SRGBColorSpace).lerp(this.shade.setRGB(0.52, 0.56, 0.62), gloom * 0.45 * (1 - sky.night));
    this.ambient.groundColor.setRGB(...sky.below, THREE.SRGBColorSpace);
    this.ambient.intensity = sky.ambientPower * (1 - 0.1 * gloom) + bolt * 1.5;
    const daylight = THREE.MathUtils.clamp((sky.lightPower * 0.55 + sky.ambientPower) / 2.9, 0.3, 1);
    this.uniforms.uDaylight.value = daylight;
    // Lamps are also lit under a black sky.
    this.uniforms.uNight.value = Math.max(sky.night, gloom > 0.75 ? (gloom - 0.75) * 1.6 : 0);
    this.uniforms.uWet.value = look.rain * seen;
    this.uniforms.uSnow.value = this.snowOnGround * seen;
    this.uniforms.uClouds.value = this.weatherMode === "off" || !this.animate ? 0 : (0.16 + 0.12 * look.gloom) * (1 - sky.night);
    this.haze.density = ((look.fog * 0.62) / Math.max(4, distance)) * seen;
    this.haze.color.setRGB(0.6, 0.65, 0.7).lerp(this.shade.setRGB(0.68, 0.5, 0.3), look.dust).multiplyScalar(0.14 + 0.86 * daylight * daylight);
    const pixels = this.renderer.domElement.height / (2 * Math.tan(THREE.MathUtils.degToRad(this.camera.fov / 2)));
    const target = this.controls.target;
    this.rain.update(look.rain * seen, target, distance, now / 1000, look.wind, 0.35 + 0.65 * daylight, pixels);
    this.snowfall.update(look.snow * seen, target, distance, now / 1000, look.wind, 0.4 + 0.6 * daylight, pixels);
    this.halos.visible = this.uniforms.uNight.value > 0.02;
    (this.halos.material as THREE.ShaderMaterial).uniforms.uPixels.value = pixels;

    const [r, g, b] = sky.back;
    const veil = `rgba(${Math.round(r * 255)},${Math.round(g * 255)},${Math.round(b * 255)},${sky.backAlpha.toFixed(2)})`;
    if (veil !== this.veil) {
      this.veil = veil;
      this.canvas.parentElement!.style.backgroundColor = veil;
    }
  }

  /** What there is to hear around the spot the camera looks at. */
  surroundings(): Surroundings | null {
    const hf = this.hf;
    if (!hf) return null;
    const distance = this.camera.position.distanceTo(this.controls.target);
    const [cx, cy] = [this.controls.target.x + hf.width / 2, this.controls.target.z + hf.height / 2];
    const reach = THREE.MathUtils.clamp(distance * 0.45, 4, 14);
    const count = { land: 0, forest: 0, water: 0, cold: 0 };
    for (let y = Math.max(0, Math.floor(cy - reach)); y <= Math.min(hf.height - 1, cy + reach); y += 1) {
      for (let x = Math.max(0, Math.floor(cx - reach)); x <= Math.min(hf.width - 1, cx + reach); x += 1) {
        const t = this.tiles[y * hf.width + x];
        if (!t) continue;
        count.land += 1;
        if (t.biome === "forest") count.forest += 1;
        if (t.biome === "water") count.water += 1;
        if (t.temperature < 0.25 || t.seasonal_condition === "freezing") count.cold += 1;
      }
    }
    const by = (x: number, y: number) => Math.max(0, 1 - Math.hypot(x + 0.5 - cx, y + 0.5 - cy) / (reach * 1.5));
    let [town, work, battle] = [0, 0, 0];
    for (const s of this.settlements) if (s.status !== "abandoned") town += by(s.x, s.y) * Math.min(1, s.resident_count / 45);
    for (const b of this.built) {
      if (b.status === "under_construction") work += by(b.x, b.y) * 0.5;
      else if (b.building_type === "smithy" || b.building_type === "smeltery") work += by(b.x, b.y) * 0.45;
    }
    for (const a of this.armies) if (a.status === "fighting") battle += by(a.x, a.y) * Math.min(1, 0.35 + a.count / 30);
    const seen = 1 - THREE.MathUtils.smoothstep(distance, WEATHER_FADE[0], WEATHER_FADE[1]);
    const n = Math.max(1, count.land);
    return {
      near: 1 - THREE.MathUtils.clamp((distance - 5) / 60, 0, 1), night: this.sky.night,
      forest: Math.min(1, (count.forest / n) * 1.6), water: Math.min(1, (count.water / n) * 1.8), cold: count.cold / n,
      town: Math.min(1, town), work: Math.min(1, work), battle: Math.min(1, battle),
      rain: this.look.rain * seen, snow: this.look.snow * seen, wind: this.look.wind * (0.4 + 0.6 * seen),
      flashes: this.flash.count, dawnOrDusk: this.dayMode === "cycle" && ((this.hour > 6 && this.hour < 7) || (this.hour > 18 && this.hour < 19)),
    };
  }

  private makeTileLine(color: string, opacity: number): THREE.LineLoop {
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(new Float32Array(16 * 3), 3));
    const line = new THREE.LineLoop(geo, new THREE.LineBasicMaterial({ color, transparent: true, opacity, depthTest: false, fog: false }));
    line.frustumCulled = false;
    line.renderOrder = 5;
    line.visible = false;
    this.scene.add(line);
    return line;
  }

  // ── Data updates ─────────────────────────────────────────────────────────

  /** Rebuilds geometry only when the landscape itself changed (new world), not on seasonal updates. */
  /** Reads a detailed model the first time it is wanted. Until it arrives, and if it cannot be read, the simple one stands in. */
  private wantDetailed(key: string): void {
    const url = DETAILED_MODELS[key];
    if (!url || this.asked.has(key)) return;
    this.asked.add(key);
    loadDetailedModel(url, Math.min(8, this.renderer.capabilities.getMaxAnisotropy()))
      .then(({ geometry, map }) => {
        if (this.gone) {
          geometry.dispose();
          map.dispose();
          return;
        }
        // The pictures are painted a little dark, with their own soft shadows.
        const look = (side: THREE.Side) => modelMaterial(this.uniforms, { map, color: BAKED_LIGHT, side });
        this.opened[key] = new Swarm(this.scene, geometry.clone(), look(THREE.DoubleSide), true);
        this.detailed[key] = new Swarm(this.scene, geometry, look(THREE.FrontSide), true);
        this.opened[key].end();
        this.detailed[key].end();
        this.ghostLooks[key] = { geometry, material: modelMaterial(this.uniforms, { map, transparent: true, opacity: 0.82 }) };
        this.sceneryAt.x = Infinity;
        this.dressGhost();
        this.moveGhost(this.hoveredTile);
        this.invalidate();
      })
      .catch((err) => console.warn(`The simple model stays for ${key}.`, err));
  }

  /** Rich or light; on "auto" the map starts rich and draws less once the computer cannot keep up. */
  setQuality(quality: MapQuality): void {
    if (quality === this.quality) return;
    this.quality = quality;
    this.setLevel(quality === "auto" ? 0 : LEVEL_OF[quality]);
  }

  private setLevel(level: number): void {
    this.pace.restart();
    if (level === this.level) return;
    this.level = level;
    const { shadows, detailed } = LEVELS[level];
    this.sun.castShadow = shadows > 0;
    if (shadows > 0) this.sun.shadow.mapSize.set(shadows, shadows);
    this.sun.shadow.map?.dispose();
    this.sun.shadow.map = null;
    this.shadowSpan.half = 0;
    this.sceneryAt.x = Infinity;
    this.setDetailed(detailed);
    const size = this.renderer.getSize(new THREE.Vector2());
    this.resize(size.x, size.y);
  }

  /** Detailed buildings close to the camera, or the simple ones everywhere. */
  private setDetailed(on: boolean): void {
    if (on === this.detailOn) return;
    this.detailOn = on;
    this.crowd.setDetailed(on);
    this.herd.setDetailed(on);
    this.sceneryAt.x = Infinity;
    this.dressGhost();
    this.moveGhost(this.hoveredTile);
    this.invalidate();
  }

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
    this.wildHeights = new Float32Array(hf.data);
    this.terraceKey = "";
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
    this.shadowSpan.half = 0;
    this.camera.far = size * 8;
    this.camera.near = Math.max(0.1, size / 640);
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
    this.realmColors = new Map(input.territoryCells.filter((c) => c.layer !== "overlap").map((c) => [c.settlement_id, c.color]));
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
    farms: FarmPlotData[],
    roads: RoadSegmentData[],
    selectedSettlementId: string | null,
    layer: MapLayer,
    showInfra: boolean
  ): void {
    const hf = this.hf;
    if (!hf) return;
    this.settlements = settlements;
    this.built = showInfra ? buildings : [];
    this.selectedSettlementId = selectedSettlementId;

    this.settleGround(settlements, showInfra ? buildings : [], roads);

    const blocked = new Set<number>();
    for (const f of farms) blocked.add(f.y * hf.width + f.x);
    for (const road of roads) if (road.status !== "abandoned") for (const [x, y] of road.tiles ?? []) blocked.add(y * hf.width + x);
    for (const b of buildings) blocked.add(b.y * hf.width + b.x);
    for (const s of settlements) {
      const reach = s.tier === "city" || s.tier === "town" ? 2 : 1;
      for (let dy = -reach; dy <= reach; dy += 1) for (let dx = -reach; dx <= reach; dx += 1) blocked.add((s.y + dy) * hf.width + s.x + dx);
    }
    const natural = isLandscapeLayer(layer);
    const trees = natural ? scatterTrees(this.tiles, hf.width, blocked, hf.width > 128 ? 16000 : 9000) : [];
    const muted = layer === "territory" || layer === "trade";
    this.scenery = [];
    for (const t of trees) {
      // Firs climb the hills; broadleaved trees fill the lowlands.
      const seed = Math.floor(t.tx * 97) + Math.floor(t.ty * 89) * 1000;
      const fir = hash01(seed, 5) < 0.18 + Math.max(0, surfaceHeight(hf, t.tx, t.ty) / hf.peak) * 5;
      const color = muted ? "#8F8F8F" : fir ? "#FFFFFF" : hash01(seed, 6) < 0.2 ? "#F2E3A0" : "#F4FFE8";
      this.scenery.push({ near: fir ? this.firs : this.oaks, far: fir ? this.farFirs : this.farOaks, item: t, color });
    }
    const decor = natural && !muted ? scatterDecor(this.tiles, hf.width, blocked, 12000) : { rocks: [], tufts: [], flowers: [] };

    const field = this.updateGround(settlements, showInfra ? buildings : [], roads);
    this.lamps.begin(field.lamps.length);
    const glows: number[] = [];
    for (const [lx, ly] of field.lamps) {
      const [x, y, z] = this.ground(lx, ly);
      if (surfaceHeight(hf, lx, ly) <= 0) continue;
      this.lamps.add(x, y, z, 1, 0, "#FFFFFF");
      glows.push(x, y + LAMP_HEAD, z);
    }
    this.lamps.end();
    this.halos.geometry.dispose();
    this.halos.geometry = new THREE.BufferGeometry();
    this.halos.geometry.setAttribute("position", new THREE.Float32BufferAttribute(glows, 3));
    const centres = new Set(settlements.map((s) => s.y * hf.width + s.x));
    // Background dwellings make way for real buildings.
    const built = new Set(
      showInfra ? buildings.filter((b) => b.status !== "abandoned").map((b) => b.y * hf.width + b.x).filter((k) => !centres.has(k)) : []
    );
    this.solidTiles = new Map([...built].map((k) => [k, 0.46]));
    const dry = (t: ScatterItem) =>
      t.tx > 0.1 && t.ty > 0.1 && t.tx < hf.width - 0.1 && t.ty < hf.height - 0.1 && surfaceHeight(hf, t.tx, t.ty) > 0;
    const smoke: Array<[number, number, number, number]> = [];
    const homes = settlements.filter((s) => s.status !== "abandoned").flatMap((s) =>
      settlementHouses(s.id, s.tier, s.x, s.y)
        .filter((h) => dry(h) && !built.has(Math.floor(h.ty) * hf.width + Math.floor(h.tx)) && (s.tier === "encampment" || roadDistance(field, h.tx, h.ty) > 0.24))
        .map((h) => ({ h, s }))
    );
    this.placed = [];
    const settle = (key: string, t: ScatterItem, color: string) => this.placed.push({ key, at: [...this.ground(t.tx, t.ty), t.scale, t.rot, color, t.shade] });
    for (const { h, s } of homes) {
      const seed = Math.floor(h.tx * 131) + Math.floor(h.ty * 127) * 977;
      if (s.tier === "encampment") {
        settle("tent", h, ["#D9C39A", "#C9A877", "#B99A78"][Math.floor(hash01(seed, 1) * 3)]);
        continue;
      }
      // Thatch in the countryside, tall tiled houses in town.
      const grand = s.tier === "city" ? 0.75 : s.tier === "town" ? 0.55 : s.tier === "village" ? 0.25 : 0.05;
      const kind = hash01(seed, 1) < grand ? 1 : hash01(seed, 2) < 0.5 ? 0 : 2;
      const roofs = COTTAGE_ROOFS[kind];
      settle(`cottage_${kind}`, h, roofColor(s.tier, roofs[Math.floor(hash01(seed, 3) * roofs.length)]));
      if (hash01(seed, 4) < 0.3) {
        const [x, y, z] = this.ground(h.tx, h.ty);
        smoke.push([x, y + [0.36, 0.52, 0.4][kind] * h.scale, z, hash01(seed, 6)]);
      }
    }
    this.sites.begin(buildings.length);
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
        const home = settlements.find((s) => s.id === b.settlement_id);
        // Fronts face the way into town, with a little wobble so they look settled rather than stamped.
        let rot = (home ? facing(b.x, b.y, home.x, home.y) : 0) * (Math.PI / 2) + (hash01(seed, 4) - 0.5) * 0.12;
        if (b.building_type === "harbour") rot = this.towardsWater(b.x, b.y) ?? rot;
        let [dx, dz, scale] = [0, 0, 1];
        if (centres.has(b.y * hf.width + b.x)) {
          // The heart of a settlement has its own landmark, so buildings there line the square.
          const a = hash01(seed, 7) * Math.PI * 2;
          const r = (HEART[home?.tier ?? "hamlet"] ?? 0.4) + 0.36;
          [dx, dz, scale] = [Math.sin(a) * r, Math.cos(a) * r, 0.7];
          if (b.building_type !== "harbour") rot = a + Math.PI;
        }
        const top = model.height * scale;
        if (b.status === "under_construction") {
          this.sites.add(x + dx, y, z + dz, scale, rot, "#FFFFFF");
          const done = Math.min(1, b.work_progress / Math.max(1, b.work_required));
          if (done > 0.05) this.placed.push({ key: b.building_type, at: [x + dx, y, z + dz, scale, rot, "#EADFC8", 1, 1, 0.05 + done * model.height * 0.92] });
        } else {
          const damaged = b.status === "damaged";
          this.placed.push({ key: b.building_type, at: [x + dx, y, z + dz, scale, rot, damaged ? "#B5A498" : "#FFFFFF", 1, 1, damaged ? model.height * 0.72 : 0] });
          const vent = SMOKE[b.building_type];
          if (vent && top > 0) {
            const [c, s] = [Math.cos(rot), Math.sin(rot)];
            smoke.push([x + dx + (vent[0] * c + vent[2] * s) * scale, y + vent[1] * scale * (damaged ? 0.7 : 1), z + dz + (vent[2] * c - vent[0] * s) * scale, hash01(seed, 8)]);
          }
        }
      }
    }
    this.sites.end();

    const fires = smoke.slice(0, MAX_SMOKE);
    this.smoke.begin(fires.length * PUFFS);
    for (const [x, y, z, phase] of fires) for (let i = 0; i < PUFFS; i += 1) this.smoke.add(x, y, z, 1, 0, "#E9E4DC", 1, 1, phase + i / PUFFS);
    this.smoke.end();

    const clear = (t: ScatterItem) => roadDistance(field, t.tx, t.ty) > 0.3 && surfaceHeight(hf, t.tx, t.ty) > 0.02;
    this.rocks.begin(decor.rocks.length);
    for (const t of decor.rocks) if (clear(t)) this.place(this.rocks, t, "#FFFFFF", 1);
    this.rocks.end();
    for (const [near, items, colors] of [
      [this.tufts, decor.tufts, ["#FFFFFF", "#E8E6B0", "#D6F0C0"]],
      [this.flowers, decor.flowers, ["#F4F0E6", "#F2C84B", "#C98BE0", "#E8697A", "#7FA8F0"]],
    ] as const) {
      for (const item of items) if (clear(item)) this.scenery.push({ near, far: null, item, color: colors[Math.floor(item.rot * 50) % colors.length] });
    }
    this.sceneryAt.x = Infinity;

    for (const c of Object.values(this.crops)) c.begin(farms.length);
    if (showInfra) {
      for (const f of farms) {
        const crop = CROPS[f.crop_state];
        if (crop) this.crops[crop[0]].add(...this.ground(f.x + 0.5, f.y + 0.5), 1, 0, crop[2], 1, crop[1]);
      }
    }
    for (const c of Object.values(this.crops)) c.end();

    const capitals = settlements.filter((s) => s.is_capital && s.status !== "abandoned");
    this.crowns.begin(capitals.length);
    for (const s of settlements) {
      const ruined = s.status === "abandoned";
      const [x, y, z] = this.ground(s.x + 0.5, s.y + 0.5);
      const heart = ruined ? "ruins" : s.tier in this.landmarks ? s.tier : "hamlet";
      this.placed.push({ key: `centre_${heart}`, at: [x, y, z, 1, ruined ? hash01(hashString(s.id), 5) * Math.PI : 0, ruined ? "#FFFFFF" : roofColor(s.tier, s.tier === "hamlet" ? "#CDA758" : undefined)] });
      this.solidTiles.set(s.y * hf.width + s.x, ruined ? 0.4 : (HEART[s.tier] ?? 0.4));
      if (s.is_capital && !ruined) this.crowns.add(x, y + (SKYLINE[s.tier] ?? 0.7) + 0.12, z, 1, 0, "#FFD84D");
    }
    this.crowns.end();

    const sel = settlements.find((s) => s.id === selectedSettlementId);
    this.settlementRing.visible = Boolean(sel);
    if (sel) {
      const [x, y, z] = this.ground(sel.x + 0.5, sel.y + 0.5);
      this.settlementRing.position.set(x, y + 0.12, z);
      this.settlementRing.scale.setScalar(sel.tier === "city" ? 1.9 : sel.tier === "town" ? 1.6 : 1.1);
    }
    this.syncLabels();
    this.renderer.shadowMap.needsUpdate = true;
    if (this.lastMarkers) this.setMarkers(this.lastMarkers); // people step around whatever has just been built
    this.invalidate();
  }

  /** Levels the land under towns, buildings and roads. Works from the untouched heights, so clearing a site restores it. */
  private settleGround(settlements: SettlementData[], buildings: BuildingData[], roads: RoadSegmentData[]): void {
    const hf = this.hf!;
    const terraces: Terrace[] = [];
    for (const r of roads) {
      if (r.status === "abandoned") continue;
      for (const [x, y] of r.tiles ?? []) terraces.push({ tx: x + 0.5, ty: y + 0.5, flat: 0, smooth: 1 });
    }
    for (const s of settlements) {
      const heart = HEART[s.tier] ?? 0.4;
      terraces.push({ tx: s.x + 0.5, ty: s.y + 0.5, flat: heart, smooth: heart * 2 + 1.6 });
    }
    for (const b of buildings) {
      if (b.status === "abandoned" || (b.building_type in WALL_ARMS)) continue;
      terraces.push({ tx: b.x + 0.5, ty: b.y + 0.5, flat: 0.4, smooth: 1.3 });
    }
    const key = JSON.stringify(terraces);
    if (key === this.terraceKey || (terraces.length === 0 && this.terraceKey === "")) return;
    this.terraceKey = key;
    levelGround(hf, this.wildHeights, terraces);
    const geo = this.terrain!.geometry;
    const pos = geo.getAttribute("position") as THREE.BufferAttribute;
    for (let i = 0; i < hf.data.length; i += 1) pos.setY(i, hf.data[i]);
    pos.needsUpdate = true;
    geo.computeVertexNormals();
  }

  /** Redraws the road and street map only when something in it has changed. */
  private updateGround(settlements: SettlementData[], buildings: BuildingData[], roads: RoadSegmentData[]): GroundField {
    const { width, height } = this.hf!;
    const key = JSON.stringify([
      width, height,
      roads.map((r) => [r.id, r.status, r.road_type, r.status === "under_construction" ? Math.floor((r.work_progress / Math.max(1, r.work_required)) * 20) : 0]),
      settlements.map((s) => [s.id, s.x, s.y, s.tier, s.status === "abandoned"]),
      buildings.map((b) => [b.x, b.y, b.building_type, b.status === "abandoned"]),
    ]);
    if (this.field && key === this.fieldKey) return this.field;
    this.fieldKey = key;
    const field = buildGround(width, height, roads, settlements, buildings);
    this.field = field;
    this.groundTexture?.dispose();
    const tex = new THREE.DataTexture(field.data, field.cols, field.rows, THREE.RGBAFormat);
    tex.magFilter = THREE.LinearFilter;
    tex.minFilter = THREE.LinearFilter;
    tex.needsUpdate = true;
    this.groundTexture = tex;
    this.uniforms.uGround.value = tex;
    return field;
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
    // Unfinished and battered walls stop short, with a ragged top.
    const share = site ? 0.12 + 0.8 * Math.min(1, b.work_progress / Math.max(1, b.work_required)) : b.condition > 0.85 ? 0 : 0.4 + 0.6 * b.condition;
    const cut = share * model.height;
    const color = site ? "#EADFC8" : b.condition < 0.45 ? "#B5A498" : "#FFFFFF";
    if (b.building_type === "gate") {
      // A gate stands in line with the wall it closes.
      const upright = (joins[1] || joins[3]) && !(joins[0] || joins[2]);
      this.placed.push({ key: "gate", at: [x, y, z, 1, upright ? Math.PI / 2 : 0, color, 1, 1, cut] });
      return;
    }
    this.placed.push({ key: b.building_type, at: [x, y, z, 1, 0, color, 1, 1, cut] });
    joins.forEach((on, i) => on && this.placed.push({ key: `arm_${b.building_type}`, at: [x, y, z, 1, i * (Math.PI / 2), color, 1, 1, share * 0.52] }));
  }

  setArmies(armies: ArmyView[], shots: TowerShot[], selectedId: string | null): void {
    if (!this.hf) return;
    this.armies = armies;
    this.selectedArmyId = selectedId;
    this.armyPos.clear();
    const people: PersonSpec[] = [];
    const mounts: CreatureSpec[] = [];
    const used = new Map<string, number>();
    for (const a of armies) {
      // Armies gather just outside a city's centre, and side by side when they share a tile.
      const at = `${a.x},${a.y}`;
      const nth = used.get(at) ?? 0;
      used.set(at, nth + 1);
      const inTown = !a.at_sea && this.settlements.some((s) => s.x === a.x && s.y === a.y);
      const cx = a.x + 0.5 + (inTown ? 1.35 : 0) + nth * 0.9;
      const cy = a.y + 0.5 + (inTown ? 1.35 : 0);
      const color = a.side === "raiders" || a.foe ? "#8E2A22" : a.ai ? (this.realmColors.get(a.home_settlement_id) ?? "#7C838E") : "#3F6FB0";
      // Horses need more room than people; a crew shares its ship.
      const mounted = !a.at_sea && (a.units?.horseman ?? 0) > 0;
      const [gapX, gapY] = mounted ? [0.23, 0.34] : [0.17, 0.17];
      // Everyone faces the nearest enemy, or the way they are heading.
      const foes = armies.filter((o) => o.side !== a.side || (o.id !== a.id && a.status === "fighting" && o.status === "fighting" && o.home_settlement_id !== a.home_settlement_id));
      const foe = foes.sort((p, q) => Math.hypot(p.x - a.x, p.y - a.y) - Math.hypot(q.x - a.x, q.y - a.y))[0];
      const [lookX, lookY] = foe && Math.hypot(foe.x - a.x, foe.y - a.y) < 6 ? [foe.x, foe.y] : [a.post_x, a.post_y];
      const face = lookX === a.x && lookY === a.y ? 0 : Math.atan2(lookX - a.x, lookY - a.y);
      // A second and a third ship sail beside the first where there is water for them.
      const [fc, fs] = [Math.cos(face), Math.sin(face)];
      const deep = (side: number, ahead: number) => meshHeight(this.hf!, cx + side * fc + ahead * fs, cy - side * fs + ahead * fc) < 0;
      const berths = [0, ...[-0.62, 0.62].filter((side) => deep(side, 0) && deep(side, -0.95))];
      const fleet = a.at_sea ? Math.min(berths.length, Math.ceil(a.count / 12)) : 0;
      const n = Math.min(fleet ? fleet * CREW.length : mounted ? 12 : 16, a.count);
      const row = Math.ceil(Math.sqrt(n));
      const roster = a.side === "raiders" ? [["raider", a.count] as const] : Object.entries(a.units).filter(([, k]) => k > 0);
      const total = roster.reduce((sum, [, k]) => sum + k, 0) || 1;
      for (let i = 0; i < n; i += 1) {
        // Show each kind of soldier in proportion: spears in front, bows behind.
        let left = ((i + 0.5) / n) * total;
        const unit = (roster.find(([, k]) => (left -= k) <= 0) ?? roster[roster.length - 1] ?? ["spearman"])[0];
        const ship = Math.floor(i / CREW.length);
        const ox = fleet ? berths[ship] : ((i % row) - (row - 1) / 2) * gapX;
        const oy = fleet ? (ship ? -0.5 : 0) - HELM : ((row - 1) / 2 - Math.floor(i / row)) * gapY;
        const [c, s] = [Math.cos(face), Math.sin(face)];
        const id = `${a.id}|${i}`;
        people.push({
          id, tx: cx + ox * c + oy * s, ty: cy - ox * s + oy * c, roam: 0, face,
          ...soldierLook(id, unit, color, a.status === "fighting", fleet > 0),
          ...(fleet ? { lift: DECK, beside: i % CREW.length ? CREW[i % CREW.length] : undefined } : { beside: undefined }),
        });
        const rides = fleet ? i % CREW.length === 0 : unit === "horseman";
        if (rides) {
          const seed = hashString(id);
          mounts.push({
            id: `${id}/${fleet ? "ship" : "horse"}`, kind: fleet ? "war_ship" : "war_horse", tx: people[people.length - 1].tx, ty: people[people.length - 1].ty, size: fleet ? 1 : 0.97 + hash01(seed, 3) * 0.06,
            color: fleet ? color : HORSES[Math.floor(hash01(seed, 12) * HORSES.length)], cloth: color, crest: false, roam: 0, follows: id, ahead: fleet ? HELM : 0,
          });
        }
      }
    }
    this.crowd.set("armies", people, this.animate);
    this.herd.set("mounts", mounts, this.animate);
    this.placeBanners();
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

  /** Standards travel with their soldiers. Returns whether any of them moved. */
  private placeBanners(): boolean {
    const sums = new Map<string, [number, number, number]>();
    this.crowd.each("armies", (id, x, y) => {
      const key = id.slice(0, id.lastIndexOf("|"));
      const sum = sums.get(key) ?? [0, 0, 0];
      sums.set(key, [sum[0] + x, sum[1] + y, sum[2] + 1]);
    });
    let moved = false;
    this.banners.begin(this.armies.length);
    for (const a of this.armies) {
      const sum = sums.get(a.id);
      const [x, y, z] = sum ? this.ground(sum[0] / sum[2], sum[1] / sum[2]) : this.ground(a.x + 0.5, a.y + 0.5);
      const color = a.side === "raiders" || a.foe ? "#B3261E" : a.ai ? (this.realmColors.get(a.home_settlement_id) ?? "#9AA0AA") : a.id === this.selectedArmyId ? "#FFD84D" : "#4C8FE0";
      // At sea the sail shows whose ship it is; only the chosen army keeps its standard.
      if (!a.at_sea || a.id === this.selectedArmyId) this.banners.add(x, y, z, a.at_sea ? 1.25 : 0.95, 0.25, color);
      const old = this.armyPos.get(a.id);
      if (!old || Math.hypot(old.x - x, old.z - z) > 0.002) moved = true;
      this.armyPos.set(a.id, new THREE.Vector3(x, y, z));
      const label = this.labels.get(a.id);
      if (label) label.pos.set(x, y + armyLabelHeight(a), z);
    }
    this.banners.end();
    return moved;
  }

  /** Which way a quay looks: to the nearest open water, straight ahead or to a side. */
  private towardsWater(x: number, y: number): number | null {
    const hf = this.hf!;
    for (let d = 1; d <= 6; d += 1) {
      for (const [f, dx, dy] of [[0, 0, 1], [1, 1, 0], [2, 0, -1], [3, -1, 0]]) {
        const [tx, ty] = [x + dx * d, y + dy * d];
        if (tx >= 0 && ty >= 0 && tx < hf.width && ty < hf.height && meshHeight(hf, tx + 0.5, ty + 0.5) < 0) return (f * Math.PI) / 2;
      }
    }
    return null;
  }

  /** A free place for the `i`-th person on a tile: spread over open ground, or around whatever stands there. */
  private spot(x: number, y: number, i: number): { tx: number; ty: number; roam: number } {
    const solid = this.solidTiles.get(y * this.hf!.width + x) ?? 0;
    const a = i * 2.4 + hash01(x, y, 3) * 6.28;
    const r = solid ? solid + 0.05 + 0.055 * (i % 5) + Math.floor(i / 24) * 0.05 : i === 0 ? 0.12 : Math.min(0.46, 0.13 * Math.sqrt(i + 1));
    return { tx: x + 0.5 + Math.cos(a) * r, ty: y + 0.5 + Math.sin(a) * r, roam: solid ? 0.09 : 0.3 };
  }

  setMarkers(input: MarkerInput): void {
    const hf = this.hf;
    if (!hf) return;
    this.lastMarkers = input;
    this.selectedCitizenId = input.selectedCitizenId;
    this.tileOf.clear();
    // Soldiers are drawn with their army.
    const list = input.showCitizens ? input.markers.filter((m) => !m[5].startsWith("soldier_")) : [];
    const stack = new Map<number, number>();
    const people: PersonSpec[] = [];
    for (const m of list) {
      const key = m[2] * hf.width + m[1];
      const i = stack.get(key) ?? 0;
      stack.set(key, i + 1);
      const at = this.spot(m[1], m[2], i);
      const look = citizenLook(m[0], m[3], m[4], m[5], input.speciesMap[m[3]]?.color ?? "#A78BFA", surfaceHeight(hf, at.tx, at.ty) <= 0, m[7]);
      if (m[0] === input.selectedCitizenId) {
        look.tall *= 1.35;
        look.wide *= 1.35;
      }
      people.push({ id: m[0], ...at, ...look });
      this.tileOf.set(m[0], { x: m[1], y: m[2] });
    }
    this.crowd.set("citizens", people, this.animate);

    const showBeasts = input.layer === "threat" || input.layer === "biome" || input.layer === "resources";
    const beasts = showBeasts ? input.wildlife : [];
    const wild: CreatureSpec[] = [];
    for (const w of beasts) {
      const seed = hashString(w[0]);
      const kind = w[3] in BEASTS ? w[3] : w[4] === "predator" ? "timber_wolf" : w[4] === "aquatic" ? "river_sturgeon" : "plains_stag";
      // Map colours are bright signals; coats and hides are not.
      const color = `#${new THREE.Color(w[6] || "#A3A38A").lerp(new THREE.Color(kind === "river_sturgeon" ? "#7C93A3" : "#8A6A4C"), 0.68).getHexString()}`;
      for (let i = 0; i < Math.min(3, w[5]); i += 1) {
        wild.push({
          id: `${w[0]}|${i}`, kind, tx: w[1] + 0.28 + hash01(seed, 1 + i * 5) * 0.44, ty: w[2] + 0.28 + hash01(seed, 2 + i * 5) * 0.44,
          size: 0.9 + hash01(seed, 4 + i) * 0.16, color, crest: i === 0 || hash01(seed, 60 + i) < 0.5, roam: 0.26,
        });
      }
    }
    this.herd.set("wildlife", wild, this.animate);

    const otherworld = list.filter((m) => m[6] && m[6] !== "native");
    this.gems.begin(input.monsters.length + input.parties.length + input.estates.length + otherworld.length);
    const prowling: CreatureSpec[] = [];
    for (const m of input.monsters) {
      const kind = m[3] in MONSTERS ? m[3] : "runestone_construct";
      const b = BUILDS[kind];
      prowling.push({ id: m[0], kind, tx: m[1] + 0.5, ty: m[2] + 0.5, size: 1, color: m[6] || "#F43F5E", crest: false, roam: b.plan === "fly" ? 0.42 : 0.2 });
      this.gem(m[1], m[2], 0.42, m[6] || "#F43F5E", (b.tall + b.lift) * b.scale - 0.02);
    }
    let gate = 0;
    if (input.labyrinth) {
      // Whoever guards the next floor waits before the gate, on the side where the ground is most even, and rather in front of the tower than behind it.
      const [id, lx, ly, , cleared] = input.labyrinth;
      const kind = FLOOR_GUARDIANS[cleared];
      const [cx, cy] = [lx + 0.5, ly + 0.5];
      const home = surfaceHeight(hf, cx, cy);
      const at = [[0, 0.95], [0.95, 0], [-0.95, 0], [0, -0.95]]
        .map(([dx, dy]) => ({ tx: cx + dx, ty: cy + dy, h: surfaceHeight(hf, cx + dx, cy + dy), hidden: (0.95 - dy) * 0.12 }))
        .filter((s) => s.h > 0 && s.tx > 0.5 && s.ty > 0.5 && s.tx < hf.width - 0.5 && s.ty < hf.height - 0.5)
        .sort((a, b) => Math.abs(a.h - home) + a.hidden - Math.abs(b.h - home) - b.hidden)[0];
      if (at) gate = Math.atan2(at.tx - cx, at.ty - cy);
      if (kind && at) prowling.push({ id: `${id}|${cleared}`, kind, tx: at.tx, ty: at.ty, size: 1, color: "#F59E0B", crest: false, roam: 0.14 });
    }
    this.herd.set("monsters", prowling, this.animate);
    // Adventuring parties travel as a small company under their marker.
    const company: PersonSpec[] = [];
    for (const p of input.parties) {
      this.gem(p[1], p[2], 0.42, "#22D3EE", 0.36);
      for (let i = 0; i < Math.max(1, Math.min(4, p[6])); i += 1) {
        const id = `${p[0]}|${i}`;
        const mage = i % 4 === 2;
        const look = mage ? citizenLook(id, "elf", "adulthood", "cast_spell", "#22A6C0", false, undefined, "robe") : soldierLook(id, ["swordsman", "archer", "", "spearman"][i % 4], "#2389A3", false);
        company.push({ id, tx: p[1] + 0.5 + ((i % 2) - 0.5) * 0.24, ty: p[2] + 0.5 + (Math.floor(i / 2) - 0.5) * 0.24, roam: 0.04, ...look });
      }
    }
    this.crowd.set("parties", company, this.animate);
    for (const e of input.estates) this.gem(e[1], e[2], 0.8, "#F59E0B", 0);
    for (const o of otherworld) this.gem(o[1], o[2], 0.3, "#C084FC", 0.26);
    this.gems.end();

    const carts = input.showInfra || input.layer === "trade" ? input.caravans.filter((c) => c.status === "outbound" || c.status === "returning") : [];
    this.carts.begin(carts.length);
    for (const c of carts) {
      const [x, y, z] = this.ground(c.x + 0.5, c.y + 0.5);
      this.carts.add(x, y, z, 1.1, Math.atan2(-(c.dest_y - c.y), c.dest_x - c.x), c.status === "outbound" ? "#FBBF24" : "#38BDF8");
    }
    this.carts.end();

    this.crystal.visible = Boolean(input.labyrinth);
    const glade = input.labyrinth ? { tx: input.labyrinth[1] + 0.5, ty: input.labyrinth[2] + 0.5, gate } : null;
    if (glade?.tx !== this.glade?.tx || glade?.ty !== this.glade?.ty || glade?.gate !== this.glade?.gate) {
      this.glade = glade;
      this.sceneryAt.x = Infinity;
    }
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
    this.dressGhost();
    this.moveGhost(this.hoveredTile);
    this.invalidate();
  }

  /** Gives the preview the look the finished building will have. */
  private dressGhost(): void {
    const model = this.tool?.model;
    if (!model) return;
    const key = model in BUILDING_MODELS ? model : "centre_village";
    if (this.detailOn) this.wantDetailed(key);
    const look = this.detailOn ? this.ghostLooks[key] : undefined;
    let geo = look?.geometry ?? this.ghostModels.get(model);
    if (!geo) {
      geo = model in BUILDING_MODELS ? buildingGeometry(model) : landmarkGeometry("village");
      this.ghostModels.set(model, geo);
    }
    this.ghost.geometry = geo;
    this.ghost.material = look?.material ?? this.ghostMaterial;
  }

  private moveGhost(tile: { x: number; y: number } | null): void {
    const ok = Boolean(tile && this.tool?.canPlace(tile.x, tile.y));
    this.ghost.visible = Boolean(tile && this.tool?.model && !this.tool.line);
    (this.hoverLine.material as THREE.LineBasicMaterial).color.set(!this.tool ? "#FFFFFF" : ok ? "#6BE38A" : "#FF5A4E");
    if (!tile || !this.tool) return;
    this.ghost.position.set(...this.ground(tile.x + 0.5, tile.y + 0.5));
    (this.ghost.material as THREE.MeshLambertMaterial).color.set(ok ? "#B9FFC9" : "#FF7A6E").multiplyScalar(this.ghost.material === this.ghostMaterial ? 1 : 1.9);
  }

  /** Continuous water motion; off for reduced-motion users, where frames render only on change. */
  setAnimated(on: boolean): void {
    this.animate = on;
    this.invalidate();
  }

  // ── Camera ───────────────────────────────────────────────────────────────

  resize(width: number, height: number): void {
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, LEVELS[this.level].sharpness));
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
    this.goTo(new THREE.Vector3(...this.ground(x + 0.5, y + 0.5)), Math.min(s.radius, close ? 9 : 18), s.phi, s.theta, 600);
  }

  /** The camera goes along with this person until told otherwise. Dragging looks around for a moment. */
  setFollow(at: { id: string; x: number; y: number } | null): void {
    const fresh = at !== null && at.id !== this.follow?.id;
    this.follow = at;
    // Zooming towards the pointer would pull the view off them.
    this.controls.zoomToCursor = at === null;
    if (!at || !this.hf || !fresh) return;
    this.followRests = 0;
    const s = new THREE.Spherical().setFromVector3(this.tmp.copy(this.camera.position).sub(this.controls.target));
    const p = this.crowd.positionOf("citizens", at.id);
    this.goTo(new THREE.Vector3(...this.ground(p?.x ?? at.x + 0.5, p?.y ?? at.y + 0.5)), Math.min(s.radius, 5.5), Math.min(Math.max(s.phi, 0.95), 1.15), s.theta, 1100);
  }

  private travel(dt: number, now: number): void {
    if (!this.follow || this.flight || now < this.followRests) return;
    const p = this.crowd.positionOf("citizens", this.follow.id);
    const goal = this.tmp.set(...this.ground(p?.x ?? this.follow.x + 0.5, p?.y ?? this.follow.y + 0.5));
    goal.y += 0.1;
    const gap = goal.sub(this.controls.target);
    if (gap.lengthSq() < 1e-7) return;
    gap.multiplyScalar(dt > 0 ? 1 - Math.exp(-dt * 2.6) : 1);
    this.controls.target.add(gap);
    this.camera.position.add(gap);
    this.dirty = true;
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
      const floor = surfaceHeight(this.hf, this.camera.position.x + this.hf.width / 2, this.camera.position.z + this.hf.height / 2) + 0.35;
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
    if (e.button === 0) this.followRests = Infinity;
  };
  private readonly onPointerMove = (e: PointerEvent) => {
    this.hoverAt = e.buttons === 0 ? { x: e.clientX, y: e.clientY } : null;
  };
  private readonly onPointerLeave = () => {
    this.hoverAt = null;
    this.setHover(null);
  };
  private readonly onPointerUp = (e: PointerEvent) => {
    if (e.button === 0) this.followRests = this.down && Math.hypot(e.clientX - this.down.x, e.clientY - this.down.y) < 6 ? 0 : performance.now() + 5000;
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
    const souls: Array<{ id: string; x: number; y: number }> = [];
    this.crowd.each("citizens", (id, x, y) => souls.push({ id, x, y }));
    const at = new THREE.Vector3();
    const reach = Math.max(9, (PERSON_HEIGHT * this.uniforms.uMarker.value * r.height) / (this.camera.position.distanceTo(this.controls.target) * 1.4));
    const soul = nearest(souls, (c) => {
      const [x, y, z] = this.ground(c.x, c.y);
      return at.set(x, y + PERSON_HEIGHT * 0.5 * this.uniforms.uMarker.value, z);
    }, reach);
    const town = nearest(this.settlements, (s) => new THREE.Vector3(...this.ground(s.x + 0.5, s.y + 0.5)), 16);
    const army = nearest(this.armies, (a) => this.tmp.copy(this.armyPos.get(a.id)!), 16);
    if (army) return { kind: "army", id: army.id, x: army.x, y: army.y };
    if (town) return { kind: "settlement", id: town.id };
    const home = soul && this.tileOf.get(soul.id);
    if (soul && home) return { kind: "citizen", id: soul.id, ...home };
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
      const raiders = a.side === "raiders" || Boolean(a.foe);
      const chosen = a.id === this.selectedArmyId;
      label.el.className = `map3d-label is-army${raiders ? " is-raiders" : a.ai ? " is-rival" : ""}${chosen ? " is-selected" : ""}`;
      this.setLabelText(label, `${a.at_sea ? "⛵" : "⚔"} ${a.name} · ${a.count}`);
      label.priority = (raiders || a.status === "fighting" ? 2e6 : a.foe ? 1e6 : a.ai ? 0 : 5e4) + (chosen ? 1e6 : 0) + a.count;
      const p = this.armyPos.get(a.id)!;
      label.pos.set(p.x, p.y + armyLabelHeight(a), p.z);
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
      label.pos.set(x, y + (ruined ? 0.6 : (SKYLINE[s.tier] ?? 0.7)) + (s.is_capital && !ruined ? 0.35 : 0.08), z);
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

  /** Gives woods and grass around the view their full detail, and draws the rest cheaply. */
  private layScenery(distance: number): void {
    const { target } = this.controls;
    // Lean towards the camera: what is in front of the target looks biggest.
    const x = target.x + (this.camera.position.x - target.x) * 0.35;
    const z = target.z + (this.camera.position.z - target.z) * 0.35;
    const near = distance < NEAR_VIEW;
    const { detailed, grass } = LEVELS[this.level];
    const at = this.sceneryAt;
    if (at.x !== Infinity && near === at.near && (!near || Math.hypot(x - at.x, z - at.z) < 5)) return;
    this.sceneryAt = { x, z, near };
    const { width, height } = this.hf!;
    const swarms = [this.firs, this.oaks, this.farFirs, this.farOaks, this.tufts, this.flowers];
    const room = new Map<Swarm, number>(swarms.map((s) => [s, 0]));
    const { glade } = this;
    const chosen = this.scenery.map((s) => {
      if (glade && s.far && Math.hypot(s.item.tx - glade.tx, s.item.ty - glade.ty) < 1.7) return null;
      const close = near && Math.hypot(s.item.tx - width / 2 - x, s.item.ty - height / 2 - z) < DETAIL;
      const swarm = close && (s.far ? detailed : grass) ? s.near : s.far;
      if (swarm) room.set(swarm, room.get(swarm)! + 1);
      return swarm;
    });
    for (const s of swarms) s.begin(room.get(s)!);
    this.scenery.forEach((s, i) => {
      const swarm = chosen[i];
      if (swarm) this.place(swarm, s.item, s.color, 1);
    });
    for (const s of swarms) s.end();

    const placed = [...this.placed];
    if (glade) {
      const [gx, gy, gz] = this.ground(glade.tx, glade.ty);
      placed.push({ key: "labyrinth", at: [gx, gy, gz, 1, glade.gate, "#FFFFFF"] });
      this.crystalAt = gy + CRYSTAL_HEIGHT;
      this.crystal.position.set(gx, this.crystalAt, gz);
    }
    const models = placed.map(({ key, at }) => {
      const [bx, , bz] = at;
      if (!near || !this.detailOn || Math.hypot(bx - x, bz - z) >= DETAIL) return this.simple[key];
      this.wantDetailed(key);
      return (at[8] ? this.opened : this.detailed)[key] ?? this.simple[key];
    });
    const all = [...Object.values(this.simple), ...Object.values(this.detailed), ...Object.values(this.opened)];
    const count = new Map<Swarm, number>(all.map((s) => [s, 0]));
    for (const m of models) count.set(m, count.get(m)! + 1);
    for (const s of all) s.begin(count.get(s)!);
    placed.forEach(({ key, at: [bx, by, bz, scale, rot, color, shade, rise, cut = 0] }, i) => {
      // Heights to cut at are measured on the simple model.
      models[i].add(bx, by, bz, scale, rot, color, shade, rise, (cut * models[i].height) / this.simple[key].height);
    });
    for (const s of all) s.end();
    this.renderer.shadowMap.needsUpdate = true;
  }

  /** Where a person's feet go: on the ground, or waist-deep for those who swim. */
  private readonly standing = (tx: number, ty: number, afloat: boolean): [number, number, number] => {
    const hf = this.hf!;
    const h = meshHeight(hf, tx, ty);
    return [tx - hf.width / 2, afloat && h < 0 ? -0.085 * this.uniforms.uMarker.value : Math.max(0, h), ty - hf.height / 2];
  };

  /** Keeps the sun's shadow map on the part of the world in view, so shadows stay crisp up close. */
  private fitShadows(distance: number, now: number): void {
    const { width, height } = this.hf!;
    const size = Math.max(width, height);
    const whole = size * 0.75;
    const t = this.controls.target;
    const want = Math.min(whole, Math.max(8, distance * 1.25));
    const span = this.shadowSpan;
    const all = want >= whole * 0.8;
    const toward = this.tmp.set(...this.sky.toward).normalize();
    const moved = toward.angleTo(this.sunAt) > SUN_STEP;
    const fits = !moved && span.half > 0 && (all ? span.half === whole : want / span.half > 0.62 && want / span.half < 1.15 && Math.hypot(t.x - span.x, t.z - span.z) < span.half * 0.22);
    if (fits || (span.half > 0 && now - span.at < 140)) {
      if (!fits) this.dirty = true;
      return;
    }
    this.shadowSpan = all ? { x: 0, z: 0, half: whole, at: now } : { x: t.x, z: t.z, half: want, at: now };
    const { x, z, half } = this.shadowSpan;
    const cam = this.sun.shadow.camera;
    cam.left = cam.bottom = -half;
    cam.right = cam.top = half;
    cam.near = 1;
    cam.far = size * 3;
    cam.updateProjectionMatrix();
    this.sun.target.position.set(x, 0, z);
    this.sunAt.copy(toward);
    this.sun.position.copy(toward).multiplyScalar(size * 1.32).add(this.sun.target.position);
    this.sun.shadow.normalBias = half / 480;
    this.renderer.shadowMap.needsUpdate = true;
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
    let viewChanged = this.dirty;
    this.dirty = false;
    const dt = this.animate ? Math.min(0.1, (now - this.lastFrame) / 1000) : 0;
    this.lastFrame = now;
    // Without animation pictures are only drawn when something changes, so their pace says nothing.
    if (this.quality === "auto" && this.animate && this.hf && this.pace.tooSlow(now) && this.level < LEVELS.length - 1) {
      this.setLevel(this.level + 1);
      console.info(`The map is slow here; drawing it at level ${this.level + 1} of ${LEVELS.length}.`);
    }

    if (this.hoverAt) {
      const at = this.hoverAt;
      this.hoverAt = null;
      this.setHover(this.tileAt(at.x, at.y));
    }
    const distance = this.camera.position.distanceTo(this.controls.target);
    this.uniforms.uTime.value = this.animate ? now / 1000 : 0;
    this.uniforms.uMarker.value = THREE.MathUtils.clamp(distance / 22, 1, 2.3);
    this.beam.scale.set(this.uniforms.uMarker.value, 1, this.uniforms.uMarker.value);
    this.camera.updateMatrixWorld();
    this.frustum.setFromProjectionMatrix(this.viewMatrix.multiplyMatrices(this.camera.projectionMatrix, this.camera.matrixWorldInverse));
    this.crowd.update(dt, this.frustum, this.standing, this.camera.position);
    this.herd.update(dt, this.frustum, this.standing, this.camera.position);
    if (this.armies.length > 0 && dt > 0 && this.placeBanners()) viewChanged = true;
    const chosen = this.selectedCitizenId ? this.crowd.positionOf("citizens", this.selectedCitizenId) : null;
    // Close by, a ring at their feet marks them better than a pillar of light.
    const pillar = THREE.MathUtils.smoothstep(distance, 9, 17);
    this.beam.visible = Boolean(chosen) && pillar > 0.02;
    (this.beam.material as THREE.MeshBasicMaterial).opacity = 0.55 * pillar;
    this.footRing.visible = Boolean(chosen) && pillar < 1;
    if (chosen) {
      const [x, y, z] = this.ground(chosen.x, chosen.y);
      this.beam.position.set(x, y, z);
      this.footRing.position.set(x, y + 0.025, z);
    }
    this.travel(dt, now);
    this.layScenery(distance);
    if (this.crystal.visible) {
      const t = this.uniforms.uTime.value;
      this.crystal.rotation.y = t * 0.5;
      this.crystal.position.y = this.crystalAt + Math.sin(t * 1.1) * 0.025;
    }
    this.updateSky(dt, now, distance);
    this.fitShadows(distance, now);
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
    this.gone = true;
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
      for (const mat of Array.isArray(m.material) ? m.material : [m.material]) {
        (mat as THREE.MeshLambertMaterial | undefined)?.map?.dispose();
        mat?.dispose();
      }
    });
    this.crowd.dispose();
    this.herd.dispose();
    for (const g of this.ghostModels.values()) g.dispose();
    for (const { material } of [...Object.values(this.ghostLooks), { material: this.ghostMaterial }]) material.dispose();
    this.tileTexture?.dispose();
    this.groundTexture?.dispose();
    this.overlayTexture?.dispose();
    this.sun.shadow.map?.dispose();
    this.renderer.dispose();
  }
}
