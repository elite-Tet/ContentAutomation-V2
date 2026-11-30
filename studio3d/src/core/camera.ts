// Measured Camera Grammar (adapted from claude-animated-shorts STYLE_BIBLE.md):
// - Zero dead static holds (every hold gently pushes in 0.15-0.35%/f)
// - Smootherstep glides for smooth reframes (18-40f)
// - Hard cuts on big jumps
// - 7-frame sign-flipping impact kicks on dramatic beats
import * as THREE from "three";

export type V3 = [number, number, number];

export type CamPose = {
  pos: V3;
  look: V3;
  fov?: number;
  roll?: number; // degrees
};

export type CamKey = {
  /** Frame number */
  f: number;
  /** Transition duration in frames (0 = hard cut) */
  dur?: number;
  pose: CamPose;
};

export const clamp01 = (x: number) => Math.max(0, Math.min(1, x));
export const smootherstep = (x: number) => {
  const u = clamp01(x);
  return u * u * u * (u * (u * 6 - 15) + 10);
};

function lerp(a: number, b: number, t: number) {
  return a + (b - a) * t;
}

function lerpV3(a: V3, b: V3, t: number): V3 {
  return [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];
}

/** Evaluate camera pose at frame f with automatic gentle creep push-in during holds */
export function evalCamera(
  keys: CamKey[],
  f: number,
  kicks: { f: number; amp: number }[] = [],
  creepPerFrame = 0.0022
): { pos: THREE.Vector3; look: THREE.Vector3; fov: number; rollRad: number } {
  let idx = 0;
  for (let i = 0; i < keys.length; i++) {
    if (f >= keys[i].f) idx = i;
  }
  const cur = keys[idx];
  const prev = idx > 0 ? keys[idx - 1] : cur;
  const dur = cur.dur ?? 0;

  let pos: V3;
  let look: V3;
  let fov: number;
  let roll: number;

  if (dur > 0 && f < cur.f + dur && idx > 0) {
    const u = smootherstep((f - cur.f) / dur);
    pos = lerpV3(prev.pose.pos, cur.pose.pos, u);
    look = lerpV3(prev.pose.look, cur.pose.look, u);
    fov = lerp(prev.pose.fov ?? 40, cur.pose.fov ?? 40, u);
    roll = lerp(prev.pose.roll ?? 0, cur.pose.roll ?? 0, u);
  } else {
    // Hold phase: continuous gentle push-in toward look target so frame never freezes!
    const holdFrames = Math.max(0, f - (cur.f + dur));
    const push = Math.min(0.14, holdFrames * creepPerFrame);
    pos = lerpV3(cur.pose.pos, cur.pose.look, push);
    look = [...cur.pose.look];
    fov = cur.pose.fov ?? 40;
    roll = cur.pose.roll ?? 0;
  }

  // 7-frame sign-flipping impact kicks
  let kickX = 0;
  let kickY = 0;
  let kickRoll = 0;
  for (const k of kicks) {
    const dt = f - k.f;
    if (dt >= 0 && dt < 7) {
      const sign = dt % 2 === 0 ? 1 : -1;
      const decay = 1 - dt / 7;
      kickX += sign * k.amp * 0.18 * decay;
      kickY += sign * k.amp * 0.12 * decay;
      kickRoll += sign * k.amp * 2.2 * decay;
    }
  }

  return {
    pos: new THREE.Vector3(pos[0] + kickX, pos[1] + kickY, pos[2]),
    look: new THREE.Vector3(look[0], look[1], look[2]),
    fov,
    rollRad: THREE.MathUtils.degToRad(roll + kickRoll),
  };
}
