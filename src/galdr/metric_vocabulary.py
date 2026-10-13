"""Canonical metric vocabulary for galdr public names and field names."""

from dataclasses import dataclass


@dataclass(frozen=True)
class MetricVocabulary:
    """Human-readable metadata for a galdr metric."""

    field: str
    display: str
    definition: str
    evidence: str
    listener_reading: str
    prose_language: str
    caveat: str


METRICS: tuple[MetricVocabulary, ...] = (
    MetricVocabulary(
        "attention",
        "Attention",
        "Beat-derived rhythmic continuity in a rolling window, not measured listener attention.",
        "Beat regularity and beat density in rolling windows.",
        "High scores indicate regular, sufficiently dense beat evidence; low scores indicate sparse or irregular beat evidence. Either may invite a listening interpretation.",
        "beat evidence gathers, holds, thins, returns; a listener may feel a lock or release",
        "This is not observed engagement, subjective interest, quality, or liking. Confirm any felt grip or release by listening.",
    ),
    MetricVocabulary(
        "pattern",
        "Pattern",
        "How little beat, spectral, and energy disruption is detected over time.",
        "Inverted disruption from beat, spectral, and energy expectation failures.",
        "High pattern indicates fewer detected disruptions; low pattern indicates more. Whether the passage feels steady or surprising requires listening.",
        "detected pattern holds or breaks; after listening, the pulse may feel steady or interrupted",
        "This score does not identify genre, ritual intent, or listener response. If a heard ritual or drone passage stays regular, describe that steadiness as an audio reading, not proof of purpose.",
    ),
    MetricVocabulary(
        "pulse",
        "Pulse",
        "How steady the measured pulse is when a pulse is available.",
        "Beat-interval regularity from detected beat positions.",
        "High pulse means the beat grid is stable; low pulse means the pulse is absent, ambiguous, or deliberately fluid.",
        "steady pulse, metronomic grid, organic drift, unstable pulse, no reliable pulse",
        "Low pulse is not a flaw. Some music is unpulsed, rubato, ambient, or organized by breath and surface balance instead of beat.",
    ),
    MetricVocabulary(
        "body",
        "Body",
        "Whether the pulse takes the body, not just the ear.",
        "Pulse, pulse confidence, onset density, and percussive weight.",
        "High body means the music invites motor coupling; low body means the pulse may be weak, withheld, textural, or only lightly offered.",
        "motor entrainment, motor pull, bodily coupling, groove arrives, pulse offered but not seized",
        "Do not equate body with tempo. Fast music can have low body; slow music can have strong body if its weight and pulse are embodied.",
    ),
    MetricVocabulary(
        "metric_tension",
        "Metric tension",
        "How much a stable pulse is being pressured by competing metric grids or accent cycles.",
        "Primary pulse confidence plus secondary tempo/periodicity candidates that do not collapse into simple half/double readings.",
        "High metric tension means the listener can feel the grid, but another cycle is leaning against it; low metric tension means the pulse is simple, absent, or uncontested.",
        "cross-rhythm pressure, hostile precision, grid conflict, accent cycle fighting the barline, stable pulse under tension",
        "This is not a full polyrhythm detector yet. It is a first-pass cross-rhythm pressure signal; confirm against musical evidence before making strong claims.",
    ),
    MetricVocabulary(
        "groove_comfort",
        "Groove comfort",
        "How easily the local pulse lets the body settle into it.",
        "Local motor entrainment and pattern reduced by pressure and accent phase drift.",
        "High groove comfort means the rhythm gives the body a usable seat; low comfort means the body may brace, hover, or be captured without ease.",
        "body can settle, groove seat, nervous bracing, resisted motor capture, comfort withheld",
        "This is not the same as body intensity. A track can seize the body while remaining uncomfortable.",
    ),
    MetricVocabulary(
        "body_capture",
        "Body capture",
        "How strongly the local rhythm seizes motor attention.",
        "Local motor-capture score before comfort penalties.",
        "High body capture means the rhythm has the body, even if the listener is bracing rather than relaxing into it.",
        "body captured, seized pulse, motor grip, trapped in the rhythm",
        "Capture is not comfort. Hostile or punishing music can score high here while remaining hard to inhabit.",
    ),
    MetricVocabulary(
        "body_comfort",
        "Body comfort",
        "How comfortably the captured body can settle into the pulse.",
        "Body capture reduced by pressure and accent phase drift; currently mirrors groove_comfort.",
        "High body comfort means the rhythm gives the listener somewhere usable to sit; low comfort means the body is held in tension.",
        "comfortable groove, body can sit, braced body, comfort withheld",
        "Comfort is not intensity. Low comfort can be the point of the track, not an analysis failure.",
    ),
    MetricVocabulary(
        "accent_phase_drift",
        "Accent phase drift",
        "How much local attacks spread around the beat grid instead of landing in one stable phase.",
        "Circular phase dispersion of onsets between adjacent beat positions.",
        "High accent phase drift means attacks lean across or around the beat; low drift means attacks sit in a stable beat position.",
        "accents walk around the barline, attacks lean, phase drift, grid friction, off-axis strikes",
        "This is a local onset/beat-grid signal, not proof of a notated polyrhythm.",
    ),
    MetricVocabulary(
        "expectation_debt",
        "Expectation debt",
        "How much unresolved local tension has accumulated before being paid back or transformed.",
        "Accumulated disruption, pressure, accent drift, and low groove comfort, reduced by release force.",
        "High expectation debt means the track has borrowed against the listener's expectation; release, cadence, or reset may feel earned when it arrives.",
        "withholding, borrowed expectation, unresolved pull, delayed payoff, tension carried forward",
        "This is a heuristic listener-state accumulator, not a claim about composer intent.",
    ),
    MetricVocabulary(
        "release_force",
        "Release force",
        "How strongly the current moment releases accumulated pressure or expectation debt.",
        "Negative pressure weighted by the immediately prior expectation debt.",
        "High release force means a local drop, exhale, or opening has enough prior pressure behind it to feel consequential.",
        "release hits, pressure opens, earned exhale, drop pays back, tension clears",
        "A quieting moment without prior debt may have low release force even if it is perceptible.",
    ),
    MetricVocabulary(
        "section_gravity",
        "Section gravity",
        "How strongly the moment feels like an anchor rather than passage material.",
        "Local pattern, attention, motor entrainment, and low accent drift.",
        "High section gravity means the moment feels like a stable floor or home base; low gravity means transition, instability, or drift.",
        "section locks, home base, anchor, floor arrives, passage material, transition state",
        "A high-gravity section is not automatically a chorus or formal section; it is a local stability signal.",
    ),
    MetricVocabulary(
        "surface_density",
        "Surface density",
        "How much local detail or event-load is present independent of raw loudness.",
        "Onset density, spectral motion, energy motion, and harmonic/percussive surface detail.",
        "High surface density means the moment is busy, detailed, or texturally loaded; low density means sparse, smooth, or sustained surface.",
        "busy surface, detail load, particulate motion, sparse surface, smooth wall, dense shimmer",
        "Density is not heaviness. A loud sustained wall can be low-density; a quiet surface balance can be dense.",
    ),
    MetricVocabulary(
        "weight",
        "Weight",
        "How much the sound feels held, dragged, suspended, or physically weighted.",
        "Harmonic mass, dynamic pressure, sparse density, and drag without motor capture.",
        "High weight means the sound has weight even when it is not dance-like; low weight means the surface is light, thin, or mostly motor-driven.",
        "weight arrives, suspension, drag, pressure in the room, held body, gravity",
        "Weight is not loudness alone. Quiet drones, voices, and sustained tones can carry weight; loud percussion may still be light if it does not hold.",
    ),
    MetricVocabulary(
        "weight_arc",
        "Weight arc",
        "Where the music puts its macro weight over time.",
        "Segment-level energy placement across the track.",
        "The weight arc shows whether force gathers early, late, steadily, or in repeated waves.",
        "weight gathers, weight shifts, the track leans into or away from force",
        "This is a track-shape reading, not a momentary metric. Use it to orient the whole arc before making local claims.",
    ),
    MetricVocabulary(
        "pressure",
        "Pressure",
        "Whether heard pressure comes forward, withdraws, or holds.",
        "Silence-aware short-term loudness movement smoothed into build/release/sustain direction.",
        "Positive pressure means the room is filling or coming forward; negative pressure means release, withdrawal, or emptying; near zero means held pressure.",
        "pressure builds, releases, holds, empties, fills the room, exhales",
        "Pressure is motion in heard loudness, not emotional drama by itself. Compression and mastering can affect it.",
    ),
    MetricVocabulary(
        "surface_balance",
        "Surface balance",
        "Signed balance of separated harmonic-side and percussive-side energy in stream/ARC.",
        "Signed harmonic/percussive separated energy balance in stream/ARC; report surface_balance remains a legacy unsigned percussive fraction.",
        "Negative signed values indicate more sustained/harmonic-side energy; positive signed values indicate more percussive-side energy.",
        "sustained-side weight, percussive-side weight; after listening, a heard drone or strike may color the passage",
        "HPSS balance depends on separation quality and does not identify a voice or instrument. Confirm any choir, drone, or drums by listening.",
    ),
    MetricVocabulary(
        "roughness",
        "Roughness",
        "How much the local surface feels grained, noisy, saturated, or inharmonic.",
        "Spectral flatness, zero-crossing activity, centroid, and contrast combined into bounded surface evidence.",
        "High roughness means the surface is grained or abrasive; low roughness means it is smooth, clean, or fused.",
        "grained surface, abrasive edge, saturated texture, smooth tone, fused resonance",
        "Roughness is timbral evidence, not heaviness or intensity. Distortion, noisy synths, harsh cymbal wash, and inharmonicity can raise it; clean loud grooves may stay smooth.",
    ),
    MetricVocabulary(
        "surface_motion",
        "Surface motion",
        "How quickly the timbral surface changes from moment to moment.",
        "Short-window spectral flux from adjacent magnitude spectra.",
        "High surface motion means the surface is flickering, turning, or actively changing; low surface motion means it is sustained or stable.",
        "surface flickers, timbre turns, restless skin, stable surface, slow-moving wall",
        "Surface motion is not section detection. It is local change-rate evidence, not a label for musical form.",
    ),
    MetricVocabulary(
        "band_pressure",
        "Band pressure",
        "How much local energy concentrates in low and body bands where physical pressure is usually felt.",
        "Coarse bass/body-band energy weighting blended with local loudness evidence.",
        "High band pressure means the sound may feel grounded, weighted, or physically forward; low band pressure means the surface may feel thin or withheld.",
        "low pressure, body pressure, weighted floor, held low band, thin surface",
        "Band pressure is evidence, not prose truth. Bass-forward or warm mastered tracks can score high without feeling narratively pressurized; check loudness motion, body capture, and the surrounding arc before writing pressure claims.",
    ),
    MetricVocabulary(
        "punch",
        "Punch",
        "How sharply the waveform peaks above its local body.",
        "Local crest factor from peak amplitude over RMS energy.",
        "High punch means impact or transient snap rises above the average body; low punch means the sound is more even, compressed, or sustained.",
        "punch lands, sharp impact, transient snap, flattened wall, even pressure",
        "Punch is not loudness. A quiet click can be punchy; a loud wall can have little crest left. Do not write impact from punch alone without loudness, body, or pressure context.",
    ),
    MetricVocabulary(
        "bass_weight",
        "Bass weight",
        "How much local energy sits in the low band.",
        "Relative power from roughly 20-160 Hz.",
        "High bass weight means the surface is grounded low; low bass weight means the bottom is withheld or carried elsewhere.",
        "low floor, bass weight, grounded body, bottom drops out",
        "Band splits are coarse. Use as color/weight evidence, not exact instrumentation.",
    ),
    MetricVocabulary(
        "body_weight",
        "Body-band weight",
        "How much local energy sits in the low-mid body band.",
        "Relative power from roughly 160-800 Hz.",
        "High body-band weight means warmth, chest, or mid-body mass is carrying the surface.",
        "body band, chest weight, warm mass, low-mid pressure",
        "Band splits are coarse and mix fundamentals, overtones, and production choices.",
    ),
    MetricVocabulary(
        "presence_weight",
        "Presence weight",
        "How much local energy sits in the presence band.",
        "Relative power from roughly 800-4000 Hz.",
        "High presence weight means the surface presses forward, speaks, bites, or occupies the perceptual front.",
        "presence bite, forward surface, voice edge, glare, pressed mids",
        "Presence does not prove vocals or lead instruments. It is frequency-placement evidence.",
    ),
    MetricVocabulary(
        "air_weight",
        "Air weight",
        "How much local energy sits in the upper air band.",
        "Relative power above roughly 4000 Hz.",
        "High air weight means hiss, shimmer, brightness, cymbal air, or upper edge is prominent.",
        "air, shimmer, hiss, upper edge, sparkle, brittle top",
        "Air can come from noise, cymbals, distortion, mastering, or artifacts. Do not over-name the source.",
    ),
    MetricVocabulary(
        "brightness_tilt",
        "Brightness tilt",
        "Whether the local surface leans dark/low or bright/high.",
        "Blend of high-band energy share and spectral centroid brightness.",
        "High brightness tilt means the surface leans upward, bright, sharp, or airy; low brightness tilt means it leans dark, low, or covered.",
        "bright tilt, dark tilt, upper glare, covered tone, air opens",
        "Brightness tilt is not emotional brightness. It is spectral placement.",
    ),
    MetricVocabulary(
        "harmonic_pull",
        "Harmonic pull",
        "Relative motion in this track’s harmonic field, not absolute dissonance.",
        "Smoothed tonnetz velocity divided by this track’s own maximum when nonzero.",
        "Higher pull locates more harmonic motion relative to this track’s peak; lower pull locates less.",
        "relative harmonic motion, turn, local drift, quieter harmonic span",
        "This track-max-normalized score cannot rank absolute motion, tension, or dissonance across tracks; confirm any felt reading against audio.",
    ),
    MetricVocabulary(
        "chroma_motion",
        "Chroma motion",
        "How much the pitch-class fingerprint changes over time.",
        "Absolute windowed mean cosine distance between adjacent smoothed chroma frames; chroma means twelve pitch classes ignoring octave.",
        "High chroma motion means the chord or pitch-class surface keeps changing; low chroma motion means the harmonic color stays stable.",
        "chroma turns, harmonic surface shifts, pitch-color moves, chord brightness changes",
        "This is not timbre or orchestration color. It tracks pitch-class movement, not whether the instruments sound warm, bright, or dark.",
    ),
    MetricVocabulary(
        "tonal_anchor",
        "Tonal anchor",
        "The detected local KK-profile root pitch class’s share of chroma energy.",
        "KK-profile correlation selects a local root; the score is that root class’s share of the window’s chroma sum.",
        "Higher values mean the detected root class has a larger local chroma share; lower values mean a smaller share. Neither measures key persistence or felt home.",
        "detected root-class share, locally concentrated or spread chroma; possible center after listening",
        "Do not infer a stable key, modulation, modality, intent, or a listener’s sense of home from this local share alone.",
    ),
    MetricVocabulary(
        "pitch_grid",
        "Pitch grid",
        "How concentrated chroma energy is among twelve pitch classes.",
        "One minus normalized entropy of the twelve-class chroma distribution; low-energy frames score zero.",
        "High pitch grid means fewer pitch classes dominate; low pitch grid means energy is spread across more classes.",
        "concentrated pitch classes, spread pitch-class field, sparse or dense chroma",
        "This is not intonation or temperament accuracy. Well-tuned, pitch-class-dense music can score low; do not infer bends or microtonality.",
    ),
    MetricVocabulary(
        "interval_coherence",
        "Interval coherence",
        "How easily pitch classes organize into stable interval relations.",
        "Pitch-class relationships weighted by simple interval consonance.",
        "High interval coherence means the pitch field forms stable relations; low coherence means the interval field is complex, ambiguous, or noisy.",
        "settled interval field, fused relation, complex harmony, ambiguous pitch field",
        "This is a simplified consonance model. Do not use it to judge harmonic sophistication or cultural value.",
    ),
    MetricVocabulary(
        "overtone_fit",
        "Overtone fit",
        "How detected harmonic-slot coverage and positional closeness combine around an estimated fundamental.",
        "Matched harmonic slots (including the fundamental) divided by eligible slots, times closeness within cent tolerance; peak magnitudes do not weight fit.",
        "High fit means more eligible slots matched closely; low fit can mean sparse detected partial coverage, deviation, or uncertain extraction.",
        "matched partial coverage, close detected harmonics, sparse detected series",
        "This is not purity, roughness, or absolute harmonic correctness. A pure fundamental alone can score low because other slots are absent.",
    ),
    MetricVocabulary(
        "overtone_density",
        "Overtone density",
        "What fraction of eligible harmonic slots is detected around an estimated fundamental.",
        "Matched harmonic count, including the fundamental, divided by eligible slots; magnitudes do not weight the count.",
        "High overtone density means more eligible slots were matched; low density means fewer were matched.",
        "many detected harmonic slots, sparse detected series, partial-count coverage",
        "This count ratio is not measured partial energy, brightness, or perceived richness; the fundamental also counts.",
    ),
    MetricVocabulary(
        "foreground_line",
        "Foreground line",
        "How strongly pYIN supports a pitched path over time.",
        "pYIN voiced probability over time.",
        "High values mean higher pYIN voiced probability; low values mean weaker or uncertain pitch tracking. Neither establishes a voice, lead source, source absence, or mix position.",
        "pitch-tracking support, extracted pitch path; after listening, describe any heard line",
        "pYIN may miss audible voices or track non-vocal sounds; confirm source and expressive effect against audio.",
    ),
)

METRIC_BY_FIELD = {metric.field: metric for metric in METRICS}


def vocabulary(field: str) -> MetricVocabulary:
    """Return the glossary entry for a metric field."""
    return METRIC_BY_FIELD[field]


def display_name(field: str) -> str:
    """Return the public display name for a metric field."""
    return vocabulary(field).display


def glossary_lines(fields: list[str] | tuple[str, ...] | None = None) -> list[str]:
    """Return compact glossary lines for LLM prompt/context assembly."""
    metrics = METRICS if fields is None else tuple(vocabulary(field) for field in fields)
    return [
        f"- `{metric.field}` ({metric.display}): {metric.definition} "
        f"Evidence: {metric.evidence} "
        f"Listener reading: {metric.listener_reading} "
        f"Use as: {metric.prose_language}. "
        f"Caveat: {metric.caveat}"
        for metric in metrics
    ]
