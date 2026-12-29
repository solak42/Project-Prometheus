/** Distinct low-poly models for every building type, about one tile wide, with baked colours. */
import * as THREE from "three";
import { box, cone, merge, paint, tube } from "./primitives";

const PLASTER = "#E6D9BE";
const STONE = "#A9A49A";
const DARK_STONE = "#77736C";
const TIMBER = "#8A5F38";
const DARK_TIMBER = "#5B4330";
const TILE_ROOF = "#A4503A";
const SLATE = "#53677C";
const THATCH = "#C9A351";

type Part = THREE.BufferGeometry;

/** Pitched roof, ridge along x, with its eaves at height y. */
function gable(w: number, h: number, d: number, x: number, y: number, z: number, color: string): Part {
  const tri = new THREE.Shape([new THREE.Vector2(-d / 2, 0), new THREE.Vector2(d / 2, 0), new THREE.Vector2(0, h)]);
  return paint(
    new THREE.ExtrudeGeometry(tri, { depth: w, bevelEnabled: false }).translate(0, 0, -w / 2).rotateY(Math.PI / 2).translate(x, y, z),
    color
  );
}

/** Walls sink below ground so nothing floats on a slope. */
const wall = (w: number, h: number, d: number, x: number, z: number, color: string) => box(w, h + 0.12, d, x, -0.12, z, color);

function hall(roof: string, body: string, tower: Part[]): Part[] {
  return [
    wall(0.74, 0.32, 0.4, 0, 0, body),
    gable(0.82, 0.26, 0.5, 0, 0.32, 0, roof),
    box(0.13, 0.2, 0.02, 0, 0, 0.205, DARK_TIMBER),
    box(0.07, 0.1, 0.02, -0.24, 0.13, 0.205, "#4A5C6E"),
    box(0.07, 0.1, 0.02, 0.24, 0.13, 0.205, "#4A5C6E"),
    ...tower,
  ];
}

const flag = (x: number, y: number, z: number, color: string) => [
  box(0.018, 0.3, 0.018, x, y, z, DARK_TIMBER),
  box(0.14, 0.08, 0.012, x + 0.075, y + 0.2, z, color),
];

