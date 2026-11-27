import { AbsoluteFill, Audio, Sequence, staticFile, useCurrentFrame } from "remotion";
import { musicVolume } from "./duck";
import { BG, FONT, Placeholder, SCENES } from "./scenes";
import { TL } from "./timeline";

// Set to the file music.py wrote under public/, e.g. "audio/music.mp3". Leave null for voice only.
const MUSIC: string | null = null;

const Captions = () => {
  const frame = useCurrentFrame();
  const line = TL.captions.find(([from, to]) => frame >= from && frame < to);
  return (
    <AbsoluteFill style={{ justifyContent: "flex-end", alignItems: "center", paddingBottom: 56 }}>
      {line && (
        <div style={{ fontFamily: FONT, fontSize: 40, color: "white", background: "rgba(0,0,0,0.55)", padding: "8px 20px", borderRadius: 8 }}>
          {line[2]}
        </div>
      )}
    </AbsoluteFill>
  );
};

export const Film = () => (
  <AbsoluteFill style={{ background: BG }}>
    {TL.segments.map((s) => {
      const Scene = SCENES[s.key] ?? Placeholder;
      return (
        <Sequence key={s.key} from={s.start} durationInFrames={s.end - s.start}>
          <Scene segment={s} />
        </Sequence>
      );
    })}
    {TL.segments.map((s) => (
      <Sequence key={`vo-${s.key}`} from={s.voice}>
        <Audio src={staticFile(s.audio)} />
      </Sequence>
    ))}
    {MUSIC && <Audio src={staticFile(MUSIC)} volume={musicVolume} />}
    <Captions />
  </AbsoluteFill>
);
