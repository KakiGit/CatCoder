import paho.mqtt.client as mqtt
from src.config import get_config
from src.events import EventEmitter, EVENT_BUTTON_PRESS
from src.models import ButtonEvent, ButtonAction
import json
import asyncio
from datetime import datetime
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class ButtonHandler:
    def __init__(
        self,
        event_emitter: EventEmitter,
        loop: Optional[asyncio.AbstractEventLoop] = None,
    ):
        self.config = get_config()
        self.event_emitter = event_emitter
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        self._loop = loop
        self._last_event_time: dict[str, datetime] = {}
        self._debounce_seconds = 1.0
        self._setup_client()

    def _setup_client(self):
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.on_disconnect = self._on_disconnect

        if self.config.mqtt.username and self.config.mqtt.password:
            self.client.username_pw_set(
                self.config.mqtt.username, self.config.mqtt.password
            )

    def _on_connect(self, client, userdata, flags, rc, properties=None):
        logger.info(f"Connected to MQTT broker: {rc}")
        topic = f"{self.config.mqtt.topic_prefix}/#"
        self.client.subscribe(topic, qos=0)
        logger.info(f"Subscribed to: {topic} (QoS 0, no retained messages)")

    def _on_disconnect(self, client, userdata, disconnect_flags, rc, properties=None):
        logger.warning(f"Disconnected from MQTT broker: {rc}")

    def _on_message(self, client, userdata, msg):
        try:
            payload = json.loads(msg.payload.decode())
            self._handle_message(msg.topic, payload)
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON payload: {e}")
        except Exception as e:
            logger.error(f"Error handling message: {e}")

    def _handle_message(self, topic: str, payload: dict):
        button_id = topic.split("/")[-1]

        if button_id not in self.config.buttons:
            logger.debug(f"Ignoring message from unconfigured button: {button_id}")
            return

        action = payload.get("action")
        if not action:
            logger.warning(f"No action in payload: {payload}")
            return

        try:
            button_action = ButtonAction(action)
        except ValueError:
            logger.warning(f"Unknown action: {action}")
            return

        now = datetime.now()
        last_time = self._last_event_time.get(button_id)

        if last_time and (now - last_time).total_seconds() < self._debounce_seconds:
            logger.debug(
                f"Debouncing duplicate button event: {button_id}, last={last_time.isoformat()}"
            )
            return

        self._last_event_time[button_id] = now

        event = ButtonEvent(
            timestamp=now,
            button_id=button_id,
            action=button_action,
        )

        if self._loop:
            asyncio.run_coroutine_threadsafe(
                self.event_emitter.emit(EVENT_BUTTON_PRESS, event), self._loop
            )
        else:
            logger.debug(f"Button {button_id} {action} (no event loop)")

        logger.info(
            f"Button event: id={button_id}, action={action}, timestamp={event.timestamp.isoformat()}"
        )

    def connect(self, loop: Optional[asyncio.AbstractEventLoop] = None):
        self._loop = loop or asyncio.get_event_loop()
        self.client.connect(
            self.config.mqtt.host,
            self.config.mqtt.port,
            self.config.mqtt.keepalive,
        )
        self.client.loop_start()
        logger.info(
            f"MQTT client started: {self.config.mqtt.host}:{self.config.mqtt.port}"
        )

    def disconnect(self):
        self.client.loop_stop()
        self.client.disconnect()
        logger.info("MQTT client disconnected")

    def publish(self, button_id: str, action: ButtonAction):
        topic = f"{self.config.mqtt.topic_prefix}/{button_id}"
        payload = json.dumps({"action": action.value})
        self.client.publish(topic, payload)
        logger.debug(f"Published to {topic}: {payload}")
