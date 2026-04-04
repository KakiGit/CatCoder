# Feature: Remotion Video Composition

**Priority:** Medium  
**Dependencies:** Video Recording, Dashboard Frontend  
**Estimated Effort:** Large

---

## Overview

Compose session recordings into a single Remotion video with ESP32-CAM overlay and opencode interaction panel.

---

## File Structure

```
button-coder/
└── remotion/
    ├── package.json
    ├── remotion.config.ts
    ├── tsconfig.json
    ├── src/
    │   ├── index.ts                  # Register compositions
    │   ├── Composition.tsx           # Main composition
    │   ├── SessionVideo.tsx          # Full video composition
    │   ├── WebpageBackground.tsx     # Webpage screenshots
    │   ├── CamOverlay.tsx            # ESP32-CAM video overlay
    │   ├── OpencodePanel.tsx         # Opencode interaction panel
    │   ├── TimelineUtil.ts           # Utility for timelines
    │   └── types.ts                  # Remotion types
    └── render.ts                     # Render script
```

---

## Dependencies

```
remotion>=4.0.0
@remotion/player>=4.0.0
@remotion/cli>=4.0.0
react>=18.0.0
```

---

## Video Layout

```
+------------------------------------------+
|  [CAM OVERLAY - 320x180]                 |
|                                          |
|                                          |
|                           [OPENCODE      |
|                            PANEL         |
|                            400x300]      |
|                                          |
|          WEBPAGE BACKGROUND              |
|          (Full 1920x1080)                |
+------------------------------------------+
```

Coordinates:
- CAM Overlay: top-left (0, 0) → (320, 180)
- Opencode Panel: bottom-right (1520, 780) → (1920, 1080)

---

## Types (src/types.ts)

```typescript
export interface SessionCompositionProps {
  sessionId: string;
  videoUrl: string;
  timelineUrl: string;
  opencodeLogUrl: string;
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
```

---

## Composition Registration (src/index.ts)

```typescript
import { registerRoot } from 'remotion';
import { SessionVideo } from './Composition';

registerRoot(() => {
  return (
    <Composition
      id="SessionVideo"
      component={SessionVideo}
      durationInFrames={300}
      fps={30}
      width={1920}
      height={1080}
      defaultProps={{
        sessionId: '',
        videoUrl: '',
        timelineUrl: '',
        opencodeLogUrl: '',
        durationInSeconds: 10,
      }}
    />
  );
});
```

---

## Main Composition (src/Composition.tsx)

```typescript
import React from 'react';
import { Composition } from 'remotion';
import { SessionVideo } from './SessionVideo';

export function RemotionRoot() {
  return (
    <>
      <Composition
        id="SessionVideo"
        component={SessionVideo}
        durationInFrames={300}
        fps={30}
        width={1920}
        height={1080}
        defaultProps={{
          sessionId: 'demo',
          videoUrl: '/api/sessions/demo/video',
          webpageFrames: [],
          opencodeLog: [],
        }}
      />
    </>
  );
}
```

---

## SessionVideo.tsx

```typescript
import React from 'react';
import {
  AbsoluteFill,
  Sequence,
  useCurrentFrame,
  useVideoConfig,
  interpolate,
  spring,
} from 'remotion';
import { WebpageBackground } from './WebpageBackground';
import { CamOverlay } from './CamOverlay';
import { OpencodePanel } from './OpencodePanel';
import { SessionCompositionProps } from './types';

export const SessionVideo: React.FC<SessionCompositionProps> = ({
  sessionId,
  videoUrl,
  timelineUrl,
  opencodeLogUrl,
  durationInSeconds,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  
  // Fade in at start
  const opacity = interpolate(frame, [0, 30], [0, 1], {
    extrapolateRight: 'clamp',
  });
  
  return (
    <AbsoluteFill style={{ backgroundColor: '#1a1a1a', opacity }}>
      {/* Background: Webpage screenshots */}
      <WebpageBackground sessionId={sessionId} />
      
      {/* Overlay: ESP32-CAM video */}
      <Sequence from={0} durationInFrames={durationInFrames}>
        <AbsoluteFill style={{ justifyContent: 'flex-start', alignItems: 'flex-start' }}>
          <CamOverlay videoUrl={videoUrl} />
        </AbsoluteFill>
      </Sequence>
      
      {/* Overlay: Opencode panel */}
      <OpencodePanel sessionId={sessionId} />
      
      {/* Timestamp overlay */}
      <AbsoluteFill style={{ justifyContent: 'flex-end', alignItems: 'flex-start' }}>
        <div style={{
          position: 'absolute',
          top: 20,
          right: 20,
          color: 'white',
          fontFamily: 'monospace',
          fontSize: 24,
          opacity: 0.7,
        }}>
          {sessionId}
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
```

---

## WebpageBackground.tsx

