// Channel 2 Showcase Episode: "The Skyscraper That Melted a Car" (20 Fenchurch Street — Walkie-Talkie)
// 100% Code-Generated 3D Three.js World (painted textures, world ink, two-tone lighting, thin-lens DOF, HDR sunbeam)
// + Gemini Paper-Cut Characters (NOINK billboards with cardShade() scene lighting + ground contact blobs)
// + Safe-Zone Kinetic Captions (ON by default)
import React, { useEffect, useMemo, useState } from "react";
import * as THREE from "three";
import { AbsoluteFill, continueRender, delayRender, getInputProps, useCurrentFrame, useVideoConfig } from "remotion";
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
} from "../core/world_kit";
import { loadImageTextures, PaperCharacter } from "../core/character";
import { CamKey, evalCamera } from "../core/camera";
import { Captions, WordTiming } from "../core/Captions";

export const WALKIE_FPS = 30;
export const WALKIE_FRAMES = 540; // 18s showcase proof-of-concept (6 full cinematic shots!)

const WORDS: WordTiming[] = [
  { word: "In", start: 0.1, end: 0.25 },
  { word: "2013,", start: 0.25, end: 0.6 },
  { word: "a", start: 0.6, end: 0.72 },
  { word: "London", start: 0.72, end: 1.08 },
  { word: "skyscraper", start: 1.08, end: 1.65 },
  { word: "literally", start: 1.65, end: 2.08 },
  { word: "melted", start: 2.08, end: 2.52 },
  { word: "a", start: 2.52, end: 2.62 },
  { word: "Jaguar.", start: 2.62, end: 3.05 },

  { word: "The", start: 3.2, end: 3.35 },
  { word: "owner", start: 3.35, end: 3.68 },
  { word: "parked", start: 3.68, end: 4.05 },
  { word: "right", start: 4.05, end: 4.35 },
  { word: "along", start: 4.35, end: 4.65 },
  { word: "the", start: 4.65, end: 4.8 },
  { word: "kerb", start: 4.8, end: 5.2 },
  { word: "for", start: 5.2, end: 5.4 },
  { word: "two", start: 5.4, end: 5.65 },
  { word: "hours.", start: 5.65, end: 6.0 },

  { word: "You", start: 6.15, end: 6.35 },
  { word: "see,", start: 6.35, end: 6.7 },
  { word: "its", start: 6.7, end: 6.9 },
  { word: "curved", start: 6.9, end: 7.3 },
  { word: "glass", start: 7.3, end: 7.65 },
  { word: "wall", start: 7.65, end: 7.98 },
  { word: "acted", start: 7.98, end: 8.35 },
  { word: "like", start: 8.35, end: 8.55 },
  { word: "a", start: 8.55, end: 8.65 },
  { word: "giant", start: 8.65, end: 8.98 },
  { word: "mirror.", start: 8.98, end: 9.25 },

  { word: "Focusing", start: 9.4, end: 9.9 },
  { word: "sunlight", start: 9.9, end: 10.4 },
  { word: "to", start: 10.4, end: 10.55 },
  { word: "ninety", start: 10.55, end: 11.0 },
  { word: "degrees", start: 11.0, end: 11.5 },
  { word: "Celsius!", start: 11.5, end: 12.1 },

  { word: "Hot", start: 12.25, end: 12.55 },
  { word: "enough", start: 12.55, end: 12.9 },
  { word: "to", start: 12.9, end: 13.05 },
  { word: "fry", start: 13.05, end: 13.38 },
  { word: "an", start: 13.38, end: 13.55 },
  { word: "egg", start: 13.55, end: 13.85 },
  { word: "on", start: 13.85, end: 14.05 },
  { word: "the", start: 14.05, end: 14.2 },
  { word: "pavement.", start: 14.2, end: 14.9 },

  { word: "Today,", start: 15.1, end: 15.55 },
  { word: "sunshades", start: 15.55, end: 16.15 },
  { word: "cover", start: 16.15, end: 16.5 },
  { word: "every", start: 16.5, end: 16.85 },
  { word: "single", start: 16.85, end: 17.2 },
  { word: "floor.", start: 17.2, end: 17.85 },
];

type ShotMeta = {
  id: number;
  a: number;
  b: number;
  light: LightKey;
  cInf: number; // Thin-lens DOF radius at infinity (0 = sharp wide, 12-15 = cinematic CU)
  beam: number;
  melt: number;
  poseIdx: number; // 0=curious, 1=point, 2=shock, 3=idle
};

