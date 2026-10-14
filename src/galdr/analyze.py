#!/usr/bin/env python3
"""Audio perception pipeline — base audio analysis.

For each track: load audio, extract tempo/beat, spectral features,
generate visualizations (spectrogram, beat grid, energy curve),
and output a structured perception report.
"""

import json
import warnings
from pathlib import Path

import librosa
import librosa.display
import pyloudnorm as pyln
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .constants import (
    PITCH_NAMES,
    SEGMENT_MIN_GAP_SEC,
    SEGMENT_MIN_TAIL_SEC,
    ENERGY_ARC_SEGMENTS,
    NULL_SIGNAL_RMS_THRESHOLD,
)
from .audio_context import AudioContext, analyzed_source, load_audio_context
from .tempo import estimate_metric_tension, estimate_tempo_profile, windowed_beat_tempos

warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=UserWarning)


def _null_signal_report(y: np.ndarray, sr: int, track_name: str) -> dict | None:
    """Return a null-signal report when audio is degenerate, otherwise None."""
    duration = librosa.get_duration(y=y, sr=sr)

    if duration <= 0:
        raise ValueError("Audio too short to analyze")

    rms_check = float(np.sqrt(np.mean(y.astype(np.float64) ** 2)))
    if rms_check >= NULL_SIGNAL_RMS_THRESHOLD:
        return None

    print(f"\n  [null signal] RMS={rms_check:.2e} < threshold={NULL_SIGNAL_RMS_THRESHOLD:.0e}")
    print("  Null or near-silent audio detected — no analysis performed.")
    print("  (To analyze intentional silence, use a track with natural floor noise.)")
    return {
        "track": track_name,
        "null_signal": True,
        "rms": rms_check,
        "duration_seconds": round(duration, 1),
        "reason": "rms_below_threshold",
    }


def detect_null_signal(
    audio_path: str, track_name: str, audio: AudioContext | None = None
) -> dict | None:
    """Load an audio file and return a null-signal report if it is degenerate."""
    ctx = audio or load_audio_context(audio_path)
    return _null_signal_report(ctx.y, ctx.sr, track_name)


def compute_body(
    *,
    duration: float,
    beat_count: int,
    pulse: float,
    pulse_confidence: float | None,
    pulse_ambiguous: bool,
    surface_balance: float,
    onsets_per_second: float,
) -> dict:
    """Estimate felt motor entrainment separately from raw tempo detection.

    This is a conservative presentation metric.  It rewards stable pulse,
    real percussive support, enough onset activity to give the body something
    to grab, and enough beat evidence to trust the estimate.  Ambiguous tempo
    does not erase entrainment, but it dampens confidence and changes the note.
    """
    pulse_conf = 0.5 if pulse_confidence is None else float(np.clip(pulse_confidence, 0.0, 1.0))
    pulse_component = float(np.clip(pulse, 0.0, 1.0)) * pulse_conf
    if pulse_ambiguous:
        pulse_component *= 0.75

    percussive_component = float(np.clip(surface_balance, 0.0, 1.0))

    # Motor entrainment needs audible events, but extra density stops helping once the
    # surface is busy enough.  4 onsets/sec is already plenty of handle.
    onset_component = float(np.clip(onsets_per_second / 4.0, 0.0, 1.0))

    beats_per_second = beat_count / duration if duration > 0 else 0.0
    # Below ~0.5 beats/sec there is weak beat evidence; 2 beats/sec saturates.
    beat_component = float(np.clip(beats_per_second / 2.0, 0.0, 1.0))

    score = (
        0.45 * pulse_component
        + 0.25 * percussive_component
        + 0.20 * onset_component
        + 0.10 * beat_component
    )
    if pulse_ambiguous:
        score *= 0.90
    score = float(np.clip(score, 0.0, 1.0))

    if score >= 0.75:
        state = "locked"
    elif score >= 0.50:
        state = "emerging"
    elif score >= 0.25:
        state = "weak"
    else:
        state = "absent"

    if state == "locked":
        if percussive_component >= 0.45:
            note = "strong motor capture with real percussive support"
        else:
            note = "steady felt pulse; entrainment comes more from regularity than percussion"
    elif state == "emerging":
        note = "felt pulse is available but not fully locked"
    elif state == "weak":
        note = "some pulse evidence, but the body has little to hold"
    else:
        note = "no reliable motor entrainment detected"

    if pulse_ambiguous:
        note += "; pulse interpretation is ambiguous/alternate-pulse"

    return {
        "body": round(score, 3),
        "body_state": state,
        "entrainment_note": note,
    }


