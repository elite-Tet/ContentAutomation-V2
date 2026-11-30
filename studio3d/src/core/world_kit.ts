// Reusable 100% code-generated 3D World Builders for Channel 2 (zero Gemini background props!).
// Everything uses twoTone() + hand-painted Canvas2D textures from paint.ts + crisp world ink outlines.
import * as THREE from "three";
import { twoTone, untone, TONE, CHAR } from "./shade";
import { LIGHTS, LOOK, LightKey } from "./lights";
import { NOINK } from "./ink";
import { asphalt, sidewalk, brickFacade, plasterFacade, glassTower, roofTiles, rep } from "./paint";

const matCache = new Map<string, THREE.Material>();

export function twoToneMat(key: string, params: THREE.MeshLambertMaterialParameters, liftK = 1): THREE.MeshLambertMaterial {
  let m = matCache.get(key) as THREE.MeshLambertMaterial | undefined;
  if (!m) {
    m = twoTone(new THREE.MeshLambertMaterial(params), liftK);
    matCache.set(key, m);
  }
  return m;
}

/** Calibrated 5-stop gradient sky dome (NOINK layer) + HDR sun disc */
export function createSkyDome(): {
  mesh: THREE.Mesh;
  update: (light: LightKey, sunDir: THREE.Vector3, camPos: THREE.Vector3) => void;
} {
  const uniforms = {
    uC0: { value: new THREE.Color() },
    uC1: { value: new THREE.Color() },
    uC2: { value: new THREE.Color() },
    uC3: { value: new THREE.Color() },
    uC4: { value: new THREE.Color() },
    uSunDir: { value: new THREE.Vector3(0.4, 0.7, 0.5).normalize() },
    uSunCol: { value: new THREE.Color("#fff4d6") },
    uSunAmt: { value: 1.0 },
  };

  const mat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    fog: false,
    uniforms,
    vertexShader: /* glsl */ `
      varying vec3 vDir;
      void main() {
        vDir = normalize(position);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: /* glsl */ `
      uniform vec3 uC0, uC1, uC2, uC3, uC4;
      uniform vec3 uSunDir, uSunCol;
      uniform float uSunAmt;
      varying vec3 vDir;
      void main() {
        vec3 d = normalize(vDir);
        float el = degrees(asin(clamp(d.y, -1.0, 1.0)));
        vec3 col = uC0;
        col = mix(col, uC1, smoothstep(0.0, 4.0, el));
        col = mix(col, uC2, smoothstep(4.0, 11.0, el));
        col = mix(col, uC3, smoothstep(11.0, 22.0, el));
        col = mix(col, uC4, smoothstep(22.0, 44.0, el));
        float sd = max(dot(d, normalize(uSunDir)), 0.0);
        float disc = smoothstep(0.9965, 0.9985, sd) * uSunAmt;
        float halo = pow(sd, 36.0) * 0.35 * uSunAmt;
        col += uSunCol * (disc * 2.2 + halo);
        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });

  const mesh = new THREE.Mesh(new THREE.SphereGeometry(520, 32, 20), mat);
  mesh.layers.set(NOINK);
  mesh.frustumCulled = false;

  const update = (light: LightKey, sunDir: THREE.Vector3, camPos: THREE.Vector3) => {
    const lk = LOOK[light];
    const pr = LIGHTS[light];
    untone(lk.sky.c[0], uniforms.uC0.value);
    untone(lk.sky.c[1], uniforms.uC1.value);
    untone(lk.sky.c[2], uniforms.uC2.value);
    untone(lk.sky.c[3], uniforms.uC3.value);
    untone(lk.sky.c[4], uniforms.uC4.value);
    uniforms.uSunDir.value.copy(sunDir).normalize();
    untone(pr.sunDisc, uniforms.uSunCol.value);
    uniforms.uSunAmt.value = light === "golden" ? 1.35 : light === "day" ? 0.9 : 0.4;
    mesh.position.copy(camPos);
  };

  return { mesh, update };
}

