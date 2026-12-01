// Universal Declarative Three.js Episode Player for Channel 2!
// Plays ANY episode compiled to studio3d/public/ep/<slug>/scene.json:
// - 100% code-generated 3D worlds (street, park, study, lab, stage, cosmos) + custom 3D meshes
// - Gemini paper-cut characters on NOINK billboards with cardShade() scene lighting + contact shadows
// - InkPass -> LensBlur (DOF) -> BloomEffect -> Neutral ToneMap -> GradeEffect (day/golden/night)
// - Measured camera grammar + Safe-Zone Kinetic Captions (ON by default)
import React, { useEffect, useMemo, useState } from "react";
import * as THREE from "three";
import { AbsoluteFill, cancelRender, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import { EffectComposer } from "@react-three/postprocessing";
import { BlendFunction, BloomEffect, ToneMappingEffect, ToneMappingMode } from "postprocessing";

import { InkPass, noInkFallback } from "../core/ink";
import { LensBlur } from "../core/lensblur";
import { GradeEffect, GRADES, GRADE_STRENGTH, gradeFor } from "../core/grade";
import { LightKey } from "../core/lights";
import {
  applyLightPreset,
  buildCityStreet,
  buildParkedCar,
  buildSunBeam,
  buildWalkieTalkieTower,
  createClouds,
  createSkyDome,
  cullSightLine,
  twoToneMat,
} from "../core/world_kit";
import { brickFacade, cobble, grass, plasterFacade, rep, roofTiles } from "../core/paint";
import { CharacterSpec, loadImageTextures, PaperCharacter } from "../core/character";
import { Captions, WordTiming } from "../core/Captions";
import { clamp01, smootherstep, V3 } from "../core/camera";

export type MeshDef = {
  kind: "building" | "curved_tower" | "car" | "box" | "tree" | "lamp" | "sunbeam" | "sphere";
  pos: V3;
  size?: V3;
  rotY?: number;
  color?: string;
  to?: V3; // for sunbeam
  show?: [number, number];
  /** Only visible while a shot in this station (location) is on screen */
  station?: string;
};

export type ShotDef = {
  id: string;
  a: number; // start frame
  b: number; // end frame
  light: LightKey;
  cInf: number;
  camFrom: V3;
  camTo: V3;
  lookFrom: V3;
  lookTo: V3;
  fovFrom?: number;
  fovTo?: number;
  roll?: number;
  focusPos?: V3;
  kickAt?: number;
  /** Which location (station id) this shot is in */
  station?: string;
};

export type SceneManifest = {
  slug: string;
  width: number;
  height: number;
  fps: number;
  durationInFrames: number;
  captions?: boolean;
  set: SetKind;
  /** Several locations per video: each shot picks one by id (falls back to `set`) */
  stations?: { id: string; set: SetKind }[];
  flashAt?: number[];
  meshes: MeshDef[];
  cards: CharacterSpec[];
  shots: ShotDef[];
  words: WordTiming[];
  loop?: boolean;
};

const makeBloom = () => {
  const b = new BloomEffect({
    blendFunction: BlendFunction.ADD,
    intensity: 0.52,
    luminanceThreshold: 1.0,
    luminanceSmoothing: 0.2,
    mipmapBlur: true,
    levels: 6,
    radius: 0.6,
  });
  const mip = b.mipmapBlurPass;
  const setSize = mip.setSize.bind(mip);
  mip.setSize = (w: number, h: number) => setSize(Math.round((1920 * w) / Math.max(h, 1)), 1920);
  return b;
};

type SetKind = "street" | "park" | "study" | "lab" | "stage" | "cosmos" | "hills" | "forest" | "launchpad";

/** Rolling ridge line far behind a set (big low-poly mounds) */
function addRidges(group: THREE.Group, color: string, zBack = -70) {
  const mat = twoToneMat(`ridge_${color}`, { color });
  for (let i = 0; i < 7; i++) {
    const r = 14 + ((i * 37) % 9);
    const m = new THREE.Mesh(new THREE.SphereGeometry(r, 10, 6, 0, Math.PI * 2, 0, Math.PI / 2), mat);
    m.position.set(-60 + i * 20, -2, zBack - (i % 2) * 12);
    m.scale.set(1.6, 0.55, 1);
    group.add(m);
  }
}

/** Forest ridge: tall conifers + giant redwood trunks around a clearing, ferns and rocks, ridges behind. */
function buildForest(): { group: THREE.Group; cullables: THREE.Object3D[] } {
  const group = new THREE.Group();
  const cullables: THREE.Object3D[] = [];
  const ground = new THREE.Mesh(new THREE.BoxGeometry(160, 0.4, 160), twoToneMat("forest_floor", { map: rep(grass(), 18, 18), color: "#7fa36a" }));
  ground.position.y = -0.2;
  ground.receiveShadow = true;
  group.add(ground);
  const trail = new THREE.Mesh(new THREE.BoxGeometry(2.2, 0.05, 60), twoToneMat("forest_trail", { color: "#6f5038" }));
  trail.position.set(0.4, 0.025, -28);
  trail.receiveShadow = true;
  group.add(trail);
  const barkMat = twoToneMat("redwood_bark", { color: "#8a4a2f" });
  const needleA = twoToneMat("conifer_a", { color: "#2f6b45" });
  const needleB = twoToneMat("conifer_b", { color: "#3f7d4f" });
  // deterministic pseudo-random scatter (stills and video frames must match)
  let seed = 7;
  const rnd = () => ((seed = (seed * 9301 + 49297) % 233280) / 233280);
  for (let i = 0; i < 70; i++) {
    const x = (rnd() - 0.5) * 90;
    const z = -6 - rnd() * 70;
    if (Math.abs(x) < 4.2 && z > -14) continue; // keep the clearing + camera corridor open
    const h = 12 + rnd() * 12; // 12-24 m conifers tower over the 1.7 m narrator
    const tg = new THREE.Group();
    tg.position.set(x, 0, z);
    const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.35, 0.7, h * 0.5, 8), barkMat);
    trunk.position.y = h * 0.25;
    trunk.castShadow = true;
    tg.add(trunk);
    for (let k = 0; k < 4; k++) {
      const cone = new THREE.Mesh(new THREE.ConeGeometry(h * (0.2 - k * 0.035), h * 0.32, 9), k % 2 ? needleA : needleB);
      cone.position.y = h * (0.42 + k * 0.17);
      cone.castShadow = true;
      tg.add(cone);
    }
    group.add(tg);
    cullables.push(tg);
  }
  // side rows close to the clearing (frame the shot, giant red trunks)
  for (const side of [-1, 1]) {
    for (let z = -2; z >= -26; z -= 6) {
      const tg = new THREE.Group();
      tg.position.set(side * (5.2 + ((z * -3) % 4) * 0.6), 0, z);
      const r = 0.9 + ((z * -7) % 3) * 0.25;
      const trunk = new THREE.Mesh(new THREE.CylinderGeometry(r * 0.8, r * 1.25, 30, 10), barkMat);
      trunk.position.y = 15;
      trunk.castShadow = true;
      tg.add(trunk);
      group.add(tg);
      cullables.push(tg);
    }
  }
  const fernMat = twoToneMat("fern", { color: "#4f8f4a" });
  const rockMat = twoToneMat("rock", { color: "#8d8a83" });
  for (let i = 0; i < 26; i++) {
    const x = (rnd() - 0.5) * 16;
    const z = -1 - rnd() * 14;
    if (Math.abs(x) < 2.2 && z > -5) continue;
    const isRock = i % 3 === 0;
    const m = new THREE.Mesh(isRock ? new THREE.DodecahedronGeometry(0.35 + rnd() * 0.4, 0) : new THREE.ConeGeometry(0.45, 0.7, 6), isRock ? rockMat : fernMat);
    m.position.set(x, isRock ? 0.15 : 0.35, z);
    m.castShadow = true;
    group.add(m);
  }
  addRidges(group, "#5c7f6a", -85);
  return { group, cullables };
}

