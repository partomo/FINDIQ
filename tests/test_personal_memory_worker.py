import sys
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from backend import main
from backend.modules.personal_memory.application.assistant import PersonalMemoryAssistant
from backend.modules.personal_memory.domain.facts import MemoryField
from backend.modules.personal_memory.infrastructure.sqlite_repository import SQLitePersonalMemoryRepository
from voice_worker_harness import LaptopVoiceSession


class PersonalMemoryWorkerTests(unittest.IsolatedAsyncioTestCase):
    async def test_explicit_facts_are_local_persistent_replaceable_and_validated(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            database = Path(temporary_directory) / "memory.sqlite3"
            repository = SQLitePersonalMemoryRepository(database)
            session = await LaptopVoiceSession.start(PersonalMemoryAssistant(repository))
            try:
                saved = await session.say("Remember that my name is Alice")
                self.assertIn("Alice", saved)
                self.assertTrue(session.model.requests.empty())

                recalled = await session.say("What is my name?")
                self.assertIn("Alice", recalled)
                self.assertTrue(session.model.requests.empty())

                replaced = await session.say("Change my name to Bob")
                self.assertIn("Bob", replaced)
                self.assertEqual(repository.get_fact(MemoryField.NAME), "Bob")
                self.assertTrue(session.model.requests.empty())

                invalid_birthday = await session.say("Remember that my birthday is February 30")
                self.assertIn("valid birthday", invalid_birthday)
                self.assertIsNone(repository.get_fact(MemoryField.BIRTHDAY))

                birthday_saved = await session.say("Remember that my birthday is May 2")
                self.assertIn("May 2", birthday_saved)
                invalid_replacement = await session.say("Change my birthday to February 30")
                self.assertIn("valid birthday", invalid_replacement)
                self.assertEqual(repository.get_fact(MemoryField.BIRTHDAY), "May 2")

                major_saved = await session.say("Remember that my field of study is robotics")
                self.assertIn("robotics", major_saved)
                major_recalled = await session.say("What is my field of study?")
                self.assertIn("robotics", major_recalled)
                major_replaced = await session.say("Change my major to design")
                self.assertIn("design", major_replaced)
                self.assertEqual(repository.get_fact(MemoryField.FIELD_OF_STUDY), "design")
                await session.say("Forget my major")
                self.assertIsNone(repository.get_fact(MemoryField.FIELD_OF_STUDY))

                pet_saved = await session.say("Remember that my dog's name is Rex")
                self.assertIn("Rex", pet_saved)
                pet_recalled = await session.say("What is my dog's name?")
                self.assertIn("Rex", pet_recalled)
                pet_replaced = await session.say("Change my dog's name to Rover")
                self.assertIn("Rover", pet_replaced)
                self.assertEqual(repository.get_fact(MemoryField.PET_NAMES), "Rover")
                await session.say("Forget my dog's name")
                self.assertIsNone(repository.get_fact(MemoryField.PET_NAMES))
                self.assertTrue(session.model.requests.empty())
            finally:
                await session.stop()

            reopened = SQLitePersonalMemoryRepository(database)
            self.assertEqual(reopened.get_fact(MemoryField.NAME), "Bob")
            restored_session = await LaptopVoiceSession.start(PersonalMemoryAssistant(reopened))
            try:
                restored = await restored_session.say("What is my name?")
                self.assertIn("Bob", restored)
                self.assertTrue(restored_session.model.requests.empty())

                forgotten = await restored_session.say("Forget my name")
                self.assertIn("forgot", forgotten)
                self.assertIsNone(reopened.get_fact(MemoryField.NAME))
                self.assertTrue(restored_session.model.requests.empty())
            finally:
                await restored_session.stop()

    def test_cli_memory_path_configures_laptop_store_and_leaves_robot_store_disabled(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            database = Path(temporary_directory) / "configured-memory.sqlite3"
            with ExitStack() as patches:
                patches.enter_context(patch.object(sys, "argv", ["findiq", "--memory-path", str(database)]))
                patches.enter_context(patch("backend.main.check_ollama"))
                patches.enter_context(patch("backend.modules.voice_agent.infrastructure.local_voice.build_stt"))
                patches.enter_context(patch("backend.modules.voice_agent.infrastructure.local_voice.build_tts"))
                patches.enter_context(
                    patch("backend.modules.voice_agent.infrastructure.local_voice.build_llm_service")
                )
                assemble = patches.enter_context(
                    patch("backend.modules.voice_agent.infrastructure.local_voice.assemble_voice_worker")
                )
                build_worker = main.voice_worker_factory(main.parse_arguments(), enable_personal_memory=True)
                build_worker(object(), object())
                personal_memory = assemble.call_args.kwargs["personal_memory"]
                personal_memory.handle("Remember that my name is Ada", "en")

                reopened = SQLitePersonalMemoryRepository(database)
                self.assertEqual(reopened.get_fact(MemoryField.NAME), "Ada")

                robot_build_worker = main.voice_worker_factory(main.parse_arguments())
                robot_build_worker(object(), object())
                self.assertIsNone(assemble.call_args.kwargs["personal_memory"])

    async def test_proposed_facts_need_an_immediate_affirmative_before_expiry(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            repository = SQLitePersonalMemoryRepository(Path(temporary_directory) / "memory.sqlite3")
            now = [100.0]
            listening_now = [10.0]
            assistant = PersonalMemoryAssistant(repository, clock=lambda: now[0])
            session = await LaptopVoiceSession.start(
                assistant,
                always_listen=False,
                turn_clock=lambda: listening_now[0],
            )
            try:
                proposal = await session.say("Fandog, I study robotics")
                self.assertIn("within 30 seconds", proposal)
                self.assertIsNone(repository.get_fact(MemoryField.FIELD_OF_STUDY))
                self.assertTrue(session.model.requests.empty())

                listening_now[0] += 31
                now[0] = 129.9
                await session.say("Fandog")
                accepted = await session.say("yes")
                self.assertIn("robotics", accepted)
                self.assertEqual(repository.get_fact(MemoryField.FIELD_OF_STUDY), "robotics")
                self.assertTrue(session.model.requests.empty())

                now[0] = 200.0
                await session.say("My name is Ada")
                now[0] = 230.0
                expired_yes = await session.send_to_model("yes")
                self.assertEqual(expired_yes[-1]["content"], "yes")
                self.assertIsNone(repository.get_fact(MemoryField.NAME))

                now[0] = 300.0
                await session.say("My name is Grace")
                unrelated = await session.send_to_model("Tell me a joke")
                self.assertEqual(unrelated[-1]["content"], "Tell me a joke")
                after_unrelated = await session.send_to_model("yes")
                self.assertEqual(after_unrelated[-1]["content"], "yes")
                self.assertIsNone(repository.get_fact(MemoryField.NAME))

                now[0] = 400.0
                await session.say("My name is Alice")
                refusal = await session.say("no")
                self.assertIn("did not save", refusal)
                self.assertIsNone(repository.get_fact(MemoryField.NAME))
                self.assertTrue(session.model.requests.empty())

                invalid_proposal = await session.say("My birthday is February 30")
                self.assertIn("valid birthday", invalid_proposal)
                self.assertIsNone(repository.get_fact(MemoryField.BIRTHDAY))
                after_invalid = await session.send_to_model("yes")
                self.assertEqual(after_invalid[-1]["content"], "yes")
                self.assertIsNone(repository.get_fact(MemoryField.BIRTHDAY))
            finally:
                await session.stop()

    async def test_notes_are_limited_ordered_and_deleted_by_exact_text(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            database = Path(temporary_directory) / "memory.sqlite3"
            repository = SQLitePersonalMemoryRepository(database)
            session = await LaptopVoiceSession.start(PersonalMemoryAssistant(repository))
            try:
                for note in ("call the dentist", "buy milk", "send the report", "book a haircut"):
                    response = await session.say(f"Save a note: {note}")
                    self.assertIn("saved", response)
                self.assertTrue(session.model.requests.empty())

                listed = await session.say("List my notes")
                self.assertIn("book a haircut; send the report; buy milk", listed)
                self.assertNotIn("call the dentist", listed)

                rejected = await session.say("Save a note: " + "x" * 121)
                self.assertIn("120 characters", rejected)
                self.assertNotIn("x" * 121, " ".join(repository.latest_notes(3)))

                inexact_delete = await session.say("Delete note: Buy Milk")
                self.assertIn("exact text", inexact_delete)
                self.assertIn("buy milk", repository.latest_notes(3))

                await session.stop()
                repository = SQLitePersonalMemoryRepository(database)
                session = await LaptopVoiceSession.start(PersonalMemoryAssistant(repository))
                restored_list = await session.say("List my notes")
                self.assertIn("book a haircut; send the report; buy milk", restored_list)

                exact_delete = await session.say("Delete note: buy milk")
                self.assertIn("deleted", exact_delete)
                self.assertNotIn("buy milk", repository.latest_notes(3))

                boundary_note = "x" * 120
                boundary_save = await session.say(f"Save a note: {boundary_note}")
                self.assertIn("saved", boundary_save)
                self.assertIn(boundary_note, repository.latest_notes(3))
                self.assertTrue(session.model.requests.empty())
            finally:
                await session.stop()