/** Sync Three.js directional/hemi lights + TONE/CHAR shader uniforms + scene.fog to a LightPreset */
export function applyLightPreset(
  scene: THREE.Scene,
  sun: THREE.DirectionalLight,
  hemi: THREE.HemisphereLight,
  light: LightKey,
  camForward: THREE.Vector3,
  focusCenter: THREE.Vector3
): THREE.Vector3 {
  const pr = LIGHTS[light];
  const lk = LOOK[light];

  // Camera-relative sun direction
  const fwd = new THREE.Vector3(camForward.x, 0, camForward.z);
  if (fwd.lengthSq() < 1e-5) fwd.set(0, 0, -1);
  fwd.normalize();
  const right = new THREE.Vector3().crossVectors(fwd, THREE.Object3D.DEFAULT_UP).normalize();
  const az = THREE.MathUtils.degToRad(pr.az);
  const el = THREE.MathUtils.degToRad(pr.el);
  const sunDir = new THREE.Vector3()
    .addScaledVector(fwd, Math.cos(az) * Math.cos(el))
    .addScaledVector(right, Math.sin(az) * Math.cos(el))
    .addScaledVector(THREE.Object3D.DEFAULT_UP, Math.sin(el))
    .normalize();

  sun.position.copy(focusCenter).addScaledVector(sunDir, 65);
  sun.target.position.copy(focusCenter);
  sun.target.updateMatrixWorld();
  sun.color.set(pr.sunCol);
  sun.intensity = pr.sunI;
  sun.shadow.bias = pr.bias;
  sun.shadow.normalBias = pr.normalBias;

  hemi.color.set(pr.sky);
  hemi.groundColor.set(pr.ground);
  hemi.intensity = pr.hemiI;

  TONE.uLitCol.value.set(...pr.lit);
  TONE.uShadeCol.value.set(...pr.shade);
  TONE.uShadeLift.value.set(...pr.lift);
  TONE.uLambert.value = pr.lambert;
  TONE.uSideK.value = pr.sideK;
  TONE.uTerm.value = pr.term;
  TONE.uBounce.value.set(...lk.bounce);
  TONE.uSat.value = lk.sat;

  CHAR.uCharTint.value.set(...pr.charTint);
  CHAR.uCharShade.value = pr.charShade;
  CHAR.uGrad.value = pr.charGrad;
  CHAR.uBodyGrad.value = pr.bodyGrad;
  CHAR.uSideTint.value.set(...pr.sideTint);

  const fogColor = untone(pr.fog);
  if (!(scene.fog instanceof THREE.Fog)) {
    scene.fog = new THREE.Fog(fogColor, pr.fogNear, pr.fogFar);
  } else {
    scene.fog.color.copy(fogColor);
    scene.fog.near = pr.fogNear;
    scene.fog.far = pr.fogFar;
  }
  return sunDir;
}

/** Stylized fluffy cloud cluster on NOINK layer */
export function createClouds(count = 10): THREE.Group {
  const grp = new THREE.Group();
  const mat = new THREE.MeshBasicMaterial({ color: "#faf6ee", fog: false });
  for (let i = 0; i < count; i++) {
    const c = new THREE.Group();
    const puffs = 3 + (i % 3);
    for (let p = 0; p < puffs; p++) {
      const r = 3.2 + ((i * 7 + p * 3) % 4) * 0.9;
      const m = new THREE.Mesh(new THREE.SphereGeometry(r, 14, 10), mat);
      m.position.set((p - puffs / 2) * 3.1, ((p % 2) * 0.9), ((p % 3) - 1) * 1.1);
      m.scale.set(1.3, 0.72, 0.85);
      m.layers.set(NOINK);
      c.add(m);
    }
    const angle = (i / count) * Math.PI * 2;
    const dist = 65 + (i % 3) * 35;
    c.position.set(Math.cos(angle) * dist, 34 + (i % 4) * 6, Math.sin(angle) * dist - 30);
    grp.add(c);
  }
  return grp;
}

