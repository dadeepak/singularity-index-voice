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
| [AssemblyAI](https://www.assemblyai.com/benchmarks) | Entered by hand | Run by a vendor that also competes. |

### Entered by hand

These change only when someone reads the page again and updates `entries` and `as_of` in `boards.json`:

- Cekura TTS arena
- Voice of India Hindi TTS arena and speech-to-speech arena
- AssemblyAI benchmark

### Linked, not charted

- **Artificial Analysis.** Its terms do not allow scraping or republishing, and its free API is for internal use only. Charting it needs a commercial licence or written permission.
- **OpenRouter rankings.** Its terms do not allow the site to be scraped or copied. Its annual report is published with files for agents and a citation format, so that is cited instead.
- **TTS Arena V2.** Its terms do not allow automated access, and protect its rankings.
- **Murf's own Falcon benchmark.** Run by Murf, with figures only in images.
- **Full-Duplex-Bench.** Test code and papers, but no maintained ranking.

## Trends

| Source | What it counts | Limits |
| --- | --- | --- |
| [GitHub Innovation Graph](https://innovationgraph.github.com/) | Developers pushing to projects with a voice topic, by country | Quarterly. Values under 100 are withheld. |
| LiveKit Agents and Pipecat repositories | Speech providers supported, commits, contributors | Counted at the end of each month. |
| [PyPI downloads](https://pypistats.org/) through ClickHouse, and [npm](https://www.npmjs.com/) | Package downloads | Includes automated builds, which cause spikes. Not a count of users. |
| [Hugging Face Hub](https://huggingface.co/models) | New public models and datasets, by task | Deleted items disappear from past months. |
| [OpenAlex](https://openalex.org/) | Papers whose title matches | The current year is still being indexed. |
| [Wikimedia pageviews](https://pageviews.wmcloud.org/), [Hacker News](https://hn.algolia.com/) | Attention | Small counts swing widely. |
| [Y Combinator directory](https://github.com/yc-oss/api) | Share of each batch whose profile says "voice" or "speech" | A keyword count. It is lower than the 22% Andreessen Horowitz [quoted from Cartesia](https://a16z.com/ai-voice-agents-2025-update/) for one recent batch, which used another method. |

## Regions

| Source | What it gives | Limits |
| --- | --- | --- |
| [PyPI downloads](https://clickpy.clickhouse.com/) through ClickHouse | Voice package downloads by country | Counts where servers run. The United States, Singapore and Germany host cloud regions that serve other countries. |
| [OpenAlex](https://openalex.org/) | Speech papers by author country | A paper with authors in two regions counts in both. |
| [Unicode CLDR](https://cldr.unicode.org/) and [Hugging Face](https://huggingface.co/models) | Public speech models for each language, against its speakers | Chinese is left out of "least served" lists, because many Chinese models are published elsewhere. |

AMER, EMEA and APAC add up to the world. ANZ, MENA, AMET, APMA and ROW overlap them. `regions.json` lists the countries in each. These groupings vary between companies, so check yours.

## Reported figures

`reports.json` and `regions.json` hold figures that companies, investors and surveys published. Each was read on the page it links to. They are claims by the company or survey named, and have not been audited. Where the page quotes someone else, such as Tracxn or Nasscom, the text says so.

Year-end posts were checked in December 2026. ElevenLabs, Deepgram, AssemblyAI, LiveKit, Vapi, Bland, Smallest.ai, Sarvam, Bolna and Murf had no yearly recap with figures on their blogs that we could find. LinkedIn posts are not used, because LinkedIn does not allow automated reading.

Seen in secondary coverage but left out, because the original could not be read:

- 250 million people a week using voice in ChatGPT (reported from a Big Technology interview, November 2026)
- Voices.com, Amplified 2026 survey
- Deepgram, State of Voice AI

The State of AI Report 2026 by Air Street Capital was checked. Its web summary has no voice findings, and the slides themselves were not readable from here.

## Voice

Murf Falcon 2.1 (voice: Natalie) reads the text, and Murf Finch transcribes every clip. A clip is kept only if its transcript is at least 80% the same as the script, numbers aside. Spoken questions are transcribed by Finch and are not stored by this code.
