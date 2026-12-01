// Gemini Paper-Cut Billboard Characters inside Three.js 3D Worlds!
// - Loads clean rmbg-cut PNGs (single poses, 8-frame stop-motion cycles, or named directional spriteSets)
// - Renders on layer NOINK so world ink never draws quad rectangles, while cardShade() adds a crisp
//   alpha-silhouette ink-like outline matching the 3D world + real 3D sun tint, shadow gradient & golden rim!
// - Grounded by soft multiplicative contact shadow blobs (blobMaterial) that scale with the character
// - Supports 3D world path walking/running (flipbook @ 8fps walk / 10fps run / 6fps idle, stride-locked so
//   feet never slide, auto front/back/side direction + flipX, turn/brake/crouch/react cues)
import * as THREE from "three";
import { staticFile } from "remotion";
import { NOINK } from "./ink";
import { cardShade, blobMaterial, CARD_K } from "./cardshade";

export type EnterStyle = "none" | "unfold" | "pop" | "slide_up";

export type PathKeyframe = {
  /** Global timeline timestamp in seconds */
  t: number;
  /** World ground position [x, y, z] */
  pos: [number, number, number];
  /** Action / sprite set name during segment arriving at or holding this keyframe (e.g. "walk", "run", "idle_talk", "reactions") */
  action?: string;
  /** Optional explicit horizontal flip */
  flipX?: boolean;
  /** Optional scale multiplier (from feet, default 1.0) */
  scale?: number;
  /** Optional fixed pose index within the active sprite set */
  poseIdx?: number;
};

export type CharacterSpec = {
  id: string;
  /** Paths relative to /public (e.g. "ep/slug/char_f1_nobg.png") — single image or sprite-cycle array */
  images: string[];
  /** Optional named sprite sets (e.g. { walk_side: [...8 frames], walk_front: [...], idle_talk: [...], reactions: [...] }) */
  spriteSets?: Record<string, string[]>;
  /** World-space height in meters (width auto-computed from image aspect ratio; adult human default ~1.70m) */
  height: number;
  /** Default sprite cycle FPS when images.length > 1 (stop-motion < 15 fps: walk 8, run 10, idle 6) */
  cycleFps?: number;
  /** Stride distance in meters per full walk/run cycle (locks foot speed to travel speed -> zero foot sliding!) */
  strideLength?: number;
  /** Base ground position [x, y, z] */
  pos: [number, number, number];
  /** Optional 3D world movement path keyframes */
  path?: PathKeyframe[];
  /** Flip horizontally */
  flipX?: boolean;
  /** Entrance animation */
  enter?: EnterStyle;
  enterAtSec?: number;
  enterDurSec?: number;
  /** Subtle idle/walk bobbing (default 0 for planted feet) */
  bobAmp?: number;
  bobHz?: number;
  /** Tilt lean in degrees */
  leanDeg?: number;
  /** Visible time window [startSec, endSec] (optional) */
  show?: [number, number];
  /** Ink-like silhouette outline width in px at 1080x1920 (default 3.2; set 0 to disable) */
  outlinePx?: number;
  /** true = a character (person/creature); false = a story prop card. Used by visibility-QA mask mode. */
  isChar?: boolean;
  /** Ink outline hex color (default #111015) */
  outlineColor?: string;
};

let _blobTex: THREE.CanvasTexture | null = null;
export function getBlobTexture(): THREE.CanvasTexture {
  if (!_blobTex) {
    const cv = document.createElement("canvas");
    cv.width = 128;
    cv.height = 128;
    const g = cv.getContext("2d")!;
    g.fillStyle = "#ffffff";
    g.fillRect(0, 0, 128, 128);
    const grd = g.createRadialGradient(64, 64, 8, 64, 64, 58);
    grd.addColorStop(0, "rgba(65,60,72,0.58)");
    grd.addColorStop(0.55, "rgba(95,90,104,0.28)");
    grd.addColorStop(1, "rgba(255,255,255,0)");
    g.fillStyle = grd;
    g.fillRect(0, 0, 128, 128);
    _blobTex = new THREE.CanvasTexture(cv);
    _blobTex.colorSpace = THREE.SRGBColorSpace;
  }
  return _blobTex;
}

