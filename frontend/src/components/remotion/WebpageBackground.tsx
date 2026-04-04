import React from 'react';
import { WebpageFrame } from './types';

interface Props {
  sessionId: string;
  frames: WebpageFrame[];
  currentSeconds: number;
}

export const WebpageBackground: React.FC<Props> = ({
  sessionId,
  frames,
  currentSeconds,
}) => {
  if (!frames || frames.length === 0) {
    return (
      <div
        style={{
          position: 'absolute',
          top: 0,
          left: 0,
          right: 0,
          bottom: 0,
          backgroundColor: '#2a2a2a',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          color: '#666',
          fontSize: 48,
          fontFamily: 'sans-serif',
          zIndex: 1,
        }}
      >
        Loading webpage...
      </div>
    );
  }

  const frameIndex = Math.min(Math.floor(currentSeconds), frames.length - 1);
  const currentFrame = frames[frameIndex];

  const imageUrl = `/api/sessions/${sessionId}/webpage/frame/${currentFrame.frame_number}`;

  return (
    <div
      style={{
        position: 'absolute',
        top: 0,
        left: 0,
        right: 0,
        bottom: 0,
        display: 'flex',
        justifyContent: 'center',
        alignItems: 'center',
        zIndex: 1,
      }}
    >
      <img
        src={imageUrl}
        alt={`Frame ${currentFrame.frame_number}`}
        style={{
          width: '100%',
          height: '100%',
          objectFit: 'contain',
        }}
      />
    </div>
  );
};