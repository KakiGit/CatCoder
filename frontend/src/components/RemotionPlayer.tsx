import { useState, useEffect, useRef, useCallback } from 'react';
import { SessionVideo } from './remotion/SessionVideo';
import type { WebpageFrame, OpencodeInteraction } from './remotion/types';
import { Maximize, Minimize } from 'lucide-react';

interface Props {
  sessionId: string;
  videoUrl: string;
  webpageFrames: WebpageFrame[];
  opencodeLog: OpencodeInteraction[];
  durationInSeconds: number;
  sessionStartTime: string;
}

export function RemotionPlayer({
  sessionId,
  videoUrl,
  webpageFrames,
  opencodeLog,
  durationInSeconds,
  sessionStartTime,
}: Props) {
  const [currentSeconds, setCurrentSeconds] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [containerWidth, setContainerWidth] = useState(0);
  const [containerHeight, setContainerHeight] = useState(0);
  const fullscreenRef = useRef<HTMLDivElement>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);

  const measureRef = useCallback((node: HTMLDivElement | null) => {
    if (node) {
      const rect = node.getBoundingClientRect();
      setContainerWidth(rect.width);
      setContainerHeight(rect.height);
      
      const resizeObserver = new ResizeObserver((entries) => {
        for (const entry of entries) {
          setContainerWidth(entry.contentRect.width);
          setContainerHeight(entry.contentRect.height);
        }
      });
      resizeObserver.observe(node);
      
      return () => resizeObserver.disconnect();
    }
  }, []);

  useEffect(() => {
    if (!isPlaying) return;

    const interval = setInterval(() => {
      setCurrentSeconds((prev) => {
        if (prev >= durationInSeconds) {
          setIsPlaying(false);
          return prev;
        }
        return prev + 1 / 30;
      });
    }, 1000 / 30);

    return () => clearInterval(interval);
  }, [isPlaying, durationInSeconds]);

  useEffect(() => {
    const handleFullscreenChange = () => {
      setIsFullscreen(document.fullscreenElement === fullscreenRef.current);
    };
    document.addEventListener('fullscreenchange', handleFullscreenChange);
    return () => document.removeEventListener('fullscreenchange', handleFullscreenChange);
  }, []);

  const toggleFullscreen = useCallback(async () => {
    if (!fullscreenRef.current) return;
    if (!isFullscreen) {
      try {
        await fullscreenRef.current.requestFullscreen();
      } catch (e) {
        console.error('Fullscreen error:', e);
      }
    } else {
      try {
        await document.exitFullscreen();
      } catch (e) {
        console.error('Exit fullscreen error:', e);
      }
    }
  }, [isFullscreen]);

  if (!webpageFrames || webpageFrames.length === 0) {
    return (
      <div className="aspect-video bg-gray-900 rounded-lg flex items-center justify-center text-gray-500">
        No frames available
      </div>
    );
  }

  const progress = (currentSeconds / durationInSeconds) * 100;

  return (
    <div ref={fullscreenRef} className="bg-gray-900 rounded-lg">
      <div ref={measureRef} className="relative w-full aspect-video overflow-hidden">
        {containerWidth > 0 && containerHeight > 0 && (
          <SessionVideo
            sessionId={sessionId}
            videoUrl={videoUrl}
            webpageFrames={webpageFrames}
            opencodeLog={opencodeLog}
            durationInSeconds={durationInSeconds}
            currentSeconds={currentSeconds}
            containerWidth={containerWidth}
            containerHeight={containerHeight}
            videoRef={videoRef}
            isPlaying={isPlaying}
            sessionStartTime={sessionStartTime}
          />
        )}

        <div className="absolute bottom-0 left-0 right-0 bg-black/70 p-2 z-10">
          <div className="flex items-center gap-2">
            <button
              onClick={() => setIsPlaying(!isPlaying)}
              className="px-3 py-1 bg-blue-500 hover:bg-blue-600 text-white text-sm rounded"
            >
              {isPlaying ? 'Pause' : 'Play'}
            </button>
            <input
              type="range"
              min={0}
              max={durationInSeconds}
              step={0.1}
              value={currentSeconds}
              onChange={(e) => {
                setIsPlaying(false);
                setCurrentSeconds(parseFloat(e.target.value));
              }}
              className="flex-1"
            />
            <span className="text-white text-xs">
              {Math.floor(currentSeconds)}s / {Math.floor(durationInSeconds)}s
            </span>
            <button
              onClick={toggleFullscreen}
              className="p-1 hover:bg-gray-600 text-white rounded flex items-center"
              title={isFullscreen ? 'Exit fullscreen' : 'Fullscreen'}
            >
              {isFullscreen ? <Minimize className="w-4 h-4" /> : <Maximize className="w-4 h-4" />}
            </button>
          </div>
          <div className="w-full h-1 bg-gray-700 mt-1 rounded">
            <div
              className="h-full bg-blue-500 rounded transition-all"
              style={{ width: `${progress}%` }}
            />
          </div>
        </div>
      </div>
    </div>
  );
}