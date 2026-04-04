import React, { useRef, useEffect, MutableRefObject, useState } from 'react';

interface Props {
  videoUrl: string;
  currentSeconds: number;
  videoRef?: MutableRefObject<HTMLVideoElement | null>;
  scale: number;
  isPlaying?: boolean;
}

export const CamOverlay: React.FC<Props> = ({
  videoUrl,
  currentSeconds,
  videoRef,
  scale,
  isPlaying,
}) => {
  const localVideoRef = useRef<HTMLVideoElement>(null);
  const ref = videoRef || localVideoRef;
  const [isLoaded, setIsLoaded] = useState(false);
  const [error, setError] = useState(false);
  const width = 320 * scale;
  const height = 180 * scale;

  useEffect(() => {
    const video = ref.current;
    if (!video) return;

    const handleLoadedData = () => {
      setIsLoaded(true);
    };

    const handleError = () => {
      setError(true);
    };

    video.addEventListener('loadeddata', handleLoadedData);
    video.addEventListener('error', handleError);

    return () => {
      video.removeEventListener('loadeddata', handleLoadedData);
      video.removeEventListener('error', handleError);
    };
  }, [ref]);

  useEffect(() => {
    if (ref.current && videoUrl && isLoaded) {
      const video = ref.current;
      const diff = Math.abs(video.currentTime - currentSeconds);
      if (diff > 0.5) {
        video.currentTime = currentSeconds;
      }
    }
  }, [currentSeconds, videoUrl, ref, isLoaded]);

  useEffect(() => {
    if (ref.current && videoUrl && isLoaded) {
      const video = ref.current;
      if (isPlaying) {
        video.play().catch(() => {});
      } else {
        video.pause();
      }
    }
  }, [isPlaying, videoUrl, ref, isLoaded]);

  return (
    <div
      style={{
        position: 'relative',
        width,
        height,
        borderRadius: 8 * scale,
        overflow: 'hidden',
        boxShadow: `0 ${4 * scale}px ${12 * scale}px rgba(0, 0, 0, 0.3)`,
        backgroundColor: '#000',
        border: `${2 * scale}px solid rgba(255, 68, 68, 0.8)`,
      }}
    >
      <div
        style={{
          width: '100%',
          height: '100%',
          display: 'flex',
          justifyContent: 'center',
          alignItems: 'center',
        }}
      >
        {videoUrl ? (
          <video
            ref={ref}
            src={videoUrl}
            style={{ width: '100%', height: '100%', objectFit: 'cover' }}
            muted
            playsInline
            preload="metadata"
          />
        ) : (
          <div
            style={{
              color: '#333',
              fontSize: 14 * scale,
              fontFamily: 'monospace',
            }}
          >
            No video
          </div>
        )}
        {error && (
          <div
            style={{
              position: 'absolute',
              top: '50%',
              left: '50%',
              transform: 'translate(-50%, -50%)',
              color: '#ff4444',
              fontSize: 10 * scale,
              fontFamily: 'monospace',
            }}
          >
            Video error
          </div>
        )}
      </div>

      <div
        style={{
          position: 'absolute',
          top: 8 * scale,
          left: 8 * scale,
          display: 'flex',
          alignItems: 'center',
          gap: 4 * scale,
        }}
      >
        <div
          style={{
            width: 8 * scale,
            height: 8 * scale,
            borderRadius: 4 * scale,
            backgroundColor: '#ff4444',
          }}
        />
        <span
          style={{
            color: 'white',
            fontFamily: 'sans-serif',
            fontSize: 12 * scale,
            fontWeight: 'bold',
            textShadow: `0 ${1 * scale}px ${2 * scale}px rgba(0,0,0,0.5)`,
          }}
        >
          CAM
        </span>
      </div>

      <div
        style={{
          position: 'absolute',
          top: 8 * scale,
          right: 8 * scale,
          display: 'flex',
          alignItems: 'center',
          gap: 2 * scale,
          backgroundColor: 'rgba(0,0,0,0.5)',
          padding: `${2 * scale}px ${6 * scale}px`,
          borderRadius: 4 * scale,
        }}
      >
        <span
          style={{
            color: 'rgba(255,255,255,0.7)',
            fontFamily: 'monospace',
            fontSize: 10 * scale,
          }}
        >
          ESP32
        </span>
      </div>
    </div>
  );
};