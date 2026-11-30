// Fast macOS Three.js Still Renderer for Channel 2 Storyboards & Gate 3 Previews
// Usage: node scripts/stills.mjs <CompositionId> <outPrefix> <f1,f2,...> [scale=0.5] [inputPropsJson]
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { bundle } from "@remotion/bundler";
import { renderStill, selectComposition } from "@remotion/renderer";

const [
  compId = "WalkieTalkieShort",
  outPrefix = "out/stills/f_",
  framesArg = "15,120,210,295,395,495",
  scaleArg = "0.5",
  propsArg = "{}",
] = process.argv.slice(2);

const scale = Number(scaleArg);
const inputProps = JSON.parse(propsArg);
const frames = framesArg.split(",").map((s) => Number(s.trim())).filter((n) => !Number.isNaN(n));
const outDir = path.dirname(path.resolve(outPrefix));
fs.mkdirSync(outDir, { recursive: true });

const browserExecutable = fs.existsSync("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
  ? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
  : undefined;

const chromiumOptions = { gl: "angle" };

const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "ch2-remotion-"));
try {
  const tB = Date.now();
  const serveUrl = await bundle({
    entryPoint: path.resolve("src/index.ts"),
    publicDir: path.resolve("public"),
    outDir: path.join(tmpDir, "bundle"),
  });
  console.log(`Bundled in ${((Date.now() - tB) / 1000).toFixed(1)}s`);

  const composition = await selectComposition({
    serveUrl,
    id: compId,
    inputProps,
    browserExecutable,
    chromiumOptions,
  });

  const onBrowserLog = (l) => {
    if (l.type === "error") console.error("[browser error]", l.text.slice(0, 300));
  };

  for (const frame of frames) {
    const safeFrame = Math.max(0, Math.min(composition.durationInFrames - 1, frame));
    const t0 = Date.now();
    const outPath = `${outPrefix}${String(safeFrame).padStart(4, "0")}.jpg`;
    await renderStill({
      composition,
      serveUrl,
      frame: safeFrame,
      inputProps,
      output: outPath,
      imageFormat: "jpeg",
      jpegQuality: 90,
      scale,
      browserExecutable,
      chromiumOptions,
      timeoutInMilliseconds: 180000,
      onBrowserLog,
    });
    console.log(`still f${safeFrame} -> ${outPath} (${((Date.now() - t0) / 1000).toFixed(1)}s)`);
  }
} finally {
  fs.rmSync(tmpDir, { recursive: true, force: true });
}
