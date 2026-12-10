from unittest import TestCase
from unittest.mock import Mock

from dementia_care_robot.models import FamiliarMedia
from dementia_care_robot.reminiscence import PhotoSession


class PhotoSessionTests(TestCase):
    def test_photo_session_repeats_advances_and_finishes(self):
        first = FamiliarMedia("one", "Garden", "/local-media/one", description="Flowers")
        second = FamiliarMedia("two", "Beach", "/local-media/two")
        session = PhotoSession(lambda: [first, second])
        speech = Mock(return_value=True)
        started = session.command("start", speak=speech)
        self.assertEqual(started["photo"]["description"], "Flowers")
        self.assertTrue(started["sound"])
        speech.assert_called_once_with(session.PROMPT)
        self.assertEqual(session.command("repeat")["photo"], started["photo"])
        self.assertEqual(session.command("next")["photo"]["title"], "Beach")
        self.assertFalse(session.command("next")["active"])

    def test_late_voice_command_cannot_undo_stop_or_change_a_new_session(self):
        session = PhotoSession(lambda: [FamiliarMedia("one", "Garden", "/local-media/one")])
        started = session.command("start")
        session.command("stop")
        restarted = session.command("start")
        self.assertEqual(session.command("stop", started["revision"]), restarted)

    def test_only_intentional_short_commands_are_accepted(self):
        self.assertEqual(PhotoSession.voice_command("Next photo."), "next")
        self.assertEqual(PhotoSession.voice_command("Please stop."), "stop")
        self.assertIsNone(PhotoSession.voice_command("We stopped at the beach."))
        self.assertFalse(PhotoSession(lambda: []).command("start")["active"])
