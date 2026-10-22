# Point Your Agent at Galdr

Galdr is easiest when an AI agent does the technical work.

You do not need to learn the command line first. Copy the prompt below into Codex, Claude Code, Cursor, OpenClaw, or another agent that can read GitHub and run shell commands. Give it a local audio file.

## Copy This Prompt

```text
You are helping me use Galdr, an audio-listening tool for AI agents.

Use this repository as the guide:
https://github.com/sellemain/galdr

Handle the technical setup for me. Read the repo docs enough to use Galdr correctly.

First, check whether the `galdr` command is available. If it is missing, install Galdr from PyPI or run it from the source repo in a local environment. Also check that `ffmpeg` is available. If something cannot be installed from this environment, tell me exactly what is missing and stop.

If Docker is available but native Python or ffmpeg installation is not appropriate, use the published Galdr container with the current directory mounted at `/work`. Preserve `audio/`, `analysis/`, and `.galdr/` on the host; do not leave required artifacts only in the container layer. See `docs/DOCKER.md`.

Then use Galdr to listen to this song:
<local audio file path>

Use the default ARC listening workflow:
- Run `galdr listen "<path>" --name "<slug>"`.
- Assemble the prompt with `galdr assemble <slug> --template arc > prompt.txt`.
- Read the assembled prompt and the generated `analysis/<slug>/<slug>_stream.json` in time order.
- Write from timestamped listener-state evidence: what changes, when it changes, and how attention is shaped.

Return:
1. A concise listening experience grounded in timestamped evidence.
2. The local paths to `prompt.txt`, `analysis/<slug>/<slug>_stream.json`, and `analysis/<slug>/index.html` if present.
3. Any setup problem or evidence limitation that affected the result.

Do not summarize the song from memory before reading the Galdr trace. Do not treat background context as proof without checking it. Do not quote metric numbers as if they were the listening experience. Do not overclaim artist intent from structure alone. Process only the local audio supplied or identified by the user.
```

That is the main path. The rest of this page is for people who want reusable agent instructions, focused readings, or manual command-line control.

## Reusable Agent Instructions

Use this in `AGENTS.md`, `CLAUDE.md`, Cursor rules, or the nearest equivalent when you want Galdr available in a project all the time.

```md
## Music Analysis With Galdr

When asked to analyze a local music recording, use Galdr when available.

Galdr turns audio into time-ordered listener-state traces. Treat the traces as evidence, not decoration.

Default workflow:
1. Check `galdr --version`. If the command is missing, install Galdr from PyPI or run it from the source repo when the environment allows it. If setup is blocked, tell the operator exactly what is missing.
2. Check that `ffmpeg` is available before processing common audio formats.
3. Run `galdr listen "<path>" --name "<slug>"`.
4. Assemble an ARC prompt with `galdr assemble <slug> --template arc > prompt.txt`.
5. Read the assembled prompt and `analysis/<slug>/<slug>_stream.json` in time order.
6. Write from timestamped evidence: what changes, when it changes, and how attention is shaped.
7. Return the listening experience plus the local paths to `prompt.txt`, `analysis/<slug>/<slug>_stream.json`, and `analysis/<slug>/index.html` when present.

Use lenses when the user asks for a specific reading:
- `--template arc-family --lens sound` for sound as shape, density, pressure, space, body, and motion.
- `--lens sound-sync --vocal-timing-packet vocal-timing.json` for sparse synchronized commentary using sound evidence plus optional text-free vocal windows.
- `--template arc-family --lens dance` for groove, build/drop, repetition, and bodily use.
- `--template arc-family --lens structure` for form, transitions, and mechanical witness.
- `--template arc-family --lens meaning` for human situation carried by sound and arrangement.
- `--template arc-family --lens classical` for instrumental or long-form attention.
- `--template arc-family --lens ritual` only when ritual mechanics are genuinely present.

Do not:
- summarize the song from memory before reading the trace
- treat background context as proof without checking it
- quote loudness or metric numbers as if they were the listening experience
- overclaim private emotion or artist intent from structure alone
- pass prompts to an external model unless the operator explicitly asks for that
- acquire remote media; the caller supplies a local audio file
```

See `examples/agent/` for a minimal project-level instruction file.

## Focused Readings

For a specific kind of listening, add one sentence to the copied prompt:

```text
Use the sound lens. I want shape, density, pressure, space, body, and motion.
```

```text
Use the dance lens. I want groove, repetition, build/drop, and bodily use.
```

```text
Use the meaning lens. I want the human situation carried by sound and arrangement.
```

Available lenses are `sound`, `sound-sync`, `dance`, `structure`, `meaning`, `classical`, and `ritual`.

## What a Good Run Leaves Behind

The agent should leave a small, inspectable evidence trail:

```text
analysis/<slug>/
- galdr-complete.json
- <slug>_stream.json
- <slug>_perception.json
- <slug>_report.json
- <slug>_harmony_stream.json
- <slug>_melody_stream.json
- <slug>_overtone_stream.json
- <slug>_listener_state.png
- <slug>_surface_evidence.png
- index.html
prompt.txt
```

The answer should cite meaningful moments, not dump the files:

```text
At 0:42, pressure comes forward while the pattern stays locked, so the track feels more gathered than louder. Around 1:18, the surface thins and attention shifts upward; that is the first real release rather than a new section label.
```

## Manual Setup

You only need this section if you want to run Galdr yourself instead of asking an agent to do it.

```bash
pip install galdr
galdr --version
galdr doctor
```

Galdr also needs `ffmpeg` for common audio formats.

```bash
# macOS
brew install ffmpeg

# Debian/Ubuntu
sudo apt install ffmpeg
```

Using OpenClaw? Install the Galdr skill too:

```bash
openclaw skills install galdr
```

The OpenClaw skill teaches the agent how to use Galdr. It does not install the Python CLI.

## Quick Smoke Test

After setup, ask the agent to run a local file you control:

```text
Use Galdr to analyze ./track.wav. Do not call another model. Assemble the ARC prompt, inspect the stream, and summarize three timestamped changes.
```

Success means:
- `galdr --version` works
- `galdr listen` creates `analysis/<slug>/`
- `galdr assemble <slug> --template arc` creates a prompt
- the agent's prose names timestamped changes from the trace

Failure usually means one of three things:
- `ffmpeg` is missing
- the agent wrote from song memory instead of walking the stream
