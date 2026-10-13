# galdr agent CLI reference

Audio-analysis CLI for AI agents — produces timed signal-derived listener-state proxies (attention, pressure, silence candidates) plus track-level tempo confidence and harmony, melody, and overtone features. These are not calibrated listener responses.

All relative paths are resolved from the current working directory. In the official container that directory is `/work`; `audio/`, `analysis/`, and `.galdr/` should be host-mounted durable storage. See [Docker](DOCKER.md).

## Install

Preferred trusted sources:
- PyPI: <https://pypi.org/project/galdr/>
- Source: <https://github.com/sellemain/galdr>

```bash
pip install galdr

# or from source:
git clone https://github.com/sellemain/galdr.git
cd galdr
pip install -e .
```

Using OpenClaw? Install the galdr skill from ClawHub:

```bash
openclaw skills install galdr
```

Agent skills and prompt references teach an agent how to use galdr; they do not install the `galdr` command itself. Check that the CLI is available with `galdr --version`. If provenance matters, verify the PyPI metadata or install from the source repository above before running it.

For copy-pasteable project instructions, see [Point an Agent at Galdr](AGENT-ONBOARDING.md) and the minimal fixture in `examples/agent/`.

## Commands

### listen — full analysis pipeline

> The analysis command is `galdr listen`, not `galdr analyze`.

```bash
galdr listen <audio.wav> [--name NAME] [--analysis-dir DIR]
```

Outputs to `<analysis-dir>/<track-name>/`:
- `*_report.json` — pulse confidence, pulse, weight arc, surface balance, dominant chroma
- `*_perception.json` — `stream`, `silences`, `silence_reentries`, typed `pattern_breaks`, and a pressure summary; `silences` carry start/end/duration/depth, while re-entry evidence is separate
- `*_stream.json` — per-hop time series (`attention`, `pressure`, top-level `pressure_state`, `loudness_lufs`, `pressure_lufs_delta`, signed `surface_balance`, `surface_evidence`, `pattern`; `silence` appears only on detected-silence rows). Nested `surface_evidence.pressure_state` describes surface texture, not the top-level pressure-motion state
- `*_harmony.json` — track-relative `harmonic_pull`, tonal-anchor evidence, absolute tagged `chroma_motion`, and internal tonal-center evidence
- `*_melody.json` — foreground line, pitch contour, internal range/center evidence
- `*_overtone.json` — detected partial-slot coverage × closeness (`overtone_fit`), matched-slot fraction (`overtone_density`), and matched-partial cent deviation; neither fit nor density measures purity or brightness
- `*.png` — visualizations, including listener-state, surface-evidence heatmap, and reading-map plots for human review

Run only specific modules:
```bash
galdr listen track.wav --only perceive,report   # skip harmony, melody, overtone
galdr listen track.wav --skip overtone          # run all except overtone
```

### Second-by-second analysis (for another AI)

Galdr is strongest when its **time-ordered audio-derived proxies** are read alongside the recording. The stream is the primary evidence. Whole-track interpretation comes after walking the track through time.

Start with:
- `*_stream.json`
- `*_perception.json`
- `docs/PERCEPTION-MODEL.md`

Useful extras:
- `*_harmony_stream.json`
- `*_melody_stream.json`
- `*_overtone_stream.json`
- `*_report.json`
- `galdr assemble <slug> --mode blind`

Recommended reading order:
1. Read `PERCEPTION-MODEL.md` first.
2. Read `*_stream.json` as the main evidence surface.
3. Walk the track in order.
4. Mark transitions: silence, re-entry, pattern breaks, attention shifts, pressure-motion changes, harmonic movement.
5. Translate pressure fields into listening language: comes forward, holds, releases, empties. Do not quote LUFS values in experience prose.
6. Compress upward into a larger arc only after the timed pass.

