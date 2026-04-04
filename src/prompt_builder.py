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
        previous_prompts: Optional[list[str]] = None,
    ) -> str:
        button_config = self.config.buttons.get(event.button_id, None)
        message = "unknown"
        if button_config and event.action.value in button_config.actions:
            message = button_config.actions[event.action.value].message

        base_prompt = self._get_base_prompt(message, event.action)

        if current_code:
            base_prompt += f"\n\nCurrent webpage code:\n```html\n{current_code}\n```"

        if previous_prompts:
            base_prompt += "\n\nPrevious actions in this session:"
            for p in previous_prompts[-3:]:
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

        return prompts.get(meaning, {}).get(
            action,
            f"The creature pressed button with meaning '{meaning}'. Interpret and act accordingly.",
        )