const loader = new THREE.TextureLoader();

export async function loadImageTextures(paths: string[]): Promise<THREE.Texture[]> {
  return Promise.all(
    paths.map(
      (p) =>
        new Promise<THREE.Texture>((resolve, reject) => {
          const url = p.startsWith("http") || p.startsWith("/") ? p : staticFile(p);
          loader.load(
            url,
            (tex) => {
              tex.colorSpace = THREE.SRGBColorSpace;
              tex.anisotropy = 8;
              tex.generateMipmaps = true;
              tex.minFilter = THREE.LinearMipmapLinearFilter;
              tex.magFilter = THREE.LinearFilter;
              resolve(tex);
            },
            undefined,
            (err) => reject(new Error(`Failed to load character texture ${url}: ${err}`))
          );
        })
    )
  );
}

function defaultFpsForAction(action: string, fallback = 8): number {
  const a = action.toLowerCase();
  if (a.includes("run")) return 10;
  if (a.includes("walk")) return 8;
  if (a.includes("turn")) return 8;
  // Idle/talk/reaction sheets are 8 DIFFERENT gestures, not a smooth loop: hold each ~1.7 s (a new pose well
  // inside the 2 s "never static" rule) instead of flickering through them at 6 fps.
  if (a.includes("idle") || a.includes("talk") || a.includes("react")) return 0.6;
  return Math.min(14, Math.max(2, fallback));
}

function texAspect(tex: THREE.Texture, fallback = 0.72): number {
  const img = tex.image as HTMLImageElement | undefined;
  return img && img.naturalWidth && img.naturalHeight ? img.naturalWidth / img.naturalHeight : fallback;
}

export class PaperCharacter {
  readonly group = new THREE.Group();
  readonly cardMesh: THREE.Mesh;
  readonly shadowMesh: THREE.Mesh;
  readonly mat: THREE.MeshLambertMaterial;
  readonly textures: THREE.Texture[];
  readonly spriteSetTextures: Record<string, THREE.Texture[]>;
  readonly spec: CharacterSpec;
  readonly aspect: number;
  private readonly sortedPath: PathKeyframe[];
  /** Visibility-QA mask material (white silhouette, alpha-tested) — set by enableMask() */
  private maskMat: THREE.ShaderMaterial | null = null;

  constructor(
    spec: CharacterSpec,
    textures: THREE.Texture[],
    spriteSetTextures: Record<string, THREE.Texture[]> = {}
  ) {
    this.spec = spec;
    this.textures = textures;
    this.spriteSetTextures = spriteSetTextures;
    this.sortedPath = [...(spec.path ?? [])].sort((a, b) => a.t - b.t);
    this.aspect = texAspect(textures[0], 0.72);

    const w = spec.height * this.aspect;
    const h = spec.height;

    // Pivot at bottom-center (feet on ground y = 0!) so depth scaling, unfold, lean & stride stay planted
    const geo = new THREE.PlaneGeometry(w, h);
    geo.translate(0, h * 0.5, 0);

    this.mat = cardShade(
      new THREE.MeshLambertMaterial({
        map: textures[0],
        transparent: true,
        alphaTest: 0.35,
        side: THREE.DoubleSide,
      }),
      {
        outlinePx: spec.outlinePx ?? 3.2,
        outlineColor: spec.outlineColor ?? "#111015",
      }
    );

    this.cardMesh = new THREE.Mesh(geo, this.mat);
    this.cardMesh.layers.set(NOINK);
    this.cardMesh.castShadow = false;
    this.cardMesh.receiveShadow = true;
    this.cardMesh.frustumCulled = false; // Never wrongly frustum-cull animated characters!
    this.group.add(this.cardMesh);

    // Grounded contact shadow blob on the floor (scales with the character!)
    const sGeo = new THREE.PlaneGeometry(w * 0.85, w * 0.42);
    sGeo.rotateX(-Math.PI / 2);
    const sMat = blobMaterial(getBlobTexture());
    this.shadowMesh = new THREE.Mesh(sGeo, sMat);
    this.shadowMesh.position.y = 0.015;
    this.shadowMesh.layers.set(NOINK);
    this.shadowMesh.renderOrder = 2;
    this.shadowMesh.frustumCulled = false;
    this.group.add(this.shadowMesh);

    this.group.position.set(...spec.pos);
  }

