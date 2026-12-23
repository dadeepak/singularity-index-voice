#!/usr/bin/env python3
"""Record the story with Murf Falcon. Murf Finch checks each clip and times its words. Needs MURF_API_KEY.

Only passages that changed since the last run are recorded again.
With --prune, nothing is recorded: clips that are no longer said are deleted.
"""
import sys

from voiceindex import voice
from voiceindex.build import load

if __name__ == "__main__":
    try:
        recorded, kept, problems = voice.record(load()["story"], prune="--prune" in sys.argv)
    except voice.VoiceError as error:
        raise SystemExit(f"Nothing recorded. {error}")
    for problem in problems:
        print(f"::warning::clip left out: {problem}", file=sys.stderr)
    print(f"{recorded} passages recorded, {kept} unchanged, {len(problems)} left out.")
