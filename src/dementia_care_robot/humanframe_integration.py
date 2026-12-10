"""Application adapters for the installed HumanFrame SDK, never raw hardware."""

from .api_errors import RemoteServiceError
from .config import offline_mode


class HumanFrameIntegration:
    def __init__(self, client=None):
        if client is None:
            from humanframe import HumanFrame
            client = HumanFrame()
        self.client = client

    def status(self):
        return self.client.status()

    def record_wav(self, duration=3):
        if type(duration) is not int or not 1 <= duration <= 10:
            raise ValueError("Robot microphone duration must be between 1 and 10 seconds")
        if not hasattr(self.client.audio, "record_wav"):
            raise RemoteServiceError("Update Core and redeploy FRED for SDK WAV recording.")
        caps = self.status().get("capabilities", {})
        if caps.get("record_utterance") is True:
            return self.client.audio.record_utterance(max_seconds=duration)
        return self.client.audio.record_wav(duration=duration)

    def start_native_tracking(self):
        caps = self.status().get("capabilities", {})
        if caps.get("native_face_tracking") is True:
            self.client.camera.track(autonomous=True)

    def track(self, preview=False):
        if not hasattr(self.client.camera, "track"):
            raise RemoteServiceError("Update Core and redeploy FRED for SDK face tracking.")
        caps = self.status().get("capabilities", {})
        if not caps.get("camera_tracking"):
            raise RemoteServiceError("Update HumanFrame Core: this Runtime has no face tracking service.")
        if caps.get("native_face_tracking") is True:
            return self.client.camera.track(preview=preview, autonomous=True)
        return self.client.camera.track(preview=preview)

    def camera_stream(self):
        if not hasattr(self.client.camera, "stream"):
            raise RemoteServiceError("Update Core and redeploy FRED for camera streaming.")
        if not self.status().get("capabilities", {}).get("camera_tracking"):
            raise RemoteServiceError("Update HumanFrame Core: camera streaming is unavailable.")
        return self.client.camera.stream()

    def say(self, text):
        """Speaker port used by conversation and scheduled reminders."""
        return self.client.audio.speak(text, wait=False, replace=True)

    def audio_status(self):
        return self.client.audio.status()

    def transcribe_local(self, audio, content_type="audio/wav"):
        capabilities = self.status().get("capabilities", {})
        if capabilities.get("transcription_local_only") is not True:
            raise RemoteServiceError("Local transcription is unavailable on this Runtime.")
        return self.client.audio.transcribe(audio, content_type=content_type, local_only=True)["text"]

    def transcribe(self, audio, content_type="audio/wav"):
        # Detect an old Runtime before requesting an endpoint it does not have.
        if not self.status().get("capabilities", {}).get("audio_transcription"):
            raise RemoteServiceError("Update HumanFrame Core first: this Runtime has no SDK audio transcription support.")
        if not hasattr(self.client.audio, "transcribe"):
            raise RemoteServiceError("Update Core and redeploy FRED to install the current SDK.")
        if offline_mode():
            return self.transcribe_local(audio, content_type)
        try:
            return self.client.audio.transcribe(audio, content_type=content_type)["text"]
        except Exception as error:
            raise RemoteServiceError(str(error)) from None


class HumanFrameModel:
    """Conversation uses Core's provider and keeps the existing safety prompt."""

    def __init__(self, bridge):
        self.bridge = bridge

    def reply(self, history, profile=None):
        from .conversation import OpenAICompatibleModel
        profile_text = ""
        if profile:
            fields = ("preferred_name", "important_people", "interests", "daily_routine",
                      "comforts", "usual_item_locations")
            profile_text = "\nCaregiver-provided context (use only when relevant):\n" + "\n".join(
                name + ": " + getattr(profile, name) for name in fields if getattr(profile, name).strip())
        messages = [{"role": "system", "content": OpenAICompatibleModel.SYSTEM_PROMPT + profile_text}]
        # Core accepts at most 50 messages / 32000 chars. Keep recent context.
        remaining = max(0, 32000 - len(messages[0]["content"]))
        recent = []
        for turn in reversed(history[-49:]):
            if len(turn.content) > remaining:
                break
            recent.append({"role": turn.role, "content": turn.content})
            remaining -= len(turn.content)
        messages.extend(reversed(recent))
        try:
            return self.bridge.client.llm.chat(messages, max_tokens=256)["text"]
        except Exception as error:
            raise RemoteServiceError(str(error)) from None
