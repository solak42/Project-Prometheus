/** Fantasy architecture for every building type, about one tile wide. Fronts face +z; colours are baked. */
import * as THREE from "three";
import { ball, beam, box, cone, lathe, merge, paint, put, tube, untinted, type Part, type Skin } from "./primitives";

const PLASTER: Skin = ["#EADCBD", "plaster"];
const CREAM: Skin = ["#F0E6CF", "plaster"];
const OCHRE: Skin = ["#DDB982", "plaster"];
const STONE: Skin = ["#ADA798", "stone"];
const PALE_STONE: Skin = ["#CFC8B6", "stone"];
const DARK_STONE: Skin = ["#7E7A73", "stone"];
const FRAME: Skin = ["#573C28", "beam"];
const TIMBER: Skin = ["#8A6038", "beam"];
const LIGHT_TIMBER: Skin = ["#B98C54", "beam"];
const PLANKS: Skin = ["#8C6340", "planks"];
const DARK_PLANKS: Skin = ["#5E4129", "planks"];
const RED_TILES: Skin = ["#AE5138", "tiles"];
const BROWN_TILES: Skin = ["#84543A", "tiles"];
const SLATE: Skin = ["#5A6E86", "tiles"];
const DARK_SLATE: Skin = ["#4B4C58", "tiles"];
const VIOLET_TILES: Skin = ["#574A92", "tiles"];
const THATCH: Skin = ["#CDA758", "thatch"];
const STRAW: Skin = ["#D8B868", "thatch"];
const GLASS: Skin = ["#FFCF7A", "glow"];
const EMBER: Skin = ["#FF7A24", "glow"];
const ARCANE: Skin = ["#B98CFF", "glow"];
const IRON = "#3F434B";
const STEEL = "#C3CAD2";
const GOLD = "#E2B344";
const cloth = (c: string): Skin => [c, "cloth"];

/** How far models reach below ground, so nothing floats on a slope. */
const SINK = 0.14;
const footed = (w: number, h: number, d: number, x: number, z: number, skin: Skin) => box(w, h + SINK, d, x, -SINK, z, skin);

const along = (g: THREE.BufferGeometry, w: number) => g.translate(0, 0, -w / 2).rotateY(Math.PI / 2);
/** Roof line from eaves (0) to ridge (1): steep at the top and flaring out at the eaves. */
const sweep = (t: number) => 0.72 * t + 0.28 * t * t;

/** Sagging pitched roof with real thickness; ridge along x, eaves at height y. */
function pitched(w: number, h: number, d: number, y: number, skin: Skin, thick = 0.03): Part[] {
  const upper: THREE.Vector2[] = [];
  const lower: THREE.Vector2[] = [];
  for (let i = -4; i <= 4; i += 1) {
    const t = 1 - Math.abs(i) / 4;
    upper.push(new THREE.Vector2((i / 4) * (d / 2), h * sweep(t)));
    lower.push(new THREE.Vector2((i / 4) * (d / 2) * 0.97, h * sweep(t) - thick));
  }
  const shape = new THREE.Shape([...upper, ...lower.reverse()]);
  return [
    paint(along(new THREE.ExtrudeGeometry(shape, { depth: w, bevelEnabled: false }), w).translate(0, y, 0), skin),
    box(w + 0.012, 0.022, 0.034, 0, y + h - 0.012, 0, FRAME),
  ];
}

/** The wall that closes the end of a pitched roof. */
function gableWall(w: number, h: number, d: number, y: number, skin: Skin): Part {
  const pts: THREE.Vector2[] = [];
  for (let i = -4; i <= 4; i += 1) pts.push(new THREE.Vector2((i / 4) * (d / 2), Math.max(0, h * sweep(1 - Math.abs(i) / 4) - 0.012)));
  return paint(along(new THREE.ExtrudeGeometry(new THREE.Shape(pts), { depth: w, bevelEnabled: false }), w).translate(0, y, 0), skin);
}

/** Leaded window with frame and shutters, on a wall facing +z. */
function windowAt(x: number, y: number, z: number, w = 0.055, h = 0.07, shutters: string | null = "#4E7A6B"): Part[] {
  const out = [
    box(w + 0.018, h + 0.018, 0.012, x, y - 0.009, z, FRAME),
    box(w, h, 0.016, x, y, z, GLASS),
    box(w + 0.03, 0.01, 0.026, x, y - 0.018, z + 0.004, FRAME),
  ];
  if (shutters) for (const s of [-1, 1]) out.push(box(w * 0.5, h + 0.01, 0.01, x + s * (w * 0.78 + 0.006), y - 0.005, z + 0.004, [shutters, "planks"]));
  return out;
}

function doorAt(x: number, z: number, w = 0.085, h = 0.17, skin: Skin = DARK_PLANKS): Part[] {
  return [
    box(w + 0.034, h + 0.018, 0.018, x, 0, z, FRAME),
    box(w, h, 0.026, x, 0, z, skin),
    box(0.01, 0.01, 0.012, x + w * 0.32, h * 0.45, z + 0.015, GOLD),
    footed(w + 0.06, 0.018, 0.06, x, z + 0.03, STONE),
  ];
}

function chimney(x: number, z: number, top: number, size = 0.075, skin: Skin = STONE): Part[] {
  return [
    footed(size, top, size, x, z, skin),
    box(size + 0.022, 0.02, size + 0.022, x, top - 0.012, z, DARK_STONE),
    tube(size * 0.24, size * 0.3, 0.035, 6, x, top, z, "#9C5A40"),
  ];
}

interface House {
  w: number;
  d: number;
  /** Height of the walls up to the eaves. */
  h: number;
  roofH: number;
  roof: Skin;
  wall?: Skin;
  /** Ground floor of stone, with the framed upper floor jutting out over it. */
  jetty?: boolean;
  framed?: boolean;
  door?: number | null;
  windows?: number[];
  shutters?: string | null;
  dormer?: boolean;
  over?: number;
}

/** The common body: stone footing, framed walls, gables, roof, door and windows. */
function house(o: House): Part[] {
  const { w, d, h, roofH, roof, wall = PLASTER, jetty = false, framed = true, door = 0, windows = [], shutters = "#4E7A6B", over = 0.055 } = o;
  const low = jetty ? 0.2 : 0.035;
  const out = jetty ? 0.03 : 0;
  const W = w + out * 2;
  const D = d + out * 2;
  const parts: Part[] = [
    footed(w + (jetty ? 0 : 0.03), low, d + (jetty ? 0 : 0.03), 0, 0, STONE),
    box(W, h - low, D, 0, low, 0, wall),
    gableWall(W, roofH * (D / (D + over * 2)), D, h, wall),
    ...pitched(W + over * 2, roofH, D + over * 2, h - 0.02, roof),
  ];
  if (framed) {
    const t = 0.02;
    const posts = Math.max(1, Math.round(W / 0.17));
    for (const side of [-1, 1]) {
      const z = (side * D) / 2;
      for (let i = 0; i <= posts; i += 1) parts.push(box(t, h - low, t, -W / 2 + (i / posts) * W, low, z, FRAME));
      for (const y of [low, h - t]) parts.push(box(W + t, t, t, 0, y, z, FRAME));
      parts.push(beam([-W / 2, low, z], [-W / 2 + W / posts, h - t, z], t * 0.8, FRAME), beam([W / 2, low, z], [W / 2 - W / posts, h - t, z], t * 0.8, FRAME));
      const x = (side * W) / 2;
      parts.push(
        box(t, h - low + roofH * 0.7, t, x, low, 0, FRAME),
        box(t, t, D, x, low, 0, FRAME),
        box(t, t, D, x, h - t, 0, FRAME),
        beam([x, h, -D * 0.36], [x, h + roofH * 0.52, 0], t * 0.8, FRAME),
        beam([x, h, D * 0.36], [x, h + roofH * 0.52, 0], t * 0.8, FRAME)
      );
    }
    if (jetty) for (let i = 0; i <= posts; i += 1) parts.push(beam([-w / 2 + (i / posts) * w, low - 0.05, d / 2], [-w / 2 + (i / posts) * w, low, D / 2], t * 0.8, FRAME));
  }
  if (door !== null) parts.push(...doorAt(door, d / 2 + 0.006));
  for (const x of windows) {
    parts.push(...windowAt(x, jetty ? low + 0.075 : Math.min(0.105, h - 0.105), D / 2 + 0.006, 0.055, 0.07, shutters));
    parts.push(...put(windowAt(-x, jetty ? low + 0.075 : Math.min(0.105, h - 0.105), D / 2 + 0.006, 0.055, 0.07, shutters), 0, 0, 0, Math.PI));
  }
  if (o.dormer) {
    const y = h + roofH * 0.2;
    parts.push(box(0.11, 0.1, 0.12, 0, y - 0.02, D * 0.25, wall), ...windowAt(0, y + 0.005, D * 0.25 + 0.064, 0.045, 0.055, null));
    parts.push(...put([gableWall(0.115, 0.05, 0.1, 0.08, wall), ...pitched(0.18, 0.075, 0.16, 0.075, roof, 0.016)], 0, y, D * 0.22, Math.PI / 2));
  }
  return parts;
}

