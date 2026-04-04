from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from typing import Optional
from pathlib import Path
import json
import logging
import asyncio
import aiohttp
import cv2
from datetime import datetime

from src.config import get_config
from src.video_types import VideoState

logger = logging.getLogger(__name__)


class SessionResponse(BaseModel):
    id: str
    state: str
    start_time: str
    end_time: Optional[str] = None
    duration: float
    button_count: int


class SessionListResponse(BaseModel):
    sessions: list[str]
    current: Optional[str] = None


class ConfigResponse(BaseModel):
    stream_url: str
    esp32cam_host: str


def create_app(workspace, session_manager, video_recorder=None):
    app = FastAPI(title="Button Coder Server", version="0.1.0")
    config = get_config()

    frontend_dist = Path("frontend/dist")
    frontend_assets = frontend_dist / "assets"

    if frontend_assets.exists():
        app.mount("/assets", StaticFiles(directory=str(frontend_assets)), name="assets")

    @app.get("/api/config", response_model=ConfigResponse)
    async def get_config_endpoint():
        stream_url = config.esp32cam.stream_url
        host = stream_url.split("//")[1].split("/")[0].split(":")[0]
        return ConfigResponse(
            stream_url=stream_url,
            esp32cam_host=host,
        )

    @app.get("/api/sessions", response_model=SessionListResponse)
    async def list_sessions():
        sessions = workspace.list_sessions()
        current = session_manager.get_current_session()
        return SessionListResponse(
            sessions=sessions,
            current=current.id if current else None,
        )

    @app.get("/api/sessions/current", response_model=Optional[SessionResponse])
    async def get_current_session():
        session = session_manager.get_current_session()
        if not session:
            return None
        return SessionResponse(
            id=session.id,
            state=session.state.value,
            start_time=session.start_time.isoformat(),
            end_time=session.end_time.isoformat() if session.end_time else None,
            duration=session.duration,
            button_count=len(session.button_events),
        )

    @app.post("/api/sessions/current/end")
    async def end_current_session():
        session = session_manager.get_current_session()
        if not session:
            raise HTTPException(status_code=404, detail="No active session")
        await session_manager.end_current_session()
        return {"status": "ended", "session_id": session.id}

    @app.get("/api/sessions/{session_id}")
    async def get_session(session_id: str):
        metadata = workspace.get_session_metadata(session_id)
        if not metadata:
            raise HTTPException(status_code=404, detail="Session not found")

        if "duration" not in metadata or metadata["duration"] is None:
            start_time = metadata.get("start_time")
            end_time = metadata.get("end_time")
            if start_time and end_time:
                start = datetime.fromisoformat(start_time)
                end = datetime.fromisoformat(end_time)
                metadata["duration"] = (end - start).total_seconds()
            else:
                metadata["duration"] = 0

        return metadata

    @app.get("/api/sessions/{session_id}/video")
    async def get_video(session_id: str):
        session_path = workspace.get_session_path(session_id)
        if not session_path:
            raise HTTPException(status_code=404, detail="Session not found")
        video_path = session_path / "video.mp4"
        if not video_path.exists():
            raise HTTPException(status_code=404, detail="Video not found")
        return FileResponse(video_path, media_type="video/mp4")

    @app.get("/api/sessions/{session_id}/opencode")
    async def get_opencode_log(session_id: str):
        session_path = workspace.get_session_path(session_id)
        if not session_path:
            raise HTTPException(status_code=404, detail="Session not found")
        log_path = session_path / "opencode.json"
        if not log_path.exists():
            return []
        with open(log_path) as f:
            return json.load(f)

    @app.get("/api/sessions/{session_id}/webpage/timeline")
    async def get_webpage_timeline(session_id: str):
        session_path = workspace.get_session_path(session_id)
        if not session_path:
            raise HTTPException(status_code=404, detail="Session not found")
        timeline_path = session_path / "webpage" / "timeline.json"
        if not timeline_path.exists():
            return {
                "session_id": session_id,
                "start_time": None,
                "end_time": None,
                "frames": [],
            }
        with open(timeline_path) as f:
            return json.load(f)

    @app.get("/api/sessions/{session_id}/webpage/frame/{frame_num}")
    async def get_webpage_frame(session_id: str, frame_num: int):
        session_path = workspace.get_session_path(session_id)
        if not session_path:
            raise HTTPException(status_code=404, detail="Session not found")
        frame_path = session_path / "webpage" / f"frame_{frame_num:05d}.png"
        if not frame_path.exists():
            raise HTTPException(status_code=404, detail="Frame not found")
        return FileResponse(frame_path, media_type="image/png")

    @app.get("/api/stream")
    async def proxy_stream():
        if not video_recorder:
            raise HTTPException(status_code=503, detail="Video recorder not available")

        async def stream_generator():
            while True:
                last_frame = video_recorder.buffer.get_last_frame()
                if last_frame is not None:
                    success, buffer = cv2.imencode(".jpg", last_frame)
                    if success:
                        yield (
                            b"--frame\r\n"
                            b"Content-Type: image/jpeg\r\n\r\n"
                            + buffer.tobytes()
                            + b"\r\n"
                        )
                await asyncio.sleep(0.033)  # ~30 fps

        return StreamingResponse(
            stream_generator(),
            media_type="multipart/x-mixed-replace; boundary=frame",
        )

    @app.api_route("/api/stream", methods=["HEAD"])
    async def check_stream():
        if video_recorder:
            logger.info(f"Video recorder state: {video_recorder.get_state()}")
        if video_recorder and video_recorder.get_state() == VideoState.BUFFERING:
            return {"status": "ok"}
        try:
            async with aiohttp.ClientSession() as client:
                timeout = aiohttp.ClientTimeout(total=3, sock_read=1)
                async with client.get(
                    config.esp32cam.stream_url, timeout=timeout
                ) as resp:
                    if resp.status != 200:
                        raise HTTPException(
                            status_code=503, detail="Stream unavailable"
                        )
                    await resp.content.read(100)
                    return {"status": "ok"}
        except asyncio.TimeoutError:
            logger.error("Stream check timeout")
            raise HTTPException(status_code=503, detail="Stream timeout")
        except aiohttp.ClientError as e:
            logger.error(f"Stream check error: {e}")
            raise HTTPException(status_code=503, detail="Stream unavailable")

    @app.get("/health")
    async def health():
        return {"status": "healthy"}

    @app.on_event("startup")
    async def startup():
        logger.info("Server starting up")

    @app.on_event("shutdown")
    async def shutdown():
        logger.info("Server shutting down")

    if frontend_dist.exists():

        @app.get("/")
        async def serve_index():
            index_path = frontend_dist / "index.html"
            if index_path.exists():
                return FileResponse(index_path)
            return {"status": "ok", "service": "button-coder"}

        @app.get("/{path:path}")
        async def serve_spa(path: str):
            file_path = frontend_dist / path
            if file_path.exists() and file_path.is_file():
                return FileResponse(file_path)
            index_path = frontend_dist / "index.html"
            if index_path.exists():
                return FileResponse(index_path)
            raise HTTPException(status_code=404, detail="Not found")
    else:

        @app.get("/")
        async def root():
            return {"status": "ok", "service": "button-coder"}

    return app