const SHOTS: ShotMeta[] = [
  { id: 1, a: 0, b: 90, light: "day", cInf: 0, beam: 0.15, melt: 0.0, poseIdx: 1 },
  { id: 2, a: 90, b: 180, light: "day", cInf: 13, beam: 0.0, melt: 0.05, poseIdx: 0 },
  { id: 3, a: 180, b: 270, light: "golden", cInf: 5, beam: 0.95, melt: 0.4, poseIdx: 1 },
  { id: 4, a: 270, b: 360, light: "golden", cInf: 14, beam: 1.0, melt: 1.0, poseIdx: 2 },
  { id: 5, a: 360, b: 450, light: "golden", cInf: 4, beam: 0.9, melt: 0.95, poseIdx: 2 },
  { id: 6, a: 450, b: 540, light: "day", cInf: 11, beam: 0.0, melt: 0.0, poseIdx: 3 },
];

const FLASH_AT = 90;

// Camera keys following measured grammar (hard cuts between shots, smootherstep glides within, gentle push-ins on holds)
const CAM_KEYS: CamKey[] = [
  // Shot 1: Wide low-angle establishing shot — car on kerb, host on sidewalk, Walkie-Talkie towering behind
  { f: 0, dur: 0, pose: { pos: [-1.4, 2.35, 13.8], look: [0.8, 5.2, -10.0], fov: 46, roll: 0 } },
  // Shot 2: Close-up on Gemini host on sidewalk beside the parked 3D Jaguar
  { f: 90, dur: 0, pose: { pos: [-1.2, 1.95, 7.2], look: [-4.8, 1.45, 1.4], fov: 38, roll: 0 } },
  // Shot 3: Dramatic upward tilt revealing the concave Walkie-Talkie glass dish firing sunlight
  { f: 180, dur: 0, pose: { pos: [-2.8, 3.0, 12.0], look: [11.5, 19.0, -22.0], fov: 46, roll: -3.0 } },
  { f: 215, dur: 38, pose: { pos: [-2.2, 3.8, 9.2], look: [4.2, 9.5, -10.5], fov: 44, roll: -2.0 } },
  // Shot 4: Close-up on the melting car hood/mirror + shocked Gemini character jumping back on sidewalk!
  { f: 270, dur: 0, pose: { pos: [-0.2, 2.35, 7.4], look: [-4.1, 1.35, 1.3], fov: 39, roll: 3.5 } },
  // Shot 5: Sweeping Dutch-roll crane shot showing beam from tower -> car -> host
  { f: 360, dur: 0, pose: { pos: [-7.5, 8.8, 14.8], look: [1.8, 4.2, -6.0], fov: 46, roll: -3.5 } },
  { f: 400, dur: 40, pose: { pos: [-5.5, 5.6, 12.2], look: [0.8, 3.2, -4.5], fov: 44, roll: -1.5 } },
  // Shot 6: Calm hero shot of Gemini host centered on sidewalk with car & street cleanly framed
  { f: 450, dur: 0, pose: { pos: [-1.2, 2.0, 7.4], look: [-5.1, 1.5, 1.5], fov: 38, roll: 0 } },
];

const KICKS = [
  { f: 270, amp: 1.1 }, // Dramatic impact kick when the melt close-up hits!
  { f: 300, amp: 0.65 },
];