/** Pointed roof with a flared brim and a gilded finial. */
function spire(r: number, h: number, sides: number, x: number, y: number, z: number, skin: Skin): Part[] {
  return [
    lathe([[r * 0.9, -0.015], [r * 1.12, 0], [r * 0.72, h * 0.24], [r * 0.4, h * 0.55], [0.004, h]], sides, x, y, z, skin),
    ball(0.014, x, y + h + 0.008, z, GOLD, 1, 0),
    box(0.006, 0.05, 0.006, x, y + h, z, GOLD),
  ];
}

function merlons(r: number, y: number, count: number, size: number, skin: Skin): Part[] {
  return Array.from({ length: count }, (_, i) => {
    const a = (i / count) * Math.PI * 2;
    return paint(new THREE.BoxGeometry(size, size * 1.1, size * 0.8).translate(0, size / 2, r).rotateY(a).translate(0, y, 0), skin);
  });
}

/** Round tower: battered base, string course and arrow slits. */
function roundTower(r: number, h: number, x: number, z: number, skin: Skin, roof: Skin | null, roofH = r * 2.6): Part[] {
  const out = [
    tube(r, r * 1.1, h + SINK, 10, 0, -SINK, 0, skin),
    tube(r * 1.1, r * 1.1, 0.02, 10, 0, h * 0.62, 0, DARK_STONE),
    tube(r * 1.2, r, 0.05, 10, 0, h - 0.05, 0, skin),
    ...[0.3, 0.75].flatMap((f, i) => [0, 2.1, 4.2].map((a) => paint(new THREE.BoxGeometry(0.014, 0.055, 0.012).translate(0, h * f, r * 1.05).rotateY(a + i), i ? GLASS : "#26221F"))),
  ];
  if (roof) out.push(...spire(r * 1.22, roofH, 10, 0, h, 0, roof));
  else out.push(...merlons(r * 1.12, h, 8, r * 0.42, skin));
  return put(out, x, 0, z);
}

const flag = (x: number, y: number, z: number, color: string, h = 0.26): Part[] => [
  box(0.012, h, 0.012, x, y, z, FRAME),
  ball(0.012, x, y + h, z, GOLD, 1, 0),
  box(0.12, 0.07, 0.006, x + 0.064, y + h - 0.085, z, cloth(color)),
];
/** Long hanging banner on a wall facing +z. */
const banner = (x: number, y: number, z: number, color: string): Part[] => [
  box(0.075, 0.01, 0.014, x, y + 0.13, z + 0.006, FRAME),
  box(0.06, 0.13, 0.006, x, y, z + 0.006, cloth(color)),
  box(0.022, 0.03, 0.008, x, y + 0.055, z + 0.007, GOLD),
];
const barrel = (x: number, z: number, s = 1): Part[] => [
  lathe([[0.026 * s, 0], [0.034 * s, 0.032 * s], [0.026 * s, 0.066 * s], [0, 0.066 * s]], 8, x, 0, z, PLANKS),
  tube(0.0335 * s, 0.0335 * s, 0.006, 8, x, 0.02 * s, z, IRON),
  tube(0.0335 * s, 0.0335 * s, 0.006, 8, x, 0.042 * s, z, IRON),
];
const crate = (x: number, z: number, s = 0.07, y = 0): Part[] => [box(s, s, s, x, y, z, LIGHT_TIMBER), box(s + 0.004, 0.01, s + 0.004, x, y + s * 0.45, z, TIMBER)];
const logs = (x: number, z: number, len = 0.22): Part[] =>
  [[-0.022, 0], [0.022, 0], [0, 0.036]].map(([dz, y]) =>
    paint(new THREE.CylinderGeometry(0.021, 0.021, len, 7).rotateZ(Math.PI / 2).translate(x, y + 0.02, z + dz), TIMBER)
  );
const lantern = (x: number, z: number): Part[] => [
  box(0.014, 0.2, 0.014, x, 0, z, FRAME),
  box(0.05, 0.01, 0.01, x + 0.02, 0.19, z, FRAME),
  box(0.022, 0.03, 0.022, x + 0.038, 0.155, z, GLASS),
];
const bush = (x: number, z: number, r = 0.05, c = "#4E7F3C"): Part => ball(r, x, r * 0.55, z, [c, "leaf"], 0.8);

