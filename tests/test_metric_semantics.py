"""Compatibility and numerical regressions for the v0.7.2 metric correction."""

import json

import numpy as np
import pytest

from galdr.harmony import compute_chroma_motion
from galdr.cli import _surface_balance_display
from galdr.catalog import CatalogState
from galdr.perceive import _pressure_state_percentages


def _motion(chroma):
    return compute_chroma_motion(
        chroma, sr=100, hop_length=10, smooth_frames=1, window_sec=0.1, hop_sec=0.1
    )[1]


def test_chroma_motion_absolute_scale_and_silence():
    static = np.tile(np.eye(12)[0, :, None], (1, 40))
    assert np.max(_motion(static)) == pytest.approx(0, abs=2e-15)
    tiny = static.copy()
    tiny[1, 20:] = 1e-5
    switch = static.copy()
    switch[:, 20:] = np.eye(12)[1, :, None]
    assert 0 < np.max(_motion(tiny)) < 1e-8
    assert np.max(_motion(switch)) > 0.5
    assert np.max(_motion(tiny)) < np.max(_motion(switch))
    assert np.max(_motion(np.zeros_like(static))) == 0
    onset = np.zeros_like(static)
    onset[0, 20:] = 1
    assert np.max(_motion(onset)) == 0


def test_chroma_motion_amplitude_and_long_drone():
    static = np.tile(np.eye(12)[0, :, None], (1, 200))
    ramp = static * np.linspace(0.1, 1, 200)
    assert np.max(_motion(ramp)) == pytest.approx(0, abs=2e-15)
    assert np.max(_motion(static)) == pytest.approx(0, abs=2e-15)
    assert np.max(_motion(static * 0.25)) == pytest.approx(0, abs=2e-15)
    assert np.max(_motion(static * 2)) == pytest.approx(0, abs=2e-15)


def test_pressure_percentages_count_labels_and_exclude_silence_unknown():
    frames = [
        {"pressure_state": "sustaining", "pressure": 0.213},
        {"pressure_state": "building", "pressure": 0.405},
        {"pressure_state": "building", "pressure": 0.798},
        {"pressure_state": "releasing", "pressure": -0.8},
        {"pressure_state": "silence", "pressure": 0.9},
        {"pressure_state": "unknown", "pressure": 0.9},
        {"pressure_state": "sustaining", "pressure": 0.0, "silence": True},
    ]
    assert _pressure_state_percentages(frames) == {
        "pressure_building_pct": 50.0,
        "pressure_releasing_pct": 25.0,
        "pressure_sustaining_pct": 25.0,
    }
    assert _pressure_state_percentages(frames[4:]) == {
        "pressure_building_pct": 0.0,
        "pressure_releasing_pct": 0.0,
        "pressure_sustaining_pct": 0.0,
    }


def test_pressure_percentages_old_unlabeled_frames():
    frames = [
        {"pressure": 0.4},
        {"pressure": 0.1},
        {"pressure": -0.4},
        {"pressure": 1, "loudness_silence": True},
    ]
    assert _pressure_state_percentages(frames) == {
        "pressure_building_pct": 33.3,
        "pressure_releasing_pct": 33.3,
        "pressure_sustaining_pct": 33.3,
    }


def test_pressure_unlabeled_threshold_boundaries():
    frames = [
        {"pressure": 0.3},
        {"pressure": 0.30001},
        {"pressure": -0.3},
        {"pressure": -0.30001},
        {"pressure": float("nan")},
    ]
    assert _pressure_state_percentages(frames) == {
        "pressure_building_pct": 25.0,
        "pressure_releasing_pct": 25.0,
        "pressure_sustaining_pct": 50.0,
    }