/** Procedural 3D London/City Street (recessed asphalt road + raised sidewalks + beveled kerbs + street lamps + buildings) */
export function buildCityStreet(opts?: { length?: number; roadWidth?: number }): {
  group: THREE.Group;
  cullables: THREE.Object3D[];
} {
  const length = opts?.length ?? 110;
  const roadW = opts?.roadWidth ?? 8.6;
  const sideW = 6.5;
  const group = new THREE.Group();
  const cullables: THREE.Object3D[] = [];

  // Asphalt road
  const roadMat = twoToneMat("asphalt_road", { map: rep(asphalt(), 2, length / 6) });
  const road = new THREE.Mesh(new THREE.BoxGeometry(roadW, 0.2, length), roadMat);
  road.position.set(0, -0.1, 0);
  road.receiveShadow = true;
  group.add(road);

  // Dashed center road markings
  const lineMat = twoToneMat("road_stripe", { color: "#f1e6c8" });
  for (let z = -length / 2 + 4; z < length / 2 - 4; z += 5.2) {
    const dash = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.02, 2.2), lineMat);
    dash.position.set(0, 0.01, z);
    group.add(dash);
  }

  // Raised sidewalks + stone kerbs on left (-X) and right (+X)
  const swMat = twoToneMat("sidewalk_pave", { map: rep(sidewalk(), 2, length / 5) });
  const kerbMat = twoToneMat("kerb_stone", { color: "#b6aea0" });
  for (const side of [-1, 1]) {
    const sw = new THREE.Mesh(new THREE.BoxGeometry(sideW, 0.24, length), swMat);
    sw.position.set(side * (roadW / 2 + sideW / 2), 0.12, 0);
    sw.receiveShadow = true;
    sw.castShadow = true;
    group.add(sw);

    const kerb = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.27, length), kerbMat);
    kerb.position.set(side * (roadW / 2 + 0.14), 0.135, 0);
    kerb.receiveShadow = true;
    kerb.castShadow = true;
    group.add(kerb);
  }

  // Victorian/London flanking buildings along both sidewalks
  const palettes = [
    { type: "brick", hex: "#b56951", roof: "#6d3b32" },
    { type: "plaster", hex: "#e0d3bc", roof: "#5b5552" },
    { type: "brick", hex: "#9d5a48", roof: "#4d3c36" },
    { type: "plaster", hex: "#d6c3a5", roof: "#6f4437" },
  ];

  const lampMat = twoToneMat("iron_lamp", { color: "#2b3038" });
  const bulbMat = new THREE.MeshBasicMaterial({ color: "#fff0c2" });

  let idx = 0;
  for (const side of [-1, 1]) {
    for (let z = -42; z <= 36; z += 11.5) {
      // Leave open plaza on right-rear for the hero Walkie-Talkie tower!
      if (side === 1 && z >= -34 && z <= -12) continue;

      const pal = palettes[idx++ % palettes.length];
      const w = 9.2;
      const d = 8.4;
      const h = 11.0 + (idx % 3) * 2.8;
      const bGrp = new THREE.Group();
      const bx = side * (roadW / 2 + sideW + d / 2 - 1.2);
      bGrp.position.set(bx, 0.24, z);

      const tex = pal.type === "brick" ? brickFacade(pal.hex, idx) : plasterFacade(pal.hex, idx);
      const bMat = twoToneMat(`bldg_${idx}`, { map: rep(tex, 1, Math.round(h / 7)) });
      const body = new THREE.Mesh(new THREE.BoxGeometry(d, h, w), bMat);
      body.position.y = h / 2;
      body.castShadow = true;
      body.receiveShadow = true;
      bGrp.add(body);

      // Cornice band
      const corn = new THREE.Mesh(new THREE.BoxGeometry(d + 0.5, 0.45, w + 0.5), kerbMat);
      corn.position.y = h + 0.15;
      corn.castShadow = true;
      bGrp.add(corn);

      // Sloped roof block
      const roofMat = twoToneMat(`roof_${pal.roof}`, { map: rep(roofTiles(pal.roof), 2, 2) });
      const roof = new THREE.Mesh(new THREE.BoxGeometry(d - 0.6, 1.6, w - 0.6), roofMat);
      roof.position.y = h + 1.1;
      roof.castShadow = true;
      bGrp.add(roof);

      group.add(bGrp);
      cullables.push(bGrp);
    }

    // Street lamps along the kerb
    for (let z = -30; z <= 28; z += 14) {
      const lx = side * (roadW / 2 + 0.75);
      const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.11, 4.4, 8), lampMat);
      pole.position.set(lx, 2.44, z);
      pole.castShadow = true;
      group.add(pole);

      const lantern = new THREE.Mesh(new THREE.SphereGeometry(0.24, 10, 8), bulbMat);
      lantern.position.set(lx, 4.72, z);
      group.add(lantern);
    }
  }

  return { group, cullables };
}