/** Keyed by the simulation's building_type. */
export const BUILDING_MODELS: Record<string, () => Part[]> = {
  temporary_shelter: () => [
    // Hide tent over crossed poles, bedroll and a campfire.
    ...pitched(0.4, 0.3, 0.4, 0, cloth("#C8AE82"), 0.016),
    ...[-0.2, 0.2].flatMap((x) => [beam([x, -0.05, -0.2], [x, 0.36, 0.035], 0.016, FRAME), beam([x, -0.05, 0.2], [x, 0.36, -0.035], 0.016, FRAME)]),
    box(0.02, 0.2, 0.14, -0.195, 0.02, 0, "#3A2A1E"),
    box(0.2, 0.025, 0.09, 0.02, 0, 0, cloth("#8E4B3B")),
    ...Array.from({ length: 6 }, (_, i) => ball(0.018, 0.32 + Math.cos(i) * 0.055, 0.005, 0.24 + Math.sin(i) * 0.055, DARK_STONE, 0.8, 0)),
    beam([0.29, 0, 0.21], [0.35, 0.035, 0.27], 0.014, FRAME),
    beam([0.35, 0, 0.21], [0.29, 0.035, 0.27], 0.014, FRAME),
    cone(0.026, 0.08, 5, 0.32, 0.015, 0.24, EMBER),
    ...logs(-0.05, -0.32, 0.16),
  ],
  family_home: () => [
    ...put(house({ w: 0.46, d: 0.32, h: 0.4, roofH: 0.26, roof: RED_TILES, jetty: true, door: -0.08, windows: [-0.14, 0.14], dormer: true }), 0, 0, -0.06),
    ...chimney(0.17, -0.14, 0.72),
    ...put(windowAt(0.12, 0.09, 0.166, 0.06, 0.07, "#8A4B3A"), 0, 0, -0.06),
    // Kitchen garden behind a low fence.
    ...[-0.36, 0.36].map((x) => box(0.012, 0.05, 0.2, x, 0.015, 0.28, LIGHT_TIMBER)),
    ...[-0.25, 0.25].map((x) => box(0.23, 0.05, 0.012, x, 0.015, 0.38, LIGHT_TIMBER)),
    ...[-0.36, -0.14, 0.14, 0.36].map((x) => box(0.018, 0.09, 0.018, x, -0.01, 0.38, TIMBER)),
    bush(0.24, 0.29), bush(0.17, 0.33, 0.035, "#7BA04A"), ball(0.018, 0.27, 0.075, 0.31, "#E06C75", 1, 0), ball(0.016, 0.21, 0.07, 0.27, "#F2C14E", 1, 0),
    ...barrel(-0.27, 0.16),
  ],
  storehouse: () => [
    ...put(house({ w: 0.7, d: 0.44, h: 0.3, roofH: 0.28, roof: BROWN_TILES, wall: PLANKS, door: null }), 0, 0, -0.08),
    // Wide barn doors with cross bracing.
    box(0.25, 0.23, 0.02, 0, 0, 0.145, FRAME),
    ...[-0.056, 0.056].flatMap((x) => [box(0.108, 0.21, 0.02, x, 0, 0.152, PLANKS), beam([x - 0.045, 0.02, 0.165], [x + 0.045, 0.19, 0.165], 0.014, LIGHT_TIMBER)]),
    beam([0, 0.5, 0.1], [0, 0.5, 0.26], 0.022, FRAME),
    box(0.005, 0.12, 0.005, 0, 0.38, 0.25, "#C9B183"),
    ...crate(0.27, 0.26, 0.1), ...crate(0.37, 0.24, 0.075), ...crate(0.29, 0.25, 0.065, 0.1),
    ...barrel(-0.25, 0.23), ...barrel(-0.33, 0.25), ...barrel(-0.28, 0.31, 0.85),
    ball(0.04, 0.17, 0.028, 0.3, cloth("#D6C29A"), 0.9),
  ],
  granary: () => [
    // Raised on staddle stones against rats.
    ...[-0.19, 0.19].flatMap((x) => [
      ...[-0.09, 0.09].flatMap((dx) => [-0.09, 0.09].map((z) => tube(0.03, 0.022, 0.07 + SINK, 6, x + dx, -SINK, z - 0.04, STONE))),
      tube(0.17, 0.155, 0.34, 12, x, 0.07, -0.04, PLANKS),
      ...[0.1, 0.22, 0.35].map((y) => tube(0.176, 0.176, 0.014, 12, x, y, -0.04, FRAME)),
      lathe([[0.2, 0.39], [0.225, 0.41], [0.13, 0.55], [0.03, 0.66], [0, 0.67]], 12, x, 0, -0.04, THATCH),
      box(0.075, 0.12, 0.02, x, 0.14, 0.125, DARK_PLANKS),
    ]),
    beam([0.19, 0, 0.27], [0.19, 0.16, 0.14], 0.016, LIGHT_TIMBER),
    ...[[0, 0.24], [-0.07, 0.29], [0.05, 0.31]].map(([x, z]) => ball(0.045, x, 0.032, z, cloth("#D6C29A"), 0.85)),
    ...[[-0.3, 0.26], [-0.22, 0.32]].flatMap(([x, z]) => [tube(0.02, 0.036, 0.09, 7, x, 0, z, STRAW), cone(0.04, 0.05, 7, x, 0.08, z, STRAW)]),
  ],
  well: () => [
    tube(0.17, 0.18, 0.13 + SINK, 14, 0, -SINK, 0, STONE),
    tube(0.185, 0.185, 0.02, 14, 0, 0.12, 0, PALE_STONE),
    tube(0.135, 0.135, 0.004, 14, 0, 0.139, 0, "#1D4C66"),
    ...[-0.17, 0.17].map((x) => box(0.026, 0.4, 0.03, x, 0, 0, FRAME)),
    paint(new THREE.CylinderGeometry(0.022, 0.022, 0.32, 8).rotateZ(Math.PI / 2).translate(0, 0.3, 0), TIMBER),
    beam([0.17, 0.3, 0], [0.21, 0.3, 0.05], 0.012, IRON),
    box(0.006, 0.1, 0.006, 0.03, 0.2, 0, "#CDB98C"),
    lathe([[0.02, 0], [0.028, 0.045], [0, 0.03]], 8, 0.03, 0.155, 0, PLANKS),
    ...pitched(0.46, 0.14, 0.32, 0.38, RED_TILES, 0.02),
    footed(0.6, 0.008, 0.6, 0, 0, DARK_STONE),
    ...barrel(0.24, 0.2, 0.8),
  ],
  farm_plot: () => [
    // Crops grow in `cropGeometry`; this is the fence, gate and scarecrow.
    ...[-0.46, 0.46].flatMap((v) => [0.05, 0.1].flatMap((y) => [
      ...(v > 0 ? [-0.29, 0.29].map((x) => box(0.34, 0.016, 0.012, x, y, v, LIGHT_TIMBER)) : [box(0.92, 0.016, 0.012, 0, y, v, LIGHT_TIMBER)]),
      box(0.012, 0.016, 0.92, v, y, 0, LIGHT_TIMBER),
    ])),
    ...[-0.46, -0.12, 0.12, 0.46].flatMap((x) => [-0.46, 0.46].map((z) => box(0.024, 0.16 + SINK, 0.024, x, -SINK, z, TIMBER))),
    ...[-0.46, 0.46].map((x) => box(0.024, 0.16 + SINK, 0.024, x, -SINK, 0, TIMBER)),
    box(0.016, 0.27, 0.016, 0.24, 0, -0.16, FRAME),
    box(0.2, 0.014, 0.014, 0.24, 0.18, -0.16, FRAME),
    lathe([[0.045, 0.08], [0.03, 0.2], [0, 0.205]], 7, 0.24, 0, -0.16, cloth("#7C5A8C")),
    ball(0.03, 0.24, 0.24, -0.16, STRAW),
    lathe([[0.055, 0], [0.026, 0.008], [0.018, 0.05], [0, 0.055]], 8, 0.24, 0.26, -0.16, "#6E4A2C"),
  ],
  communal_hall: () => [
    // Long feasting hall with carved gable beams.
    ...put(house({ w: 0.8, d: 0.4, h: 0.27, roofH: 0.36, roof: THATCH, wall: OCHRE, door: null, windows: [-0.29, 0.29], over: 0.06 }), 0, 0, -0.08),
    ...[-0.46, 0.46].flatMap((x) => [beam([x, 0.52, -0.02], [x, 0.7, -0.14], 0.022, FRAME), beam([x, 0.52, -0.14], [x, 0.7, -0.02], 0.022, FRAME)]),
    // Porch.
    ...put([...pitched(0.24, 0.13, 0.28, 0.2, THATCH), gableWall(0.18, 0.1, 0.2, 0.205, OCHRE)], 0, 0, 0.18, Math.PI / 2),
    ...[-0.1, 0.1].map((x) => box(0.026, 0.22, 0.026, x, 0, 0.28, FRAME)),
    ...doorAt(0, 0.13, 0.12, 0.18),
    ...banner(-0.17, 0.09, 0.13, "#3E7CB1"), ...banner(0.17, 0.09, 0.13, "#3E7CB1"),
    ...[-0.24, 0.24].flatMap((x) => [box(0.16, 0.012, 0.05, x, 0.06, 0.33, LIGHT_TIMBER), ...[-0.06, 0.06].map((dx) => box(0.014, 0.06, 0.04, x + dx, 0, 0.33, FRAME))]),
    ...chimney(0.2, -0.08, 0.62, 0.07),
  ],
  learning_hall: () => [
    ...put(house({ w: 0.64, d: 0.36, h: 0.32, roofH: 0.26, roof: SLATE, wall: CREAM, door: -0.16, windows: [0.02, 0.16, 0.28], shutters: null }), 0.08, 0, -0.05),
    // Bell tower.
    footed(0.2, 0.62, 0.2, -0.3, -0.02, PALE_STONE),
    ...windowAt(-0.3, 0.3, 0.086, 0.05, 0.12, null),
    ...[-0.08, 0.08].flatMap((x) => [-0.08, 0.08].map((z) => box(0.03, 0.13, 0.03, -0.3 + x, 0.62, z - 0.02, PALE_STONE))),
    lathe([[0.045, 0], [0.034, 0.03], [0.022, 0.06], [0, 0.065]], 8, -0.3, 0.645, -0.02, GOLD),
    box(0.23, 0.02, 0.23, -0.3, 0.745, -0.02, FRAME),
    ...put(spire(0.15, 0.3, 4, 0, 0, 0, SLATE), -0.3, 0.765, -0.02, Math.PI / 4),
    bush(0.36, 0.22), bush(0.24, 0.23, 0.04), ...lantern(-0.12, 0.3),
  ],
  basic_workshop: () => [
    ...put(house({ w: 0.36, d: 0.44, h: 0.27, roofH: 0.22, roof: SLATE, wall: PLANKS, door: 0, windows: [] }), -0.2, 0, -0.03),
    ...chimney(-0.32, -0.18, 0.56),
    // Open lean-to over the saw bench.
    ...[-0.2, 0.2].map((z) => box(0.024, 0.2, 0.024, 0.4, 0, z - 0.03, FRAME)),
    paint(new THREE.BoxGeometry(0.48, 0.022, 0.5).rotateZ(-0.17).translate(0.2, 0.25, -0.03), SLATE),
    box(0.22, 0.014, 0.09, 0.2, 0.085, -0.03, LIGHT_TIMBER),
    ...[0.11, 0.29].map((x) => box(0.016, 0.085, 0.08, x, 0, -0.03, FRAME)),
    paint(new THREE.CylinderGeometry(0.05, 0.05, 0.006, 14).rotateX(Math.PI / 2).translate(0.21, 0.1, -0.03), STEEL),
    ...logs(0.2, 0.32, 0.28), ...logs(0.23, -0.34, 0.24),
    ...[0, 1, 2].map((i) => box(0.2, 0.012, 0.045, -0.12, 0.014 * i, 0.34, LIGHT_TIMBER)),
  ],
  guild_hall: () => [
    ...put(house({ w: 0.7, d: 0.42, h: 0.42, roofH: 0.3, roof: VIOLET_TILES, jetty: true, wall: CREAM, door: null, windows: [-0.27, 0.27, 0.13, -0.13], shutters: "#5F4787", dormer: true }), 0, 0, -0.08),
    ...doorAt(0, 0.135, 0.13, 0.175, ["#6B4AA8", "planks"]),
    ...[-0.27, 0.27].flatMap((x) => windowAt(x, 0.07, 0.136, 0.08, 0.08, null)),
    ...banner(-0.13, 0.05, 0.14, "#8B5FBF"), ...banner(0.13, 0.05, 0.14, "#D9A93B"),
    ...chimney(-0.28, -0.2, 0.8), ...flag(0.38, 0.66, -0.08, "#8B5FBF"),
    // Sign on an iron bracket.
    box(0.012, 0.012, 0.12, 0.36, 0.27, 0.2, IRON), box(0.01, 0.08, 0.08, 0.36, 0.18, 0.215, GOLD),
    ...lantern(0.33, 0.33), ...barrel(-0.36, 0.22),
  ],
  administrative_hall: () => [
    // Marble steps, columned front and a gilded dome.
    footed(0.9, 0.04, 0.74, 0, 0, PALE_STONE), box(0.82, 0.03, 0.64, 0, 0.04, -0.02, PALE_STONE),
    box(0.72, 0.36, 0.42, 0, 0.07, -0.1, CREAM),
    ...[-0.36, 0.36].flatMap((x) => [-0.31, 0.11].map((z) => box(0.04, 0.36, 0.04, x, 0.07, z, PALE_STONE))),
    ...[-0.3, -0.18, -0.06, 0.06, 0.18, 0.3].flatMap((x) => [
      lathe([[0.03, 0], [0.024, 0.02], [0.02, 0.28], [0.032, 0.31]], 9, x, 0.07, 0.23, "#F4EEDF"),
      box(0.066, 0.016, 0.066, x, 0.375, 0.23, PALE_STONE),
    ]),
    box(0.76, 0.04, 0.62, 0, 0.39, -0.02, PALE_STONE),
    ...put([...pitched(0.62, 0.17, 0.78, 0.43, SLATE), gableWall(0.6, 0.15, 0.7, 0.43, CREAM)], 0, 0, -0.02, Math.PI / 2),
    ...doorAt(0, 0.115, 0.12, 0.24, ["#7A3B2E", "planks"]).map((g) => g.translate(0, 0.07, 0)),
    ...[-0.24, -0.13, 0.13, 0.24].flatMap((x) => windowAt(x, 0.2, 0.112, 0.05, 0.12, null)),
    tube(0.13, 0.14, 0.16, 12, 0, 0.52, -0.08, PALE_STONE),
    ...Array.from({ length: 6 }, (_, i) => paint(new THREE.BoxGeometry(0.03, 0.07, 0.01).translate(0, 0.6, 0.136).rotateY((i / 6) * Math.PI * 2).translate(0, 0, -0.08), GLASS)),
    lathe([[0.155, 0], [0.145, 0.06], [0.1, 0.12], [0.03, 0.155], [0.012, 0.2], [0, 0.24]], 14, 0, 0.68, -0.08, GOLD),
    ...flag(0.33, 0.43, 0.24, "#3E7CB1", 0.3), ...flag(-0.33, 0.43, 0.24, "#3E7CB1", 0.3),
  ],
  marketplace: () => [
    footed(0.92, 0.012, 0.92, 0, 0, DARK_STONE),
    ...([[-0.27, -0.25, "#C8453B", 0], [0.27, -0.25, "#E0A92F", 0], [-0.28, 0.25, "#3E7CB1", Math.PI], [0.28, 0.25, "#5C9A4A", Math.PI]] as const).flatMap(([x, z, c, r]) =>
      put([
        box(0.3, 0.09, 0.12, 0, 0, 0.03, PLANKS), box(0.32, 0.012, 0.15, 0, 0.09, 0.03, LIGHT_TIMBER),
        ...[-0.15, 0.15].flatMap((dx) => [box(0.014, 0.27, 0.014, dx, 0, 0.1, FRAME), box(0.014, 0.32, 0.014, dx, 0, -0.1, FRAME)]),
        // Striped awning.
        ...Array.from({ length: 6 }, (_, i) => paint(new THREE.BoxGeometry(0.059, 0.01, 0.27).rotateX(0.24).translate(-0.147 + i * 0.059, 0.3, 0.01), cloth(i % 2 ? "#F2E8D2" : c))),
        ...Array.from({ length: 6 }, (_, i) => box(0.05, 0.03, 0.006, -0.147 + i * 0.059, 0.238, 0.142, cloth(i % 2 ? "#F2E8D2" : c))),
        // Baskets of wares.
        ...["#D9682B", "#7DAA46", "#C43D45", "#E8C15A"].flatMap((w, i) => {
          const wx = -0.11 + i * 0.073;
          return [tube(0.03, 0.024, 0.024, 7, wx, 0.102, 0.04, STRAW), ...[[0, 0], [0.012, 0.012], [-0.012, 0.008]].map(([a, b]) => ball(0.013, wx + a, 0.132, 0.04 + b, w, 1, 0))];
        }),
      ], x, 0, z, r)
    ),
    // Fountain in the middle.
    tube(0.1, 0.11, 0.06, 12, 0, 0, 0, PALE_STONE), tube(0.085, 0.085, 0.004, 12, 0, 0.06, 0, "#5FB4CF"),
    lathe([[0.024, 0], [0.016, 0.1], [0.05, 0.13], [0.012, 0.14], [0.01, 0.18], [0, 0.19]], 9, 0, 0.05, 0, PALE_STONE),
    ...barrel(0.03, -0.38, 0.9), ...crate(-0.05, -0.38), ...crate(0.42, 0.02, 0.06),
  ],
  smeltery: () => [
    // Brick blast furnace fed by a ramp, with a casting shed.
    lathe([[0.27, -SINK], [0.25, 0.1], [0.19, 0.34], [0.13, 0.52], [0.125, 0.72], [0.15, 0.75], [0.1, 0.75], [0, 0.7]], 12, -0.15, 0, -0.06, ["#8D6A58", "stone"]),
    ...[0.12, 0.34, 0.54].map((y, i) => tube([0.25, 0.195, 0.135][i], [0.255, 0.2, 0.14][i], 0.02, 12, -0.15, y, -0.06, IRON)),
    tube(0.1, 0.1, 0.01, 10, -0.15, 0.735, -0.06, EMBER),
    box(0.15, 0.15, 0.08, -0.15, 0, 0.17, DARK_STONE), box(0.09, 0.09, 0.09, -0.15, 0.01, 0.172, EMBER),
    box(0.03, 0.012, 0.2, -0.15, 0.002, 0.3, EMBER),
    ...put([...pitched(0.4, 0.16, 0.42, 0.24, DARK_SLATE), ...[-0.15, 0.15].flatMap((x) => [-0.14, 0.14].map((z) => box(0.028, 0.26, 0.028, x, 0, z, FRAME)))], 0.25, 0, -0.08),
    ...[0, 1, 2].flatMap((i) => [box(0.09, 0.022, 0.035, 0.2 + (i % 2) * 0.04, 0.022 * i, -0.05, "#B4653A"), box(0.09, 0.022, 0.035, 0.32, 0.022 * i, -0.13, "#8C939C")]),
    ...[[0.3, 0.3, 0.09], [0.21, 0.34, 0.06], [0.38, 0.34, 0.06]].map(([x, z, r]) => ball(r, x, 0, z, "#6B4536", 0.7, 1)),
    ball(0.075, 0.06, 0, 0.36, "#2C2A2A", 0.6, 1),
  ],
  smithy: () => [
    ...put(house({ w: 0.4, d: 0.46, h: 0.27, roofH: 0.25, roof: DARK_SLATE, wall: STONE, framed: false, door: 0.02, windows: [] }), -0.22, 0, -0.04),
    ...chimney(-0.36, -0.2, 0.68, 0.12, DARK_STONE),
    // Open forge.
    ...[-0.22, 0.2].map((z) => box(0.03, 0.22, 0.03, 0.42, 0, z - 0.02, FRAME)),
    paint(new THREE.BoxGeometry(0.48, 0.024, 0.54).rotateZ(-0.16).translate(0.21, 0.265, -0.02), DARK_SLATE),
    box(0.17, 0.1, 0.17, 0.12, 0, -0.14, DARK_STONE), box(0.12, 0.012, 0.12, 0.12, 0.1, -0.14, EMBER),
    lathe([[0.09, 0], [0.05, 0.08], [0.035, 0.2]], 4, 0.12, 0.19, -0.14, IRON),
    tube(0.045, 0.05, 0.07, 9, 0.26, 0, 0.06, TIMBER),
    box(0.1, 0.022, 0.05, 0.26, 0.092, 0.06, IRON), box(0.05, 0.03, 0.034, 0.26, 0.07, 0.06, IRON), cone(0.018, 0.05, 6, 0.33, 0.08, 0.06, IRON),
    ...barrel(0.38, 0.26), tube(0.028, 0.028, 0.004, 8, 0.38, 0.066, 0.26, "#2F6D8A"),
    // Finished blades on a rack.
    box(0.2, 0.014, 0.014, 0.12, 0.13, 0.32, FRAME), ...[0.03, 0.21].map((x) => box(0.016, 0.14, 0.016, x, 0, 0.32, FRAME)),
    ...[0.07, 0.12, 0.17].flatMap((x) => [box(0.012, 0.13, 0.004, x, 0.02, 0.335, STEEL), box(0.034, 0.008, 0.01, x, 0.135, 0.335, GOLD)]),
    box(0.07, 0.07, 0.012, -0.22, 0.2, 0.205, IRON),
  ],
  arcane_academy: () => [
    ...put(house({ w: 0.56, d: 0.38, h: 0.36, roofH: 0.28, roof: VIOLET_TILES, wall: ["#D6CFE2", "stone"], framed: false, door: 0.02, windows: [-0.16, 0.18], shutters: null }), 0.13, 0, -0.08),
    ...roundTower(0.15, 0.78, -0.27, -0.06, ["#C3BAD6", "stone"], VIOLET_TILES, 0.44),
    ...roundTower(0.075, 0.56, 0.38, -0.24, ["#C3BAD6", "stone"], VIOLET_TILES, 0.26),
    // Floating crystal and rune circle.
    tube(0.11, 0.12, 0.02, 12, -0.12, 0, 0.32, PALE_STONE), tube(0.09, 0.09, 0.004, 12, -0.12, 0.02, 0.32, ARCANE), tube(0.075, 0.075, 0.006, 12, -0.12, 0.02, 0.32, DARK_STONE),
    paint(new THREE.OctahedronGeometry(0.04).scale(1, 1.7, 1).translate(-0.12, 0.15, 0.32), ARCANE),
    ...[0, 2.1, 4.2].map((a) => paint(new THREE.OctahedronGeometry(0.016).scale(1, 1.6, 1).translate(-0.12 + Math.cos(a) * 0.08, 0.11, 0.32 + Math.sin(a) * 0.08), ARCANE)),
    ...banner(0.03, 0.16, 0.115, "#6B4AA8"), ...lantern(0.3, 0.28), bush(0.4, 0.2, 0.05, "#5B6FA8"),
  ],
  // Walls stand as a post or tower; WALL_ARMS reach out to whichever neighbours they join.
  palisade: () => [
    ...[-0.075, 0, 0.075].flatMap((x, i) => stake(x, 0, 0.44 + (i === 1 ? 0.05 : 0), i)),
    ...[-0.04, 0.04].flatMap((x, i) => stake(x, 0.06, 0.4, i + 1)),
  ],
  stone_wall: () => [
    tube(0.15, 0.175, 0.56 + SINK, 10, 0, -SINK, 0, STONE),
    tube(0.175, 0.15, 0.04, 10, 0, 0.53, 0, STONE),
    ...merlons(0.15, 0.57, 7, 0.07, PALE_STONE),
    box(0.014, 0.07, 0.32, 0, 0.3, 0, "#26221F"),
  ],
  gate: () => [
    ...[-0.335, 0.335].flatMap((x) => [
      ...put([tube(0.15, 0.17, 0.72 + SINK, 10, 0, -SINK, 0, STONE), tube(0.175, 0.15, 0.04, 10, 0, 0.69, 0, STONE), ...merlons(0.15, 0.73, 7, 0.07, PALE_STONE)], x, 0, 0),
      ...banner(x, 0.4, 0.155, "#A8322D"),
      ...put(banner(-x, 0.4, 0.155, "#A8322D"), 0, 0, 0, Math.PI),
    ]),
    // Arched passage with a raised portcullis.
    paint(archShape(0.56, 0.62, 0.19, 0.3, 0.24), STONE),
    ...[-0.2, -0.07, 0.07, 0.2].map((x) => box(0.07, 0.07, 0.24, x, 0.62, 0, PALE_STONE)),
    ...[-0.12, -0.06, 0, 0.06, 0.12].map((x) => box(0.012, 0.16, 0.012, x, 0.3, 0.02, IRON)),
    ...[0.32, 0.38].map((y) => box(0.36, 0.01, 0.012, 0, y, 0.02, IRON)),
    ...[-1, 1].map((s) => paint(new THREE.BoxGeometry(0.17, 0.34, 0.02).translate(s * 0.085, 0.17, 0).rotateY(-s * 1.25).translate(-s * -0.19, 0, 0.1), DARK_PLANKS)),
  ],
  watchtower: () => [
    footed(0.42, 0.05, 0.42, 0, 0, DARK_STONE),
    paint(new THREE.CylinderGeometry(0.235, 0.285, 0.66 + SINK, 4).rotateY(Math.PI / 4).translate(0, (0.66 - SINK) / 2, 0), STONE),
    ...[0, 1, 2, 3].flatMap((i) => put([
      box(0.02, 0.08, 0.012, 0, 0.42, 0.176, "#26221F"),
      ...[-0.13, 0.13].map((x) => beam([x, 0.58, 0.165], [x, 0.68, 0.235], 0.02, FRAME)),
      box(0.46, 0.09, 0.016, 0, 0.7, 0.225, PLANKS), box(0.48, 0.016, 0.026, 0, 0.79, 0.225, FRAME),
      box(0.028, 0.28, 0.028, 0.215, 0.7, 0.215, FRAME),
    ], 0, 0, 0, (i * Math.PI) / 2)),
    box(0.48, 0.03, 0.48, 0, 0.67, 0, PLANKS),
    ...put(spire(0.36, 0.34, 4, 0, 0, 0, RED_TILES), 0, 0.97, 0, Math.PI / 4),
    ...flag(0, 1.32, 0, "#C8453B", 0.17), box(0.03, 0.045, 0.03, 0, 0.88, 0, GLASS),
    ...doorAt(0, 0.205, 0.09, 0.17),
    ...barrel(0.28, 0.12, 0.8), ...crate(0.27, 0.22, 0.05),
  ],
  barracks: () => [
    ...put(house({ w: 0.78, d: 0.34, h: 0.3, roofH: 0.24, roof: ["#8F332C", "tiles"], wall: STONE, framed: false, door: 0, windows: [-0.28, -0.15, 0.15, 0.28], shutters: "#6A2A25" }), 0, 0, -0.22),
    ...chimney(0.25, -0.34, 0.6),
    ...banner(-0.08, 0.14, -0.045, "#C8453B").map((g) => g.translate(-0.01, 0, 0)), ...banner(0.09, 0.14, -0.045, "#C8453B"),
    ...flag(-0.42, 0.3, -0.22, "#C8453B", 0.42),
    // Drill yard: weapon rack, straw targets and a training post.
    ...[-0.4, -0.12].map((x) => box(0.016, 0.16, 0.016, x, 0, 0.26, FRAME)), ...[0.06, 0.14].map((y) => box(0.3, 0.012, 0.014, -0.26, y, 0.26, FRAME)),
    ...[-0.36, -0.3, -0.24, -0.18].flatMap((x, i) => i % 2
      ? [box(0.014, 0.17, 0.005, x, 0.01, 0.272, STEEL), box(0.04, 0.008, 0.01, x, 0.15, 0.272, GOLD)]
      : [box(0.009, 0.26, 0.009, x, 0, 0.272, LIGHT_TIMBER), cone(0.012, 0.035, 5, x, 0.26, 0.272, STEEL)]),
    ...[0.18, 0.36].flatMap((x) => [
      ...["#E9DDBB", "#C8453B", "#E9DDBB", "#C8453B"].map((c, i) => paint(new THREE.CylinderGeometry(0.066 - i * 0.017, 0.066 - i * 0.017, 0.024, 14).rotateX(Math.PI / 2 - 0.2).translate(x, 0.115, 0.3 + i * 0.003), c)),
      beam([x - 0.045, 0, 0.32], [x, 0.16, 0.28], 0.012, FRAME), beam([x + 0.045, 0, 0.32], [x, 0.16, 0.28], 0.012, FRAME),
    ]),
    ...[0.03].flatMap((x) => [box(0.026, 0.19, 0.026, x, 0, 0.2, FRAME), box(0.13, 0.016, 0.016, x, 0.13, 0.2, FRAME), ball(0.026, x, 0.2, 0.2, STRAW), tube(0.034, 0.03, 0.1, 7, x, 0.07, 0.2, STRAW)]),
  ],
  stable: () => [
    ...put(house({ w: 0.82, d: 0.32, h: 0.25, roofH: 0.23, roof: THATCH, wall: PLANKS, door: null }), 0, 0, -0.27),
    ...[-0.29, -0.1, 0.1, 0.29].flatMap((x) => [box(0.125, 0.185, 0.014, x, 0.01, -0.108, "#241910"), box(0.125, 0.1, 0.02, x, 0.005, -0.1, ["#6E8A7A", "planks"])]),
    footed(0.92, 0.006, 0.52, 0, 0.19, ["#8F7449", "plaster"]),
    ...[-0.45, 0.45].flatMap((x) => [0.06, 0.1].map((y) => box(0.012, 0.012, 0.5, x, y, 0.19, LIGHT_TIMBER))), ...[0.06, 0.1].map((y) => box(0.52, 0.012, 0.012, -0.19, y, 0.44, LIGHT_TIMBER)),
    ...[-0.45, -0.2, 0.06, 0.45].map((x) => box(0.02, 0.13, 0.02, x, 0, 0.44, FRAME)),
    box(0.17, 0.045, 0.055, -0.27, 0, 0.36, PLANKS), box(0.11, 0.065, 0.075, 0.36, 0, 0.32, STRAW), box(0.11, 0.065, 0.075, 0.37, 0, 0.23, STRAW), box(0.1, 0.06, 0.075, 0.365, 0.065, 0.28, STRAW),
    ...flag(0.36, 0.0, -0.09, "#C23B32", 0.5),
  ],
  harbour: () => [
    footed(0.98, 0.04, 0.44, 0, 0.26, STONE), ...[-0.44, -0.22, 0, 0.22, 0.44].map((x) => box(0.026, 0.19, 0.026, x, -0.13, 0.485, FRAME)),
    ...put(house({ w: 0.5, d: 0.29, h: 0.27, roofH: 0.22, roof: ["#5F7288", "tiles"], wall: PLANKS, door: -0.08, windows: [0.15], shutters: "#3E6E8C" }), -0.2, 0, -0.22),
    box(0.034, 0.5, 0.034, 0.3, 0, 0.2, FRAME), beam([0.3, 0.3, 0.2], [0.27, 0.56, 0.43], 0.022, LIGHT_TIMBER), box(0.005, 0.28, 0.005, 0.27, 0.27, 0.43, LIGHT_TIMBER), ...put(crate(0, 0, 0.08), 0.27, 0.19, 0.43),
    ...barrel(-0.13, 0.3, 0.9), ...crate(0.08, 0.33, 0.06), ...flag(0.36, 0.03, 0.08, "#3F7FB5", 0.6),
  ],
};

