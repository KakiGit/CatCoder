import os
import sys
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

CONFIG_FILE = "config.toml"
ENV_PREFIX = "BUTTON_CODER_"


class ServerConfig(BaseModel):
    host: str = "0.0.0.0"
    port: int = 8080
    workspace: str = "./workspace"


class MQTTConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = 1883
    topic_prefix: str = "button-coder"
    keepalive: int = 60
    username: Optional[str] = None
    password: Optional[str] = None


class ESP32CamConfig(BaseModel):
    stream_url: str = "http://192.168.1.100:81/stream"
    snapshot_url: str = "http://192.168.1.100/capture"
    pre_buffer_seconds: int = 10
    reconnect_delay: int = 5


class AudioConfig(BaseModel):
    directory: str = "./audio"
    default_sound: str = "default.mp3"


class ButtonActionConfig(BaseModel):
    audio: str
    message: str


class ButtonConfig(BaseModel):
    actions: dict[str, ButtonActionConfig] = Field(default_factory=dict)


class OpencodeConfig(BaseModel):
    api_url: str = "http://localhost:4096"
    working_folder: str = "~/button_coder_side_effect"
    max_concurrent_sessions: int = 1
    timeout: int = 120
    retry_attempts: int = 3
    max_queued_prompts: int = 2


class SessionConfig(BaseModel):
    timeout_seconds: int = 30
    date_format: str = "%Y%m%d%H%M%S"
    max_sessions: int = 100
    max_prompts_per_session: int = 3


class RemotionConfig(BaseModel):
    output_dir: str = "./remotion-videos"
    fps: int = 30
    resolution: tuple[int, int] = (1920, 1080)


class WebpageRecorderConfig(BaseModel):
    url: str = ""
    interval: int = 1
    output_format: str = "png"
    viewport_width: int = 1280
    viewport_height: int = 720


class Config(BaseModel):
    server: ServerConfig = Field(default_factory=ServerConfig)
    mqtt: MQTTConfig = Field(default_factory=MQTTConfig)
    esp32cam: ESP32CamConfig = Field(default_factory=ESP32CamConfig)
    audio: AudioConfig = Field(default_factory=AudioConfig)
    buttons: dict[str, ButtonConfig] = Field(default_factory=dict)
    opencode: OpencodeConfig = Field(default_factory=OpencodeConfig)
    session: SessionConfig = Field(default_factory=SessionConfig)
    remotion: RemotionConfig = Field(default_factory=RemotionConfig)
    webpage_recorder: WebpageRecorderConfig = Field(
        default_factory=WebpageRecorderConfig
    )


def _get_env_override(section: str, key: str) -> Optional[str]:
    env_var = f"{ENV_PREFIX}{section.upper()}_{key.upper()}"
    return os.environ.get(env_var)


def _apply_env_overrides(config_dict: dict) -> dict:
    for section_name, section_data in config_dict.items():
        if isinstance(section_data, dict):
            for key in list(section_data.keys()):
                env_value = _get_env_override(section_name, key)
                if env_value is not None:
                    section_data[key] = env_value
    return config_dict


def _expand_paths(config: Config) -> Config:
    path_mappings = [
        (config.server, "workspace"),
        (config.audio, "directory"),
        (config.remotion, "output_dir"),
    ]

    for obj, attr in path_mappings:
        current_path = getattr(obj, attr)
        expanded = os.path.expanduser(current_path)
        expanded = os.path.expandvars(expanded)
        setattr(obj, attr, expanded)

    return config


def _ensure_directories(config: Config) -> Config:
    directories = [
        config.server.workspace,
        config.audio.directory,
        config.remotion.output_dir,
    ]

    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)

    return config


def _find_config_file() -> Optional[Path]:
    candidates = [
        Path(CONFIG_FILE),
        Path.cwd() / CONFIG_FILE,
    ]

    for candidate in candidates:
        if candidate.exists():
            return candidate

    return None


def load_config(config_path: Optional[str | Path] = None) -> Config:
    if config_path is not None:
        config_file = Path(config_path)
        if not config_file.exists():
            raise FileNotFoundError(f"Config file not found: {config_path}")
    else:
        config_file = _find_config_file()

    if config_file is None:
        return _ensure_directories(_expand_paths(Config()))

    with open(config_file, "rb") as f:
        config_dict = tomllib.load(f)

    config_dict = _apply_env_overrides(config_dict)

    config = Config(**config_dict)
    config = _expand_paths(config)
    config = _ensure_directories(config)

    return config


_config: Optional[Config] = None


def get_config(reload: bool = False) -> Config:
    global _config
    if _config is None or reload:
        _config = load_config()
    return _config


def reset_config() -> None:
    global _config
    _config = None
