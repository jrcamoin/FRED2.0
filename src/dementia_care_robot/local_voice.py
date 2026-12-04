"""On-device transcription and speech synthesis using preinstalled model files."""

import io
import os
import wave
from pathlib import Path
from threading import Lock

from .api_errors import RemoteServiceError
from .speech import SpeechNotConfigured


class LocalVoice:
    def __init__(self, data_dir: Path) -> None:
        models = data_dir / "models"
        self.whisper_path = Path(os.environ.get("ROBOT_LOCAL_WHISPER_PATH", models / "whisper-base.en")).expanduser()
        self.piper_path = Path(os.environ.get("ROBOT_LOCAL_PIPER_PATH", models / "en_US-lessac-medium.onnx")).expanduser()
        self._whisper = None
        self._piper = None
        self._transcription_lock = Lock()
        self._synthesis_lock = Lock()

    def transcribe(self, audio: bytes, content_type: str = "audio/webm") -> str:
        if not audio:
            raise ValueError("No audio was recorded")
        with self._transcription_lock:
            if self._whisper is None:
                if not all((self.whisper_path / name).is_file() for name in ("model.bin", "config.json", "tokenizer.json")):
                    raise SpeechNotConfigured("Install the local Whisper model and set ROBOT_LOCAL_WHISPER_PATH.")
                try:
                    from faster_whisper import WhisperModel
                    self._whisper = WhisperModel(
                        str(self.whisper_path.resolve()), device="cpu", compute_type="int8",
                        cpu_threads=2, local_files_only=True,
                    )
                except ImportError as error:
                    raise SpeechNotConfigured("Install FRED with the local-ai extra to enable Whisper.") from error
                except Exception as error:
                    raise RemoteServiceError("The local Whisper model could not be loaded.") from error
            try:
                segments, _ = self._whisper.transcribe(
                    io.BytesIO(audio), vad_filter=True, condition_on_previous_text=False,
                )
                transcript = " ".join(segment.text.strip() for segment in segments).strip()
            except Exception as error:
                raise ValueError("The recording could not be transcribed. Try a short recording.") from error
        if not transcript:
            raise ValueError("No speech was detected")
        return transcript

    def synthesize(self, text: str) -> bytes:
        with self._synthesis_lock:
            if self._piper is None:
                if not self.piper_path.is_file() or not self.piper_path.with_suffix(".onnx.json").is_file():
                    raise SpeechNotConfigured("Install the local Piper voice and set ROBOT_LOCAL_PIPER_PATH.")
                try:
                    from piper_tts import PiperVoice
                    self._piper = PiperVoice.load(self.piper_path)
                except ImportError as error:
                    raise SpeechNotConfigured("Install FRED with the local-ai extra to enable Piper.") from error
                except Exception as error:
                    raise RemoteServiceError("The local Piper voice could not be loaded.") from error
            try:
                output = io.BytesIO()
                with wave.open(output, "wb") as wav_file:
                    self._piper.synthesize_wav(text, wav_file)
                return output.getvalue()
            except Exception as error:
                raise RemoteServiceError("The local voice could not speak this reply.") from error