/** Rocket launch pad: concrete pad with hazard stripes, red gantry, fuel tanks, fences, desert + mesas. */
function buildLaunchpad(): { group: THREE.Group; cullables: THREE.Object3D[] } {
  const group = new THREE.Group();
  const cullables: THREE.Object3D[] = [];
  const desert = new THREE.Mesh(new THREE.BoxGeometry(220, 0.4, 220), twoToneMat("desert", { color: "#d9b98a" }));
  desert.position.y = -0.21;
  desert.receiveShadow = true;
  group.add(desert);
  const pad = new THREE.Mesh(new THREE.BoxGeometry(26, 0.12, 26), twoToneMat("pad_concrete", { color: "#b9b6ae" }));
  pad.position.set(0, 0.06, -4);
  pad.receiveShadow = true;
  group.add(pad);
  const stripeY = twoToneMat("stripe_y", { color: "#e8b323" });
  const stripeK = twoToneMat("stripe_k", { color: "#2a2a30" });
  for (let i = 0; i < 20; i++) {
    const st = new THREE.Mesh(new THREE.BoxGeometry(1.2, 0.02, 0.5), i % 2 ? stripeY : stripeK);
    st.position.set(-12 + i * 1.25, 0.13, 8.6);
    group.add(st);
  }
  // red lattice gantry tower (behind the rocket position)
  const red = twoToneMat("gantry_red", { color: "#c4412f" });
  const gantry = new THREE.Group();
  gantry.position.set(4.8, 0, -5.5);
  const H = 26;
  for (const [gx, gz] of [[-1.1, -1.1], [1.1, -1.1], [-1.1, 1.1], [1.1, 1.1]]) {
    const leg = new THREE.Mesh(new THREE.BoxGeometry(0.3, H, 0.3), red);
    leg.position.set(gx, H / 2, gz);
    leg.castShadow = true;
    gantry.add(leg);
  }
  for (let y = 2; y < H; y += 2.6) {
    for (const rot of [0, Math.PI / 2]) {
      const beam = new THREE.Mesh(new THREE.BoxGeometry(2.5, 0.18, 0.18), red);
      beam.position.set(0, y, 0);
      beam.rotation.y = rot;
      gantry.add(beam);
    }
  }
  const arm = new THREE.Mesh(new THREE.BoxGeometry(4.2, 0.5, 0.6), red);
  arm.position.set(-2.6, H * 0.72, 0);
  gantry.add(arm);
  group.add(gantry);
  cullables.push(gantry);
  // white fuel tanks + pipes
  const white = twoToneMat("tank_white", { color: "#eeeae2" });
  for (const [tx, tz, r] of [[-9, -12, 2.2], [-4.5, -14, 1.6], [9.5, -13, 2.0]]) {
    const tank = new THREE.Mesh(new THREE.SphereGeometry(r, 18, 12), white);
    tank.position.set(tx, r + 0.6, tz);
    tank.castShadow = true;
    const leg = new THREE.Mesh(new THREE.CylinderGeometry(r * 0.35, r * 0.45, 0.8, 10), red);
    leg.position.set(tx, 0.4, tz);
    group.add(tank, leg);
    cullables.push(tank);
  }
  // perimeter fence posts
  const post = twoToneMat("fence_post", { color: "#6e6e74" });
  for (let x = -14; x <= 14; x += 2) {
    const p = new THREE.Mesh(new THREE.BoxGeometry(0.08, 1.4, 0.08), post);
    p.position.set(x, 0.7, -17.5);
    group.add(p);
  }
  // mesas on the horizon
  const mesaMat = twoToneMat("mesa", { color: "#c07a4f" });
  for (let i = 0; i < 6; i++) {
    const w = 10 + ((i * 13) % 8);
    const m = new THREE.Mesh(new THREE.CylinderGeometry(w * 0.8, w, 6 + (i % 3) * 3, 7), mesaMat);
    m.position.set(-70 + i * 28, 3, -95 - (i % 2) * 15);
    group.add(m);
  }
  return { group, cullables };
}