/** Keyed by the simulation's building_type. */
export const BUILDING_MODELS: Record<string, () => Part[]> = {
  temporary_shelter: () => [
    cone(0.26, 0.38, 5, -0.05, -0.03, 0, "#CDB88C"),
    tube(0.012, 0.012, 0.44, 4, -0.05, 0, 0, DARK_TIMBER),
    tube(0.06, 0.07, 0.05, 6, 0.27, -0.01, 0.14, DARK_STONE),
    cone(0.035, 0.09, 5, 0.27, 0.03, 0.14, "#F08A3A"),
  ],
  family_home: () => [
    wall(0.46, 0.25, 0.34, 0, 0, PLASTER),
    gable(0.54, 0.24, 0.44, 0, 0.25, 0, TILE_ROOF),
    box(0.08, 0.2, 0.08, 0.15, 0.3, -0.07, STONE),
    box(0.09, 0.15, 0.02, -0.07, 0, 0.172, DARK_TIMBER),
    box(0.07, 0.07, 0.02, 0.1, 0.09, 0.172, "#F0D48A"),
  ],
  storehouse: () => [
    wall(0.66, 0.3, 0.44, 0, 0, TIMBER),
    gable(0.74, 0.24, 0.54, 0, 0.3, 0, "#6E4A2C"),
    box(0.2, 0.22, 0.02, 0, 0, 0.225, "#4A3322"),
    box(0.12, 0.12, 0.12, 0.3, 0, 0.32, "#B08850"),
    box(0.1, 0.1, 0.1, 0.17, 0, 0.36, "#9C7440"),
  ],
  granary: () => [
    ...[-0.17, 0.17].flatMap((x) => [
      tube(0.16, 0.16, 0.5, 9, x, -0.1, 0, "#D8C490"),
      tube(0.166, 0.166, 0.03, 9, x, 0.2, 0, TIMBER),
      cone(0.2, 0.2, 9, x, 0.4, 0, THATCH),
    ]),
    box(0.07, 0.12, 0.02, 0, 0, 0.16, DARK_TIMBER),
  ],
  well: () => [
    tube(0.17, 0.18, 0.24, 10, 0, -0.1, 0, STONE),
    tube(0.13, 0.13, 0.01, 10, 0, 0.138, 0, "#2C6E8C"),
    box(0.03, 0.4, 0.03, -0.16, 0, 0, DARK_TIMBER),
    box(0.03, 0.4, 0.03, 0.16, 0, 0, DARK_TIMBER),
    gable(0.44, 0.13, 0.3, 0, 0.38, 0, TILE_ROOF),
    box(0.05, 0.06, 0.05, 0, 0.24, 0, TIMBER),
  ],
  farm_plot: () => [
    // Crops themselves are painted on the ground; this is the fence and scarecrow.
    ...[-0.43, 0.43].flatMap((v) => [box(0.88, 0.02, 0.02, 0, 0.09, v, TIMBER), box(0.02, 0.02, 0.88, v, 0.09, 0, TIMBER)]),
    ...[-0.43, 0, 0.43].flatMap((x) => [-0.43, 0.43].map((z) => box(0.03, 0.22, 0.03, x, -0.08, z, DARK_TIMBER))),
    box(0.02, 0.3, 0.02, 0.18, 0, -0.12, DARK_TIMBER),
    box(0.18, 0.02, 0.02, 0.18, 0.2, -0.12, DARK_TIMBER),
    cone(0.05, 0.07, 6, 0.18, 0.28, -0.12, THATCH),
  ],
  communal_hall: () => hall(THATCH, PLASTER, flag(-0.36, 0.45, 0, "#3E7CB1")),
  learning_hall: () => hall(SLATE, PLASTER, [box(0.16, 0.22, 0.16, 0, 0.5, 0, PLASTER), cone(0.15, 0.18, 4, 0, 0.72, 0, SLATE)]),
  basic_workshop: () => [
    wall(0.4, 0.26, 0.4, -0.14, 0, TIMBER),
    gable(0.46, 0.2, 0.5, -0.14, 0.26, 0, SLATE),
    ...[-0.17, 0.17].map((z) => box(0.03, 0.24, 0.03, 0.34, 0, z, DARK_TIMBER)),
    box(0.34, 0.025, 0.46, 0.21, 0.24, 0, "#7C6A4C"),
    box(0.18, 0.09, 0.1, 0.2, 0, 0, "#B08850"),
    box(0.04, 0.04, 0.34, 0.12, 0, 0.32, "#C79A5C"),
    box(0.04, 0.04, 0.34, 0.18, 0, 0.32, "#B88A4C"),
  ],
  guild_hall: () => hall("#6B4A8E", STONE, [...flag(-0.36, 0.45, 0, "#8B5FBF"), ...flag(0.34, 0.45, 0, "#E5C171")]),
  administrative_hall: () => [
    wall(0.84, 0.1, 0.62, 0, 0, STONE),
    box(0.7, 0.34, 0.42, 0, 0.1, -0.04, "#DCD4C2"),
    ...[-0.27, -0.09, 0.09, 0.27].map((x) => tube(0.03, 0.03, 0.34, 7, x, 0.1, 0.24, "#F0E9DA")),
    gable(0.78, 0.18, 0.66, 0, 0.44, 0, SLATE),
    tube(0.11, 0.12, 0.26, 8, 0, 0.54, 0, "#DCD4C2"),
    cone(0.14, 0.18, 8, 0, 0.8, 0, "#D9A93B"),
  ],
  marketplace: () => [
    wall(0.86, 0.02, 0.86, 0, 0, "#B9AD93"),
    ...([[-0.24, -0.2, "#C8453B"], [0.24, -0.16, "#E5B93C"], [0, 0.24, "#3E7CB1"]] as const).flatMap(([x, z, c]) => [
      box(0.28, 0.1, 0.16, x, 0.02, z, TIMBER),
      ...[-0.13, 0.13].flatMap((dx) => [-0.1, 0.1].map((dz) => box(0.018, 0.27, 0.018, x + dx, 0.02, z + dz, DARK_TIMBER))),
      gable(0.34, 0.1, 0.28, x, 0.28, z, c),
      box(0.05, 0.05, 0.05, x - 0.07, 0.12, z, "#D9682B"),
      box(0.05, 0.05, 0.05, x + 0.05, 0.12, z, "#6BA34A"),
    ]),
  ],
  smeltery: () => [
    tube(0.17, 0.27, 0.56, 9, -0.12, -0.08, 0, DARK_STONE),
    tube(0.1, 0.17, 0.2, 9, -0.12, 0.48, 0, "#5C5852"),
    box(0.12, 0.12, 0.06, -0.12, 0, 0.22, "#FF8A2E"),
    wall(0.3, 0.2, 0.36, 0.25, 0, STONE),
    gable(0.36, 0.14, 0.44, 0.25, 0.2, 0, "#4F4A44"),
    cone(0.12, 0.1, 6, 0.28, 0, 0.33, "#7A5648"),
  ],
  smithy: () => [
    wall(0.42, 0.26, 0.42, -0.16, 0, STONE),
    gable(0.48, 0.2, 0.52, -0.16, 0.26, 0, "#4F4A44"),
    box(0.13, 0.62, 0.13, -0.28, -0.02, -0.12, DARK_STONE),
    ...[-0.17, 0.17].map((z) => box(0.03, 0.24, 0.03, 0.36, 0, z, DARK_TIMBER)),
    box(0.36, 0.025, 0.46, 0.21, 0.24, 0, "#5B4330"),
    box(0.02, 0.14, 0.16, 0.055, 0.02, 0, "#FF7A24"),
    tube(0.045, 0.05, 0.07, 6, 0.24, 0, 0.02, TIMBER),
    box(0.15, 0.05, 0.07, 0.24, 0.07, 0.02, "#3B3E44"),
  ],
  arcane_academy: () => [
    wall(0.6, 0.3, 0.44, 0.06, 0, "#CFC8DC"),
    gable(0.66, 0.2, 0.52, 0.06, 0.3, 0, "#4A3F7A"),
    tube(0.14, 0.17, 0.92, 8, -0.27, -0.1, 0, "#BDB4D0"),
    cone(0.2, 0.34, 8, -0.27, 0.82, 0, "#4A3F7A"),
    paint(new THREE.OctahedronGeometry(0.065).scale(1, 1.5, 1).translate(-0.27, 1.27, 0), "#B07CFF"),
    box(0.1, 0.16, 0.02, 0.1, 0, 0.225, "#6B4AA8"),
  ],
  // Walls show as a post here; WALL_ARMS reach out to whichever neighbours they join.
  palisade: () => [
    ...[-0.075, 0, 0.075].flatMap((x) => [tube(0.045, 0.05, 0.5, 6, x, -0.12, 0, x === 0 ? "#9A6C41" : TIMBER), cone(0.045, 0.09, 6, x, 0.38, 0, "#C79A5C")]),
  ],
  stone_wall: () => [
    box(0.26, 0.6, 0.26, 0, -0.12, 0, STONE),
    ...[-0.09, 0.09].flatMap((x) => [-0.09, 0.09].map((z) => box(0.08, 0.08, 0.08, x, 0.48, z, "#BDB8AD"))),
  ],
  gate: () => [
    ...[-0.38, 0.38].flatMap((x) => [
      box(0.24, 0.74, 0.3, x, -0.12, 0, STONE),
      ...[-0.07, 0.07].map((dx) => box(0.08, 0.08, 0.3, x + dx, 0.62, 0, "#BDB8AD")),
    ]),
    box(0.54, 0.14, 0.24, 0, 0.44, 0, DARK_STONE),
    ...[-0.13, 0.13].map((x) => box(0.25, 0.42, 0.05, x, 0, 0, TIMBER)),
    ...[0.1, 0.3].map((y) => box(0.52, 0.03, 0.07, 0, y, 0, "#3B3E44")),
  ],
  watchtower: () => [
    wall(0.4, 0.62, 0.4, 0, 0, STONE),
    box(0.44, 0.05, 0.44, 0, 0.6, 0, DARK_TIMBER),
    ...[-0.19, 0.19].flatMap((x) => [-0.19, 0.19].map((z) => box(0.035, 0.32, 0.035, x, 0.65, z, DARK_TIMBER))),
    ...[-0.2, 0.2].flatMap((v) => [box(0.42, 0.11, 0.03, 0, 0.65, v, TIMBER), box(0.03, 0.11, 0.42, v, 0.65, 0, TIMBER)]),
    cone(0.36, 0.28, 4, 0, 0.96, 0, TILE_ROOF),
    box(0.1, 0.18, 0.02, 0, 0, 0.205, DARK_TIMBER),
  ],
  barracks: () => [
    wall(0.8, 0.28, 0.34, 0, -0.16, STONE),
    gable(0.88, 0.2, 0.44, 0, 0.28, -0.16, "#8C2F2B"),
    box(0.12, 0.18, 0.02, 0, 0, 0.02, DARK_TIMBER),
    ...flag(-0.38, 0.4, -0.16, "#C8453B"),
    // Training yard: a weapon rack and two straw targets.
    box(0.3, 0.02, 0.03, -0.24, 0.16, 0.34, DARK_TIMBER),
    ...[-0.36, -0.24, -0.12].map((x) => box(0.015, 0.32, 0.015, x, 0, 0.34, "#C9CDD3")),
    ...[0.14, 0.36].flatMap((x) => [tube(0.06, 0.06, 0.18, 7, x, 0.05, 0.34, THATCH), box(0.02, 0.1, 0.02, x, -0.03, 0.34, DARK_TIMBER)]),
  ],
};

