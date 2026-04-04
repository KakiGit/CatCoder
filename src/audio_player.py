from src.config import get_config
from pydub import AudioSegment
from pydub.playback import play
import multiprocessing as mp
from pathlib import Path
import logging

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
            self._sounds["default"] = AudioSegment.from_mp3(default_path)
            logger.info(f"Loaded default sound: {default_path}")
        else:
            logger.warning(f"Default sound not found: {default_path}")

        for button_id, button_cfg in self.config.buttons.items():
            sound_path = audio_dir / button_cfg.audio
            if sound_path.exists():
                self._sounds[button_id] = AudioSegment.from_mp3(sound_path)
                logger.info(f"Loaded sound for {button_id}: {sound_path}")
            else:
                logger.warning(f"Sound not found for {button_id}: {sound_path}")

    def play(self, button_id: str):
        sound = self._sounds.get(button_id, self._sounds.get("default"))
        if sound:
            process = mp.Process(target=play, args=(sound,))
            process.start()
            process.detach()
            logger.debug(f"Playing sound for button: {button_id}")
        else:
            logger.warning(f"No sound for button: {button_id}")

    def preload_sound(self, button_id: str, sound_path: Path):
        if sound_path.exists():
            self._sounds[button_id] = AudioSegment.from_mp3(sound_path)
            logger.info(f"Preloaded sound: {button_id} -> {sound_path}")
        else:
            logger.warning(f"Cannot preload missing file: {sound_path}")
