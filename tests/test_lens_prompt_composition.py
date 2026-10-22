from galdr.assemble import assemble_prompt


def minimal_analysis():
    return {
        "report": {
            "duration_seconds": 180.0,
            "detected_pulse_bpm": 92.0,
            "felt_pulse_bpm": 92.0,
        },
        "perception": {
            "summary": {"mean_attention": 0.8, "mean_pattern": 0.85},
            "stream": [
                {
                    "t": 0.0,
                    "attention": 0.8,
                    "pattern": 0.85,
                    "pressure": 0.5,
                    "body": 0.6,
                }
            ],
        },
    }


def test_meaning_is_a_standalone_prompt_contract():
    prompt = assemble_prompt(minimal_analysis(), lens="meaning")
    assert "# Meaning lens" in prompt
    assert "# ARC Prompt Family Base" not in prompt
    assert "post-listen reading" in prompt
    assert "one governing claim" in prompt
    assert "do not infer a lyrical argument" in prompt
    assert "## Galdr Analysis" in prompt


def test_structure_is_a_standalone_prompt_contract():
    prompt = assemble_prompt(minimal_analysis(), lens="structure")
    assert "# Structure lens" in prompt
    assert "# ARC Prompt Family Base" not in prompt
    assert "approximate time span" in prompt
    assert "text-free vocal windows constrain presence only" in prompt
    assert "## Galdr Analysis" in prompt


def test_read_along_lenses_still_use_the_family_base():
    for lens in ("default", "sound", "dance", "classical", "ritual"):
        prompt = assemble_prompt(minimal_analysis(), lens=lens)
        assert "# ARC Prompt Family Base" in prompt


def test_broad_lenses_are_audio_grounded():
    for lens in ("default", "sound", "structure", "meaning"):
        prompt = assemble_prompt(minimal_analysis(), lens=lens)
        assert "audio" in prompt.lower()
        assert "## Galdr Analysis" in prompt


def test_read_along_lenses_require_a_final_specificity_pass():
    for lens in ("default", "sound"):
        prompt = assemble_prompt(minimal_analysis(), lens=lens)
        assert "Search the draft for generic ensemble-stability constructions" in prompt
        assert "delete the sentence instead of merely swapping synonyms" in prompt


def test_read_along_lenses_vary_response_shape_without_a_quota():
    for lens in ("default", "sound"):
        prompt = assemble_prompt(minimal_analysis(), lens=lens)
        assert "One observation may need one plain sentence" in prompt
        assert "A real unfolding may earn three or more" in prompt
        assert "not a sequence or quota" in prompt
        assert "Do not make neighboring paragraphs run the same rhetorical program" in prompt
        assert "synonym replacement alone is not variety" in prompt


def test_default_lens_uses_vocal_sound_without_lyric_pipeline():
    prompt = assemble_prompt(minimal_analysis(), lens="default")
    assert "vocal turns" in prompt
    assert "Vocal / Music Relationship" in prompt
    assert "Do not infer exact words" in prompt


def test_meaning_limits_semantic_claims_to_audio_and_supplied_context():
    prompt = assemble_prompt(minimal_analysis(), lens="meaning")
    assert "Manually supplied, sourced context may sharpen the claim" in prompt
    assert "do not let it replace the recording" in prompt
    assert "do not infer a lyrical argument" in prompt


def test_sound_sync_is_standalone_timed_audio_only_contract():
    prompt = assemble_prompt(minimal_analysis(), lens="sound-sync")

    assert "# Sound Sync Lens" in prompt
    assert "# ARC Prompt Family Base" not in prompt
    assert "text-free vocal timing packet" in prompt
    assert "Do not quote, paraphrase, summarize, or interpret words" in prompt
    assert "No lyric quotations or semantic references" in prompt
    assert '"lens": "sound-sync"' in prompt
    assert '"musicalAnchorMs"' in prompt
    assert '"targetStartMs"' in prompt
    assert "Cue count and spoken density are outcomes of the music, not targets" in prompt
    assert "genre history, genre labels" in prompt
    assert "Adjacent target starts must leave obvious room" in prompt
    assert "For any gap around 20 seconds or longer" in prompt
    assert "A gap around 40 seconds or longer requires an explicit review decision" in prompt
    assert "Do not let minute-scale gaps happen accidentally" in prompt
    assert "This is a continuity audit, not a density quota" in prompt
    assert "Treat dramatic transition language as an evidence claim" in prompt
    assert "both an abrupt audible boundary and a large local contrast" in prompt
    assert "before state, the boundary, the after state" in prompt
    assert "general swell or thicker texture does not prove drums" in prompt
    assert "This is a proof threshold, not a ban" in prompt
    assert "Do not flatten a genuine rupture" in prompt
    assert "hearing-stream timestamps as observation samples" in prompt
    assert "useful neighborhoods to inspect" in prompt
    assert "focused local-window ear pass" in prompt
    assert "where the change becomes clearly audible" in prompt
    assert "Do not wrap it in Markdown fences" in prompt
    assert "Does this sentence help the listener hear the active moment" in prompt
    assert "requires an explicit review decision, not an automatic cue" in prompt


