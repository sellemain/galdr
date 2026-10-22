"""Galdr 0.8 local-file and legacy-context boundaries."""

import json
import subprocess
import sys

from galdr.assemble import assemble_prompt
from galdr.cli import _default_audio_slug
from galdr.packet import build_packet_from_disk
from galdr.stale import artifact_state


def test_cli_exposes_local_audio_workflow_without_removed_commands():
    result = subprocess.run(
        [sys.executable, "-m", "galdr.cli", "--help"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "listen" in result.stdout
    assert "assemble" in result.stdout
    for removed in ("fetch", "frames", "update-deps"):
        assert removed not in result.stdout
    assert _default_audio_slug("/music/A Song (live).flac") == "A-Song-live"


def test_default_assembly_ignores_legacy_context_and_explicit_context_excludes_lyrics():
    analysis = {"report": {"duration_seconds": 3.0}}
    context = {
        "artist_context": "SUPPLIED_BACKGROUND",
        "lyrics": {"full_text": "OLD_LYRIC_TEXT"},
        "frame_descriptions": [{"description": "OLD_VIDEO_FRAME"}],
    }
    plain = assemble_prompt(analysis)
    assert "SUPPLIED_BACKGROUND" not in plain
    supplied = assemble_prompt(analysis, context=context)
    assert "SUPPLIED_BACKGROUND" in supplied
    assert "Caller-supplied context" in supplied
    assert "OLD_LYRIC_TEXT" not in supplied
    assert "OLD_VIDEO_FRAME" not in supplied


def test_manifest_carries_local_audio_for_cache_and_packet(tmp_path):
    slug = "local-file"
    source = tmp_path / "source.wav"
    source.write_bytes(b"audio fixture")
    track_dir = tmp_path / "analysis" / slug
    track_dir.mkdir(parents=True)
    (track_dir / "galdr-complete.json").write_text(
        json.dumps({"status": "complete", "audio_file": str(source)})
    )
    (track_dir / f"{slug}_report.json").write_text(json.dumps({"duration_seconds": 1.0}))
    (track_dir / "context.json").write_text(json.dumps({"lyrics": {"full_text": "LEGACY_WORDS"}}))

    state = artifact_state(slug, tmp_path / "analysis")
    assert state["audio_file"] == str(source)
    assert state["audio_exists"] is True

    packet = build_packet_from_disk(slug, tmp_path / "analysis")
    assert packet["subject"]["source_refs"] == [{"kind": "local_audio", "path": str(source)}]
    assert "lyrics" not in packet["collections"]
    assert "LEGACY_WORDS" not in json.dumps(packet)
    assert "legacy-url" not in json.dumps(packet)


def test_cache_inspection_handles_non_object_legacy_metadata(tmp_path):
    slug = "malformed-metadata"
    track_dir = tmp_path / slug
    track_dir.mkdir()
    (track_dir / "galdr-complete.json").write_text("[]")
    (track_dir / "context.json").write_text("[]")

    state = artifact_state(slug, tmp_path)

    assert state["current"] is False
    assert state["audio_file"] is None
    assert state["audio_exists"] is False


def test_non_ascii_audio_names_do_not_share_fallback_slug():
    first = _default_audio_slug("/music/夜.wav")
    second = _default_audio_slug("/music/雨.wav")

    assert first.startswith("audio-")
    assert second.startswith("audio-")
    assert first != second