function stake(x: number, z: number, h: number, i: number): Part[] {
  return [tube(0.04, 0.045, h + SINK, 7, x, -SINK, z, [["#8A6038", "#7B5431", "#96693F"][i % 3], "beam"]), cone(0.04, 0.09, 7, x, h, z, ["#C79A5C", "beam"])];
}

/** A wall panel with an arched opening through it. */
function archShape(w: number, h: number, r: number, spring: number, depth: number): THREE.BufferGeometry {
  const s = new THREE.Shape([new THREE.Vector2(-w / 2, -SINK), new THREE.Vector2(-r, -SINK), new THREE.Vector2(-r, spring - 0.06)]);
  for (let i = 1; i <= 8; i += 1) {
    const a = Math.PI - (i / 8) * Math.PI;
    s.lineTo(Math.cos(a) * r, spring - 0.06 + Math.sin(a) * r * 1.1);
  }
  s.lineTo(r, -SINK);
  s.lineTo(w / 2, -SINK);
  s.lineTo(w / 2, h);
  s.lineTo(-w / 2, h);
  return new THREE.ExtrudeGeometry(s, { depth, bevelEnabled: false }).translate(0, 0, -depth / 2);
}

/** Half a wall section, from the middle of a tile to its +x edge, turned towards each neighbour it joins. */
export const WALL_ARMS: Record<string, () => Part> = {
  palisade: () =>
    merge([0.12, 0.2, 0.28, 0.36, 0.44].flatMap((x, i) => stake(x, 0, 0.4 + (i % 2) * 0.035, i)).concat(
      [0.14, 0.3].map((y) => box(0.46, 0.026, 0.02, 0.27, y, 0.045, FRAME)),
    )),
  stone_wall: () =>
    merge([
      box(0.42, 0.44 + SINK, 0.17, 0.29, -SINK, 0, STONE),
      box(0.42, 0.05 + SINK, 0.21, 0.29, -SINK, 0, DARK_STONE),
      box(0.42, 0.024, 0.2, 0.29, 0.4, 0, PALE_STONE),
      ...[0.21, 0.33, 0.45].flatMap((x) => [-0.075, 0.075].map((z) => box(0.066, 0.075, 0.032, x, 0.44, z, PALE_STONE))),
    ]),
};

