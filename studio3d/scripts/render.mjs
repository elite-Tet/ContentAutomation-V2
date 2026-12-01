// Fast macOS Three.js Video Renderer for Channel 2 Final MP4s & 5s Motion Tests (native 30 fps!)
// Usage: node scripts/render.mjs <CompositionId> <outMp4> [scale=1.0] [crf=17] [inputPropsJson] [frameRange=start-end]
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { bundle } from "@remotion/bundler";
import { renderMedia, selectComposition } from "@remotion/renderer";

const [
  compId = "WalkieTalkieShort",
  outMp4 = "out/walkie.mp4",
  scaleArg = "1.0",
  crfArg = "17",
  propsArg = "{}",
  rangeArg = "",
] = process.argv.slice(2);

const scale = Number(scaleArg);
const crf = Number(crfArg);
const inputProps = JSON.parse(propsArg);
fs.mkdirSync(path.dirname(path.resolve(outMp4)), { recursive: true });

const browserExecutable = fs.existsSync("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
  ? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
  : undefined;

const chromiumOptions = { gl: "angle" };
const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "ch2-remotion-render-"));

try {
  const serveUrl = await bundle({
    entryPoint: path.resolve("src/index.ts"),
    publicDir: path.resolve("public"),
    outDir: path.join(tmpDir, "bundle"),
  });

  const composition = await selectComposition({
    serveUrl,
    id: compId,
    inputProps,
    browserExecutable,
    chromiumOptions,
  });

  let frameRange = undefined;
  if (rangeArg && rangeArg.includes("-")) {
    const [a, b] = rangeArg.split("-").map(Number);
    frameRange = [Math.max(0, a), Math.min(composition.durationInFrames - 1, b)];
  }

  let lastPct = -1;
  await renderMedia({
    composition,
    serveUrl,
    inputProps,
    frameRange,
    codec: "h264",
    crf,
    scale,
    outputLocation: path.resolve(outMp4),
    browserExecutable,
    chromiumOptions,
    timeoutInMilliseconds: 180000,
    onProgress: ({ progress }) => {
      const pct = Math.floor(progress * 100);
      if (pct !== lastPct && pct % 10 === 0) {
        lastPct = pct;
        console.log(`Render ${compId}: ${pct}%`);
      }
    },
  });
  console.log(`Rendered cleanly -> ${outMp4}`);
} finally {
  fs.rmSync(tmpDir, { recursive: true, force: true });
}
