#!/usr/bin/env python3
"""Serve the site with live voice: python3 serve.py, then open http://localhost:8000

Finch hears spoken questions and Falcon reads any answer aloud. The Murf key stays in MURF_API_KEY on this machine and
is never sent to the browser. The server listens on this machine only. Before you put it on the internet, add sign-in
and rate limits, because every request spends your Murf credits.
"""
import json
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from voiceindex import voice

LONGEST_QUESTION, LONGEST_ANSWER = 2_000_000, 900  # bytes of audio (about a minute at 16 kHz), characters of text


class Site(SimpleHTTPRequestHandler):
    def reply(self, status, body, kind="application/json"):
        body = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/voice":
            return self.reply(200, {"ready": True})
        return super().do_GET()

    def do_POST(self):
        # Other websites open in the same browser must not be able to spend the key.
        here = (self.headers.get("Host") or "").rsplit(":", 1)[0] in ("localhost", "127.0.0.1")
        origin = self.headers.get("Origin")
        if not here or (origin and urlsplit(origin).netloc != self.headers.get("Host")):
            return self.reply(403, {"error": "Requests must come from this page."})
        limit = {"/api/hear": LONGEST_QUESTION, "/api/say": 8000}.get(self.path)
        if not limit:
            return self.reply(404, {"error": "Not found."})
        size = int(self.headers.get("Content-Length") or 0)
        if not 0 < size <= limit:
            return self.reply(413, {"error": "That is too long. Ask in under a minute."})
        body = self.rfile.read(size)
        try:
            if self.path == "/api/hear":
                return self.reply(200, {"text": voice.hear(body)[0]})
            text = str(json.loads(body)["text"])[:LONGEST_ANSWER]
            return self.reply(200, voice.say(text), "audio/mpeg")
        except voice.VoiceError as error:
            return self.reply(502, {"error": str(error)})
        except (ValueError, KeyError, TypeError):
            return self.reply(400, {"error": "That request could not be read."})


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    try:
        voice.key()
    except voice.VoiceError as error:
        raise SystemExit(str(error))
    print(f"Open http://localhost:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), partial(Site, directory=str(voice.ROOT / "site"))).serve_forever()