  /** Mask mode for zero-token visibility QA: the card renders as a flat white alpha-tested silhouette. */
  enableMask(white = true) {
    this.maskMat = new THREE.ShaderMaterial({
      uniforms: { map: { value: this.textures[0] } },
      vertexShader: "varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }",
      fragmentShader: "uniform sampler2D map; varying vec2 vUv; void main(){ if (texture2D(map, vUv).a < 0.35) discard; gl_FragColor = vec4(vec3(" + (white ? "1.0" : "0.0") + "), 1.0); }",
      side: THREE.DoubleSide,
    });
    this.cardMesh.material = this.maskMat;
    this.shadowMesh.visible = false;
  }

  /** World-space point at chest height (used for per-character sight-line culling). */
  chestPoint(out = new THREE.Vector3()): THREE.Vector3 {
    return out.set(this.group.position.x, this.group.position.y + this.spec.height * 0.6, this.group.position.z);
  }

  private resolveSpriteSet(action: string, moveDirXZ: THREE.Vector2 | null, camPos: THREE.Vector3): {
    frames: THREE.Texture[];
    autoFlipX?: boolean;
    fps: number;
  } {
    const sets = this.spriteSetTextures;
    const keys = Object.keys(sets);
    if (keys.length === 0) {
      return { frames: this.textures, fps: Math.min(14, this.spec.cycleFps ?? 8) };
    }

    const act = (action || "").toLowerCase();
    // Direct exact match first (e.g. "idle_talk", "walk_side", "reactions")
    if (act && sets[act] && sets[act].length > 0) {
      let autoFlipX: boolean | undefined;
      if (moveDirXZ && act.includes("side")) {
        autoFlipX = this.computeSideFlip(moveDirXZ, camPos);
      }
      return { frames: sets[act], autoFlipX, fps: defaultFpsForAction(act, this.spec.cycleFps ?? 8) };
    }

    // Directional auto-selection when walking or running along a 3D path!
    if ((act.startsWith("walk") || act.startsWith("run") || act === "auto") && moveDirXZ && moveDirXZ.lengthSq() > 1e-5) {
      const prefix = act.startsWith("run") ? "run" : "walk";
      const toCam = new THREE.Vector2(
        camPos.x - this.group.position.x,
        camPos.z - this.group.position.z
      ).normalize();
      const moveN = moveDirXZ.clone().normalize();
      const dotToward = moveN.dot(toCam);
      // Camera right vector in XZ plane: cross(forward, up) where forward = -toCam
      const camRightX = toCam.y;
      const camRightZ = -toCam.x;
      const dotRight = moveN.x * camRightX + moveN.y * camRightZ;

      if (dotToward > 0.68 && sets[`${prefix}_front`]?.length) {
        return { frames: sets[`${prefix}_front`], fps: defaultFpsForAction(prefix, 8) };
      }
      if (dotToward < -0.68 && sets[`${prefix}_back`]?.length) {
        return { frames: sets[`${prefix}_back`], fps: defaultFpsForAction(prefix, 8) };
      }
      const sideSet = sets[`${prefix}_side`] ?? sets["walk_side"] ?? sets["run_side"];
      if (sideSet?.length) {
        return { frames: sideSet, autoFlipX: dotRight < 0, fps: defaultFpsForAction(prefix, 8) };
      }
    }

    // Fallback fuzzy match (idle / talk / react / turn)
    for (const k of keys) {
      if (act && k.toLowerCase().includes(act) && sets[k].length > 0) {
        return { frames: sets[k], fps: defaultFpsForAction(k, this.spec.cycleFps ?? 6) };
      }
    }
    const idleFallback = sets["idle_talk"] ?? sets["idle"] ?? sets["talk"] ?? this.textures;
    return { frames: idleFallback, fps: defaultFpsForAction("idle", this.spec.cycleFps ?? 6) };
  }

