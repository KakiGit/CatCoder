import React, { MutableRefObject } from 'react';
import { SessionCompositionProps } from './types';
import { WebpageBackground } from './WebpageBackground';
import { CamOverlay } from './CamOverlay';
import { OpencodePanel } from './OpencodePanel';

interface ExtendedProps extends SessionCompositionProps {
  currentSeconds: number;
  containerWidth: number;
  containerHeight: number;
  videoRef?: MutableRefObject<HTMLVideoElement | null>;
  isPlaying?: boolean;
  sessionStartTime: string;
}

const BASE_WIDTH = 1920;
const BASE_HEIGHT = 1080;

export const SessionVideo: React.FC<ExtendedProps> = ({
  sessionId,
  videoUrl,
  webpageFrames,
  opencodeLog,
  currentSeconds,
  containerWidth,
  containerHeight,
  videoRef,
  isPlaying,
  sessionStartTime,
}) => {
  const scale = Math.max(0.1, Math.min(containerWidth / BASE_WIDTH, containerHeight / BASE_HEIGHT));

  return (
    <div
      style={{
        width: '100%',
        height: '100%',
        backgroundColor: '#1a1a1a',
        position: 'absolute',
        top: 0,
        left: 0,
        right: 0,
        bottom: 0,
        overflow: 'hidden',
      }}
    >
      <WebpageBackground
        sessionId={sessionId}
        frames={webpageFrames}
        currentSeconds={currentSeconds}
      />

      <div
        style={{
          position: 'absolute',
          top: 20 * scale,
          left: 20 * scale,
          zIndex: 10,
        }}
      >
        <CamOverlay
          videoUrl={videoUrl}
          currentSeconds={currentSeconds}
          videoRef={videoRef}
          scale={scale * 1.5}
          isPlaying={isPlaying}
        />
      </div>

      <OpencodePanel
        interactions={opencodeLog}
        currentSeconds={currentSeconds}
        scale={scale}
        sessionStartTime={sessionStartTime}
      />

      <div
        style={{
          position: 'absolute',
          top: 20 * scale,
          right: 20 * scale,
          color: 'white',
          fontFamily: 'monospace',
          fontSize: 24 * scale,
          opacity: 0.7,
          zIndex: 5,
        }}
      >
        {sessionId}
      </div>
    </div>
  );
};