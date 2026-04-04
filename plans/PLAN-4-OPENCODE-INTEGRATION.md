# Feature: Opencode Integration

**Priority:** High  
**Dependencies:** Configuration System, Server Core  
**Estimated Effort:** Medium

---

## Overview

Queue-based system for sending prompts to opencode server and recording interactions during sessions.

---

## File Structure

```
button-coder/
└── src/
    ├── opencode_client.py      # HTTP client for opencode API
    ├── prompt_queue.py        # Async queue for prompts
    ├── prompt_builder.py      # Build prompts from button events
    └── opencode_types.py      # API types
```

---

## Dependencies

```
httpx>=0.25.0          # Async HTTP client
tenacity>=8.2.0        # Retry logic
```

---

## API Types (opencode_types.py)

```python
from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class OpencodeMessage(BaseModel):
    role: str              # "user" | "assistant" | "system"
    content: str
    timestamp: datetime

class OpencodeSession(BaseModel):
    session_id: str        # Our session ID
    opencode_id: str       # Opencode's session ID
    created_at: datetime
    messages: list[OpencodeMessage] = []

class OpencodeRequest(BaseModel):
    prompt: str
    context: dict
    session_id: str

class OpencodeResponse(BaseModel):
    content: str
    session_id: str
    code_changes: Optional[str] = None
```

---

## Prompt Builder (prompt_builder.py)

Builds prompts based on button events and context:

```python
from src.models import ButtonEvent, ButtonAction
from src.config import get_config
from typing import Optional

class PromptBuilder:
    def __init__(self):
        self.config = get_config()
    
    def build_prompt(
        self,
        event: ButtonEvent,
        current_code: Optional[str] = None,
        previous_prompts: list[str] = None
    ) -> str:
        button_config = self.config.buttons.get(event.button_id, {})
        meaning = button_config.meaning if button_config else "unknown"
        
        base_prompt = self._get_base_prompt(meaning, event.action)
        
        if current_code:
            base_prompt += f"\n\nCurrent webpage code:\n```html\n{current_code}\n```"
        
        if previous_prompts:
            base_prompt += "\n\nPrevious actions in this session:"
            for p in previous_prompts[-3:]:  # Last 3 prompts
                base_prompt += f"\n- {p}"
        
        return base_prompt
    
    def _get_base_prompt(self, meaning: str, action: ButtonAction) -> str:
        prompts = {
            "add_element": {
                ButtonAction.ON: "The creature wants to ADD a new element to the webpage. Interpret what element they might want and add it appropriately.",
                ButtonAction.OFF: "The creature wants to add something different. Consider alternative elements.",
                ButtonAction.BRIGHTNESS_UP: "The creature is excited about adding! Add more prominent or multiple elements.",
                ButtonAction.BRIGHTNESS_DOWN: "The creature is uncertain. Add a subtle, minimal element.",
            },
            "remove_element": {
                ButtonAction.ON: "The creature wants to REMOVE an element from the webpage. Choose which element to remove.",
                ButtonAction.OFF: "The creature wants to remove something else. Try removing a different element.",
                ButtonAction.BRIGHTNESS_UP: "Remove a major element or section.",
                ButtonAction.BRIGHTNESS_DOWN: "Remove a small, minor element.",
            },
            "change_style": {
                ButtonAction.ON: "The creature wants to CHANGE the style/appearance. Apply a visual transformation.",
                ButtonAction.OFF: "The creature wants a different style. Try an alternative look.",
                ButtonAction.BRIGHTNESS_UP: "Make a dramatic, bold style change.",
                ButtonAction.BRIGHTNESS_DOWN: "Make a subtle, gentle style adjustment.",
            },
            "confirm": {
                ButtonAction.ON: "The creature CONFIRMS they like the current state. Save and finalize this design.",
                ButtonAction.OFF: "The creature wants to undo. Revert the last change.",
                ButtonAction.BRIGHTNESS_UP: "The creature really likes this! Consider enhancing it further.",
                ButtonAction.BRIGHTNESS_DOWN: "The creature is unsure. Maybe suggest alternatives.",
            },
        }
        
        return prompts.get(meaning, {}).get(action, f"The creature pressed {meaning} with action {action}. Interpret and act accordingly.")
```

---

## Opencode Client (opencode_client.py)

```python
from src.config import get_config
from src.opencode_types import OpencodeRequest, OpencodeResponse, OpencodeMessage
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential
from datetime import datetime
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
        reraise=True
    )
    async def send_prompt(self, request: OpencodeRequest) -> OpencodeResponse:
        """Send a prompt to opencode and get response."""
        if not self._client:
            raise RuntimeError("Client not initialized. Use async context manager.")
        
        # Create or continue session
        session_endpoint = f"{self.base_url}/api/session"
        
        try:
            # Try to get existing session
            response = await self._client.get(f"{session_endpoint}/{request.session_id}")
            if response.status_code != 200:
                # Create new session
                response = await self._client.post(session_endpoint, json={
                    "id": request.session_id
                })
        except:
            # Create new session if get fails
            response = await self._client.post(session_endpoint, json={
                "id": request.session_id
            })
        
        # Send prompt
        prompt_endpoint = f"{self.base_url}/api/prompt"
        response = await self._client.post(prompt_endpoint, json={
            "session_id": request.session_id,
            "prompt": request.prompt,
            "context": request.context
        })
        
        response.raise_for_status()
        data = response.json()
        
        return OpencodeResponse(
            content=data.get("content", ""),
            session_id=request.session_id,
            code_changes=data.get("code_changes")
        )
    
    async def get_code(self, session_id: str) -> str:
        """Get current code state from opencode."""
        if not self._client:
            raise RuntimeError("Client not initialized. Use async context manager.")
        
        endpoint = f"{self.base_url}/api/session/{session_id}/code"
        response = await self._client.get(endpoint)
        response.raise_for_status()
        return response.json().get("code", "")
```

