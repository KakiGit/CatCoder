from src.config import get_config
from src.opencode_types import OpencodeRequest, OpencodeResponse
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential
import logging

logger = logging.getLogger(__name__)


class OpencodeClient:
    def __init__(self):
        self.config = get_config()
        self.base_url = self.config.opencode.api_url
        self._client: httpx.AsyncClient | None = None

    async def __aenter__(self):
        self._client = httpx.AsyncClient(timeout=self.config.opencode.timeout)
        return self

    async def __aexit__(self, *args):
        if self._client:
            await self._client.aclose()

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    async def send_prompt(self, request: OpencodeRequest) -> OpencodeResponse:
        if not self._client:
            raise RuntimeError("Client not initialized. Use async context manager.")

        session_endpoint = f"{self.base_url}/api/session"

        try:
            response = await self._client.get(
                f"{session_endpoint}/{request.session_id}"
            )
            if response.status_code != 200:
                response = await self._client.post(
                    session_endpoint, json={"id": request.session_id}
                )
        except Exception:
            response = await self._client.post(
                session_endpoint, json={"id": request.session_id}
            )

        prompt_endpoint = f"{self.base_url}/api/prompt"
        response = await self._client.post(
            prompt_endpoint,
            json={
                "session_id": request.session_id,
                "prompt": request.prompt,
                "context": request.context,
            },
        )

        response.raise_for_status()
        data = response.json()

        return OpencodeResponse(
            content=data.get("content", ""),
            session_id=request.session_id,
            code_changes=data.get("code_changes"),
        )

    async def get_code(self, session_id: str) -> str:
        if not self._client:
            raise RuntimeError("Client not initialized. Use async context manager.")

        endpoint = f"{self.base_url}/api/session/{session_id}/code"
        response = await self._client.get(endpoint)
        response.raise_for_status()
        return response.json().get("code", "")
