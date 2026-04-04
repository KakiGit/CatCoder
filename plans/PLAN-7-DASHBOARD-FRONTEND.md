# Feature: Dashboard Frontend

**Priority:** Medium  
**Dependencies:** All backend features  
**Estimated Effort:** Large

---

## Overview

React-based dashboard showing live stream from ESP32-CAM, session history, and Remotion video compositions.

---

## File Structure

```
button-coder/
└── frontend/
    ├── package.json
    ├── vite.config.ts
    ├── tsconfig.json
    ├── index.html
    ├── src/
    │   ├── main.tsx
    │   ├── App.tsx
    │   ├── components/
    │   │   ├── LiveStream.tsx
    │   │   ├── SessionList.tsx
    │   │   ├── SessionCard.tsx
    │   │   ├── SessionDetail.tsx
    │   │   ├── RemotionPlayer.tsx
    │   │   └── Sidebar.tsx
    │   ├── pages/
    │   │   ├── DashboardPage.tsx
    │   │   └── SessionPage.tsx
    │   ├── hooks/
    │   │   ├── useSessions.ts
    │   │   └── useLiveStream.ts
    │   ├── api/
    │   │   └── client.ts
    │   ├── types/
    │   │   └── session.ts
    │   └── styles/
    │   │   └── globals.css
    │   └── lib/
    │   │   └── utils.ts
    │   └── App.css
    └── dist/               # Built and served by Python server
```

---

## Backend API Endpoints

The Python server (FastAPI) must provide these endpoints:

```python
# In src/server.py
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
import json

def create_app(workspace, session_manager):
    app = FastAPI()
    
    # Mount frontend dist at root
    app.mount("/assets", StaticFiles(directory="frontend/dist/assets"), name="assets")
    
    # API routes
    @app.get("/api/sessions")
    async def list_sessions():
        sessions = workspace.list_sessions()
        result = []
        for session_id in sessions:
            session_path = workspace.root / session_id / "metadata.json"
            if session_path.exists():
                with open(session_path) as f:
                    result.append(json.load(f))
        return result
    
    @app.get("/api/sessions/{session_id}")
    async def get_session(session_id: str):
        session_path = workspace.root / session_id / "metadata.json"
        if not session_path.exists():
            raise HTTPException(404, "Session not found")
        with open(session_path) as f:
            return json.load(f)
    
    @app.get("/api/sessions/{session_id}/video")
    async def get_video(session_id: str):
        video_path = workspace.root / session_id / "video.mp4"
        if not video_path.exists():
            raise HTTPException(404, "Video not found")
        return FileResponse(video_path, media_type="video/mp4")
    
    @app.get("/api/sessions/{session_id}/opencode")
    async def get_opencode_log(session_id: str):
        log_path = workspace.root / session_id / "opencode.json"
        if not log_path.exists():
            raise HTTPException(404, "Opencode log not found")
        with open(log_path) as f:
            return json.load(f)
    
    @app.get("/api/sessions/{session_id}/webpage/timeline")
    async def get_webpage_timeline(session_id: str):
        timeline_path = workspace.root / session_id / "webpage" / "timeline.json"
        if not timeline_path.exists():
            raise HTTPException(404, "Timeline not found")
        with open(timeline_path) as f:
            return json.load(f)
    
    @app.get("/api/sessions/{session_id}/webpage/frame/{frame_num}")
    async def get_webpage_frame(session_id: str, frame_num: int):
        frame_path = workspace.root / session_id / "webpage" / f"frame_{frame_num:05d}.png"
        if not frame_path.exists():
            raise HTTPException(404, "Frame not found")
        return FileResponse(frame_path, media_type="image/png")
    
    @app.get("/api/stream")
    async def proxy_stream():
        """Proxy ESP32-CAM stream for frontend."""
        # This proxies the MJPEG stream from ESP32-CAM
        # Return streaming response
        pass
    
    @app.get("/api/current-session")
    async def get_current_session():
        return session_manager.get_current_session()
    
    @app.get("/")
    async def serve_index():
        return FileResponse("frontend/dist/index.html")
    
    @app.get("/{path:path}")
    async def serve_spa(path: str):
        """Serve SPA - return index.html for all routes."""
        file_path = Path("frontend/dist") / path
        if file_path.exists() and file_path.is_file():
            return FileResponse(file_path)
        return FileResponse("frontend/dist/index.html")
    
    return app
```

