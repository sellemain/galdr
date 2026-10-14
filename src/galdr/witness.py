"""Validation helpers for optional model-produced witness evidence."""

from __future__ import annotations

import re
from typing import Any

from . import __version__


INNER_EAR_PACKET_SCHEMA = "galdr.inner_ear_packet.v0"
HEARING_STREAM_SCHEMA = "galdr.hearing_stream.v0"
WITNESS_SCHEMAS = {INNER_EAR_PACKET_SCHEMA, HEARING_STREAM_SCHEMA}
HEARING_VOICE_INTENSITIES = {"none", "soft", "medium", "hard", "screamed"}
HEARING_DENSITIES = {"thin", "medium", "thick", "wall"}
HEARING_CONFIDENCES = {"medium", "high"}


def validate_witness_packet(packet: Any) -> dict:
    """Validate a supported optional witness packet without a JSON Schema dependency.

    Supported schemas:
    - ``galdr.inner_ear_packet.v0`` — sparse hinge packet
    - ``galdr.hearing_stream.v0`` — dense chronological hearing log
    """
    if not isinstance(packet, dict):
        raise ValueError("witness packet must be a JSON object")

    schema = packet.get("schema")
    if schema == INNER_EAR_PACKET_SCHEMA:
        validated = _validate_inner_ear_packet(packet)
    elif schema == HEARING_STREAM_SCHEMA:
        validated = _validate_hearing_stream(packet)
    else:
        raise ValueError(
            "witness packet schema must be one of: " + ", ".join(sorted(WITNESS_SCHEMAS))
        )
    witness_identity(validated)
    return validated


def _validate_inner_ear_packet(packet: dict) -> dict:
    if packet.get("literal_claim_allowed") is not False:
        raise ValueError("witness packet must set literal_claim_allowed to false")
    if packet.get("full_mix_first") is not True:
        raise ValueError("witness packet must set full_mix_first to true")

    subject = packet.get("subject")
    if not isinstance(subject, dict):
        raise ValueError("witness packet subject must be an object")
    slug = subject.get("slug")
    if not isinstance(slug, str) or not slug.strip():
        raise ValueError("witness packet subject must include non-empty slug")

    witness = packet.get("witness")
    if not isinstance(witness, dict):
        raise ValueError("witness packet witness must be an object")
    if witness.get("kind") != "model_audio":
        raise ValueError("witness packet witness kind must be model_audio")
    model = witness.get("model")
    if not isinstance(model, str) or not model.strip():
        raise ValueError("witness packet witness must include non-empty model")

    for field in ("opening", "surface"):
        if not isinstance(packet.get(field), dict):
            raise ValueError(f"witness packet {field} must be an object")

    for field in ("uncertainties", "suspect_claims"):
        values = packet.get(field)
        if not isinstance(values, list) or any(not isinstance(value, dict) for value in values):
            raise ValueError(f"witness packet {field} must be an array of objects")

    assembler_notes = packet.get("assembler_notes")
    if not isinstance(assembler_notes, list) or any(
        not isinstance(note, str) for note in assembler_notes
    ):
        raise ValueError("witness packet assembler_notes must be an array of strings")

    hinges = packet.get("hinges")
    if not isinstance(hinges, list):
        raise ValueError("witness packet hinges must be an array")
    for index, hinge in enumerate(hinges):
        if not isinstance(hinge, dict):
            raise ValueError(f"witness packet hinge {index} must be an object")
        time_sec = hinge.get("time_sec")
        if isinstance(time_sec, bool) or not isinstance(time_sec, (int, float)) or time_sec < 0:
            raise ValueError(f"witness packet hinge {index} time_sec must be non-negative")
        for field in ("kind", "claim"):
            value = hinge.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"witness packet hinge {index} must include non-empty {field}")
        confidence = hinge.get("confidence")
        if (
            isinstance(confidence, bool)
            or not isinstance(confidence, (int, float))
            or not 0 <= confidence <= 1
        ):
            raise ValueError(f"witness packet hinge {index} confidence must be between 0 and 1")
        if not isinstance(hinge.get("suspect"), bool):
            raise ValueError(f"witness packet hinge {index} suspect must be a boolean")
    return packet


