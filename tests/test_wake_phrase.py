import unittest

from backend.modules.voice_agent.application.wake_phrase import command_after_wake_phrase


class WakePhraseTests(unittest.TestCase):
    def test_persian_spellings(self):
        for name in ("فندق", "فندوق", "فندوغ", "فندوک", "فاندوگ", "فان دوگ", "فَندُق"):
            with self.subTest(name=name):
                self.assertEqual(command_after_wake_phrase(f"سلام، {name}، یک لطیفه بگو"), "یک لطیفه بگو")
                self.assertEqual(command_after_wake_phrase(name), "")

    def test_english_spellings(self):
        for name in ("Fandog", "Fandoq", "Fandok", "Fan Dog", "Fandoog", "Fandough", "Fan Doc", "Fandawg"):
            with self.subTest(name=name):
                self.assertEqual(command_after_wake_phrase(f"Hey, {name}, tell me a joke"), "tell me a joke")
                self.assertEqual(command_after_wake_phrase(name), "")

    def test_wake_name_as_misheard_by_speech_recognition(self):
        self.assertEqual(command_after_wake_phrase("Fando."), "")
        self.assertEqual(command_after_wake_phrase("فندور، ساعت چنده؟"), "ساعت چنده؟")
        self.assertIsNone(command_after_wake_phrase("Pandora"))
        self.assertIsNone(command_after_wake_phrase("I said Fando"))

    def test_sandog_kandog_and_kandok_as_wake_names(self):
        for name in (
            "Sandog", "San Dog", "San-Dog",
            "Kandog", "Kan Dog", "Kan-Dog",
            "Kandok", "Kan Dok", "Kan-Dok",
        ):
            with self.subTest(name=name):
                self.assertEqual(command_after_wake_phrase(f"{name}."), "")
                self.assertEqual(command_after_wake_phrase(f"Hey, {name}, what time is it?"), "what time is it?")
                self.assertIsNone(command_after_wake_phrase(f"I said {name}."))
                self.assertIsNone(command_after_wake_phrase(f"{name}s are here."))

    def test_sentence_middle_and_longer_words_do_not_wake(self):
        for transcript in ("دارم به فندق فکر می‌کنم", "فندق‌ها خوشمزه‌اند", "find dogs", "Fandogs", "say Fandog"):
            with self.subTest(transcript=transcript):
                self.assertIsNone(command_after_wake_phrase(transcript))