def test_vocal_timing_packet_exposes_geometry_without_lyric_text():
    packet = {
        "schema": "galdr.vocal_timing.v1",
        "durationSec": 180.0,
        "source": "same-recording-captions",
        "audioSha256": "a" * 64,
        "windows": [
            {
                "start": 45.16,
                "end": 51.16,
                "endKind": "observed",
                "confidence": "same-recording-caption",
            },
            {"start": 70.68, "end": None, "endKind": "unknown"},
        ],
    }

    prompt = assemble_prompt(minimal_analysis(), lens="sound-sync", vocal_timing_packet=packet)

    assert "## Vocal activity windows (lyric text withheld)" in prompt
    assert "0:45.160–0:51.160" in prompt
    assert "1:10.680–?" in prompt
    assert "candidate vocal-free spans" in prompt
    assert "same-recording-caption" in prompt


def test_vocal_timing_packet_rejects_text_fields():
    packet = {
        "schema": "galdr.vocal_timing.v1",
        "durationSec": 180.0,
        "windows": [
            {
                "start": 45.16,
                "end": 51.16,
                "endKind": "observed",
                "text": "words must not cross this boundary",
            }
        ],
    }

    try:
        assemble_prompt(minimal_analysis(), vocal_timing_packet=packet)
    except ValueError as exc:
        assert "unsupported fields: text" in str(exc)
    else:
        raise AssertionError("vocal timing packets must reject lyric text")


def test_classical_suppresses_unearned_groove_language():
    prompt = assemble_prompt(minimal_analysis(), lens="classical")

    assert "Prefer phrase, register, voicing, articulation" in prompt
    assert "repeated figuration is not automatically a groove" in prompt
    assert "why memory changes how that recurrence is heard" in prompt
    assert "Perceptual salience guide" not in prompt
    assert "### Arc structure" not in prompt
    assert "### Metric glossary" not in prompt
    assert "### How to read galdr" not in prompt


def test_ritual_has_one_public_output_contract():
    prompt = assemble_prompt(minimal_analysis(), lens="ritual")

    assert "Write a public ritual reading" in prompt
    assert "Build the exploratory ritual analysis privately" in prompt
    assert "This is not the final prose voice" not in prompt
    assert "the full Ritual lens is not earned" in prompt
    assert "not a ritual manual or a catalogue" in prompt
    assert "Meaning can say what the song signifies" in prompt
    assert "Return a compact boundary reading" in prompt


def test_default_arc_requires_sparse_musical_time_anchors():
    prompt = assemble_prompt(minimal_analysis(), lens="default")

    assert "include 2–4 natural inline timestamps" in prompt
    assert "Attach each clock to the audible event that earns it" in prompt
    assert "do not use timestamps as paragraph furniture" in prompt


def test_family_public_hygiene_carries_metric_and_intent_guards():
    prompt = assemble_prompt(minimal_analysis(), lens="default")
    assert "Named Galdr concepts are part of the listening vocabulary" in prompt
    assert "A numeric score, metric-family name, snake-case event label" in prompt
    assert "without inventing intention" in prompt
    assert "require supplied, track-specific evidence of intent" in prompt
    assert "Treat dramatic transition language as an evidence claim" in prompt


def test_default_lens_carries_timing_and_ending_choices():
    prompt = assemble_prompt(minimal_analysis(), lens="default")
    assert "2–4 natural inline timestamps" in prompt
    assert "no added closer because the final musical sentence already finished the page" in prompt
    assert "quote spans" not in prompt


def test_standalone_structure_carries_boundary_guards():
    prompt = assemble_prompt(minimal_analysis(), lens="structure")
    assert "Do not infer verse, chorus, or exact vocal-line starts" in prompt
    assert "Keep timing uncertainty visible" in prompt
    assert "approximate time span" in prompt


def test_standalone_meaning_rejects_lyric_inference():
    prompt = assemble_prompt(minimal_analysis(), lens="meaning")
    assert "Galdr does not supply lyrics or verified words" in prompt
    assert "do not infer a lyrical argument or quote words from memory" in prompt