  private computeSideFlip(moveDirXZ: THREE.Vector2, camPos: THREE.Vector3): boolean {
    const toCam = new THREE.Vector2(
      camPos.x - this.group.position.x,
      camPos.z - this.group.position.z
    ).normalize();
    const camRightX = toCam.y;
    const camRightZ = -toCam.x;
    return moveDirXZ.x * camRightX + moveDirXZ.y * camRightZ < 0;
  }

  /** Evaluate 3D path position, velocity, cumulative distance traveled, active action, and scale at time t */
  private samplePath(t: number): {
    pos: [number, number, number];
    velXZ: THREE.Vector2 | null;
    distTraveled: number;
    moving: boolean;
    action: string;
    flipX?: boolean;
    scale: number;
    poseIdx?: number;
  } | null {
    const pts = this.sortedPath;
    if (pts.length === 0) return null;
    if (pts.length === 1 || t <= pts[0].t) {
      const p0 = pts[0];
      return {
        pos: p0.pos,
        velXZ: null,
        distTraveled: 0,
        moving: false,
        action: p0.action ?? "idle_talk",
        flipX: p0.flipX,
        scale: p0.scale ?? 1.0,
        poseIdx: p0.poseIdx,
      };
    }

    let dist = 0;
    for (let i = 0; i < pts.length - 1; i++) {
      const a = pts[i];
      const b = pts[i + 1];
      const segDx = b.pos[0] - a.pos[0];
      const segDy = b.pos[1] - a.pos[1];
      const segDz = b.pos[2] - a.pos[2];
      const segLen = Math.hypot(segDx, segDz);
      if (t <= b.t || i === pts.length - 2) {
        const dt = Math.max(1e-4, b.t - a.t);
        const u = Math.max(0, Math.min(1, (t - a.t) / dt));
        const px = a.pos[0] + segDx * u;
        const py = a.pos[1] + segDy * u;
        const pz = a.pos[2] + segDz * u;
        const moving = segLen > 0.08 && u > 0 && u < 1;
        const velXZ = moving ? new THREE.Vector2(segDx / dt, segDz / dt) : null;
        const scA = a.scale ?? 1.0;
        const scB = b.scale ?? scA;
        return {
          pos: [px, py, pz],
          velXZ,
          distTraveled: dist + segLen * u,
          moving,
          // A moving segment ALWAYS plays a locomotion cycle (flipbook, never a sliding still): the keyframe where
          // the move starts usually says "walk"/"run"; the arrival keyframe says what he does after he stops.
          action: moving
            ? ([a.action, b.action].find((x) => !!x && /^(walk|run|auto)/i.test(x)) ?? "walk")
            : (u >= 0.999 ? (b.action ?? "idle_talk") : (a.action ?? "idle_talk")),
          flipX: u >= 0.5 ? b.flipX : a.flipX,
          scale: scA + (scB - scA) * u,
          poseIdx: moving ? undefined : (u >= 0.999 ? b.poseIdx : a.poseIdx),
        };
      }
      dist += segLen;
    }
    const last = pts[pts.length - 1];
    return {
      pos: last.pos,
      velXZ: null,
      distTraveled: dist,
      moving: false,
      action: last.action ?? "idle_talk",
      flipX: last.flipX,
      scale: last.scale ?? 1.0,
      poseIdx: last.poseIdx,
    };
  }