/** Where smoke rises from each model: x, y, z. */
export const SMOKE: Record<string, [number, number, number]> = {
  temporary_shelter: [0.32, 0.1, 0.24],
  family_home: [0.17, 0.74, -0.14],
  communal_hall: [0.2, 0.64, -0.08],
  basic_workshop: [-0.32, 0.58, -0.18],
  guild_hall: [-0.28, 0.82, -0.2],
  smeltery: [-0.15, 0.74, -0.06],
  smithy: [-0.36, 0.7, -0.2],
  barracks: [0.25, 0.62, -0.34],
  harbour: [-0.02, 0.55, -0.29],
};

export const buildingGeometry = (type: string): Part => merge(BUILDING_MODELS[type]());

/** Scaffolding, ladder and building supplies around a half-raised building. */
export const siteGeometry = (): Part =>
  merge([
    footed(0.86, 0.02, 0.8, 0, 0, ["#8E7A5E", "plaster"]),
    ...[-0.43, 0, 0.43].flatMap((x) => [-0.38, 0.38].map((z) => box(0.018, 0.62, 0.018, x, 0, z, LIGHT_TIMBER))),
    ...[-0.38, 0.38].flatMap((z) => [0.22, 0.44].flatMap((y) => [box(0.88, 0.012, 0.012, 0, y, z, TIMBER), box(0.86, 0.01, 0.07, 0, y + 0.012, z * 0.93, LIGHT_TIMBER)])),
    ...[-0.38, 0.38].map((z) => beam([-0.43, 0, z], [0, 0.6, z], 0.012, TIMBER)),
    ...[-0.024, 0.024].map((dx) => beam([0.3 + dx, 0, 0.47], [0.3 + dx, 0.5, 0.39], 0.01, TIMBER)),
    ...[0.1, 0.2, 0.3, 0.4].map((f) => box(0.05, 0.008, 0.008, 0.3, f, 0.47 - f * 0.16, TIMBER)),
    ...logs(-0.22, 0.45, 0.26),
    ...[0, 1, 2, 3, 4].map((i) => box(0.05, 0.03, 0.035, 0.02 + (i % 3) * 0.055, i > 2 ? 0.03 : 0, 0.45, PALE_STONE)),
  ]);

