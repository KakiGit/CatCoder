import React from "react";
import {
  AbsoluteFill,
  Sequence,
  useCurrentFrame,
  useVideoConfig,
  interpolate,
} from "remotion";
import { WebpageBackground } from "./WebpageBackground";
import { CamOverlay } from "./CamOverlay";
import { OpencodePanel } from "./OpencodePanel";
import { SessionCompositionProps } from "./types";

export const SessionVideo: React.FC<SessionCompositionProps> = ({
  sessionId,
  videoPath,
  webpageFrames,
  opencodeLog,
  durationInSeconds,
}) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  const opacity = interpolate(frame, [0, 30], [0, 1], {
    extrapolateRight: "clamp",
  });

  const calculatedDurationInFrames = durationInSeconds
    ? durationInSeconds * 30
    : durationInFrames;

  return (
    <AbsoluteFill style={{ backgroundColor: "#1a1a1a", opacity }}>
      <WebpageBackground frames={webpageFrames} />

      <Sequence from={0} durationInFrames={calculatedDurationInFrames}>
        <AbsoluteFill
          style={{ justifyContent: "flex-start", alignItems: "flex-start" }}
        >
          <CamOverlay videoPath={videoPath} />
        </AbsoluteFill>
      </Sequence>

      <OpencodePanel interactions={opencodeLog} />

      <AbsoluteFill
        style={{ justifyContent: "flex-end", alignItems: "flex-start" }}
      >
        <div
          style={{
            position: "absolute",
            top: 20,
            right: 20,
            color: "white",
            fontFamily: "monospace",
            fontSize: 24,
            opacity: 0.7,
          }}
        >
          {sessionId}
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};