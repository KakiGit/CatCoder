import React from "react";
import { Composition } from "remotion";
import { SessionVideo } from "./SessionVideo";
import { SessionCompositionProps } from "./types";

const defaultProps: SessionCompositionProps = {
  sessionId: "demo",
  videoPath: "",
  webpageFrames: [],
  opencodeLog: [],
  durationInSeconds: 10,
};

export function RemotionRoot(): React.ReactElement {
  return (
    <>
      <Composition
        id="SessionVideo"
        component={SessionVideo}
        durationInFrames={300}
        fps={30}
        width={1920}
        height={1080}
        defaultProps={defaultProps}
      />
    </>
  );
}