/** Rows of a crop, about a tile wide and 1 unit tall so growth can stretch it. */
export function cropGeometry(kind: "grain" | "sprout"): Part {
  const parts: Part[] = [];
  for (let row = 0; row < 7; row += 1) {
    for (let i = 0; i < 9; i += 1) {
      const n = (row * 7 + i * 13) % 5;
      const x = -0.37 + i * 0.092 + (n - 2) * 0.006;
      const z = -0.38 + row * 0.127;
      const h = 0.85 + n * 0.06;
      if (kind === "grain") {
        parts.push(paint(new THREE.ConeGeometry(0.026, h, 4, 1, true).rotateX(Math.PI).rotateY(n).translate(x, h / 2, z), ["#FFFFFF", "leaf"]));
      } else {
        parts.push(paint(new THREE.IcosahedronGeometry(0.03, 0).scale(1, 14, 1).translate(x, 0.4, z), ["#FFFFFF", "leaf"]));
      }
    }
  }
  return merge(parts);
}

/** Cottages that fill out a settlement around its real buildings. */
export const COTTAGES: Array<() => Part> = [
  () => merge([
    ...house({ w: 0.25, d: 0.19, h: 0.16, roofH: 0.17, roof: ["#FFFFFF", "thatch"], door: 0, windows: [-0.075], over: 0.035 }),
    ...chimney(0.08, -0.05, 0.34, 0.04),
  ].map(tintRoof)),
  () => merge([
    ...house({ w: 0.23, d: 0.19, h: 0.31, roofH: 0.19, roof: ["#FFFFFF", "tiles"], jetty: true, door: 0, windows: [-0.065, 0.065], over: 0.03, wall: CREAM, shutters: "#8A4B3A" }),
    ...chimney(-0.07, -0.06, 0.5, 0.045),
  ].map(tintRoof)),
  () => merge([
    ...house({ w: 0.2, d: 0.2, h: 0.18, roofH: 0.18, roof: ["#FFFFFF", "tiles"], door: 0.04, windows: [], over: 0.03, wall: OCHRE }),
    ...put(house({ w: 0.16, d: 0.13, h: 0.13, roofH: 0.1, roof: ["#FFFFFF", "tiles"], door: null, windows: [0.02], over: 0.025, wall: OCHRE }), -0.15, 0, -0.02),
    ...chimney(0.06, -0.07, 0.38, 0.045),
  ].map(tintRoof)),
];
/** Only the white parts (roofs) take the colour each cottage is given. */
function tintRoof(p: Part): Part {
  const c = p.getAttribute("color");
  if (c.getX(0) < 0.999 || c.getY(0) < 0.999 || c.getZ(0) < 0.999) untinted([p]);
  return p;
}

