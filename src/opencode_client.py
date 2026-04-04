from src.config import get_config
from src.opencode_types import OpencodeRequest, OpencodeResponse, ToolCall, TokenUsage
from datetime import datetime
import httpx
import logging

logger = logging.getLogger(__name__)


class OpencodeTimeoutError(Exception):
    def __init__(self, message: str, opencode_session_id: str, button_session_id: str):
        super().__init__(message)
        self.opencode_session_id = opencode_session_id
        self.button_session_id = button_session_id


class OpencodeClient:
    def __init__(self):
        self.config = get_config()
        self.base_url = self.config.opencode.api_url
        self._client: httpx.AsyncClient | None = None
        self._sessions: dict[str, str] = {}

    async def __aenter__(self):
        timeout = httpx.Timeout(
            connect=30.0,
            read=self.config.opencode.timeout,
            write=30.0,
            pool=30.0,
        )
        self._client = httpx.AsyncClient(timeout=timeout)
        return self

    async def __aexit__(self, *args):
        if self._client:
            await self._client.aclose()

    async def send_prompt(self, request: OpencodeRequest) -> OpencodeResponse:
        if not self._client:
            raise RuntimeError("Client not initialized. Use async context manager.")

        opencode_session_id = await self._get_or_create_session_with_retry(
            request.session_id
        )

        try:
            response = await self._client.post(
                f"{self.base_url}/session/{opencode_session_id}/message",
                json={
                    "parts": [{"type": "text", "text": request.prompt}],
                },
            )

            response.raise_for_status()
            data = response.json()

            info = data.get("info", {})
            created_ts = info.get("time", {}).get("created")
            timestamp = None
            if created_ts:
                timestamp = datetime.fromtimestamp(created_ts / 1000)

            parts = data.get("parts", [])
            extracted = self._extract_parts(parts)

            diff_data = await self._get_diff(opencode_session_id)
            code_changes = self._format_diff(diff_data)

            return OpencodeResponse(
                content=extracted["content"],
                session_id=request.session_id,
                code_changes=code_changes,
                reasoning=extracted["reasoning"],
                tool_calls=extracted["tool_calls"],
                tokens=extracted["tokens"],
                timestamp=timestamp,
                opencode_session_id=opencode_session_id,
            )
        except httpx.ReadTimeout:
            logger.error(
                f"ReadTimeout waiting for opencode response - message was already sent to session {opencode_session_id}. "
                "Not retrying to avoid duplicate messages."
            )
            raise OpencodeTimeoutError(
                "ReadTimeout - message sent but response not received",
                opencode_session_id,
                request.session_id,
            )

    async def _get_or_create_session_with_retry(self, button_session_id: str) -> str:
        max_attempts = self.config.opencode.retry_attempts
        for attempt in range(max_attempts):
            try:
                return await self._get_or_create_session(button_session_id)
            except (httpx.ConnectError, httpx.ConnectTimeout) as e:
                if attempt < max_attempts - 1:
                    wait_time = min(2**attempt, 10)
                    logger.warning(
                        f"Connection error getting session (attempt {attempt + 1}/{max_attempts}): {e}. "
                        f"Retrying in {wait_time}s..."
                    )
                    import asyncio

                    await asyncio.sleep(wait_time)
                else:
                    logger.error(f"Failed to get session after {max_attempts} attempts")
                    raise
            except httpx.ReadTimeout:
                logger.error(
                    "ReadTimeout during session creation - this should be safe to retry"
                )
                raise

    async def find_session_by_title(self, title: str) -> str | None:
        """Find an opencode session by its title."""
        if not self._client:
            raise RuntimeError("Client not initialized. Use async context manager.")

        try:
            sessions = await self._client.get(f"{self.base_url}/session")
            sessions.raise_for_status()
            for session in sessions.json():
                if session.get("title") == title:
                    return session["id"]
        except Exception as e:
            logger.warning(f"Error searching for session by title: {e}")
        return None

    async def _get_or_create_session(self, button_session_id: str) -> str:
        if button_session_id in self._sessions:
            logger.debug(
                f"Reusing cached opencode session for {button_session_id}: {self._sessions[button_session_id]}"
            )
            return self._sessions[button_session_id]

        existing_id = await self.find_session_by_title(button_session_id)
        if existing_id:
            self._sessions[button_session_id] = existing_id
            logger.debug(
                f"Found existing opencode session for {button_session_id}: {existing_id}"
            )
            return existing_id

        response = await self._client.post(
            f"{self.base_url}/session",
            json={"title": button_session_id},
        )
        response.raise_for_status()
        session = response.json()
        self._sessions[button_session_id] = session["id"]
        logger.info(
            f"Created new opencode session: {session['id']} for button session {button_session_id}"
        )
        return session["id"]

    async def _get_diff(self, opencode_session_id: str) -> list:
        try:
            response = await self._client.get(
                f"{self.base_url}/session/{opencode_session_id}/diff"
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.warning(f"Could not get diff: {e}")
            return []

    def _extract_parts(self, parts: list) -> dict:
        content_parts = []
        reasoning_parts = []
        tool_calls = []
        tokens = None

        for part in parts:
            part_type = part.get("type")

            if part_type == "text":
                content_parts.append(part.get("text", ""))

            elif part_type == "reasoning":
                reasoning_parts.append(part.get("text", ""))

            elif part_type == "tool":
                tool_info = part.get("tool", "")
                state = part.get("state", {})
                status = state.get("status", "pending")
                title = state.get("title", "")

                input_data = state.get("input", {})
                input_summary = None
                if input_data:
                    if isinstance(input_data, dict):
                        if "command" in input_data:
                            input_summary = str(input_data.get("command", ""))[:50]
                        elif "path" in input_data:
                            input_summary = str(input_data.get("path", ""))[:50]
                        elif "pattern" in input_data:
                            input_summary = str(input_data.get("pattern", ""))[:50]
                        else:
                            keys = list(input_data.keys())[:2]
                            input_summary = ", ".join(
                                f"{k}: {str(input_data[k])[:20]}" for k in keys
                            )

                tool_calls.append(
                    ToolCall(
                        name=tool_info,
                        status=status,
                        title=title[:80] if title else None,
                        input_summary=input_summary,
                    )
                )

            elif part_type == "step-finish":
                token_data = part.get("tokens", {})
                tokens = TokenUsage(
                    input=token_data.get("input", 0),
                    output=token_data.get("output", 0),
                    reasoning=token_data.get("reasoning", 0),
                )

        return {
            "content": "\n".join(content_parts),
            "reasoning": "\n".join(reasoning_parts) if reasoning_parts else None,
            "tool_calls": tool_calls,
            "tokens": tokens,
        }

    def _format_diff(self, diff_data: list) -> str | None:
        if not diff_data:
            return None

        formatted = []
        for diff in diff_data:
            path = diff.get("path", "")
            hunks = diff.get("hunks", [])
            for hunk in hunks:
                formatted.append(f"--- {path}")
                formatted.append(f"+++ {path}")
                for line in hunk.get("lines", []):
                    formatted.append(line)
        return "\n".join(formatted) if formatted else None

    async def get_file_content(self, path: str) -> str:
        if not self._client:
            raise RuntimeError("Client not initialized. Use async context manager.")

        response = await self._client.get(
            f"{self.base_url}/file/content",
            params={"path": path},
        )
        response.raise_for_status()
        data = response.json()
        return data.get("content", "")

    async def get_session_messages(self, opencode_session_id: str) -> list[dict]:
        if not self._client:
            raise RuntimeError("Client not initialized. Use async context manager.")

        response = await self._client.get(
            f"{self.base_url}/session/{opencode_session_id}/message"
        )
        response.raise_for_status()
        return response.json()

    def parse_messages_to_interactions(self, messages: list[dict]) -> list[dict]:
        interactions = []
        current_user = None
        assistant_steps = []

        for m in messages:
            info = m.get("info", {})
            role = info.get("role")
            created_ts = info.get("time", {}).get("created")
            timestamp = None
            if created_ts:
                timestamp = datetime.fromtimestamp(created_ts / 1000).isoformat()

            parts = m.get("parts", [])

            if role == "user":
                if current_user and assistant_steps:
                    content_parts = []
                    reasoning_parts = []
                    tool_calls = []
                    tokens = None
                    last_ts = None

                    for step in assistant_steps:
                        step_info = step.get("info", {})
                        step_ts = step_info.get("time", {}).get("created")
                        if step_ts:
                            last_ts = datetime.fromtimestamp(step_ts / 1000).isoformat()

                        for p in step.get("parts", []):
                            pt = p.get("type")
                            if pt == "text":
                                content_parts.append(p.get("text", ""))
                            elif pt == "reasoning":
                                reasoning_parts.append(p.get("text", ""))
                            elif pt == "tool":
                                state = p.get("state", {})
                                tool_calls.append(
                                    {
                                        "name": p.get("tool", ""),
                                        "status": state.get("status", "pending"),
                                        "title": state.get("title", "")[:80]
                                        if state.get("title")
                                        else None,
                                        "input_summary": None,
                                    }
                                )
                            elif pt == "step-finish":
                                td = p.get("tokens", {})
                                if td:
                                    tokens = {
                                        "input": td.get("input", 0),
                                        "output": td.get("output", 0),
                                        "reasoning": td.get("reasoning", 0),
                                    }

                    current_user["response"] = {
                        "content": "\n".join(content_parts) if content_parts else "",
                        "code_changes": None,
                        "reasoning": "\n".join(reasoning_parts)
                        if reasoning_parts
                        else None,
                        "tool_calls": tool_calls,
                        "tokens": tokens,
                    }
                    current_user["assistant_timestamp"] = last_ts
                    interactions.append(current_user)

                text_parts = [p for p in parts if p.get("type") == "text"]
                prompt = text_parts[0].get("text", "") if text_parts else ""
                current_user = {
                    "timestamp": timestamp,
                    "request": {"prompt": prompt, "context": {}},
                    "response": {},
                }
                assistant_steps = []

            elif role == "assistant":
                assistant_steps.append(m)

        if current_user and assistant_steps:
            content_parts = []
            reasoning_parts = []
            tool_calls = []
            tokens = None
            last_ts = None

            for step in assistant_steps:
                step_info = step.get("info", {})
                step_ts = step_info.get("time", {}).get("created")
                if step_ts:
                    last_ts = datetime.fromtimestamp(step_ts / 1000).isoformat()

                for p in step.get("parts", []):
                    pt = p.get("type")
                    if pt == "text":
                        content_parts.append(p.get("text", ""))
                    elif pt == "reasoning":
                        reasoning_parts.append(p.get("text", ""))
                    elif pt == "tool":
                        state = p.get("state", {})
                        tool_calls.append(
                            {
                                "name": p.get("tool", ""),
                                "status": state.get("status", "pending"),
                                "title": state.get("title", "")[:80]
                                if state.get("title")
                                else None,
                                "input_summary": None,
                            }
                        )
                    elif pt == "step-finish":
                        td = p.get("tokens", {})
                        if td:
                            tokens = {
                                "input": td.get("input", 0),
                                "output": td.get("output", 0),
                                "reasoning": td.get("reasoning", 0),
                            }

            current_user["response"] = {
                "content": "\n".join(content_parts) if content_parts else "",
                "code_changes": None,
                "reasoning": "\n".join(reasoning_parts) if reasoning_parts else None,
                "tool_calls": tool_calls,
                "tokens": tokens,
            }
            current_user["assistant_timestamp"] = last_ts
            interactions.append(current_user)

        return interactions
