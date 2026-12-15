"""Summarize local voice timing logs without including transcripts."""

import argparse
import json
import math
import statistics
from pathlib import Path

STAGES = ("transcript", "model_text", "synthesized_audio", "playback")


def read_trials(path: Path) -> dict[int, dict[str, float]]:
    trials: dict[int, dict[str, float]] = {}
    with path.open("rb") as probe:
        prefix = probe.read(2)
    encoding = "utf-16" if prefix in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
    with path.open(encoding=encoding, errors="replace") as log:
        for line in log:
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(record, dict):
                continue
            segment, event = record.get("segment"), record.get("event")
            if type(segment) is not int or event not in ("vad_end", *STAGES):
                continue
            key = "after_vad_ms" if event == "transcript" else "after_speech_ms"
            value = record.get(key)
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                continue
            trial = trials.setdefault(segment, {})
            if event == "vad_end" and event in trial:
                raise ValueError(f"Repeated segment {segment}; use one CLI run per file.")
            trial.setdefault(event, float(value))
    return trials


def summarize(trials: dict[int, dict[str, float]], excluded: set[int], stimuli: int | None = None) -> dict:
    if excluded - trials.keys():
        raise ValueError("An excluded segment does not exist in this run.")
    if stimuli is not None and stimuli < len(trials):
        raise ValueError("Stimulus count is smaller than the observed segment count.")
    included = [trial for number, trial in trials.items() if number not in excluded]
    stages = {}
    for stage in STAGES:
        values = sorted(trial[stage] for trial in included if stage in trial)
        stages[stage] = {
            "count": len(values),
            "missing": len(included) - len(values),
            "median_ms": round(statistics.median(values), 1) if values else None,
            "p95_ms": values[math.ceil(0.95 * len(values)) - 1] if values else None,
        }
    return {
        "stimuli": stimuli,
        "observed_segments": len(trials),
        "unobserved_stimuli": stimuli - len(trials) if stimuli is not None else None,
        "excluded_segments": sorted(excluded),
        "stages": stages,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="append", required=True, metavar="LABEL=PATH")
    parser.add_argument("--exclude", action="append", default=[], metavar="LABEL:SEGMENT")
    parser.add_argument("--stimuli", action="append", default=[], metavar="LABEL=COUNT")
    args = parser.parse_args()
    try:
        runs = dict(item.split("=", 1) for item in args.run)
        if len(runs) != len(args.run):
            raise ValueError("Run labels must be unique.")
        exclusions = {label: set() for label in runs}
        counts = dict(item.split("=", 1) for item in args.stimuli)
        for item in args.exclude:
            label, segment = item.rsplit(":", 1)
            exclusions[label].add(int(segment))
        if counts.keys() - runs.keys():
            raise ValueError("A stimulus count refers to an unknown run.")
        result = {
            label: summarize(read_trials(Path(path)), exclusions[label], int(counts[label]) if label in counts else None)
            for label, path in runs.items()
        }
    except (ValueError, KeyError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
