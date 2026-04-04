from src.opencode_types import OpencodeRequest, OpencodeResponse
from src.workspace import Workspace
from src.opencode_client import OpencodeClient
import asyncio
from datetime import datetime
import logging
import json

logger = logging.getLogger(__name__)


class PromptQueue:
    def __init__(self, workspace: Workspace):
        self._queue: asyncio.Queue[OpencodeRequest] = asyncio.Queue()
        self._processing = False
        self._workspace = workspace
        self._pending_results: dict[str, asyncio.Future] = {}
        self._previous_prompts: dict[str, list[str]] = {}

    async def enqueue(self, request: OpencodeRequest) -> asyncio.Future:
        future = asyncio.get_event_loop().create_future()
        self._pending_results[request.session_id] = future
        await self._queue.put(request)
        logger.info(f"Queued prompt for session {request.session_id}")
        return future

    async def start_processing(self, client: OpencodeClient):
        self._processing = True
        while self._processing:
            try:
                request = await asyncio.wait_for(self._queue.get(), timeout=1.0)
                await self._process_one(client, request)
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error(f"Error processing queue: {e}")

    def stop_processing(self):
        self._processing = False

    async def _process_one(self, client: OpencodeClient, request: OpencodeRequest):
        logger.info(f"Processing prompt for session {request.session_id}")

        try:
            response = await client.send_prompt(request)

            await self._record_interaction(request, response)

            if request.session_id not in self._previous_prompts:
                self._previous_prompts[request.session_id] = []
            self._previous_prompts[request.session_id].append(request.prompt)

            if request.session_id in self._pending_results:
                self._pending_results[request.session_id].set_result(response)
                del self._pending_results[request.session_id]

            logger.info(f"Completed prompt for session {request.session_id}")

        except Exception as e:
            logger.error(f"Failed to process prompt: {e}")
            if request.session_id in self._pending_results:
                self._pending_results[request.session_id].set_exception(e)
                del self._pending_results[request.session_id]

    async def _record_interaction(
        self, request: OpencodeRequest, response: OpencodeResponse
    ):
        session_path = self._workspace.get_session_path(request.session_id)
        if not session_path:
            logger.warning(f"No session path for {request.session_id}")
            return

        opencode_log = session_path / "opencode.json"

        interactions = []
        if opencode_log.exists():
            with open(opencode_log, "r") as f:
                interactions = json.load(f)

        interactions.append(
            {
                "timestamp": datetime.now().isoformat(),
                "request": {"prompt": request.prompt, "context": request.context},
                "response": {
                    "content": response.content,
                    "code_changes": response.code_changes,
                },
            }
        )

        with open(opencode_log, "w") as f:
            json.dump(interactions, f, indent=2)

    def get_previous_prompts(self, session_id: str) -> list[str]:
        return self._previous_prompts.get(session_id, [])

    def clear_session_prompts(self, session_id: str):
        if session_id in self._previous_prompts:
            del self._previous_prompts[session_id]