function buildFallbackSet(setKind: SetKind): { group: THREE.Group; cullables: THREE.Object3D[] } {
  if (setKind === "forest") return buildForest();
  if (setKind === "launchpad") return buildLaunchpad();
  if (setKind === "street") {
    return buildCityStreet({ length: 120, roadWidth: 8.6 });
  }
  const group = new THREE.Group();
  const cullables: THREE.Object3D[] = [];

  if (setKind === "park" || setKind === "hills") {
    const gMat = twoToneMat("park_grass", { map: rep(grass(), 14, 14) });
    const ground = new THREE.Mesh(new THREE.BoxGeometry(120, 0.4, 120), gMat);
    ground.position.y = -0.2;
    ground.receiveShadow = true;
    group.add(ground);

    const pMat = twoToneMat("park_path", { map: rep(cobble(), 2, 20) });
    const path = new THREE.Mesh(new THREE.BoxGeometry(5.2, 0.08, 100), pMat);
    path.position.y = 0.04;
    path.receiveShadow = true;
    group.add(path);

    // Stylized 3D trees flanking the path (true 6.5m-9.0m scale so trees tower over a 1.7m character!)
    const trunkMat = twoToneMat("tree_trunk", { color: "#7d553a" });
    const leafMat = twoToneMat("tree_leaf", { color: "#5ea649" });
    const leafMatDark = twoToneMat("tree_leaf_dark", { color: "#4a8a3d" });
    for (const side of [-1, 1]) {
      for (let z = -34; z <= 28; z += 11) {
        const treeH = 6.8 + (Math.abs(z * 7) % 3) * 1.1; // 6.8m..9.0m tall!
        const tg = new THREE.Group();
        tg.position.set(side * (6.4 + Math.abs(z % 3) * 1.4), 0, z);
        const trunkH = treeH * 0.44;
        const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.26, 0.42, trunkH, 8), trunkMat);
        trunk.position.y = trunkH * 0.5;
        trunk.castShadow = true;
        const crownLow = new THREE.Mesh(new THREE.DodecahedronGeometry(treeH * 0.34, 1), leafMatDark);
        crownLow.position.y = treeH * 0.58;
        crownLow.scale.set(1.12, 0.85, 1.12);
        crownLow.castShadow = true;
        const crownTop = new THREE.Mesh(new THREE.DodecahedronGeometry(treeH * 0.27, 1), leafMat);
        crownTop.position.set(side * 0.15, treeH * 0.82, 0);
        crownTop.castShadow = true;
        tg.add(trunk, crownLow, crownTop);
        group.add(tg);
        cullables.push(tg);
      }
    }
    return { group, cullables };
  }

  if (setKind === "cosmos") {
    const floorMat = twoToneMat("cosmos_stage", { color: "#1c2440" });
    const disc = new THREE.Mesh(new THREE.CylinderGeometry(18, 18, 0.4, 32), floorMat);
    disc.position.y = -0.2;
    disc.receiveShadow = true;
    group.add(disc);
    return { group, cullables };
  }

  // study / lab / stage miniature diorama room
  const isLab = setKind === "lab";
  const floorMat = twoToneMat(`floor_${setKind}`, { color: isLab ? "#cfd6df" : "#a87e54" });
  const floor = new THREE.Mesh(new THREE.BoxGeometry(36, 0.4, 36), floorMat);
  floor.position.y = -0.2;
  floor.receiveShadow = true;
  group.add(floor);

  const wallMat = twoToneMat(`wall_${setKind}`, {
    map: rep(plasterFacade(isLab ? "#dde5ee" : "#e3d6be", 3), 3, 2),
  });
  const backWall = new THREE.Mesh(new THREE.BoxGeometry(36, 14, 0.6), wallMat);
  backWall.position.set(0, 7, -11);
  backWall.receiveShadow = true;
  group.add(backWall);

  // Desk / table prop in midground
  const deskMat = twoToneMat("diorama_desk", { color: isLab ? "#7f8d9c" : "#7c5236" });
  const desk = new THREE.Mesh(new THREE.BoxGeometry(5.4, 0.22, 2.2), deskMat);
  desk.position.set(0, 1.05, -2.8);
  desk.castShadow = true;
  desk.receiveShadow = true;
  group.add(desk);

  return { group, cullables };
}

