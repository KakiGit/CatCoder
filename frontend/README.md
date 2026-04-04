# Button Coder Frontend

React-based dashboard for viewing live ESP32-CAM stream, session history, and Remotion compositions.

## Tech Stack

- **Vite** - Build tool and dev server
- **React 18** - UI framework
- **React Router** - SPA routing
- **Tailwind CSS** - Styling
- **TypeScript** - Type safety

## Development

```bash
# Install dependencies
npm install

# Start dev server (proxies API to localhost:8080)
npm run dev
```

Dev server runs at `http://localhost:5173`

## Production Build

```bash
# Build for production
npm run build

# Output in dist/
```

The Python backend serves `dist/` at `http://localhost:8080`

## Project Structure

```
frontend/
├── src/
│   ├── main.tsx           # Entry point
│   ├── App.tsx            # Router setup
│   ├── api/
│   │   └ client.ts        # API fetch functions
│   ├── types/
│   │   └ session.ts       # TypeScript interfaces
│   ├── hooks/
│   │   ├── useSessions.ts # Session list hook
│   │   └ useLiveStream.ts # Stream status hook
│   ├── components/
│   │   ├── LiveStream.tsx     # MJPEG viewer
│   │   ├── SessionCard.tsx    # Session preview
│   │   ├── SessionList.tsx    # Session grid
│   │   ├── SessionDetail.tsx  # Full session view
│   │   ├── Sidebar.tsx        # Navigation
│   │   └ RemotionPlayer.tsx   # Frame player
│   ├── pages/
│   │   ├── DashboardPage.tsx  # Main dashboard
│   │   ├── SessionsPage.tsx   # Sessions list
│   │   └ SessionDetailPage.tsx # Session detail
│   ├── lib/
│   │   └ utils.ts             # Helper functions
│   └── styles/
│       └ globals.css          # Tailwind imports
├── index.html             # HTML entry
├── package.json           # Dependencies
├── vite.config.ts         # Vite config
├── tsconfig.json          # TypeScript config
├── tailwind.config.js     # Tailwind config
└ postcss.config.js        # PostCSS config
└── dist/                  # Production build
```

## Components

### LiveStream

Displays MJPEG stream from ESP32-CAM with:
- Live indicator (red dot when connected)
- Reconnect button on disconnect
- Auto-reconnect every 5 seconds

### SessionCard

Preview card for each session:
- Thumbnail (video or first screenshot)
- Session ID and timestamp
- Duration and action count
- Click to view details

### SessionDetail

Full session view with:
- Video player
- Button events timeline
- Opencode interaction log
- Webpage frame viewer

### RemotionPlayer

Frame-based slideshow player:
- Play/pause controls
- Frame scrubbing
- Webpage screenshot sequence

## API Integration

All API calls use `/api` prefix, proxied in dev mode:

| Function | Endpoint |
|----------|----------|
| `fetchSessions()` | `GET /api/sessions` |
| `fetchSession(id)` | `GET /api/sessions/{id}` |
| `fetchOpencodeLog(id)` | `GET /api/sessions/{id}/opencode` |
| `fetchWebpageTimeline(id)` | `GET /api/sessions/{id}/webpage/timeline` |
| `getVideoUrl(id)` | `GET /api/sessions/{id}/video` |
| `getWebpageFrameUrl(id, n)` | `GET /api/sessions/{id}/webpage/frame/{n}` |

## Configuration

Vite config includes:
- API proxy to `localhost:8080`
- React plugin
- Build output to `dist/`

## Scripts

| Command | Description |
|---------|-------------|
| `npm run dev` | Start dev server |
| `npm run build` | Production build |
| `npm run preview` | Preview build locally |

## Notes

- MJPEG stream displayed as `<img>` element (native browser support)
- Video player uses native `<video>` element
- Remotion composition preview is simplified frame viewer
- Real-time updates would require WebSocket (not implemented)