from src.config import get_config
from src.models import Session
from pathlib import Path
import aiofiles
import shutil
import logging
import json
import datetime

logger = logging.getLogger(__name__)


class Workspace:
    def __init__(self):
        self.config = get_config()
        self.root = Path(self.config.server.workspace).expanduser()
        self.root.mkdir(parents=True, exist_ok=True)

    def create_session_folder(self, session_id: str) -> Path:
        session_dir = self.root / session_id
        session_dir.mkdir(parents=True, exist_ok=True)

        (session_dir / "webpage").mkdir(exist_ok=True)

        logger.info(f"Created session folder: {session_dir}")
        return session_dir

    async def save_session_metadata(self, session: Session):
        session_dir = self.root / session.id
        metadata_path = session_dir / "metadata.json"

        data = session.model_dump()
        data["duration"] = session.duration

        async with aiofiles.open(metadata_path, "w") as f:
            await f.write(json.dumps(data, indent=2, default=str))

        logger.info(f"Saved session metadata: {metadata_path}")

    def get_session_path(self, session_id: str) -> Path | None:
        path = self.root / session_id
        return path if path.exists() else None

    def list_sessions(self) -> list[str]:
        return sorted(
            [d.name for d in self.root.iterdir() if d.is_dir()],
            reverse=True,
        )

    def cleanup_old_sessions(self):
        sessions = sorted(self.root.iterdir(), key=lambda x: x.name)
        while len(sessions) > self.config.session.max_sessions:
            oldest = sessions.pop(0)
            shutil.rmtree(oldest)
            logger.info(f"Cleaned up old session: {oldest}")

    def get_session_metadata(self, session_id: str) -> dict | None:
        metadata_path = self.root / session_id / "metadata.json"
        if not metadata_path.exists():
            return None

        with open(metadata_path) as f:
            return json.load(f)