function buildCustomMesh(def: MeshDef, idx: number): { obj: THREE.Object3D; update?: (t: number) => void } {
  const [x, y, z] = def.pos;
  const [sx, sy, sz] = def.size ?? [4, 6, 4];

  if (def.kind === "curved_tower") {
    const t = buildWalkieTalkieTower(def.pos);
    if (def.rotY) t.rotation.y = def.rotY;
    return { obj: t };
  }
  if (def.kind === "car") {
    const c = buildParkedCar(def.pos, def.rotY ?? 0);
    return { obj: c.group };
  }
  if (def.kind === "sunbeam") {
    const to = def.to ? new THREE.Vector3(...def.to) : new THREE.Vector3(0, 1, 0);
    const b = buildSunBeam(new THREE.Vector3(...def.pos), to);
    return {
      obj: b.group,
      update: (t: number) => {
        const vis = !def.show || (t >= def.show[0] && t <= def.show[1]);
        b.setIntensity(vis ? 0.9 : 0, t);
      },
    };
  }
  if (def.kind === "tree") {
    // Enforce realistic tree height (>= 5.5m unless tiny potted indoor plant explicitly < 2.0m)
    const treeH = sy >= 2.0 ? Math.max(5.8, sy) : sy;
    const crownR = Math.max(sx * 0.52, treeH * 0.28);
    const tg = new THREE.Group();
    tg.position.set(x, y, z);
    const trunkH = treeH * 0.44;
    const trunk = new THREE.Mesh(
      new THREE.CylinderGeometry(Math.max(0.18, crownR * 0.12), Math.max(0.26, crownR * 0.18), trunkH, 8),
      twoToneMat("c_trunk", { color: "#7a5236" })
    );
    trunk.position.y = trunkH * 0.5;
    trunk.castShadow = true;
    const crownLow = new THREE.Mesh(
      new THREE.DodecahedronGeometry(crownR, 1),
      twoToneMat(`c_leaf_${idx}`, { color: def.color ?? "#5da649" })
    );
    crownLow.position.y = treeH * 0.58;
    crownLow.scale.set(1.1, 0.88, 1.1);
    crownLow.castShadow = true;
    const crownTop = new THREE.Mesh(
      new THREE.DodecahedronGeometry(crownR * 0.78, 1),
      twoToneMat(`c_leaf_top_${idx}`, { color: def.color ?? "#5da649" })
    );
    crownTop.position.y = treeH * 0.82;
    crownTop.castShadow = true;
    tg.add(trunk, crownLow, crownTop);
    return { obj: tg };
  }
  if (def.kind === "sphere") {
    const m = new THREE.Mesh(
      new THREE.SphereGeometry(sx * 0.5, 24, 18),
      twoToneMat(`c_sph_${idx}`, { color: def.color ?? "#5c9bd6" })
    );
    m.position.set(x, y + sx * 0.5, z);
    m.castShadow = true;
    m.receiveShadow = true;
    return { obj: m };
  }
  if (def.kind === "building") {
    const bg = new THREE.Group();
    bg.position.set(x, y, z);
    if (def.rotY) bg.rotation.y = def.rotY;
    const bMat = twoToneMat(`cb_${idx}`, {
      map: rep(brickFacade(def.color ?? "#b86b52", idx + 10), 1, Math.max(1, Math.round(sy / 6))),
    });
    const body = new THREE.Mesh(new THREE.BoxGeometry(sx, sy, sz), bMat);
    body.position.y = sy * 0.5;
    body.castShadow = true;
    body.receiveShadow = true;
    const roof = new THREE.Mesh(
      new THREE.BoxGeometry(sx + 0.3, 1.0, sz + 0.3),
      twoToneMat(`cr_${idx}`, { map: rep(roofTiles("#6b3b30"), 2, 2) })
    );
    roof.position.y = sy + 0.5;
    bg.add(body, roof);
    return { obj: bg };
  }

  // Default stylized 3D box
  const box = new THREE.Mesh(
    new THREE.BoxGeometry(sx, sy, sz),
    twoToneMat(`c_box_${idx}`, { color: def.color ?? "#d4b483" })
  );
  box.position.set(x, y + sy * 0.5, z);
  if (def.rotY) box.rotation.y = def.rotY;
  box.castShadow = true;
  box.receiveShadow = true;
  return { obj: box };
}

