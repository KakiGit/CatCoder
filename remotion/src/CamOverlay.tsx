import React from "react";
import { AbsoluteFill, Video, useCurrentFrame, interpolate } from "remotion";

interface Props {
  videoPath: string;
  width?: number;
  height?: number;
}

export const CamOverlay: React.FC<Props> = ({
  videoPath,
  width = 320,
  height = 180,
}) => {
  const frame = useCurrentFrame();

  const borderWidth = interpolate(
    frame,
    [0, 30, 60],
    [2, 3, 2],
    { extrapolateRight: "loop" }
  );

  const glowOpacity = interpolate(
    frame % 60,
    [0, 30, 60],
    [0.3, 0.6, 0.3],
    { extrapolateRight: "clamp" }
  );

  return (
    <div
      style={{
        width,
        height,
        borderRadius: 8,
        overflow: "hidden",
        boxShadow: `0 4px 12px rgba(0, 0, 0, 0.3), 0 0 20px rgba(255, 68, 68, ${glowOpacity})`,
        backgroundColor: "#000",
        border: `${borderWidth}px solid rgba(255, 68, 68, 0.8)`,
      }}
    >
      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center" }}>
        {videoPath ? (
          <Video
            src={videoPath}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
            muted
            startFrom={0}
          />
        ) : (
          <div
            style={{
              color: "#333",
              fontSize: 14,
              fontFamily: "monospace",
            }}
          >
            No video
          </div>
        )}
      </AbsoluteFill>

      <div
        style={{
          position: "absolute",
          top: 8,
          left: 8,
          display: "flex",
          alignItems: "center",
          gap: 4,
        }}
      >
        <div
          style={{
            width: 8,
            height: 8,
            borderRadius: 4,
            backgroundColor: "#ff4444",
            animation: "pulse 1s ease-in-out infinite",
          }}
        />
        <span
          style={{
            color: "white",
            fontFamily: "sans-serif",
            fontSize: 12,
            fontWeight: "bold",
            textShadow: "0 1px 2px rgba(0,0,0,0.5)",
          }}
        >
          CAM
        </span>
      </div>

      <div
        style={{
          position: "absolute",
          top: 8,
          right: 8,
          display: "flex",
          alignItems: "center",
          gap: 2,
          backgroundColor: "rgba(0,0,0,0.5)",
          padding: "2px 6px",
          borderRadius: 4,
        }}
      >
        <span
          style={{
            color: "rgba(255,255,255,0.7)",
            fontFamily: "monospace",
            fontSize: 10,
          }}
        >
          ESP32
        </span>
      </div>
    </div>
  );
};