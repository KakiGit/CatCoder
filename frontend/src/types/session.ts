export interface ButtonEvent {
  timestamp: string;
  button_id: string;
  action: string;
  session_id?: string;
}

export interface Session {
  id: string;
  start_time: string;
  end_time: string | null;
  state: string;
  button_events: ButtonEvent[];
  video_path: string | null;
  webpage_path: string | null;
  opencode_log: string | null;
  duration: number;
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

export interface WebpageTimeline {
  session_id: string;
  start_time: string;
  end_time: string;
  frames: Array<{
    timestamp: string;
    frame_number: number;
    filename: string;
    code_hash: string | null;
  }>;
}

export interface Config {
  stream_url: string;
  esp32cam_host: string;
}