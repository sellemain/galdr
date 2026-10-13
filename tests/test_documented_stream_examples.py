"""Keep documented jq stream slices aligned with the emitted JSON envelope."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
STREAM_EXAMPLE = re.compile(r"(?m)^jq '([^']+)' analysis/my-track/my-track_stream\.json$")
DOCS = (
    "README.md",
    "docs/GETTING-STARTED.md",
    "docs/AGENT-CLI-REFERENCE.md",
    "galdr-skill/galdr/SKILL.md",
)


@pytest.mark.parametrize("doc", DOCS)
def test_documented_stream_slice_uses_envelope(doc, tmp_path):
    filters = STREAM_EXAMPLE.findall((ROOT / doc).read_text())
    assert len(filters) == 1, f"expected one stream inspection example in {doc}"
    expression = filters[0]
    assert re.fullmatch(r"\.stream\[0:[1-9][0-9]*\]", expression), doc

    # Representative perception_stream payload: the writer stores rows under
    # .stream alongside provenance and cadence fields, not at the JSON root.
    rows = [{"t": 0.0, "weight": 0.25}, {"t": 0.5, "weight": 0.5}]
    payload = {
        "schema_version": "listener_state_v1",
        "module": "perception_stream",
        "stream_hop_sec": 0.5,
        "stream_length": len(rows),
        "stream": rows,
    }
    stream_file = tmp_path / "my-track_stream.json"
    stream_file.write_text(json.dumps(payload))

    jq = shutil.which("jq")
    if jq is None:
        return  # CI still checks the expression; local jq execution is optional.
    result = subprocess.run(
        [jq, expression, str(stream_file)], capture_output=True, text=True, check=True
    )
    assert json.loads(result.stdout) == rows
