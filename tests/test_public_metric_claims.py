"""Public metric wording contracts against the emitted prompt and source scales."""

from pathlib import Path
from zipfile import ZipFile

import numpy as np

from galdr.assemble import _build_metrics
from galdr.constants import ATTENTION_WINDOW_SEC, PRESSURE_SMOOTH_SEC
from galdr.harmony import compute_consonance, compute_tension
from galdr.metric_vocabulary import glossary_lines
from galdr.overtone import match_harmonics


ROOT = Path(__file__).resolve().parents[1]


def test_documented_windows_and_field_paths():
    model = (ROOT / "docs/PERCEPTION-MODEL.md").read_text()
    reference = (ROOT / "galdr-skill/galdr/references/metrics.md").read_text()
    assert ATTENTION_WINDOW_SEC == 4.0
    assert PRESSURE_SMOOTH_SEC == 8.0
    for doc in (model, reference):
        assert "4-second window" in doc
        assert "8 seconds" in doc
        assert "8-second window" not in doc
        assert "20 seconds" not in doc
        assert "`silence_reentries`" in doc
    assert "`time` and `type`" in reference
    assert "`phrase_lifts`, `phrase_drops`" in model


def test_pitch_class_concentration_not_tuning_score():
    scores = []
    for active in ((0,), (0, 4, 7), tuple(range(12))):
        chroma = np.zeros((12, 20))
        chroma[list(active)] = 1
        scores.append(float(compute_consonance(chroma, 22050)[1].mean()))
    assert scores[0] > scores[1] > scores[2]
    glossary = "\n".join(glossary_lines(["pitch_grid"]))
    assert "not intonation or temperament accuracy" in glossary
    assert "microtonality" in glossary


def test_overtone_coverage_is_not_purity():
    fundamental = 220.0
    pure = match_harmonics(fundamental, np.array([fundamental]), np.array([1.0]))[1]
    detuned = np.array([fundamental * n * 2 ** (20 / 1200) for n in range(1, 17)])
    rich = match_harmonics(fundamental, detuned, np.ones(16))[1]
    assert pure < rich
    glossary = "\n".join(glossary_lines(["overtone_fit", "overtone_density"]))
    assert "not purity" in glossary
    assert "magnitudes do not weight" in glossary


def test_harmonic_pull_is_track_relative_and_prompt_says_so():
    chroma = np.zeros((12, 64))
    chroma[0, :32] = 1
    chroma[4, 32:] = 1
    _, pull, _ = compute_tension(chroma, 22050)
    assert pull.max() == 1.0
    glossary = "\n".join(glossary_lines(["harmonic_pull"]))
    assert "track-max-normalized" in glossary
    assert "cannot rank absolute motion" in glossary
    prompt = _build_metrics({"harmony": {"mean_harmonic_pull": 0.42}})
    assert "track-relative tonnetz motion" in prompt
    assert "not absolute dissonance" in prompt
    assert "not intonation or temperament accuracy" in prompt
    assert "not purity" in prompt


def test_skill_archive_matches_source_bytes():
    root = ROOT / "galdr-skill" / "galdr"
    expected = {
        "galdr/" + path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }
    with ZipFile(ROOT / "galdr-skill" / "galdr.skill") as archive:
        actual = {name: archive.read(name) for name in archive.namelist() if not name.endswith("/")}
    assert actual == expected


def test_bundled_and_generated_claims_keep_evidence_separate_from_experience():
    model = (ROOT / "docs/PERCEPTION-MODEL.md").read_text()
    reference = (ROOT / "galdr-skill/galdr/references/metrics.md").read_text()
    readme = (ROOT / "README.md").read_text()
    attention = "\n".join(glossary_lines(["attention"]))
    tonal_anchor = "\n".join(glossary_lines(["tonal_anchor"]))

    assert "relative to the file’s maximum RMS" in model
    assert "true silence" not in model
    assert "a listener may hear" in model
    assert "not measured resonance" in model
    assert "not observed engagement" in attention
    assert "sparse or irregular beat evidence" in attention

    pattern_band = reference.split("## Pattern (`pattern`)", 1)[1].split("## Attention", 1)[0]
    assert "no genre or listener-state classification" in pattern_band
    assert "Listener rarely disrupted" not in pattern_band
    foreground = reference.split("## Foreground line", 1)[1].split("## Silences", 1)[0]
    assert "pYIN voiced probabilities" in foreground
    assert "source identity remains unknown" in foreground
    assert "Clear vocal lead" not in foreground
    contour = reference.split("## Melody Contour", 1)[1].split("## Metric Evidence", 1)[0]
    assert "does not confirm it" in contour

    assert "root pitch class’s share" in tonal_anchor
    assert "Neither measures key persistence or felt home" in tonal_anchor
    assert "does not compare root identity across windows" in reference
    assert "not key-center persistence or felt home" in model
    assert "neither side identifies an instrument or voice" in model
    assert "contour does not identify a singer or lead source" in reference
    inharmonicity = reference.split("## Inharmonicity", 1)[1].split("## Foreground line", 1)[0]
    assert "mean absolute cent offset" in inharmonicity
    assert "unmatched peaks do not enter this mean" in inharmonicity
    assert "not a measure of perceived roughness" in inharmonicity
    assert "half-second hops by default" in readme
