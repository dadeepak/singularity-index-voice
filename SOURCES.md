# Sources

Last reviewed 23 December 2026. Every figure on the site links to its own source. This file records how each one is read, what limits it, and what was left out.

## Benchmarks

| Platform | How it is read | Limits |
| --- | --- | --- |
| [Cekura](https://benchmarks.cekura.ai/about) | Its JSON downloads and GitHub repository. The TTS arena is entered by hand. | CC BY 4.0, credit "Cekura Bench (2026)". Vendors can ask for a retest with settings they prefer. |
| [Coval](https://benchmarks.coval.ai/) | The table embedded in its public pages | A rolling window (24 hours for TTS and STT, 7 days for speech to speech), so ranks move daily. |
| [Voice of India](https://voiceofindia.ai/) | Its CSV files, limited to the models its Streaming filter shows. The two arenas are entered by hand. | By Josh Talks and IIT Madras ([paper](https://arxiv.org/abs/2604.19151)). Outside Hindi, only three to five streaming models are tested. Maithili has none. |
| [τ³-Voice](https://taubench.com/) | GitHub repository | Submitters run their own models. |
| [EVA](https://github.com/ServiceNow/eva) | GitHub repository | Clean audio only on the charts used here. |
| [Pipecat STT benchmark](https://github.com/pipecat-ai/stt-benchmark) | GitHub repository | Single-turn English samples. |
| [aiewf-eval](https://github.com/kwindla/aiewf-eval) | GitHub repository | Some prompts are tuned for one model. They carry an asterisk. |
| [Open ASR Leaderboard](https://huggingface.co/spaces/hf-audio/open_asr_leaderboard) | The table its public Space serves | Recorded audio, not live. |
| [VoiceBench](https://matthewcym.github.io/VoiceBench/) | GitHub repository | Scores the content of answers, not the voice. |
| Picovoice ([STT](https://github.com/Picovoice/speech-to-text-benchmark), [TTS](https://github.com/Picovoice/tts-latency-benchmark)) | GitHub repositories | Run by a vendor that also competes. |
| [AudioAgentBench](https://audioarena.ai/leaderboard) | Its public leaderboard | Long chats in English. |
| [Veris AI](https://veris.ai/leaderboard) | Its public leaderboard | Simulated callers. |
| [AssemblyAI](https://www.assemblyai.com/benchmarks) | Entered by hand | Run by a vendor that also competes. |

### Entered by hand

These change only when someone reads the page again and updates `entries` and `as_of` in `boards.json`:

- Cekura TTS arena
- Voice of India Hindi TTS arena and speech-to-speech arena
- AssemblyAI benchmark

### Linked, not charted

- **Artificial Analysis.** Its terms do not allow scraping or republishing, and its free API is for internal use only. Its scores may not be used in a public ranking or comparison site without written consent, whatever the plan. It has a row in the scoreboard that links to its pages.
- **OpenRouter rankings.** Its terms do not allow the site to be scraped or copied. Its annual report is public and has a machine-readable copy, so a few of its figures are quoted with a link instead.
- **MIVAS (Bluejay Labs).** Its terms do not allow automated reading or republishing.
- **TTS Arena V2.** Its terms do not allow automated access, and protect its rankings.
- **Y Combinator directory.** Its terms do not allow copying or data mining. Two measures that counted voice start-ups were taken out for that reason.
- **Murf's own Falcon benchmark.** Run by Murf, with figures only in images.
- **Full-Duplex-Bench.** Test code and papers, but no maintained ranking.

## Trends

| Source | What it counts | Limits |
| --- | --- | --- |
| [GitHub Innovation Graph](https://innovationgraph.github.com/) | Developers pushing to projects with a voice topic, by country | Quarterly. Values under 100 are withheld. |
| LiveKit Agents and Pipecat repositories | Speech providers supported, commits, contributors | Counted at the end of each month. |
| [PyPI downloads](https://pypistats.org/) through ClickHouse, and [npm](https://www.npmjs.com/) | Package downloads | Includes automated builds, which cause spikes. Not a count of users. |
| [Hugging Face Hub](https://huggingface.co/models) | New public models and datasets, by task | Deleted items disappear from past months. |
| [OpenAlex](https://openalex.org/) | Papers whose title matches | The current year is still being indexed. Counts of papers leave it out. Shares of all papers include it from July, marked “so far”. |
| [Wikimedia pageviews](https://pageviews.wmcloud.org/), [Hacker News](https://hn.algolia.com/) | Attention | Small counts swing widely. |

### Only in the index and the library

| Source | What it gives | Limits |
| --- | --- | --- |
| [Epoch AI, notable models](https://epoch.ai/data/ai-models) and [chips](https://epoch.ai/data/machine-learning-hardware) | The largest training run for a model that handles speech, the share of each year’s speech models with a known figure, and the most efficient AI chip | Creative Commons attribution. A model counts if Epoch AI lists speech, or audio with language or a speech task, among its fields. Figures that Epoch AI calls speculative are left out. Many figures are Epoch AI's own estimates. The chips run all AI, not only voice. |
| Papers, read in OpenAlex, on arXiv or on the publisher’s page | The most hours of speech used to train one model, and the best error rate on recorded phone calls | Entered by hand. Only what the makers published. Audio-visual hours are left out. Hours of recent models are in `reports.json`. |
| [LiteLLM price table](https://github.com/BerriAI/litellm) | The lowest list price of an hour of speech to text | A community file. It starts in March 2024 and may miss services. |
| [Common Voice](https://github.com/common-voice/cv-dataset) | Languages with open speech data | Counts releases, not quality. |
| [AI Incident Database](https://incidentdatabase.ai/) | Incidents whose title or summary mentions a cloned or synthetic voice | Attribution and share-alike licence. Only the yearly count is shown. Entries come from news reports and often describe allegations. |
| [US Bureau of Labor Statistics](https://www.bls.gov/ces/) | Jobs at US telephone call centres | From 2020. Earlier years are missing because of the daily limit of its interface. |
| [OpenRouter, State of AI 2026](https://openrouter.ai/state-of-ai/2026) | Price and share of speech tokens | One year, entered by hand. Not in the index, because it has no history. |

### Looked for and not found

Chips set aside for voice, speech revenue or usage at AWS, Microsoft and Google, speech tokens over several years, tokens used to make games, a long record of how natural synthetic speech sounds, and past prices of text to speech.

## Regions

| Source | What it gives | Limits |
| --- | --- | --- |
| [PyPI downloads](https://clickpy.clickhouse.com/) through ClickHouse | Voice package downloads by country | Counts where servers run. The United States, Singapore and Germany host cloud regions that serve other countries. |
| [OpenAlex](https://openalex.org/) | Speech papers by author country | A paper with authors in two regions counts in both. |
| [Unicode CLDR](https://cldr.unicode.org/) and [Hugging Face](https://huggingface.co/models) | Public speech models for each language, against its speakers | Chinese is left out of "least served" lists, because many Chinese models are published elsewhere. |

AMER, EMEA and APAC add up to the world. ANZ, MENA, AMET, APMA and ROW overlap them. `regions.json` lists the countries in each. These groupings vary between companies, so check yours.

## Reported figures

`reports.json` and `regions.json` hold figures that companies, investors and surveys published. Each was read on the page it links to. They are claims by the company or survey named, and we have not checked them. Where the page quotes someone else, such as Tracxn or Nasscom, the text says so.

Year-end posts were checked in December 2026. ElevenLabs, Deepgram, AssemblyAI, LiveKit, Vapi, Bland, Smallest.ai, Sarvam, Bolna and Murf had no yearly recap with figures on their blogs that we could find. LinkedIn posts are not used, because LinkedIn does not allow automated reading.

Seen in secondary coverage but left out, because the original could not be read:

- 250 million people a week using voice in ChatGPT (reported from a Big Technology interview, November 2026)
- Voices.com, Amplified 2026 survey
- Deepgram, State of Voice AI

The State of AI Report 2026 by Air Street Capital was checked. Its web summary has no voice findings, and the slides themselves were not readable from here.

## Voice

Murf Falcon 2.1 (voice: Lydia, English (UK)) reads the text, and Murf Finch transcribes every clip. A clip is kept only if its transcript is at least 80% the same as the script, numbers aside. The time of each word on the page comes from Finch. Where Finch writes a number in words, the written number takes the time of the first of them.