def _validate_hearing_stream(packet: dict) -> dict:
    """Validate a frozen v0 dense hearing-stream witness."""
    packet = dict(packet)

    if packet.get("literal_claim_allowed") is not False:
        raise ValueError("hearing stream must set literal_claim_allowed to false")

    if packet.get("full_mix_first") is not True:
        raise ValueError("hearing stream must set full_mix_first to true")

    for field in ("track", "model", "prompt_version"):
        value = packet.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"hearing stream must include non-empty {field}")

    try:
        duration = float(packet["duration_hint_sec"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("hearing stream duration_hint_sec must be a number") from exc
    if duration <= 0:
        raise ValueError("hearing stream duration_hint_sec must be positive")

    events = packet.get("events")
    if not isinstance(events, list) or not events:
        raise ValueError("hearing stream events must be a non-empty array")
    if packet.get("event_count") != len(events):
        raise ValueError("hearing stream event_count must equal events length")

    previous_t = -1.0
    for index, event in enumerate(events):
        if not isinstance(event, dict):
            raise ValueError(f"hearing stream event {index} must be an object")
        if "t" not in event:
            raise ValueError(f"hearing stream event {index} must include t")
        try:
            event_t = float(event["t"])
        except (TypeError, ValueError) as exc:
            raise ValueError(f"hearing stream event {index} t must be a number") from exc
        if event_t < 0 or event_t > duration + 0.5:
            raise ValueError(f"hearing stream event {index} t must be within the source duration")
        if event_t < previous_t:
            raise ValueError("hearing stream event timestamps must be monotonic")
        previous_t = event_t
        now = event.get("now") or event.get("foreground")
        if not isinstance(now, str) or not now.strip():
            raise ValueError(
                f"hearing stream event {index} must include a non-empty now/foreground"
            )
        voice = event.get("voice")
        if not isinstance(voice, dict):
            raise ValueError(f"hearing stream event {index} voice must be an object")
        intensity = voice.get("intensity")
        if intensity not in HEARING_VOICE_INTENSITIES:
            choices = ", ".join(sorted(HEARING_VOICE_INTENSITIES))
            raise ValueError(
                f"hearing stream event {index} voice intensity must be one of: {choices}"
            )
        if event.get("density") not in HEARING_DENSITIES:
            choices = ", ".join(sorted(HEARING_DENSITIES))
            raise ValueError(f"hearing stream event {index} density must be one of: {choices}")
        if event.get("confidence") not in HEARING_CONFIDENCES:
            choices = ", ".join(sorted(HEARING_CONFIDENCES))
            raise ValueError(f"hearing stream event {index} confidence must be one of: {choices}")
    return packet


def witness_kind(packet: dict) -> str:
    """Return a stable kind label for rendering."""
    schema = packet.get("schema")
    if schema == HEARING_STREAM_SCHEMA:
        return "hearing_stream"
    if schema == INNER_EAR_PACKET_SCHEMA:
        return "inner_ear_packet"
    return "unknown"


_SHA256 = re.compile(r"[0-9a-fA-F]{64}\Z")


def _hash(value: Any, label: str) -> str:
    if not isinstance(value, str) or not _SHA256.fullmatch(value):
        raise ValueError(f"{label} must be a 64-character hexadecimal SHA-256")
    return value.lower()


def witness_identity(packet: dict) -> tuple[str, str | None]:
    """Return packet-asserted slug and optional source-byte hash."""
    if packet["schema"] == INNER_EAR_PACKET_SCHEMA:
        subject = packet["subject"]
        return subject["slug"].strip(), (
            _hash(subject["audio_sha256"], "witness subject.audio_sha256")
            if "audio_sha256" in subject
            else None
        )
    return packet["track"].strip(), (
        _hash(packet["audio_sha256"], "hearing stream audio_sha256")
        if "audio_sha256" in packet
        else None
    )


def bind_witness_packet(packet: dict, analysis: dict, expected_slug: str | None = None) -> dict:
    """Reject known conflicts; report what identity evidence was actually comparable.

    Only stored analysis metadata is consulted. File paths inside either artifact
    are never dereferenced, and equality of asserted hashes is not authenticity.
    """
    packet = validate_witness_packet(packet)
    witness_slug, witness_hash = witness_identity(packet)
    tracks: set[str] = set()
    hashes: set[str] = set()
    hashless_modules = 0
    trackless_modules = 0
    for module, payload in analysis.items():
        # Disk loading uses None for absent modules; a present malformed module
        # cannot be silently skipped while claiming a full metadata match.
        if payload is None:
            continue
        if not isinstance(payload, dict):
            raise ValueError(f"analysis {module} payload is malformed")
        if payload.get("track") is None:
            trackless_modules += 1
        # Prompt assembly consumes a non-empty perception stream. Without its
        # own metadata, that contributing artifact has no comparable source hash.
        if module == "perception" and payload.get("stream") and "stream_metadata" not in payload:
            hashless_modules += 1
        items = [(module, payload)]
        if "stream_metadata" in payload:
            stream = payload["stream_metadata"]
            if not isinstance(stream, dict):
                raise ValueError(f"analysis {module} stream metadata is malformed")
            items.append((f"{module} stream", stream))
        for label, item in items:
            track = item.get("track")
            if track is not None:
                if not isinstance(track, str) or not track.strip():
                    raise ValueError(f"analysis {label} track is malformed")
                tracks.add(track.strip())
            source = item.get("source")
            if isinstance(source, dict) and source.get("audio_sha256") is not None:
                hashes.add(_hash(source["audio_sha256"], f"analysis {label} source.audio_sha256"))
            else:
                hashless_modules += 1
    if expected_slug is not None and witness_slug != expected_slug:
        raise ValueError(
            f"witness track '{witness_slug}' does not match requested analysis slug '{expected_slug}'"
        )
    if len(tracks) > 1:
        raise ValueError("analysis modules disagree on track identity")
    if len(hashes) > 1:
        raise ValueError("analysis modules disagree on source audio SHA-256")
    analysis_slug = next(iter(tracks), None)
    analysis_hash = next(iter(hashes), None)
    if analysis_slug is not None and witness_slug != analysis_slug:
        raise ValueError(
            f"witness track '{witness_slug}' does not match analysis track '{analysis_slug}'"
        )
    if witness_hash is not None and analysis_hash is not None and witness_hash != analysis_hash:
        raise ValueError("witness audio SHA-256 does not match analyzed source audio SHA-256")
    if witness_hash is not None and analysis_hash is not None:
        if hashless_modules or trackless_modules or analysis_slug is None:
            status = "metadata_hash_match_partial"
            message = (
                "Stored source hashes match the packet, but some analysis identity is missing; "
                "track or audio bytes remain unverified. This is not proof of authenticity."
            )
        else:
            status = "metadata_hash_match"
            message = "Packet and analysis assert the same source-byte SHA-256; this is not proof of authenticity."
    elif analysis_slug is not None:
        status = "identity_only_audio_unverified"
        message = "Track labels match, but source audio bytes could not be compared."
    else:
        status = "unverified"
        message = "Analysis has no comparable track or source-byte identity."
    return {"status": status, "message": message}


def assembly_provenance(
    packet: dict | None = None, vocal_timing_packet: dict | None = None, binding: dict | None = None
) -> dict:
    """Return exact Galdr and optional witness provenance for a generated document."""
    result = {
        "schema": "galdr.assembly_provenance.v1",
        "galdr_version": __version__,
    }
    if packet is not None:
        packet = validate_witness_packet(packet)
        witness = {
            "schema": packet["schema"],
            "kind": witness_kind(packet),
        }
        packet_witness = packet.get("witness")
        packet_witness = packet_witness if isinstance(packet_witness, dict) else {}
        for field in ("model", "prompt_version"):
            value = packet.get(field) or packet_witness.get(field)
            if isinstance(value, str) and value.strip():
                witness[field] = value.strip()
        witness["binding"] = binding or {
            "status": "unverified",
            "message": "No analysis identity was supplied to this provenance call.",
        }
        result["witness"] = witness
    if vocal_timing_packet is not None:
        timing = {
            "schema": vocal_timing_packet.get("schema"),
            "window_count": len(vocal_timing_packet.get("windows") or []),
        }
        for field in ("source", "audioSha256"):
            value = vocal_timing_packet.get(field)
            if isinstance(value, str) and value.strip():
                timing[field] = value.strip()
        result["vocal_timing"] = timing
    return result
