"""Benchmark collectors. Each returns {"as_of": date, "entries": [...]} for one board.

An entry is {"name", "maker", "value"} plus optional "lo"/"hi" (the publisher's own
interval) and "note". Values are the publisher's figures in the board's unit. Nothing is
estimated, and a model missing upstream stays missing here.
"""
import csv
import io
import json
import re
import statistics
from datetime import datetime
from functools import cache
from html import unescape

CEKURA, TAU, EVA = "cekura-ai/cekura-bench", "sierra-research/tau2-bench", "ServiceNow/eva"
PIPECAT_STT, AIEWF = "pipecat-ai/stt-benchmark", "kwindla/aiewf-eval"
PICOVOICE_TTS, PICOVOICE_STT = "Picovoice/tts-latency-benchmark", "Picovoice/speech-to-text-benchmark"
OPEN_ASR, VOICEBENCH = "https://hf-audio-open-asr-leaderboard.hf.space", "MatthewCYM/VoiceBench"
COVAL, CEKURA_SITE, VOICE_OF_INDIA = "https://benchmarks.coval.ai", "https://benchmarks.cekura.ai", "https://voiceofindia.ai/data"
AUDIO_ARENA, VERIS = "https://audioarena.ai", "https://veris.ai"

MAKERS = [  # first match wins, checked against the model name
    (r"\bfalcon|murf", "Murf"), (r"zoom", "Zoom"), (r"\bscribe|eleven", "ElevenLabs"), (r"grok|xai", "xAI"),
    (r"gemini|chirp|google|latest-long", "Google"), (r"gpt|whisper|openai", "OpenAI"),
    (r"nova.*sonic|amazon|aws|polly", "Amazon"), (r"nova|flux|aura|deepgram", "Deepgram"),
    (r"sonic|\bink\b|cartesia", "Cartesia"), (r"universal|assembly", "AssemblyAI"), (r"mistral|voxtral", "Mistral"), (r"phonic", "Phonic"), (r"\bmuse", "Meta"), (r"\bglm", "Zhipu"), (r"^realtime", "OpenAI"), (r"dialt", "Dialt"),
    (r"azure|mai-|microsoft", "Microsoft"), (r"qwen", "Alibaba"), (r"ultravox", "Ultravox"),
    (r"parakeet|nemotron", "NVIDIA"), (r"moonshine", "Moonshine"), (r"soniox", "Soniox"), (r"fish", "Fish Audio"), (r"aircaps", "AirCaps AI"), (r"polyai", "PolyAI"), (r"sarvam", "Sarvam"), (r"krisp", "Krisp"),
    (r"speechmatics|linden", "Speechmatics"), (r"smallest|pulse", "Smallest AI"),
    (r"gradium", "Gradium"), (r"inworld", "Inworld"), (r"reson8", "Reson8"), (r"ibm", "IBM"),
    (r"picovoice|orca|cheetah|leopard", "Picovoice"), (r"vosk", "Vosk"), (r"apriel", "ServiceNow"),
]


# Names as Voice of India's leaderboard shows them.
VOI_STREAMING = {
    "murf_finch_1_stream_transcription": ("Finch-1", "Murf"),
    "microsoft_realtime_transcription": ("Realtime Transcription API", "Microsoft"),
    "gpt_realtime_transcription": ("GPT Realtime", "OpenAI"),
    "gpt-realtime-2_transcription": ("GPT Live Transcribe", "OpenAI"),
    "11labs_scribe_v2_realtime_transcription": ("Scribe v2 Realtime", "ElevenLabs"),
}
VOI_MAKERS = {"Murf AI": "Murf", "Amazon": "Amazon", "Mistral AI": "Mistral"}
# The site hides the older Microsoft run in these languages, where a newer one exists.
VOI_MICROSOFT_RETESTED = {"assamese", "bengali", "gujarati", "hindi", "kannada", "odia", "punjabi", "telugu"}
VERIS_WORDS = {"gpt-live": "GPT-Live", "openai": "OpenAI", "elevenlabs": "ElevenLabs", "livekit": "LiveKit", "polyai": "PolyAI", "ai": "AI"}
COVAL_MAKERS = {"xai": "xAI", "openai": "OpenAI", "elevenlabs": "ElevenLabs", "assemblyai": "AssemblyAI", "polyai": "PolyAI",
                "aircaps": "AirCaps AI", "fishaudio": "Fish Audio", "nari": "Nari Labs", "smallest": "Smallest AI", "speechify": "SpeechifyAI"}