type LoadedCardAssets = {
  images: THREE.Texture[];
  spriteSets: Record<string, THREE.Texture[]>;
};

/** Mask mode (visibility QA): characters = white silhouettes, everything else = black occluders (depth kept),
 *  non-occluding glow/transparent FX write no colour. Rendered by engine/three_runner.verify_render_visibility. */
const MASK_BLACK = new THREE.MeshBasicMaterial({ color: 0x000000, fog: false, side: THREE.DoubleSide });
const MASK_NONE = new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false, fog: false });
function applyMaskMode(root: THREE.Object3D, characters: PaperCharacter[]) {
  const charObjs = new Set<THREE.Object3D>();
  for (const ch of characters) ch.group.traverse((o) => charObjs.add(o));
  root.traverse((o) => {
    if (charObjs.has(o)) return;
    const m = o as THREE.Mesh;
    if (!(m.isMesh || (o as THREE.Points).isPoints || (o as THREE.Line).isLine || (o as THREE.Sprite).isSprite)) return;
    const mats = (Array.isArray(m.material) ? m.material : [m.material]) as THREE.Material[];
    const fx =
      !m.isMesh ||
      mats.some((x) => !x || x.depthWrite === false || x.blending === THREE.AdditiveBlending || (x.transparent && x.opacity < 0.6));
    m.material = fx ? MASK_NONE : MASK_BLACK;
  });
  // Props are cards too, but they must count as (black) occluders, never as "character visible"
  for (const ch of characters) ch.enableMask(ch.spec.isChar !== false);
}

