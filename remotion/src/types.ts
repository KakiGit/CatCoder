export interface SessionCompositionProps {
  sessionId: string;
  videoPath: string;
  webpageFrames: WebpageFrame[];
  opencodeLog: OpencodeInteraction[];
  durationInSeconds: number;
}

export interface WebpageFrame {
  timestamp: string;
  frame_number: number;
  filename: string;
  code_hash: string | null;
}

export interface OpencodeInteraction {
  timestamp: string;
  request: {
    prompt: string;
    context: Record<string, unknown>;
  };
  response: {
    content: string;
    code_changes: string | null;
  };
}

export interface Timeline {
  start_time: string;
  end_time: string;
  frames: WebpageFrame[];
}

export interface FrameInfo {
  frameNumber: number;
  timestamp: number;
  seconds: number;
}