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
    # Pin the source while decoding. Never infer its identity later from a path
    # that may have been replaced after this listen.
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


def analyzed_source(ctx: AudioContext) -> dict:
    """Source identity pinned when this decoded audio was loaded."""
    return {"kind": "local_audio", "audio_path": ctx.path, "audio_sha256": ctx.audio_sha256}
