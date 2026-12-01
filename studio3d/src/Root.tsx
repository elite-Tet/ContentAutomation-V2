import React from "react";
import { Composition, staticFile } from "remotion";
import { WalkieTalkieShort, WALKIE_FPS, WALKIE_FRAMES } from "./episodes/WalkieTalkie";
import { DeclarativeEpisode, SceneManifest } from "./episodes/DeclarativeEpisode";

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="WalkieTalkieShort"
        component={WalkieTalkieShort}
        durationInFrames={WALKIE_FRAMES}
        fps={WALKIE_FPS}
        width={1080}
        height={1920}
      />
      <Composition
        id="Episode3D"
        component={DeclarativeEpisode}
        durationInFrames={900}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={{ slug: "demo" }}
        calculateMetadata={async ({ props }) => {
          try {
            const res = await fetch(staticFile(`ep/${props.slug}/scene.json`));
            if (res.ok) {
              const m = (await res.json()) as SceneManifest;
              return {
                durationInFrames: Math.max(30, m.durationInFrames || 900),
                fps: m.fps || 30,
                width: m.width || 1080,
                height: m.height || 1920,
              };
            }
          } catch {
            // fallback to defaults
          }
          return { durationInFrames: 900, fps: 30, width: 1080, height: 1920 };
        }}
      />
    </>
  );
};