---

## package.json

```json
{
  "name": "button-coder-frontend",
  "version": "1.0.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc && vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "react": "^18.2.0",
    "react-dom": "^18.2.0",
    "react-router-dom": "^6.20.0",
    "@remotion/player": "^4.0.0",
    "date-fns": "^2.30.0",
    "lucide-react": "^0.294.0"
  },
  "devDependencies": {
    "@types/react": "^18.2.0",
    "@types/react-dom": "^18.2.0",
    "@vitejs/plugin-react": "^4.2.0",
    "typescript": "^5.3.0",
    "vite": "^5.0.0",
    "tailwindcss": "^3.3.0",
    "postcss": "^8.4.0",
    "autoprefixer": "^10.4.0"
  }
}
```

---

## Types (types/session.ts)

```typescript
export interface ButtonEvent {
  timestamp: string;
  button_id: string;
  action: string;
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
```

---

## API Client (api/client.ts)

```typescript
const API_BASE = '/api';

export async function fetchSessions(): Promise<Session[]> {
  const res = await fetch(`${API_BASE}/sessions`);
  if (!res.ok) throw new Error('Failed to fetch sessions');
  return res.json();
}

export async function fetchSession(id: string): Promise<Session> {
  const res = await fetch(`${API_BASE}/sessions/${id}`);
  if (!res.ok) throw new Error('Failed to fetch session');
  return res.json();
}

export async function fetchOpencodeLog(id: string): Promise<OpencodeInteraction[]> {
  const res = await fetch(`${API_BASE}/sessions/${id}/opencode`);
  if (!res.ok) throw new Error('Failed to fetch opencode log');
  return res.json();
}

export async function fetchWebpageTimeline(id: string): Promise<WebpageTimeline> {
  const res = await fetch(`${API_BASE}/sessions/${id}/webpage/timeline`);
  if (!res.ok) throw new Error('Failed to fetch timeline');
  return res.json();
}

export function getVideoUrl(id: string): string {
  return `${API_BASE}/sessions/${id}/video`;
}

export function getWebpageFrameUrl(id: string, frameNum: number): string {
  return `${API_BASE}/sessions/${id}/webpage/frame/${frameNum}`;
}

export async function fetchCurrentSession(): Promise<Session | null> {
  const res = await fetch(`${API_BASE}/current-session`);
  if (!res.ok) return null;
  return res.json();
}
```

---

## Components

### LiveStream.tsx

```tsx
import { useLiveStream } from '../hooks/useLiveStream';

export function LiveStream() {
  const { streamUrl, isLive, reconnect } = useLiveStream();
  
  return (
    <div className="relative rounded-lg overflow-hidden bg-black aspect-video">
      {isLive ? (
        <img
          src={streamUrl}
          alt="ESP32-CAM Live Stream"
          className="w-full h-full object-cover"
        />
      ) : (
        <div className="flex items-center justify-center h-full text-gray-500">
          <span>Stream unavailable</span>
        </div>
      )}
      
      <div className="absolute top-2 left-2 flex items-center gap-2">
        <div className={`w-2 h-2 rounded-full ${isLive ? 'bg-red-500 animate-pulse' : 'bg-gray-500'}`} />
        <span className="text-white text-sm font-medium">LIVE</span>
      </div>
      
      {!isLive && (
        <button
          onClick={reconnect}
          className="absolute bottom-2 right-2 px-3 py-1 bg-blue-500 text-white rounded"
        >
          Reconnect
        </button>
      )}
    </div>
  );
}
```

### SessionCard.tsx