---

## Prompt Queue (prompt_queue.py)

Serial processing of prompts with asyncio:

```python
from src.opencode_types import OpencodeRequest, OpencodeResponse
from src.workspace import Workspace
import asyncio
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class PromptQueue:
    def __init__(self, workspace: Workspace):
        self._queue: asyncio.Queue[OpencodeRequest] = asyncio.Queue()
        self._processing = False
        self._workspace = workspace
        self._pending_results: dict[str, asyncio.Future] = {}
    
    async def enqueue(self, request: OpencodeRequest) -> asyncio.Future:
        """Add a prompt to the queue. Returns a Future that will contain the result."""
        future = asyncio.get_event_loop().create_future()
        self._pending_results[request.session_id] = future
        await self._queue.put(request)
        logger.info(f"Queued prompt for session {request.session_id}")
        return future
    
    async def start_processing(self, client):
        """Start the queue processor. Must be called within async context."""
        self._processing = True
        while self._processing:
            try:
                request = await asyncio.wait_for(
                    self._queue.get(),
                    timeout=1.0
                )
                await self._process_one(client, request)
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error(f"Error processing queue: {e}")
    
    def stop_processing(self):
        self._processing = False
    
    async def _process_one(self, client, request: OpencodeRequest):
        """Process a single prompt."""
        logger.info(f"Processing prompt for session {request.session_id}")
        
        try:
            response = await client.send_prompt(request)
            
            # Record interaction
            await self._record_interaction(request, response)
            
            # Complete the future
            if request.session_id in self._pending_results:
                self._pending_results[request.session_id].set_result(response)
                del self._pending_results[request.session_id]
            
            logger.info(f"Completed prompt for session {request.session_id}")
            
        except Exception as e:
            logger.error(f"Failed to process prompt: {e}")
            if request.session_id in self._pending_results:
                self._pending_results[request.session_id].set_exception(e)
                del self._pending_results[request.session_id]
    
    async def _record_interaction(self, request: OpencodeRequest, response: OpencodeResponse):
        """Save the interaction to the session folder."""
        session_path = self._workspace.get_session_path(request.session_id)
        if not session_path:
            logger.warning(f"No session path for {request.session_id}")
            return
        
        opencode_log = session_path / "opencode.json"
        
        # Load existing or create new
        import json
        interactions = []
        if opencode_log.exists():
            with open(opencode_log, 'r') as f:
                interactions = json.load(f)
        
        interactions.append({
            "timestamp": datetime.now().isoformat(),
            "request": {
                "prompt": request.prompt,
                "context": request.context
            },
            "response": {
                "content": response.content,
                "code_changes": response.code_changes
            }
        })
        
        with open(opencode_log, 'w') as f:
            json.dump(interactions, f, indent=2)
```

---

## Integration with Server Core

Update `main.py` to integrate:

```python
# Add to main.py
from src.opencode_client import OpencodeClient
from src.prompt_queue import PromptQueue
from src.prompt_builder import PromptBuilder

async def main():
    # ... existing code ...
    
    prompt_queue = PromptQueue(workspace)
    prompt_builder = PromptBuilder()
    
    async def handle_session_start(session):
        # Start recording webpage, video, etc.
        pass
    
    async def handle_session_end(session):
        # Stop recordings
        pass
    
    async def handle_button_for_opencode(event: ButtonEvent):
        if not session_manager.current_session:
            return
        
        current_code = ""  # Get from webpage recorder
        previous_prompts = []  # Get from workspace
        
        prompt = prompt_builder.build_prompt(event, current_code, previous_prompts)
        
        request = OpencodeRequest(
            prompt=prompt,
            context={
                "button_id": event.button_id,
                "action": event.action.value,
                "session_id": session_manager.current_session.id
            },
            session_id=session_manager.current_session.id
        )
        
        await prompt_queue.enqueue(request)
    
    event_emitter.on(EVENT_SESSION_START, handle_session_start)
    event_emitter.on(EVENT_SESSION_END, handle_session_end)
    event_emitter.on(EVENT_BUTTON_PRESS, handle_button_for_opencode)
    
    # Start queue processor
    async with OpencodeClient() as client:
        queue_task = asyncio.create_task(prompt_queue.start_processing(client))
        
        # ... rest of main ...
        
        queue_task.cancel()
```

---

## Tasks

- [ ] Create `src/opencode_types.py` with API types
- [ ] Create `src/prompt_builder.py` with button-to-prompt mapping
- [ ] Create `src/opencode_client.py` with HTTP client
- [ ] Create `src/prompt_queue.py` with async queue
- [ ] Integrate with `main.py` and session manager
- [ ] Add error handling and retries
- [ ] Add logging for all interactions
- [ ] Write unit tests

---

## API Contract (Expected from opencode server)

```
POST /api/session
  Body: {"id": "session_id"}
  Response: {"id": "session_id", "status": "created"}

GET /api/session/{id}
  Response: {"id": "session_id", "status": "active"}

POST /api/prompt
  Body: {
    "session_id": "session_id",
    "prompt": "The creature wants to...",
    "context": {"button_id": "button_1", "action": "on"}
  }
  Response: {
    "content": "I've added a button...",
    "code_changes": "<!-- HTML code -->"
  }

GET /api/session/{id}/code
  Response: {"code": "<!DOCTYPE html>..."}
```

---

## Notes

- Opencode server should be running separately
- Queue ensures prompts are processed serially
- Each session gets its own opencode session
- Consider rate limiting if opencode has limits