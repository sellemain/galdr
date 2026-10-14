"""Shared audio context for one galdr listen run."""

from __future__ import annotations

from dataclasses import dataclass

import librosa
import numpy as np

from .provenance import file_sha256


@dataclass(frozen=True)
class AudioContext:
    """Loaded mono audio shared across analysis modules."""

    y: np.ndarray
    sr: int
    duration: float
    path: str | None = None
    audio_sha256: str | None = None


def load_audio_context(audio_path: str, *, sr: int = 22050) -> AudioContext:
    """Load audio once with galdr's standard analysis parameters."""
    # Compare source path hashes before and after decoding. This catches ordinary
    # replacement, but does not pin a stable file descriptor or decoded bytes.
    before = file_sha256(audio_path)
    y, loaded_sr = librosa.load(audio_path, sr=sr, mono=True)
    after = file_sha256(audio_path)
    duration = librosa.get_duration(y=y, sr=loaded_sr)
    return AudioContext(
        y=y,
        sr=loaded_sr,
        duration=float(duration),
        path=audio_path,
        audio_sha256=before if before is not None and before == after else None,
    )


def analyzed_source(ctx: AudioContext, *, include_path: bool = False) -> dict:
    """Source hash sampled around decoding; optionally retain legacy path metadata."""
    source = {"kind": "local_audio", "audio_sha256": ctx.audio_sha256}
    if include_path:
        source["audio_path"] = ctx.path
    return source