/** Procedural 3D Concave Glass Skyscraper ("The Walkie-Talkie" / 20 Fenchurch St) */
export function buildWalkieTalkieTower(pos: [number, number, number]): THREE.Group {
  const g = new THREE.Group();
  g.position.set(...pos);

  const height = 42;
  const baseW = 14;
  const topW = 20;
  const depth = 12;

  // Concrete podium
  const podMat = twoToneMat("tower_podium", { color: "#cfc9be" });
  const podium = new THREE.Mesh(new THREE.BoxGeometry(baseW + 2, 4.2, depth + 2), podMat);
  podium.position.y = 2.1;
  podium.castShadow = true;
  podium.receiveShadow = true;
  g.add(podium);

  // Rear flared steel/concrete core (shifted behind the concave glass curve so it never pokes through!)
  const coreGeo = new THREE.BoxGeometry(baseW, height, depth * 0.65, 1, 12, 1);
  const pAttr = coreGeo.attributes.position;
  for (let i = 0; i < pAttr.count; i++) {
    const y = pAttr.getY(i);
    const u = (y + height / 2) / height; // 0..1
    const flare = 1 + 0.36 * Math.pow(u, 1.35);
    pAttr.setX(i, pAttr.getX(i) * flare);
  }
  coreGeo.computeVertexNormals();
  const coreMat = twoToneMat("tower_core", { color: "#9ba8b5" });
  const core = new THREE.Mesh(coreGeo, coreMat);
  core.position.set(0, 4.0 + height / 2, -2.2);
  core.castShadow = true;
  core.receiveShadow = true;
  g.add(core);

  // Concave parabolic glass facade facing +Z (toward the street & parked car!)
  const segX = 20, segY = 24;
  const glassGeo = new THREE.PlaneGeometry(baseW, height, segX, segY);
  const gPos = glassGeo.attributes.position;
  for (let i = 0; i < gPos.count; i++) {
    const x = gPos.getX(i);
    const y = gPos.getY(i);
    const u = (y + height / 2) / height; // 0 bottom .. 1 top
    const flare = 1 + (topW / baseW - 1) * Math.pow(u, 1.25);
    const nx = x / (baseW / 2); // -1..1
    const ny = u * 2 - 1; // -1..1
    // Parabolic dish concavity (pulls center inward -Z so edges curve forward like a mirror!)
    const curveZ = -2.2 * (1 - nx * nx) - 1.15 * (1 - ny * ny);
    gPos.setXYZ(i, x * flare, y, curveZ);
  }
  glassGeo.computeVertexNormals();

  const gMat = twoToneMat("walkie_glass", {
    map: rep(glassTower("#7fc0e2"), 2, 4),
    side: THREE.DoubleSide,
  });
  const glass = new THREE.Mesh(glassGeo, gMat);
  glass.position.set(0, 4.0 + height / 2, 3.8);
  glass.castShadow = true;
  glass.receiveShadow = true;
  g.add(glass);

  // Horizontal steel architectural fins across the concave glass
  const finMat = twoToneMat("tower_fins", { color: "#3d4854" });
  for (let i = 1; i < 12; i++) {
    const u = i / 12;
    const fy = 4.0 + u * height;
    const fw = baseW * (1 + (topW / baseW - 1) * Math.pow(u, 1.25)) + 0.5;
    const fin = new THREE.Mesh(new THREE.BoxGeometry(fw, 0.24, 0.6), finMat);
    fin.position.set(0, fy, 3.1 - 0.8 * (1 - Math.pow(u * 2 - 1, 2)));
    g.add(fin);
  }

  // Iconic curved Sky Garden crown at the top
  const crown = new THREE.Mesh(new THREE.BoxGeometry(topW + 1.0, 2.2, depth + 0.6), finMat);
  crown.position.set(0, 4.0 + height + 1.0, -0.6);
  crown.castShadow = true;
  g.add(crown);

  return g;
}