const SceneRunner: React.FC<{ manifest: SceneManifest; cardTexMap: Map<string, LoadedCardAssets>; mask?: boolean }> = ({
  manifest,
  cardTexMap,
  mask = false,
}) => {
  const frame = useCurrentFrame();
  const { fps, height } = useVideoConfig();
  const { camera, scene } = useThree();
  const t = frame / fps;

  const world = useMemo(() => {
    const root = new THREE.Group();

    const sun = new THREE.DirectionalLight("#fff3e0", 2.8);
    sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048);
    sun.shadow.camera.near = 2;
    sun.shadow.camera.far = 160;
    const d = 36;
    sun.shadow.camera.left = -d;
    sun.shadow.camera.right = d;
    sun.shadow.camera.top = d;
    sun.shadow.camera.bottom = -d;
    root.add(sun, sun.target);

    const hemi = new THREE.HemisphereLight("#dcecff", "#b49a78", 0.55);
    root.add(hemi);

    const sky = createSkyDome();
    root.add(sky.mesh);

    const clouds = createClouds(manifest.set === "cosmos" || manifest.set === "study" || manifest.set === "lab" ? 0 : 10);
    root.add(clouds);

    // One set per location; the active shot's station decides which one is visible
    const stationDefs = manifest.stations?.length ? manifest.stations : [{ id: "_main", set: manifest.set }];
    const stationSets = new Map<string, { group: THREE.Group; cullables: THREE.Object3D[] }>();
    for (const st of stationDefs) {
      const built = buildFallbackSet(st.set);
      root.add(built.group);
      stationSets.set(st.id, built);
    }
    const firstStation = stationDefs[0].id;
    const baseSet = stationSets.get(firstStation)!;

    const dynUpdates: ((t: number) => void)[] = [];
    // Custom world.yaml meshes join the sight-line culler (except glow beams / tiny props) so they can never hide a character
    const stationMeshes: { obj: THREE.Object3D; station?: string; cull: boolean }[] = [];
    for (let i = 0; i < (manifest.meshes ?? []).length; i++) {
      const def = manifest.meshes[i];
      const m = buildCustomMesh(def, i);
      root.add(m.obj);
      if (m.update) dynUpdates.push(m.update);
      stationMeshes.push({ obj: m.obj, station: def.station, cull: def.kind !== "sunbeam" && Math.max(...(def.size ?? [4, 6, 4])) >= 1.2 });
    }
    const cullables = [...baseSet.cullables, ...stationMeshes.filter((m) => m.cull).map((m) => m.obj)];

    const characters: PaperCharacter[] = [];
    for (const cSpec of manifest.cards ?? []) {
      const assets = cardTexMap.get(cSpec.id);
      if (assets && assets.images.length > 0) {
        const pc = new PaperCharacter(cSpec, assets.images, assets.spriteSets);
        root.add(pc.group);
        characters.push(pc);
      }
    }

    if (mask) {
      clouds.visible = false;
      applyMaskMode(root, characters);
    }

    return { root, sun, hemi, sky, clouds, baseSet, cullables, dynUpdates, characters, stationSets, stationMeshes, firstStation };
  }, [manifest, cardTexMap, mask]);

  const fx = useMemo(
    () => ({
      ink: new InkPass(scene, camera as THREE.PerspectiveCamera),
      lens: new LensBlur({ maxCoC: 24, nearScale: 1.2 }),
      bloom: makeBloom(),
      tone: new ToneMappingEffect({ mode: ToneMappingMode.NEUTRAL }),
      grade: new GradeEffect(GRADES.day, GRADE_STRENGTH.day),
    }),
    [camera, scene]
  );
  useEffect(() => () => fx.ink.dispose(), [fx]);

  const shot =
    manifest.shots.find((s) => frame >= s.a && frame < s.b) ?? manifest.shots[manifest.shots.length - 1];
  // On a looping video the final shot must REACH its end camera on its last frame (= frame 0's camera).
  const isLastLoopShot = !!manifest.loop && shot === manifest.shots[manifest.shots.length - 1];
  const span = Math.max(1, shot.b - shot.a - (isLastLoopShot ? 1 : 0));
  const u = smootherstep(clamp01((frame - shot.a) / span));

  const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
  const pos = new THREE.Vector3(
    lerp(shot.camFrom[0], shot.camTo[0], u),
    lerp(shot.camFrom[1], shot.camTo[1], u),
    lerp(shot.camFrom[2], shot.camTo[2], u)
  );
  const look = new THREE.Vector3(
    lerp(shot.lookFrom[0], shot.lookTo[0], u),
    lerp(shot.lookFrom[1], shot.lookTo[1], u),
    lerp(shot.lookFrom[2], shot.lookTo[2], u)
  );

  // Ensure zero dead static holds: if camFrom ≈ camTo, add gentle 0.18%/f push-in!
  if (!isLastLoopShot && pos.distanceTo(new THREE.Vector3(...shot.camTo)) < 0.05 && shot.camFrom[0] === shot.camTo[0] && shot.camFrom[2] === shot.camTo[2]) {
    pos.lerp(look, Math.min(0.12, (frame - shot.a) * 0.0018));
  }

  // Optional 7-frame impact kick
  let rollDeg = shot.roll ?? 0;
  if (typeof shot.kickAt === "number") {
    const dt = frame - shot.kickAt;
    if (dt >= 0 && dt < 7) {
      const sign = dt % 2 === 0 ? 1 : -1;
      const decay = 1 - dt / 7;
      pos.x += sign * 0.16 * decay;
      pos.y += sign * 0.1 * decay;
      rollDeg += sign * 2.0 * decay;
    }
  }

  const cam = camera as THREE.PerspectiveCamera;
  cam.position.copy(pos);
  cam.fov = lerp(shot.fovFrom ?? 40, shot.fovTo ?? shot.fovFrom ?? 40, u);
  cam.updateProjectionMatrix();
  cam.lookAt(look);
  if (Math.abs(rollDeg) > 1e-3) cam.rotateZ(THREE.MathUtils.degToRad(rollDeg));

  // Location switch: show only the active station's set + its custom meshes
  const activeStation = shot.station && world.stationSets.has(shot.station) ? shot.station : world.firstStation;
  for (const [id, st] of world.stationSets) st.group.visible = id === activeStation;
  const activeCullables: THREE.Object3D[] = [...world.stationSets.get(activeStation)!.cullables];
  for (const m of world.stationMeshes) {
    const on = !m.station || m.station === activeStation;
    m.obj.visible = on;
    if (on && m.cull) activeCullables.push(m.obj);
  }

  for (const ch of world.characters) ch.update(t, cam.position, height);
  // World matrices are stale on the very first rendered frame (e.g. every storyboard still) — refresh them so
  // the sight-line raycast tests real positions instead of culling every building sitting at the origin.
  world.root.updateMatrixWorld(true);
  const sightTargets: THREE.Vector3[] = [look];
  for (const ch of world.characters) if (ch.group.visible && ch.spec.isChar !== false) sightTargets.push(ch.chestPoint());
  cullSightLine(cam.position, sightTargets, activeCullables);

  const camFwd = new THREE.Vector3();
  cam.getWorldDirection(camFwd);
  const sunDir = applyLightPreset(scene, world.sun, world.hemi, shot.light, camFwd, look);
  world.sky.update(shot.light, sunDir, cam.position);
  world.clouds.position.x = Math.sin(t * 0.08) * 3.5;

  for (const upd of world.dynUpdates) upd(t);
  noInkFallback(world.root);
  if (mask) {
    scene.fog = null;
    scene.background = new THREE.Color(0x000000);
    return <primitive object={world.root} dispose={null} />;
  }

  const focusTarget = shot.focusPos ? new THREE.Vector3(...shot.focusPos) : look.clone();
  fx.lens.focus = Math.max(0.5, focusTarget.sub(cam.position).dot(camFwd));
  fx.lens.cInf = shot.cInf ?? 0;
  gradeFor(fx.grade, shot.light);

  return (
    <>
      <primitive object={world.root} dispose={null} />
      <EffectComposer multisampling={4}>
        <primitive object={fx.ink} dispose={null} />
        <primitive object={fx.lens.pre} dispose={null} />
        <primitive object={fx.lens.main} dispose={null} />
        <primitive object={fx.bloom} dispose={null} />
        <primitive object={fx.tone} dispose={null} />
        <primitive object={fx.grade} dispose={null} />
      </EffectComposer>
    </>
  );
};