/** Half a wall section, from the middle of a tile to its +x edge, turned towards each neighbour it joins. */
export const WALL_ARMS: Record<string, () => THREE.BufferGeometry> = {
  palisade: () =>
    merge([0.15, 0.25, 0.35, 0.45].flatMap((x, i) => [
      tube(0.045, 0.05, 0.46, 6, x, -0.12, 0, i % 2 ? TIMBER : "#7C5531"),
      cone(0.045, 0.09, 6, x, 0.34, 0, "#C79A5C"),
    ]).concat(box(0.42, 0.03, 0.03, 0.29, 0.2, 0.05, DARK_TIMBER))),
  stone_wall: () =>
    merge([
      box(0.4, 0.5, 0.17, 0.3, -0.12, 0, STONE),
      ...[0.2, 0.4].map((x) => box(0.1, 0.08, 0.17, x, 0.38, 0, "#BDB8AD")),
    ]),
};

export const buildingGeometry = (type: string): THREE.BufferGeometry => merge(BUILDING_MODELS[type]());

/** Foundation, scaffold poles and a timber pile, shown while residents work. */
export const siteGeometry = (): THREE.BufferGeometry =>
  merge([
    box(0.84, 0.13, 0.66, 0, -0.1, 0, "#8E8474"),
    ...[-0.4, 0.4].flatMap((x) => [-0.31, 0.31].map((z) => box(0.028, 0.5, 0.028, x, 0, z, "#C79A5C"))),
    ...[-0.31, 0.31].flatMap((z) => [0.2, 0.42].map((y) => box(0.84, 0.022, 0.022, 0, y, z, "#B88A4C"))),
    box(0.3, 0.045, 0.045, 0.24, 0.03, 0.42, "#B08850"),
    box(0.3, 0.045, 0.045, 0.24, 0.03, 0.47, "#9C7440"),
    box(0.3, 0.045, 0.045, 0.24, 0.075, 0.445, "#C79A5C"),
  ]);
