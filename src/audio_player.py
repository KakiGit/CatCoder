from src.config import get_config
from src.models import ButtonAction
from pydub import AudioSegment
from pydub.playback import play
import multiprocessing as mp
from pathlib import Path
import logging
import os

logger = logging.getLogger(__name__)


class AudioPlayer:
    def __init__(self):
        self.config = get_config()
        self._sounds: dict[str, AudioSegment] = {}
        self._load_sounds()

    def _load_sounds(self):
        audio_dir = Path(self.config.audio.directory)
        if not audio_dir.exists():
            logger.warning(f"Audio directory not found: {audio_dir}")
            return

        default_path = audio_dir / self.config.audio.default_sound
        if default_path.exists():
            try:
                self._sounds["default"] = AudioSegment.from_mp3(default_path)
                logger.info(f"Loaded default sound: {default_path}")
            except Exception as e:
                logger.warning(f"Failed to load default sound: {e}")
        else:
            logger.warning(f"Default sound not found: {default_path}")

        for button_id, button_cfg in self.config.buttons.items():
            for action_name, action_cfg in button_cfg.actions.items():
                sound_path = action_cfg.audio
                if sound_path.startswith("~"):
                    sound_path = os.path.expanduser(sound_path)
                sound_path = Path(sound_path)
                if not sound_path.is_absolute():
                    sound_path = audio_dir / sound_path

                if sound_path.exists():
                    try:
                        key = f"{button_id}:{action_name}"
                        self._sounds[key] = AudioSegment.from_mp3(sound_path)
                        logger.info(f"Loaded sound for {key}: {sound_path}")
                    except Exception as e:
                        logger.warning(
                            f"Failed to load sound for {button_id}:{action_name}: {e}"
                        )
                else:
                    logger.warning(
                        f"Sound not found for {button_id}:{action_name}: {sound_path}"
                    )

    def play(self, button_id: str, action: ButtonAction):
        key = f"{button_id}:{action.value}"
        sound = self._sounds.get(key, self._sounds.get("default"))
        if sound:
            process = mp.Process(target=play, args=(sound,))
            process.start()
            process.detach()
            logger.debug(f"Playing sound for {key}")
        else:
            logger.warning(f"No sound for {key}")