def test_catalog_surface_and_chroma_version_compatibility(tmp_path):
    state = CatalogState(catalog_dir=tmp_path)
    state.tracks["legacy"] = {
        "track": "legacy",
        "surface_balance": 0.004,
        "mean_chroma_motion": 1.0,
        "pressure_building_pct": 100.0,
    }
    state.index_track(
        "new",
        perception={
            "summary": {
                "pressure_building_pct": 83.3,
                "pressure_summary_semantics": "stream_labels_active_v1",
            }
        },
        report={
            "surface_balance": 0.004,
            "percussive_fraction": 0.004,
            "surface_balance_signed": -0.992,
        },
        harmony={
            "mean_chroma_motion": 0.001,
            "chroma_motion_semantics": "absolute_cosine_distance_v1",
        },
    )
    assert state.tracks["legacy"]["surface_balance"] == 0.004
    assert state.tracks["new"]["surface_balance_signed"] == -0.992
    assert state.tracks["new"]["chroma_motion_semantics"] == "absolute_cosine_distance_v1"
    assert "mean_chroma_motion" not in state.stats  # old relative scale cannot mix with new
    assert "pressure_building_pct" not in state.stats
    assert "legacy threshold share" in state.summary_card("legacy")
    assert "legacy relative" in state.summary_card("legacy")
    assert "legacy percussive fraction: 0.004" in state.summary_card("legacy")
    assert "-0.992" not in state.summary_card("legacy")
    assert "Surface balance: -0.992" in state.summary_card("new")
    state.save()
    loaded = CatalogState(catalog_dir=tmp_path)
    loaded.load()
    assert loaded.tracks["legacy"]["surface_balance"] == 0.004
    assert "surface_balance_signed" not in loaded.tracks["legacy"]


def test_catalog_absolute_chroma_precision_and_rank(tmp_path):
    state = CatalogState(catalog_dir=tmp_path)
    for name, value in (("drone", 0.000014), ("switch", 0.000175)):
        state.index_track(
            name,
            harmony={
                "mean_chroma_motion": value,
                "chroma_motion_semantics": "absolute_cosine_distance_v1",
            },
        )
    assert state.stats["mean_chroma_motion"]["std"] > 0
    assert state.rank("mean_chroma_motion", 0.000175)["rank"] == 2
    assert "0.000175" in state.summary_card("switch")
    assert state.extremes("mean_chroma_motion", n=1)["highest"] == [("switch", 0.000175)]


def test_legacy_catalog_surface_requires_energy_evidence(tmp_path):
    state = CatalogState(catalog_dir=tmp_path)
    state.tracks["silent"] = {
        "surface_balance": 0.0,
        "silence_pct": 100.0,
        "active_duration_sec": 0.0,
    }
    state.tracks["ambiguous"] = {"surface_balance": 0.0}
    state.tracks["harmonic"] = {
        "surface_balance": 0.2,
        "harmonic_weight": 0.8,
        "percussive_weight": 0.2,
    }
    silent = state.summary_card("silent")
    ambiguous = state.summary_card("ambiguous")
    harmonic = state.summary_card("harmonic")
    assert "legacy percussive fraction: 0.000" in silent
    assert "unavailable" in silent
    assert "-1.000" not in silent
    assert "legacy percussive fraction: 0.000" in ambiguous
    assert "unavailable" in ambiguous
    assert "-1.000" not in ambiguous
    assert "Surface balance: -0.600" in harmonic
    assert "positive-energy legacy weights" in harmonic


def test_float32_non_one_hot_chroma_roundoff_and_real_motion():
    direction = np.linspace(0.3, 1.4, 12, dtype=np.float32)
    static = np.repeat(direction[:, None], 80, axis=1)
    ramp = direction[:, None] * np.linspace(0.2, 1.0, 80, dtype=np.float32)
    assert np.max(_motion(static)) == 0
    assert np.max(_motion(ramp)) == 0
    moving = static.copy()
    moving[2, 40:] += np.float32(0.02)
    assert np.max(_motion(moving)) > 0


def test_cli_surface_balance_legacy_fallback():
    assert _surface_balance_display(
        {"surface_balance": 0.0, "harmonic_weight": 0.0, "percussive_weight": 0.0}
    ).startswith("unavailable (legacy percussive fraction: 0.000")
    assert _surface_balance_display({"surface_balance": 0.0}).startswith(
        "unavailable (legacy percussive fraction: 0.000"
    )
    assert _surface_balance_display(
        {"surface_balance": 0.2, "harmonic_weight": 0.8, "percussive_weight": 0.2}
    ).startswith("-0.600 (from legacy weights)")
    assert (
        _surface_balance_display({"surface_balance": 0.0, "surface_balance_signed": 0.0}) == "0.0"
    )
