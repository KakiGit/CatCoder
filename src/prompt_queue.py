from src.opencode_types import OpencodeRequest, OpencodeResponse
from src.workspace import Workspace
from src.opencode_client import OpencodeClient, OpencodeTimeoutError
from src.config import get_config
import asyncio
from datetime import datetime
import logging
import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.session_logger import SessionLogger

logger = logging.getLogger(__name__)


class PromptQueue:
    def __init__(
        self, workspace: Workspace, session_logger: "SessionLogger | None" = None
    ):
        self._queue: asyncio.Queue[OpencodeRequest] = asyncio.Queue()
        self._processing = False
        self._workspace = workspace
        self._session_logger = session_logger
        self._pending_results: dict[str, asyncio.Future] = {}
        self._previous_prompts: dict[str, list[str]] = {}
        self._opencode_session_ids: dict[str, str] = {}
        self._client: OpencodeClient | None = None
        self._active_sessions: set[str] = set()
        self._prompts_per_session: dict[str, int] = {}
        self._config = get_config()

    def is_processing_session(self, session_id: str) -> bool:
        return session_id in self._active_sessions

    def has_pending_requests(self, session_id: str) -> bool:
        return session_id in self._pending_results

    def can_enqueue(self, session_id: str) -> tuple[bool, str]:
        queue_size = self._queue.qsize()
        if queue_size >= self._config.opencode.max_queued_prompts:
            return (
                False,
                f"Queue full ({queue_size}/{self._config.opencode.max_queued_prompts})",
            )

        session_prompts = self._prompts_per_session.get(session_id, 0)
        if session_prompts >= self._config.session.max_prompts_per_session:
            return (
                False,
                f"Session limit reached ({session_prompts}/{self._config.session.max_prompts_per_session})",
            )

        return True, ""

    async def wait_for_session_completion(
        self, session_id: str, timeout: float = 300.0
    ) -> bool:
        if session_id not in self._pending_results:
            return True

        try:
            await asyncio.wait_for(self._pending_results[session_id], timeout=timeout)
            return True
        except asyncio.TimeoutError:
            logger.warning(f"Timeout waiting for session {session_id} completion")
            return False
        except Exception as e:
            logger.error(f"Error waiting for session {session_id} completion: {e}")
            return False

    async def enqueue(self, request: OpencodeRequest) -> asyncio.Future | None:
        can_add, reason = self.can_enqueue(request.session_id)
        if not can_add:
            logger.warning(
                f"Prompt rejected for session {request.session_id}: {reason}"
            )
            if self._session_logger:
                self._session_logger.log_warning(
                    request.session_id,
                    "Opencode",
                    f"Prompt rejected: {reason}",
                )
            return None

        future = asyncio.get_event_loop().create_future()
        self._pending_results[request.session_id] = future

        self._prompts_per_session[request.session_id] = (
            self._prompts_per_session.get(request.session_id, 0) + 1
        )

        await self._queue.put(request)
        logger.info(f"Queued prompt for session {request.session_id}")

        if self._session_logger:
            self._session_logger.log_opencode_event(
                request.session_id,
                "Prompt queued",
                f"Button: {request.context.get('button_id', 'unknown')}, "
                f"Action: {request.context.get('action', 'unknown')}",
            )

        return future

    async def start_processing(self, client: OpencodeClient):
        self._processing = True
        self._client = client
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
        request_timestamp = (
            request.timestamp.isoformat()
            if request.timestamp
            else datetime.now().isoformat()
        )

        self._active_sessions.add(request.session_id)

        if self._session_logger:
            self._session_logger.log_opencode_event(
                request.session_id,
                "Prompt processing started",
                f"Prompt: {request.prompt[:100]}...",
            )

        try:
            response = await client.send_prompt(request)

            await self._record_interaction(request, response, request_timestamp)

            if request.session_id not in self._previous_prompts:
                self._previous_prompts[request.session_id] = []
            self._previous_prompts[request.session_id].append(request.prompt)

            if request.session_id in self._pending_results:
                self._pending_results[request.session_id].set_result(response)
                del self._pending_results[request.session_id]

            if request.session_id in self._prompts_per_session:
                self._prompts_per_session[request.session_id] -= 1
                if self._prompts_per_session[request.session_id] <= 0:
                    del self._prompts_per_session[request.session_id]

            logger.info(f"Completed prompt for session {request.session_id}")

            if self._session_logger:
                self._session_logger.log_opencode_event(
                    request.session_id,
                    "Prompt completed",
                    f"Response length: {len(response.content)}, "
                    f"Tool calls: {len(response.tool_calls)}, "
                    f"Tokens: input={response.tokens.input if response.tokens else 0}, "
                    f"output={response.tokens.output if response.tokens else 0}",
                )

        except OpencodeTimeoutError as e:
            logger.error(f"Timeout processing prompt - message was sent: {e}")

            self._opencode_session_ids[request.session_id] = e.opencode_session_id

            if self._session_logger:
                self._session_logger.log_error(
                    request.session_id,
                    "Opencode",
                    f"Timeout - message sent to opencode session {e.opencode_session_id}, "
                    "will sync history later",
                )

            if request.session_id in self._pending_results:
                self._pending_results[request.session_id].set_exception(e)
                del self._pending_results[request.session_id]

            if request.session_id in self._prompts_per_session:
                self._prompts_per_session[request.session_id] -= 1
                if self._prompts_per_session[request.session_id] <= 0:
                    del self._prompts_per_session[request.session_id]

            self._active_sessions.discard(request.session_id)

        except Exception as e:
            logger.error(f"Failed to process prompt: {e}")

            if self._session_logger:
                self._session_logger.log_error(
                    request.session_id,
                    "Opencode",
                    f"Failed to process prompt: {str(e)}",
                )

            if request.session_id in self._pending_results:
                self._pending_results[request.session_id].set_exception(e)
                del self._pending_results[request.session_id]

            if request.session_id in self._prompts_per_session:
                self._prompts_per_session[request.session_id] -= 1
                if self._prompts_per_session[request.session_id] <= 0:
                    del self._prompts_per_session[request.session_id]

            self._active_sessions.discard(request.session_id)

        else:
            self._active_sessions.discard(request.session_id)

    async def _record_interaction(
        self,
        request: OpencodeRequest,
        response: OpencodeResponse,
        request_timestamp: str,
    ):
        session_path = self._workspace.get_session_path(request.session_id)
        if not session_path:
            logger.warning(f"No session path for {request.session_id}")
            return

        if response.opencode_session_id:
            self._opencode_session_ids[request.session_id] = (
                response.opencode_session_id
            )

        opencode_log = session_path / "opencode.json"

        assistant_timestamp = (
            response.timestamp.isoformat()
            if response.timestamp
            else datetime.now().isoformat()
        )

        interactions = []
        if opencode_log.exists():
            with open(opencode_log, "r") as f:
                interactions = json.load(f)

        interactions.append(
            {
                "timestamp": request_timestamp,
                "assistant_timestamp": assistant_timestamp,
                "request": {"prompt": request.prompt, "context": request.context},
                "response": {
                    "content": response.content,
                    "code_changes": response.code_changes,
                    "reasoning": response.reasoning,
                    "tool_calls": [
                        {
                            "name": tc.name,
                            "status": tc.status,
                            "title": tc.title,
                            "input_summary": tc.input_summary,
                        }
                        for tc in response.tool_calls
                    ],
                    "tokens": {
                        "input": response.tokens.input if response.tokens else 0,
                        "output": response.tokens.output if response.tokens else 0,
                        "reasoning": response.tokens.reasoning
                        if response.tokens
                        else 0,
                    }
                    if response.tokens
                    else None,
                },
                "opencode_session_id": response.opencode_session_id,
            }
        )

        with open(opencode_log, "w") as f:
            json.dump(interactions, f, indent=2)

    def get_previous_prompts(self, session_id: str) -> list[str]:
        return self._previous_prompts.get(session_id, [])

    def clear_session_prompts(self, session_id: str):
        if session_id in self._previous_prompts:
            del self._previous_prompts[session_id]
        if session_id in self._prompts_per_session:
            del self._prompts_per_session[session_id]

    async def sync_opencode_history(self, session_id: str):
        session_path = self._workspace.get_session_path(session_id)
        if not session_path:
            logger.warning(f"No session path for {session_id}")
            return

        opencode_session_id = self._opencode_session_ids.get(session_id)
        if not opencode_session_id:
            opencode_log = session_path / "opencode.json"
            if opencode_log.exists():
                with open(opencode_log, "r") as f:
                    interactions = json.load(f)
                if interactions:
                    opencode_session_id = interactions[-1].get("opencode_session_id")

        if not opencode_session_id and self._client:
            opencode_session_id = await self._client.find_session_by_title(session_id)
            if opencode_session_id:
                self._opencode_session_ids[session_id] = opencode_session_id
                logger.info(f"Found opencode session by title: {opencode_session_id}")

        if not opencode_session_id or not self._client:
            logger.warning(f"No opencode session ID or client for {session_id}")

            if self._session_logger:
                self._session_logger.log_warning(
                    session_id, "Opencode", f"No opencode session ID or client for sync"
                )
            return

        try:
            messages = await self._client.get_session_messages(opencode_session_id)
            interactions = self._client.parse_messages_to_interactions(messages)

            opencode_log = session_path / "opencode.json"
            with open(opencode_log, "w") as f:
                json.dump(interactions, f, indent=2)

            logger.info(
                f"Synced {len(interactions)} interactions from opencode session {opencode_session_id}"
            )

            if self._session_logger:
                self._session_logger.log_opencode_event(
                    session_id,
                    "History synced",
                    f"Synced {len(interactions)} interactions from opencode session {opencode_session_id}",
                )
        except Exception as e:
            logger.error(f"Failed to sync opencode history: {e}")

            if self._session_logger:
                self._session_logger.log_error(
                    session_id, "Opencode", f"Failed to sync opencode history: {str(e)}"
                )