```typescript
import React from 'react';
import { AbsoluteFill, useCurrentFrame, interpolate, Sequence } from 'remotion';
import { WebpageFrame } from './types';

interface Props {
  sessionId: string;
  frames?: WebpageFrame[];
}

export const WebpageBackground: React.FC<Props> = ({ sessionId, frames }) => {
  const frame = useCurrentFrame();
  
  // If frames provided, cycle through them
  // Otherwise, just show a placeholder
  
  if (!frames || frames.length === 0) {
    return (
      <AbsoluteFill style={{ backgroundColor: '#2a2a2a' }}>
        <div style={{
          color: '#666',
          fontSize: 48,
          fontFamily: 'sans-serif',
          textAlign: 'center',
          width: '100%',
          paddingTop: '40%',
        }}>
          Loading webpage...
        </div>
      </AbsoluteFill>
    );
  }
  
  // Determine which frame to show based on current video frame
  const frameIndex = Math.floor(frame / 30) % frames.length; // 30 fps, 1 frame per second
  const currentFrame = frames[frameIndex];
  
  const imageUrl = `/api/sessions/${sessionId}/webpage/frame/${currentFrame.frame_number}`;
  
  return (
    <AbsoluteFill style={{ justifyContent: 'center', alignItems: 'center' }}>
      <img
        src={imageUrl}
        style={{
          width: '100%',
          height: '100%',
          objectFit: 'contain',
        }}
      />
      
      {/* Code hash indicator */}
      {currentFrame.code_hash && (
        <div style={{
          position: 'absolute',
          bottom: 10,
          left: 350,
          color: 'white',
          fontFamily: 'monospace',
          fontSize: 14,
          opacity: 0.5,
        }}>
          #{currentFrame.code_hash}
        </div>
      )}
    </AbsoluteFill>
  );
};
```

---

## CamOverlay.tsx

```typescript
import React from 'react';
import { AbsoluteFill, Video } from 'remotion';

interface Props {
  videoUrl: string;
}

export const CamOverlay: React.FC<Props> = ({ videoUrl }) => {
  return (
    <div style={{
      width: 320,
      height: 180,
      borderRadius: 8,
      overflow: 'hidden',
      boxShadow: '0 4px 12px rgba(0, 0, 0, 0.3)',
      backgroundColor: '#000',
    }}>
      {/* Note: Remotion Video component requires local file paths */}
      {/* For remote videos, we need to use OffthreadVideo or custom solution */}
      
      <AbsoluteFill style={{ justifyContent: 'center', alignItems: 'center' }}>
        {videoUrl ? (
          <Video
            src={videoUrl}
            style={{ width: '100%', height: '100%', objectFit: 'cover' }}
            muted
          />
        ) : (
          <div style={{ color: '#333', fontSize: 14 }}>
            No video
          </div>
        )}
      </AbsoluteFill>
      
      {/* Live indicator */}
      <div style={{
        position: 'absolute',
        top: 8,
        left: 8,
        display: 'flex',
        alignItems: 'center',
        gap: 4,
      }}>
        <div style={{
          width: 8,
          height: 8,
          borderRadius: 4,
          backgroundColor: '#ff4444',
        }} />
        <span style={{
          color: 'white',
          fontFamily: 'sans-serif',
          fontSize: 12,
          fontWeight: 'bold',
        }}>
          CAM
        </span>
      </div>
    </div>
  );
};
```

---

## OpencodePanel.tsx

```typescript
import React from 'react';
import { AbsoluteFill, useCurrentFrame, interpolate, spring } from 'remotion';
import { OpencodeInteraction } from './types';

interface Props {
  sessionId: string;
  interactions?: OpencodeInteraction[];
}

export const OpencodePanel: React.FC<Props> = ({ sessionId, interactions }) => {
  const frame = useCurrentFrame();
  
  // Calculate which interaction to show
  // Each interaction gets ~5 seconds (150 frames at 30fps)
  const interactionIndex = Math.floor(frame / 150) % (interactions?.length || 1);
  const currentInteraction = interactions?.[interactionIndex];
  
  // Text animation
  const textOpacity = spring({
    frame: frame % 150,
    fps: 30,
    config: { damping: 100 },
  });
  
  return (
    <div style={{
      position: 'absolute',
      right: 20,
      bottom: 20,
      width: 400,
      height: 300,
      backgroundColor: 'rgba(30, 30, 30, 0.9)',
      borderRadius: 8,
      boxShadow: '0 4px 12px rgba(0, 0, 0, 0.3)',
      fontFamily: 'monospace',
      fontSize: 12,
      color: 'white',
      padding: 12,
      overflow: 'hidden',
    }}>
      {/* Header */}
      <div style={{
        borderBottom: '1px solid rgba(255,255,255,0.1)',
        paddingBottom: 8,
        marginBottom: 8,
        fontSize: 14,
        fontWeight: 'bold',
        color: '#4ade80',
      }}>
        Opencode
      </div>
      
      {/* Content */}
      {currentInteraction ? (
        <div style={{ opacity: textOpacity }}>
          <div style={{ marginBottom: 8 }}>
            <span style={{ color: '#60a5fa' }}>→ Prompt:</span>
            <div style={{ 
              fontSize: 11, 
              color: '#a0a0a0',
              marginTop: 4,
              lineHeight: 1.4,
            }}>
              {currentInteraction.request.prompt.slice(0, 200)}...
            </div>
          </div>
          
          <div>
            <span style={{ color: '#f472b6' }}>← Response:</span>
            <div style={{ 
              fontSize: 11, 
              color: '#a0a0a0',
              marginTop: 4,
              lineHeight: 1.4,
            }}>
              {currentInteraction.response.content.slice(0, 300)}...
            </div>
          </div>
        </div>
      ) : (
        <div style={{ color: '#666' }}>
          No interactions recorded
        </div>
      )}
      
      {/* Footer */}
      <div style={{
        position: 'absolute',
        bottom: 8,
        right: 8,
        fontSize: 10,
        color: 'rgba(255,255,255,0.3)',
      }}>
        {interactionIndex + 1}/{interactions?.length || 0}
      </div>
    </div>
  );
};
```

