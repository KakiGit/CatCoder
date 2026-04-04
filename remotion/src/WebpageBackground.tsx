import React from "react";
import {
  AbsoluteFill,
  useCurrentFrame,
  Sequence,
  interpolate,
  spring,
} from "remotion";
import { WebpageFrame } from "./types";
import { useVideoConfig } from "remotion";

interface Props {
  frames?: WebpageFrame[];
  framesBasePath?: string;
}

export const WebpageBackground: React.FC<Props> = ({
  frames,
  framesBasePath,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  if (!frames || frames.length === 0) {
    return (
      <AbsoluteFill style={{ backgroundColor: "#2a2a2a" }}>
        <div
          style={{
            color: "#666",
            fontSize: 48,
            fontFamily: "sans-serif",
            textAlign: "center",
            width: "100%",
            paddingTop: "40%",
          }}
        >
          Loading webpage...
        </div>
      </AbsoluteFill>
    );
  }

  const framesPerWebpage = 30;
  const frameIndex = Math.floor(frame / framesPerWebpage) % frames.length;
  const currentFrame = frames[frameIndex];

  const transitionProgress = spring({
    frame: frame % framesPerWebpage,
    fps,
    config: { damping: 100, stiffness: 200 },
  });

  const imageOpacity = interpolate(transitionProgress, [0, 0.3], [0, 1], {
    extrapolateRight: "clamp",
  });

  const scale = interpolate(transitionProgress, [0, 1], [1.02, 1], {
    extrapolateRight: "clamp",
  });

  const imagePath =
    framesBasePath && currentFrame.filename
      ? `${framesBasePath}/${currentFrame.filename}`
      : null;

  return (
    <AbsoluteFill style={{ justifyContent: "center", alignItems: "center" }}>
      {imagePath ? (
        <img
          src={imagePath}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "contain",
            opacity: imageOpacity,
            transform: `scale(${scale})`,
          }}
        />
      ) : (
        <div
          style={{
            width: "100%",
            height: "100%",
            backgroundColor: "#2a2a2a",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            color: "#444",
            fontFamily: "monospace",
          }}
        >
          Frame {currentFrame.frame_number}
        </div>
      )}

      {currentFrame.code_hash && (
        <div
          style={{
            position: "absolute",
            bottom: 10,
            left: 350,
            color: "white",
            fontFamily: "monospace",
            fontSize: 14,
            opacity: 0.5,
            backgroundColor: "rgba(0,0,0,0.5)",
            padding: "4px 8px",
            borderRadius: 4,
          }}
        >
          #{currentFrame.code_hash}
        </div>
      )}
    </AbsoluteFill>
  );
};