const makeBloom = () => {
  const b = new BloomEffect({
    blendFunction: BlendFunction.ADD,
    intensity: 0.55,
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

const useCharacterTextures = () => {
  const [tex, setTex] = useState<THREE.Texture[] | null>(null);
  const [handle] = useState(() => delayRender("walkie-characters"));
  useEffect(() => {
    loadImageTextures([
      "ep/walkie/host_curious.png",
      "ep/walkie/host_point.png",
      "ep/walkie/host_shock.png",
      "ep/walkie/host_idle.png",
    ])
      .then((list) => {
        setTex(list);
        continueRender(handle);
      })
      .catch((err) => {
        console.error(err);
        continueRender(handle);
      });
  }, [handle]);
  return tex;
};

const SceneInner: React.FC<{ charTextures: THREE.Texture[] }> = ({ charTextures }) => {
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
    const d = 34;
    sun.shadow.camera.left = -d;
    sun.shadow.camera.right = d;
    sun.shadow.camera.top = d;
    sun.shadow.camera.bottom = -d;
    root.add(sun, sun.target);

    const hemi = new THREE.HemisphereLight("#dcecff", "#b49a78", 0.55);
    root.add(hemi);

    const sky = createSkyDome();
    root.add(sky.mesh);

    const clouds = createClouds(10);
    root.add(clouds);

    // 100% code-generated 3D London street + flanking brick/plaster buildings
    const street = buildCityStreet({ length: 120, roadWidth: 8.6 });
    root.add(street.group);

    // Hero 3D Concave Walkie-Talkie Skyscraper on the right-rear plaza!
    const tower = buildWalkieTalkieTower([12.8, 0.24, -22.5]);
    tower.rotation.y = -0.42; // Angled slightly toward the street & parked car
    root.add(tower);

    // Hero 3D Parked Jaguar Sedan — parked neatly along the LEFT kerb (x = -3.15, road edge is x = -4.3)!
    const car = buildParkedCar([-3.15, 0.0, 1.2], 0.0);
    root.add(car.group);

    // Focused HDR sunbeam from the concave glass dish down to the car's hood/mirror!
    const beam = buildSunBeam(new THREE.Vector3(10.5, 22.0, -19.5), new THREE.Vector3(-3.3, 1.1, 1.6));
    root.add(beam.group);

    // Gemini Paper-Cut Host standing on the raised left sidewalk (x = -5.4, y = 0.24, z = 1.6)!
    const host = new PaperCharacter(
      {
        id: "host",
        images: ["ep/walkie/host_curious.png"],
        height: 2.35,
        pos: [-5.35, 0.24, 1.6],
        enter: "pop",
        enterAtSec: 0,
        enterDurSec: 0.28,
        bobAmp: 0,
        bobHz: 0,
      },
      charTextures
    );
    root.add(host.group);

    return { root, sun, hemi, sky, clouds, street, car, beam, host };
  }, [charTextures]);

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

  const shot = SHOTS.find((s) => frame >= s.a && frame < s.b) ?? SHOTS[SHOTS.length - 1];
  const cam = camera as THREE.PerspectiveCamera;
  const pose = evalCamera(CAM_KEYS, frame, KICKS);
  cam.position.copy(pose.pos);
  cam.fov = pose.fov;
  cam.updateProjectionMatrix();
  cam.lookAt(pose.look);
  if (Math.abs(pose.rollRad) > 1e-4) cam.rotateZ(pose.rollRad);

  // Sight-line culler so no background building ever blocks the camera!
  cullSightLine(cam.position, pose.look, world.street.cullables);

  // Camera-relative sun + calibrated sky/fog/two-tone uniforms
  const camFwd = new THREE.Vector3();
  cam.getWorldDirection(camFwd);
  const sunDir = applyLightPreset(scene, world.sun, world.hemi, shot.light, camFwd, pose.look);
  world.sky.update(shot.light, sunDir, cam.position);

  // Gentle cloud drift
  world.clouds.position.x = Math.sin(t * 0.08) * 4.0;

  // Story physics: beam & melting mirror
  world.beam.setIntensity(shot.beam, t);
  world.car.setMelt(shot.melt, t);

  // Pose Gemini Paper-Cut Host (leaning back slightly during melt shock!)
  const lean = shot.poseIdx === 2 ? -6.5 : 0;
  const hostPos: [number, number, number] =
    shot.poseIdx === 2 ? [-5.65, 0.24, 1.85] : [-5.35, 0.24, 1.6];
  world.host.update(t, cam.position, height, hostPos, shot.poseIdx, false, lean);

  noInkFallback(world.root);

  // Thin-lens DOF focused cleanly on the host / car subject plane
  const focusPt = new THREE.Vector3(...hostPos).add(new THREE.Vector3(0, 1.4, 0));
  fx.lens.focus = Math.max(0.5, focusPt.sub(cam.position).dot(camFwd));
  fx.lens.cInf = shot.cInf;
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

export const WalkieTalkieShort: React.FC = () => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const charTextures = useCharacterTextures();
  const props = getInputProps() as { captions?: boolean };
  const showCaptions = props.captions !== false; // Default ON!

  if (!charTextures) return null;

  const flash = frame >= FLASH_AT && frame < FLASH_AT + 4 ? [1, 0.72, 0.42, 0.18][frame - FLASH_AT] : 0;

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
        camera={{ fov: 42, near: 0.2, far: 900 }}
      >
        <SceneInner charTextures={charTextures} />
      </ThreeCanvas>
      {flash > 0 && <AbsoluteFill style={{ background: "#ffffff", opacity: flash }} />}
      <Captions words={WORDS} enabled={showCaptions} />
    </AbsoluteFill>
  );
};
