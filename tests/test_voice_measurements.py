import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.summarize_voice_measurements import read_trials, summarize


class VoiceMeasurementTests(unittest.TestCase):
    def test_summary_reports_missing_events_and_nearest_rank_p95(self):
        trials = {number: {"transcript": float(number)} for number in range(1, 21)}
        result = summarize(trials, {1}, stimuli=22)
        self.assertEqual(result["unobserved_stimuli"], 2)
        self.assertEqual(result["stages"]["transcript"]["p95_ms"], 20)
        self.assertEqual(result["stages"]["playback"]["missing"], 19)

    def test_reads_mixed_logs_without_retaining_text(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "run.log"
            path.write_text("diagnostic line\n" + "\n".join(json.dumps(record) for record in [
                {"segment": 1, "event": "vad_end", "after_speech_ms": 500},
                {"segment": 1, "event": "transcript", "after_vad_ms": 25, "text": "private"},
            ]), encoding="utf-8")
            self.assertEqual(read_trials(path), {1: {"vad_end": 500, "transcript": 25}})

    def test_repeated_segments_require_separate_run_files(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "run.log"
            line = json.dumps({"segment": 1, "event": "vad_end", "after_speech_ms": 500})
            path.write_text(line + "\n" + line, encoding="utf-8")
            with self.assertRaises(ValueError):
                read_trials(path)