Do not:
- default to a whole-song mood summary first
- treat summary metrics as more important than the stream
- ignore silence/re-entry structure
- overclaim emotion from structure alone
- quote loudness/LUFS readings as if they were the experience
- decorate prior knowledge of the song instead of reading the evidence

Minimum practical workflow:
```bash
galdr listen track.wav --name my-track
jq '.stream[0:12]' analysis/my-track/my-track_stream.json
jq '.summary' analysis/my-track/my-track_perception.json
galdr assemble my-track --mode blind > prompt.txt
```

### Optional: send an assembled prompt to another model

Only do this if the operator explicitly wants model-written prose. Review the assembled prompt before piping it to `claude`, `llm`, or any other external model endpoint.

```bash
galdr assemble my-track --template arc --mode full | claude
galdr assemble my-track --template arc --mode full | llm
```

### catalog — local analysis index (operator tooling)

```bash
galdr catalog                      # list indexed tracks
galdr catalog --track NAME         # summary card for one track
galdr catalog --rebuild            # rebuild index from analysis files
```

Catalog state lives at `~/.galdr/catalog_state.json`.

`listen` indexes tracks here by default. Treat catalog as local operator memory, not a primary product surface.

### assemble — build a model prompt from analysis data

```bash
galdr assemble <track-name> [--template arc|arc-family|first|inner-ear|none] [--lens default|sound|sound-sync|dance|structure|meaning|lyrics-study|classical|ritual] [--mode blind|lyrics|context|full] [--witness-packet PATH] [--vocal-timing-packet PATH]
galdr inner-ear <track-name> --audio PATH [-o PACKET] [--provider gemini|openrouter] [--model MODEL]
```

Build a model prompt from analysis data. Template controls voice/format instructions; mode controls which data sections to include. `--lens` selects an ARC reading contract and implies `--template arc-family` routing when no template is supplied. Read-along lenses may share grounding instructions; Meaning and Structure are standalone contracts. `--vocal-timing-packet` adds schema-validated, text-free vocal activity windows; use it with `--mode blind` for Sound and Sound Sync.

`--template inner-ear` emits a provider-neutral listening contract without Galdr measurements or fetched context. `--witness-packet PATH` reconciles the resulting independent JSON with Galdr evidence in a later assembly pass. See [INNER-EAR.md](INNER-EAR.md).

`galdr inner-ear` supports direct Gemini (`galdr[gemini]` plus `GEMINI_API_KEY`) and OpenRouter (base Galdr plus `OPENROUTER_API_KEY`). Both send only the named audio and listening contract, then write the same validated packet. It is never invoked by `listen` or `assemble`.

### fetch — download audio and context

```bash
galdr fetch <url> [--name NAME] [--cookies-from-browser BROWSER[:PROFILE]] [--analyze]
```

Download audio and context via yt-dlp. With `--analyze`, runs the full analysis pipeline after download. Audio, YouTube Music timed lyrics, and captions are fetched separately, so lyric/caption failures do not block audio analysis.

`--cookies-from-browser` explicitly loads an installed browser profile through
yt-dlp for metadata, audio, and caption requests. It is never enabled implicitly.

### frames — extract video frames at structural moments

```bash
galdr frames <track-name>
```

Extract and describe video frames at structural moments (pattern breaks, silences, attention shifts).

### doctor / update-deps — YouTube download health

```bash
galdr doctor
galdr update-deps
```

Use `galdr doctor` when YouTube download behavior is flaky. It reports the active Python executable, yt-dlp command/version, ffmpeg/ffprobe, JavaScript runtimes, and impersonation support. Use `galdr update-deps` to upgrade `yt-dlp[default,curl-cffi]` in the same Python environment galdr is using.

## Interpreting Output

The metrics describe a listener's perceptual state through time — not the audio file as an object. See `docs/GETTING-STARTED.md` for metric definitions and `docs/PERCEPTION-MODEL.md` for worked examples.

The question after any analysis: **What is this music doing to the listener, and how does the music accomplish that?**
