"""Murf Falcon reads the story aloud. Murf Finch checks each clip and hears spoken questions."""
import difflib
import hashlib
import http.client
import json
import os
import re
import shutil
import subprocess
import uuid
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .build import ROOT

HOST = "https://api.murf.ai"
VOICE, LOCALE, MODEL, EARS = "Lydia", "en-UK", "falcon-2.1", "finch_global_1.0"
AUDIO, MANIFEST, PREFIX = ROOT / "site" / "audio", ROOT / "site" / "voice.js", "window.VOICE_CLIPS = "
# Written forms that a voice would stumble over.
SAID = [("τ³-Voice", "Tau Voice"), ("ServiceNow’s EVA", "ServiceNow’s Eva"), ("Türkiye", "Turkey"), ("’", "'"), ("AudioAgentBench", "Audio Agent Bench")]
KEYTERMS = ["Cekura", "Coval", "LiveKit", "Pipecat", "ElevenLabs", "Deepgram", "Cartesia", "AssemblyAI", "Murf", "Falcon", "Finch", "text to speech", "speech to text", "voice agent"]


class VoiceError(Exception):
    pass


def key():
    value = os.environ.get("MURF_API_KEY")
    if not value:
        raise VoiceError("Set MURF_API_KEY first.")
    return value


def _post(path, body, content_type):
    request = Request(HOST + path, data=body, headers={"api-key": key(), "Content-Type": content_type})
    try:
        with urlopen(request, timeout=60) as answer:
            return answer.read()
    except HTTPError as error:
        said = error.read(300).decode("utf-8", "replace")
        raise VoiceError("Murf refused the API key." if error.code in (401, 403) else f"Murf answered {error.code}: {said}") from None
    except (URLError, TimeoutError, http.client.HTTPException) as error:
        raise VoiceError(f"Murf did not answer: {error}") from None


def spoken(text):
    for written, said in SAID:
        text = text.replace(written, said)
    return text if text.endswith((".", "?", "!")) else text + "."


def say(text):
    """Speech for one passage, as MP3."""
    sound = _post("/v1/speech/stream", json.dumps({"text": spoken(text), "voiceId": VOICE, "locale": LOCALE, "model": MODEL, "format": "MP3", "sampleRate": 24000}).encode(), "application/json")
    if len(sound) < 2000:
        raise VoiceError("Murf sent an empty clip.")
    return sound


def squeeze(sound):
    """Murf sends 160 kbit/s. Speech needs far less, so the page loads faster if ffmpeg is installed."""
    if not shutil.which("ffmpeg"):
        return sound
    done = subprocess.run(["ffmpeg", "-v", "error", "-i", "pipe:0", "-map", "a", "-map_metadata", "-1", "-ac", "1", "-b:a", "48k", "-f", "mp3", "pipe:1"], input=sound, capture_output=True)
    return done.stdout if done.returncode == 0 and len(done.stdout) > 2000 else sound


def hear(sound, name="speech.wav"):
    """The transcript of one recording, and when its last word ends."""
    edge = uuid.uuid4().hex
    fields = {"model": EARS, "language_code": "en", "keyterms": json.dumps(KEYTERMS)}
    body = b"".join(f'--{edge}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields.items())
    body += f'--{edge}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode() + sound + f"\r\n--{edge}--\r\n".encode()
    answer = json.loads(_post("/v1/transcription/speech-to-text", body, f"multipart/form-data; boundary={edge}"))
    answer = answer.get("transcription", answer)
    return answer["text"], max((w["end"] for w in answer.get("words", [])), default=0)


def closeness(script, heard):
    """How much of the script the transcript repeats. Numbers are left out, as they can be written in many ways."""
    words = lambda text: [w for w in re.findall(r"[a-z']+", text.lower()) if w not in ("dollars", "percent", "point", "and")]
    return difflib.SequenceMatcher(None, words(script), words(heard), autojunk=False).ratio()


def passages(story):
    """Everything the page can read aloud, once each, in order."""
    out = list(story["headline"])
    for chapter in story["chapters"]:
        out += [chapter["title"], *chapter["text"], *chapter["so"]]
    for brief in story["briefs"].values():
        out += brief["text"] + brief["so"]
    for role in story["decisions"]:
        out += [f"{title}. {why}" for title, why, _ in role["do"]] + [role["watch"]]
    for answer in story["answers"]:
        out += answer["text"]
    return list(dict.fromkeys(out))


def clips():
    return json.loads(MANIFEST.read_text(encoding="utf-8").removeprefix(PREFIX).rstrip(";\n")) if MANIFEST.exists() else {"voice": VOICE, "clips": {}}


def record(story, limit=None, prune=False):
    """Record what is new, check it by ear, drop what is no longer said. With prune, only drop. Returns (recorded, kept, problems)."""
    old, fresh, problems = clips(), {}, []
    saved, narrator = old["clips"], old["voice"] if prune else VOICE  # a new narrator records everything again
    wanted = passages(story)[:limit]
    missing = [t for t in wanted if old["voice"] != narrator or t not in saved or not (AUDIO / saved[t][0]).exists()]
    todo = [] if prune else missing
    AUDIO.mkdir(exist_ok=True)

    def make(text):
        name = hashlib.sha256(f"{MODEL}|{VOICE}|{spoken(text)}".encode()).hexdigest()[:8] + ".mp3"
        for attempt in (1, 2):
            sound = say(text)
            heard, end = hear(sound, name)
            if closeness(spoken(text), heard) >= .8:
                (AUDIO / name).write_bytes(squeeze(sound))
                return text, [name, round(end, 2)], None
        return text, None, f"heard \"{heard[:90]}\" for \"{text[:90]}\""
    if todo:
        first = make(todo[0])  # a bad key stops here, before a hundred calls
        with ThreadPoolExecutor(4) as pool:
            for text, clip, problem in [first, *pool.map(make, todo[1:])]:
                if clip:
                    fresh[text] = clip
                else:
                    problems.append(problem)
    kept = {t: saved[t] for t in wanted if t in saved and t not in missing}
    now = {t: (fresh | kept)[t] for t in wanted if t in fresh or t in kept}
    MANIFEST.write_text(PREFIX + json.dumps({"voice": narrator, "clips": now}, ensure_ascii=False, indent=0) + ";\n", encoding="utf-8")
    for gone in {c[0] for c in saved.values()} - {c[0] for c in now.values()}:
        (AUDIO / gone).unlink(missing_ok=True)
    return len(fresh), len(kept), problems
