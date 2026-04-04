import { useState, useEffect } from 'react';
import { getVideoUrl, fetchWebpageTimeline } from '../api/client';
import type { WebpageTimeline } from '../types/session';

interface Props {
  sessionId: string;
}

export function RemotionPlayer({ sessionId }: Props) {
  const [timeline, setTimeline] = useState<WebpageTimeline | null>(null);
  const [currentFrame, setCurrentFrame] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchWebpageTimeline(sessionId)
      .then(setTimeline)
      .catch(() => setError('Failed to load timeline'));
  }, [sessionId]);

  useEffect(() => {
    if (!isPlaying || !timeline || timeline.frames.length === 0) return;

    const interval = setInterval(() => {
      setCurrentFrame((prev) => {
        if (prev >= timeline.frames.length - 1) {
          setIsPlaying(false);
          return prev;
        }
        return prev + 1;
      });
    }, 1000 / 30);

    return () => clearInterval(interval);
  }, [isPlaying, timeline]);

  if (error) {
    return (
      <div className="aspect-video bg-gray-900 rounded-lg flex items-center justify-center text-red-400">
        {error}
      </div>
    );
  }

  if (!timeline || timeline.frames.length === 0) {
    return (
      <div className="aspect-video bg-gray-900 rounded-lg flex items-center justify-center text-gray-500">
        No frames available
      </div>
    );
  }

  const totalFrames = timeline.frames.length;

  return (
    <div className="space-y-3">
      <div className="aspect-video bg-gray-900 rounded-lg overflow-hidden relative">
        <img
          src={`/api/sessions/${sessionId}/webpage/frame/${currentFrame}`}
          alt={`Frame ${currentFrame}`}
          className="w-full h-full object-contain"
        />

        <div className="absolute bottom-0 left-0 right-0 bg-black/70 p-2">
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
              max={totalFrames - 1}
              value={currentFrame}
              onChange={(e) => {
                setIsPlaying(false);
                setCurrentFrame(parseInt(e.target.value));
              }}
              className="flex-1"
            />
            <span className="text-white text-xs">
              {currentFrame + 1} / {totalFrames}
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}