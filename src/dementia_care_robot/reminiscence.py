"""A short local photo session. Commands are interpreted without a language model."""

import re
from threading import Lock


class PhotoSession:
    PROMPT = "Take a moment to look at this photo. What do you notice?"
    FINISH = "Thank you for looking at these photos with me."

    def __init__(self, photos):
        self.photos = photos
        self.lock = Lock()
        self.items = ()
        self.index = None
        self.prompt = ""
        self.revision = 0

    def state(self):
        with self.lock:
            return self._state()

    def _state(self):
        photo = self.items[self.index] if self.index is not None else None
        return {
            "active": photo is not None,
            "revision": self.revision,
            "photo": {"uri": photo.uri, "title": photo.title,
                      "description": photo.description} if photo else None,
            "prompt": self.prompt,
        }

    def command(self, command, expected=None, speak=None):
        with self.lock:
            if expected is not None and expected != self.revision:
                return self._state()
            if command == "start":
                self.items = tuple(self.photos())
                self.index = 0 if self.items else None
                self.prompt = self.PROMPT if self.items else "There are no photos yet."
            elif self.index is None:
                return self._state()
            elif command == "next" and self.index + 1 < len(self.items):
                self.index += 1
                self.prompt = self.PROMPT
            elif command in {"next", "stop"}:
                self.index = None
                self.items = ()
                self.prompt = self.FINISH
            elif command != "repeat":
                raise ValueError("Unknown photo session command")
            self.revision += 1
            result = self._state()
            if speak and (self.index is not None or command != "start"):
                result["sound"] = speak(self.prompt)
            return result

    @staticmethod
    def voice_command(text):
        words = " ".join(re.findall(r"[a-z]+", text.lower()))
        aliases = {"next photo": "next", "repeat that": "repeat", "stop please": "stop",
                   "please stop": "stop"}
        return aliases.get(words, words if words in {"next", "repeat", "stop"} else None)
