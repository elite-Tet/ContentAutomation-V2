// Procedural hand-painted Canvas2D textures for Channel 2 3D worlds (cached, per-tile color jitter).
// Eliminates flat untextured primitives AND eliminates the need for Gemini background props!
import * as THREE from "three";

export const rng = (seed: number) => {
  let s = (seed * 9301 + 49297) % 233280 || 1;
  return () => {
    s = (s * 16807) % 2147483647;
    return (s - 1) / 2147483646;
  };
};

const cache = new Map<string, THREE.CanvasTexture>();

export const ctex = (
  key: string,
  w: number,
  h: number,
  draw: (g: CanvasRenderingContext2D, r: () => number) => void
) => {
  let t = cache.get(key);
  if (!t) {
    const cv = document.createElement("canvas");
    cv.width = w;
    cv.height = h;
    draw(cv.getContext("2d")!, rng(key.length * 131 + key.charCodeAt(0) * 17));
    t = new THREE.CanvasTexture(cv);
    t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = 8;
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    cache.set(key, t);
  }
  return t;
};

export const rep = (t: THREE.Texture, x: number, y: number) => {
  const c = t.clone();
  c.repeat.set(x, y);
  c.needsUpdate = true;
  return c;
};

const pick = <T,>(r: () => number, a: T[]) => a[Math.floor(r() * a.length) % a.length];
const _jc = new THREE.Color();
const _hsl = { h: 0, s: 0, l: 0 };

export const jit = (r: () => number, hex: string, dv = 0.09, dh = 5, ds = 0.14) => {
  _jc.set(hex).getHSL(_hsl);
  const k = (a: number) => 1 + (r() * 2 - 1) * a;
  _jc.setHSL(
    (_hsl.h + ((r() * 2 - 1) * dh) / 360 + 1) % 1,
    Math.min(1, _hsl.s * k(ds)),
    Math.min(0.97, _hsl.l * k(dv))
  );
  return "#" + _jc.getHexString();
};

export const asphalt = () =>
  ctex("asphalt", 512, 512, (g, r) => {
    g.fillStyle = "#3f434a";
    g.fillRect(0, 0, 512, 512);
    for (let i = 0; i < 4200; i++) {
      g.fillStyle = pick(r, ["rgba(24,26,32,0.38)", "rgba(86,92,104,0.28)", "rgba(56,60,68,0.35)"]);
      const x = r() * 512;
      const y = r() * 512;
      const sz = 1.5 + r() * 3.5;
      g.fillRect(x, y, sz, sz);
    }
    // Subtle tar cracks
    g.strokeStyle = "rgba(25,27,31,0.55)";
    g.lineWidth = 2;
    for (let c = 0; c < 4; c++) {
      let x = r() * 512, y = r() * 512;
      g.beginPath();
      g.moveTo(x, y);
      for (let s = 0; s < 6; s++) {
        x += (r() - 0.5) * 60;
        y += (r() - 0.5) * 60;
        g.lineTo(x, y);
      }
      g.stroke();
    }
  });

export const sidewalk = () =>
  ctex("sidewalk", 512, 512, (g, r) => {
    g.fillStyle = "#cfc6b8";
    g.fillRect(0, 0, 512, 512);
    const cols = 4, rows = 4;
    const cw = 512 / cols, ch = 512 / rows;
    for (let y = 0; y < rows; y++) {
      for (let x = 0; x < cols; x++) {
        g.fillStyle = jit(r, "#d5ccbd", 0.06, 4, 0.1);
        g.fillRect(x * cw + 2, y * ch + 2, cw - 4, ch - 4);
        g.strokeStyle = "rgba(70,64,58,0.55)";
        g.lineWidth = 3;
        g.strokeRect(x * cw + 1.5, y * ch + 1.5, cw - 3, ch - 3);
      }
    }
    for (let i = 0; i < 1600; i++) {
      g.fillStyle = pick(r, ["rgba(95,88,78,0.14)", "rgba(255,252,244,0.16)"]);
      g.fillRect(r() * 512, r() * 512, 2 + r() * 3, 2 + r() * 3);
    }
  });