```tsx
import { Session } from '../types/session';
import { formatDuration, formatDistanceToNow } from 'date-fns';
import { Play } from 'lucide-react';

interface Props {
  session: Session;
  onClick: () => void;
}

export function SessionCard({ session, onClick }: Props) {
  const thumbnailFrame = 0; // First frame
  
  return (
    <div
      onClick={onClick}
      className="bg-white rounded-lg shadow hover:shadow-md transition cursor-pointer"
    >
      <div className="aspect-video relative bg-gray-100 rounded-t-lg overflow-hidden">
        {session.video_path ? (
          <video
            src={`/api/sessions/${session.id}/video`}
            className="w-full h-full object-cover"
            muted
          />
        ) : (
          <img
            src={`/api/sessions/${session.id}/webpage/frame/0`}
            alt="Session preview"
            className="w-full h-full object-cover"
          />
        )}
        
        <div className="absolute inset-0 flex items-center justify-center opacity-0 hover:opacity-100 transition">
          <div className="bg-white/80 rounded-full p-2">
            <Play className="w-6 h-6" />
          </div>
        </div>
      </div>
      
      <div className="p-3">
        <div className="font-medium text-sm">{session.id}</div>
        <div className="text-xs text-gray-500">
          {formatDistanceToNow(new Date(session.start_time), { addSuffix: true })}
        </div>
        <div className="flex items-center gap-2 mt-1">
          <span className="text-xs text-gray-600">
            {formatDuration(session.duration * 1000)}
          </span>
          <span className="text-xs text-gray-600">
            {session.button_events.length} actions
          </span>
        </div>
      </div>
    </div>
  );
}
```

### SessionList.tsx

```tsx
import { useSessions } from '../hooks/useSessions';
import { SessionCard } from './SessionCard';
import { useNavigate } from 'react-router-dom';

export function SessionList() {
  const { sessions, loading, error } = useSessions();
  const navigate = useNavigate();
  
  if (loading) return <div>Loading sessions...</div>;
  if (error) return <div>Error: {error}</div>;
  
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
      {sessions.map(session => (
        <SessionCard
          key={session.id}
          session={session}
          onClick={() => navigate(`/session/${session.id}`)}
        />
      ))}
      
      {sessions.length === 0 && (
        <div className="col-span-full text-center text-gray-500 py-8">
          No sessions yet. Press a button to start!
        </div>
      )}
    </div>
  );
}
```

### SessionDetail.tsx

```tsx
import { useParams } from 'react-router-dom';
import { useSessions } from '../hooks/useSessions';
import { RemotionPlayer } from './RemotionPlayer';
import { fetchOpencodeLog, fetchWebpageTimeline } from '../api/client';
import { useEffect, useState } from 'react';
import { OpencodeInteraction, WebpageTimeline } from '../types/session';

export function SessionDetail() {
  const { id } = useParams<{ id: string }>();
  const { getSession } = useSessions();
  const session = getSession(id!);
  
  const [opencode, setOpencode] = useState<OpencodeInteraction[]>([]);
  const [timeline, setTimeline] = useState<WebpageTimeline | null>(null);
  
  useEffect(() => {
    if (id) {
      fetchOpencodeLog(id).then(setOpencode);
      fetchWebpageTimeline(id).then(setTimeline);
    }
  }, [id]);
  
  if (!session) return <div>Session not found</div>;
  
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Session {session.id}</h1>
      
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div>
          <h2 className="text-lg font-semibold mb-2">Remotion Video</h2>
          <RemotionPlayer sessionId={id!} />
        </div>
        
        <div className="space-y-4">
          <div>
            <h2 className="text-lg font-semibold mb-2">Button Events</h2>
            <div className="bg-gray-50 rounded p-3">
              {session.button_events.map((event, i) => (
                <div key={i} className="flex justify-between text-sm">
                  <span>{event.button_id}</span>
                  <span className="text-gray-500">{event.action}</span>
                  <span className="text-gray-400">
                    {new Date(event.timestamp).toLocaleTimeString()}
                  </span>
                </div>
              ))}
            </div>
          </div>
          
          <div>
            <h2 className="text-lg font-semibold mb-2">Opencode Interactions</h2>
            <div className="bg-gray-50 rounded p-3 max-h-64 overflow-auto">
              {opencode.map((interaction, i) => (
                <div key={i} className="mb-3 border-b pb-2">
                  <div className="text-sm font-medium">Prompt:</div>
                  <div className="text-sm text-gray-600">{interaction.request.prompt}</div>
                  <div className="text-sm font-medium mt-1">Response:</div>
                  <div className="text-sm text-gray-600">{interaction.response.content}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
```

### RemotionPlayer.tsx