def compute_weight(
    *,
    pulse: float,
    pulse_confidence: float | None,
    body: float,
    surface_balance: float,
    onsets_per_second: float,
    harmonic_weight: float,
    percussive_weight: float,
    dynamic_range_ratio: float,
) -> dict:
    """Estimate weight that comes from weight, drag, or sway.

    This is intentionally separate from body.  Entrainment asks
    whether the body entrains to a forward motor; this asks whether the track
    makes the body feel held, slowed, or pulled by sustained pressure.
    """
    pulse_conf = 0.5 if pulse_confidence is None else float(np.clip(pulse_confidence, 0.0, 1.0))
    harmonic_mass = (
        harmonic_weight / (harmonic_weight + percussive_weight)
        if (harmonic_weight + percussive_weight) > 0
        else 0.0
    )
    harmonic_component = float(np.clip((harmonic_mass - 0.45) / 0.45, 0.0, 1.0))

    slow_density = float(np.clip(1.0 - (onsets_per_second / 4.0), 0.0, 1.0))
    very_sparse = float(np.clip(1.0 - (onsets_per_second / 2.2), 0.0, 1.0))
    pulse_component = float(np.clip(pulse, 0.0, 1.0)) * pulse_conf
    drag_gap = float(np.clip((pulse_component - body) / 0.35, 0.0, 1.0))
    surface_balance_component = float(np.clip((0.55 - surface_balance) / 0.55, 0.0, 1.0))
    dynamics_component = float(np.clip(np.log10(max(dynamic_range_ratio, 1.0)) / 4.0, 0.0, 1.0))
    pressure_component = harmonic_component * surface_balance_component
    suspended_pull = drag_gap * slow_density

    score = float(
        np.clip(
            0.24 * pressure_component
            + 0.24 * suspended_pull
            + 0.18 * harmonic_component
            + 0.14 * slow_density
            + 0.10 * surface_balance_component
            + 0.06 * dynamics_component
            + 0.04 * very_sparse,
            0.0,
            1.0,
        )
    )

    if score >= 0.70:
        state = "heavy"
    elif score >= 0.34:
        state = "suspended"
    elif score >= 0.22:
        state = "present"
    else:
        state = "light"

    return {
        "weight": round(score, 3),
        "weight_state": state,
    }


