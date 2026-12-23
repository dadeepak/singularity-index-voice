"""The story at the top of the page: chapters, regional briefs, decisions and prepared answers.

Every number is read from the collected data at build time. A headline that makes a claim comes with a test. If fresh
data no longer supports it, the plainer headline is used and the refresh prints a warning. Text under "What to do" is
this site's own reading, and the page says so.
"""
import statistics
import sys

MONTHS = "January February March April May June July August September October November December".split()
VOICE = ("agents", "tts", "stt")
AGENT_TESTS = [("tau-voice", "τ³-Voice, English"), ("tau-multi", "τ³-Voice, six languages"), ("audio-agent-bench", "AudioAgentBench"),
               ("cekura-task-once", "Cekura service calls"), ("eva-accuracy", "EVA, accuracy"), ("vamos-billing", "Veris billing calls")]
REPLY_TESTS = [("cekura-reply", "Cekura, real calls"), ("tau-latency", "τ³-Voice"), ("cekura-task-reply", "Cekura, service calls"),
               ("eva-speed", "EVA"), ("coval-s2s-v2v", "Coval, live")]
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
    def demand(self):
        grew = {s: self.growth("world", s) for s in (*VOICE, "base")}
        last, now = self.regions["money"]["years"]
        average = lambda y: 1000 * y["raised"] / y["deals"]
        index = lambda s: {m: round(v / self.regions["rows"]["world"]["downloads"][s][self.year_ago], 3) for m, v in self.regions["rows"]["world"]["downloads"][s].items() if m >= self.year_ago}
        return {
            "title": self.claim("demand", min(grew[s] for s in VOICE) > 2 * grew["base"], "Voice is outgrowing the software around it", "How fast voice is growing"),
            "text": [f"In {month_name(self.month)}, developers downloaded voice agent toolkits {times(grew['agents'])} as often as a year before.",
                     f"Speech to text libraries were at {times(grew['stt'])} last year’s level, and text to speech at {times(grew['tts'])}.",
                     f"A common Python building block grew {times(grew['base'])} over the same year.",
                     f"Voice companies raised ${now['raised']} billion in {now['year']} by {now['until']}, against ${last['raised']} billion in all of {last['year']}, in {now['deals']} deals instead of {last['deals']}."],
            "so": ["Treat demand as proven. What is still open is which products win it.",
                   f"Rounds are fewer and larger, about ${average(now):.0f} million on average against ${average(last):.0f} million. Without that kind of money, pick a language, an industry or a job that the giants skip.",
                   "Downloads count servers as well as people. Trust the growth more than the total."],
            "sources": [["PyPI records, by ClickHouse", "https://clickpy.clickhouse.com/"], ["Crunchbase News", self.regions["money"]["url"]]],
            "charts": [{"kind": "lines", "title": "Python downloads, compared with a year ago", "caption": f"1 = level in {month_name(self.year_ago)}", "step": 1, "unit": "×",
                        "lines": [{"name": n, "points": index(s)} for s, n in (("stt", "Speech to text"), ("tts", "Text to speech"), ("agents", "Voice agents"), ("base", "Python in general"))]},
                       {"kind": "columns", "title": "Money and deals in voice AI", "caption": f"{now['year']} is up to {now['until']}. Crunchbase News.", "url": self.regions["money"]["url"],
                        "sets": [{"name": "Raised", "unit": "$B", "bars": [[y["year"], y["raised"]] for y in (last, now)]}, {"name": "Deals", "unit": "", "bars": [[y["year"], y["deals"]] for y in (last, now)]}]}]}

    def ability(self):
        frontier = self.series["tau-frontier"]["points"]
        first, end = min(frontier), max(frontier)
        hard = min(AGENT_TESTS, key=lambda t: self.best(t[0])["value"])
        leaders = {self.best(t).get("maker") or self.best(t)["name"] for t, _ in AGENT_TESTS}
        return {
            "title": self.claim("ability", frontier[end] >= 80 and self.median(hard[0]) < 50, "The best agents can do routine calls. The typical one cannot yet.", "What voice agents can do today"),
            "text": [f"On τ³-Voice, a test of customer service calls, the best agent finished {frontier[first]:.0f}% of tasks in {month_name(first)} and {frontier[end]:.0f}% by {month_name(end)}.",
                     f"The test you pick matters just as much. On {hard[1]}, the best agent finishes {self.best(hard[0])['value']:.0f}% and the typical one {self.median(hard[0]):.0f}%.",
                     f"The {word(len(AGENT_TESTS))} public tests shown here have {word(len(leaders))} different makers on top."],
            "so": ["Start now with narrow calls you can check, such as bookings, order status and balances.",
                   "Do not choose from one public score. Replay fifty of your own calls instead.",
                   "If you sell agents, publish your result on a hard test. A good score on an easy one no longer stands out."],
            "sources": [[self.boards[t]["platform"], "#" + t] for t, _ in AGENT_TESTS[1:]],
            "charts": [{"kind": "series", "id": "tau-frontier", "title": "Best score so far on τ³-Voice", "caption": "Tasks completed, one attempt. Each dot is a new leader. Makers submit their own runs."},
                       {"kind": "gaps", "title": "Best and typical agent on each public test", "caption": "Share of tasks, calls or turns passed. The tests differ, so compare the gaps and not the tests.", "unit": "%", "marks": ["Typical", "Best"],
                        "rows": [{"id": t, "name": n, "from": self.median(t), "to": self.best(t)["value"], "detail": self.best(t)["name"]} for t, n in AGENT_TESTS]}]}

    def trust(self):
        both = sorted(self.pairs("cekura-task-every", "cekura-task-once"), key=lambda p: -p[0])
        lost = statistics.median(once - every for every, once, *_ in both)
        fact = next(f for f in self.data["reports"]["facts"] if f.get("id") == "tv-noise")
        return {
            "title": self.claim("trust", lost > 5, "Doing it once is easy. Doing it every time is not.", "How reliable agents are"),
            "text": [f"Cekura made the same 82 service calls three times to each of {len(both)} models.",
                     f"The typical model passed {self.median('cekura-task-once'):.0f}% of single tries, but got only {self.median('cekura-task-every'):.0f}% of calls right all three times.",
                     f"Agents also bend under pressure. After five attempts to trick them, the safest still carried a risk score of {self.best('cekura-red')['value']:.0f}%, and the typical one {self.median('cekura-red'):.0f}%.",
                     f"The real world is noisy too. In a test by {fact['source']}, a television behind the caller cut finished calls from {fact['figure']}."],
            "so": ["Ask vendors for repeat success, not average success.",
                   "Put limits, confirmation steps and a route to a person around anything that moves money or changes a record.",
                   "Test with noise, strong accents and people who try to trick it, before customers do."],
            "sources": [["Cekura, repeat calls", "#cekura-task-every"], ["Cekura, attacks", "#cekura-red"], [fact["source"], fact["url"]]],
            "charts": [{"kind": "gaps", "title": "Right once, and right all three times", "caption": "Cekura service calls. A wide gap means an agent that is good but unpredictable.", "unit": "%", "marks": ["All three tries", "Single tries"],
                        "rows": [{"id": "cekura-task-every", "name": "Chain of parts, for comparison" if m == "Cascade baseline" else n, "from": every, "to": once} for every, once, n, m in both[:10]]},
                       {"kind": "board", "id": "cekura-red", "title": "Risk after five attempts to trick the agent", "caption": "Lower is safer. Cekura."}]}

    def speed(self):
        hear, talk = self.median("cekura-stt-ttfs"), self.median("cekura-tts-ttfa")
        waits = sorted(self.median(t) / (1000 if self.boards[t]["unit"] == "ms" else 1) for t, _ in REPLY_TESTS)
        quick = sum(e["value"] < 300 for e in self.boards["cekura-tts-ttfa"]["entries"])
        seconds = lambda t, f: f(t) / (1000 if self.boards[t]["unit"] == "ms" else 1)
        rows = [{"id": t, "name": n, "from": seconds(t, self.median), "to": seconds(t, lambda b: self.best(b)["value"]), "detail": self.best(t)["name"], "group": g}
                for g, tests in (("Parts", [("cekura-stt-ttfs", "Speech to text settles"), ("cekura-tts-ttfa", "Text to speech starts")]), ("Whole replies", REPLY_TESTS)) for t, n in tests]
        return {
            "title": self.claim("speed", hear + talk < 500 * waits[0], "The parts are fast. The conversation is not.", "How long callers wait"),
            "text": [f"At the median, speech to text settles in {hear:.0f} milliseconds and text to speech starts in {talk:.0f}.",
                     f"Across {word(len(waits))} tests, the typical agent still takes {waits[0]:.1f} to {waits[-1]:.1f} seconds to answer.",
                     "The rest goes on thinking, looking things up, deciding that the caller has finished, and the network."],
            "so": ["A faster voice saves tenths of a second. Look first at the language model, the systems it calls and the turn-taking.",
                   "Measure from the caller’s last word to the first sound back, on a real phone line.",
                   f"If you sell speech, speed alone no longer wins deals. {quick} of {len(self.boards['cekura-tts-ttfa']['entries'])} voices on Cekura start in under 300 milliseconds."],
            "sources": [["Speech to text", "#cekura-stt-ttfs"], ["Text to speech", "#cekura-tts-ttfa"], *([n, "#" + t] for t, n in REPLY_TESTS)],
            "charts": [{"kind": "gaps", "title": "Seconds until the caller hears something", "caption": "Best and typical result on each test.", "unit": "s", "marks": ["Typical", "Best"], "rows": rows}]}

    def price(self):
        sound, slips = self.pairs("cekura-tts-price", "cekura-tts-mos"), self.pairs("cekura-stt-price", "cekura-stt-wer")
        tts, stt = rank_correlation([p[:2] for p in sound]), rank_correlation([p[:2] for p in slips])
        low, high = self.best("cekura-tts-price")["value"], self.boards["cekura-tts-price"]["entries"][-1]["value"]
        cheap, dear = self.best("cekura-stt-price")["value"], self.boards["cekura-stt-price"]["entries"][-1]["value"]
        cost = self.boards["cekura-task-cost"]["entries"]
        dots = lambda rows: [{"x": x, "y": y, "name": n, "maker": m} for x, y, n, m in rows]
        return {
            "title": self.claim("price", abs(tts) < .3 and stt > -.3, "Paying more does not buy better speech", "What speech costs"),
            "text": [f"Text to speech lists from ${low:.0f} to ${high:.0f} per million characters. Across {len(sound)} services, price says almost nothing about how natural the voice is." if abs(tts) < .3 else
                     f"Text to speech lists from ${low:.0f} to ${high:.0f} per million characters across {len(sound)} services.",
                     f"Speech to text runs from ${cheap:.2f} to ${dear:.2f} an hour, and " + ("the dearer services make no fewer mistakes." if stt > -.3 else "the dearer services tend to make fewer mistakes."),
                     f"Speech-to-speech models span ${cost[0]['value']:.3f} to ${cost[-1]['value']:.3f} a minute, a {cost[-1]['value'] / cost[0]['value']:.0f}-fold range."],
            "so": ["Shortlist on your own audio, then take the cheapest that passes.",
                   "If you sell speech, a high price no longer signals quality. Compete on languages, reliability, compliance and support.",
                   "Work out the cost of a finished call, not of a minute. A cheap agent that fails half the time is not cheap."],
            "sources": [["Text to speech prices", "#cekura-tts-price"], ["Speech to text prices", "#cekura-stt-price"], ["Speech to speech costs", "#cekura-task-cost"]],
            "charts": [{"kind": "scatter", "title": "Text to speech: price and naturalness", "caption": "Each dot is one service. Cekura.", "x": "List price, $ per 1M characters", "y": "Predicted naturalness, 1 to 5", "xunit": "$", "yunit": "", "points": dots(sound), "ids": ["cekura-tts-price", "cekura-tts-mos"]},
                       {"kind": "scatter", "title": "Speech to text: price and mistakes", "caption": "Lower is more accurate. Cekura.", "x": "List price, $ per hour", "y": "Word error rate", "xunit": "$", "yunit": "%", "points": dots(slips), "ids": ["cekura-stt-price", "cekura-stt-wer"]}],
            "calculator": {"tts": [low, self.median("cekura-tts-price"), high], "stt": [cheap, self.median("cekura-stt-price"), dear], "s2s": [cost[0]["value"], self.median("cekura-task-cost"), cost[-1]["value"]]}}

    def split(self, board):
        """Entries by how the agent is built: one speech model, or a chain of separate parts."""
        kinds = {"one": [], "chain": []}
        for e in self.boards[board]["entries"]:
            note = e.get("note", "").lower()
            if note.startswith("speech"):
                kinds["one"].append(e)
            elif note.startswith("cascade"):
                kinds["chain"].append(e)
        return kinds

    def build(self):
        bills, eva = self.split("vamos-billing"), self.split("eva-accuracy")
        top = {(b, k): kinds[k][0]["value"] for b, kinds in (("bills", bills), ("eva", eva)) for k in kinds}
        mixed = (top["bills", "one"] > top["bills", "chain"]) != (top["eva", "one"] > top["eva", "chain"])
        chain = next((e for e in self.boards["cekura-task-every"]["entries"] if e.get("maker") == "Cascade baseline"), None)
        rows = lambda name, board, kinds: {"name": name, "id": board, "groups": [{"name": n, "values": [[e["value"], e["name"]] for e in kinds[k]]} for k, n in (("one", "One speech model"), ("chain", "Chain of parts"))]}
        text = [f"One model that hears and speaks leads Veris’s billing calls, with {top['bills', 'one']:.0f}% finished against {top['bills', 'chain']:.0f}% for the best chain of separate parts." if top["bills", "one"] > top["bills", "chain"] else
                f"A chain of separate parts leads Veris’s billing calls, with {top['bills', 'chain']:.0f}% finished against {top['bills', 'one']:.0f}% for the best single model.",
                f"On ServiceNow’s EVA it is the other way round: a chain leads with {top['eva', 'chain']:.0f}%, against {top['eva', 'one']:.0f}%." if mixed else
                f"On ServiceNow’s EVA the best single model reaches {top['eva', 'one']:.0f}% and the best chain {top['eva', 'chain']:.0f}%."]
        if chain:
            text.append(f"In Cekura’s service calls, a plain chain of parts comes {ordinal(chain['rank'])} of {len(self.boards['cekura-task-every']['entries'])}.")
        return {
            "title": self.claim("build", mixed, "Two ways to build an agent, and neither has won", "Two ways to build an agent"),
            "text": text,
            "so": ["Lean towards one speech model when speed and tone matter most, and towards a chain when you need control over each step.",
                   "Keep your rules, tools and test calls outside both, so that changing your mind is cheap.",
                   "If you sell a single part, make it easy to drop into someone else’s chain. That is where it will be compared."],
            "sources": [["Veris billing calls", "#vamos-billing"], ["EVA", "#eva-accuracy"], ["Cekura", "#cekura-task-every"]],
            "charts": [{"kind": "types", "title": "Finished tasks, by how the agent is built", "caption": "Each dot is one agent. Better is to the right.", "unit": "%", "rows": [rows("Veris billing calls", "vamos-billing", bills), rows("EVA, accuracy", "eva-accuracy", eva)]}]}

    def lead(self):
        frontier = self.series["tau-frontier"]
        days = sorted(frontier["points"])
        span = (int(days[-1][:4]) - int(days[0][:4])) * 12 + int(days[-1][5:7]) - int(days[0][5:7])
        plug = {}
        for kind in ("tts", "stt", "realtime"):
            points = self.series[f"livekit-{kind}"]["points"]
            end = max(points)
            plug[kind] = (points[end], points[f"{int(end[:4]) - 1}{end[4:]}"])
        names = (("livekit-tts", "Text to speech"), ("livekit-stt", "Speech to text"), ("livekit-realtime", "Speech to speech"))
        return {
            "title": self.claim("lead", len(days) >= 4 and span <= 12, "A lead lasts weeks, not years", "How long a lead lasts"),
            "text": [f"τ³-Voice had {word(len(days))} different leaders in the {word(span)} months to {month_name(days[-1])}.",
                     f"Switching got easier at the same time. LiveKit, an open toolkit for agents, now connects to {plug['tts'][0]} text to speech providers, up from {plug['tts'][1]} a year earlier, and to {plug['stt'][0]} for speech to text, up from {plug['stt'][1]}."],
            "so": ["Sign short contracts and keep a second provider wired in.",
                   "Run your own test again every quarter. Last quarter’s choice may be out of date.",
                   "If you sell models, a top score buys a few weeks of attention. Languages, distribution, trust and your customers’ data last longer."],
            "sources": [["τ³-Voice", "#tau-frontier"], ["LiveKit Agents", "#livekit-tts"]],
            "charts": [{"kind": "leaders", "title": "Who led τ³-Voice, and for how long", "caption": "Tasks completed when each took the lead.", "rows": [{"date": d, "name": frontier["labels"][d], "value": frontier["points"][d]} for d in days], "until": self.data["checked"]},
                       {"kind": "lines", "title": "Providers you can plug into LiveKit Agents", "caption": "Count of plugins, by kind", "step": 1, "unit": "", "lines": [{"name": n, "points": self.series[i]["points"]} for i, n in names]}]}

    def where(self):
        share = lambda r, *s: 100 * self.level(r, *s) / self.level("world", *s)
        apac = {s: self.growth("apac", s) for s in VOICE}
        papers = {r: self.regions["rows"][r]["papers"] for r in ("world", "apac")}
        year = max(papers["world"])
        served = {g["name"]: g["per_10m"] for g in self.regions["served"]}
        low, high = [(n, served[n]) for n in ("Hindi", "Bangla", "Urdu") if n in served], [(n, served[n]) for n in ("Italian", "Korean", "German") if n in served]
        rules = [r["place"] for r in self.regions["rules"] if not r["status"].startswith("Proposed")]
        hub = next((c for c in self.regions["rows"]["apac"]["countries"] if c["name"] == "Singapore"), None)
        rest = (self.level("apac", *VOICE) - hub["voice"]) / (sum(self.regions["rows"]["apac"]["downloads"][s][self.year_ago] for s in VOICE) - hub["before"]) if hub else None
        apart = share("amer", "agents") > 70 and min(apac["tts"], apac["stt"]) > 2 * apac["agents"]
        return {
            "title": self.claim("where", apart, "Agents are being built in the Americas. Asia Pacific is adopting speech models first.", "Where voice is being built"),
            "text": [f"The Americas account for {share('amer', 'agents'):.0f}% of voice agent toolkit downloads.",
                     f"In Asia Pacific, downloads of text to speech grew to {times(apac['tts'])} last year’s level and speech to text to {times(apac['stt'])}, while agent toolkits reached {times(apac['agents'])}."
                     + (f" Leaving out Singapore, whose cloud hubs serve many countries, voice downloads in the region still reached {times(rest)}." if rest else ""),
                     f"Asia Pacific also leads research, with {100 * papers['apac'][year] / papers['world'][year]:.0f}% of this year’s speech papers.",
                     f"Languages are served unevenly. For every ten million speakers, Hugging Face has {join([f'{v:.0f} speech models for {n}' if i == 0 else f'{v:.0f} for {n}' for i, (n, v) in enumerate(high)])}, but {join([f'{v:.0f} for {n}' for n, v in low])}."],
            "so": ["If you sell agents, look at Asia Pacific. Speech models are spreading there much faster than the tools to build agents." if apart else "If you sell agents, compare the regions below before you choose where to go next.",
                   "If you build speech models, the least served large languages are in South and Southeast Asia and in Africa.",
                   f"Rules on labelling AI voices now cover {join([('the ' if p == 'European Union' else '') + p for p in rules])}. Build the notice once and switch it on by country."],
            "sources": [["PyPI records, by ClickHouse", "https://clickpy.clickhouse.com/"], ["OpenAlex", "https://openalex.org/"], ["Hugging Face", "https://huggingface.co/models?pipeline_tag=automatic-speech-recognition"], ["Unicode CLDR", "https://cldr.unicode.org/"]],
            "charts": []}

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
            text = [f"In {month_name(self.month)}, {said} downloaded voice software {count(self.level(key, *VOICE))} times" + ("." if key == "world" else f", {100 * share:.0f}% of the world total." if share >= .01 else ", under 1% of the world total.")]
            text.append(f"Over a year, {names[order[0]]} grew fastest, to {times(grew[order[0]])} the earlier level, and {names[order[-1]]} slowest, to {times(grew[order[-1]])}.")
            text.append(f"{'The ' if top['name'] in ('United States', 'United Kingdom', 'Netherlands') else ''}{top['name']} accounts for {100 * part:.0f}% of it" + (", though its cloud hubs also serve other countries." if top["name"] in ("United States", "Singapore", "Germany", "Netherlands", "Ireland") else "."))
            if key != "world":
                lean = share / fair
                text.append(f"Developers there lean {'more' if lean > 1 else 'less'} towards voice than elsewhere: their share of voice downloads is {lean:.1f} times their share of Python in general." if abs(lean - 1) > .15 else
                            "Their share of voice downloads matches their share of Python in general.")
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
                so.append("Read your own region before you decide. Growth, language gaps and rules differ more between regions than the world total suggests.")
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
        natural = sum(e["value"] >= 4.3 for e in self.boards["cekura-tts-mos"]["entries"])
        cost = self.boards["cekura-task-cost"]["entries"]
        return [
            {"id": "tts", "name": "Text to speech", "do": [
                ["Sell what is still hard", f"{natural} of {len(self.boards['cekura-tts-mos']['entries'])} voices score 4.3 or more for naturalness. Reading codes, terms and numbers correctly still separates them: the best gets {b('cekura-tts-hard')['value']:.0f}% right, the typical one {m('cekura-tts-hard'):.0f}%.", "cekura-tts-hard"],
                ["Expect price pressure", f"The typical list price is ${m('cekura-tts-price'):.0f} per million characters, and the lowest is ${b('cekura-tts-price')['value']:.0f}.", "cekura-tts-price"],
                ["Go where models are few", f"Hindi has {self._served('Hindi'):.0f} public speech models for every ten million speakers. Italian has {self._served('Italian'):.0f}." if self._served("Hindi") else "Models per speaker differ widely between languages.", None]],
             "watch": f"Speech-to-speech models skip your product altogether. LiveKit connected to {realtime[end]} such providers in {month_name(end)}, up from {realtime[f'{int(end[:4]) - 1}{end[4:]}']} a year earlier."},
            {"id": "stt", "name": "Speech to text", "do": [
                ["Compete on the words that matter", f"On mistakes that change the meaning, the best streaming service is at {b('pipecat-stt-wer')['value']:.2g}% and the typical one at {m('pipecat-stt-wer'):.2g}%. Show buyers your results on names, numbers and noisy lines.", "pipecat-stt-wer"],
                ["Go where errors are high", f"On real phone calls in India, the best streaming model misses {b('voi-stt-hindi')['value']:.0f}% of words in Hindi and {worst['entries'][0]['value']:.0f}% in {language}.", worst["id"]],
                ["Stop selling speed", f"The typical service settles its transcript in {m('cekura-stt-ttfs'):.0f} milliseconds, while the typical whole reply takes {m('cekura-reply'):.1f} seconds.", "cekura-stt-ttfs"]],
             "watch": f"Prices run from ${b('cekura-stt-price')['value']:.2f} to ${self.boards['cekura-stt-price']['entries'][-1]['value']:.2f} an hour with no matching gain in accuracy."},
            {"id": "sts", "name": "Speech to speech", "do": [
                ["Fix repeat success first", f"The typical model gets {m('cekura-task-once'):.0f}% of single tries right, but {m('cekura-task-every'):.0f}% of calls right all three times.", "cekura-task-every"],
                ["Publish a price per minute", f"Costs run from ${cost[0]['value']:.3f} to ${cost[-1]['value']:.3f} a minute. Cekura lists a cost for {len(cost)} of the {len(self.boards['cekura-task-every']['entries'])} models it tested.", "cekura-task-cost"],
                ["Even out the languages", f"On τ³-Voice the typical model finishes {medians[strong]:.0f}% of tasks in {strong} and {medians[weak]:.0f}% in {weak}.", "tau-multi"]],
             "watch": "Chains of separate parts still win some tests, and each step in them can be checked on its own."},
            {"id": "agents", "name": "Voice agents", "one": "voice agent", "do": [
                ["Pick one job and guarantee it", f"The best agent finishes {b('tau-voice')['value']:.0f}% of tasks on τ³-Voice but {b('vamos-billing')['value']:.0f}% on Veris’s billing calls. Depth in one job beats breadth.", "vamos-billing"],
                ["Own the pauses", f"On real calls the best model replies in {b('cekura-reply')['value']:.1f} seconds and the typical one in {m('cekura-reply'):.1f}. Turn-taking is yours to tune, whichever models you buy.", "cekura-reply"],
                ["Keep every model replaceable", f"τ³-Voice has had {word(len(self.series['tau-frontier']['points']))} leaders since {month_name(min(self.series['tau-frontier']['points']))}.", "tau-frontier"]],
             "watch": f"The typical agent carried a risk score of {m('cekura-red'):.0f}% after five attempts to trick it. Decide what it may do without a person."},
            {"id": "buyers", "name": "Buying, not building", "do": [
                ["Pilot on routine calls now", "Choose calls where a machine can check the outcome, and keep a person one step away.", "tau-voice"],
                ["Ask every vendor for five numbers", "Success on three tries in a row, reply time on a phone line, cost per finished call, results under attack, and results in each language you serve.", "cekura-task-every"],
                ["Write the exit into the contract", "Own your recordings, prompts and test calls. The best vendor today may not be the best in a quarter.", None]],
             "watch": "Rules on labelling AI voices differ by place. The regions section lists them."}]

    def _served(self, name):
        return next((g["per_10m"] for g in self.regions["served"] if g["name"] == name), 0)

    # Prepared answers --------------------------------------------------------------------------
    def answers(self, chapters, briefs):
        b, m = self.best, self.median
        by = {c["id"]: c for c in chapters}
        say = lambda board, unit="": (lambda e: f"{e['name']}{' by ' + e['maker'] if e.get('maker') and e['maker'] not in e['name'] else ''}")(b(board))
        out = []

        def add(key, question, words, text, chart=None, region=None):
            out.append({"id": key, "q": question, "words": words, "text": text if isinstance(text, list) else [text], **({"chart": chart} if chart else {}), **({"region": region} if region else {})})
        add("summary", "What is the short version?", "summary overview tldr main point headline gist takeaway conclusion",
            [c["title"] if c["title"].endswith(".") else c["title"] + "." for c in chapters[:7]])
        add("growth", "How fast is voice growing?", "growth demand adoption market downloads trend increase growing", by["demand"]["text"][:3], "pypi-livekit-agents")
        add("funding", "How much money is going into voice?", "funding raised investment investors venture capital money round valuation deals crunchbase", [by["demand"]["text"][3], by["demand"]["so"][1]])
        add("best-agent", "Which voice agent is best right now?", "best top leading voice agent agents leader model winner strongest", [f"It depends on the test. {say('tau-voice')} leads τ³-Voice in English with {b('tau-voice')['value']:.0f}%.",
            f"{say('audio-agent-bench')} leads AudioAgentBench, {say('cekura-task-every')} leads Cekura’s repeat calls, and {say('vamos-billing')} leads Veris’s billing calls."], "tau-voice")
        add("reliable", "Can I trust an agent without supervision?", "trust reliable reliability consistent supervision unattended unsupervised alone run let safe safely production ready autonomy human", by["trust"]["text"][:2] + by["trust"]["so"][1:2], "cekura-task-every")
        add("safety", "How easily are agents tricked?", "attack tricked jailbreak security red team policy fraud injection hack risk", [by["trust"]["text"][2]], "cekura-red")
        add("noise", "What happens with background noise?", "noise noisy background television tv street accent", [by["trust"]["text"][3], by["trust"]["so"][2]])
        add("reply", "How long do agents take to reply?", "latency delay reply respond response slow fast wait seconds pause agent", by["speed"]["text"], "cekura-reply")
        add("fast-tts", "Which text to speech is fastest?", "fastest quickest speed latency tts text to speech voice first audio", f"On Cekura, {say('cekura-tts-ttfa')} starts soonest, in {b('cekura-tts-ttfa')['value']:.0f} milliseconds. The typical service takes {m('cekura-tts-ttfa'):.0f}.", "cekura-tts-ttfa")
        add("cheap-tts", "Which text to speech is cheapest?", "cheapest cheap price cost tts text to speech voice characters", f"The lowest list price on Cekura is ${b('cekura-tts-price')['value']:.0f} per million characters, from {self._tied('cekura-tts-price')}. The typical price is ${m('cekura-tts-price'):.0f}.", "cekura-tts-price")
        add("natural-tts", "Which voice sounds most natural?", "natural naturalness human realistic quality sounding voice tts best text to speech preferred", [f"On Cekura’s predicted naturalness, {say('cekura-tts-mos')} is first, though most services score close together.", f"In blind votes on English voices, people prefer {say('cekura-tts-arena')}."], "cekura-tts-mos")
        add("best-stt", "Which speech to text is most accurate?", "accurate accuracy best stt asr speech to text transcription error errors wer", f"For live audio on Cekura, {say('cekura-stt-wer')} makes the fewest mistakes, at {b('cekura-stt-wer')['value']:.1f}%. The typical service is at {m('cekura-stt-wer'):.1f}%.", "cekura-stt-wer")
        add("cheap-stt", "Which speech to text is cheapest?", "cheapest cheap price cost stt speech to text transcription hour", f"The lowest list price on Cekura is ${b('cekura-stt-price')['value']:.2f} an hour, from {self._tied('cekura-stt-price')}. The typical price is ${m('cekura-stt-price'):.2f}.", "cekura-stt-price")
        add("cost", "What does a minute of voice agent cost?", "cost minute price agent budget spend per minute expensive much", [by["price"]["text"][2], by["price"]["so"][2]], "cekura-task-cost")
        add("price-quality", "Does paying more get better quality?", "pay paying more expensive price quality worth premium correlation", by["price"]["text"][:2], "cekura-tts-price")
        add("build", "Should we use one speech model or separate parts?", "build architecture cascade cascaded chain pipeline speech to speech s2s sts single model realtime versus", by["build"]["text"] + by["build"]["so"][:1], "vamos-billing")
        add("lock-in", "Should we commit to one vendor?", "vendor lock in commit contract switch switching provider multi", by["lead"]["text"] + by["lead"]["so"][:1], "livekit-tts")
        add("languages", "Which languages are poorly served?", "language languages underserved multilingual gap hindi bangla urdu arabic swahili indian african", [by["where"]["text"][3], by["where"]["so"][1]])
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
        add("wrapped", "What did voice AI companies report for 2026?", "wrapped recap year review company companies reported self-reported calls customers usage scale retell vapi bolna sarvam consio", [f"{f['figure']} {f['text']}" for f in told if "Retell" in f["text"] or "Bolna" in f["text"]] + ["These are the companies’ own figures. Nobody has audited them."])
        add("murf", "How does Murf do?", "murf falcon finch powered sponsor", [f"Murf, which powers this site, is listed in {len(mine)} of the {len(listed)} benchmarks here. It is first or joint first in {sum(e['rank'] == 1 for e in mine)} and in the bottom half of {sum(e['rank'] > e['of'] / 2 for e in mine)}.", "The full list, good and bad, is at the end of the page."])
        add("sources", "Where do these numbers come from?", "source sources data method trust methodology where numbers updated often fresh", [f"From {len({b['platform'] for b in self.boards.values()})} benchmark publishers and from public download, code and research records. Every chart links to its source.", "Automatic sources are read again every week. Figures copied by hand carry their own date."])
        return out

    def _tied(self, board):
        names = [e["name"] for e in self.boards[board]["entries"] if e["rank"] == 1]
        return join(names) if len(names) < 4 else f"{len(names)} services"

    def tell(self):
        chapters = [{"id": name, **getattr(self, name)()} for name in ("demand", "ability", "trust", "speed", "price", "build", "lead", "where")]
        briefs = self.briefs()
        voice = lambda month: sum(self.regions["rows"]["world"]["downloads"][s][month] for s in VOICE)
        now = self.regions["money"]["years"][-1]
        cents = self.median("cekura-tts-price") / 10  # $ per million characters, as cents per thousand
        headline = [f"Developers download voice software {voice(self.month) / voice(self.year_ago):.1f} times as often as a year ago.",
                    f"On a leading test of customer service calls, the best agent now finishes {self.best('tau-voice')['value']:.0f}% and the typical one {self.median('tau-voice'):.0f}%.",
                    f"The typical text to speech service charges {cents:.2g} cents per 1,000 characters and starts speaking in {self.median('cekura-tts-ttfa'):.0f} milliseconds.",
                    chapters[6]["title"].rstrip(".") + "." if "weeks" in chapters[6]["title"] else "Leads change hands often."]
        figures = [[f"{voice(self.month) / voice(self.year_ago):.1f}×", f"voice software downloads against a year ago, {month_name(self.month)}"],
                   [f"${now['raised']}B", f"raised by voice AI companies in {now['year']}, up to {now['until']}"],
                   [f"${self.median('cekura-tts-price') / 1000:.3f}", "typical price of 1,000 characters of text to speech"],
                   [f"{self.median('cekura-tts-ttfa'):.0f} ms", "typical wait before text to speech starts"],
                   [f"{self.median('cekura-task-every'):.0f}%", "of calls the typical voice model gets right three times in a row"],
                   [f"{self.median('cekura-reply'):.1f} s", "typical wait for a reply on real calls"]]
        return {"headline": headline, "hero": self.hero(), "figures": figures, "chapters": chapters, "briefs": briefs, "decisions": self.decisions(), "answers": self.answers(chapters, briefs), "softened": self.softened}