export const tentGeometry = (): Part =>
  merge([
    ...pitched(0.27, 0.23, 0.26, 0, ["#FFFFFF", "cloth"], 0.012),
    ...untinted([-0.135, 0.135].flatMap((x) => [beam([x, -0.05, -0.13], [x, 0.28, 0.025], 0.011, FRAME), beam([x, -0.05, 0.13], [x, 0.28, -0.025], 0.011, FRAME)])),
    ...untinted([box(0.24, 0.02, 0.07, 0, 0, 0, cloth("#8E4B3B"))]),
  ].map(tintRoof));

const TINT_TILES: Skin = ["#FFFFFF", "tiles"];

/** The building at the heart of a settlement, grander with each tier. White roofs take the tier colour. */
export function landmarkGeometry(tier: string): Part {
  const parts: Part[] = [];
  if (tier === "encampment") {
    parts.push(
      lathe([[0.27, 0], [0.24, 0.1], [0.05, 0.36], [0.03, 0.38]], 9, 0, 0, 0, ["#FFFFFF", "cloth"]),
      box(0.09, 0.16, 0.05, 0, 0, 0.235, "#3A2A1E"),
      ...[0, 1, 2, 3].map((i) => beam([Math.cos(i * 1.6) * 0.08, 0.3, Math.sin(i * 1.6) * 0.08], [-Math.cos(i * 1.6) * 0.05, 0.46, -Math.sin(i * 1.6) * 0.05], 0.012, FRAME)),
      ...Array.from({ length: 7 }, (_, i) => ball(0.02, Math.cos(i * 0.9) * 0.07 + 0.05, 0.004, 0.4 + Math.sin(i * 0.9) * 0.07, DARK_STONE, 0.8, 0)),
      cone(0.034, 0.1, 6, 0.05, 0.01, 0.4, EMBER), ...logs(-0.12, 0.42, 0.13)
    );
  } else if (tier === "ruins") {
    const old: Skin = ["#8F8C84", "stone"];
    parts.push(
      footed(0.7, 0.02, 0.6, 0, 0, DARK_STONE),
      footed(0.09, 0.42, 0.34, -0.3, -0.05, old), footed(0.08, 0.24, 0.12, -0.3, 0.2, old), footed(0.34, 0.2, 0.08, -0.05, -0.26, old), footed(0.12, 0.34, 0.08, 0.2, -0.26, old),
      ...put([paint(archShape(0.3, 0.4, 0.09, 0.22, 0.07), old)], 0.26, 0, 0.08, 1.4),
      ...[[-0.08, 0.1, 0.26], [0.06, 0.14, 0.1]].map(([x, z, h]) => tube(0.035, 0.04, h, 8, x, 0, z, PALE_STONE)),
      paint(new THREE.CylinderGeometry(0.035, 0.035, 0.22, 8).rotateZ(1.5).rotateY(0.6).translate(0.02, 0.05, 0.27), PALE_STONE),
      ...[[0.12, 0], [-0.17, 0.25], [0.32, -0.15]].map(([x, z]) => ball(0.05, x, 0.02, z, old, 0.7, 0)), bush(-0.2, -0.12, 0.07), bush(0.14, 0.24, 0.05)
    );
  } else if (tier === "city") {
    // Castle: a great keep, four towers, curtain walls and a gatehouse.
    const r = 0.52;
    for (const [i, [x, z]] of ([[r, r], [-r, r], [-r, -r], [r, -r]] as const).entries()) {
      parts.push(...roundTower(0.13, 0.62, x, z, PALE_STONE, TINT_TILES, 0.36));
      parts.push(...put([
        box(r * 2, 0.36 + SINK, 0.1, 0, -SINK, 0, PALE_STONE),
        ...Array.from({ length: 7 }, (_, k) => box(0.06, 0.06, 0.1, -0.33 + k * 0.11, 0.36, 0, PALE_STONE)),
      ], i % 2 ? (i === 1 ? -r : r) : 0, 0, i % 2 ? 0 : i === 0 ? r : -r, i % 2 ? Math.PI / 2 : 0));
    }
    parts.push(
      box(0.34, 0.5, 0.16, 0, 0, r + 0.02, PALE_STONE), box(0.17, 0.25, 0.17, 0, 0, r + 0.025, FRAME), box(0.13, 0.22, 0.176, 0, 0, r + 0.025, DARK_PLANKS),
      ...[-0.12, 0, 0.12].map((x) => box(0.06, 0.06, 0.16, x, 0.5, r + 0.02, PALE_STONE)),
      ...banner(-0.125, 0.24, r + 0.1, "#3E7CB1"), ...banner(0.125, 0.24, r + 0.1, "#3E7CB1"),
      footed(0.54, 0.86, 0.46, 0, -0.08, PALE_STONE), box(0.58, 0.03, 0.5, 0, 0.84, -0.08, DARK_STONE),
      ...put(pitched(0.6, 0.34, 0.54, 0.86, TINT_TILES), 0, 0, -0.08), ...put([gableWall(0.52, 0.3, 0.46, 0.86, PALE_STONE)], 0, 0, -0.08),
      ...[-0.15, 0, 0.15].flatMap((x) => [0.42, 0.63].flatMap((y) => windowAt(x, y, 0.155, 0.045, 0.1, null))),
      ...roundTower(0.1, 1.1, 0.27, 0.13, PALE_STONE, TINT_TILES, 0.4), ...roundTower(0.1, 1.1, -0.27, 0.13, PALE_STONE, TINT_TILES, 0.4),
      ...roundTower(0.13, 1.42, 0, -0.3, PALE_STONE, TINT_TILES, 0.52), ...flag(0, 1.95, -0.3, "#3E7CB1", 0.2)
    );
  } else if (tier === "town") {
    // Market hall with a tall clock tower.
    parts.push(
      footed(1.02, 0.03, 0.78, 0, 0, DARK_STONE),
      ...put(house({ w: 0.78, d: 0.4, h: 0.44, roofH: 0.34, roof: TINT_TILES, jetty: true, wall: CREAM, door: null, windows: [-0.3, -0.17, 0.17, 0.3], shutters: "#3F6A8A" }), 0, 0.02, -0.08),
      ...[-0.3, -0.18, 0.18, 0.3].flatMap((x) => [box(0.09, 0.14, 0.014, x, 0.02, 0.122, FRAME), box(0.07, 0.12, 0.018, x, 0.02, 0.122, GLASS)]),
      footed(0.24, 0.98, 0.24, 0, 0.14, PALE_STONE), ...doorAt(0, 0.265, 0.11, 0.2),
      ...[0.3, 0.7].map((y) => box(0.265, 0.02, 0.265, 0, y, 0.14, DARK_STONE)),
      ...[0, 1, 2, 3].flatMap((i) => put([
        paint(new THREE.CylinderGeometry(0.08, 0.08, 0.012, 16).rotateX(Math.PI / 2).translate(0, 0.83, 0.124), "#F6EFD9"),
        paint(new THREE.TorusGeometry(0.08, 0.008, 5, 16).translate(0, 0.83, 0.13), GOLD),
        box(0.008, 0.055, 0.004, 0, 0.83, 0.133, IRON), box(0.04, 0.008, 0.004, 0.018, 0.826, 0.133, IRON),
      ], 0, 0, 0.14, (i * Math.PI) / 2)),
      box(0.29, 0.026, 0.29, 0, 0.97, 0.14, FRAME),
      ...put(spire(0.205, 0.44, 4, 0, 0, 0, TINT_TILES), 0, 1.0, 0.14, Math.PI / 4),
      ...chimney(0.3, -0.2, 0.86), ...lantern(-0.42, 0.33), ...lantern(0.4, 0.33)
    );
  } else {
    // Hamlets gather around a longhouse, villages around a chapel with a belfry.
    const village = tier === "village";
    parts.push(...house({
      w: village ? 0.5 : 0.44, d: village ? 0.32 : 0.28, h: village ? 0.3 : 0.23, roofH: village ? 0.3 : 0.24,
      roof: village ? TINT_TILES : ["#FFFFFF", "thatch"], wall: village ? CREAM : OCHRE, door: village ? 0.06 : 0, windows: [-0.14, 0.17], shutters: "#6A4B7A",
    }));
    if (village) {
      parts.push(
        footed(0.17, 0.58, 0.17, -0.29, 0, PALE_STONE), ...windowAt(-0.29, 0.34, 0.09, 0.045, 0.1, null),
        ...[-0.065, 0.065].flatMap((x) => [-0.065, 0.065].map((z) => box(0.026, 0.1, 0.026, -0.29 + x, 0.58, z, FRAME))),
        lathe([[0.036, 0], [0.026, 0.026], [0.016, 0.05], [0, 0.054]], 8, -0.29, 0.6, 0, GOLD), box(0.19, 0.016, 0.19, -0.29, 0.68, 0, FRAME),
        ...put(spire(0.135, 0.3, 4, 0, 0, 0, TINT_TILES), -0.29, 0.696, 0, Math.PI / 4)
      );
    }
    parts.push(...chimney(0.15, -0.08, village ? 0.64 : 0.5, 0.055), ...lantern(village ? 0.22 : -0.2, 0.26));
  }
  return merge(parts.map(tintRoof));
}