/** Procedural 3D Stylized Parked Car (Jaguar-inspired dark sedan, parked cleanly along the kerb!) */
export function buildParkedCar(pos: [number, number, number], rotY = 0): {
  group: THREE.Group;
  setMelt: (amount: number, t: number) => void;
} {
  const g = new THREE.Group();
  g.position.set(...pos);
  g.rotation.y = rotY;

  const paintMat = twoToneMat("car_body_dark", { color: "#2c3d55" });
  const glassMat = twoToneMat("car_window", { color: "#6d98b8" });
  const tireMat = twoToneMat("car_tire", { color: "#22242a" });
  const rimMat = twoToneMat("car_rim", { color: "#d7dce2" });
  const headMat = new THREE.MeshBasicMaterial({ color: "#fff2c6" });
  const tailMat = new THREE.MeshBasicMaterial({ color: "#e64833" });

  // Lower chassis (length 4.5m along Z, width 1.9m along X)
  const body = new THREE.Mesh(new THREE.BoxGeometry(1.92, 0.68, 4.45), paintMat);
  body.position.set(0, 0.64, 0);
  body.castShadow = true;
  body.receiveShadow = true;
  g.add(body);

  // Cabin greenhouse
  const cabin = new THREE.Mesh(new THREE.BoxGeometry(1.66, 0.56, 2.15), glassMat);
  cabin.position.set(0, 1.22, -0.15);
  cabin.castShadow = true;
  g.add(cabin);

  // Roof cap
  const roof = new THREE.Mesh(new THREE.BoxGeometry(1.60, 0.10, 1.85), paintMat);
  roof.position.set(0, 1.52, -0.15);
  roof.castShadow = true;
  g.add(roof);

  // 4 Wheels
  const wheelGeo = new THREE.CylinderGeometry(0.36, 0.36, 0.26, 16);
  wheelGeo.rotateZ(Math.PI / 2);
  const rimGeo = new THREE.CylinderGeometry(0.20, 0.20, 0.28, 12);
  rimGeo.rotateZ(Math.PI / 2);
  for (const wx of [-0.94, 0.94]) {
    for (const wz of [-1.35, 1.35]) {
      const w = new THREE.Mesh(wheelGeo, tireMat);
      w.position.set(wx, 0.36, wz);
      w.castShadow = true;
      g.add(w);
      const r = new THREE.Mesh(rimGeo, rimMat);
      r.position.set(wx, 0.36, wz);
      g.add(r);
    }
  }

  // Headlights & Taillights
  for (const lx of [-0.66, 0.66]) {
    const hl = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.16, 0.08), headMat);
    hl.position.set(lx, 0.72, 2.23);
    g.add(hl);
    const tl = new THREE.Mesh(new THREE.BoxGeometry(0.38, 0.14, 0.08), tailMat);
    tl.position.set(lx, 0.76, -2.23);
    g.add(tl);
  }

  // Side mirror (the famous melted Jaguar mirror!)
  const mirror = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.16, 0.18), paintMat);
  mirror.position.set(-1.04, 1.04, 0.62);
  g.add(mirror);

  // Melted drip + glowing hot spot on hood/side + rising smoke puffs (NOINK layer)
  const hotMat = new THREE.MeshBasicMaterial({ color: "#ff7e29", transparent: true, opacity: 0 });
  const hotSpot = new THREE.Mesh(new THREE.SphereGeometry(0.55, 14, 10), hotMat);
  hotSpot.scale.set(1.2, 0.25, 1.6);
  hotSpot.position.set(-0.2, 1.02, 0.85);
  hotSpot.layers.set(NOINK);
  g.add(hotSpot);

  const smokeMat = new THREE.MeshBasicMaterial({ color: "#e8e4dc", transparent: true, opacity: 0 });
  const puffs: THREE.Mesh[] = [];
  for (let i = 0; i < 6; i++) {
    const p = new THREE.Mesh(new THREE.SphereGeometry(0.26 + i * 0.05, 10, 8), smokeMat);
    p.layers.set(NOINK);
    g.add(p);
    puffs.push(p);
  }

  const setMelt = (amount: number, t: number) => {
    const m = Math.max(0, Math.min(1, amount));
    // Droop & stretch the mirror downward as it melts!
    mirror.position.y = 1.04 - m * 0.28;
    mirror.scale.set(1 + m * 0.2, 1 + m * 1.4, 1);
    mirror.rotation.z = m * 0.45;

    hotMat.opacity = m * (0.55 + 0.18 * Math.sin(t * 9));
    smokeMat.opacity = m * 0.52;
    puffs.forEach((p, i) => {
      const cycle = ((t * 0.75 + i / puffs.length) % 1);
      p.visible = m > 0.05;
      p.position.set(
        -0.75 + Math.sin(t * 2 + i) * 0.22 * cycle,
        1.05 + cycle * 2.4,
        0.65 + Math.cos(t * 1.7 + i) * 0.18 * cycle
      );
      const sc = 0.5 + cycle * 1.3;
      p.scale.setScalar(sc);
    });
  };

  return { group: g, setMelt };
}

