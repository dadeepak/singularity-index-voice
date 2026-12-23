"""The story at the top of the page: chapters, regional briefs, decisions and prepared answers.

Every number is read from the collected data at build time. A headline that makes a claim comes with a test. If fresh
data no longer supports it, the plainer headline is used and the refresh prints a warning. Text under "What to do" is
this site's own reading, and the page says so.
"""
import re
import statistics
import sys

from .periods import month_index

MONTHS = "January February March April May June July August September October November December".split()
VOICE = ("agents", "tts", "stt")
AGENT_TESTS = [("aiewf-pass", "Daily’s 30-turn chats"), ("audio-agent-bench", "AudioAgentBench"), ("tau-voice", "τ³-Voice"), ("eva-accuracy", "ServiceNow’s EVA"),
               ("cekura-task-every", "Cekura, three tries"), ("vamos-billing", "Veris billing calls")]
PART_TESTS = [("coval-stt-ttfs", "Coval, live"), ("cekura-stt-ttfs", "Cekura"), ("pipecat-stt-ttfs", "Pipecat"), ("coval-tts-ttfa", "Coval, live"), ("cekura-tts-ttfa", "Cekura"), ("picovoice-tts", "Picovoice")]
REPLY_TESTS = [("coval-s2s-v2v", "Coval, live"), ("cekura-reply", "Cekura, real calls"), ("aiewf-latency", "Daily"), ("tau-latency", "τ³-Voice"), ("eva-speed", "ServiceNow’s EVA")]
ERROR_TESTS = [("pipecat-stt-wer", "Pipecat’s count of errors that change the meaning"), ("cekura-stt-wer", "Cekura’s live audio"), ("coval-stt-wer", "Coval’s live audio"), ("assemblyai-stt", "AssemblyAI’s recordings"),
               ("open-asr", "Hugging Face’s nine recorded sets"), ("picovoice-stt", "Picovoice’s four recorded sets"), ("voi-stt-hindi", "Voice of India’s Hindi phone calls")]
# One row for each publisher, one board for each column: text to speech, speech to text, speech to speech, agents.
SCOREBOARDS = [("Coval", ("coval-tts-ttfa", "coval-stt-wer", "coval-s2s-v2v", None)), ("Voice of India", ("voi-tts-arena", "voi-stt-hindi", "voi-s2s-arena", None)), ("Cekura", ("cekura-tts-arena", "cekura-stt-wer", "cekura-task-every", "cekura-red")),
               ("Picovoice", ("picovoice-tts", "picovoice-stt", None, None)), ("Open ASR Leaderboard", (None, "open-asr", None, None)), ("Pipecat", (None, "pipecat-stt-wer", None, None)), ("AssemblyAI", (None, "assemblyai-stt", None, None)),
               ("VoiceBench", (None, None, "voicebench", None)), ("aiewf-eval (Daily)", (None, None, "aiewf-pass", None)), ("τ³-Voice (Sierra)", (None, None, None, "tau-voice")), ("EVA (ServiceNow)", (None, None, None, "eva-accuracy")),
               ("AudioAgentBench", (None, None, None, "audio-agent-bench")), ("Veris AI", (None, None, None, "vamos-billing"))]
SHORT = {"coval-tts-ttfa": "fastest start", "coval-stt-wer": "fewest errors", "coval-s2s-v2v": "fastest reply", "voi-tts-arena": "blind votes, Hindi", "voi-stt-hindi": "fewest errors, Hindi calls", "voi-s2s-arena": "blind votes, Hindi",
         "cekura-tts-arena": "blind votes, English", "cekura-stt-wer": "fewest errors", "cekura-task-every": "calls right three times", "cekura-red": "hardest to trick", "picovoice-tts": "fastest start", "picovoice-stt": "fewest errors", "open-asr": "fewest errors",
         "pipecat-stt-wer": "fewest errors in meaning", "assemblyai-stt": "fewest errors", "voicebench": "spoken questions", "aiewf-pass": "30-turn chats", "tau-voice": "tasks finished", "eva-accuracy": "accuracy", "audio-agent-bench": "long chats", "vamos-billing": "billing calls"}
LANGUAGES = {"en": "English", "es": "Spanish", "pt": "Portuguese", "hi": "Hindi", "zh": "Mandarin", "ko": "Korean"}


def month_name(period):
    return f"{MONTHS[int(period[5:7]) - 1]} {period[:4]}"


def times(ratio):
    return f"{ratio:.1f} times"


def count(value):
    for size, word in ((1e9, "billion"), (1e6, "million")):
        if value >= size:
            return f"{value / size:.1f} {word}".replace(".0 ", " ")
    return f"{round(value, -2):,.0f}" if value >= 1000 else f"{value:.0f}"


def word(value):
    names = "no one two three four five six seven eight nine ten eleven twelve".split()
    return names[value] if value < len(names) else str(value)


def ordinal(value):
    return f"{value}{'th' if value % 100 in (11, 12, 13) else {1: 'st', 2: 'nd', 3: 'rd'}.get(value % 10, 'th')}"


def capital(text):
    return text[0].upper() + text[1:]


def join(words):
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def rank_correlation(pairs):
    """Spearman's rho, with tied values sharing their average rank."""
    def ranks(values):
        order = sorted(values)
        return [order.index(v) + (order.count(v) - 1) / 2 for v in values]
    a, b = (ranks(list(side)) for side in zip(*pairs))
    return statistics.correlation(a, b)


