# Agent Instructions: Galdr Music Analysis

When the user asks for music analysis in this project, use Galdr if the `galdr` command is available.

Galdr produces listener-state evidence from audio. The stream is the primary source. Do not start from a whole-song mood summary or prior knowledge of the song.

Workflow:
1. Run `galdr --version`.
2. For a local file, run `galdr listen "<path>" --name "<slug>"`.
3. Run `galdr assemble <slug> --template arc > prompt.txt`.
4. Read `analysis/<slug>/<slug>_stream.json` and `analysis/<slug>/<slug>_perception.json` in time order.
5. Write a concise listening experience with timestamped observations.
6. Return the paths to `prompt.txt`, `analysis/<slug>/<slug>_stream.json`, and `analysis/<slug>/index.html` when present.

Use `galdr assemble <slug> --template arc-family --lens <lens>` for focused readings:
- `sound` from audio evidence for shape, pressure, density, space, body, and motion.
- `dance` from audio evidence for groove, repetition, build/drop, and bodily use.
- `structure` from audio evidence for form and transition mechanics.
- `meaning` from audio evidence for human situation carried by sound and arrangement.
- `classical` from audio evidence for instrumental or long-form attention.
- `ritual` from audio evidence only when the recording actually has ritual mechanics.

Do not invent musical claims that are not supported by the trace. Do not quote metric values as prose. Do not pass prompts to an external model unless the operator explicitly asks.