export const DeclarativeEpisode: React.FC<{ slug: string; mask?: boolean }> = ({ slug, mask = false }) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const [data, setData] = useState<{ manifest: SceneManifest; texMap: Map<string, LoadedCardAssets> } | null>(null);
  const [handle] = useState(() => delayRender(`load-episode-${slug}`));

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const res = await fetch(staticFile(`ep/${slug}/scene.json`));
        if (!res.ok) throw new Error(`scene.json HTTP ${res.status} for ${slug}`);
        const manifest = (await res.json()) as SceneManifest;
        const texMap = new Map<string, LoadedCardAssets>();
        for (const card of manifest.cards ?? []) {
          const images = card.images && card.images.length > 0 ? await loadImageTextures(card.images) : [];
          const spriteSets: Record<string, THREE.Texture[]> = {};
          if (card.spriteSets) {
            for (const [setKey, paths] of Object.entries(card.spriteSets)) {
              if (paths && paths.length > 0) {
                spriteSets[setKey] = await loadImageTextures(paths);
              }
            }
          }
          const primary = images.length > 0 ? images : Object.values(spriteSets)[0] ?? [];
          if (primary.length === 0) {
            throw new Error(`Card '${card.id}' has zero loadable textures!`);
          }
          texMap.set(card.id, { images: primary, spriteSets });
        }
        if (!cancelled) {
          setData({ manifest, texMap });
          continueRender(handle);
        }
      } catch (e) {
        console.error("Failed loading declarative episode:", e);
        cancelRender(e instanceof Error ? e : new Error(String(e)));
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [slug, handle]);

  if (!data) return null;

  let flash = 0;
  for (const fa of data.manifest.flashAt ?? []) {
    if (frame >= fa && frame < fa + 4) {
      flash = Math.max(flash, [1, 0.72, 0.42, 0.18][frame - fa]);
    }
  }

  if (mask) {
    return (
      <AbsoluteFill style={{ background: "#000000" }}>
        <ThreeCanvas width={width} height={height} gl={{ antialias: false }} camera={{ fov: 40, near: 0.2, far: 900 }}>
          <SceneRunner manifest={data.manifest} cardTexMap={data.texMap} mask />
        </ThreeCanvas>
      </AbsoluteFill>
    );
  }

  return (
    <AbsoluteFill style={{ background: "#b8d0ec" }}>
      <ThreeCanvas
        width={width}
        height={height}
        shadows
        gl={{
          antialias: false,
          stencil: false,
          powerPreference: "high-performance",
          toneMappingExposure: 1.0,
        }}
        camera={{ fov: 40, near: 0.2, far: 900 }}
      >
        <SceneRunner manifest={data.manifest} cardTexMap={data.texMap} />
      </ThreeCanvas>
      {flash > 0 && <AbsoluteFill style={{ background: "#ffffff", opacity: flash }} />}
      <Captions words={data.manifest.words ?? []} enabled={data.manifest.captions !== false} />
    </AbsoluteFill>
  );
};
