"""Explicit caller context stays separate from audio-derived evidence."""

import json
import subprocess
import sys

import pytest

from galdr import Analysis, assemble
from galdr.assemble import assemble_prompt_from_disk


def _analysis(tmp_path):
    track = tmp_path / "demo"
    track.mkdir()
    (track / "demo_report.json").write_text(json.dumps({"duration_seconds": 3.0}))
    return track


def test_disk_context_is_not_discovered_implicitly(tmp_path):
    track = _analysis(tmp_path)
    (track / "context.json").write_text(json.dumps({"title": "OLD_TITLE"}))
    assert "OLD_TITLE" not in assemble_prompt_from_disk("demo", tmp_path)


def test_explicit_context_file_and_python_dict_are_labeled(tmp_path):
    _analysis(tmp_path)
    path = tmp_path / "notes.json"
    path.write_text(
        json.dumps(
            {
                "title": "A supplied title",
                "song_context": {"summary": "A sourced interpretation."},
                "metadata": {"catalog_id": "test-42"},
                "data": {"listener_note": "Hear the second entrance."},
                "lyrics": {"full_text": "DO_NOT_INCLUDE_LYRICS"},
            }
        )
    )
    prompt = assemble_prompt_from_disk("demo", tmp_path, context_file=path)
    assert "Caller-supplied context (not verified by Galdr)" in prompt
    for expected in ("A supplied title", "A sourced interpretation.", "test-42", "second entrance"):
        assert expected in prompt
    assert "DO_NOT_INCLUDE_LYRICS" not in prompt
    from_object = Analysis.from_slug("demo", tmp_path).to_prompt(context_file=path)
    from_api = assemble("demo", analysis_dir=tmp_path, context={"title": "A supplied title"})
    assert "test-42" in from_object
    assert "A supplied title" in from_api


@pytest.mark.parametrize("value", ["[]", "null", "{bad json"])
def test_explicit_context_file_requires_json_object(tmp_path, value):
    _analysis(tmp_path)
    path = tmp_path / "notes.json"
    path.write_text(value)
    with pytest.raises(ValueError, match="context file|Context file"):
        assemble_prompt_from_disk("demo", tmp_path, context_file=path)


def test_cli_context_and_custom_template(tmp_path):
    _analysis(tmp_path)
    context = tmp_path / "notes.json"
    context.write_text(json.dumps({"metadata": {"catalog_id": "test-42"}}))
    template = tmp_path / "my-template.md"
    template.write_text("CUSTOM PROMPT CONTRACT")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "galdr",
            "assemble",
            "demo",
            "--analysis-dir",
            str(tmp_path),
            "--context-file",
            str(context),
            "--template",
            str(template),
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert "CUSTOM PROMPT CONTRACT" in result.stdout
    assert "test-42" in result.stdout
    assert "## Galdr Analysis" in result.stdout


def test_cli_has_no_mode_switch():
    result = subprocess.run(
        [sys.executable, "-m", "galdr", "assemble", "--help"], capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    assert "--context-file" in result.stdout
    assert "--mode" not in result.stdout


def test_inner_ear_discovery_rejects_supplied_context(tmp_path):
    path = tmp_path / "notes.json"
    path.write_text("{}")
    with pytest.raises(ValueError, match="cannot include supplied context"):
        assemble_prompt_from_disk("demo", tmp_path, template="inner-ear", context_file=path)
