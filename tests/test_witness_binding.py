"""Synthetic identity checks for optional witness assembly."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def isolated_runtime(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    for key, value in {
        "HOME": home,
        "GALDR_CATALOG_DIR": home / ".galdr",
        "XDG_CACHE_HOME": home / ".cache",
        "NUMBA_CACHE_DIR": home / ".numba",
        "MPLCONFIGDIR": home / ".mpl",
        "TMPDIR": home / "tmp",
    }.items():
        value.mkdir(parents=True, exist_ok=True) if key != "HOME" else None
        monkeypatch.setenv(key, str(value))


def packet(kind="inner", slug="demo", digest=None):
    if kind == "hearing":
        result = {
            "schema": "galdr.hearing_stream.v0",
            "track": slug,
            "model": "synthetic",
            "prompt_version": "v0",
            "literal_claim_allowed": False,
            "full_mix_first": True,
            "duration_hint_sec": 1.0,
            "event_count": 1,
            "events": [
                {
                    "t": 0.0,
                    "now": "A tone.",
                    "voice": {"intensity": "none"},
                    "density": "thin",
                    "confidence": "high",
                }
            ],
        }
        if digest is not None:
            result["audio_sha256"] = digest
        return result
    subject = {"slug": slug}
    if digest is not None:
        subject["audio_sha256"] = digest
    return {
        "schema": "galdr.inner_ear_packet.v0",
        "subject": subject,
        "witness": {"kind": "model_audio", "model": "synthetic"},
        "literal_claim_allowed": False,
        "full_mix_first": True,
        "opening": {},
        "hinges": [],
        "surface": {},
        "uncertainties": [],
        "suspect_claims": [],
        "assembler_notes": [],
    }


def analysis(slug="demo", digest=None):
    report = {"track": slug, "duration_seconds": 1.0}
    if digest is not None:
        report["source"] = {"audio_sha256": digest, "audio_path": "/obsolete/audio.wav"}
    return {"report": report}


def write_analysis(root, data, slug="demo"):
    directory = root / slug
    directory.mkdir(parents=True)
    for module, payload in data.items():
        (directory / f"{slug}_{module}.json").write_text(json.dumps(payload))


@pytest.mark.parametrize("kind", ["inner", "hearing"])
def test_known_wrong_track_rejected_at_direct_and_disk_entrypoints(tmp_path, kind):
    from galdr import Analysis, assemble
    from galdr.assemble import assemble_prompt, assemble_prompt_from_disk

    wrong = packet(kind, slug="other")
    with pytest.raises(ValueError, match="does not match"):
        assemble_prompt(analysis(), mode="blind", witness_packet=wrong)
    with pytest.raises(ValueError, match="does not match"):
        assemble(analysis(), mode="blind", witness_packet=wrong)
    write_analysis(tmp_path, analysis())
    with pytest.raises(ValueError, match="does not match"):
        assemble_prompt_from_disk("demo", tmp_path, mode="blind", witness_packet=wrong)
    with pytest.raises(ValueError, match="does not match"):
        assemble("demo", analysis_dir=tmp_path, mode="blind", witness_packet=wrong)
    with pytest.raises(ValueError, match="does not match"):
        Analysis.from_slug("demo", tmp_path).to_prompt(mode="blind", witness_packet=wrong)


@pytest.mark.parametrize("kind", ["inner", "hearing"])
def test_hash_match_conflict_and_malformed_hash(tmp_path, kind):
    from galdr.assemble import assemble_prompt
    from galdr.witness import assembly_provenance

    digest = hashlib.sha256(b"analyzed bytes").hexdigest()
    data = analysis(digest=digest)
    result = {}
    prompt = assemble_prompt(
        data, mode="blind", witness_packet=packet(kind, digest=digest.upper()), binding_out=result
    )
    assert result["status"] == "metadata_hash_match"
    assert "not proof of authenticity" in prompt
    assert (
        assembly_provenance(packet(kind, digest=digest), binding=result)["witness"]["binding"]
        == result
    )
    with pytest.raises(ValueError, match="SHA-256 does not match"):
        assemble_prompt(data, mode="blind", witness_packet=packet(kind, digest="f" * 64))
    with pytest.raises(ValueError, match="64-character hexadecimal"):
        assemble_prompt(data, mode="blind", witness_packet=packet(kind, digest="garbage"))


def test_legacy_and_unknown_identity_warn_without_false_verification():
    from galdr.assemble import assemble_prompt

    prompt = assemble_prompt(analysis(), mode="blind", witness_packet=packet())
    assert "identity_only_audio_unverified" in prompt
    assert "source audio bytes could not be compared" in prompt
    prompt = assemble_prompt(
        {"report": {"duration_seconds": 1}}, mode="blind", witness_packet=packet()
    )
    assert "unverified" in prompt
    assert "no comparable track" in prompt


def test_mixed_analysis_module_identities_and_hashes_rejected():
    from galdr.assemble import assemble_prompt

    mixed = analysis()
    mixed["harmony"] = {"track": "other"}
    with pytest.raises(ValueError, match="modules disagree on track"):
        assemble_prompt(mixed, mode="blind", witness_packet=packet())
    mixed = analysis(digest="a" * 64)
    mixed["melody"] = {"track": "demo", "source": {"audio_sha256": "b" * 64}}
    with pytest.raises(ValueError, match="modules disagree on source"):
        assemble_prompt(mixed, mode="blind", witness_packet=packet(digest="a" * 64))


def test_renamed_source_path_and_replaced_old_file_are_not_read(tmp_path):
    from galdr.assemble import assemble_prompt

    digest = hashlib.sha256(b"original analyzed bytes").hexdigest()
    old = tmp_path / "old-name.wav"
    old.write_bytes(b"replaced after analysis")
    data = analysis(digest=digest)
    data["report"]["source"]["audio_path"] = str(old)
    prompt = assemble_prompt(data, mode="blind", witness_packet=packet(digest=digest))
    assert "metadata_hash_match" in prompt
    assert old.read_bytes() == b"replaced after analysis"


def test_loaded_source_hash_is_captured_at_decode_time(tmp_path, monkeypatch):
    import numpy as np
    from galdr import audio_context

    source = tmp_path / "renamed.wav"
    source.write_bytes(b"source bytes")
    monkeypatch.setattr(audio_context.librosa, "load", lambda *args, **kwargs: (np.ones(4), 4))
    stable = audio_context.load_audio_context(str(source))
    assert stable.audio_sha256 == hashlib.sha256(b"source bytes").hexdigest()

    def replace_during_decode(*args, **kwargs):
        source.write_bytes(b"changed bytes")
        return np.ones(4), 4

    monkeypatch.setattr(audio_context.librosa, "load", replace_during_decode)
    assert audio_context.load_audio_context(str(source)).audio_sha256 is None


def test_cli_mismatch_and_staging_failure_leave_outputs_unchanged(tmp_path):
    write_analysis(tmp_path, analysis())
    witness = tmp_path / "witness.json"
    witness.write_text(json.dumps(packet(slug="other")))
    output = tmp_path / "prompt.md"
    output.write_text("old prompt")
    provenance = tmp_path / "provenance.json"
    provenance.write_text("old provenance")
    env = os.environ.copy()
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
    command = [
        sys.executable,
        "-m",
        "galdr",
        "assemble",
        "demo",
        "--analysis-dir",
        str(tmp_path),
        "--mode",
        "blind",
        "--witness-packet",
        str(witness),
        "--output",
        str(output),
        "--provenance-output",
        str(provenance),
    ]
    result = subprocess.run(command, capture_output=True, text=True, env=env)
    assert result.returncode != 0 and "does not match" in result.stderr
    assert output.read_text() == "old prompt"
    assert provenance.read_text() == "old provenance"
    witness.write_text(json.dumps(packet()))
    result = subprocess.run(
        command[:-1] + [str(tmp_path / "missing" / "provenance.json")],
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode != 0
    assert output.read_text() == "old prompt"
    assert provenance.read_text() == "old provenance"
    result = subprocess.run(command, capture_output=True, text=True, env=env)
    assert result.returncode == 0
    assert "identity_only_audio_unverified" in output.read_text()
    assert (
        json.loads(provenance.read_text())["witness"]["binding"]["status"]
        == "identity_only_audio_unverified"
    )


def test_no_witness_and_template_only_have_no_witness_claim(tmp_path):
    from galdr.assemble import assemble_prompt

    plain = assemble_prompt(analysis(), mode="blind")
    assert "Witness source binding" not in plain
    template = assemble_prompt(
        analysis(), template="inner-ear", witness_packet=packet(slug="other")
    )
    assert "Witness source binding" not in template
    assert "## Optional witness packet" not in template


def test_second_publish_failure_rolls_back_both_outputs(tmp_path, monkeypatch):
    from galdr import cli

    prompt = tmp_path / "prompt.md"
    provenance = tmp_path / "provenance.json"
    prompt.write_text("old prompt")
    provenance.write_text("old provenance")
    replace = cli.os.replace
    calls = 0

    def fail_second_publish(source, target):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("synthetic publish failure")
        return replace(source, target)

    monkeypatch.setattr(cli.os, "replace", fail_second_publish)
    with pytest.raises(OSError, match="synthetic publish failure"):
        cli._write_assembly_outputs([(prompt, "new prompt"), (provenance, "new provenance")])
    assert prompt.read_text() == "old prompt"
    assert provenance.read_text() == "old provenance"
    assert sorted(path.name for path in tmp_path.iterdir() if path.is_file()) == [
        "prompt.md",
        "provenance.json",
    ]


def test_cli_template_only_provenance_omits_unused_witness(tmp_path):
    write_analysis(tmp_path, analysis())
    witness = tmp_path / "witness.json"
    witness.write_text(json.dumps(packet(slug="other")))
    provenance = tmp_path / "provenance.json"
    env = os.environ.copy()
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "galdr",
            "assemble",
            "demo",
            "--analysis-dir",
            str(tmp_path),
            "--template",
            "inner-ear",
            "--witness-packet",
            str(witness),
            "--provenance-output",
            str(provenance),
        ],
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode == 0
    assert "Witness source binding" not in result.stdout
    assert "witness" not in json.loads(provenance.read_text())


def test_cli_hash_conflict_precedes_output_and_matching_hash_is_recorded(tmp_path):
    digest = hashlib.sha256(b"analyzed").hexdigest()
    write_analysis(tmp_path, analysis(digest=digest))
    witness = tmp_path / "witness.json"
    witness.write_text(json.dumps(packet(digest="f" * 64)))
    output = tmp_path / "prompt.md"
    provenance = tmp_path / "provenance.json"
    env = os.environ.copy()
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
    command = [
        sys.executable,
        "-m",
        "galdr",
        "assemble",
        "demo",
        "--analysis-dir",
        str(tmp_path),
        "--mode",
        "blind",
        "--witness-packet",
        str(witness),
        "--output",
        str(output),
        "--provenance-output",
        str(provenance),
    ]
    result = subprocess.run(command, capture_output=True, text=True, env=env)
    assert result.returncode != 0 and "SHA-256 does not match" in result.stderr
    assert not output.exists() and not provenance.exists()
    witness.write_text(json.dumps(packet(digest=digest)))
    result = subprocess.run(command, capture_output=True, text=True, env=env)
    assert result.returncode == 0
    assert "metadata_hash_match" in output.read_text()
    assert (
        json.loads(provenance.read_text())["witness"]["binding"]["status"] == "metadata_hash_match"
    )


@pytest.mark.slow
def test_cli_listen_stamps_same_analyzed_bytes_across_modules(tmp_path):
    import numpy as np
    import soundfile as sf

    sample_rate = 22050
    time = np.linspace(0, 3, sample_rate * 3, endpoint=False)
    audio = tmp_path / "synthetic.wav"
    signal = 0.18 * np.sin(2 * np.pi * 220 * time) + 0.08 * np.sin(2 * np.pi * 440 * time)
    signal *= np.linspace(0.35, 1.0, len(time))
    sf.write(audio, signal, sample_rate)
    root = tmp_path / "analysis"
    env = os.environ.copy()
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "galdr",
            "listen",
            str(audio),
            "--name",
            "demo",
            "--analysis-dir",
            str(root),
            "--no-catalog",
        ],
        capture_output=True,
        text=True,
        env=env,
        timeout=300,
    )
    assert result.returncode == 0, result.stderr[-2000:]
    digest = hashlib.sha256(audio.read_bytes()).hexdigest()
    for module in ("report", "perception", "harmony", "melody", "overtone"):
        payload = json.loads((root / "demo" / f"demo_{module}.json").read_text())
        assert payload["source"]["audio_sha256"] == digest, module
        if module == "perception":
            assert payload["source"]["audio_path"] == str(audio)
        else:
            assert "audio_path" not in payload["source"]
    from galdr.assemble import assemble_prompt_from_disk

    binding = {}
    assemble_prompt_from_disk(
        "demo", root, mode="blind", witness_packet=packet(digest=digest), binding_out=binding
    )
    assert binding["status"] == "metadata_hash_match"


def test_matching_packet_hash_does_not_hide_hashless_legacy_module():
    from galdr.assemble import assemble_prompt

    data = analysis(digest="a" * 64)
    data["harmony"] = {"track": "demo", "duration": 1.0}
    binding = {}
    prompt = assemble_prompt(
        data, mode="blind", witness_packet=packet(digest="a" * 64), binding_out=binding
    )
    assert binding["status"] == "metadata_hash_match_partial"
    assert "audio bytes remain unverified" in prompt


def test_failed_restore_keeps_backup_and_primary_error(tmp_path, monkeypatch, capsys):
    from galdr import cli

    prompt = tmp_path / "prompt.md"
    provenance = tmp_path / "provenance.json"
    prompt.write_text("old prompt")
    provenance.write_text("old provenance")
    replace = cli.os.replace
    calls = 0

    def fail_publish_and_restore(source, target):
        nonlocal calls
        calls += 1
        if calls in (2, 3):
            raise OSError("publish failed" if calls == 2 else "restore failed")
        return replace(source, target)

    monkeypatch.setattr(cli.os, "replace", fail_publish_and_restore)
    with pytest.raises(OSError, match="publish failed"):
        cli._write_assembly_outputs([(prompt, "new prompt"), (provenance, "new provenance")])
    backups = list(tmp_path.glob(".prompt.md.backup.*"))
    assert len(backups) == 1
    assert backups[0].read_text() == "old prompt"
    assert str(backups[0]) in capsys.readouterr().err
    assert prompt.read_text() == "new prompt"
    assert provenance.read_text() == "old provenance"


def test_output_regular_mode_preserved_and_symlink_rejected_before_write(tmp_path):
    from galdr.cli import _write_assembly_outputs

    output = tmp_path / "prompt.md"
    output.write_text("old prompt")
    output.chmod(0o644)
    _write_assembly_outputs([(output, "new prompt")])
    assert output.stat().st_mode & 0o777 == 0o644
    target = tmp_path / "target.md"
    target.write_text("old target")
    link = tmp_path / "linked.md"
    link.symlink_to(target)
    with pytest.raises(ValueError, match="symlinks are not supported"):
        _write_assembly_outputs([(output, "another prompt"), (link, "new target")])
    assert output.read_text() == "new prompt"
    assert target.read_text() == "old target"
    assert link.is_symlink()


@pytest.mark.parametrize("kind", ["inner", "hearing"])
def test_context_only_disk_and_analysis_entrypoint_are_unverified(tmp_path, kind):
    from galdr import Analysis
    from galdr.assemble import assemble_prompt, assemble_prompt_from_disk

    context_dir = tmp_path / "demo"
    context_dir.mkdir()
    (context_dir / "context.json").write_text(json.dumps({"title": "Context only"}))
    binding = {}
    prompt = assemble_prompt_from_disk(
        "demo", tmp_path, mode="blind", witness_packet=packet(kind), binding_out=binding
    )
    assert binding["status"] == "unverified"
    assert "no comparable track" in prompt
    assert "unverified" in Analysis.from_slug("demo", tmp_path).to_prompt(
        mode="blind", witness_packet=packet(kind)
    )
    direct_binding = {}
    assemble_prompt({}, mode="blind", witness_packet=packet(kind), binding_out=direct_binding)
    assert direct_binding["status"] == "unverified"
    with pytest.raises(ValueError, match="requested analysis slug"):
        assemble_prompt_from_disk(
            "demo", tmp_path, mode="blind", witness_packet=packet(kind, slug="other")
        )


@pytest.mark.parametrize("malformed", ["module", "stream"])
def test_malformed_loaded_identity_rejected_direct_and_disk(tmp_path, malformed):
    from galdr.assemble import assemble_prompt, assemble_prompt_from_disk

    digest = "a" * 64
    data = analysis(digest=digest)
    if malformed == "module":
        data["harmony"] = "bad"
        expected = "harmony payload is malformed"
    else:
        data["perception"] = {
            "track": "demo",
            "source": {"audio_sha256": digest},
            "stream_metadata": "bad",
        }
        expected = "perception stream metadata is malformed"
    with pytest.raises(ValueError, match=expected):
        assemble_prompt(data, mode="blind", witness_packet=packet(digest=digest))
    write_analysis(tmp_path, data)
    with pytest.raises(ValueError, match=expected):
        assemble_prompt_from_disk(
            "demo", tmp_path, mode="blind", witness_packet=packet(digest=digest)
        )


def test_loaded_missing_module_none_is_not_malformed(tmp_path):
    from galdr.assemble import assemble_prompt_from_disk

    write_analysis(tmp_path, analysis(digest="a" * 64))
    binding = {}
    assemble_prompt_from_disk(
        "demo",
        tmp_path,
        mode="blind",
        witness_packet=packet(digest="a" * 64),
        binding_out=binding,
    )
    assert binding["status"] == "metadata_hash_match"


@pytest.mark.parametrize("contents", ["{bad json", "null"])
def test_present_uninspectable_module_rejected_on_disk_and_cli(tmp_path, contents):
    from galdr.assemble import assemble_prompt_from_disk, load_analysis

    digest = "a" * 64
    write_analysis(tmp_path, analysis(digest=digest))
    broken = tmp_path / "demo" / "demo_harmony.json"
    broken.write_text(contents)
    # Legacy/no-witness callers retain the graceful loader behavior.
    assert load_analysis("demo", tmp_path)["harmony"] is None
    assert "Witness source binding" not in assemble_prompt_from_disk("demo", tmp_path, mode="blind")
    with pytest.raises(ValueError, match="harmony.*malformed"):
        assemble_prompt_from_disk(
            "demo", tmp_path, mode="blind", witness_packet=packet(digest=digest)
        )

    witness = tmp_path / "witness.json"
    witness.write_text(json.dumps(packet(digest=digest)))
    output = tmp_path / "prompt.md"
    output.write_text("old prompt")
    provenance = tmp_path / "provenance.json"
    provenance.write_text("old provenance")
    env = os.environ.copy()
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "galdr",
            "assemble",
            "demo",
            "--analysis-dir",
            str(tmp_path),
            "--mode",
            "blind",
            "--witness-packet",
            str(witness),
            "--output",
            str(output),
            "--provenance-output",
            str(provenance),
        ],
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode != 0 and "harmony" in result.stderr
    assert output.read_text() == "old prompt"
    assert provenance.read_text() == "old provenance"


def test_loaded_top_level_module_without_track_is_partial_direct_and_disk(tmp_path):
    from galdr.assemble import assemble_prompt, assemble_prompt_from_disk

    digest = "a" * 64
    data = analysis(digest=digest)
    data["harmony"] = {"source": {"audio_sha256": digest}}
    binding = {}
    assemble_prompt(data, mode="blind", witness_packet=packet(digest=digest), binding_out=binding)
    assert binding["status"] == "metadata_hash_match_partial"
    write_analysis(tmp_path, data)
    binding = {}
    assemble_prompt_from_disk(
        "demo", tmp_path, mode="blind", witness_packet=packet(digest=digest), binding_out=binding
    )
    assert binding["status"] == "metadata_hash_match_partial"


def test_nested_perception_stream_without_track_keeps_full_match():
    from galdr.assemble import assemble_prompt

    digest = "a" * 64
    data = analysis(digest=digest)
    data["perception"] = {
        "track": "demo",
        "source": {"audio_sha256": digest},
        "stream_metadata": {"source": {"audio_sha256": digest}},
    }
    binding = {}
    assemble_prompt(data, mode="blind", witness_packet=packet(digest=digest), binding_out=binding)
    assert binding["status"] == "metadata_hash_match"


def test_rendered_raw_perception_stream_without_source_metadata_is_partial_direct_disk_and_cli(
    tmp_path,
):
    from galdr.assemble import assemble_prompt, assemble_prompt_from_disk

    digest = "a" * 64
    data = analysis(digest=digest)
    data["perception"] = {
        "track": "demo",
        "source": {"audio_sha256": digest},
        "stream": [{"event": "switch", "t": 1}],
    }
    direct_binding = {}
    direct_prompt = assemble_prompt(
        data, mode="blind", witness_packet=packet(digest=digest), binding_out=direct_binding
    )
    assert "switch" in direct_prompt
    assert direct_binding["status"] == "metadata_hash_match_partial"

    write_analysis(
        tmp_path,
        {
            "report": data["report"],
            "perception": {"track": "demo", "source": {"audio_sha256": digest}},
        },
    )
    (tmp_path / "demo" / "demo_stream.json").write_text(json.dumps(data["perception"]["stream"]))
    disk_binding = {}
    disk_prompt = assemble_prompt_from_disk(
        "demo",
        tmp_path,
        mode="blind",
        witness_packet=packet(digest=digest),
        binding_out=disk_binding,
    )
    assert "switch" in disk_prompt
    assert disk_binding["status"] == "metadata_hash_match_partial"

    witness_path = tmp_path / "witness.json"
    witness_path.write_text(json.dumps(packet(digest=digest)))
    output_path = tmp_path / "prompt.md"
    provenance_path = tmp_path / "provenance.json"
    env = os.environ.copy()
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "galdr",
            "assemble",
            "demo",
            "--analysis-dir",
            str(tmp_path),
            "--mode",
            "blind",
            "--witness-packet",
            str(witness_path),
            "--output",
            str(output_path),
            "--provenance-output",
            str(provenance_path),
        ],
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode == 0, result.stderr
    assert "switch" in output_path.read_text()
    assert "metadata_hash_match_partial" in output_path.read_text()
    assert (
        json.loads(provenance_path.read_text())["witness"]["binding"]["status"]
        == "metadata_hash_match_partial"
    )


def test_empty_ignored_perception_stream_without_metadata_keeps_full_match():
    from galdr.assemble import assemble_prompt

    digest = "a" * 64
    data = analysis(digest=digest)
    data["perception"] = {"track": "demo", "source": {"audio_sha256": digest}, "stream": []}
    binding = {}
    assemble_prompt(data, mode="blind", witness_packet=packet(digest=digest), binding_out=binding)
    assert binding["status"] == "metadata_hash_match"


def test_wrapped_perception_stream_hash_conflict_still_rejected_direct_and_disk(tmp_path):
    from galdr.assemble import assemble_prompt, assemble_prompt_from_disk

    digest = "a" * 64
    data = analysis(digest=digest)
    data["perception"] = {
        "track": "demo",
        "source": {"audio_sha256": digest},
        "stream": [{"event": "switch", "t": 1}],
        "stream_metadata": {"source": {"audio_sha256": "b" * 64}},
    }
    with pytest.raises(ValueError, match="analysis modules disagree on source"):
        assemble_prompt(data, mode="blind", witness_packet=packet(digest=digest))

    write_analysis(
        tmp_path,
        {
            "report": data["report"],
            "perception": {"track": "demo", "source": {"audio_sha256": digest}},
        },
    )
    (tmp_path / "demo" / "demo_stream.json").write_text(
        json.dumps(
            {
                "source": {"audio_sha256": "b" * 64},
                "stream": data["perception"]["stream"],
            }
        )
    )
    with pytest.raises(ValueError, match="analysis modules disagree on source"):
        assemble_prompt_from_disk(
            "demo", tmp_path, mode="blind", witness_packet=packet(digest=digest)
        )
