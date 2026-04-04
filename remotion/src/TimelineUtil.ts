import { WebpageFrame, OpencodeInteraction, FrameInfo } from "./types";

export function getFrameAtTimestamp(
  frames: WebpageFrame[],
  timestamp: string
): WebpageFrame | undefined {
  const targetTime = new Date(timestamp).getTime();
  
  for (let i = frames.length - 1; i >= 0; i--) {
    const frameTime = new Date(frames[i].timestamp).getTime();
    if (frameTime <= targetTime) {
      return frames[i];
    }
  }
  
  return frames[0];
}

export function getInteractionAtFrame(
  interactions: OpencodeInteraction[],
  frame: number,
  fps: number = 30,
  interactionDuration: number = 150
): OpencodeInteraction | undefined {
  if (!interactions || interactions.length === 0) return undefined;
  
  const index = Math.floor(frame / interactionDuration) % interactions.length;
  return interactions[index];
}

export function calculateDurationInFrames(
  startTime: string,
  endTime: string,
  fps: number = 30
): number {
  const start = new Date(startTime).getTime();
  const end = new Date(endTime).getTime();
  const durationSeconds = (end - start) / 1000;
  return Math.ceil(durationSeconds * fps);
}

export function getFrameInfo(frame: number, fps: number = 30): FrameInfo {
  return {
    frameNumber: frame,
    timestamp: (frame / fps) * 1000,
    seconds: frame / fps,
  };
}

export function timestampToFrame(
  timestamp: string,
  startTimestamp: string,
  fps: number = 30
): number {
  const start = new Date(startTimestamp).getTime();
  const current = new Date(timestamp).getTime();
  const diffMs = current - start;
  return Math.floor((diffMs / 1000) * fps);
}

export function frameToTimestamp(
  frame: number,
  startTimestamp: string,
  fps: number = 30
): string {
  const start = new Date(startTimestamp).getTime();
  const diffMs = (frame / fps) * 1000;
  return new Date(start + diffMs).toISOString();
}

export function formatDuration(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  const ms = Math.floor((seconds % 1) * 100);
  return `${mins.toString().padStart(2, "0")}:${secs.toString().padStart(2, "0")}.${ms.toString().padStart(2, "0")}`;
}

export function syncFramesWithInteractions(
  frames: WebpageFrame[],
  interactions: OpencodeInteraction[]
): Map<string, WebpageFrame[]> {
  const frameMap = new Map<string, WebpageFrame[]>();
  
  if (!interactions || interactions.length === 0 || !frames || frames.length === 0) {
    return frameMap;
  }
  
  for (const interaction of interactions) {
    const relevantFrames: WebpageFrame[] = [];
    const interactionTime = new Date(interaction.timestamp).getTime();
    
    for (const frame of frames) {
      const frameTime = new Date(frame.timestamp).getTime();
      if (frameTime <= interactionTime) {
        relevantFrames.push(frame);
      }
    }
    
    frameMap.set(interaction.timestamp, relevantFrames);
  }
  
  return frameMap;
}