```tsx
import { Player } from '@remotion/player';
import { SessionVideo } from '../../../remotion/src/Composition';

interface Props {
  sessionId: string;
}

export function RemotionPlayer({ sessionId }: Props) {
  const videoUrl = `/api/sessions/${sessionId}/video`;
  const timelineUrl = `/api/sessions/${sessionId}/webpage/timeline`;
  
  // Fetch composition data
  // This would need to match the Remotion composition format
  
  return (
    <div className="rounded-lg overflow-hidden bg-black aspect-video">
      <Player
        component={SessionVideo}
        durationInFrames={300}  // Get from session
        compositionWidth={1920}
        compositionHeight={1080}
        fps={30}
        style={{ width: '100%' }}
        inputProps={{
          videoUrl,
          sessionId,
        }}
      />
    </div>
  );
}
```

---

## Hooks

### useSessions.ts

```tsx
import { useState, useEffect } from 'react';
import { fetchSessions, Session } from '../api/client';

export function useSessions() {
  const [sessions, setSessions] = useState<Session[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  
  useEffect(() => {
    fetchSessions()
      .then(setSessions)
      .catch(err => setError(err.message))
      .finally(() => setLoading(false));
  }, []);
  
  const getSession = (id: string) => sessions.find(s => s.id === id);
  
  return { sessions, loading, error, getSession };
}
```

### useLiveStream.ts

```tsx
import { useState, useEffect } from 'react';
import { get_config } from '../api/client';  // Would need config endpoint

export function useLiveStream() {
  const [streamUrl, setStreamUrl] = useState('/api/stream');
  const [isLive, setIsLive] = useState(false);
  
  useEffect(() => {
    // Check stream status periodically
    const checkStream = async () => {
      try {
        const res = await fetch(streamUrl, { method: 'HEAD' });
        setIsLive(res.ok);
      } catch {
        setIsLive(false);
      }
    };
    
    checkStream();
    const interval = setInterval(checkStream, 5000);
    
    return () => clearInterval(interval);
  }, [streamUrl]);
  
  const reconnect = () => {
    // Force reconnection
    setIsLive(false);
    setTimeout(() => setIsLive(true), 1000);
  };
  
  return { streamUrl, isLive, reconnect };
}
```

---

## Pages

### DashboardPage.tsx

```tsx
import { LiveStream } from '../components/LiveStream';
import { SessionList } from '../components/SessionList';
import { Sidebar } from '../components/Sidebar';

export function DashboardPage() {
  return (
    <div className="flex h-screen">
      <Sidebar />
      
      <main className="flex-1 p-6 overflow-auto">
        <div className="max-w-6xl mx-auto space-y-6">
          <section>
            <h2 className="text-lg font-semibold mb-3">Live Stream</h2>
            <LiveStream />
          </section>
          
          <section>
            <h2 className="text-lg font-semibold mb-3">Recent Sessions</h2>
            <SessionList />
          </section>
        </div>
      </main>
    </div>
  );
}
```

---

## Tasks

- [ ] Initialize Vite + React + TypeScript project
- [ ] Setup Tailwind CSS
- [ ] Create `types/session.ts`
- [ ] Create `api/client.ts` with fetch functions
- [ ] Create `hooks/useSessions.ts`
- [ ] Create `hooks/useLiveStream.ts`
- [ ] Create `components/LiveStream.tsx`
- [ ] Create `components/SessionCard.tsx`
- [ ] Create `components/SessionList.tsx`
- [ ] Create `components/SessionDetail.tsx`
- [ ] Create `components/Sidebar.tsx`
- [ ] Create `pages/DashboardPage.tsx`
- [ ] Create `pages/SessionPage.tsx`
- [ ] Create `App.tsx` with routing
- [ ] Build and configure Python server to serve `dist/`
- [ ] Add WebSocket for real-time updates (optional)
- [ ] Test end-to-end with backend

---

## Build & Serve

```bash
# Build frontend
cd frontend
npm install
npm run build

# Python server serves from frontend/dist/
# See src/server.py for FastAPI routes
```

---

## Notes

- Frontend uses Vite for fast development
- Tailwind CSS for styling
- React Router for SPA routing
- MJPEG stream displayed as `<img>` element
- Remotion Player requires composition to be defined in remotion/ project
- Backend must serve both API and static files
- Consider WebSocket for real-time session updates