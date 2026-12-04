import unittest

from backend.modules.voice_agent.application.wake_phrase import command_after_wake_phrase


class WakePhraseTests(unittest.TestCase):
    def test_persian_spellings(self):
        greeting = "\u0633\u0644\u0627\u0645\N{ARABIC COMMA}"
        joke_request = "\u06cc\u06a9 \u0644\u0637\u06cc\u0641\u0647 \u0628\u06af\u0648"
        for name in (
            "\u0641\u0646\u062f\u0642",  # Fandoq
            "\u0641\u0646\u062f\u0648\u0642",  # Fandooq
            "\u0641\u0646\u062f\u0648\u063a",  # Fandogh
            "\u0641\u0646\u062f\u0648\u06a9",  # Fandok
            "\u0641\u0627\u0646\u062f\u0648\u06af",  # Faandoog
            "\u0641\u0627\u0646 \u062f\u0648\u06af",  # Faan Doog
            "\u0641\u064e\u0646\u062f\u064f\u0642",  # Fandoq with diacritics
        ):
            with self.subTest(name=name):
                transcript = f"{greeting} {name}\N{ARABIC COMMA} {joke_request}"
                self.assertEqual(command_after_wake_phrase(transcript), joke_request)
                self.assertEqual(command_after_wake_phrase(name), "")

    def test_english_spellings(self):
        for name in ("Fandog", "Fandoq", "Fandok", "Fan Dog", "Fandoog", "Fandough", "Fan Doc", "Fandawg"):
            with self.subTest(name=name):
                self.assertEqual(command_after_wake_phrase(f"Hey, {name}, tell me a joke"), "tell me a joke")
                self.assertEqual(command_after_wake_phrase(name), "")

    def test_wake_name_as_misheard_by_speech_recognition(self):
        self.assertEqual(command_after_wake_phrase("Fando."), "")
        time_request = "\u0633\u0627\u0639\u062a \u0686\u0646\u062f\u0647\N{ARABIC QUESTION MARK}"
        transcript = f"\u0641\u0646\u062f\u0648\u0631\N{ARABIC COMMA} {time_request}"
        self.assertEqual(command_after_wake_phrase(transcript), time_request)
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
        for transcript in (
            # I'm thinking about hazelnuts.
            "\u062f\u0627\u0631\u0645 \u0628\u0647 \u0641\u0646\u062f\u0642 "
            "\u0641\u06a9\u0631 \u0645\u06cc\u200c\u06a9\u0646\u0645",
            # Hazelnuts are delicious.
            "\u0641\u0646\u062f\u0642\u200c\u0647\u0627 \u062e\u0648\u0634\u0645\u0632\u0647\u200c\u0627\u0646\u062f",
            "find dogs",
            "Fandogs",
            "say Fandog",
        ):
            with self.subTest(transcript=transcript):
                self.assertIsNone(command_after_wake_phrase(transcript))
