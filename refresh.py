#!/usr/bin/env python3
"""Refresh every chart, or only the named sources: python3 refresh.py coval cekura_tts"""
import sys
from datetime import datetime, timezone

from voiceindex import digest, page
from voiceindex.build import refresh

if __name__ == "__main__":
    today = datetime.now(timezone.utc).date()
    data = refresh(today, only=set(sys.argv[1:]) or None)
    digest.write(data, today)
    page.write(data)
    print(f"{len(data['series'])} series and {len(data['boards'])} benchmarks saved, {len(data['failed'])} sources unavailable.")
