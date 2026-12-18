# Test Fındıq

## Deterministic host tests

Run from the repository root after installing the [Python dependencies](../README.md#quick-start). These checks use test doubles and simulated device traffic for the paths they cover.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests
```

To exercise the robot transport without a board, run:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m unittest tests.test_robot_transport
```

## Measure real speech

Start the standard laptop pipeline with `--measure --verbose`. Use one stimulus at a time and wait for playback to finish. For idle wake trials, wait at least 30 seconds after the last playback. Cover both wake pronunciations, similar-sounding non-wake phrases, names, numbers, pauses, English words in Persian, background noise and silence. Record expected and observed transcripts, wake outcomes, reply correctness and missed or split utterances. Keep recordings and verbose transcripts local.

Use `after_vad_ms` for recognition latency and `after_speech_ms` for cumulative latency to first model text, synthesized audio and playback. Playback is the output transport's speaking signal. A wake-only acknowledgement has no model-text event. Count every stimulus, including silence. Exclude overlapping or split trials from timing statistics and report missing events separately.

For cold trials, restart the CLI and unload the Ollama model with `ollama stop MODEL` before each run. Replace `MODEL` with the model used in the trial. For warm trials, leave both running after a full response. Record sample counts, model versions, audio devices and test conditions. Report median and nearest-rank p95 for each stage and condition.

```powershell
.\.venv\Scripts\python.exe scripts/summarize_voice_measurements.py --run warm=warm.log --run cold=cold.log --stimuli warm=20 --stimuli cold=10
```

Use one CLI run per file. Add `--exclude warm:3` for a split or overlapping segment. The report omits transcripts and lists missing stage events and unobserved stimuli. Record speech and wake outcomes separately.

## Verify the laptop milestone

Run an offline multi-turn Persian conversation with the prepared models. Follow up in English, check silence expiry and verify that restarting the host clears conversation context. Use the configured Tiny-Ava Parisa voice for listening trials with names, numbers and mixed-language speech. Record pronunciation and time to playback. See the [laptop acceptance criteria](TASKS.md#laptop-milestone).

## Verify the physical robot

Use the [assembly guide](hardware/README.md#assembly-order) and the [USB and LAN integration steps](hardware/host-integration.md). Check a spoken turn, touch cancellation, mute persistence and recovery after disconnecting and reconnecting the host. Repeat critical checks with the enclosure closed. Record results against the [physical release acceptance criteria](TASKS.md#t15--validate-and-mount-the-complete-first-physical-robot).
