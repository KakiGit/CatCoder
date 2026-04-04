import React from "react";
import {
  AbsoluteFill,
  useCurrentFrame,
  interpolate,
  spring,
  useVideoConfig,
} from "remotion";
import { OpencodeInteraction } from "./types";

interface Props {
  interactions?: OpencodeInteraction[];
}

export const OpencodePanel: React.FC<Props> = ({ interactions }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const interactionDuration = 150;
  const interactionIndex = Math.floor(
    frame / interactionDuration
  ) % Math.max(interactions?.length || 1, 1);
  const currentInteraction = interactions?.[interactionIndex];

  const frameInInteraction = frame % interactionDuration;
  const progress = spring({
    frame: frameInInteraction,
    fps,
    config: { damping: 100, stiffness: 200 },
  });

  const textOpacity = interpolate(progress, [0, 0.2], [0, 1], {
    extrapolateRight: "clamp",
  });

  const slideX = interpolate(progress, [0, 1], [50, 0], {
    extrapolateRight: "clamp",
  });

  const promptLines = currentInteraction?.request.prompt
    ? currentInteraction.request.prompt.split("\n").slice(0, 5)
    : [];
  const promptText = promptLines.join("\n").slice(0, 200);

  const responseLines = currentInteraction?.response.content
    ? currentInteraction.response.content.split("\n").slice(0, 8)
    : [];
  const responseText = responseLines.join("\n").slice(0, 350);

  return (
    <div
      style={{
        position: "absolute",
        right: 20,
        bottom: 20,
        width: 400,
        height: 300,
        backgroundColor: "rgba(30, 30, 30, 0.95)",
        borderRadius: 8,
        boxShadow: "0 4px 20px rgba(0, 0, 0, 0.4)",
        fontFamily: "monospace",
        fontSize: 12,
        color: "white",
        padding: 12,
        overflow: "hidden",
        border: "1px solid rgba(255,255,255,0.1)",
      }}
    >
      <div
        style={{
          borderBottom: "1px solid rgba(255,255,255,0.1)",
          paddingBottom: 8,
          marginBottom: 8,
          fontSize: 14,
          fontWeight: "bold",
          color: "#4ade80",
          display: "flex",
          alignItems: "center",
          gap: 6,
        }}
      >
        <span
          style={{
            width: 8,
            height: 8,
            borderRadius: 4,
            backgroundColor: "#4ade80",
          }}
        />
        Opencode
      </div>

      {currentInteraction ? (
        <div
          style={{
            opacity: textOpacity,
            transform: `translateX(${slideX}px)`,
          }}
        >
          <div style={{ marginBottom: 10 }}>
            <span style={{ color: "#60a5fa", fontWeight: "bold" }}>
              Prompt:
            </span>
            <div
              style={{
                fontSize: 11,
                color: "#a0a0a0",
                marginTop: 4,
                lineHeight: 1.5,
                whiteSpace: "pre-wrap",
                wordBreak: "break-word",
              }}
            >
              {promptText}
              {currentInteraction.request.prompt.length > 200 && "..."}
            </div>
          </div>

          <div>
            <span style={{ color: "#f472b6", fontWeight: "bold" }}>
              Response:
            </span>
            <div
              style={{
                fontSize: 11,
                color: "#a0a0a0",
                marginTop: 4,
                lineHeight: 1.5,
                whiteSpace: "pre-wrap",
                wordBreak: "break-word",
              }}
            >
              {responseText}
              {currentInteraction.response.content.length > 350 && "..."}
            </div>
          </div>

          {currentInteraction.response.code_changes && (
            <div
              style={{
                marginTop: 8,
                padding: "4px 8px",
                backgroundColor: "rgba(74, 222, 128, 0.1)",
                borderRadius: 4,
                borderLeft: "3px solid #4ade80",
              }}
            >
              <span style={{ color: "#4ade80", fontSize: 10 }}>
                Code changes detected
              </span>
            </div>
          )}
        </div>
      ) : (
        <div
          style={{
            color: "#666",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            height: "80%",
          }}
        >
          No interactions recorded
        </div>
      )}

      <div
        style={{
          position: "absolute",
          bottom: 8,
          right: 8,
          fontSize: 10,
          color: "rgba(255,255,255,0.3)",
        }}
      >
        {interactionIndex + 1}/{interactions?.length || 0}
      </div>

      <div
        style={{
          position: "absolute",
          bottom: 8,
          left: 12,
          fontSize: 10,
          color: "rgba(255,255,255,0.3)",
        }}
      >
        {currentInteraction?.timestamp
          ? new Date(currentInteraction.timestamp).toLocaleTimeString()
          : ""}
      </div>
    </div>
  );
};