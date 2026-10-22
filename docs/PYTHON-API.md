# Python API

galdr can be used as a normal Python library, not only as a CLI.

## Install shapes

```bash
pip install galdr
pip install "galdr[data]"      # adds pandas helpers
pip install "galdr[notebook]"  # adds pandas, Jupyter, Plotly
```

## Happy path

```python
from galdr import listen

analysis = listen("song.mp3")
print(analysis.report)

prompt = analysis.to_prompt(template="arc")
```

`listen()` writes the same analysis files as `galdr listen` and returns an
`Analysis` object pointing at those files.

To use the ARC prompt-family lenses:

```python
prompt = analysis.to_prompt(template="arc-family", lens="default")
prompt = analysis.to_prompt(template="arc-family", lens="dance")

# Sound-only alignment can receive timestamp geometry without lyric text.
prompt = analysis.to_prompt(
    template="arc-family",
    lens="sound-sync",
    vocal_timing_packet={
        "schema": "galdr.vocal_timing.v1",
        "durationSec": 180.0,
        "windows": [
            {"start": 45.16, "end": 51.16, "endKind": "observed"}
        ],
    },
)
```

## Load existing analysis

```python
from galdr import Analysis

analysis = Analysis.from_slug("helvegen", analysis_dir="analysis")
# or
analysis = Analysis.from_dir("analysis/helvegen")

print(analysis.report)
print(analysis.events)
print(analysis.to_prompt())
```

## DataFrames

Install the data or notebook extra first:

```bash
pip install "galdr[data]"
```

Then:

```python
from galdr import Analysis, load_stream_df

analysis = Analysis.from_slug("helvegen")
frames = analysis.to_dataframes()
perception = frames["perception"]

# Or load one stream directly
perception = load_stream_df("analysis/helvegen/helvegen_stream.json")
```

## Raw prompt assembly

```python
from galdr import assemble

prompt = assemble("helvegen", analysis_dir="analysis", template="arc")
prompt = assemble("helvegen", analysis_dir="analysis", lens="structure")
prompt = assemble("helvegen", analysis_dir="analysis", lens="ritual")
```

For advanced callers that already have dicts:

```python
prompt = assemble(analysis_dict, context=context_dict)
```

Context is never discovered implicitly. Pass a dict, or use `context_file="notes.json"`
with an `Analysis` or slug for a repeatable JSON sidecar. The supplied block is
labeled separately from Galdr measurements. `context_dict` may contain metadata,
custom data, and structured song-specific evidence:

```python
context_dict = {
    "metadata": {"catalog_id": "example-42"},
    "data": {"review_note": "Compare the second entrance."},
    "song_context": {
        "summary": "Known context directly tied to this track.",
        "claims": [
            {
                "claim": "The writer described the song as...",
                "source_type": "artist_interview",
                "source_url": "https://example.test/interview",
                "confidence": "high",
            }
        ],
        "source_notes": ["This is a later interview; treat as retrospective."],
    }
}
```

`song_context` is for sourced background, provenance, and source-specific caveats.
For a one-off reading, an agent can combine the Galdr output with user context
interactively instead of making a sidecar. Custom prompt instructions can be
provided with `template="path/to/prompt.md"`.
Legacy lyric references are ignored by Galdr 0.8.0 prompt and packet assembly.

## Web app shape

See `examples/python_api.py` and `examples/notebooks/` for runnable API examples.

## Notebooks

Starter notebooks live in `examples/notebooks/`:

- `first-listen.ipynb`
- `catalog-exploration.ipynb`

They are intentionally small. They show the shape without pretending to be a
full product. Catalog exploration is local index tooling, not the main ARC product path.
