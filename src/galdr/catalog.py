#!/usr/bin/env python3
"""Catalog state — cross-track accumulated statistics.

The stateful listener needs memory. This module maintains a catalog index
that tracks running statistics across all analyzed tracks, so each new
analysis can compute relative metrics.

The catalog index is stored as catalog_state.json. Default location is
~/.galdr/ (XDG-style), overridable via catalog_dir parameter.
"""

import json
import os
from pathlib import Path
from collections import OrderedDict

import numpy as np

from .constants import ACTIVE_FRAME_SILENCE_PCT_THRESHOLD
from .metric_vocabulary import display_name


def _default_catalog_dir():
    """Return the default catalog directory (~/.galdr/)."""
    return Path(os.environ.get("GALDR_CATALOG_DIR", Path.home() / ".galdr"))


class CatalogState:
    """Persistent catalog state for cross-track analysis."""

    def __init__(self, analysis_dir="analysis", catalog_dir=None):
        self.analysis_dir = Path(analysis_dir)
        if catalog_dir is not None:
            self.catalog_dir = Path(catalog_dir)
        else:
            self.catalog_dir = _default_catalog_dir()
        self.state_path = self.catalog_dir / "catalog_state.json"
        self.tracks = OrderedDict()  # track_name -> summary metrics
        self.stats = {}  # metric_name -> {mean, std, min, max, values}

    def load(self):
        """Load existing catalog state from disk.

        Checks both the catalog_dir location and the legacy
        analysis_dir/catalog_state.json location for backward compat.
        """
        loaded = False

        if self.state_path.exists():
            with open(self.state_path) as f:
                data = json.load(f)
            self.tracks = OrderedDict(data.get("tracks", {}))
            self._migrate_keys()
            self._recompute_stats()
            print(f"Catalog loaded: {len(self.tracks)} tracks")
            loaded = True

        if not loaded:
            # Check legacy location
            legacy_path = self.analysis_dir / "catalog_state.json"
            if legacy_path.exists():
                with open(legacy_path) as f:
                    data = json.load(f)
                self.tracks = OrderedDict(data.get("tracks", {}))
                self._migrate_keys()
                self._recompute_stats()
                print(f"Catalog loaded from legacy location: {len(self.tracks)} tracks")
                print(f"  Will save to {self.state_path} on next save")
                loaded = True

        if not loaded:
            print("No existing catalog state -- starting fresh")

    def _migrate_keys(self):
        """Migrate old metric names to new names in loaded track data."""
        for t in self.tracks.values():
            # moment_count -> pattern_break_count (legacy)
            if "pattern_break_count" not in t and "moment_count" in t:
                t["pattern_break_count"] = t.pop("moment_count")
            elif "moment_count" in t:
                del t["moment_count"]
            # Remove old harmony fields no longer produced
            for old_key in [
                "mean_consonance",
                "mean_temperament_alignment",
                "mean_consonance_series",
                "mean_tension",
            ]:
                t.pop(old_key, None)
            # Remove chord-related fields (no longer produced)
            for old_key in ["top_chords", "primary_tonal_center", "mean_harmonic_rhythm"]:
                t.pop(old_key, None)

    def save(self):
        """Save catalog state to disk."""
        self.catalog_dir.mkdir(parents=True, exist_ok=True)
        data = {
            "tracks": dict(self.tracks),
            "stats": {
                k: {kk: vv for kk, vv in v.items() if kk != "values"} for k, v in self.stats.items()
            },
            "track_count": len(self.tracks),
        }
        with open(self.state_path, "w") as f:
            json.dump(data, f, indent=2)
        print(f"Catalog saved: {len(self.tracks)} tracks")

    def index_track(
        self, track_name, perception=None, harmony=None, melody=None, overtone=None, report=None
    ):
        """Add or update a track's metrics in the catalog."""
        metrics = {"track": track_name}

        if perception:
            s = perception.get("summary", perception)
            # mean_surprise was renamed to mean_pattern in the disruption refactor
            val = s.get("mean_pattern")
            pattern = val if val is not None else s.get("mean_surprise")

            # Use active-frame stats for catalog ranking when silence is significant.
            # This prevents tracks with long silences (Helvegen, Feldman) from ranking
            # artificially low on attention vs. tracks with no silence.
            silence_pct = s.get("silence_pct", 0.0) or 0.0
            if silence_pct >= ACTIVE_FRAME_SILENCE_PCT_THRESHOLD:
                catalog_attention = s.get("mean_attention_active", s.get("mean_attention"))
                catalog_pattern = s.get("mean_pattern_active", pattern)
            else:
                catalog_attention = s.get("mean_attention")
                catalog_pattern = pattern

            metrics.update(
                {
                    "mean_attention": catalog_attention,
                    "mean_pattern": catalog_pattern,
                    "total_silence_sec": s.get("total_silence_sec"),
                    "silence_pct": silence_pct,
                    "active_duration_sec": s.get("active_duration_sec"),
                    "pattern_break_count": s.get("pattern_break_count"),
                    "pressure_building_pct": s.get("pressure_building_pct"),
                    "pressure_releasing_pct": s.get("pressure_releasing_pct"),
                    "pressure_sustaining_pct": s.get("pressure_sustaining_pct"),
                    "pressure_summary_semantics": s.get("pressure_summary_semantics"),
                }
            )

        if harmony:
            metrics.update(
                {
                    "mean_pitch_grid": harmony.get("mean_pitch_grid"),
                    "mean_interval_coherence": harmony.get("mean_interval_coherence"),
                    "mean_harmonic_pull": harmony.get("mean_harmonic_pull"),
                    "mean_chroma_motion": harmony.get("mean_chroma_motion"),
                    "chroma_motion_semantics": harmony.get("chroma_motion_semantics"),
                    "mean_tonal_anchor": harmony.get("mean_tonal_anchor"),
                    "mean_major_minor": harmony.get("mean_major_minor"),
                    "detected_key": harmony.get("detected_key"),
                    "detected_mode": harmony.get("detected_mode"),
                    "key_confidence": harmony.get("key_confidence"),
                }
            )

        if melody:
            metrics.update(
                {
                    "overall_range_semitones": melody.get("overall_range_semitones"),
                    "overall_center_note": melody.get("overall_center_note"),
                    "mean_foreground_line": melody.get("mean_foreground_line"),
                    "contour_ascending_pct": melody.get("contour_ascending_pct"),
                    "contour_descending_pct": melody.get("contour_descending_pct"),
                    "mean_direction": melody.get("mean_direction"),
                }
            )

        if overtone:
            metrics.update(
                {
                    "mean_overtone_fit": overtone.get("mean_overtone_fit"),
                    "mean_overtone_density": overtone.get("mean_overtone_density"),
                    "mean_inharmonicity": overtone.get("mean_inharmonicity"),
                }
            )

        if report:
            metrics.update(
                {
                    "duration_seconds": report.get("duration_seconds"),
                    "detected_pulse_bpm": report.get("detected_pulse_bpm"),
                    "felt_pulse_bpm": report.get("felt_pulse_bpm"),
                    "pulse": report.get("pulse"),
                    "body": report.get("body"),
                    "weight": report.get("weight"),
                    "surface_balance": report.get("surface_balance"),
                    "percussive_fraction": report.get("percussive_fraction"),
                    "surface_balance_signed": report.get("surface_balance_signed"),
                    "surface_balance_semantics": report.get("surface_balance_semantics"),
                    "spectral_centroid_mean_hz": report.get("spectral_centroid_mean_hz"),
                }
            )

        self.tracks[track_name] = metrics
        self._recompute_stats()

    def _recompute_stats(self):
        """Recompute aggregate statistics across all tracks."""
        numeric_keys = set()
        for t in self.tracks.values():
            for k, v in t.items():
                if isinstance(v, (int, float)) and v is not None:
                    numeric_keys.add(k)

        self.stats = {}
        for key in sorted(numeric_keys):
            values = [
                t[key]
                for t in self.tracks.values()
                if key in t
                and t[key] is not None
                and isinstance(t[key], (int, float))
                and (
                    key != "mean_chroma_motion"
                    or t.get("chroma_motion_semantics") == "absolute_cosine_distance_v1"
                )
                and (
                    not key.startswith("pressure_")
                    or not key.endswith("_pct")
                    or t.get("pressure_summary_semantics") == "stream_labels_active_v1"
                )
            ]
            if len(values) < 2:
                continue
            arr = np.array(values)
            digits = 8 if key == "mean_chroma_motion" else 4
            self.stats[key] = {
                "mean": round(float(np.mean(arr)), digits),
                "std": round(float(np.std(arr)), digits),
                "min": round(float(np.min(arr)), digits),
                "max": round(float(np.max(arr)), digits),
                "median": round(float(np.median(arr)), digits),
                "count": len(values),
                "values": values,  # kept in memory, not saved
            }

    def rank(self, metric, value):
        """Get the rank and relative position of a value within the catalog."""
        if metric not in self.stats:
            return None

        s = self.stats[metric]
        values = sorted(s["values"])
        rank = sum(1 for v in values if v < value) + 1
        n = len(values)

        z_score = (value - s["mean"]) / s["std"] if s["std"] > 0 else 0.0

        return {
            "value": round(value, 6 if metric == "mean_chroma_motion" else 4),
            "rank": rank,
            "of": n,
            "percentile": round((rank - 1) / max(1, n - 1) * 100, 1),
            "z_score": round(z_score, 2),
            "catalog_mean": s["mean"],
            "catalog_std": s["std"],
            "catalog_min": s["min"],
            "catalog_max": s["max"],
        }

    def extremes(self, metric, n=3):
        """Get the n highest and lowest tracks for a metric."""
        entries = [
            (name, t[metric])
            for name, t in self.tracks.items()
            if metric in t
            and t[metric] is not None
            and (
                metric != "mean_chroma_motion"
                or t.get("chroma_motion_semantics") == "absolute_cosine_distance_v1"
            )
            and (
                not metric.startswith("pressure_")
                or not metric.endswith("_pct")
                or t.get("pressure_summary_semantics") == "stream_labels_active_v1"
            )
        ]
        if not entries:
            return {"lowest": [], "highest": []}

        sorted_asc = sorted(entries, key=lambda x: x[1])
        digits = 6 if metric == "mean_chroma_motion" else 4
        return {
            "lowest": [(name, round(val, digits)) for name, val in sorted_asc[:n]],
            "highest": [(name, round(val, digits)) for name, val in sorted_asc[-n:][::-1]],
        }

    def summary_card(self, track_name):
        """Generate a summary card showing where a track sits in the catalog."""
        if track_name not in self.tracks:
            return f"Track '{track_name}' not in catalog"

        t = self.tracks[track_name]
        lines = [f"=== {track_name} -- Catalog Position ===\n"]

        key_metrics = [
            (
                "mean_pattern",
                display_name("pattern"),
                "higher = the structure keeps its pattern intact",
            ),
            (
                "mean_attention",
                display_name("attention"),
                "higher = attention is carried more strongly",
            ),
            ("silence_pct", "Silence %", "fraction of track that is truly empty"),
            ("active_duration_sec", "Active Duration", "seconds of non-silent audio"),
            (
                "pressure_building_pct",
                "Pressure Building",
                "fraction of track moving into more pressure",
            ),
            (
                "pressure_releasing_pct",
                "Pressure Releasing",
                "fraction of track letting pressure go",
            ),
            (
                "pressure_sustaining_pct",
                "Pressure Sustaining",
                "fraction of track holding pressure steady",
            ),
            (
                "pattern_break_count",
                "Structural Breaks",
                "count of silence, attention shifts, and pattern ruptures",
            ),
            ("pulse", display_name("pulse"), "higher = steadier measured pulse"),
            ("body", display_name("body"), "higher = stronger motor entrainment"),
            (
                "weight",
                display_name("weight"),
                "higher = stronger hold from weight, drag, or suspended sway",
            ),
            (
                "mean_harmonic_pull",
                display_name("harmonic_pull"),
                "higher = more harmonic pull, motion, or refusal to settle",
            ),
            (
                "mean_chroma_motion",
                display_name("chroma_motion"),
                "higher = faster shifts in harmonic color",
            ),
        ]

        # The legacy fraction can be zero for either harmonic-only audio or
        # silence. It does not establish a signed balance without energy.
        surface_label = display_name("surface_balance")
        signed = t.get("surface_balance_signed")
        if signed is not None:
            lines.append(
                f"  {surface_label}: {signed:.3f} -- negative harmonic, positive percussive"
            )
        elif t.get("surface_balance") is not None:
            harmonic = t.get("harmonic_weight")
            percussive = t.get("percussive_weight")
            if (
                harmonic is not None
                and percussive is not None
                and np.isfinite(harmonic)
                and np.isfinite(percussive)
                and harmonic >= 0
                and percussive >= 0
                and harmonic + percussive > 0
            ):
                signed = (percussive - harmonic) / (harmonic + percussive)
                lines.append(
                    f"  {surface_label}: {signed:.3f} (from positive-energy legacy weights)"
                )
            else:
                fraction = t["surface_balance"]
                lines.append(
                    f"  {surface_label}: unavailable "
                    f"(legacy percussive fraction: {fraction:.3f}; energy not established)"
                )

        for metric, label, desc in key_metrics:
            if (
                metric == "mean_chroma_motion"
                and t.get("chroma_motion_semantics") != "absolute_cosine_distance_v1"
            ):
                if t.get(metric) is not None:
                    lines.append(
                        f"  {label}: {t[metric]:.3f} (legacy relative; not comparable to current absolute scale)"
                    )
                continue
            if metric in t and t[metric] is not None:
                display_value = (
                    f"{t[metric]:.6f}" if metric == "mean_chroma_motion" else f"{t[metric]:.3f}"
                )
                if (
                    metric.startswith("pressure_")
                    and metric.endswith("_pct")
                    and t.get("pressure_summary_semantics") != "stream_labels_active_v1"
                ):
                    lines.append(
                        f"  {label}: {t[metric]:.3f} (legacy threshold share; not comparable to active state shares)"
                    )
                    continue
                r = self.rank(metric, t[metric])
                if r:
                    lines.append(
                        f"  {label}: {display_value} "
                        f"(rank {r['rank']}/{r['of']}, z={r['z_score']:+.1f}) -- {desc}"
                    )
                else:
                    lines.append(f"  {label}: {display_value} -- {desc}")

        return "\n".join(lines)

    def rebuild_from_files(self):
        """Rebuild catalog state by scanning all analysis directories."""
        print(f"Rebuilding catalog from {self.analysis_dir}...")
        count = 0

        for track_dir in sorted(self.analysis_dir.iterdir()):
            if not track_dir.is_dir():
                continue

            track_name = track_dir.name
            perception = harmony = melody = overtone = report = None

            for pattern, target in [
                (f"{track_name}_perception.json", "perception"),
                (f"{track_name}_harmony.json", "harmony"),
                (f"{track_name}_melody.json", "melody"),
                (f"{track_name}_overtone.json", "overtone"),
                (f"{track_name}_report.json", "report"),
            ]:
                path = track_dir / pattern
                if path.exists():
                    with open(path) as f:
                        data = json.load(f)
                    if target == "perception":
                        perception = data
                    elif target == "harmony":
                        harmony = data
                    elif target == "melody":
                        melody = data
                    elif target == "overtone":
                        overtone = data
                    elif target == "report":
                        report = data

            if any([perception, harmony, melody, overtone, report]):
                self.index_track(track_name, perception, harmony, melody, overtone, report)
                count += 1

        print(f"  Indexed {count} tracks")
        self.save()
        return count