export const brickFacade = (baseHex = "#b86b52", seed = 1) =>
  ctex(`brick_${baseHex}_${seed}`, 512, 512, (g, r) => {
    g.fillStyle = "#7a6f64"; // mortar
    g.fillRect(0, 0, 512, 512);
    const bh = 24, bw = 56;
    for (let row = 0; row < Math.ceil(512 / bh); row++) {
      const off = (row % 2) * (bw / 2);
      for (let col = -1; col < Math.ceil(512 / bw) + 1; col++) {
        g.fillStyle = jit(r, baseHex, 0.11, 5, 0.15);
        g.fillRect(col * bw + off + 2, row * bh + 2, bw - 4, bh - 4);
      }
    }
    // Painted windows (3 cols x 2 rows)
    const wx = [56, 204, 352];
    const wy = [52, 290];
    for (const y of wy) {
      for (const x of wx) {
        // Stone lintel & sill
        g.fillStyle = "#ddd4c5";
        g.fillRect(x - 8, y - 14, 118, 16);
        g.fillRect(x - 10, y + 148, 122, 16);
        // Frame
        g.fillStyle = "#2b2a30";
        g.fillRect(x, y, 102, 148);
        // Glass pane gradient
        const grd = g.createLinearGradient(x, y, x + 102, y + 148);
        grd.addColorStop(0, "#6d94ba");
        grd.addColorStop(0.55, "#4a6c91");
        grd.addColorStop(1, "#354d6b");
        g.fillStyle = grd;
        g.fillRect(x + 7, y + 7, 88, 134);
        // Diagonal reflection streak
        g.fillStyle = "rgba(255,255,255,0.22)";
        g.beginPath();
        g.moveTo(x + 12, y + 95);
        g.lineTo(x + 75, y + 12);
        g.lineTo(x + 92, y + 12);
        g.lineTo(x + 12, y + 122);
        g.closePath();
        g.fill();
        // Mullions
        g.fillStyle = "#e7e0d2";
        g.fillRect(x + 48, y + 4, 6, 140);
        g.fillRect(x + 4, y + 70, 94, 6);
      }
    }
  });

export const plasterFacade = (baseHex = "#dfd3bd", seed = 1) =>
  ctex(`plaster_${baseHex}_${seed}`, 512, 512, (g, r) => {
    g.fillStyle = baseHex;
    g.fillRect(0, 0, 512, 512);
    // Paper/plaster subtle grain
    for (let i = 0; i < 1800; i++) {
      g.fillStyle = pick(r, ["rgba(90,78,62,0.08)", "rgba(255,252,244,0.12)"]);
      g.fillRect(r() * 512, r() * 512, 3 + r() * 5, 3 + r() * 5);
    }
    // Horizontal cornice bands
    g.fillStyle = "rgba(65,58,50,0.22)";
    g.fillRect(0, 240, 512, 10);
    g.fillRect(0, 496, 512, 16);
    // Warm shop/office windows
    for (const y of [44, 286]) {
      for (const x of [52, 202, 352]) {
        g.fillStyle = "#36343d";
        g.fillRect(x - 4, y - 4, 110, 152);
        g.fillStyle = pick(r, ["#5a82a8", "#6d93b8", "#e8c47a"]);
        g.fillRect(x + 4, y + 4, 94, 136);
        g.fillStyle = "rgba(255,255,255,0.2)";
        g.fillRect(x + 12, y + 12, 20, 118);
        g.fillStyle = "#f2ecdf";
        g.fillRect(x + 48, y + 4, 6, 136);
        g.fillRect(x + 4, y + 66, 94, 6);
      }
    }
  });

