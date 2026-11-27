// One component per segment key. Each renders inside a <Sequence> from the segment's start,
// so useCurrentFrame() and cue() are both relative to that start.
import type { FC } from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { cue, type Segment } from "./timeline";

export const BG = "#0e1117";
export const FONT = "Inter, Avenir Next, Helvetica Neue, sans-serif";
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

type SceneProps = { segment: Segment };

export const Placeholder: FC<SceneProps> = ({ segment }) => (
  <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", color: "#8b949e", fontFamily: FONT, fontSize: 48 }}>
    {segment.key}
  </AbsoluteFill>
);

const Intro: FC<SceneProps> = ({ segment }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const lift = spring({ frame: frame - cue(segment.key, "ours"), fps, config: { damping: 200 } });
  return (
    <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", fontFamily: FONT, color: "white" }}>
      <div style={{ fontSize: 120, fontWeight: 700, opacity: interpolate(frame, [0, 20], [0, 1], clamp), transform: `translateY(${-160 * lift}px)` }}>
        One question
      </div>
      <div style={{ position: "absolute", fontSize: 44, color: "#58a6ff", opacity: lift, transform: `translateY(${80 - 40 * lift}px)` }}>
        What does this video answer?
      </div>
    </AbsoluteFill>
  );
};

export const SCENES: Record<string, FC<SceneProps>> = {
  intro1: Intro,
};
