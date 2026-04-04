export interface WebpageFrame {
  timestamp: string;
  frame_number: number;
  filename: string;
  code_hash: string | null;
}

export interface ToolCall {
  name: string;
  status: string;
  title?: string;
  input_summary?: string;
}

export interface TokenUsage {
  input: number;
  output: number;
  reasoning: number;
}

export interface OpencodeInteraction {
  timestamp: string;
  assistant_timestamp?: string;
  request: {
    prompt: string;
    context: Record<string, unknown>;
  };
  response: {
    content: string;
    code_changes: string | null;
    reasoning?: string;
    tool_calls?: ToolCall[];
    tokens?: TokenUsage;
  };
}

export interface SessionCompositionProps {
  sessionId: string;
  videoUrl: string;
  webpageFrames: WebpageFrame[];
  opencodeLog: OpencodeInteraction[];
  durationInSeconds: number;
}