  /** Update billboard orientation, 8fps stop-motion sprite cycle, path walk, entrance, and shadow */
  update(
    t: number,
    camPos: THREE.Vector3,
    renderHeight = 1920,
    overridePos?: [number, number, number],
    overridePoseIdx?: number,
    overrideFlipX?: boolean,
    overrideLeanDeg?: number
  ) {
    CARD_K.uPx.value = renderHeight / 1920;

    if (this.spec.show) {
      const [s0, s1] = this.spec.show;
      const vis = t >= s0 && t <= s1;
      this.group.visible = vis;
      if (!vis) return;
    } else {
      this.group.visible = true;
    }

    const pathState = this.samplePath(t);
    if (overridePos) {
      this.group.position.set(...overridePos);
    } else if (pathState) {
      this.group.position.set(...pathState.pos);
    }

    // Face camera around Y axis only (vertical upright paper cutout!)
    const dx = camPos.x - this.group.position.x;
    const dz = camPos.z - this.group.position.z;
    this.group.rotation.y = Math.atan2(dx, dz);

    // Choose sprite set + stop-motion frame (stride-locked when moving -> zero foot sliding!)
    let activeTex = this.textures[0];
    let autoFlipX: boolean | undefined;
    if (typeof overridePoseIdx === "number" && this.textures[overridePoseIdx]) {
      activeTex = this.textures[overridePoseIdx];
    } else if (pathState) {
      const resolved = this.resolveSpriteSet(pathState.action, pathState.velXZ, camPos);
      autoFlipX = resolved.autoFlipX;
      const frames = resolved.frames;
      if (typeof pathState.poseIdx === "number" && frames[pathState.poseIdx]) {
        activeTex = frames[pathState.poseIdx];
      } else if (frames.length > 1) {
        if (pathState.moving) {
          // Stride-locked advancement: match step cycle to exact ground distance traveled!
          const stride = this.spec.strideLength ?? (pathState.action.toLowerCase().includes("run") ? 2.5 : 1.55);
          const cyclePhase = (pathState.distTraveled / Math.max(0.3, stride)) * frames.length;
          const idx = Math.floor(cyclePhase) % frames.length;
          activeTex = frames[(idx + frames.length) % frames.length];
        } else {
          const fps = Math.min(14, Math.max(0.2, resolved.fps));
          const idx = Math.floor(Math.max(0, t) * fps) % frames.length;
          activeTex = frames[idx];
        }
      } else if (frames.length === 1) {
        activeTex = frames[0];
      }
    } else if (this.textures.length > 1) {
      const fps = Math.min(14, this.spec.cycleFps ?? 8);
      const idx = Math.floor(Math.max(0, t) * fps) % this.textures.length;
      activeTex = this.textures[idx];
    }
    this.mat.map = activeTex;
    if (this.maskMat) this.maskMat.uniforms.map.value = activeTex;

    // Smooth non-bouncy paper-cut entrance animation (ease-out cubic, zero overshoot bounce!)
    const enter = this.spec.enter ?? "none";
    const t0 = this.spec.enterAtSec ?? 0;
    const dur = Math.max(0.05, this.spec.enterDurSec ?? 0.28);
    const u = Math.max(0, Math.min(1, (t - t0) / dur));
    const ease = 1 - Math.pow(1 - u, 3);

    const isFlipped = overrideFlipX ?? pathState?.flipX ?? autoFlipX ?? this.spec.flipX ?? false;
    const aspectRatioFix = texAspect(activeTex, this.aspect) / Math.max(0.1, this.aspect);
    const pathScale = pathState?.scale ?? 1.0;

    let sx = (isFlipped ? -1 : 1) * aspectRatioFix * pathScale;
    let sy = pathScale;
    let rotX = 0;
    let yOff = 0;

    if (enter === "unfold" && u < 1) {
      rotX = (1 - ease) * (Math.PI * 0.48);
    } else if (enter === "pop" && u < 1) {
      sx *= Math.max(0.001, ease);
      sy *= Math.max(0.001, ease);
    } else if (enter === "slide_up" && u < 1) {
      yOff = -(1 - ease) * this.spec.height * 0.85;
    }

    // Planted feet: zero idle bounce by default (only bob if explicitly requested with bobAmp > 0)
    const bobAmp = this.spec.bobAmp ?? 0;
    const bobHz = this.spec.bobHz ?? 2.2;
    const bob = bobAmp > 0 ? Math.abs(Math.sin(t * Math.PI * bobHz)) * bobAmp : 0;

    this.cardMesh.position.y = yOff + bob;
    this.cardMesh.scale.set(sx, sy, 1);
    this.cardMesh.rotation.x = rotX;
    this.cardMesh.rotation.z = THREE.MathUtils.degToRad(overrideLeanDeg ?? this.spec.leanDeg ?? 0);

    // Scale contact shadow cleanly with the character!
    const shScale = pathScale * (enter === "pop" && u < 1 ? Math.max(0.01, ease) : 1.0);
    this.shadowMesh.scale.set(shScale, shScale, 1);
  }
}