/** Focused parabolic sunbeam rays from tower to car (HDR emissive -> BloomEffect!) */
export function buildSunBeam(from: THREE.Vector3, to: THREE.Vector3): {
  group: THREE.Group;
  setIntensity: (v: number, t: number) => void;
} {
  const g = new THREE.Group();
  const dir = new THREE.Vector3().subVectors(to, from);
  const len = dir.length();
  const mid = new THREE.Vector3().addVectors(from, to).multiplyScalar(0.5);

  const outerMat = new THREE.MeshBasicMaterial({
    color: new THREE.Color(2.4, 1.65, 0.55), // HDR > 1.0 triggers bloom!
    transparent: true,
    opacity: 0,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const coreMat = new THREE.MeshBasicMaterial({
    color: new THREE.Color(3.2, 2.4, 1.1),
    transparent: true,
    opacity: 0,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });

  // Tapered cone from wide glass facade down to focused hotspot on the car!
  const outer = new THREE.Mesh(new THREE.CylinderGeometry(3.2, 0.55, len, 16, 1, true), outerMat);
  const core = new THREE.Mesh(new THREE.CylinderGeometry(1.1, 0.22, len, 12, 1, true), coreMat);
  outer.layers.set(NOINK);
  core.layers.set(NOINK);

  const beamHolder = new THREE.Group();
  beamHolder.position.copy(mid);
  beamHolder.quaternion.setFromUnitVectors(new THREE.Vector3(0, -1, 0), dir.clone().normalize());
  beamHolder.add(outer, core);
  g.add(beamHolder);

  const setIntensity = (v: number, t: number) => {
    const k = Math.max(0, Math.min(1, v));
    g.visible = k > 0.01;
    const pulse = 0.9 + 0.1 * Math.sin(t * 7);
    outerMat.opacity = k * 0.24 * pulse;
    coreMat.opacity = k * 0.42 * pulse;
  };

  return { group: g, setIntensity };
}

/** Sight-line culler: hides any background building blocking the ray from camera -> target */
const _ray = new THREE.Raycaster();
const _dir = new THREE.Vector3();
export function cullSightLine(
  camPos: THREE.Vector3,
  target: THREE.Vector3 | THREE.Vector3[],
  cullables: THREE.Object3D[]
) {
  for (const obj of cullables) obj.visible = true;
  // Every target (look point + each visible character's chest) gets its own ray, so a building/tree can never
  // stand between the camera and ANY character on screen.
  const targets = Array.isArray(target) ? target : [target];
  for (const tg of targets) {
    _dir.subVectors(tg, camPos);
    const dist = _dir.length();
    if (dist < 0.2) continue;
    _ray.set(camPos, _dir.normalize());
    _ray.far = Math.max(0.1, dist - 1.2);
    for (const obj of cullables) {
      if (!obj.visible) continue;
      const hits = _ray.intersectObject(obj, true);
      if (hits.length > 0) obj.visible = false;
    }
  }
}