---

## Render Script (render.ts)

```typescript
import { render } from '@remotion/renderer';
import { bundle } from '@remotion/bundler';
import path from 'path';

async function renderSessionVideo(sessionId: string, outputPath: string) {
  // Bundle the Remotion project
  const bundled = await bundle({
    entryPoint: path.join(__dirname, 'src', 'index.ts'),
  });
  
  // Render the video
  await render({
    serveUrl: bundled,
    compositionId: 'SessionVideo',
    outputLocation: outputPath,
    inputProps: {
      sessionId,
      videoUrl: `/path/to/workspace/${sessionId}/video.mp4`,
      // ... other props
    },
    frameRange: [0, 300],  // Calculate from session duration
    fps: 30,
    width: 1920,
    height: 1080,
  });
  
  console.log(`Rendered: ${outputPath}`);
}

// Called from Python backend
const sessionId = process.argv[2];
const outputPath = process.argv[3] || `./output/${sessionId}.mp4`;

renderSessionVideo(sessionId, outputPath);
```

---

## Python Integration

Call render from Python after session ends:

```python
# In src/video_recorder.py or new remotion_renderer.py

import subprocess
from pathlib import Path

async def render_remotion_video(session_id: str, workspace_path: Path):
    """Render Remotion video for a session."""
    output_path = workspace_path / session_id / "remotion.mp4"
    
    subprocess.run([
        'npx',
        'ts-node',
        'remotion/render.ts',
        session_id,
        str(output_path)
    ], cwd='remotion', check=True)
    
    return output_path

# Add to session end handler
async def on_session_end(session):
    # ... existing code ...
    
    # Render Remotion video
    await render_remotion_video(session.id, self.workspace.root)
```

---

## Tasks

- [ ] Initialize Remotion project (`npx create-video`)
- [ ] Create `src/types.ts` with composition props
- [ ] Create `src/Composition.tsx` with composition registration
- [ ] Create `src/SessionVideo.tsx` as main component
- [ ] Create `src/WebpageBackground.tsx` with frame cycling
- [ ] Create `src/CamOverlay.tsx` with video display
- [ ] Create `src/OpencodePanel.tsx` with text animation
- [ ] Create `src/TimelineUtil.ts` for timeline utilities
- [ ] Create `render.ts` for batch rendering
- [ ] Integrate with Python backend for auto-render
- [ ] Test with actual session data
- [ ] Optimize for rendering performance
- [ ] Add error handling for missing assets

---

## Testing

```bash
# Start Remotion Studio
cd remotion
npm run studio

# Preview composition
# Open http://localhost:3000 in browser

# Render video
npx remotion render SessionVideo out.mp4
```

---

## Notes

- Remotion Video component requires local file paths (not URLs)
- May need to copy video assets to remotion folder before rendering
- Consider using `OffthreadVideo` for remote videos
- Text animation should be subtle and readable
- Background webpage changes should sync with opencode interactions
- Render time depends on video duration
- Consider caching rendered videos
- May need to handle different aspect ratios for webpage screenshots

---

## Handling Remote Videos

Remotion doesn't natively support remote video URLs. Options:

1. **Copy locally before render:**
   ```python
   # Copy ESP32-CAM video to remotion folder
   shutil.copy(video_path, 'remotion/assets/video.mp4')
   ```

2. **Use absolute file paths:**
   ```typescript
   <Video src="/absolute/path/to/video.mp4" />
   ```

3. **Use sequence of images:**
   - Convert video to PNG sequence
   - Use `<Img>` with `Sequence` component

---

## Alternative: Pre-recorded Composition

If rendering is slow, create composition JSON and render later:

```python
# Generate composition data
composition_data = {
    "sessionId": session_id,
    "videoFrames": frames,
    "webpageFrames": webpage_frames,
    "opencodeLog": opencode_log,
    "duration": duration,
}

# Save to session folder
with open(session_path / "composition.json", 'w') as f:
    json.dump(composition_data, f)

# Dashboard can use composition data for Remotion Player
```