class Story:
    def __init__(self, data):
        self.data, self.boards, self.series = data, data["boards"], data["series"]
        self.regions, self.softened = data["regions"], []
        self.month = self.regions["month"]
        self.year_ago = f"{int(self.month[:4]) - 1}{self.month[4:]}"

    def hero(self):
        """Price against speed for every text to speech service Cekura lists both for. Murf is labelled, as it powers the site."""
        points = [{"price": p / 1000, "ms": ms, "name": n, "maker": m, **({"murf": True} if m == "Murf" else {})} for p, ms, n, m in self.pairs("cekura-tts-price", "cekura-tts-ttfa")]
        named = {id(pick(points, key=lambda p: (p[k], p[o]))) for pick in (min, max) for k, o in (("price", "ms"), ("ms", "price"))}
        for maker in ("ElevenLabs", "OpenAI", "Google", "Cartesia", "Deepgram", "Microsoft"):  # widely known, so readers can place the rest
            named |= {id(p) for p in sorted((p for p in points if p["maker"] == maker), key=lambda p: p["ms"])[:1]}
        for p in points:
            if id(p) in named or p.get("murf"):
                p["label"] = True
        text = f"{len(points)} services, measured by Cekura. Cheaper is lower and faster is further left."
        ours = {k: next((e for e in self.boards[k]["entries"] if e.get("murf")), None) for k in ("cekura-tts-price", "cekura-tts-ttfa")}
        note = ""
        if all(ours.values()):
            price, wait = ours["cekura-tts-price"], ours["cekura-tts-ttfa"]
            place = lambda k, e: ("joint " if sum(o["rank"] == e["rank"] for o in self.boards[k]["entries"]) > 1 else "") + f"{ordinal(e['rank'])} of {len(self.boards[k]['entries'])}"
            note = f"Murf’s {price['name']} costs ${price['value'] / 1000:.3f} per 1,000 characters, {place('cekura-tts-price', price)} on price, and starts in {wait['value']:.0f} ms, {place('cekura-tts-ttfa', wait)} on speed. Murf powers this site, so it is labelled here."
        return {"points": points, "text": text, "note": note, "as_of": self.boards["cekura-tts-ttfa"]["as_of"], "median": [self.median("cekura-tts-price") / 1000, self.median("cekura-tts-ttfa")]}

    # Reading the data ---------------------------------------------------------------
    def best(self, board):
        return self.boards[board]["entries"][0]

    def median(self, board):
        return statistics.median(e["value"] for e in self.boards[board]["entries"])

    def growth(self, region, segment):
        points = self.regions["rows"][region]["downloads"][segment]
        return points[self.month] / points[self.year_ago] if points[self.year_ago] else None

    def level(self, region, *segments):
        return sum(self.regions["rows"][region]["downloads"][s][self.month] for s in segments)

    def pairs(self, first, second):
        """The same model on two boards of one platform, matched by maker and name."""
        other = {(e.get("maker"), e["name"]): e["value"] for e in self.boards[second]["entries"]}
        return [(e["value"], other[e.get("maker"), e["name"]], e["name"], e.get("maker", "")) for e in self.boards[first]["entries"] if (e.get("maker"), e["name"]) in other]

    def claim(self, name, holds, strong, plain):
        if holds:
            return strong
        self.softened.append(name)
        print(f"::warning::story/{name}: the data no longer supports \"{strong}\"", file=sys.stderr)
        return plain

    # Chapters ---------------------------------------------------------------------------
    def index(self):
        """The merged line. The claim has to hold for the whole index and with any one factor left out."""
        line = self.data["index"]
        at = lambda month, key="value": line[key][month_index(month) - month_index(line["months"][0])]
        end, year = line["months"][1], int(line["months"][1][:4])
        before = f"{year - 2}{end[4:]}"
        share, least = 100 - at(before), 100 - at(before, "high")  # the line starts at 0 and ends at 100
        words = next((w for limit, w in ((66.7, "More than two thirds"), (50, "More than half"), (33.4, "More than a third"), (25, "More than a quarter")) if least >= limit), None)
        long, older = 100 - at(before, "long"), at(before, "long") - at(f"{year - 4}{end[4:]}", "long")
        fast = bool(words) and at(end) == 100 and long > older  # the measures that began by 2010 have to agree
        n = sum(len(f["measures"]) for f in line["factors"])
        self.measures = n
        return {
            "title": self.claim("index", fast, "Voice AI is accelerating", "How fast is voice AI changing?"),
            "text": [f"The index went from {at(before):.0f} to {at(end):.0f} in two years. That is {words[0].lower() + words[1:]} of all the change on record." if fast else f"The index stands at {at(end):.0f}, against {at(before):.0f} two years ago.",
                     f"One line merges {n} public measures in {word(len(line['factors']))} factors, from research, chips and training data to speech APIs, agents, price and accuracy.",
                     "100 is the highest month so far, not a finish line.",
                     f"Count only the {word(line['long_n'])} measures with the longest history, and the last two years hold {long:.0f}% of the change."],
            "so": [],
            "sources": [["How the index is made", "about.html#method"]], "charts": [{"kind": "index"}]}

    def moved(self):
        ranked = sorted(self.data["index"]["factors"], key=lambda f: -f["lift"])
        low = lambda f: {"apis": "voice APIs", "agents": "voice agents"}.get(f["id"], f["name"].lower())
        s = lambda key: self.series[key]["points"]
        first, now = lambda key: s(key)[min(s(key))], lambda key: s(key)[max(s(key))]
        hours, known = s("hours-speech"), s("training-told")
        end = max(known)
        then, (told, listed) = f"{int(end[:4]) - 2}-12", [int(w) for w in re.findall(r"\d+", self.series["training-told"]["labels"][end])]
        stated = sorted(self.data["reports"]["hours"]["rows"], key=lambda r: -r["hours"])
        new = [r for r in stated if r["date"][:4] == self.data["index"]["months"][1][:4]]
        early = max(d for d in hours if d < f"{int(self.data['index']['months'][1][:4]) - 4}-01")  # the record five years ago
        return {
            "title": capital(join([low(f) for f in ranked[:3]])) + " moved it most",
            "text": [f"In the last two years, {low(ranked[0])} added {ranked[0]['lift']:.0f} points to the line. {capital(low(ranked[-1]))} added least.",
                     f"The most speech used to train one model went from {count(hours[early])} hours in {early[:4]} to {count(hours[max(hours)])} in {max(hours)[:4]}, by the makers’ own figures.{f" The most stated for a {new[0]['date'][:4]} model is {count(new[0]['hours'])}, by {new[0]['maker']}." if new and new[0]['hours'] < hours[max(hours)] else ''}",
                     *([f"Most makers now say little about training. Epoch AI lists {listed} speech models released in {end[:4]}, and {'none has' if not told else f'only {told} have' if told > 1 else 'only one has'} a known figure for computing power. In {then[:4]} it was {self.series['training-told']['labels'][then].removesuffix(' models')}."] if known[end] < known[then] and known[end] < 50 else []),
                     f"The best open model now gets {now('wer-open'):.0f}% of words wrong on a standard test. In {min(s('wer-open'))[:4]} it was {first('wer-open'):.0f}%."],
            "so": ["Test your suppliers again every quarter, and watch the factors you depend on, not only the line."],
            "sources": [["Every measure and its method", "about.html#measures-list"]],
            "charts": [{"kind": "bars", "title": "Points each factor added in two years", "caption": "The whole index runs from 0 to 100.", "unit": "", "spoken": True, "rows": [[f["name"], max(f["lift"], 0), f"{f['lift']:+.1f} points"] for f in ranked]},
                       {"kind": "bars", "title": "Hours of audio used to train recent models", "caption": f"As the makers state them, {min(r['date'] for r in stated)[:4]} to {max(r['date'] for r in stated)[:4]}. Each name links to its paper.", "unit": "", "id": "hours-speech",
                        "rows": [[f"{r['name']}, {r['maker']}", r["hours"], f"{int(r['date'][8:])} {month_name(r['date'])}. {'Weights public.' if r.get('weights') else 'Reported in a paper.'}", r["url"]] for r in stated]}]}

    def care(self):
        """Not part of the index: what leaders owe the people they call, and two figures for the question box."""
        s = lambda key: self.series[key]["points"]
        detect, cases, jobs = s("detect-per-make"), s("fake-voice-incidents"), s("callcentre-jobs")
        year, back = max(detect)[:4], f"{int(max(detect)[:4]) - 2}-12"
        so_far, before = self.series["detect-per-make"].get("so_far") == max(detect), f"{int(max(cases)[:4]) - 2}-12"
        end, start = max(jobs), "2020-01"
        fell = 100 * (1 - jobs[end] / jobs[start])
        return {
            "fakes": [f"{f'So far in {year} there are' if so_far else f'In {year} there were'} {detect[f'{year}-12']:.0f} papers on spotting fake voices for every 100 on making them. Two years earlier there were {detect[back]:.0f}.",
                      f"The AI Incident Database lists {cases[max(cases)]:.0f} incidents in {max(cases)[:4]} that used a cloned or synthetic voice, against {cases[before]:.0f} in {before[:4]}. Many entries describe allegations."],
            "jobs": f"US telephone call centres had {abs(fell):.0f}% {'fewer' if fell > 0 else 'more'} jobs in {month_name(end)} than in {month_name(start)}. The figures do not say why.",
            "duties": ["Get clear consent before you copy a voice, and keep the record.",
                       "Say at the start of a call that the caller is talking to an AI.",
                       "Always offer a way to reach a person.",
                       "Mark generated audio, so that others can detect it.",
                       "Publish failures as well as scores, in every language you sell in."]}

    def price(self):
        points = self.hero()["points"]
        sound = self.pairs("cekura-tts-price", "cekura-tts-mos")
        flat = abs(rank_correlation([p[:2] for p in sound])) < .3
        cost = self.boards["cekura-task-cost"]["entries"]
        return {
            "title": self.claim("price", flat, "A higher price does not mean a more natural voice", "What speech costs, and how fast it starts"),
            "text": [f"On Cekura’s test, the typical service charges {self.median('cekura-tts-price') / 10:.2g} cents per 1,000 characters and starts speaking in {self.median('cekura-tts-ttfa'):.0f} milliseconds.",
                     (f"Across {len(sound)} services there, price says almost nothing about the predicted naturalness of the voice." if flat else f"Prices run from ${points[0]['price']:.3f} to ${points[-1]['price']:.3f}.")
                     + f" A minute of speech to speech costs from ${cost[0]['value']:.3f} to ${cost[-1]['value']:.3f}."],
            "so": ["Shortlist on your own audio, then take the cheapest that passes."],
            "sources": [["Prices", "#cekura-tts-price"], ["Speed", "#cekura-tts-ttfa"], ["Naturalness", "#cekura-tts-mos"], ["Speech to speech", "#cekura-task-cost"]],
            "charts": [{"kind": "market", "title": "Price and speed of text to speech", "caption": self.hero()["text"]}]}

    def able(self):
        hard = min(AGENT_TESTS, key=lambda t: self.best(t[0])["value"])
        easy = max(AGENT_TESTS, key=lambda t: self.best(t[0])["value"])
        return {
            "title": self.claim("able", self.best("tau-voice")["value"] >= 80 and self.median(hard[0]) < 50, "The best agents finish most test calls. The typical one often fails.", "What voice agents can do today"),
            "text": [f"On {hard[1]}, the best agent finishes {self.best(hard[0])['value']:.0f}% and the typical one {self.median(hard[0]):.0f}%. On {easy[1]}, the best reaches {self.best(easy[0])['value']:.0f}%.",
                     f"Repeating it is harder. The typical model passed {self.median('cekura-task-once'):.0f}% of Cekura’s service calls in a single try, but only {self.median('cekura-task-every'):.0f}% in all three."],
            "so": ["Start with narrow calls you can check, and replay fifty of your own before you choose."],
            "sources": [[n, "#" + t] for t, n in AGENT_TESTS],
            "charts": [{"kind": "gaps", "title": "Calls or tasks finished, best and typical agent", "caption": "One test from each publisher. The tests differ, so compare the gaps.", "unit": "%", "marks": ["Typical", "Best"], "rows": self.rows(AGENT_TESTS)}]}

    def wait(self):
        seconds = lambda t: self.median(t) / (1000 if self.boards[t]["unit"] == "ms" else 1)
        parts, waits = sorted(seconds(t) for t, _ in PART_TESTS if not self.boards[t].get("vendor")), sorted(seconds(t) for t, _ in REPLY_TESTS)
        return {
            "title": self.claim("wait", 2 * parts[-1] < waits[0], "The parts are fast. The conversation is not.", "How long callers wait"),
            "text": [f"Across {word(len(waits))} publishers, the typical agent takes {waits[0]:.1f} to {waits[-1]:.1f} seconds to answer.",
                     f"Hearing and speaking take {1000 * parts[0]:.0f} to {1000 * parts[-1]:.0f} milliseconds each on independent tests. The rest is thinking, looking things up and judging when the caller has finished."],
            "so": ["Tune the language model, its systems and the turn-taking before you buy a faster voice."],
            "sources": [[n, "#" + t] for t, n in PART_TESTS + REPLY_TESTS],
            "charts": [{"kind": "gaps", "title": "Seconds until the caller hears something", "caption": "Best and typical result from each publisher.", "unit": "s", "marks": ["Typical", "Best"], "rows": self.rows(PART_TESTS[:3], "Hearing the caller") + self.rows(PART_TESTS[3:], "Starting to speak") + self.rows(REPLY_TESTS, "Whole reply")}]}

    def errors(self):
        typical = {n: self.median(t) for t, n in ERROR_TESTS}
        low, high = min(typical, key=typical.get), max(typical, key=typical.get)
        return {
            "title": self.claim("errors", typical[high] > 3 * typical[low], "Accuracy depends on the audio, so test on yours", "How often speech to text is wrong"),
            "text": [f"The typical service gets {typical[high]:.0f}% of words wrong on {high}, and {typical[low]:.1g}% on {low}.",
                     f"On real phone calls in Hindi, the best streaming model is at {self.best('voi-stt-hindi')['value']:.1f}% and the typical one at {self.median('voi-stt-hindi'):.1f}%."],
            "so": ["Ask vendors for results on names, numbers and noisy lines, in the languages you serve."],
            "sources": [[n, "#" + t] for t, n in ERROR_TESTS],
            "charts": [{"kind": "gaps", "title": "Words that speech to text gets wrong", "caption": "One test from each publisher. Lower is better.", "unit": "%", "top": 16, "marks": ["Typical", "Best"], "rows": self.rows(ERROR_TESTS)}]}

    def tokens(self):
        """What OpenRouter’s users pay to make or read media, from its own annual report."""
        told = self.data["reports"]["tokens"]
        price = {r["name"]: r["price"] for r in told["rows"]}
        speech, video = min(price["Speech to text"], price["Text to speech"]), price["Video"]
        share = sum(r["share"] for r in told["rows"] if r["name"] in ("Speech to text", "Text to speech"))
        return {
            "title": self.claim("tokens", speech > video, "On OpenRouter, speech costs more per token than video", "What media costs per token on OpenRouter"),
            "text": [f"OpenRouter routes requests to hundreds of models. Its users paid ${price['Text to speech']:.2f} per million tokens to make speech and ${price['Speech to text']:.2f} to transcribe it, against ${video:.2f} for video and ${price['Image']:.2f} for images.",
                     f"Speech was {share:.2f}% of the tokens it could classify over the year to {month_name(told['date'])}."],
            "so": ["Compare the cost of a finished minute, not of a token. Models count speech tokens differently."],
            "sources": [[told["source"], told["url"]]],
            "charts": [{"kind": "bars", "title": "Dollars per million tokens", "caption": f"{told['source']}. Data to {month_name(told['date'])}.", "url": told["url"], "unit": "$", "rows": [[r["name"], r["price"], f"{r['share']:.2f}% of classified tokens"] for r in told["rows"]]}]}

    def rows(self, tests, group=None):
        size = lambda t: 1000 if self.boards[t]["unit"] == "ms" else 1
        return [{"id": t, "name": n + (" (vendor)" if self.boards[t].get("vendor") else ""), "from": self.median(t) / size(t), "to": self.best(t)["value"] / size(t), "detail": self.best(t)["name"], **({"group": group} if group else {})} for t, n in tests]

    def where(self):
        share = lambda r, *s: 100 * self.level(r, *s) / self.level("world", *s)
        apac = {s: self.growth("apac", s) for s in VOICE}
        served = {g["name"]: g["per_10m"] for g in self.regions["served"]}
        hub = next((c for c in self.regions["rows"]["apac"]["countries"] if c["name"] == "Singapore"), None)
        rest = (self.level("apac", *VOICE) - hub["voice"]) / (sum(self.regions["rows"]["apac"]["downloads"][s][self.year_ago] for s in VOICE) - hub["before"]) if hub else None
        apart = share("amer", "agents") > 70 and apac["tts"] > 1.2 * max(self.growth(r, "tts") for r in ("amer", "emea"))
        return {
            "title": self.claim("where", apart, "The Americas lead on agents. Text to speech grows fastest in Asia Pacific.", "Where voice is being built"),
            "text": [f"The Americas account for {share('amer', 'agents'):.0f}% of the downloads of voice agent toolkits for Python.",
                     f"In Asia Pacific, downloads of text to speech reached {times(apac['tts'])} last year’s level and speech to text {times(apac['stt'])}."
                     + (f" Without Singapore, whose cloud hubs serve many countries, voice downloads there still reached {times(rest)}." if rest else ""),
                     f"For every ten million speakers, Hugging Face has {served['Italian']:.0f} speech models for Italian and {served['Hindi']:.0f} for Hindi."],
            "so": ["Read your own region before you choose a language, a price or a launch market."],
            "sources": [["PyPI records, by ClickHouse", "https://clickpy.clickhouse.com/"], ["Hugging Face", "https://huggingface.co/models?pipeline_tag=automatic-speech-recognition"], ["Unicode CLDR", "https://cldr.unicode.org/"]],
            "charts": []}

    def scoreboards(self):
        """Who is first on each publisher’s main test. Publishers whose terms bar copying are linked to instead."""
        cell = lambda board: None if not board else {"board": board, "name": self._first(board), "what": SHORT[board]}
        return [{"platform": name, "cells": [cell(b) for b in boards]} for name, boards in SCOREBOARDS]

    def _first(self, board):
        names = [e["name"].split(" (")[0].rstrip("*") for e in self.boards[board]["entries"] if e["rank"] == 1]
        return names[0] if len(names) == 1 else f"{len(names)} tied"

    # Regions ---------------------------------------------------------------------------------
    def briefs(self):
        out = {}
        for region in self.regions["regions"]:
            key, said = region["id"], region["said"]
            row = self.regions["rows"][key]
            grew = {s: self.growth(key, s) for s in VOICE}
            names = {"agents": "voice agent toolkits", "tts": "text to speech", "stt": "speech to text"}
            order = sorted(VOICE, key=lambda s: -grew[s])
            share, fair = self.level(key, *VOICE) / self.level("world", *VOICE), self.level(key, "base") / self.level("world", "base")
            top = row["countries"][0]
            part = top["voice"] / self.level(key, *VOICE)
            text = [f"In {month_name(self.month)}, {said} downloaded Python voice packages {count(self.level(key, *VOICE))} times" + ("." if key == "world" else f", {100 * share:.0f}% of the world total." if share >= .01 else ", under 1% of the world total.")]
            text.append(f"Over a year, {names[order[0]]} grew fastest, to {times(grew[order[0]])} the earlier level, and {names[order[-1]]} slowest, to {times(grew[order[-1]])}.")
            text.append(f"{'The ' if top['name'] in ('United States', 'United Kingdom', 'Netherlands') else ''}{top['name']} accounts for {100 * part:.0f}% of it" + (", though its cloud hubs also serve other countries." if top["name"] in ("United States", "Singapore", "Germany", "Netherlands", "Ireland") else "."))
            # Much Chinese work is shared on ModelScope, so a Hugging Face count would understate it.
            thin = min((l for l in row["languages"] if l["speakers"] >= .04 * row["people"] and l["code"] not in ("en", "zh")), key=lambda l: l["per_10m"], default=None)
            if thin and key != "world":
                text.append(f"Among its larger languages, {thin['name']} is the least served, with {thin['per_10m']:.0f} public speech models for every ten million speakers.")
            so, base = [], self.level(key, *VOICE)
            if key != "world":
                if grew["agents"] > self.growth("world", "agents"):
                    so.append("Agent building is speeding up faster here than worldwide. Bring agent tools and support first.")
                else:
                    so.append(f"{capital(names[order[0]])} is taking off faster than agents here. Lead with that, and let agents follow.")
                if thin and thin["per_10m"] < self._served("English"):
                    so.append(f"{thin['name']} is open ground. It has fewer public models for each speaker than English.")
                if base < 2e6:
                    so.append("The base is small, so one large user can move these figures. Check them with local customers.")
            else:
                so.append("Growth, language gaps and rules differ more between regions than the world total suggests.")
            rules = [r["place"] for r in self.regions["rules"] if key in r["regions"]]
            if rules:
                so.append(f"Check the rules on labelling AI voices for {join([('the ' if p in ('European Union', 'United States') else '') + p for p in rules])}.")
            out[key] = {"text": text, "so": so, "share": round(share, 4), "lean": round(share / fair, 4), "level": base,
                        "growth": {s: round(grew[s], 4) for s in VOICE}, "papers": row["papers"][max(row["papers"])]}
        return out

    # Decisions --------------------------------------------------------------------------------
    def decisions(self):
        b, m = self.best, self.median
        indic = [self.boards[k] for k in self.boards if self.boards[k].get("group") == "voi-stt-hindi"]
        worst = max(indic, key=lambda x: x["entries"][0]["value"])
        language = worst["title"].split()[0]
        medians = {n: statistics.median(e["value"] for e in self.boards[f"tau-multi-{k}"]["entries"]) for k, n in LANGUAGES.items()}
        weak, strong = min(medians, key=medians.get), max(medians, key=medians.get)
        realtime = self.series["livekit-realtime"]["points"]
        end = max(realtime)
        cost = self.boards["cekura-task-cost"]["entries"]
        near = sum(e["value"] < 300 for e in self.boards["coval-tts-ttfa"]["entries"])
        return [
            {"id": "tts", "name": "Text to speech", "do": [
                ["Sell what is still hard", f"The best service reads {b('cekura-tts-hard')['value']:.0f}% of codes, terms and numbers correctly, the typical one {m('cekura-tts-hard'):.0f}%.", "cekura-tts-hard"],
                ["Do not sell speed alone", f"{near} of {len(self.boards['coval-tts-ttfa']['entries'])} services start in under 300 milliseconds on Coval’s live test.", "coval-tts-ttfa"],
                ["Go where models are few", f"Hindi has {self._served('Hindi'):.0f} public speech models for every ten million speakers. Italian has {self._served('Italian'):.0f}.", None]],
             "watch": f"Speech-to-speech models skip your product. LiveKit connected to {realtime[end]} such providers in {month_name(end)}, up from {realtime[f'{int(end[:4]) - 1}{end[4:]}']} a year earlier."},
            {"id": "stt", "name": "Speech to text", "do": [
                ["Compete on the words that matter", f"On mistakes that change the meaning, Pipecat puts the best service at {b('pipecat-stt-wer')['value']:.2g}% and the typical one at {m('pipecat-stt-wer'):.2g}%.", "pipecat-stt-wer"],
                ["Go where errors are high", f"On phone calls in India, the best streaming model misses {b('voi-stt-hindi')['value']:.0f}% of words in Hindi and {worst['entries'][0]['value']:.0f}% in {language}.", worst["id"]],
                ["Expect free rivals", f"The best open model on Hugging Face’s test gets {min(self.series['wer-open']['points'].values()):.0f}% of words wrong. Anyone can run it.", "open-asr"]],
             "watch": f"The lowest list price of an hour fell from ${self.series['price-stt']['points'][min(self.series['price-stt']['points'])]:.2f} to ${self.series['price-stt']['points'][max(self.series['price-stt']['points'])]:.3f} between {month_name(min(self.series['price-stt']['points']))} and {month_name(max(self.series['price-stt']['points']))}."},
            {"id": "sts", "name": "Speech to speech", "do": [
                ["Fix repeat success first", f"The typical model passes {m('cekura-task-once'):.0f}% of single tries, but {m('cekura-task-every'):.0f}% of calls three times in a row.", "cekura-task-every"],
                ["Hold up in long calls", f"Over 30 turns on Daily’s test, the typical model gets {m('aiewf-pass'):.0f}% of turns right and the best {b('aiewf-pass')['value']:.0f}%.", "aiewf-pass"],
                ["Even out the languages", f"On τ³-Voice the typical model finishes {medians[strong]:.0f}% of tasks in {strong} and {medians[weak]:.0f}% in {weak}.", "tau-multi"]],
             "watch": f"Costs run from ${cost[0]['value']:.3f} to ${cost[-1]['value']:.3f} a minute. Publish yours."},
            {"id": "agents", "name": "Voice agents", "one": "voice agent", "do": [
                ["Pick one job and guarantee it", f"The best agent finishes {b('tau-voice')['value']:.0f}% of tasks on τ³-Voice but {b('vamos-billing')['value']:.0f}% of Veris’s billing calls.", "vamos-billing"],
                ["Keep every model replaceable", f"τ³-Voice has had {word(len(self.series['tau-frontier']['points']))} leaders since {month_name(min(self.series['tau-frontier']['points']))}.", "tau-frontier"],
                ["Limit what it may do alone", f"After five attempts to trick it, the typical agent carried a risk score of {m('cekura-red'):.0f}% on Cekura’s test.", "cekura-red"]],
             "watch": "Rules on telling callers that they are talking to an AI differ by country."},
            {"id": "buyers", "name": "Buying, not building", "do": [
                ["Pilot on routine calls", "Choose calls where a machine can check the outcome, and keep a person one step away.", "tau-voice"],
                ["Ask for five numbers", "Success three times in a row, reply time on a phone line, cost of a finished call, results under attack, and results in each language you serve.", "cekura-task-every"],
                ["Write the exit into the contract", "Own your recordings, prompts and test calls. The best vendor today may not be the best next quarter.", None]],
             "watch": "Ask who gave the voice, on what terms, and how a caller can object."}]

    def _served(self, name):
        return next((g["per_10m"] for g in self.regions["served"] if g["name"] == name), 0)

    # Prepared answers --------------------------------------------------------------------------
    def answers(self, chapters, briefs):
        b, m = self.best, self.median
        by, care = {c["id"]: c for c in chapters}, self.care()
        say = lambda board, unit="": (lambda e: f"{e['name']}{' by ' + e['maker'] if e.get('maker') and e['maker'] not in e['name'] else ''}")(b(board))
        out = []

        def add(key, question, words, text, chart=None, region=None):
            out.append({"id": key, "q": question, "words": words, "text": text if isinstance(text, list) else [text], **({"chart": chart} if chart else {}), **({"region": region} if region else {})})
        add("summary", "What is the short version?", "summary overview tldr main point headline gist takeaway conclusion",
            [c["title"] if c["title"].endswith((".", "?")) else c["title"] + "." for c in chapters if c["id"] != "tokens"])
        add("index", "What is the Voice Singularity Index?", "index singularity line score number mean meaning method made calculate merged unified 100 accelerating", by["index"]["text"])
        grew, (last, now) = {s: self.growth("world", s) for s in VOICE}, self.regions["money"]["years"]
        add("growth", "How fast is voice growing?", "growth demand adoption market downloads trend increase growing fast", [f"In {month_name(self.month)}, developers downloaded voice agent toolkits {times(grew['agents'])} as often as a year before.", f"Speech to text libraries were at {times(grew['stt'])} last year’s level, and text to speech at {times(grew['tts'])}."], "share-dl-agents")
        add("funding", "How much money is going into voice?", "funding raised investment investors venture capital money round valuation deals crunchbase", f"Voice companies raised ${now['raised']} billion in {now['year']} by {now['until']}, against ${last['raised']} billion in all of {last['year']}, in {now['deals']} deals instead of {last['deals']}. That is Crunchbase’s count.")
        add("mcp", "How widely are voice MCP servers used?", "mcp server servers tool tools assistant plug connector", f"Python packages with both MCP and a voice word in their name had {list(self.series['share-dl-mcp']['points'].values())[-1]:.2f} downloads for every 1,000 of a common building block in {month_name(max(self.series['share-dl-mcp']['points']))}. That is small, but there were none before November 2024.", "share-dl-mcp")
        run = self.series["compute-voice"]["points"]
        add("hardware", "What hardware does voice AI run on?", "hardware gpu gpus chip chips compute computing nvidia infrastructure infra training power", [f"The largest known training run for a model that handles speech used {count(run[max(run)] / run[max(d for d in run if d < '2016')])} times the computing power of the record at the end of 2015, by Epoch AI’s count.", "Nobody publishes how many chips are set aside for voice, so the index uses training runs, the efficiency of AI chips and the software that runs speech on them."], "compute-voice")
        add("tokens", "How much do people spend on speech tokens?", "token tokens openrouter media video image generation game spend usage", by["tokens"]["text"])
        add("consent", "How do we use AI voices responsibly?", "ethics ethical moral responsible consent clone cloning disclose honest fair people trust duty", care["duties"])
        add("fakes", "Are faked voices a growing problem?", "fake fakes faked deepfake deepfakes scam scams fraud impersonation incident incidents detect detection spot protection", care["fakes"], "detect-per-make")
        add("jobs", "Is voice AI replacing call centre jobs?", "jobs job work employment replace replacing call centre center people staff", care["jobs"], "callcentre-jobs")
        add("best-agent", "Which voice agent is best right now?", "best top leading voice agent agents leader model winner strongest", [f"It depends on the test. {say('tau-voice')} leads τ³-Voice in English with {b('tau-voice')['value']:.0f}%.",
            f"{say('audio-agent-bench')} leads AudioAgentBench, {say('cekura-task-every')} leads Cekura’s repeat calls, and {say('vamos-billing')} leads Veris’s billing calls."], "tau-voice")
        add("reliable", "Can I trust an agent without supervision?", "trust reliable reliability consistent supervision unattended unsupervised alone run let safe safely production ready autonomy human", [by["able"]["text"][1], "Put limits, confirmation steps and a route to a person around anything that moves money or changes a record."], "cekura-task-every")
        add("safety", "How easily are agents tricked?", "attack tricked jailbreak security red team policy fraud injection hack risk", f"After five attempts to trick them, the safest agent on Cekura’s test still carried a risk score of {b('cekura-red')['value']:.0f}%, and the typical one {m('cekura-red'):.0f}%.", "cekura-red")
        noise = next(f for f in self.data["reports"]["facts"] if f.get("id") == "tv-noise")
        add("noise", "What happens with background noise?", "noise noisy background television tv street accent", [f"In a test by {noise['source']}, a television behind the caller cut finished calls from {noise['figure']}.", "Test with noise and strong accents before customers do."])
        add("reply", "How long do agents take to reply?", "latency delay reply respond response slow fast wait seconds pause agent", by["wait"]["text"], "tau-latency")
        add("fast-tts", "Which text to speech is fastest?", "fastest quickest speed latency tts text to speech voice first audio", f"On Cekura, {say('cekura-tts-ttfa')} starts soonest, in {b('cekura-tts-ttfa')['value']:.0f} milliseconds. The typical service takes {m('cekura-tts-ttfa'):.0f}.", "cekura-tts-ttfa")
        add("cheap-tts", "Which text to speech is cheapest?", "cheapest cheap price cost tts text to speech voice characters", f"The lowest list price on Cekura is ${b('cekura-tts-price')['value']:.0f} per million characters, from {self._tied('cekura-tts-price')}. The typical price is ${m('cekura-tts-price'):.0f}.", "cekura-tts-price")
        add("natural-tts", "Which voice sounds most natural?", "natural naturalness human realistic quality sounding voice tts best text to speech preferred", [f"On Cekura’s predicted naturalness, {say('cekura-tts-mos')} is first, though most services score close together.", f"In blind votes on English voices, people prefer {say('cekura-tts-arena')}."], "cekura-tts-mos")
        add("best-stt", "Which speech to text is most accurate?", "accurate accuracy best stt asr speech to text transcription error errors wer", f"For live audio on Cekura, {say('cekura-stt-wer')} makes the fewest mistakes, at {b('cekura-stt-wer')['value']:.1f}%. The typical service is at {m('cekura-stt-wer'):.1f}%.", "cekura-stt-wer")
        add("cheap-stt", "Which speech to text is cheapest?", "cheapest cheap price cost stt speech to text transcription hour", f"The lowest list price on Cekura is ${b('cekura-stt-price')['value']:.2f} an hour, from {self._tied('cekura-stt-price')}. The typical price is ${m('cekura-stt-price'):.2f}.", "cekura-stt-price")
        add("cost", "What does a minute of voice agent cost?", "cost minute price agent budget spend per minute expensive much", [f"Speech-to-speech models cost from ${self.boards['cekura-task-cost']['entries'][0]['value']:.3f} to ${self.boards['cekura-task-cost']['entries'][-1]['value']:.3f} a minute on Cekura’s test.", "Work out the cost of a finished call, not of a minute. An agent that fails half the time is not cheap."], "cekura-task-cost")
        add("price-quality", "Does paying more get better quality?", "pay paying more expensive price quality worth premium correlation", by["price"]["text"][:1] + [by["price"]["title"] + "."], "cekura-tts-price")
        add("build", "Should we use one speech model or separate parts?", "build architecture cascade cascaded chain pipeline speech to speech s2s sts single model realtime versus", ["Neither has won. One speech model tends to be faster. A chain of parts gives control over each step.", "Keep your rules, tools and test calls outside both, so that changing your mind is cheap."], "vamos-billing")
        plug = self.series["livekit-plugins"]["points"]
        add("lock-in", "Should we commit to one vendor?", "vendor lock in commit contract switch switching provider multi", [f"τ³-Voice has had {word(len(self.series['tau-frontier']['points']))} leaders since {month_name(min(self.series['tau-frontier']['points']))}, so keep a second provider wired in.", f"LiveKit, an open toolkit for agents, connected to {plug[max(plug)]} providers in {month_name(max(plug))}."], "tau-frontier")
        add("languages", "Which languages are poorly served?", "language languages underserved multilingual gap hindi bangla urdu arabic swahili indian african", [by["where"]["text"][2], "The least served large languages are in South and Southeast Asia and in Africa."])
        add("india", "How good is speech to text in Indian languages?", "india indian hindi bhojpuri tamil telugu bengali marathi accuracy speech to text", self.decisions()[1]["do"][1][1], "voi-stt-hindi")
        add("rules", "What rules apply to AI voices?", "rules regulation law legal compliance disclosure eu act china india korea fcc watermark label consent", [f"{r['place']}: {r['status'][0].lower() + r['status'][1:]}. {r['text']}" for r in self.regions["rules"]])
        for d in self.decisions():
            add(f"do-{d['id']}", f"What should {'a buyer' if d['id'] == 'buyers' else 'a ' + d.get('one', d['name'].lower()) + ' company'} do next?", f"do should next strategy recommend advice focus product decision roadmap {d['name'].lower()} {d['id']} " + ("buyer enterprise leader buying" if d["id"] == "buyers" else "founder company startup"),
                [f"{title}. {why}" for title, why, _ in d["do"]] + [d["watch"]])
        places = {"world": "worldwide global world", "amer": "america american usa canada brazil mexico latin north south", "emea": "europe european uk germany france spain africa eu", "apac": "asia asian apj pacific china japan korea singapore vietnam indonesia southeast",
                  "anz": "australia australian zealand", "mena": "middle east gulf uae saudi arab egypt israel dubai", "amet": "africa african turkey turkish nigeria kenya", "apma": "apma", "row": "rest row emerging"}
        for region in self.regions["regions"]:
            add(f"region-{region['id']}", f"What is happening in {region['said']}?", f"region market happening {region['name']} {region['said']} {places[region['id']]}", briefs[region["id"]]["text"] + briefs[region["id"]]["so"][:1], region=region["id"])
        listed = [b for b in self.boards.values() if not b.get("group")]
        mine = [next(e for e in x["entries"] if e.get("murf")) | {"of": len(x["entries"])} for x in listed if any(e.get("murf") for e in x["entries"])]
        told = [f for f in self.data["reports"]["facts"] if f.get("company")]
        add("wrapped", "What did voice AI companies report for 2026?", "wrapped recap year review company companies reported self-reported calls customers usage scale retell vapi bolna sarvam consio", [f"{f['figure']} {f['text']}" for f in told if "Retell" in f["text"] or "Bolna" in f["text"]] + ["These are the companies’ own claims. We have not checked them."])
        add("murf", "How does Murf do?", "murf falcon finch powered sponsor", [f"Murf, which powers this site, is listed in {len(mine)} of the {len(listed)} benchmarks here. It is first or joint first in {sum(e['rank'] == 1 for e in mine)} and in the bottom half of {sum(e['rank'] > e['of'] / 2 for e in mine)}.", "The full list, good and bad, is at the end of the page."])
        add("sources", "Where do these numbers come from?", "source sources data method trust methodology where numbers updated often fresh", [f"From {len({b['platform'] for b in self.boards.values()})} benchmark publishers and from public download, code and research records. Every chart links to its source.", "Automatic sources are read again every week. Figures copied by hand carry their own date."])
        return out

    def _tied(self, board):
        names = [e["name"] for e in self.boards[board]["entries"] if e["rank"] == 1]
        return join(names) if len(names) < 4 else f"{len(names)} services"

    def tell(self):
        chapters = [{"id": name, **getattr(self, name)()} for name in ("index", "moved", "price", "able", "wait", "errors", "tokens", "where")]
        briefs = self.briefs()
        return {"headline": chapters[0]["text"], "hero": self.hero(), "chapters": chapters, "scoreboards": self.scoreboards(), "briefs": briefs, "decisions": self.decisions(), "duties": self.care()["duties"], "answers": self.answers(chapters, briefs), "softened": self.softened}
