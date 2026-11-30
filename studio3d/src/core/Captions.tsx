// Channel 2 Safe-Zone Kinetic Captions (default ON, Universal Safe Zone: x 6%-84%, y 13%-75%)
import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";

export type WordTiming = {
  word: string;
  start: number; // seconds
  end: number;   // seconds
};

type Props = {
  words: WordTiming[];
  enabled?: boolean;
};

/** Group words into punchy 2-3 word chunks so captions never wrap awkwardly or exit safe zones */
function buildChunks(words: WordTiming[]): { words: WordTiming[]; start: number; end: number }[] {
  const chunks: { words: WordTiming[]; start: number; end: number }[] = [];
  let cur: WordTiming[] = [];
  for (let i = 0; i < words.length; i++) {
    const w = words[i];
    cur.push(w);
    const charCount = cur.reduce((a, b) => a + b.word.length + 1, 0);
    const endsPunct = /[.!?,—:;]$/.test(w.word);
    if (cur.length >= 3 || charCount >= 16 || endsPunct || i === words.length - 1) {
      chunks.push({ words: cur, start: cur[0].start, end: cur[cur.length - 1].end });
      cur = [];
    }
  }
  return chunks;
}

export const Captions: React.FC<Props> = ({ words, enabled = true }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  if (!enabled || !words.length) return null;

  const t = frame / fps;
  const chunks = React.useMemo(() => buildChunks(words), [words]);
  const activeChunk = chunks.find((c) => t >= c.start - 0.04 && t <= c.end + 0.14);
  if (!activeChunk) return null;

  const scale = height / 1920;
  const isVertical = height > width;

  return (
    <AbsoluteFill
      style={{
        pointerEvents: "none",
        justifyContent: "flex-end",
        alignItems: "center",
        // Universal 9:16 Safe Zone: keep captions cleanly inside y: 65%-73% & left of right-hand TikTok/IG icons!
        paddingBottom: isVertical ? Math.round(height * 0.255) : Math.round(height * 0.09),
        paddingLeft: isVertical ? Math.round(width * 0.07) : Math.round(width * 0.12),
        paddingRight: isVertical ? Math.round(width * 0.17) : Math.round(width * 0.12),
      }}
    >
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          columnGap: `${Math.round(28 * scale)}px`,
          rowGap: `${Math.round(12 * scale)}px`,
          textAlign: "center",
          fontFamily: "'Montserrat', 'Arial Black', 'Impact', sans-serif",
          fontWeight: 900,
          fontSize: `${Math.round((isVertical ? 70 : 56) * scale)}px`,
          lineHeight: 1.12,
          letterSpacing: "0.01em",
          textTransform: "uppercase",
        }}
      >
        {activeChunk.words.map((w, idx) => {
          const isCurrent = t >= w.start - 0.03 && t <= w.end + 0.06;
          return (
            <span
              key={`${w.word}-${idx}`}
              style={{
                display: "inline-block",
                color: isCurrent ? "#FFD84D" : "#FFFFFF",
                transform: isCurrent ? "scale(1.09)" : "scale(1.0)",
                WebkitTextStroke: `${Math.round(5 * scale)}px #1A1320`,
                paintOrder: "stroke fill",
                textShadow: `0 ${Math.round(7 * scale)}px ${Math.round(14 * scale)}px rgba(15,10,20,0.65)`,
              }}
            >
              {w.word}
            </span>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