def compute_track_features(y: np.ndarray, sr: int, track_name: str) -> dict:
    """Compute all track features from audio array. No file I/O, no plots.

    Args:
        y: audio time series (mono, float32)
        sr: sample rate
        track_name: track identifier used in report fields

    Returns:
        report dict with all computed features
    """
    # Null signal guard: degenerate/empty audio produces misleading metrics.
    # Return early with a clear message rather than indexing garbage into the catalog.
    null_report = _null_signal_report(y, sr, track_name)
    if null_report:
        return null_report

    duration = librosa.get_duration(y=y, sr=sr)

    # --- Tempo and beat tracking ---
    tempo, beats = librosa.beat.beat_track(y=y, sr=sr)
    beat_times = librosa.frames_to_time(beats, sr=sr)
    # tempo may be an array in newer librosa
    if hasattr(tempo, "__len__"):
        tempo = float(tempo[0]) if len(tempo) > 0 else 0.0
    else:
        tempo = float(tempo)
    tempo_profile = estimate_tempo_profile(tempo, window_tempos=windowed_beat_tempos(y, sr))

    # Beat intervals for rhythm analysis
    if len(beat_times) > 1:
        beat_intervals = np.diff(beat_times)
        pulse = max(0.0, 1.0 - (np.std(beat_intervals) / np.mean(beat_intervals)))
    else:
        beat_intervals = np.array([])
        pulse = 0.0

    tempo_profile.update(
        estimate_metric_tension(
            pulse=pulse,
            pulse_confidence=tempo_profile.get("pulse_confidence"),
            tempo_candidates=tempo_profile.get("tempo_candidates", []),
        )
    )

    # --- Spectral features ---
    # Mel spectrogram
    S = librosa.feature.melspectrogram(y=y, sr=sr, n_mels=128, fmax=8000)
    S_dB = librosa.power_to_db(S, ref=np.max)

    # Spectral centroid (brightness)
    centroid = librosa.feature.spectral_centroid(y=y, sr=sr)[0]

    # --- Chroma (harmonic content) ---
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr)

    # --- Energy / RMS ---
    rms = librosa.feature.rms(y=y)[0]
    rms_times = librosa.frames_to_time(np.arange(len(rms)), sr=sr)

    # Weight arc: split into segments and track the build
    n_segments = ENERGY_ARC_SEGMENTS
    seg_len = len(rms) // n_segments
    if seg_len == 0:
        # Audio too short to split into n_segments — treat as a single segment
        n_segments = 1
        seg_len = len(rms)
    weight_arc = []
    for i in range(n_segments):
        seg = rms[i * seg_len : (i + 1) * seg_len]
        if len(seg) == 0:
            seg = rms  # fallback: use the whole array
        weight_arc.append(
            {
                "segment": i + 1,
                "time_range": f"{rms_times[i * seg_len]:.0f}s-{rms_times[min((i + 1) * seg_len, len(rms_times) - 1)]:.0f}s",
                "mean_weight": float(np.mean(seg)),
                "peak_weight": float(np.max(seg)),
            }
        )

    # --- Onset detection (percussive events) ---
    onset_frames = librosa.onset.onset_detect(y=y, sr=sr)
    onset_times = librosa.frames_to_time(onset_frames, sr=sr)

    # --- Harmonic-percussive separation ---
    y_harmonic, y_percussive = librosa.effects.hpss(y)
    perc_energy = float(np.mean(librosa.feature.rms(y=y_percussive)[0]))
    harm_energy = float(np.mean(librosa.feature.rms(y=y_harmonic)[0]))
    perc_ratio = perc_energy / (perc_energy + harm_energy) if (perc_energy + harm_energy) > 0 else 0

    # The only downstream consumer of the full HPSS waveforms is the
    # harm/perc viz plot, which subsamples to ~10k points anyway. Capture
    # those plot-sized arrays now and let the full buffers (each the size
    # of y — up to ~600 MB per buffer on long tracks) go.
    plot_step = max(1, len(y_harmonic) // 10000)
    y_harmonic_plot = y_harmonic[::plot_step].copy()
    y_percussive_plot = y_percussive[::plot_step].copy()
    del y_harmonic, y_percussive

    # --- Zero crossing rate (surface texture) ---
    zcr = librosa.feature.zero_crossing_rate(y)[0]

    # --- Loudness / dynamics ---
    meter = pyln.Meter(sr)
    try:
        integrated_lufs_raw = float(meter.integrated_loudness(y.astype(np.float64)))
    except ValueError:
        integrated_lufs_raw = float("-inf")
    integrated_lufs = (
        None if not np.isfinite(integrated_lufs_raw) else round(integrated_lufs_raw, 2)
    )
    dynamic_range = float(np.max(rms) / np.min(rms[rms > 0])) if np.any(rms > 0) else 0

    onsets_per_second = len(onset_times) / duration
    body = compute_body(
        duration=duration,
        beat_count=len(beat_times),
        pulse=pulse,
        pulse_confidence=tempo_profile.get("pulse_confidence"),
        pulse_ambiguous=bool(tempo_profile.get("pulse_ambiguous")),
        surface_balance=perc_ratio,
        onsets_per_second=onsets_per_second,
    )
    weight = compute_weight(
        pulse=pulse,
        pulse_confidence=tempo_profile.get("pulse_confidence"),
        body=body["body"],
        surface_balance=perc_ratio,
        onsets_per_second=onsets_per_second,
        harmonic_weight=harm_energy,
        percussive_weight=perc_energy,
        dynamic_range_ratio=dynamic_range,
    )

    # --- Novelty-based segmentation ---
    try:
        # Chroma-based novelty for structural boundaries
        bound_frames = librosa.segment.agglomerative(chroma, k=None)
        # Filter: keep boundaries with at least 10 seconds between them
        bound_times_raw = librosa.frames_to_time(bound_frames, sr=sr)
        structural_boundaries = [0.0]
        for bt in bound_times_raw:
            if bt - structural_boundaries[-1] >= SEGMENT_MIN_GAP_SEC:
                structural_boundaries.append(round(float(bt), 1))
        if duration - structural_boundaries[-1] > SEGMENT_MIN_TAIL_SEC:
            structural_boundaries.append(round(duration, 1))

        # Build segments from boundaries
        structural_segments = []
        for i in range(len(structural_boundaries) - 1):
            start_t = structural_boundaries[i]
            end_t = structural_boundaries[i + 1]
            # Find RMS frames within this segment
            seg_mask = (rms_times >= start_t) & (rms_times < end_t)
            seg_rms = rms[seg_mask]
            if len(seg_rms) > 0:
                structural_segments.append(
                    {
                        "segment": i + 1,
                        "start": start_t,
                        "end": end_t,
                        "duration": round(end_t - start_t, 1),
                        "mean_weight": round(float(np.mean(seg_rms)), 6),
                        "peak_weight": round(float(np.max(seg_rms)), 6),
                    }
                )
    except Exception:
        # Fallback: use fixed segments if novelty detection fails
        structural_boundaries = []
        structural_segments = []

    # --- Build perception report ---
    report = {
        "track": track_name,
        "duration_seconds": round(duration, 1),
        **tempo_profile,
        "beat_count": len(beat_times),
        "pulse": round(pulse, 3),  # 1.0 = perfectly regular
        **body,
        **weight,
        "rhythm_description": (
            "very regular/metronomic"
            if pulse > 0.9
            else "steady"
            if pulse > 0.7
            else "organic/fluid"
            if pulse > 0.5
            else "free/rubato"
        ),
        # Preserve the report field for old readers; it has always been a
        # percussive fraction, unlike the signed stream/ARC convention.
        "surface_balance": round(perc_ratio, 3),
        "percussive_fraction": round(perc_ratio, 3),
        "surface_balance_signed": round(2 * perc_ratio - 1, 3)
        if (perc_energy + harm_energy) > 0
        else 0.0,
        "surface_balance_semantics": "percussive_fraction_legacy_v1",
        "harmonic_weight": round(harm_energy, 6),
        "percussive_weight": round(perc_energy, 6),
        "character": (
            "heavily percussive"
            if perc_ratio > 0.6
            else "percussive"
            if perc_ratio > 0.45
            else "balanced"
            if perc_ratio > 0.35
            else "harmonic/vocal dominant"
            if perc_ratio > 0.2
            else "pure harmonic/vocal"
        ),
        "spectral_centroid_mean_hz": round(float(np.mean(centroid)), 1),
        "brightness": (
            "very bright"
            if np.mean(centroid) > 3000
            else "bright"
            if np.mean(centroid) > 2000
            else "warm"
            if np.mean(centroid) > 1200
            else "dark/deep"
        ),
        "integrated_lufs": integrated_lufs,
        "loudness_lufs": integrated_lufs,
        "dynamic_range_ratio": round(dynamic_range, 1),
        "dynamics": (
            "very dynamic"
            if dynamic_range > 50
            else "dynamic"
            if dynamic_range > 20
            else "moderate dynamics"
            if dynamic_range > 5
            else "compressed/steady"
        ),
        "onset_count": len(onset_times),
        "onsets_per_second": round(onsets_per_second, 2),
        "texture_density": (
            "dense/busy"
            if onsets_per_second > 5
            else "moderate surface texture"
            if onsets_per_second > 2
            else "sparse/spacious"
            if onsets_per_second > 0.5
            else "very sparse/ambient"
        ),
        "weight_arc": weight_arc,
        "structural_segments": structural_segments,
        "structural_boundaries": structural_boundaries,
        "mean_zcr": round(float(np.mean(zcr)), 6),
        "dominant_chroma": list(np.array(PITCH_NAMES)[np.argsort(-np.mean(chroma, axis=1))[:3]]),
        "visualizations": [
            f"{track_name}_spectrogram.png",
            f"{track_name}_energy_beats.png",
            f"{track_name}_chroma.png",
            f"{track_name}_brightness.png",
            f"{track_name}_harm_perc.png",
        ],
        # Store intermediate arrays for visualization (not serialized to JSON)
        "_S_dB": S_dB,
        "_centroid": centroid,
        "_chroma": chroma,
        "_rms": rms,
        "_rms_times": rms_times,
        "_beat_times": beat_times,
        "_tempo": tempo,
        "_y_harmonic_plot": y_harmonic_plot,
        "_y_percussive_plot": y_percussive_plot,
        "_duration": duration,
    }

    return report


def _save_visualizations(y: np.ndarray, sr: int, report: dict, out: Path, track_name: str) -> None:
    """Generate and save all visualization plots. No return value."""
    fig_w, fig_h = 16, 4

    # Extract cached intermediates from report (set by compute_track_features)
    S_dB = report.pop("_S_dB", None)
    centroid = report.pop("_centroid", None)
    chroma = report.pop("_chroma", None)
    rms = report.pop("_rms", None)
    rms_times = report.pop("_rms_times", None)
    beat_times = report.pop("_beat_times", None)
    tempo = report.pop("_tempo", report.get("detected_pulse_bpm", 0))
    y_harmonic_plot = report.pop("_y_harmonic_plot", None)
    y_percussive_plot = report.pop("_y_percussive_plot", None)
    duration = report.pop("_duration", report.get("duration_seconds", 0))

    # Recompute if needed (shouldn't happen in normal flow)
    if S_dB is None:
        S = librosa.feature.melspectrogram(y=y, sr=sr, n_mels=128, fmax=8000)
        S_dB = librosa.power_to_db(S, ref=np.max)
    if centroid is None:
        centroid = librosa.feature.spectral_centroid(y=y, sr=sr)[0]
    if chroma is None:
        chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
    if rms is None:
        rms = librosa.feature.rms(y=y)[0]
        rms_times = librosa.frames_to_time(np.arange(len(rms)), sr=sr)
    if beat_times is None:
        _, beats = librosa.beat.beat_track(y=y, sr=sr)
        beat_times = librosa.frames_to_time(beats, sr=sr)
    if y_harmonic_plot is None or y_percussive_plot is None:
        y_h_full, y_p_full = librosa.effects.hpss(y)
        plot_step = max(1, len(y_h_full) // 10000)
        y_harmonic_plot = y_h_full[::plot_step].copy()
        y_percussive_plot = y_p_full[::plot_step].copy()
        del y_h_full, y_p_full

    # 1. Mel spectrogram
    print("  Generating spectrogram...")
    fig, ax = plt.subplots(figsize=(fig_w, fig_h))
    librosa.display.specshow(S_dB, sr=sr, x_axis="time", y_axis="mel", ax=ax, cmap="magma")
    ax.set_title(f"{track_name} — Mel Spectrogram", fontsize=14)
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Frequency (Hz)")
    plt.colorbar(ax.collections[0], ax=ax, format="%+2.0f dB")
    plt.tight_layout()
    plt.savefig(out / f"{track_name}_spectrogram.png", dpi=150)
    plt.close()

    # 2. Energy + beats
    print("  Generating energy + beat plot...")
    fig, ax = plt.subplots(figsize=(fig_w, fig_h))
    ax.plot(rms_times, rms, color="#e74c3c", linewidth=0.8, label="Energy (RMS)")
    for bt in beat_times:
        ax.axvline(x=bt, color="#3498db", alpha=0.15, linewidth=0.5)
    ax.set_title(f"{track_name} — Energy & Beats (tempo: {tempo:.0f} BPM)", fontsize=14)
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Energy")
    ax.legend()
    plt.tight_layout()
    plt.savefig(out / f"{track_name}_energy_beats.png", dpi=150)
    plt.close()

    # 3. Chroma
    print("  Generating chroma plot...")
    fig, ax = plt.subplots(figsize=(fig_w, fig_h))
    librosa.display.specshow(chroma, sr=sr, x_axis="time", y_axis="chroma", ax=ax, cmap="coolwarm")
    ax.set_title(f"{track_name} — Chromagram (harmonic content)", fontsize=14)
    plt.tight_layout()
    plt.savefig(out / f"{track_name}_chroma.png", dpi=150)
    plt.close()

    # 4. Spectral centroid (brightness over time)
    print("  Generating brightness plot...")
    cent_times = librosa.frames_to_time(np.arange(len(centroid)), sr=sr)
    fig, ax = plt.subplots(figsize=(fig_w, fig_h))
    ax.plot(cent_times, centroid, color="#9b59b6", linewidth=0.8)
    ax.fill_between(cent_times, centroid, alpha=0.2, color="#9b59b6")
    ax.set_title(f"{track_name} — Spectral Centroid (brightness)", fontsize=14)
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Hz")
    plt.tight_layout()
    plt.savefig(out / f"{track_name}_brightness.png", dpi=150)
    plt.close()

    # 5. Percussive vs harmonic waveform comparison
    print("  Generating harmonic/percussive plot...")
    fig, axes = plt.subplots(2, 1, figsize=(fig_w, fig_h * 1.5), sharex=True)
    t = np.linspace(0, duration, len(y_harmonic_plot))
    axes[0].plot(t, y_harmonic_plot, color="#2ecc71", linewidth=0.3)
    axes[0].set_title("Harmonic (voices, strings, sustained tones)")
    axes[0].set_ylabel("Amplitude")
    axes[1].plot(t, y_percussive_plot, color="#e67e22", linewidth=0.3)
    axes[1].set_title("Percussive (drums, impacts, transients)")
    axes[1].set_ylabel("Amplitude")
    axes[1].set_xlabel("Time (s)")
    plt.suptitle(f"{track_name} — Harmonic vs Percussive", fontsize=14, y=1.01)
    plt.tight_layout()
    plt.savefig(out / f"{track_name}_harm_perc.png", dpi=150)
    plt.close()


def analyze_track(
    audio_path: str, output_dir: str, track_name: str, audio: AudioContext | None = None
) -> dict:
    """Full audio analysis of a single track."""
    out = Path(output_dir)

    print(f"Loading {audio_path}...")
    ctx = audio or load_audio_context(audio_path)
    y, sr, duration = ctx.y, ctx.sr, ctx.duration
    print(f"  Duration: {duration:.1f}s, Sample rate: {sr}")

    if duration <= 0:
        raise ValueError("Audio too short to analyze")

    print("  Beat tracking...")
    print("  Spectral analysis...")
    print("  Chroma analysis...")
    print("  Energy analysis...")
    print("  Onset detection...")
    print("  Harmonic-percussive separation...")

    report = compute_track_features(y, sr, track_name)
    report["source"] = analyzed_source(ctx)

    # Null signal guard: skip all I/O — no files written, no visualizations.
    if report.get("null_signal"):
        return report

    out.mkdir(parents=True, exist_ok=True)
    _save_visualizations(y, sr, report, out, track_name)

    report_path = out / f"{track_name}_report.json"
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)
    print(f"  Report saved: {report_path}")

    return report