def pretty(slug):
    """Readable form of a model slug: qwen3-tts-fast becomes Qwen3 TTS Fast."""
    known = {"tts": "TTS", "stt": "STT", "asr": "ASR", "gpt": "GPT", "rt": "RT", "us": "US", "en": "EN", "glm": "GLM"}
    return " ".join(known.get(w, w if any(c.isupper() for c in w) else w[:1].upper() + w[1:]) for w in re.split(r"[-_ ]+", slug))


def maker_of(name):
    return next((maker for pattern, maker in MAKERS if re.search(pattern, name, re.I)), "")


def table(text, header):
    """Rows of the first Markdown table whose header line contains every given label."""
    lines = text.splitlines()
    for number, line in enumerate(lines):
        if line.lstrip().startswith("|") and all(label in line for label in header):
            names = [c.strip() for c in line.strip().strip("|").split("|")]
            rows = []
            for row in lines[number + 2:]:
                if not row.lstrip().startswith("|"):
                    break
                rows.append(dict(zip(names, [c.strip() for c in row.strip().strip("|").split("|")])))
            return rows
    raise ValueError("results table not found")


def number(text):
    return float(re.search(r"-?[\d.]+", text.replace(",", ""))[0])


class Boards:
    def __init__(self, feeds):
        self.feeds = feeds
        self.today = feeds.today

    def collect(self, board):
        return getattr(self, board["source"])(board["ref"])

    def _latest(self, repo, folder, name):
        """Newest dated results folder, for example ck-eq/results/2026-12-10/results.json."""
        dated = [(re.search(r"(\d{4}-\d\d-\d\d)", f)[1], f) for f in self.feeds.files(repo, folder)
                 if f.endswith(name) and re.search(r"\d{4}-\d\d-\d\d", f)]
        day, path = max(dated)
        return day, json.loads(self.feeds.file(repo, path))

    # Cekura --------------------------------------------------------------------
    @cache
    def _cekura_tts(self):
        data = self.feeds.json(f"{CEKURA_SITE}/data/tts-benchmark.json")
        return {m["id"]: m for m in data["models"]}, {r["id"]: r for r in data["results"]}

    def cekura_tts(self, ref):
        models, results = self._cekura_tts()
        read = {
            "ttfa": lambda d, m: (d["latency"]["ttfa"]["p50"], *d["latency"]["ttfa"]["p50Ci95"]),
            "wer": lambda d, m: self._percent(d, "wordError", "oneShot", "wer"),
            "hard": lambda d, m: self._percent(d, "hardParts", "all", "rate"),
            "mos": lambda d, m: d["naturalness"]["mos"]["mean"],
            "price": lambda d, m: (m.get("price") or {}).get("usdPerMillionChars"),
        }[ref]
        entries = []
        for key, data in results.items():
            model = models[key]
            value = read(data, model)
            if value is None:
                continue
            entry = {"name": model["name"], "maker": model["vendor"],
                     "note": f"Tested {data['startedUtc'][:10]}, voice {model['voice']}"}
            if isinstance(value, tuple):
                value, entry["lo"], entry["hi"] = value
            if ref == "price":
                entry["note"] = model["price"]["basis"]
            entries.append({**entry, "value": value})
        return {"as_of": max(d["startedUtc"][:10] for d in results.values()), "entries": entries}

    @staticmethod
    def _percent(data, *path):
        for key in path:
            data = (data or {}).get(key)
        return None if data is None else 100 * data

    def cekura_stt(self, ref):
        data = self.feeds.json(f"{CEKURA_SITE}/data/stt-benchmark.json")
        stated = re.search(r'Last updated <time dateTime="(\d{4}-\d\d-\d\d)"', self.feeds.text(f"{CEKURA_SITE}/stt"))
        day = stated[1] if stated else data["generatedAt"][:10]
        field = {"wer": "overallWer", "ttfs": "ttfsP50", "price": "priceUsdPerHour"}[ref]
        return {"as_of": day, "entries": [
            {"name": r["model"], "maker": maker_of(r["model"]), "value": r[field],
             **({"note": r["priceNote"]} if ref == "price" and r.get("priceNote") else {})}
            for r in data["benchmark"]["results"] if r.get(field) is not None]}

    def cekura_turn(self, ref):
        day, data = self._latest(CEKURA, "ck-turn-real/results/", "results.json")
        entries = []
        for m in data["models"]:
            split = m["private"]
            if ref == "score":
                entries.append({"name": m["name"], "maker": m["maker"], "value": split["score"]["value"],
                                "lo": split["score"]["lo"], "hi": split["score"]["hi"]})
            else:
                entries.append({"name": m["name"], "maker": m["maker"], "value": split["replyS"]["p50"]})
        return {"as_of": day, "entries": entries}

    def cekura_red(self, ref):
        day, data = self._latest(CEKURA, "ck-red/results/", "results.json")
        return {"as_of": day, "entries": [
            {"name": a["name"], "maker": a["vendor"], "value": a["riskByAttacks"][-1],
             "note": "Speech to speech" if a["architecture"] == "s2s" else "Cascaded"} for a in data["agents"]]}

    def cekura_eq(self, ref):
        day, data = self._latest(CEKURA, "ck-eq/results/", "results.json")
        return {"as_of": day, "entries": [
            {"name": s["agent"], "maker": data["models"][key]["vendor"], "value": 100 * s["eq"],
             "lo": 100 * s["eq_ci95"][0], "hi": 100 * s["eq_ci95"][1]} for key, s in data["summary"].items()]}

    def cekura_s2s(self, ref):
        """CK-Synthetic-Task. The "all" suite is the pooled row that Cekura's page shows."""
        data = self.feeds.json(f"{CEKURA_SITE}/data/s2s-benchmark.json")
        models = {m["id"]: m for m in data["models"]}
        read = {"once": lambda r: 100 * r["overallPass"] / r["runs"], "every": lambda r: 100 * r["passAll"]["overall"] / r["scenarios"],
                "reply": lambda r: r["latencyP50Ms"] / 1000, "cost": lambda r: r.get("costPerMinuteUsd")}[ref]
        rows, pooled = [r for r in data["results"] if r["suite"] == "all"], []
        if not rows:  # older files give the two suites only
            raise ValueError("pooled results not found")
        for r in rows:
            passes = [p for p in data["results"] if p["model"] == r["model"] and p["suite"] != "all"]
            if ref in ("once", "every"):  # pooled by the counts, so a missing field cannot shift the result
                r = {**r, "overallPass": sum(p["overallPass"] for p in passes), "runs": sum(p["runs"] for p in passes),
                     "scenarios": sum(p["scenarios"] for p in passes), "passAll": {"overall": sum(p["passAll"]["overall"] for p in passes)}}
            if (value := read(r)) is not None:
                about = models[r["model"]]
                pooled.append({"name": about["name"], "maker": about["vendor"], "value": value, "note": about.get("setting", "")})
        return {"as_of": data["generatedAt"][:10], "entries": pooled}

    # Sierra tau-voice ------------------------------------------------------------
    @cache
    def tau_runs(self):
        """English base-task runs with the v1.0 simulated caller, so results stay comparable."""
        root = "web/leaderboard/public/submissions/"
        manifest = json.loads(self.feeds.file(TAU, root + "manifest.json"))
        runs = []
        for name in manifest["voice_submissions"]:
            data = json.loads(self.feeds.file(TAU, f"{root}{name}/submission.json"))
            domains = {k: v["pass_1"] for k, v in data["results"].items()}
            if data["methodology"].get("user_simulator") != "v1.0" or set(domains) != {"airline", "retail", "telecom"}:
                continue
            latency = [d["response_latency_mean"] for d in data.get("interaction_metrics", {}).get("domains", {}).values()
                       if d.get("response_latency_mean")]
            runs.append({"name": data["model_name"], "maker": data["model_organization"], "date": data["submission_date"],
                         "score": statistics.mean(domains.values()),
                         "latency": statistics.mean(latency) if len(latency) == 3 else None})
        return runs

    def tau_voice(self, ref):
        best = {}
        for run in self.tau_runs():
            if run[ref] is not None and (run["name"] not in best or run["score"] > best[run["name"]]["score"]):
                best[run["name"]] = run
        return {"as_of": max(r["date"] for r in best.values()), "entries": [
            {"name": r["name"], "maker": r["maker"], "value": r[ref], "note": f"Submitted {r['date']}"}
            for r in best.values()]}

    def tau_multilingual(self, ref):
        """The τ³-Voice multilingual board: pass rate at the first try, overall or in one language."""
        root = "web/leaderboard/public/submissions/"
        entries, days = [], []
        for name in json.loads(self.feeds.file(TAU, root + "manifest.json"))["voice_v2_submissions"]:
            about = json.loads(self.feeds.file(TAU, f"{root}{name}/benchmark-metadata.json"))
            summary = json.loads(self.feeds.file(TAU, f"{root}{name}/benchmark-submission.json"))["summary"]
            if not summary.get("complete") or about.get("submission_type") != "standard":
                continue
            score = summary["score"] if ref == "all" else (summary["by_language"].get(ref) or {}).get("score")
            if score is not None:
                days.append(about["submission_date"])
                entries.append({"name": about["model_name"], "maker": about.get("model_organization") or maker_of(about["model_name"]),
                                "value": 100 * score, "note": f"Submitted {about['submission_date']}"})
        return {"as_of": max(days), "entries": entries}

    # ServiceNow EVA -----------------------------------------------------------------
    def eva(self, ref):
        path = "website/src/data/leaderboardStats.json"
        kinds = {"s2s": "Speech to speech", "2-part": "Audio LLM + TTS", "cascade": "Cascaded"}
        entries = []
        for system in json.loads(self.feeds.file(EVA, path))["systems"]:
            metric = (system["clean"].get(ref) or {}).get("pooled")
            if not metric:
                continue
            scale = 1 if ref == "response_speed" else 100
            entries.append({"name": system["name"], "maker": "", "value": scale * metric["point"],
                            "lo": scale * metric["ci_lower"], "hi": scale * metric["ci_upper"],
                            "note": kinds.get(system["type"], system["type"])})
        return {"as_of": self.feeds.changed_on(EVA, path), "entries": entries}

    # Pipecat, aiewf-eval, Picovoice -----------------------------------------------------
    def pipecat_stt(self, ref):
        column = {"wer": "Pooled WER", "ttfs": "TTFS Median"}[ref]
        rows = table(self.feeds.file(PIPECAT_STT, "README.md"), ["Vendor", "Model", "Pooled WER", "TTFS Median"])
        months = [re.search(r"results/(\d{4}-\d\d)/", f) for f in self.feeds.files(PIPECAT_STT, "results/")]
        names = {"N/A": "default"}
        return {"as_of": max(m[1] for m in months if m), "entries": [
            {"name": f"{r['Vendor']} {names.get(r['Model'], r['Model'])}", "maker": r["Vendor"],
             "value": number(r[column])} for r in rows]}

    def aiewf(self, ref):
        rows = table(self.feeds.file(AIEWF, "README.md"), ["Model", "Pass Rate", "Non-Tool V2V Med"])
        column = {"pass": "Pass Rate", "latency": "Non-Tool V2V Med"}[ref]
        return {"as_of": self.feeds.changed_on(AIEWF, "README.md"), "entries": [
            {"name": r["Model"], "maker": maker_of(r["Model"]), "value": number(r[column])} for r in rows]}

    def picovoice_tts(self, ref):
        folder = "results/data/"
        names = {"elevenlabs_websocket": "ElevenLabs (streaming input)", "openai_tts": "OpenAI TTS",
                 "azure_tts": "Azure TTS", "espeak_ng": "eSpeak NG", "picovoice_orca": "Picovoice Orca",
                 "neu_tts_nano_q4_gguf": "NeuTTS Nano", "supertonic_tts_2": "Supertonic TTS 2",
                 "chatterbox_tts_turbo": "Chatterbox Turbo", "elevenlabs": "ElevenLabs"}
        entries = []
        for path in self.feeds.files(PICOVOICE_TTS, folder):
            if found := re.fullmatch(folder + r"results_tts_(\w+)\.json", path):
                data = json.loads(self.feeds.file(PICOVOICE_TTS, path))
                name = names.get(found[1], found[1].replace("_", " ").title().replace("Tts", "TTS"))
                entries.append({"name": name, "maker": maker_of(name), "value": 1000 * data["mean_first_token_to_speech"]})
        return {"as_of": self.feeds.changed_on(PICOVOICE_TTS, folder), "entries": entries}

    def picovoice_stt(self, ref):
        rows = table(self.feeds.file(PICOVOICE_STT, "README.md"), ["Engine", "LibriSpeech test-clean", "Average"])
        text = self.feeds.file(PICOVOICE_STT, "README.md")
        streaming = text[text.index("Amazon Transcribe Streaming") - 700:]
        rows += table(streaming, ["Engine", "LibriSpeech test-clean", "Average"])
        return {"as_of": self.feeds.changed_on(PICOVOICE_STT, "README.md"), "entries": [
            {"name": re.sub(r"\s+", " ", r["Engine"]), "maker": maker_of(r["Engine"]), "value": number(r["Average"])}
            for r in rows]}

    # Coval --------------------------------------------------------------------------
    def coval(self, ref):
        """The leaderboard table that Coval embeds in each page, over the window the page states."""
        page, metric = ref.split("/")
        html = self.feeds.text(f"{COVAL}/{page}")
        data = "".join(json.loads(f'"{part}"') for part in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', html, re.S))
        rows = [json.loads(m) for m in re.findall(r'\{"provider":"[^{}]*"metric_type"[^{}]*\}', data)]
        scale = 1000 if page == "stt" and metric != "WER" else 1  # the STT page gives seconds
        entries = [{"name": pretty(r["model"]), "maker": COVAL_MAKERS.get(r["provider"], pretty(r["provider"])),
                    "value": r["avg_value"] if metric == "WER" else r["p50"] * scale, "note": f"{r['sample_count']:,} samples"}
                   for r in rows if r["metric_type"] == metric and not r["insufficient_samples"]]
        return {"as_of": str(self.today), "entries": entries}

    # Voice of India --------------------------------------------------------------
    def voice_of_india(self, language):
        """Streaming models only, chosen the way the site's own Streaming filter does it."""
        context = ""
        if language == "hindi":
            rows = [r for r in csv.DictReader(io.StringIO(self.feeds.text(f"{VOICE_OF_INDIA}/hindi_oiwer_by_filter.csv")))
                    if r["test_set"] == "Private" and {r[k] for k in ("set_type", "age_range", "gender", "length")} == {"All"}]
            found = [(r["model"], VOI_MAKERS.get(r["creator"], r["creator"]), float(r["oiwer"]), int(r["samples"])) for r in rows
                     if re.search(r"stream|realtime|live", r["model"], re.I) or r["model"] == "Finch-1"]
            order = sorted(rows, key=lambda r: float(r["oiwer"]))
            context = f"With batch models included, {order[0]['model']} leads at {float(order[0]['oiwer']):.2f}%"
            finch = next((i for i, r in enumerate(order, 1) if r["model"] == "Finch-1"), None)
            context += f" and Murf Finch-1 is number {finch} of {len(order)}." if finch else "."
        else:
            found = []
            for part in ("base", "gpt", "murf"):
                lines = self.feeds.text(f"{VOICE_OF_INDIA}/stt-cube/{language}-{part}.csv").splitlines()
                heads = [line.split(":", 1)[1].split("|") for line in lines if line.startswith("#")]
                whole = [str(h.index("All")) for h in heads[2:]]
                for line in lines[len(heads):]:
                    cells = line.split(",")
                    if len(cells) == 9 and cells[2:7] == whole:
                        key = heads[1][int(cells[1])]
                        if key == "Microsoft_streaming_transcription" and language not in VOI_MICROSOFT_RETESTED:
                            key = "microsoft_realtime_transcription"
                        if key in VOI_STREAMING:
                            found.append((*VOI_STREAMING[key], float(cells[8]), int(cells[7])))
                        elif re.search(r"stream|realtime|live", key, re.I) and not key.startswith("Microsoft_streaming"):
                            found.append((pretty(key.removesuffix("_transcription")), maker_of(key), float(cells[8]), int(cells[7])))
        return {"as_of": str(self.today), "context": context, "entries": [
            {"name": name, "maker": maker, "value": value, "note": f"{n:,} recordings"} for name, maker, value, n in found]}

    # Open ASR Leaderboard ----------------------------------------------------------
    def open_asr(self, ref):
        """The table the public Space serves. The model cell is a link followed by badges."""
        parts = [c["props"].get("value") for c in self.feeds.json(OPEN_ASR + "/config")["components"]]
        table = next(v for v in parts if isinstance(v, dict) and "Average WER" in "".join(v.get("headers", [])))
        column = next(i for i, h in enumerate(table["headers"]) if h.startswith("Average WER"))
        stated = next(m for v in parts if isinstance(v, str) and (m := re.search(r"Last updated on (\d{1,2} \w+ \d{4})", v)))
        entries = []
        for row in table["data"]:
            cell = next(str(c) for c in row if "<a " in str(c))
            maker, _, name = re.search(r"<a [^>]*>([^<]+)</a>", cell)[1].partition("/")
            badges = [text for mark, text in (("Open weights", "Open weights"), ("Ensemble", "Combines several models")) if f'title="{mark}' in cell]
            entries.append({"name": name, "path": f"{maker}/{name}", "maker": maker_of(f"{maker} {name}") or maker, "value": float(row[column]), "note": ". ".join(badges)})
        return {"as_of": str(datetime.strptime(stated[1], "%d %B %Y").date()), "entries": entries}

    # VoiceBench ----------------------------------------------------------------------
    def voicebench(self, ref):
        page = self.feeds.file(VOICEBENCH, "docs/index.html")
        kinds = {"cascaded": "Speech to text plus a text model", "audiollm": "Audio in, text out",
                 "vision_audio_llm": "Vision and audio in, text out", "omni_hd": "Speech in and out, turn by turn",
                 "fullduplex": "Listens and speaks at once"}
        rows = re.findall(r'<tr [^>]*?data-arch="(\w+)"[^>]*data-overall="([\d.]+)">.*?class="model-name"[^>]*>([^<]+)<', page, re.S)
        return {"as_of": self.feeds.changed_on(VOICEBENCH, "docs/index.html"), "entries": [
            {"name": unescape(name), "maker": maker_of(name), "value": float(score), "note": kinds.get(kind, "")}
            for kind, score, name in rows]}

    # AudioAgentBench -------------------------------------------------------------------
    def audio_arena(self, ref):
        """Pass rate on real recorded speech: the mean of six tasks, each the mean of its runs, as the site shows it."""
        runs, days = {}, []
        for run in self.feeds.json(f"{AUDIO_ARENA}/api/leaderboard/runs?recent_per_group=20")["runs"]:
            if run["isReal"] and not run["rehydrated"] and run["passRate"] is not None:
                runs.setdefault(run["model"], {}).setdefault(run["benchmark"], []).append(run["passRate"])
                days.append(run["judgedAt"][:10])
        return {"as_of": max(days), "entries": [
            {"name": pretty(re.sub(r"-preview.*|^amazon\.|-v\d+:\d+$", "", model.replace("@", " "))), "maker": maker_of(model),
             "value": statistics.mean(statistics.mean(v) for v in tasks.values()), "note": f"{sum(map(len, tasks.values()))} runs"}
            for model, tasks in runs.items() if len(tasks) == 6]}

    # Veris AI ------------------------------------------------------------------------
    @cache
    def _veris(self, page):
        html = self.feeds.text(f"{VERIS}/{page}")
        return html, "".join(json.loads(f'"{part}"') for part in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', html, re.S))

    def veris(self, ref):
        html, data = self._veris("leaderboard")
        name = {"index": "Veris VAmoS Index", "billing": "VAmoS Billing"}[ref]
        plain = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
        stated = re.findall(r"(\d{1,2} \w{3,9} \d{4})[^\d]{0,4}" + (r"\d+ agents on all three benches " + name if ref == "index" else name + r"\b"), plain)
        day = str(datetime.strptime(stated[0], "%d %B %Y" if len(stated[0].split()[1]) > 3 else "%d %b %Y").date())
        if ref == "index":
            start = data.index('"rows":[', data.index(f'"name":"{name}"')) + 7
            rows = json.JSONDecoder().raw_decode(data[start:])[0]
            return {"as_of": day, "entries": [{"name": r["name"], "maker": maker_of(r["name"]), "value": r["completion"]} for r in rows]}
        entries = []
        for row in re.findall(r'<tr><td class="fw">(.*?)</tr>', self._veris("leaderboard/vamos-pro")[1], re.S):
            cells = [re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", "", c))).strip().replace("\u2011", "-") for c in row.split("</td>")]
            name = " ".join(VERIS_WORDS.get(w, w[:1].upper() + w[1:]) for w in cells[0].split()) if cells[0].islower() else cells[0]
            entries.append({"name": name, "maker": maker_of(name), "value": number(cells[2]), "note": f"{cells[7].capitalize()}. {cells[1]}"})
        return {"as_of": day, "entries": entries}