export const glassTower = (tint = "#7eb8d6") =>
  ctex(`glass_${tint}`, 512, 512, (g, r) => {
    const grd = g.createLinearGradient(0, 0, 512, 512);
    grd.addColorStop(0, "#bfe8ff");
    grd.addColorStop(0.45, tint);
    grd.addColorStop(1, "#447399");
    g.fillStyle = grd;
    g.fillRect(0, 0, 512, 512);

    const cols = 8, rows = 8;
    const cw = 512 / cols, ch = 512 / rows;
    for (let y = 0; y < rows; y++) {
      for (let x = 0; x < cols; x++) {
        g.fillStyle = jit(r, tint, 0.14, 6, 0.15);
        g.globalAlpha = 0.45;
        g.fillRect(x * cw + 3, y * ch + 3, cw - 6, ch - 6);
        g.globalAlpha = 1;
        // Diagonal sky reflection
        g.fillStyle = "rgba(255,255,255,0.20)";
        g.beginPath();
        g.moveTo(x * cw + 6, y * ch + ch - 8);
        g.lineTo(x * cw + cw - 12, y * ch + 6);
        g.lineTo(x * cw + cw - 4, y * ch + 6);
        g.lineTo(x * cw + 6, y * ch + ch - 2);
        g.closePath();
        g.fill();
      }
    }
    // Crisp dark steel mullions
    g.fillStyle = "#2b3847";
    for (let x = 0; x <= cols; x++) g.fillRect(x * cw - 2, 0, 4, 512);
    for (let y = 0; y <= rows; y++) g.fillRect(0, y * ch - 3, 512, 6);
  });

export const grass = () =>
  ctex("grass", 512, 512, (g, r) => {
    g.fillStyle = "#76b44d";
    g.fillRect(0, 0, 512, 512);
    for (let i = 0; i < 60; i++) {
      g.fillStyle = pick(r, ["rgba(94,158,58,0.35)", "rgba(140,202,94,0.3)"]);
      g.beginPath();
      g.ellipse(r() * 512, r() * 512, 28 + r() * 55, 16 + r() * 28, r() * 3, 0, 7);
      g.fill();
    }
    for (let i = 0; i < 1800; i++) {
      const x = r() * 512, y = r() * 512;
      g.strokeStyle = pick(r, ["#5d9a3b", "#8ccb5c", "#68a642"]);
      g.lineWidth = 2;
      g.beginPath();
      g.moveTo(x, y);
      g.lineTo(x + (r() - 0.5) * 4, y - (5 + r() * 7));
      g.stroke();
    }
  });

export const cobble = () =>
  ctex("cobble", 512, 512, (g, r) => {
    g.fillStyle = "#8f7b5c";
    g.fillRect(0, 0, 512, 512);
    for (let y = 0; y < 16; y++) {
      for (let x = 0; x < 16; x++) {
        const cx = x * 32 + 16 + (y % 2) * 16 + (r() - 0.5) * 5;
        const cy = y * 32 + 16 + (r() - 0.5) * 5;
        g.fillStyle = pick(r, ["#cbb68f", "#bfa982", "#d6c39c", "#b49f79"]);
        g.strokeStyle = "rgba(65,52,38,0.78)";
        g.lineWidth = 2.5;
        g.beginPath();
        g.ellipse(cx % 512, cy, 13 + r() * 2, 12 + r() * 2, r(), 0, 7);
        g.fill();
        g.stroke();
      }
    }
  });

export const roofTiles = (baseHex = "#8c4a3a") =>
  ctex(`roof_${baseHex}`, 512, 512, (g, r) => {
    g.fillStyle = "#4d271e";
    g.fillRect(0, 0, 512, 512);
    const th = 28, tw = 32;
    for (let y = 0; y < 512 / th + 1; y++) {
      for (let x = 0; x < 512 / tw + 1; x++) {
        const ox = (y % 2) * (tw / 2);
        g.fillStyle = jit(r, baseHex, 0.12, 5, 0.14);
        g.fillRect(x * tw + ox + 1, y * th + 1, tw - 2, th - 3);
      }
    }
  });
