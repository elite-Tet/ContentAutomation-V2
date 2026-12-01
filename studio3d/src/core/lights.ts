// Calibrated light & sky presets for Channel 2 Three.js worlds (adapted from claude-animated-shorts).
// Sun is camera-relative and frozen per shot so lighting stays readable from every angle.
export type C3 = [number, number, number];
export type LightKey = "day" | "golden" | "night";

export type LightPreset = {
  az: number;
  el: number;
  lit: C3;
  shade: C3;
  lift: C3;
  lambert: number;
  sideK: number;
  term: number;
  charTint: C3;
  charShade: number;
  charGrad: number;
  bodyGrad: number;
  sideTint: C3;
  blob: C3;
  actorShadow: boolean;
  top: string;
  hor: string;
  skyCurve: C3;
  fog: string;
  fogNear: number;
  fogFar: number;
  sunDisc: string;
  sunCol: string;
  sunI: number;
  sky: string;
  ground: string;
  hemiI: number;
  bias: number;
  normalBias: number;
};

export const LIGHTS: Record<LightKey, LightPreset> = {
  day: {
    az: 68, el: 46,
    lit: [1.56, 1.49, 1.33], shade: [0.30, 0.30, 0.38], lift: [0.05, 0.06, 0.11],
    lambert: 0.35, sideK: 0.84, term: 0.2,
    charTint: [1.0, 0.96, 0.94], charShade: 0.86, charGrad: 0.06, bodyGrad: 0.18, sideTint: [0.92, 0.91, 0.97],
    blob: [0.60, 0.56, 0.58], actorShadow: false,
    top: "#3e7fd2", hor: "#b8d0ec", skyCurve: [0.0, 0.5, 0.6],
    fog: "#b8d0ec", fogNear: 28, fogFar: 240, sunDisc: "#fff4d6",
    sunCol: "#fff3e0", sunI: 2.8, sky: "#dcecff", ground: "#b49a78", hemiI: 0.55,
    bias: -0.00025, normalBias: 0.015,
  },
  golden: {
    az: 18, el: 14,
    lit: [1.58, 0.82, 0.34], shade: [0.18, 0.18, 0.34], lift: [0.04, 0.06, 0.16],
    lambert: 0.35, sideK: 0.82, term: 0.09,
    charTint: [1.0, 0.84, 0.66], charShade: 0.88, charGrad: 0.09, bodyGrad: 0.22, sideTint: [0.86, 0.82, 0.96],
    blob: [0.72, 0.70, 0.88], actorShadow: true,
    top: "#6a4f8c", hor: "#ffd08a", skyCurve: [0.05, 0.6, 1.0],
    fog: "#efb489", fogNear: 42, fogFar: 260, sunDisc: "#ffcf9e",
    sunCol: "#ffab5e", sunI: 5.2, sky: "#d8b0b8", ground: "#8a6a60", hemiI: 0.5,
    bias: -0.0005, normalBias: 0.025,
  },
  night: {
    az: 55, el: 38,
    lit: [0.78, 0.92, 1.28], shade: [0.14, 0.17, 0.30], lift: [0.04, 0.06, 0.14],
    lambert: 0.4, sideK: 0.80, term: 0.18,
    charTint: [0.88, 0.94, 1.0], charShade: 0.84, charGrad: 0.08, bodyGrad: 0.22, sideTint: [0.74, 0.80, 0.98],
    blob: [0.42, 0.44, 0.62], actorShadow: false,
    top: "#131c36", hor: "#2d4370", skyCurve: [0.0, 0.5, 0.8],
    fog: "#263a62", fogNear: 24, fogFar: 180, sunDisc: "#dcecff",
    sunCol: "#a8c8ff", sunI: 2.2, sky: "#32497a", ground: "#1c2238", hemiI: 0.45,
    bias: -0.0003, normalBias: 0.02,
  },
};

export type WorldLook = {
  sky: { c: string[]; e: number[] };
  bounce: C3;
  sat: number;
  cloud: { lit: string; mid: string; shade: string };
};

export const LOOK: Record<LightKey, WorldLook> = {
  day: {
    sky: { c: ["#b8d0ec", "#9cbfea", "#6a9fe0", "#4f8cdb", "#3373cc"], e: [0, 3, 8, 16, 40] },
    cloud: { lit: "#fbf8f1", mid: "#e1e5f3", shade: "#c3cbe9" },
    bounce: [0, 0, 0],
    sat: 1.08,
  },
  golden: {
    sky: { c: ["#ffc47c", "#f7ae78", "#e8967c", "#c4848e", "#8a6f8a"], e: [0, 4, 10, 20, 40] },
    cloud: { lit: "#ffd2a8", mid: "#f2a08f", shade: "#a98fc4" },
    bounce: [0.04, 0.02, 0.0],
    sat: 1.10,
  },
  night: {
    sky: { c: ["#2c4370", "#22345c", "#192748", "#121d38", "#0c1326"], e: [0, 4, 10, 22, 45] },
    cloud: { lit: "#5a72a0", mid: "#3d517a", shade: "#263554" },
    bounce: [0.01, 0.02, 0.05],
    sat: 1.04,
  },
};
